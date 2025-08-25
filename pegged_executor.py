#!/usr/bin/env python3
"""
PEGGED ORDER EXECUTOR
Sophisticated algo execution using pegged orders for afterhours
Two strategies: Add liquidity (MIDPRICE) or aggressive fill (REL)
"""

import sys
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from enum import Enum
from zoneinfo import ZoneInfo

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from ibapi.order import Order
from ibapi.contract import Contract
from lifecycle_monitor import LifecycleMonitor


class PegStrategy(Enum):
    """Pegging strategies"""
    ADD_LIQUIDITY = "MIDPRICE"  # Peg to midpoint - add liquidity
    MUST_FILL = "REL"  # Relative peg - chase the market
    PASSIVE_BID = "PASSIVE_REL"  # Peg to same side (bid for buy)


class PeggedExecutor:
    """
    Advanced order execution using pegged orders
    Replacement for split-and-chase approach
    """
    
    def __init__(self, ib_client: IBClient):
        self.client = ib_client
        self.market_tz = ZoneInfo("America/New_York")
        
        # Lifecycle monitoring
        self.lifecycle_monitor = LifecycleMonitor("pegged_lifecycle.json")
        
        # Track active pegged orders
        self.active_pegs = {}  # order_id -> peg details
        
        print("✅ PeggedExecutor initialized")
    
    def create_pegged_order(self, 
                           side: str,
                           quantity: int,
                           strategy: PegStrategy,
                           max_price: float,
                           iceberg_size: Optional[int] = None,
                           offset: float = 0.0) -> Order:
        """
        Create a sophisticated pegged order
        
        Args:
            side: 'BUY' or 'SELL'
            quantity: Total shares to trade
            strategy: PEG_STRATEGY enum
            max_price: Absolute price cap (safety net)
            iceberg_size: Display size (None = show full size)
            offset: Price offset from peg point
        """
        
        order = Order()
        order.action = side
        order.totalQuantity = quantity
        
        if strategy == PegStrategy.ADD_LIQUIDITY:
            # MIDPRICE: Peg to midpoint between bid/ask
            order.orderType = "PEG MID"
            # For midprice, limit is the max deviation from mid
            order.lmtPrice = max_price
            order.auxPrice = offset  # Offset from midpoint
            
        elif strategy == PegStrategy.MUST_FILL:
            # REL: Aggressive - peg to opposite side
            order.orderType = "REL"
            order.lmtPrice = max_price  # Absolute price cap
            order.auxPrice = offset  # Offset from NBBO
            
        elif strategy == PegStrategy.PASSIVE_BID:
            # REL: Passive - peg to same side
            order.orderType = "REL"
            order.lmtPrice = max_price
            # Negative offset for buy, positive for sell (to stay on our side)
            order.auxPrice = -abs(offset) if side == "BUY" else abs(offset)
        
        # Iceberg feature - hide true size
        if iceberg_size:
            order.displaySize = iceberg_size
        
        # CRITICAL: Enable afterhours/premarket
        order.outsideRth = True
        
        # Time in force
        order.tif = "DAY"
        
        # Ensure immediate transmission
        order.transmit = True
        
        return order
    
    def execute_pegged_plan(self, plan: Dict) -> Dict:
        """
        Execute using pegged order strategy
        
        Args:
            plan: {
                'symbol': 'SPY',
                'side': 'BUY',
                'quantity': 100,
                'strategy': 'ADD_LIQUIDITY' or 'MUST_FILL' or 'PASSIVE_BID',
                'max_price': 635.00,  # Absolute price cap
                'offset': 0.0,  # Price offset
                'iceberg_size': 100,  # Display size (optional)
                'max_duration': 300  # Max seconds
            }
        """
        
        plan_id = str(uuid.uuid4())[:8]
        symbol = plan['symbol']
        side = plan['side']
        quantity = plan['quantity']
        strategy = PegStrategy[plan.get('strategy', 'MUST_FILL')]
        max_price = plan['max_price']
        offset = plan.get('offset', 0.0)
        iceberg_size = plan.get('iceberg_size')
        max_duration = plan.get('max_duration', 300)
        
        print(f"\n🎯 PEGGED ORDER EXECUTION: {plan_id}")
        print(f"   Symbol: {symbol} {side} x{quantity}")
        print(f"   Strategy: {strategy.name}")
        print(f"   Max Price: ${max_price:.2f} (safety cap)")
        
        if iceberg_size:
            print(f"   Iceberg: Show {iceberg_size} shares at a time")
        
        # Register with lifecycle monitor
        self.lifecycle_monitor.register_plan(plan_id, plan)
        
        # Create contract
        contract = self.client.create_stock_contract(symbol)
        
        # Create pegged order
        order = self.create_pegged_order(
            side=side,
            quantity=quantity,
            strategy=strategy,
            max_price=max_price,
            iceberg_size=iceberg_size,
            offset=offset
        )
        
        # Place order
        order_id = self.client.place_order(f"peg_{plan_id}", contract, order)
        
        if not order_id:
            return {
                'plan_id': plan_id,
                'success': False,
                'error': 'Failed to place order'
            }
        
        print(f"   📤 Placed {strategy.name} order {order_id}")
        
        # Register order with lifecycle
        self.lifecycle_monitor.register_order(plan_id, order_id, {
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'price': max_price,
            'max_lifetime': max_duration
        })
        
        # Track pegged order
        self.active_pegs[order_id] = {
            'plan_id': plan_id,
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'strategy': strategy,
            'max_price': max_price,
            'start_time': datetime.now(),
            'filled': 0
        }
        
        # Monitor execution
        result = self._monitor_pegged_order(order_id, max_duration)
        
        # Ensure cleanup
        if result['status'] not in ['Filled', 'PartiallyFilled']:
            self._cleanup_order(order_id)
        
        return result
    
    def _monitor_pegged_order(self, order_id: int, max_duration: int) -> Dict:
        """Monitor pegged order execution"""
        
        start_time = datetime.now()
        peg_info = self.active_pegs[order_id]
        
        print(f"\n📡 Monitoring pegged order {order_id}...")
        
        last_status = None
        filled_quantity = 0
        avg_price = 0
        
        while (datetime.now() - start_time).total_seconds() < max_duration:
            # Check order status
            if order_id in self.client.order_statuses:
                status = self.client.order_statuses[order_id]
                order_status = status.get('status', 'Unknown')
                filled = status.get('filled', 0)
                
                # Convert to float if string
                if isinstance(filled, str):
                    try:
                        filled = float(filled)
                    except (ValueError, TypeError):
                        logger.warning(f"Could not convert filled quantity '{filled}' to float for pegged order")
                        filled = 0
                
                # Update lifecycle
                self.lifecycle_monitor.update_order_status(order_id, order_status, filled)
                
                # Check for changes
                if filled > filled_quantity:
                    new_fill = filled - filled_quantity
                    filled_quantity = filled
                    avg_price = status.get('avgFillPrice', 0)
                    
                    print(f"   ✅ Filled {new_fill} shares @ ${avg_price:.2f}")
                    
                    # Check if complete
                    if filled >= peg_info['quantity']:
                        print(f"   🎉 Order completely filled!")
                        
                        return {
                            'plan_id': peg_info['plan_id'],
                            'success': True,
                            'status': 'Filled',
                            'filled': filled,
                            'avg_price': avg_price,
                            'execution_time': (datetime.now() - start_time).total_seconds()
                        }
                
                # Status change
                if order_status != last_status:
                    print(f"   Status: {order_status}")
                    last_status = order_status
                    
                    if order_status in ['Cancelled', 'Inactive', 'ApiCancelled']:
                        return {
                            'plan_id': peg_info['plan_id'],
                            'success': False,
                            'status': order_status,
                            'filled': filled_quantity,
                            'avg_price': avg_price
                        }
            
            time.sleep(2)
        
        # Timeout reached
        print(f"   ⏱️ Max duration reached ({max_duration}s)")
        
        return {
            'plan_id': peg_info['plan_id'],
            'success': filled_quantity > 0,
            'status': 'PartiallyFilled' if filled_quantity > 0 else 'Timeout',
            'filled': filled_quantity,
            'avg_price': avg_price,
            'execution_time': max_duration
        }
    
    def _cleanup_order(self, order_id: int):
        """Clean up order - no hanging orders!"""
        
        try:
            if order_id in self.client.order_statuses:
                status = self.client.order_statuses[order_id].get('status')
                if status in ['PreSubmitted', 'Submitted']:
                    self.client.cancel_order(order_id)
                    print(f"   🚫 Cancelled hanging order {order_id}")
                    
                    # Update lifecycle
                    self.lifecycle_monitor.update_order_status(order_id, 'Cancelled')
        except Exception as e:
            print(f"   ⚠️ Error cleaning up {order_id}: {e}")
        
        # Remove from tracking
        if order_id in self.active_pegs:
            del self.active_pegs[order_id]
    
    def compare_strategies(self, symbol: str, side: str, quantity: int, 
                          max_price: float) -> Dict:
        """
        Test both strategies and compare results
        """
        
        print(f"\n📊 STRATEGY COMPARISON for {symbol}")
        print("="*50)
        
        results = {}
        
        # Test 1: Add Liquidity (MIDPRICE)
        print("\n🟢 Testing ADD_LIQUIDITY (MIDPRICE peg)...")
        
        plan1 = {
            'symbol': symbol,
            'side': side,
            'quantity': 1,  # Small test
            'strategy': 'ADD_LIQUIDITY',
            'max_price': max_price,
            'iceberg_size': 1,
            'max_duration': 30  # 30 seconds test
        }
        
        result1 = self.execute_pegged_plan(plan1)
        results['add_liquidity'] = result1
        
        time.sleep(3)
        
        # Test 2: Must Fill (REL)
        print("\n🔴 Testing MUST_FILL (REL peg to opposite)...")
        
        plan2 = {
            'symbol': symbol,
            'side': side,
            'quantity': 1,
            'strategy': 'MUST_FILL',
            'max_price': max_price,
            'offset': 0.0,  # No offset - match ask/bid exactly
            'iceberg_size': 1,
            'max_duration': 30
        }
        
        result2 = self.execute_pegged_plan(plan2)
        results['must_fill'] = result2
        
        # Compare results
        print("\n" + "="*50)
        print("📊 COMPARISON RESULTS")
        print("="*50)
        
        for strategy, result in results.items():
            print(f"\n{strategy.upper()}:")
            print(f"  Success: {'✅' if result['success'] else '❌'}")
            print(f"  Filled: {result.get('filled', 0)} shares")
            if result.get('avg_price', 0) > 0:
                print(f"  Price: ${result['avg_price']:.2f}")
            print(f"  Time: {result.get('execution_time', 0):.1f}s")
        
        return results


def test_pegged_executor():
    """Test pegged order execution"""
    
    print("\n" + "="*60)
    print("🧪 TESTING PEGGED ORDER EXECUTOR")
    print("="*60)
    
    # Check time
    et_tz = ZoneInfo("America/New_York")
    now = datetime.now(et_tz)
    print(f"\n⏰ Time: {now.strftime('%I:%M:%S %p ET')}")
    
    # Connect to IB
    print("\n🔌 Connecting to IB Gateway...")
    client = IBClient()
    
    try:
        client.connect_and_run(
            host="127.0.0.1",
            port=4001,
            client_id=1
        )
    except Exception as e:
        print(f"❌ Failed to connect: {e}")
        return
    
    if not client.connected:
        print("❌ Not connected")
        return
    
    print(f"✅ Connected (order ID: {client.next_order_id})")
    
    # Initialize executor
    executor = PeggedExecutor(client)
    
    # Test with SPY (or FX if markets closed)
    symbol = 'SPY'
    
    # You mentioned FX - we could test with EUR.USD
    # symbol = 'EUR'  # For FX: EUR.USD
    
    print("\n" + "="*60)
    print("TEST: PEGGED ORDER STRATEGIES")
    print("="*60)
    
    # Run comparison test
    results = executor.compare_strategies(
        symbol=symbol,
        side='BUY',
        quantity=1,
        max_price=635.00  # Safety cap
    )
    
    # Check for orphans
    print("\n🔍 Checking for orphaned orders...")
    orphans = executor.lifecycle_monitor.check_orphans(client)
    
    if orphans:
        print(f"Found {len(orphans)} orphans - cleaning up...")
        executor.lifecycle_monitor.cleanup_orphans(client, orphans)
    
    # Disconnect
    client.disconnect_client()
    
    print("\n✅ Test complete!")
    
    return results


if __name__ == "__main__":
    test_pegged_executor()