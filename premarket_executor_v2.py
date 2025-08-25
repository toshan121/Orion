#!/usr/bin/env python3
"""
PREMARKET/AFTERHOURS EXECUTOR V2
Enhanced with order splitting and partial fill handling
Dynamically splits orders based on market conditions or fixed splits
"""

import sys
import time
import uuid
import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum
from zoneinfo import ZoneInfo

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from market_data_service import MarketDataService
from shared.config import config


class MarketSession(Enum):
    """Market session types"""
    PREMARKET = "PREMARKET"      # 4:00 AM - 9:30 AM ET
    REGULAR = "REGULAR"          # 9:30 AM - 4:00 PM ET
    AFTERHOURS = "AFTERHOURS"    # 4:00 PM - 8:00 PM ET
    CLOSED = "CLOSED"            # 8:00 PM - 4:00 AM ET


class OrderSplit:
    """Represents a single split order"""
    def __init__(self, quantity: int, price: float, urgency: str = "NORMAL"):
        self.quantity = quantity
        self.price = price
        self.urgency = urgency
        self.order_id = None
        self.status = "PENDING"
        self.filled = 0
        self.avg_fill_price = 0
        

class PremarketExecutorV2:
    """
    Enhanced executor with order splitting and partial fill handling
    """
    
    def __init__(self, ib_client: IBClient):
        self.client = ib_client
        self.market_tz = ZoneInfo("America/New_York")
        
        # Initialize Alpaca market data service
        self.market_data = MarketDataService()
        
        # Tracking
        self.active_orders = {}
        self.execution_plans = {}
        self.order_splits = {}  # Track split orders
        
        # Configuration
        self.MIN_SPLIT_SIZE = 1  # Minimum shares per split
        self.MAX_SPLITS = 10  # Maximum number of splits
        
        print("✅ PremarketExecutorV2 initialized with order splitting")
    
    def get_current_session(self) -> MarketSession:
        """Determine current market session"""
        now = datetime.now(self.market_tz)
        hour = now.hour
        minute = now.minute
        
        if hour >= 4 and (hour < 9 or (hour == 9 and minute < 30)):
            return MarketSession.PREMARKET
        elif (hour == 9 and minute >= 30) or (hour >= 10 and hour < 16):
            return MarketSession.REGULAR
        elif hour >= 16 and hour < 20:
            return MarketSession.AFTERHOURS
        else:
            return MarketSession.CLOSED
    
    def calculate_dynamic_splits(self, symbol: str, total_quantity: int, 
                               side: str, price_range: List[float]) -> List[OrderSplit]:
        """
        Calculate dynamic splits based on market tape/liquidity
        """
        splits = []
        
        # Get market snapshot
        snapshot = self.market_data.get_market_snapshot(symbol)
        liquidity = self.market_data.get_afterhours_liquidity(symbol)
        
        if not snapshot or snapshot['bid'] == 0:
            # No market data - use single order
            mid_price = sum(price_range) / 2
            return [OrderSplit(total_quantity, mid_price, "NORMAL")]
        
        # Analyze liquidity to determine split strategy
        bid_size = snapshot['bid_size']
        ask_size = snapshot['ask_size']
        spread = snapshot['spread']
        liquidity_score = liquidity['liquidity_score']
        
        print(f"\n📊 Market Analysis for {symbol}:")
        print(f"  Bid Size: {bid_size}")
        print(f"  Ask Size: {ask_size}")
        print(f"  Spread: ${spread:.3f}")
        print(f"  Liquidity Score: {liquidity_score}/100")
        
        # Determine number of splits based on liquidity
        if liquidity_score >= 80:
            # Excellent liquidity - fewer, larger splits
            num_splits = min(2, math.ceil(total_quantity / 100))
        elif liquidity_score >= 60:
            # Good liquidity - moderate splits
            num_splits = min(3, math.ceil(total_quantity / 50))
        elif liquidity_score >= 40:
            # Fair liquidity - more splits
            num_splits = min(5, math.ceil(total_quantity / 25))
        else:
            # Poor liquidity - many small splits
            num_splits = min(self.MAX_SPLITS, math.ceil(total_quantity / 10))
        
        # Ensure we don't exceed max splits
        num_splits = min(num_splits, self.MAX_SPLITS)
        
        print(f"  Strategy: {num_splits} splits based on liquidity")
        
        # Calculate quantities for each split
        base_quantity = total_quantity // num_splits
        remainder = total_quantity % num_splits
        
        # Create splits with varying urgency and prices
        bid = snapshot['bid']
        ask = snapshot['ask']
        mid = snapshot['mid']
        
        for i in range(num_splits):
            # Add remainder to first split
            quantity = base_quantity + (1 if i < remainder else 0)
            
            # Vary urgency and price for each split
            if i == 0:
                # First split - most aggressive
                urgency = "AGGRESSIVE"
                if side == "BUY":
                    price = min(ask + spread * 0.1, price_range[1])
                else:
                    price = max(bid - spread * 0.1, price_range[0])
            elif i < num_splits // 2:
                # Middle splits - normal
                urgency = "NORMAL"
                if side == "BUY":
                    price = min(mid + spread * 0.05 * i, price_range[1])
                else:
                    price = max(mid - spread * 0.05 * i, price_range[0])
            else:
                # Later splits - patient
                urgency = "PATIENT"
                if side == "BUY":
                    price = min(bid + spread * 0.1 * (num_splits - i), price_range[1])
                else:
                    price = max(ask - spread * 0.1 * (num_splits - i), price_range[0])
            
            splits.append(OrderSplit(quantity, round(price, 2), urgency))
        
        return splits
    
    def calculate_fixed_splits(self, symbol: str, total_quantity: int, 
                             side: str, price_range: List[float], 
                             num_splits: int) -> List[OrderSplit]:
        """
        Calculate fixed number of splits with graduated pricing
        """
        splits = []
        
        # Get current market for pricing
        snapshot = self.market_data.get_market_snapshot(symbol)
        
        if snapshot and snapshot['bid'] > 0:
            bid = snapshot['bid']
            ask = snapshot['ask']
            spread = snapshot['spread']
        else:
            # Use price range if no market data
            bid = price_range[0]
            ask = price_range[1]
            spread = ask - bid
        
        # Calculate quantities
        base_quantity = total_quantity // num_splits
        remainder = total_quantity % num_splits
        
        print(f"\n📦 Fixed Split Strategy:")
        print(f"  Total: {total_quantity} shares")
        print(f"  Splits: {num_splits}")
        print(f"  Base per split: {base_quantity}")
        
        # Create splits with graduated pricing
        for i in range(num_splits):
            quantity = base_quantity + (1 if i < remainder else 0)
            
            # Calculate price gradient
            price_step = (price_range[1] - price_range[0]) / max(num_splits - 1, 1)
            
            if side == "BUY":
                # Start aggressive, become patient
                if i == 0:
                    price = min(ask + spread * 0.1, price_range[1])
                    urgency = "AGGRESSIVE"
                else:
                    price = ask - (price_step * i * 0.5)
                    price = max(price, price_range[0])
                    urgency = "NORMAL" if i < num_splits // 2 else "PATIENT"
            else:
                # SELL - opposite gradient
                if i == 0:
                    price = max(bid - spread * 0.1, price_range[0])
                    urgency = "AGGRESSIVE"
                else:
                    price = bid + (price_step * i * 0.5)
                    price = min(price, price_range[1])
                    urgency = "NORMAL" if i < num_splits // 2 else "PATIENT"
            
            splits.append(OrderSplit(quantity, round(price, 2), urgency))
            print(f"  Split {i+1}: {quantity} @ ${price:.2f} ({urgency})")
        
        return splits
    
    def execute_with_splits(self, plan: Dict) -> Dict:
        """
        Execute a trading plan with order splitting
        
        Args:
            plan: {
                'symbol': 'SPY',
                'side': 'BUY',
                'quantity': 100,
                'price_range': [630.00, 635.00],
                'urgency': 'NORMAL',
                'split_strategy': 'DYNAMIC' or 'FIXED',  # New field
                'num_splits': 5,  # For FIXED strategy
                'allow_partial': True,  # Accept partial fills
                'max_duration': 3600
            }
        """
        
        plan_id = str(uuid.uuid4())[:8]
        symbol = plan['symbol']
        side = plan['side']
        total_quantity = plan['quantity']
        price_range = plan['price_range']
        split_strategy = plan.get('split_strategy', 'NONE')
        num_splits = plan.get('num_splits', 1)
        allow_partial = plan.get('allow_partial', True)
        
        print(f"\n🎯 SPLIT EXECUTION: {plan_id}")
        print(f"   Symbol: {symbol} {side} x{total_quantity}")
        print(f"   Strategy: {split_strategy}")
        print(f"   Session: {self.get_current_session().value}")
        
        # Calculate splits
        if split_strategy == 'DYNAMIC':
            splits = self.calculate_dynamic_splits(symbol, total_quantity, side, price_range)
        elif split_strategy == 'FIXED':
            splits = self.calculate_fixed_splits(symbol, total_quantity, side, price_range, num_splits)
        else:
            # No splitting - single order
            mid_price = sum(price_range) / 2
            splits = [OrderSplit(total_quantity, mid_price, plan.get('urgency', 'NORMAL'))]
        
        # Store plan
        self.execution_plans[plan_id] = {
            **plan,
            'splits': splits,
            'start_time': datetime.now(),
            'total_filled': 0,
            'fills': []
        }
        
        # Execute splits
        result = self._execute_splits(plan_id, splits)
        
        return result
    
    def _execute_splits(self, plan_id: str, splits: List[OrderSplit]) -> Dict:
        """Execute split orders with monitoring"""
        
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        max_duration = plan.get('max_duration', 3600)
        allow_partial = plan.get('allow_partial', True)
        
        start_time = datetime.now()
        total_filled = 0
        active_splits = []
        
        print(f"\n📤 Placing {len(splits)} split orders...")
        
        # Place all split orders
        for i, split in enumerate(splits):
            contract = self.client.create_stock_contract(symbol)
            
            order = self.client.create_limit_order(
                side, 
                split.quantity, 
                split.price
            )
            
            # Enable extended hours
            order.outsideRth = True
            order.tif = "DAY"
            order.transmit = True
            
            # Place order
            order_id = self.client.place_order(f"{plan_id}_split_{i}", contract, order)
            
            if order_id:
                split.order_id = order_id
                active_splits.append(split)
                print(f"   Split {i+1}: Order {order_id} - {split.quantity} @ ${split.price:.2f}")
            else:
                print(f"   Split {i+1}: Failed to place")
        
        # Monitor all splits
        print(f"\n📡 Monitoring {len(active_splits)} active orders...")
        
        monitoring = True
        check_interval = 2  # Check every 2 seconds
        
        while monitoring and (datetime.now() - start_time).total_seconds() < max_duration:
            time.sleep(check_interval)
            
            all_filled = True
            partial_fills = []
            
            for split in active_splits:
                if split.order_id and split.order_id in self.client.order_statuses:
                    status = self.client.order_statuses[split.order_id]
                    order_status = status.get('status', 'Unknown')
                    filled = status.get('filled', 0)
                    
                    # Update split status
                    if filled > split.filled:
                        # New fill!
                        new_fill = filled - split.filled
                        split.filled = filled
                        split.avg_fill_price = status.get('avgFillPrice', 0)
                        total_filled += new_fill
                        
                        print(f"   ✅ Split fill: {new_fill} shares @ ${split.avg_fill_price:.2f}")
                        
                        # Record fill
                        plan['fills'].append({
                            'time': datetime.now().isoformat(),
                            'quantity': new_fill,
                            'price': split.avg_fill_price,
                            'order_id': split.order_id
                        })
                    
                    if order_status == 'Filled':
                        split.status = 'FILLED'
                    elif order_status in ['Cancelled', 'Inactive']:
                        split.status = 'CANCELLED'
                    elif filled > 0 and filled < split.quantity:
                        split.status = 'PARTIAL'
                        partial_fills.append(split)
                        all_filled = False
                    elif order_status in ['PreSubmitted', 'Submitted']:
                        split.status = 'WORKING'
                        all_filled = False
            
            # Check if we should stop
            if all_filled:
                print(f"\n🎉 All splits filled! Total: {total_filled} shares")
                monitoring = False
            elif total_filled >= plan['quantity']:
                print(f"\n🎉 Target quantity reached: {total_filled} shares")
                monitoring = False
            elif allow_partial and total_filled > 0 and len(partial_fills) > 0:
                # Check if we should accept partial
                elapsed = (datetime.now() - start_time).total_seconds()
                if elapsed > max_duration * 0.75:  # 75% of time elapsed
                    print(f"\n⚠️ Accepting partial fill: {total_filled} shares")
                    monitoring = False
        
        # Cancel remaining orders
        for split in active_splits:
            if split.status == 'WORKING' and split.order_id:
                try:
                    from ibapi.order import OrderCancel
                    self.client.cancelOrder(split.order_id, OrderCancel())
                except:
                    pass
        
        # Calculate results
        plan['total_filled'] = total_filled
        
        # Summary
        filled_splits = sum(1 for s in active_splits if s.status == 'FILLED')
        partial_splits = sum(1 for s in active_splits if s.status == 'PARTIAL')
        
        # Calculate average price
        total_value = sum(f['quantity'] * f['price'] for f in plan['fills'])
        avg_price = (total_value / total_filled) if total_filled > 0 else 0
        
        result = {
            'plan_id': plan_id,
            'success': total_filled == plan['quantity'],
            'total_filled': total_filled,
            'total_quantity': plan['quantity'],
            'fill_rate': (total_filled / plan['quantity'] * 100) if plan['quantity'] > 0 else 0,
            'avg_price': avg_price,
            'num_splits': len(splits),
            'filled_splits': filled_splits,
            'partial_splits': partial_splits,
            'execution_time': (datetime.now() - start_time).total_seconds(),
            'fills': plan['fills']
        }
        
        print(f"\n📊 SPLIT EXECUTION SUMMARY:")
        print(f"   Filled: {total_filled}/{plan['quantity']} ({result['fill_rate']:.1f}%)")
        print(f"   Splits: {filled_splits} filled, {partial_splits} partial")
        if avg_price > 0:
            print(f"   Avg Price: ${avg_price:.2f}")
        print(f"   Time: {result['execution_time']:.1f}s")
        
        return result


def test_split_execution():
    """Test the enhanced executor with order splitting"""
    
    print("\n" + "="*60)
    print("🧪 TESTING ORDER SPLITTING IN AFTERHOURS")
    print("="*60)
    
    from services.broker_gateway.ib_client import IBClient
    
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
    
    # Initialize enhanced executor
    executor = PremarketExecutorV2(client)
    
    # Test 1: Dynamic split based on liquidity
    print("\n" + "="*60)
    print("TEST 1: DYNAMIC SPLIT (LIQUIDITY-BASED)")
    print("="*60)
    
    plan1 = {
        'symbol': 'AAPL',
        'side': 'BUY',
        'quantity': 10,  # Buy 10 shares
        'price_range': [219.50, 221.00],
        'split_strategy': 'DYNAMIC',  # Let system decide splits
        'allow_partial': True,
        'max_duration': 60  # 1 minute test
    }
    
    result1 = executor.execute_with_splits(plan1)
    
    # Test 2: Fixed 5-way split
    print("\n" + "="*60)
    print("TEST 2: FIXED 5-WAY SPLIT")
    print("="*60)
    
    plan2 = {
        'symbol': 'SPY',
        'side': 'BUY',
        'quantity': 5,  # Buy 5 shares
        'price_range': [632.00, 634.00],
        'split_strategy': 'FIXED',
        'num_splits': 5,  # Split into 5 orders of 1 share each
        'allow_partial': True,
        'max_duration': 60
    }
    
    result2 = executor.execute_with_splits(plan2)
    
    # Test 3: Larger order with dynamic split
    print("\n" + "="*60)
    print("TEST 3: LARGER ORDER WITH DYNAMIC SPLIT")
    print("="*60)
    
    plan3 = {
        'symbol': 'TSLA',
        'side': 'BUY',
        'quantity': 20,  # Larger order
        'price_range': [319.00, 322.00],
        'split_strategy': 'DYNAMIC',
        'allow_partial': True,
        'max_duration': 90
    }
    
    result3 = executor.execute_with_splits(plan3)
    
    # Print final summary
    print("\n" + "="*60)
    print("📊 FINAL TEST SUMMARY")
    print("="*60)
    
    results = [
        ("Dynamic Split (AAPL)", result1),
        ("Fixed 5-way (SPY)", result2),
        ("Large Dynamic (TSLA)", result3)
    ]
    
    for name, result in results:
        print(f"\n{name}:")
        print(f"  Success: {'✅' if result['success'] else '❌'}")
        print(f"  Fill Rate: {result['fill_rate']:.1f}%")
        print(f"  Filled: {result['total_filled']}/{result['total_quantity']}")
        print(f"  Splits: {result['filled_splits']} filled, {result['partial_splits']} partial")
        if result['avg_price'] > 0:
            print(f"  Avg Price: ${result['avg_price']:.2f}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Test complete!")
    
    return results


if __name__ == "__main__":
    test_split_execution()