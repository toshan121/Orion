#!/usr/bin/env python3
"""
AFTER-HOURS PEGGED ORDER SIMULATOR
Simulates pegged order behavior using dynamic limit orders
Since IB pegged orders don't work in extended hours, we create our own!
"""

import sys
import time
from datetime import datetime
from typing import Dict, Optional

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from services.market_data.alpaca_realtime_prices import get_realtime_price
from ibapi.order import Order

class AfterHoursPeggedSimulator:
    """
    Simulates pegged orders in after-hours using dynamic limit orders
    - Fetches bid/ask quotes
    - Places limit orders at strategic prices
    - Adjusts orders if not filled
    """
    
    def __init__(self, ib_client: IBClient):
        self.client = ib_client
        self.active_orders = {}
        
    def peg_to_midpoint(self, symbol: str, side: str, quantity: int, 
                        max_seconds: int = 60, urgency: str = "NORMAL") -> Dict:
        """
        Simulates PEG MID order using dynamic limits with urgency levels
        Places order at midpoint, adjusts if needed based on urgency
        Urgency: PATIENT, NORMAL, URGENT
        """
        print(f"\n🎯 Simulating PEGGED TO MIDPOINT ({urgency})")
        print(f"   {side} {quantity} {symbol}")
        
        # Get current quotes (simplified for paper trading)
        # In production, fetch real bid/ask
        base_price = self._estimate_price(symbol)
        
        # Adjust initial price and tolerance based on urgency
        if urgency == "PATIENT":
            # Patient: Start conservative, small adjustments
            tolerance = 0.005  # 0.5% tolerance
            adjustment_speed = 0.001  # 0.1% per adjustment
        elif urgency == "URGENT":
            # Urgent: Start aggressive, willing to pay more
            tolerance = 0.02   # 2% tolerance
            adjustment_speed = 0.005  # 0.5% per adjustment
        else:  # NORMAL
            tolerance = 0.01   # 1% tolerance
            adjustment_speed = 0.002  # 0.2% per adjustment
        
        if side == "BUY":
            if urgency == "URGENT":
                # Start slightly above mid for faster fill
                initial_price = base_price * 1.001
            else:
                # Start at mid
                initial_price = base_price
            max_price = base_price * (1 + tolerance)
        else:
            if urgency == "URGENT":
                # Start slightly below mid for faster fill
                initial_price = base_price * 0.999
            else:
                # Start at mid
                initial_price = base_price
            min_price = base_price * (1 - tolerance)
        
        # Create limit order at midpoint
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        order.orderType = "LMT"
        order.lmtPrice = round(initial_price, 2)
        order.outsideRth = True  # WORKS for limit orders!
        order.tif = "GTC"
        order.transmit = True
        
        print(f"   Initial limit: ${order.lmtPrice:.2f}")
        
        # Place and monitor
        return self._execute_with_adjustments(
            symbol, order, max_seconds,
            strategy="MIDPOINT",
            urgency=urgency,
            adjustment_speed=adjustment_speed
        )
    
    def peg_to_primary(self, symbol: str, side: str, quantity: int,
                      offset: float = 0.01, max_seconds: int = 60, urgency: str = "NORMAL") -> Dict:
        """
        Simulates REL order (pegged to bid/ask) with urgency levels
        Places order near bid (buy) or ask (sell)
        Urgency affects offset and adjustment behavior
        """
        print(f"\n🎯 Simulating PEGGED TO PRIMARY ({urgency})")
        print(f"   {side} {quantity} {symbol}")
        
        base_price = self._estimate_price(symbol)
        spread_estimate = 0.02  # Assume 2 cent spread
        
        # Adjust offset based on urgency
        if urgency == "PATIENT":
            # Patient: Stay further from market, wait for better price
            actual_offset = offset * 2  # Double the offset
            adjustment_speed = 0.001
        elif urgency == "URGENT":
            # Urgent: Get closer to market, even cross spread if needed
            actual_offset = -offset * 0.5  # Negative offset to be more aggressive
            adjustment_speed = 0.005
        else:  # NORMAL
            actual_offset = offset
            adjustment_speed = 0.002
        
        if side == "BUY":
            # Peg to bid + offset
            bid_estimate = base_price - spread_estimate/2
            initial_price = bid_estimate + actual_offset
        else:
            # Peg to ask - offset
            ask_estimate = base_price + spread_estimate/2
            initial_price = ask_estimate - actual_offset
        
        # Create limit order
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        order.orderType = "LMT"
        order.lmtPrice = round(initial_price, 2)
        order.outsideRth = True
        order.tif = "GTC"
        order.transmit = True
        
        print(f"   Initial limit: ${order.lmtPrice:.2f}")
        
        return self._execute_with_adjustments(
            symbol, order, max_seconds,
            strategy="PRIMARY",
            urgency=urgency,
            adjustment_speed=adjustment_speed
        )
    
    def aggressive_peg(self, symbol: str, side: str, quantity: int,
                       max_seconds: int = 60, urgency: str = "URGENT") -> Dict:
        """
        Aggressive execution - chase the market
        Places marketable limits that should fill quickly
        Always uses URGENT by default but can be overridden
        """
        print(f"\n🎯 Simulating AGGRESSIVE PEG ({urgency})")
        print(f"   {side} {quantity} {symbol}")
        
        base_price = self._estimate_price(symbol)
        
        # Aggressive pricing based on urgency (even aggressive can have levels)
        if urgency == "URGENT":
            # Most aggressive - cross spread immediately
            cross_amount = 0.003  # 0.3% cross
        elif urgency == "NORMAL":
            # Still aggressive but less so
            cross_amount = 0.002  # 0.2% cross
        else:  # PATIENT (unusual for aggressive but supported)
            # Least aggressive version
            cross_amount = 0.001  # 0.1% cross
        
        adjustment_speed = 0.01  # Fast adjustments for aggressive
        
        if side == "BUY":
            # Pay up to cross spread
            initial_price = base_price * (1 + cross_amount)
        else:
            # Sell down to cross spread
            initial_price = base_price * (1 - cross_amount)
        
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        order.orderType = "LMT"
        order.lmtPrice = round(initial_price, 2)
        order.outsideRth = True
        order.tif = "IOC"  # Immediate or Cancel for aggressive
        order.transmit = True
        
        print(f"   Aggressive limit: ${order.lmtPrice:.2f}")
        
        return self._execute_with_adjustments(
            symbol, order, max_seconds,
            strategy="AGGRESSIVE",
            urgency=urgency,
            adjustment_speed=adjustment_speed
        )
    
    def _execute_with_adjustments(self, symbol: str, order: Order,
                                  max_seconds: int, strategy: str, 
                                  urgency: str = "NORMAL",
                                  adjustment_speed: float = 0.002) -> Dict:
        """Execute order with price adjustments if not filling"""
        
        contract = self.client.create_stock_contract(symbol)
        order_id = self.client.place_order(f"sim_peg_{time.time()}", contract, order)
        
        if not order_id:
            return {'success': False, 'error': 'Failed to place'}
        
        print(f"   📤 Order {order_id} placed")
        
        start = datetime.now()
        filled = 0
        avg_price = 0
        adjustment_count = 0
        
        while (datetime.now() - start).total_seconds() < max_seconds:
            time.sleep(2)
            
            # Check order status
            with self.client.order_status_lock:
                if order_id in self.client.order_statuses:
                    status = self.client.order_statuses[order_id]
                    state = status.get('status')
                    filled = status.get('filled', 0)
                    
                    if isinstance(filled, str):
                        try:
                            filled = float(filled)
                        except (ValueError, TypeError):
                            print(f"   ⚠️ Could not convert filled '{filled}' to float")
                            filled = 0
                    
                    if filled > 0:
                        avg_price = status.get('avgFillPrice', 0)
                        print(f"   ✅ FILLED: {filled} @ ${avg_price:.2f}")
                        return {
                            'success': True,
                            'filled': filled,
                            'avg_price': avg_price,
                            'time': (datetime.now() - start).total_seconds(),
                            'adjustments': adjustment_count
                        }
                    
                    # Adjust price if not filling based on urgency
                    elapsed = (datetime.now() - start).total_seconds()
                    
                    # Adjust more frequently for urgent orders
                    if urgency == "URGENT":
                        adjust_interval = 5  # Every 5 seconds
                    elif urgency == "PATIENT":
                        adjust_interval = 15  # Every 15 seconds
                    else:  # NORMAL
                        adjust_interval = 10  # Every 10 seconds
                    
                    if elapsed > adjust_interval and elapsed % adjust_interval < 2 and state == 'Submitted':
                        adjustment_count += 1
                        self._adjust_order_price(order_id, order, symbol, strategy, adjustment_count, 
                                               urgency, adjustment_speed)
        
        # Cancel if still pending
        try:
            with self.client.order_status_lock:
                if order_id in self.client.order_statuses:
                    status = self.client.order_statuses[order_id]
                    if status.get('status') in ['PreSubmitted', 'Submitted']:
                        self.client.cancel_order(order_id)
                        print(f"   🚫 Cancelled (timeout)")
        except AttributeError:
            print("   ⚠️ Client does not support order cancellation")
        except Exception as e:
            print(f"   ⚠️ Could not cancel order {order_id}: {e}")
        
        return {
            'success': filled > 0,
            'filled': filled,
            'avg_price': avg_price,
            'time': max_seconds,
            'adjustments': adjustment_count
        }
    
    def _adjust_order_price(self, order_id: int, order: Order, symbol: str,
                           strategy: str, adjustment_num: int,
                           urgency: str = "NORMAL",
                           adjustment_speed: float = 0.002):
        """Adjust order price to increase fill probability based on urgency"""
        
        print(f"   📊 Adjusting price (adjustment #{adjustment_num}, urgency: {urgency})")
        
        # Cancel current order
        try:
            self.client.cancel_order(order_id)
            time.sleep(1)
        except AttributeError:
            print(f"   ⚠️ Client does not support order cancellation")
        except Exception as e:
            print(f"   ⚠️ Could not cancel order {order_id} for adjustment: {e}")
        
        # Calculate adjustment amount based on urgency and strategy
        base_adjustment = order.lmtPrice * adjustment_speed
        
        # Adjust price based on strategy and urgency
        if strategy == "MIDPOINT":
            # Move toward market at speed based on urgency
            if order.action == "BUY":
                order.lmtPrice += base_adjustment * adjustment_num
            else:
                order.lmtPrice -= base_adjustment * adjustment_num
        elif strategy == "PRIMARY":
            # Improve price more aggressively
            if order.action == "BUY":
                order.lmtPrice += base_adjustment * 2
            else:
                order.lmtPrice -= base_adjustment * 2
        elif strategy == "AGGRESSIVE":
            # Most aggressive adjustments
            if order.action == "BUY":
                order.lmtPrice += base_adjustment * 3
            else:
                order.lmtPrice -= base_adjustment * 3
        
        # CRITICAL: Round to proper tick size (0.01 for stocks)
        order.lmtPrice = round(order.lmtPrice, 2)
        
        print(f"   New limit: ${order.lmtPrice:.2f}")
        
        # Place modified order with CORRECT symbol
        contract = self.client.create_stock_contract(symbol)
        new_order_id = self.client.place_order(f"adjusted_{time.time()}", contract, order)
        
        # Update tracking
        return new_order_id
    
    def _estimate_price(self, symbol: str) -> float:
        """Get real-time price for symbol using Alpaca data"""
        # First try to get real-time price from Alpaca
        try:
            price = get_realtime_price(symbol)
            if price and price > 0:
                print(f"   📊 Got real-time price for {symbol}: ${price:.2f}")
                return price
        except Exception as e:
            print(f"   ⚠️ Alpaca price fetch failed: {e}")
        
        # Then try to get from IB (delayed)
        try:
            price = self.client.get_last_price(symbol, timeout=2)
            if price and price > 0:
                print(f"   📊 Got IB price for {symbol}: ${price:.2f}")
                return price
        except AttributeError:
            print(f"   ⚠️ Client does not support get_last_price")
        except TimeoutError:
            print(f"   ⚠️ Timeout getting IB price for {symbol}")
        except Exception as e:
            print(f"   ⚠️ Could not get IB price for {symbol}: {e}")
        
        # Last resort - use defaults (should rarely happen now)
        defaults = {
            'SPY': 637.0,
            'QQQ': 575.0,
            'AAPL': 221.0,
            'ARCC': 22.5,
            'STAG': 36.0,
        }
        
        price = defaults.get(symbol, 100.0)
        print(f"   ⚠️ Using fallback price for {symbol}: ${price:.2f}")
        return price


def test_afterhours_simulator():
    """Test the after-hours pegged simulator"""
    
    print("\n" + "="*60)
    print("🚀 AFTER-HOURS PEGGED ORDER SIMULATOR")
    print("   Using dynamic limits to simulate pegged behavior")
    print("="*60)
    
    # Connect
    client = IBClient()
    try:
        client.connect_and_run("127.0.0.1", 4001, 7)
    except ConnectionRefusedError:
        print("❌ Connection refused - is IB Gateway running on port 4001?")
        return
    except TimeoutError:
        print("❌ Connection timeout - check IB Gateway settings")
        return
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return
    
    if not client.connected:
        return
    
    print("✅ Connected")
    
    # Create simulator
    simulator = AfterHoursPeggedSimulator(client)
    
    # Test 1: Midpoint peg
    result1 = simulator.peg_to_midpoint("SPY", "SELL", 1, max_seconds=30)
    print(f"\nMidpoint result: {result1}")
    
    time.sleep(2)
    
    # Test 2: Primary peg
    result2 = simulator.peg_to_primary("SPY", "SELL", 1, offset=0.01, max_seconds=30)
    print(f"\nPrimary result: {result2}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Simulation complete!")
    
    print("\n💡 This approach WORKS in after-hours because:")
    print("  - Uses simple limit orders (supported in extended hours)")
    print("  - Dynamically adjusts prices to simulate pegging")
    print("  - Can fetch real-time quotes and adjust accordingly")

if __name__ == "__main__":
    test_afterhours_simulator()