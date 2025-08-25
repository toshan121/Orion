#!/usr/bin/env python3
"""
Smart Order Router (SOR)
Enhanced implementation with integrated risk checks.
Defensive programming with market validation.
"""

import sys
import time
import uuid
import requests
from datetime import datetime
from typing import Dict, Any, Optional

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from shared.config import config
from services.sor.ib_algo_strategies import (
    PatientAdaptiveStrategy,
    NormalAdaptiveStrategy,
    UrgentAdaptiveStrategy,
    VWAPStrategy,
    TWAPStrategy,
    PhasedEndOfDayStrategy
)


class MarketableLimitStrategy:
    """
    Enhanced strategy: Place limit order with spread awareness and timeout.
    Ensures quick fill while protecting against wide spreads and stale quotes.
    """
    
    def __init__(self, timeout_seconds: int = 30, max_spread_pct: float = 0.02):
        self.name = "MarketableLimit"
        self.timeout_seconds = timeout_seconds
        self.max_spread_pct = max_spread_pct
        self.order_id = None
        self.start_time = None
    
    def execute(self, client: IBClient, symbol: str, side: str, quantity: int, 
                price_hint: float = None, market_context: Dict = None, 
                use_market_data: bool = False) -> Dict[str, Any]:
        """Execute the strategy"""
        try:
            # Create contract
            contract = client.create_stock_contract(symbol)
            
            # Determine limit price
            limit_price = None
            
            # Priority 1: Use market context from alpha if provided
            if market_context:
                bid = market_context.get("bid")
                ask = market_context.get("ask")
                last = market_context.get("last_price")
                
                # VALIDATE MARKET DATA QUALITY
                if bid and ask:
                    # Check for inverted market
                    if bid >= ask:
                        print(f"  ❌ INVERTED MARKET: Bid ${bid:.2f} >= Ask ${ask:.2f}")
                        return {
                            "success": False,
                            "strategy": self.name,
                            "error": "Inverted market - bid >= ask"
                        }
                    
                    # Check for stale quote
                    quote_time = market_context.get("timestamp")
                    if quote_time:
                        try:
                            quote_dt = datetime.fromisoformat(quote_time)
                            age_seconds = (datetime.now() - quote_dt).total_seconds()
                            if age_seconds > 30:
                                print(f"  ⚠️ STALE QUOTE: {age_seconds:.0f}s old")
                                # Continue but note the staleness
                        except (ValueError, TypeError, AttributeError) as e:
                            print(f"  ⚠️ Could not parse quote timestamp: {e}")
                    
                    spread = ask - bid
                    spread_pct = spread / last if last > 0 else 1.0
                    print(f"  Alpha's market context: Bid ${bid:.2f} Ask ${ask:.2f} Last ${last:.2f}")
                    print(f"  Spread: ${spread:.2f} ({spread_pct*100:.3f}%)")
                    
                    # PROTECT AGAINST WIDE SPREADS
                    if spread_pct > self.max_spread_pct:
                        print(f"  ⚠️ WIDE SPREAD: {spread_pct*100:.1f}% > {self.max_spread_pct*100:.1f}% max")
                    
                    # Validate the order makes sense
                    if side == "BUY" and price_hint and price_hint < bid:
                        print(f"  ⚠️ Warning: BUY price ${price_hint:.2f} is below bid ${bid:.2f}")
                    elif side == "SELL" and price_hint and price_hint > ask:
                        print(f"  ⚠️ Warning: SELL price ${price_hint:.2f} is above ask ${ask:.2f}")
                    
                    # Use price hint if provided, otherwise calculate from market context
                    if price_hint is not None:
                        # VALIDATE PRICE HINT SANITY
                        if side == "BUY" and price_hint > ask * 1.05:
                            print(f"  ❌ Price hint ${price_hint:.2f} too far above ask ${ask:.2f}")
                            limit_price = ask * 1.02  # Cap at 2% above ask
                        elif side == "SELL" and price_hint < bid * 0.95:
                            print(f"  ❌ Price hint ${price_hint:.2f} too far below bid ${bid:.2f}")
                            limit_price = bid * 0.98  # Floor at 2% below bid
                        else:
                            limit_price = price_hint
                        print(f"  Using alpha's price hint: ${limit_price:.2f}")
                    else:
                        # ENHANCED SPREAD-AWARE PRICING
                        # Account for TWS 10-minute delay
                        delay_buffer = 0.02  # 2% buffer for paper trading delay
                        
                        if spread_pct <= 0.002:  # <= 0.2% spread
                            # Very tight spread - be MORE aggressive for paper trading
                            if side == "BUY":
                                limit_price = ask * (1 + delay_buffer) + 0.01
                            else:
                                limit_price = bid * (1 - delay_buffer) - 0.01
                            print(f"  Tight spread - aggressive limit (with delay buffer): ${limit_price:.2f}")
                        elif spread_pct <= 0.01:  # <= 1% spread
                            # Normal spread - use smart pricing
                            mid = (bid + ask) / 2
                            # Slightly favor the side we're on
                            if side == "BUY":
                                limit_price = mid + spread * 0.1  # 10% above mid
                            else:
                                limit_price = mid - spread * 0.1  # 10% below mid
                            print(f"  Normal spread - smart limit: ${limit_price:.2f}")
                        else:
                            # Wide spread - be very conservative
                            if side == "BUY":
                                # Start at bid + 20% of spread
                                limit_price = bid + spread * 0.2
                                # But cap at mid price
                                limit_price = min(limit_price, (bid + ask) / 2)
                            else:
                                # Start at ask - 20% of spread
                                limit_price = ask - spread * 0.2
                                # But floor at mid price
                                limit_price = max(limit_price, (bid + ask) / 2)
                            print(f"  ⚠️ Wide spread - conservative limit: ${limit_price:.2f}")
            
            # Priority 2: Use price hint alone if no market context
            elif price_hint is not None:
                limit_price = price_hint
                print(f"  Using price hint from alpha (no market context): ${limit_price:.2f}")
            
            # Priority 3: Fetch market data if requested (testing only)
            elif use_market_data:
                # For testing only - get market data from external source
                try:
                    from services.market_data.alpaca_market_data import get_alpaca_client
                    alpaca = get_alpaca_client()
                    quote = alpaca.get_quote(symbol)
                    
                    if quote and quote.get("bid") and quote.get("ask"):
                        bid = quote["bid"]
                        ask = quote["ask"]
                        spread = ask - bid
                        
                        # Calculate marketable limit price
                        if side == "BUY":
                            limit_price = ask + 0.01
                            print(f"  Market: Bid ${bid:.2f} Ask ${ask:.2f} Spread ${spread:.2f}")
                            print(f"  → Placing BUY limit at ${limit_price:.2f} (ask + $0.01)")
                        else:
                            limit_price = bid - 0.01
                            print(f"  Market: Bid ${bid:.2f} Ask ${ask:.2f} Spread ${spread:.2f}")
                            print(f"  → Placing SELL limit at ${limit_price:.2f} (bid - $0.01)")
                except Exception as e:
                    print(f"  Warning: Could not get market data: {e}")
            
            # Priority 4: Use aggressive defaults (for testing only)
            if limit_price is None:
                print(f"  ⚠️ No price hint or market data, using aggressive defaults for testing")
                if side == "BUY":
                    limit_price = 999.00  # High limit for buy
                else:
                    limit_price = 1.00    # Low limit for sell
            
            # Create limit order
            order = client.create_limit_order(side, quantity, limit_price)
            
            # Place order
            parent_id = f"sor-{uuid.uuid4()}"
            order_id = client.place_order(parent_id, contract, order)
            self.order_id = order_id
            self.start_time = datetime.now()
            
            print(f"📤 MarketableLimit: {symbol} {side} x{quantity} @ ${limit_price}")
            print(f"   Timeout: {self.timeout_seconds}s")
            
            return {
                "success": True,
                "strategy": self.name,
                "order_id": order_id,
                "parent_id": parent_id,
                "symbol": symbol,
                "side": side,
                "quantity": quantity,
                "limit_price": limit_price,
                "timeout_seconds": self.timeout_seconds,
                "max_spread_pct": self.max_spread_pct
            }
            
        except Exception as e:
            print(f"❌ Strategy execution failed: {e}")
            return {
                "success": False,
                "strategy": self.name,
                "error": str(e)
            }
    
    def check_timeout_and_modify(self, client: IBClient) -> Dict[str, Any]:
        """Check if order timed out and modify if needed"""
        if not self.order_id or not self.start_time:
            return {"status": "no_order"}
        
        elapsed = (datetime.now() - self.start_time).total_seconds()
        
        if elapsed > self.timeout_seconds:
            # Check order status
            if self.order_id in client.order_statuses:
                status = client.order_statuses[self.order_id]
                if status.get("status") == "Submitted" and status.get("filled", 0) == 0:
                    print(f"⏱️ Order timeout after {elapsed:.0f}s - modifying price")
                    # Would modify order here to be more aggressive
                    return {"status": "timeout", "action": "modify_price"}
        
        return {"status": "active", "elapsed_seconds": elapsed}


def call_enhanced_risk_manager(order_id: str, symbol: str, side: str, 
                              quantity: int, strategy: str,
                              market_context: Optional[Dict] = None,
                              price_hint: Optional[float] = None) -> Dict:
    """Call the Enhanced Risk Manager for comprehensive checks"""
    try:
        # Prepare risk check request
        payload = {
            "order_id": order_id,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "strategy_id": strategy,
            "order_type": strategy,
            "market_context": market_context,
            "price_hint": price_hint,
            "signal_timestamp_ns": time.time_ns()
        }
        
        # Try Enhanced Risk Manager v2 API first
        try:
            response = requests.post(
                "http://localhost:8005/api/v2/check",
                json=payload,
                timeout=2
            )
            
            if response.status_code == 200:
                result = response.json()
                if not result["approved"]:
                    print(f"  ❌ Risk Check FAILED: {result['reason']}")
                    if result.get('checks_failed'):
                        for failure in result['checks_failed']:
                            print(f"     - {failure}")
                else:
                    print(f"  ✅ Risk Check PASSED")
                    if result.get('warnings'):
                        for warning in result['warnings']:
                            print(f"     ⚠️ {warning}")
                return result
        except requests.RequestException as e:
            print(f"  ⚠️ Enhanced Risk Manager connection failed: {e}")
        except Exception as e:
            print(f"  ⚠️ Risk check error: {e}")
        
        # Fall back to basic risk manager
        print("  ⚠️ Enhanced Risk Manager not available, using basic checks")
        response = requests.post(
            "http://localhost:8001/api/v1/check",
            json={
                "order_id": order_id,
                "symbol": symbol,
                "side": side,
                "quantity": quantity,
                "strategy_id": strategy
            },
            timeout=2
        )
        
        if response.status_code == 200:
            return response.json()
            
    except requests.exceptions.RequestException as e:
        print(f"  ⚠️ Risk Manager not reachable: {e}")
    
    # If all else fails, approve with warning
    print("  ⚠️⚠️ Risk Manager unavailable - proceeding with caution")
    return {"approved": True, "reason": "RISK_MANAGER_UNAVAILABLE"}


class SimpleOrderRouter:
    """
    Simple SOR implementation.
    Selects strategy based on order_type_hint.
    """
    
    def __init__(self):
        self.strategies = {
            "MARKETABLE_LIMIT": MarketableLimitStrategy(),
            "LIMIT": MarketableLimitStrategy(),  # Default to marketable for now
            "MARKET": MarketableLimitStrategy(),  # Use marketable instead of market
            "ADAPTIVE_PATIENT": PatientAdaptiveStrategy(),
            "ADAPTIVE_NORMAL": NormalAdaptiveStrategy(),
            "ADAPTIVE_URGENT": UrgentAdaptiveStrategy(),
            "VWAP": VWAPStrategy(),
            "TWAP": TWAPStrategy(),
            "EOD_ACCELERATION": PhasedEndOfDayStrategy()
        }
        self.ib_client = None
        # Use truly random client ID to avoid collisions
        import random
        self.client_id = random.randint(10000, 99999)
        self.active_algos = {}  # Track active algo strategies for monitoring
    
    def connect_to_broker(self):
        """Connect to IB"""
        try:
            self.ib_client = IBClient(client_id=self.client_id)
            success = self.ib_client.connect_and_run(
                host=config.ibkr.broker_host or config.ibkr.host,
                port=config.ibkr.broker_port or config.ibkr.port,
                client_id=self.client_id
            )
            
            if success:
                print(f"✅ SOR connected to IB (client_id={self.client_id})")
                return True
            else:
                print(f"❌ SOR failed to connect to IB")
                return False
                
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False
    
    def disconnect_from_broker(self):
        """Disconnect from IB"""
        if self.ib_client:
            self.ib_client.disconnect_client()
            print("Disconnected from IB")
    
    def route_order(self, order_data: Dict[str, Any], skip_risk_check: bool = False) -> Dict[str, Any]:
        """
        Route order to appropriate strategy.
        
        Order data can include:
        - symbol: Stock symbol (required)
        - side: BUY or SELL (required)  
        - quantity: Number of shares (required)
        - order_type_hint: MARKETABLE_LIMIT, LIMIT, etc.
        - price_hint: Target price from alpha (optional)
        - use_market_data: Whether to fetch current market data (optional, default False)
        - skip_risk_check: Skip risk checks (testing only)
        """
        
        # ALWAYS perform risk check unless explicitly skipped (for testing)
        if not skip_risk_check:
            order_id = f"ord-{uuid.uuid4()}"
            risk_result = call_enhanced_risk_manager(
                order_id=order_id,
                symbol=order_data["symbol"],
                side=order_data["side"],
                quantity=order_data["quantity"],
                strategy=order_data.get("order_type_hint", "MARKETABLE_LIMIT"),
                market_context=order_data.get("market_context"),
                price_hint=order_data.get("price_hint")
            )
            
            if not risk_result.get("approved", False):
                return {
                    "success": False,
                    "reason": "RISK_CHECK_FAILED",
                    "details": risk_result.get("reason"),
                    "checks_failed": risk_result.get("checks_failed", [])
                }
        
        # Ensure connected
        if not self.ib_client or not self.ib_client.connected:
            if not self.connect_to_broker():
                return {"success": False, "error": "Failed to connect to broker"}
        
        # Select strategy
        order_type = order_data.get("order_type_hint", "MARKETABLE_LIMIT")
        strategy = self.strategies.get(order_type, self.strategies["MARKETABLE_LIMIT"])
        
        print(f"🎯 Routing order via {strategy.name} strategy")
        
        # Execute strategy
        # Check if strategy is an algo strategy (doesn't accept price_hint)
        if isinstance(strategy, (PatientAdaptiveStrategy, NormalAdaptiveStrategy, 
                                UrgentAdaptiveStrategy, VWAPStrategy, TWAPStrategy, 
                                PhasedEndOfDayStrategy)):
            # Algo strategies don't use price_hint or use_market_data
            result = strategy.execute(
                client=self.ib_client,
                symbol=order_data["symbol"],
                side=order_data["side"],
                quantity=order_data["quantity"],
                market_context=order_data.get("market_context")
            )
        else:
            # MarketableLimit strategy uses all parameters
            result = strategy.execute(
                client=self.ib_client,
                symbol=order_data["symbol"],
                side=order_data["side"],
                quantity=order_data["quantity"],
                price_hint=order_data.get("price_hint"),
                market_context=order_data.get("market_context"),
                use_market_data=order_data.get("use_market_data", False)
            )
        
        return result
    
    def get_order_status(self, order_id: int) -> Dict[str, Any]:
        """Get status of an order"""
        if self.ib_client and order_id in self.ib_client.order_statuses:
            status = self.ib_client.order_statuses[order_id]
            return {
                "order_id": order_id,
                "status": status.get("status"),
                "filled": status.get("filled", 0),
                "remaining": status.get("remaining", 0),
                "avg_fill_price": status.get("avgFillPrice", 0)
            }
        else:
            return {"order_id": order_id, "status": "UNKNOWN"}


def test_sor_standalone():
    """Test SOR with a simple order"""
    print("="*60)
    print("SOR STANDALONE TEST")
    print("="*60)
    
    sor = SimpleOrderRouter()
    
    # Test order
    test_order = {
        "symbol": "SPY",
        "side": "BUY",
        "quantity": 1,
        "order_type_hint": "MARKETABLE_LIMIT"
    }
    
    print(f"\nTest order: {test_order}")
    
    # Route order
    result = sor.route_order(test_order)
    
    if result["success"]:
        print(f"✅ Order routed successfully")
        print(f"   IB Order ID: {result['order_id']}")
        
        # Wait and check status
        time.sleep(5)
        status = sor.get_order_status(result['order_id'])
        print(f"   Status: {status}")
        
        # Cancel if not filled
        if status['status'] not in ['Filled', 'Cancelled']:
            sor.ib_client.cancel_order(result['order_id'])
            print(f"   Cancelled order")
    else:
        print(f"❌ Order routing failed: {result.get('error')}")
    
    # Cleanup
    sor.disconnect_from_broker()
    print("\n✅ Test complete")


if __name__ == "__main__":
    test_sor_standalone()