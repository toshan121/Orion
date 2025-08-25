#!/usr/bin/env python3
"""
SMART EXECUTOR
Simple, clean implementation of pegged orders for afterhours
No overengineering - just what works
"""

import sys
import time
from datetime import datetime
from typing import Dict, Optional
from zoneinfo import ZoneInfo

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from ibapi.order import Order


class SmartExecutor:
    """
    Clean, simple executor using pegged orders
    Auto-cleanup, no hanging orders
    """
    
    def __init__(self, ib_client: IBClient):
        self.client = ib_client
        self.et_tz = ZoneInfo("America/New_York")
        
    def buy_smart(self, symbol: str, quantity: int, urgency: str = 'NORMAL', 
                  max_seconds: int = 60) -> Dict:
        """
        Smart buy with auto-adjustment and cleanup
        
        Args:
            symbol: Stock symbol
            quantity: Shares to buy
            urgency: 'PASSIVE', 'NORMAL', or 'AGGRESSIVE'
            max_seconds: Max time before cancel (default 60s)
        """
        
        # Get a reasonable max price (10% above expected)
        max_price = self._get_max_price(symbol, 'BUY', buffer=0.10)
        
        # Create appropriate order based on urgency
        if urgency == 'PASSIVE':
            # Add liquidity - sit at midpoint
            order = self._create_midpoint_peg(quantity, max_price)
            strategy = "MIDPOINT"
        elif urgency == 'AGGRESSIVE':
            # Chase the ask
            order = self._create_aggressive_peg('BUY', quantity, max_price)
            strategy = "CHASE ASK"
        else:  # NORMAL
            # Peg to bid with small improvement
            order = self._create_passive_peg('BUY', quantity, max_price, offset=0.01)
            strategy = "IMPROVE BID"
        
        print(f"\n💰 BUY {quantity} {symbol} ({urgency})")
        print(f"   Strategy: {strategy}")
        print(f"   Max price: ${max_price:.2f}")
        print(f"   Timeout: {max_seconds}s")
        
        # Execute with auto-cleanup
        return self._execute_with_cleanup(symbol, order, max_seconds)
    
    def sell_smart(self, symbol: str, quantity: int, urgency: str = 'NORMAL',
                   max_seconds: int = 60) -> Dict:
        """Smart sell with auto-adjustment and cleanup"""
        
        # Get a reasonable min price (2% below market for safety)
        min_price = self._get_max_price(symbol, 'SELL', buffer=0.02)
        
        # Create appropriate order based on urgency
        if urgency == 'PASSIVE':
            order = self._create_midpoint_peg(quantity, min_price, side='SELL')
            strategy = "MIDPOINT"
        elif urgency == 'AGGRESSIVE':
            order = self._create_aggressive_peg('SELL', quantity, min_price)
            strategy = "CHASE BID"
        else:  # NORMAL
            order = self._create_passive_peg('SELL', quantity, min_price, offset=0.01)
            strategy = "IMPROVE BID"  # SELL should improve BID, not ASK!
        
        print(f"\n💸 SELL {quantity} {symbol} ({urgency})")
        print(f"   Strategy: {strategy}")
        print(f"   Min price: ${min_price:.2f}")
        print(f"   Timeout: {max_seconds}s")
        
        return self._execute_with_cleanup(symbol, order, max_seconds)
    
    def _create_midpoint_peg(self, quantity: int, limit_price: float, 
                            side: str = 'BUY') -> Order:
        """Create order pegged to midpoint (adds liquidity)"""
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        order.orderType = "PEG MID"
        order.lmtPrice = limit_price
        order.auxPrice = 0.0  # No offset from mid
        order.outsideRth = True  # Afterhours enabled
        order.tif = "GTC"  # Good Till Cancelled - works in extended hours
        order.transmit = True
        return order
    
    def _create_aggressive_peg(self, side: str, quantity: int, 
                              limit_price: float) -> Order:
        """Create order that chases the market (takes liquidity)"""
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        order.orderType = "REL"
        order.lmtPrice = limit_price  # Safety cap
        # For aggressive (take liquidity):
        if side == 'BUY':
            # BUY: Match or exceed ASK
            order.auxPrice = 0.01  # Positive = pay above ask (aggressive)
        else:
            # SELL: Match or undercut BID
            order.auxPrice = -0.01  # Negative = sell below bid (aggressive)
        order.outsideRth = True
        order.tif = "GTC"  # Good Till Cancelled - works in extended hours
        order.transmit = True
        return order
    
    def _create_passive_peg(self, side: str, quantity: int, 
                           limit_price: float, offset: float = 0.01) -> Order:
        """Create order pegged to improve price passively"""
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        order.orderType = "REL"
        order.lmtPrice = limit_price
        # REL orders peg to the OPPOSITE side:
        # BUY REL pegs to ASK, SELL REL pegs to BID
        # For passive (add liquidity, get better price):
        if side == 'BUY':
            # BUY: Peg below ASK for better price
            order.auxPrice = -offset  # Negative = below ask
        else:
            # SELL: Peg above BID for better price  
            order.auxPrice = offset  # Positive = above bid
        order.outsideRth = True
        order.tif = "GTC"  # Good Till Cancelled - works in extended hours
        order.transmit = True
        return order
    
    def _get_max_price(self, symbol: str, side: str, buffer: float = 0.10) -> float:
        """Get a reasonable limit price with buffer"""
        
        # Try to get last price from IB
        last_price = None
        try:
            last_price = self.client.get_last_price(symbol, timeout=3)
        except AttributeError:
            logger.warning(f"Client does not support get_last_price for {symbol}")
        except TimeoutError:
            logger.warning(f"Timeout getting price for {symbol}")
        except Exception as e:
            logger.warning(f"Could not get price for {symbol}: {e}")
        
        if not last_price:
            # Use defaults (updated 2025-08-08)
            defaults = {
                'SPY': 637.0, 'QQQ': 569.0, 'AAPL': 221.0,
                'TSLA': 320.0, 'NVDA': 131.0
            }
            last_price = defaults.get(symbol, 100.0)
        
        # Apply buffer
        if side == 'BUY':
            return round(last_price * (1 + abs(buffer)), 2)
        else:
            return round(last_price * (1 - abs(buffer)), 2)
    
    def _execute_with_cleanup(self, symbol: str, order: Order, 
                             max_seconds: int) -> Dict:
        """Execute order with guaranteed cleanup"""
        
        # Create contract
        contract = self.client.create_stock_contract(symbol)
        
        # Place order
        order_id = self.client.place_order(f"smart_{datetime.now()}", contract, order)
        
        if not order_id:
            return {'success': False, 'error': 'Failed to place'}
        
        print(f"   📤 Order {order_id} placed (type: {type(order_id)})")
        
        # Wait for fill or timeout
        start = datetime.now()
        filled = 0
        avg_price = 0
        final_status = 'Unknown'
        
        # Start monitoring immediately without blocking
        print(f"   🔍 Starting to monitor order {order_id}...")
        
        # Small initial wait to let IB process
        time.sleep(0.2)  # Minimal wait
        
        check_count = 0
        print(f"   📍 About to enter loop. Time elapsed: {(datetime.now() - start).total_seconds():.1f}s")
        print(f"   ⏱️ Max seconds: {max_seconds}")
        
        while True:  # Changed to infinite loop with explicit break conditions
            elapsed = (datetime.now() - start).total_seconds()
            
            # Check timeout FIRST
            if elapsed >= max_seconds:
                print(f"   ⏰ Timeout reached at {elapsed:.1f}s")
                break
                
            check_count += 1
            
            # Debug every iteration for first 10
            print(f"   🔄 Iteration {check_count} at {elapsed:.1f}s (max: {max_seconds}s)")
            
            # DEBUG: First iteration check
            if check_count == 1:
                print(f"   ✅ Loop entered! Checking for order {order_id} (type: {type(order_id)})")
                # Thread-safe read of order_statuses
                with self.client.order_status_lock:
                    keys = list(self.client.order_statuses.keys())
                print(f"   📋 Available orders: {keys}")
                # Debug: Check types of keys
                if keys:
                    for k in keys:
                        print(f"      Key {k} has type {type(k)}")
            
            # DEBUG: Show what's in order_statuses every 5 checks or in first few
            if check_count <= 3 or check_count % 5 == 0:
                elapsed = (datetime.now() - start).total_seconds()
                with self.client.order_status_lock:
                    num_orders = len(self.client.order_statuses)
                    has_our_order = order_id in self.client.order_statuses
                print(f"   ⏱️ Check #{check_count} at {elapsed:.1f}s: {num_orders} orders, our order present: {has_our_order}")
            
            # CRITICAL: Check if our order exists in statuses (thread-safe)
            try:
                with self.client.order_status_lock:
                    if order_id in self.client.order_statuses:
                        status = self.client.order_statuses[order_id].copy()  # Copy to avoid holding lock
                    else:
                        status = None
            except Exception as e:
                print(f"   ❌ ERROR accessing order_statuses: {e}")
                status = None
            
            if status:
                final_status = status.get('status', 'Unknown')
                filled = status.get('filled', 0)
                
                # Convert if string
                if isinstance(filled, str):
                    try:
                        filled = float(filled)
                    except (ValueError, TypeError):
                        logger.warning(f"Could not convert filled quantity '{filled}' to float")
                        filled = 0
                
                if filled > 0:
                    avg_price = status.get('avgFillPrice', 0)
                    print(f"   ✅ Filled {filled} @ ${avg_price:.2f}")
                    
                    if filled >= order.totalQuantity:
                        return {
                            'success': True,
                            'filled': filled,
                            'avg_price': avg_price,  # Fixed: was 'price', now 'avg_price'
                            'time': (datetime.now() - start).total_seconds()
                        }
                
                if final_status in ['Cancelled', 'Inactive', 'Filled']:  # Added 'Filled' status!
                    if final_status == 'Filled':
                        # CRITICAL: Order filled but we might not have gotten avg_price yet
                        avg_price = status.get('avgFillPrice', 0)
                        return {
                            'success': True,
                            'filled': filled if filled > 0 else order.totalQuantity,
                            'avg_price': avg_price,
                            'time': (datetime.now() - start).total_seconds()
                        }
                    break
            
            print(f"   💤 About to sleep at iteration {check_count}")
            time.sleep(0.1)  # Short sleep to avoid blocking
            print(f"   👁️ Woke up from sleep at iteration {check_count}")
        
        # CLEANUP - NO HANGING ORDERS!
        if final_status in ['PreSubmitted', 'Submitted']:
            try:
                self.client.cancel_order(order_id)
                print(f"   🚫 Cancelled (timeout)")
            except AttributeError:
                logger.warning("Client does not support order cancellation")
            except Exception as e:
                logger.warning(f"Could not cancel timed-out order {order_id}: {e}")
        
        return {
            'success': filled > 0,
            'filled': filled,
            'avg_price': avg_price if filled > 0 else 0,  # Fixed: was 'price', now 'avg_price'
            'time': (datetime.now() - start).total_seconds(),
            'status': final_status
        }


def test_smart_executor():
    """Quick test of smart executor"""
    
    print("\n" + "="*60)
    print("🧪 TESTING SMART EXECUTOR")
    print("="*60)
    
    # Connect
    client = IBClient()
    try:
        client.connect_and_run("127.0.0.1", 4001, 1)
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
    
    print(f"✅ Connected")
    
    # Create executor
    executor = SmartExecutor(client)
    
    # Test 1: Passive buy (add liquidity)
    result1 = executor.buy_smart('SPY', 1, urgency='PASSIVE', max_seconds=30)
    print(f"\nPassive result: {result1}")
    
    time.sleep(2)
    
    # Test 2: Aggressive buy (must fill)
    result2 = executor.buy_smart('SPY', 1, urgency='AGGRESSIVE', max_seconds=30)
    print(f"\nAggressive result: {result2}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Done!")
    
    return [result1, result2]


if __name__ == "__main__":
    test_smart_executor()