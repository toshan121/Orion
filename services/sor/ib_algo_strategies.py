#!/usr/bin/env python3
"""
IB Algorithm Trading Strategies
Implements IB's native algos: Adaptive, VWAP, TWAP, etc.
Each strategy can be used standalone or composed into complex strategies.
"""

import sys
import time
import uuid
from typing import Dict, Any, Optional, Callable
from datetime import datetime, timedelta
from abc import ABC, abstractmethod

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from shared.config import config


class AlgoStrategy(ABC):
    """Base class for all algo strategies"""
    
    def __init__(self, name: str):
        self.name = name
        self.order_id = None
        self.start_time = None
        self.fills = []
        self.status_callback = None
        
    @abstractmethod
    def execute(self, client: IBClient, symbol: str, side: str, quantity: int, 
                market_context: Dict = None) -> Dict[str, Any]:
        """Execute the strategy"""
        pass
    
    def monitor_fills(self, client: IBClient) -> Dict[str, Any]:
        """Monitor fill progress"""
        if self.order_id and self.order_id in client.order_statuses:
            status = client.order_statuses[self.order_id]
            return {
                "order_id": self.order_id,
                "status": status.get("status"),
                "filled": status.get("filled", 0),
                "remaining": status.get("remaining", 0),
                "avg_fill_price": status.get("avgFillPrice", 0),
                "elapsed_seconds": (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
            }
        return {"status": "UNKNOWN"}
    
    def cancel_order(self, client: IBClient) -> bool:
        """Cancel the current order"""
        if self.order_id:
            client.cancel_order(self.order_id)
            return True
        return False


class AdaptiveAlgoStrategy(AlgoStrategy):
    """
    IB Adaptive Algo - Automatically adjusts urgency based on market conditions.
    Urgency levels: Patient, Normal, Urgent
    """
    
    def __init__(self, urgency: str = "Normal"):
        super().__init__(f"Adaptive_{urgency}")
        self.urgency = urgency
        
    def execute(self, client: IBClient, symbol: str, side: str, quantity: int, 
                market_context: Dict = None) -> Dict[str, Any]:
        """Execute Adaptive algo order with price protection"""
        try:
            # Create contract
            contract = client.create_stock_contract(symbol)
            
            # Create Adaptive order (using priority parameter)
            order = client.create_adaptive_order(side, quantity, self.urgency)
            
            # ADD PRICE CAP for protection
            if market_context:
                bid = market_context.get("bid", 0)
                ask = market_context.get("ask", 0)
                last = market_context.get("last_price", 0)
                spread = ask - bid if bid and ask else 0
                
                # Get TWS delayed price if available
                tws_bid = bid
                tws_ask = ask
                if market_context.get("tws_delayed_price"):
                    # Use actual delayed prices that TWS sees
                    tws_bid = market_context["tws_delayed_price"].get("bid", bid)
                    tws_ask = market_context["tws_delayed_price"].get("ask", ask)
                    print(f"  Using TWS delayed prices: Bid ${tws_bid:.2f} Ask ${tws_ask:.2f}")
                    print(f"  Real-time prices: Bid ${bid:.2f} Ask ${ask:.2f}")
                    # Use TWS prices for calculation
                    bid = tws_bid
                    ask = tws_ask
                
                # Calculate price cap based on urgency and market
                # If we have actual delayed prices, use smaller tolerances
                # If not, use larger tolerances to account for unknown delay
                
                if market_context.get("tws_delayed_price"):
                    # We know exact TWS prices, use tighter tolerances
                    if side == "BUY":
                        if self.urgency == "Patient":
                            max_price = ask * 1.02   # 2% above TWS ask
                        elif self.urgency == "Normal":
                            max_price = ask * 1.03   # 3% above TWS ask
                        else:  # Urgent
                            max_price = ask * 1.05   # 5% above TWS ask
                else:
                    # No delayed price, use original aggressive caps with adjustment
                    delay_adjustment = 1.02  # 2% extra for unknown delay
                    if side == "BUY":
                        if self.urgency == "Patient":
                            max_price = ask * 1.03 * delay_adjustment   # 5% total above ask
                        elif self.urgency == "Normal":
                            max_price = ask * 1.05 * delay_adjustment   # 7% total above ask
                        else:  # Urgent
                            max_price = ask * 1.08 * delay_adjustment   # 10% total above ask
                
                if side == "BUY":
                    
                    order.lmtPrice = round(max_price, 2)
                    print(f"  Price cap: ${order.lmtPrice:.2f} (Ask: ${ask:.2f})")
                else:  # SELL
                    # For sell orders, floor at bid - tolerance
                    if market_context.get("tws_delayed_price"):
                        # We know exact TWS prices, use tighter tolerances
                        if self.urgency == "Patient":
                            min_price = bid * 0.98   # 2% below TWS bid
                        elif self.urgency == "Normal":
                            min_price = bid * 0.97   # 3% below TWS bid
                        else:  # Urgent
                            min_price = bid * 0.95   # 5% below TWS bid
                    else:
                        # No delayed price, use original aggressive floors with adjustment
                        if self.urgency == "Patient":
                            min_price = bid * 0.97 / delay_adjustment   # 5% total below bid
                        elif self.urgency == "Normal":
                            min_price = bid * 0.95 / delay_adjustment   # 7% total below bid
                        else:  # Urgent
                            min_price = bid * 0.92 / delay_adjustment   # 10% total below bid
                    
                    order.lmtPrice = round(min_price, 2)
                    print(f"  Price floor: ${order.lmtPrice:.2f} (Bid: ${bid:.2f})")
                
                print(f"  Market: Bid ${bid:.2f} Ask ${ask:.2f} Spread ${spread:.2f}")
            else:
                # No market context - use conservative default
                print("  ⚠️ No market context - using market order (risky!)")
            
            # Place order
            parent_id = f"adaptive-{uuid.uuid4()}"
            self.order_id = client.place_order(parent_id, contract, order)
            self.start_time = datetime.now()
            
            print(f"📊 Adaptive ({self.urgency}): {symbol} {side} x{quantity}")
            print(f"   Order ID: {self.order_id}")
            
            return {
                "success": True,
                "strategy": self.name,
                "order_id": self.order_id,
                "parent_id": parent_id,
                "symbol": symbol,
                "side": side,
                "quantity": quantity,
                "urgency": self.urgency,
                "start_time": self.start_time.isoformat()
            }
            
        except Exception as e:
            print(f"❌ Adaptive algo failed: {e}")
            return {
                "success": False,
                "strategy": self.name,
                "error": str(e)
            }


class PatientAdaptiveStrategy(AdaptiveAlgoStrategy):
    """Patient Adaptive - Waits for favorable prices, minimal market impact"""
    def __init__(self):
        super().__init__("Patient")


class NormalAdaptiveStrategy(AdaptiveAlgoStrategy):
    """Normal Adaptive - Balanced between speed and price"""
    def __init__(self):
        super().__init__("Normal")


class UrgentAdaptiveStrategy(AdaptiveAlgoStrategy):
    """Urgent Adaptive - Prioritizes completion over price"""
    def __init__(self):
        super().__init__("Urgent")


class VWAPStrategy(AlgoStrategy):
    """
    VWAP (Volume Weighted Average Price) Strategy
    Aims to match or beat the day's VWAP
    """
    
    def __init__(self, start_time: Optional[str] = None, end_time: Optional[str] = None,
                 max_participation: float = 0.10):
        super().__init__("VWAP")
        # Use full datetime with timezone for IB to avoid warnings
        now = datetime.now()
        self.start_time_str = start_time or f"{now.strftime('%Y%m%d')} 09:30:00 US/Eastern"
        self.end_time_str = end_time or f"{now.strftime('%Y%m%d')} 16:00:00 US/Eastern"
        self.max_participation = max_participation  # Max % of volume
        
    def execute(self, client: IBClient, symbol: str, side: str, quantity: int, 
                market_context: Dict = None) -> Dict[str, Any]:
        """Execute VWAP algo order"""
        try:
            from ibapi.tag_value import TagValue
            
            # Create contract
            contract = client.create_stock_contract(symbol)
            
            # Create VWAP order
            order = client.create_limit_order(side, quantity, 0)  # Price will be determined by algo
            order.algoStrategy = "Vwap"
            order.algoParams = []
            order.algoParams.append(TagValue("startTime", self.start_time_str))
            order.algoParams.append(TagValue("endTime", self.end_time_str))
            order.algoParams.append(TagValue("allowPastEndTime", "1"))
            
            # ADD PARTICIPATION RATE LIMIT
            order.algoParams.append(TagValue("maxPctVol", str(self.max_participation)))
            
            # ADD PRICE CAP if market context available
            if market_context:
                bid = market_context.get("bid", 0)
                ask = market_context.get("ask", 0)
                if side == "BUY" and ask > 0:
                    order.lmtPrice = round(ask * 1.02, 2)  # 2% above ask max
                elif side == "SELL" and bid > 0:
                    order.lmtPrice = round(bid * 0.98, 2)  # 2% below bid min
            
            # Check time to close
            now = datetime.now()
            close_time = datetime.strptime(f"{now.date()} 16:00:00", "%Y-%m-%d %H:%M:%S")
            minutes_to_close = (close_time - now).total_seconds() / 60
            
            if minutes_to_close < 60:
                print(f"   ⚠️ WARNING: Only {minutes_to_close:.0f} minutes for VWAP execution")
                if minutes_to_close < 30:
                    print(f"   ⚠️ Consider using more aggressive strategy")
            
            # Place order
            parent_id = f"vwap-{uuid.uuid4()}"
            self.order_id = client.place_order(parent_id, contract, order)
            self.start_time = datetime.now()
            
            print(f"📈 VWAP: {symbol} {side} x{quantity}")
            print(f"   Time window: {self.start_time_str} - {self.end_time_str}")
            
            return {
                "success": True,
                "strategy": self.name,
                "order_id": self.order_id,
                "parent_id": parent_id,
                "symbol": symbol,
                "side": side,
                "quantity": quantity
            }
            
        except Exception as e:
            print(f"❌ VWAP algo failed: {e}")
            return {"success": False, "error": str(e)}


class TWAPStrategy(AlgoStrategy):
    """
    TWAP (Time Weighted Average Price) Strategy
    Splits order evenly over time period
    """
    
    def __init__(self, duration_minutes: int = 60, max_participation: float = 0.10):
        super().__init__("TWAP")
        self.duration_minutes = duration_minutes
        self.max_participation = max_participation
        
    def execute(self, client: IBClient, symbol: str, side: str, quantity: int, 
                market_context: Dict = None) -> Dict[str, Any]:
        """Execute TWAP algo order"""
        try:
            from ibapi.tag_value import TagValue
            
            # Create contract
            contract = client.create_stock_contract(symbol)
            
            # Create TWAP order
            order = client.create_limit_order(side, quantity, 0)
            order.algoStrategy = "Twap"
            order.algoParams = []
            
            # Calculate end time with proper timezone
            from datetime import timezone
            end_time = datetime.now() + timedelta(minutes=self.duration_minutes)
            # Use explicit timezone format for IB
            order.algoParams.append(TagValue("endTime", end_time.strftime("%Y%m%d %H:%M:%S US/Eastern")))
            order.algoParams.append(TagValue("allowPastEndTime", "1"))
            
            # TWAP doesn't use maxPctVol - that's for VWAP
            # TWAP just splits evenly over time
            
            # ADD PRICE CAP if market context available
            if market_context:
                bid = market_context.get("bid", 0)
                ask = market_context.get("ask", 0)
                if side == "BUY" and ask > 0:
                    order.lmtPrice = round(ask * 1.02, 2)  # 2% above ask max
                elif side == "SELL" and bid > 0:
                    order.lmtPrice = round(bid * 0.98, 2)  # 2% below bid min
            
            # Check for lunch hour
            current_hour = datetime.now().hour
            if 12 <= current_hour <= 13:
                print(f"   ⚠️ WARNING: Lunch hour - expect lower liquidity")
            
            # Place order
            parent_id = f"twap-{uuid.uuid4()}"
            self.order_id = client.place_order(parent_id, contract, order)
            self.start_time = datetime.now()
            
            print(f"⏱️ TWAP: {symbol} {side} x{quantity}")
            print(f"   Duration: {self.duration_minutes} minutes")
            
            return {
                "success": True,
                "strategy": self.name,
                "order_id": self.order_id,
                "parent_id": parent_id,
                "symbol": symbol,
                "side": side,
                "quantity": quantity,
                "duration_minutes": self.duration_minutes
            }
            
        except Exception as e:
            print(f"❌ TWAP algo failed: {e}")
            return {"success": False, "error": str(e)}


class PhasedEndOfDayStrategy(AlgoStrategy):
    """
    Phased End-of-Day Strategy
    Orchestrates multiple Adaptive algos based on time and fill rate.
    
    Phases:
    1. T-30min to T-5min: Patient Adaptive
    2. T-5min to T-1min: Normal Adaptive (if not filled)
    3. T-1min to Close: Urgent Adaptive (if still not filled)
    """
    
    def __init__(self, target_close_time: str = "16:00:00"):
        super().__init__("PhasedEOD")
        self.target_close_time = target_close_time
        self.current_phase = None
        self.phase_strategies = {
            "patient": PatientAdaptiveStrategy(),
            "normal": NormalAdaptiveStrategy(),
            "urgent": UrgentAdaptiveStrategy()
        }
        self.current_strategy = None
        self.phase_history = []
        
        # Store order details for transitions
        self.symbol = None
        self.side = None
        self.original_quantity = 0
        
    def execute(self, client: IBClient, symbol: str, side: str, quantity: int, 
                market_context: Dict = None) -> Dict[str, Any]:
        """Execute phased strategy"""
        try:
            # Store order details for later transitions
            self.symbol = symbol
            self.side = side
            self.original_quantity = quantity
            
            # Calculate time to close
            now = datetime.now()
            close_time = datetime.strptime(
                f"{now.date()} {self.target_close_time}", 
                "%Y-%m-%d %H:%M:%S"
            )
            minutes_to_close = (close_time - now).total_seconds() / 60
            
            print(f"🎯 Phased EOD Strategy: {symbol} {side} x{quantity}")
            print(f"   Minutes to close: {minutes_to_close:.1f}")
            
            # Determine initial phase
            if minutes_to_close > 30:
                print("   ⚠️ More than 30 minutes to close - starting with Patient")
                self.current_phase = "patient"
            elif minutes_to_close > 5:
                self.current_phase = "patient"
                print("   Phase 1: Patient (T-30min to T-5min)")
            elif minutes_to_close > 1:
                self.current_phase = "normal"
                print("   Phase 2: Normal (T-5min to T-1min)")
            else:
                self.current_phase = "urgent"
                print("   Phase 3: Urgent (T-1min to close)")
            
            # Execute initial phase
            self.current_strategy = self.phase_strategies[self.current_phase]
            result = self.current_strategy.execute(client, symbol, side, quantity, market_context)
            
            if result["success"]:
                self.order_id = result["order_id"]
                self.start_time = datetime.now()
                self.phase_history.append({
                    "phase": self.current_phase,
                    "start_time": self.start_time.isoformat(),
                    "order_id": self.order_id
                })
                
                result["phase"] = self.current_phase
                result["minutes_to_close"] = minutes_to_close
                result["phase_history"] = self.phase_history
            
            return result
            
        except Exception as e:
            print(f"❌ Phased strategy failed: {e}")
            return {"success": False, "error": str(e)}
    
    def check_and_transition(self, client: IBClient) -> Optional[Dict]:
        """
        Check if we need to transition to next phase.
        Returns transition info if phase changed, None otherwise.
        """
        if not self.order_id:
            return None
        
        # Get current fill status
        status = self.monitor_fills(client)
        
        # Check if order is complete
        if status.get("status") in ["Filled", "Cancelled", "Rejected"]:
            return {"complete": True, "final_status": status}
        
        # Calculate time to close
        now = datetime.now()
        close_time = datetime.strptime(
            f"{now.date()} {self.target_close_time}", 
            "%Y-%m-%d %H:%M:%S"
        )
        minutes_to_close = (close_time - now).total_seconds() / 60
        
        # Determine if phase transition needed (PROGRESS-BASED)
        filled_qty = status.get("filled", 0)
        total_qty = filled_qty + status.get("remaining", 0)
        fill_rate = filled_qty / total_qty if total_qty > 0 else 0
        
        new_phase = None
        
        # SMART TRANSITIONS: Consider both time AND progress
        if self.current_phase == "patient":
            if fill_rate > 0.90:
                # Almost done, no need to transition
                print(f"   {fill_rate*100:.0f}% filled - staying Patient")
            elif minutes_to_close <= 5:
                if fill_rate < 0.50:
                    # Poor progress, need to be more aggressive
                    new_phase = "normal"
                    print(f"⏰ Transitioning to NORMAL (T-5min, only {fill_rate*100:.0f}% filled)")
                else:
                    print(f"   {fill_rate*100:.0f}% filled - staying Patient for now")
        
        elif self.current_phase == "normal":
            if fill_rate > 0.95:
                # Almost done, no need to transition
                print(f"   {fill_rate*100:.0f}% filled - staying Normal")
            elif minutes_to_close <= 1:
                if fill_rate < 0.80:
                    # Need urgency to complete
                    new_phase = "urgent"
                    print(f"⏰ Transitioning to URGENT (T-1min, only {fill_rate*100:.0f}% filled)")
                else:
                    print(f"   {fill_rate*100:.0f}% filled - staying Normal")
        
        if new_phase and new_phase != self.current_phase:
            # Cancel current order
            filled_qty = status.get("filled", 0)
            remaining_qty = status.get("remaining", 0)
            
            print(f"   Filled so far: {filled_qty}/{filled_qty + remaining_qty}")
            
            if remaining_qty > 0:
                # Save old phase before transition
                old_phase = self.current_phase
                
                # Cancel current order
                self.current_strategy.cancel_order(client)
                
                # Wait for cancel confirmation
                time.sleep(0.5)
                
                # Start new phase with remaining quantity
                self.current_phase = new_phase
                self.current_strategy = self.phase_strategies[new_phase]
                
                # Use stored order details instead of getting from status
                result = self.current_strategy.execute(
                    client, 
                    self.symbol,  # Use stored symbol
                    self.side,    # Use stored side
                    remaining_qty,
                    market_context=None  # Could pass updated market context
                )
                
                if result["success"]:
                    self.order_id = result["order_id"]
                    self.phase_history.append({
                        "phase": new_phase,
                        "start_time": datetime.now().isoformat(),
                        "order_id": self.order_id,
                        "previous_filled": filled_qty
                    })
                    
                    return {
                        "transitioned": True,
                        "from_phase": old_phase,  # Use saved old phase!
                        "to_phase": new_phase,
                        "filled_qty": filled_qty,
                        "remaining_qty": remaining_qty,
                        "new_order_id": self.order_id
                    }
        
        return None


def test_adaptive_algos():
    """Test different Adaptive algo urgencies"""
    print("="*60)
    print("ADAPTIVE ALGO TEST")
    print("="*60)
    
    # Test different urgencies
    strategies = [
        PatientAdaptiveStrategy(),
        NormalAdaptiveStrategy(),
        UrgentAdaptiveStrategy()
    ]
    
    for strategy in strategies:
        print(f"\nTesting {strategy.name}:")
        print(f"Expected behavior: {strategy.urgency}")
        
        if strategy.urgency == "Patient":
            print("  → Minimal market impact, waits for favorable prices")
            print("  → May not complete if market moves away")
        elif strategy.urgency == "Normal":
            print("  → Balanced approach")
            print("  → Moderate aggression to ensure completion")
        else:  # Urgent
            print("  → Prioritizes completion over price")
            print("  → Will cross spread aggressively if needed")
    
    print("\n✅ Adaptive strategies ready for use")


if __name__ == "__main__":
    test_adaptive_algos()