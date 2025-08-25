#!/usr/bin/env python3
"""
Risk Manager Service
Implements ALL validation checks per specs.md
This is where defensive programming belongs!
"""

import sys
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
import pandas_market_calendars as mcal

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import redis
import pymongo
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import structlog

from shared.config import config

logger = structlog.get_logger("RiskManager")


class RiskCheckRequest(BaseModel):
    """Risk check with market context"""
    order_id: str
    symbol: str
    side: str
    quantity: int
    strategy_id: str
    order_type: str
    
    # Market context for validation
    market_context: Optional[Dict] = None
    price_hint: Optional[float] = None
    
    # Risk profile override (optional)
    risk_profile: Optional[str] = None
    
    # Timing
    signal_timestamp_ns: Optional[int] = None


class MarketDataValidator:
    """Validates market data quality"""
    
    def __init__(self):
        # Get NYSE calendar for US equity markets
        self.nyse = mcal.get_calendar('NYSE')
    
    def is_market_open(self) -> Tuple[bool, str]:
        """Check if market is open for trading"""
        now = datetime.now()
        
        # Check if today is a trading day
        schedule = self.nyse.schedule(start_date=now.date(), end_date=now.date())
        
        if schedule.empty:
            # Not a trading day
            if now.weekday() >= 5:
                return False, "MARKET_CLOSED_WEEKEND"
            else:
                return False, "MARKET_CLOSED_HOLIDAY"
        
        # Get market open and close times for today
        market_open = schedule.iloc[0]['market_open'].to_pydatetime()
        market_close = schedule.iloc[0]['market_close'].to_pydatetime()
        
        # Make timezone-aware comparison
        from pytz import timezone
        et = timezone('America/New_York')
        now_et = datetime.now(et)
        
        if now_et < market_open:
            return False, "MARKET_CLOSED_PREMARKET"
        elif now_et > market_close:
            return False, "MARKET_CLOSED_AFTERHOURS"
        
        return True, "MARKET_OPEN"
    
    @staticmethod
    def validate_quote(market_context: Dict) -> Tuple[bool, str]:
        """Validate quote data quality"""
        if not market_context:
            return False, "NO_MARKET_DATA"
        
        bid = market_context.get("bid", 0)
        ask = market_context.get("ask", 0)
        last = market_context.get("last_price", 0)
        
        # Check for valid prices
        if bid <= 0 or ask <= 0:
            return False, "INVALID_PRICES"
        
        # Check for inverted market
        if bid >= ask:
            return False, f"INVERTED_MARKET_BID_{bid}_ASK_{ask}"
        
        # Check spread reasonableness (use adjusted tolerance if provided)
        spread = ask - bid
        spread_pct = (spread / last * 100) if last > 0 else 100
        max_spread = market_context.get("max_spread_pct", 5)  # Default 5%, can be overridden
        
        if spread_pct > max_spread:  # More than allowed spread
            return False, f"EXCESSIVE_SPREAD_{spread_pct:.2f}%_MAX_{max_spread}%"
        
        # Check quote staleness
        quote_time = market_context.get("timestamp")
        if quote_time:
            try:
                quote_dt = datetime.fromisoformat(quote_time)
                age_seconds = (datetime.now() - quote_dt).total_seconds()
                
                if age_seconds > 30:  # Quote older than 30 seconds
                    return False, f"STALE_QUOTE_{age_seconds:.0f}s"
            except (ValueError, TypeError, AttributeError) as e:
                logger.warning(f"Could not parse quote timestamp: {e}")
                return False, f"INVALID_TIMESTAMP"
        
        return True, "QUOTE_VALID"
    
    @staticmethod
    def validate_price_sanity(price: float, market_context: Dict, 
                            symbol: str) -> Tuple[bool, str]:
        """Check if price makes sense"""
        if not market_context:
            return True, "NO_CONTEXT_TO_VALIDATE"
        
        last = market_context.get("last_price", 0)
        if last <= 0:
            return True, "NO_LAST_PRICE"
        
        # Check if price is within allowed deviation of last (adjustable)
        deviation = abs(price - last) / last
        max_deviation = market_context.get("max_price_deviation", 0.10)  # Default 10%, can be overridden
        
        if deviation > max_deviation:  # More than allowed deviation from last
            return False, f"PRICE_TOO_FAR_FROM_LAST_{deviation*100:.1f}%_MAX_{max_deviation*100:.1f}%"
        
        # Check against day's range if available
        day_high = market_context.get("day_high")
        day_low = market_context.get("day_low")
        
        if day_high and day_low:
            if price > day_high * 1.05:  # 5% above day high
                return False, f"PRICE_ABOVE_DAY_RANGE"
            if price < day_low * 0.95:  # 5% below day low
                return False, f"PRICE_BELOW_DAY_RANGE"
        
        return True, "PRICE_SANE"


class PositionRiskValidator:
    """Validates position and portfolio risk"""
    
    def __init__(self, mongo_db):
        self.db = mongo_db
        self.positions_collection = mongo_db["positions"]
    
    def check_position_limits(self, symbol: str, side: str, 
                            quantity: int) -> Tuple[bool, str]:
        """Check position concentration limits"""
        try:
            # Get current position
            current_pos = self.positions_collection.find_one({"symbol": symbol})
            current_qty = current_pos["quantity"] if current_pos else 0
            
            # Calculate new position
            if side == "BUY":
                new_position = current_qty + quantity
            else:
                new_position = current_qty - quantity
            
            # Check absolute position limit
            max_position = config.risk.max_position_size
            if abs(new_position) > max_position:
                return False, f"POSITION_LIMIT_EXCEEDED_{abs(new_position)}_MAX_{max_position}"
            
            # Check if flipping position (risky)
            if current_qty > 0 and new_position < 0:
                return False, f"POSITION_FLIP_LONG_TO_SHORT"
            elif current_qty < 0 and new_position > 0:
                return False, f"POSITION_FLIP_SHORT_TO_LONG"
            
            return True, "POSITION_OK"
            
        except Exception as e:
            logger.error(f"Position check failed: {e}")
            return False, f"POSITION_CHECK_ERROR_{e}"
    
    def check_portfolio_exposure(self, symbol: str, side: str, 
                                quantity: int, price: float) -> Tuple[bool, str]:
        """Check overall portfolio exposure"""
        try:
            # Calculate order value
            order_value = quantity * price
            
            # Get total portfolio value
            total_value = 0
            positions = self.positions_collection.find()
            for pos in positions:
                pos_value = abs(pos["quantity"] * pos.get("current_price", pos.get("avg_cost", 0)))
                total_value += pos_value
            
            # Check concentration
            if total_value > 0:
                concentration = order_value / total_value
                if concentration > 0.20:  # More than 20% in one position
                    return False, f"CONCENTRATION_LIMIT_{concentration*100:.1f}%"
            
            return True, "EXPOSURE_OK"
            
        except Exception as e:
            logger.error(f"Exposure check failed: {e}")
            return True, "EXPOSURE_CHECK_SKIPPED"  # Don't block on error


class OrderTypeValidator:
    """Validates order type specific requirements"""
    
    @staticmethod
    def validate_strategy_timing(order_type: str) -> Tuple[bool, str]:
        """Check if strategy appropriate for time of day"""
        now = datetime.now()
        minutes_to_close = (datetime.now().replace(hour=16, minute=0) - now).total_seconds() / 60
        
        if order_type == "VWAP":
            if minutes_to_close < 60:  # Less than 1 hour
                return False, "INSUFFICIENT_TIME_FOR_VWAP"
        
        elif order_type == "EOD_ACCELERATION":
            if minutes_to_close > 30:  # More than 30 minutes
                return True, "OK"  # Can start early
            elif minutes_to_close < 0:  # After close
                return False, "MARKET_CLOSED_FOR_EOD"
        
        elif order_type == "TWAP":
            if now.hour == 12:  # Lunch hour
                return True, "WARNING_LUNCH_HOUR_LIQUIDITY"
        
        return True, "TIMING_OK"
    
    @staticmethod
    def validate_order_size(order_type: str, quantity: int, 
                           symbol: str) -> Tuple[bool, str]:
        """Check if order size appropriate for strategy"""
        if order_type in ["VWAP", "TWAP"]:
            if quantity < 100:  # Too small for algo
                return False, f"ORDER_TOO_SMALL_FOR_ALGO_{quantity}"
            if quantity > 100000:  # Too large without limits
                return False, f"ORDER_TOO_LARGE_NEEDS_LIMITS_{quantity}"
        
        # Check odd lots
        if quantity % 100 != 0 and quantity > 100:
            return True, f"WARNING_ODD_LOT_{quantity}"
        
        return True, "SIZE_OK"


class RiskManager:
    """Complete risk management per specs"""
    
    def __init__(self):
        self.redis_client = redis.Redis(
            host=config.redis.host,
            port=config.redis.port,
            decode_responses=True
        )
        
        self.mongo_client = pymongo.MongoClient(config.mongo.connection_string)
        self.db = self.mongo_client[config.mongo.database]
        
        self.market_validator = MarketDataValidator()
        self.position_validator = PositionRiskValidator(self.db)
        self.order_validator = OrderTypeValidator()
    
    def comprehensive_risk_check(self, request: RiskCheckRequest) -> Dict:
        """Perform ALL risk checks per specs"""
        checks_passed = []
        checks_failed = []
        warnings = []
        
        # Determine risk profile (can be overridden by request)
        risk_profile = getattr(request, 'risk_profile', None) or self._determine_risk_profile(request.symbol)
        
        # Adjust tolerances based on risk profile
        if risk_profile == "small_cap":
            # Small caps: Allow 15% spreads, 15% price moves
            if request.market_context:
                request.market_context["max_spread_pct"] = 15
                request.market_context["max_price_deviation"] = 0.15
        elif risk_profile == "penny_stock":
            # Penny stocks: Allow 30% spreads, 30% price moves
            if request.market_context:
                request.market_context["max_spread_pct"] = 30
                request.market_context["max_price_deviation"] = 0.30
        
        # 1. Kill Switch Check
        if self.redis_client.get("orion:kill_switch") == "1":
            return {
                "approved": False,
                "order_id": request.order_id,
                "reason": "KILL_SWITCH_ACTIVE",
                "checks": checks_passed,
                "failures": ["KILL_SWITCH_ACTIVE"]
            }
        checks_passed.append("kill_switch")
        
        # 2. Market Hours Check
        market_open, reason = self.market_validator.is_market_open()
        if not market_open:
            checks_failed.append(f"market_hours:{reason}")
        else:
            checks_passed.append("market_hours")
        
        # 3. Market Data Validation
        if request.market_context:
            quote_valid, reason = self.market_validator.validate_quote(request.market_context)
            if not quote_valid:
                checks_failed.append(f"quote_validation:{reason}")
            else:
                checks_passed.append("quote_validation")
            
            # 4. Price Sanity Check
            if request.price_hint:
                price_sane, reason = self.market_validator.validate_price_sanity(
                    request.price_hint, request.market_context, request.symbol
                )
                if not price_sane:
                    checks_failed.append(f"price_sanity:{reason}")
                else:
                    checks_passed.append("price_sanity")
        
        # 5. Position Limits Check
        pos_ok, reason = self.position_validator.check_position_limits(
            request.symbol, request.side, request.quantity
        )
        if not pos_ok:
            checks_failed.append(f"position_limits:{reason}")
        else:
            checks_passed.append("position_limits")
        
        # 6. Portfolio Exposure Check
        if request.price_hint:
            exposure_ok, reason = self.position_validator.check_portfolio_exposure(
                request.symbol, request.side, request.quantity, request.price_hint
            )
            if not exposure_ok:
                checks_failed.append(f"exposure:{reason}")
            else:
                checks_passed.append("exposure")
        
        # 7. Strategy Timing Check
        timing_ok, reason = self.order_validator.validate_strategy_timing(request.order_type)
        if not timing_ok:
            checks_failed.append(f"strategy_timing:{reason}")
        elif "WARNING" in reason:
            warnings.append(reason)
            checks_passed.append("strategy_timing")
        else:
            checks_passed.append("strategy_timing")
        
        # 8. Order Size Validation
        size_ok, reason = self.order_validator.validate_order_size(
            request.order_type, request.quantity, request.symbol
        )
        if not size_ok:
            checks_failed.append(f"order_size:{reason}")
        elif "WARNING" in reason:
            warnings.append(reason)
            checks_passed.append("order_size")
        else:
            checks_passed.append("order_size")
        
        # 9. Signal Latency Check
        if request.signal_timestamp_ns:
            signal_age_ms = (time.time_ns() - request.signal_timestamp_ns) / 1_000_000
            if signal_age_ms > 5000:  # Signal older than 5 seconds
                warnings.append(f"STALE_SIGNAL_{signal_age_ms:.0f}ms")
        
        # Final decision
        approved = len(checks_failed) == 0
        
        return {
            "approved": approved,
            "order_id": request.order_id,
            "checks_passed": checks_passed,
            "checks_failed": checks_failed,
            "warnings": warnings,
            "reason": checks_failed[0] if checks_failed else "ALL_CHECKS_PASSED",
            "risk_profile": risk_profile,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def _determine_risk_profile(self, symbol: str) -> str:
        """Determine risk profile based on symbol characteristics"""
        # In production, check database or market cap
        # For now, use simple heuristics
        
        # Known small caps for accumulation plays
        small_caps = [
            "GME", "AMC", "BBBY", "SPCE", "CLOV", "WISH",
            "ATER", "PROG", "SDC", "WKHS", "RIDE", "GOEV"
        ]
        
        # Penny stocks (very volatile)
        penny_stocks = [
            "SNDL", "NAKD", "GNUS", "SHIP", "TOPS", "XELA"
        ]
        
        if symbol.upper() in penny_stocks:
            return "penny_stock"
        elif symbol.upper() in small_caps:
            return "small_cap"
        else:
            # Could also check price from market data
            return "standard"


# FastAPI endpoints
app = FastAPI(title="Risk Manager", version="2.0.0")
risk_manager = None


@app.on_event("startup")
async def startup():
    global risk_manager
    risk_manager = RiskManager()
    logger.info("Risk Manager started with comprehensive checks")


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy", "service": "Risk Manager", "version": "2.0.0"}


@app.post("/api/v2/check")
async def comprehensive_risk_check(request: RiskCheckRequest):
    """Perform comprehensive risk checks per specs"""
    result = risk_manager.comprehensive_risk_check(request)
    
    if not result["approved"]:
        logger.warning(f"Order {request.order_id} rejected", 
                      reason=result["reason"],
                      failures=result["checks_failed"])
    else:
        logger.info(f"Order {request.order_id} approved",
                   checks=result["checks_passed"],
                   warnings=result.get("warnings", []))
    
    return result


@app.get("/api/v2/profiles")
async def get_risk_profiles():
    """Get available risk profiles"""
    return {
        "standard": {
            "description": "Standard large/mid-cap stocks",
            "max_spread_pct": 5.0,
            "max_price_deviation": 0.10,
            "max_slippage": 0.02
        },
        "small_cap": {
            "description": "Small-cap accumulation plays",
            "max_spread_pct": 15.0,
            "max_price_deviation": 0.15,
            "max_slippage": 0.10,
            "notes": "Allows 10-15% swings for 100% gap potential"
        },
        "penny_stock": {
            "description": "Sub-$5 penny stocks",
            "max_spread_pct": 30.0,
            "max_price_deviation": 0.30,
            "max_slippage": 0.20,
            "notes": "Extreme volatility expected"
        }
    }


@app.get("/api/v2/validations")
async def get_validation_rules():
    """Get current validation rules"""
    return {
        "market_hours": {
            "weekdays": "Monday-Friday",
            "hours": "9:30 AM - 4:00 PM ET",
            "holidays": "US Market Holidays"
        },
        "quote_validation": {
            "max_spread_pct": 5.0,
            "max_staleness_seconds": 30,
            "inverted_market_check": True
        },
        "price_sanity": {
            "max_deviation_from_last": 0.10,
            "max_above_day_high": 0.05,
            "max_below_day_low": 0.05
        },
        "position_limits": {
            "max_position_size": config.risk.max_position_size,
            "max_concentration": 0.20,
            "allow_position_flip": False
        },
        "strategy_timing": {
            "vwap_min_time_minutes": 60,
            "eod_max_start_minutes": 30,
            "twap_lunch_warning": True
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)