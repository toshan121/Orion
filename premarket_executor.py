#!/usr/bin/env python3
"""
PREMARKET/AFTERHOURS EXECUTOR
Intelligent limit order system for extended hours trading.
Dynamically adjusts orders to get fills in low-liquidity environments.
"""

import sys
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum
from zoneinfo import ZoneInfo

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from shared.config import config


class MarketSession(Enum):
    """Market session types"""
    PREMARKET = "PREMARKET"      # 4:00 AM - 9:30 AM ET
    REGULAR = "REGULAR"          # 9:30 AM - 4:00 PM ET
    AFTERHOURS = "AFTERHOURS"    # 4:00 PM - 8:00 PM ET
    CLOSED = "CLOSED"            # 8:00 PM - 4:00 AM ET


class PremarketExecutor:
    """
    Executes orders intelligently during premarket/afterhours.
    Uses dynamic limit orders with continuous adjustments.
    """
    
    def __init__(self, ib_client: IBClient):
        self.client = ib_client
        self.market_tz = ZoneInfo("America/New_York")
        
        # Initialize Alpaca market data service
        from market_data_service import MarketDataService
        self.market_data = MarketDataService()
        
        # Tracking
        self.active_orders = {}  # All orders we're managing
        self.execution_plans = {}
        self.filled_shares = {}
        self.order_splits = {}  # Track split orders
        self.orphaned_orders = set()  # Orders that weren't properly cleaned up
        
        # Configuration
        self.ADJUSTMENT_INTERVAL = 30  # Seconds between order adjustments
        self.MAX_SPREAD_MULTIPLIER = 3  # Max spread we'll cross
        self.FILL_OR_KILL_TIMEOUT = 300  # 5 minutes max per order attempt
        self.MIN_SPLIT_SIZE = 1  # Minimum shares per split
        self.MAX_SPLITS = 10  # Maximum number of splits
        
        # Lifecycle timing based on urgency (in seconds)
        self.LIFECYCLE_TIMEOUTS = {
            'URGENT': 30,      # 30 seconds for urgent orders
            'AGGRESSIVE': 60,  # 1 minute for aggressive
            'NORMAL': 180,     # 3 minutes for normal
            'PATIENT': 600     # 10 minutes for patient
        }
        
        print("✅ PremarketExecutor initialized with order splitting and lifecycle management")
    
    def get_current_session(self) -> MarketSession:
        """Determine current market session"""
        
        now = datetime.now(self.market_tz)
        hour = now.hour
        minute = now.minute
        
        # Premarket: 4:00 AM - 9:30 AM ET
        if hour >= 4 and (hour < 9 or (hour == 9 and minute < 30)):
            return MarketSession.PREMARKET
        
        # Regular: 9:30 AM - 4:00 PM ET
        elif (hour == 9 and minute >= 30) or (hour >= 10 and hour < 16):
            return MarketSession.REGULAR
        
        # Afterhours: 4:00 PM - 8:00 PM ET
        elif hour >= 16 and hour < 20:
            return MarketSession.AFTERHOURS
        
        # Closed: 8:00 PM - 4:00 AM ET
        else:
            return MarketSession.CLOSED
    
    def calculate_dynamic_splits(self, symbol: str, total_quantity: int, 
                               side: str, price_range: List[float]) -> List[Dict]:
        """Calculate dynamic splits based on market liquidity"""
        
        splits = []
        
        # Get market snapshot from Alpaca
        snapshot = self.market_data.get_market_snapshot(symbol)
        liquidity = self.market_data.get_afterhours_liquidity(symbol)
        
        if not snapshot or snapshot['bid'] == 0:
            # No data - single order
            return [{'quantity': total_quantity, 'price': sum(price_range)/2, 'urgency': 'NORMAL'}]
        
        # Analyze liquidity
        liquidity_score = liquidity['liquidity_score']
        bid_size = snapshot['bid_size']
        ask_size = snapshot['ask_size']
        
        print(f"   📊 Liquidity: Score={liquidity_score}, BidSz={bid_size}, AskSz={ask_size}")
        
        # Determine splits based on liquidity
        if liquidity_score >= 80:
            num_splits = min(2, max(1, total_quantity // 100))
        elif liquidity_score >= 60:
            num_splits = min(3, max(1, total_quantity // 50))
        elif liquidity_score >= 40:
            num_splits = min(5, max(1, total_quantity // 25))
        else:
            num_splits = min(self.MAX_SPLITS, max(1, total_quantity // 10))
        
        # Calculate split quantities
        base_qty = total_quantity // num_splits
        remainder = total_quantity % num_splits
        
        # Create splits with varying prices
        bid = snapshot['bid']
        ask = snapshot['ask']
        spread = snapshot['spread']
        
        for i in range(num_splits):
            qty = base_qty + (1 if i < remainder else 0)
            
            # Vary price and urgency
            if i == 0:
                # First split - most aggressive
                if side == 'BUY':
                    price = min(ask + spread * 0.1, price_range[1])
                else:
                    price = max(bid - spread * 0.1, price_range[0])
                urgency = 'AGGRESSIVE'
            else:
                # Later splits - more patient
                if side == 'BUY':
                    price = bid + (spread * 0.5 * (num_splits - i) / num_splits)
                else:
                    price = ask - (spread * 0.5 * (num_splits - i) / num_splits)
                urgency = 'NORMAL' if i < num_splits//2 else 'PATIENT'
            
            splits.append({
                'quantity': qty,
                'price': round(price, 2),
                'urgency': urgency
            })
        
        return splits
    
    def calculate_fixed_splits(self, total_quantity: int, num_splits: int,
                             price_range: List[float], side: str) -> List[Dict]:
        """Calculate fixed number of splits"""
        
        splits = []
        base_qty = total_quantity // num_splits
        remainder = total_quantity % num_splits
        
        # Price gradient
        price_step = (price_range[1] - price_range[0]) / max(num_splits - 1, 1)
        
        for i in range(num_splits):
            qty = base_qty + (1 if i < remainder else 0)
            
            if side == 'BUY':
                # Start high, go lower
                price = price_range[1] - (price_step * i)
            else:
                # Start low, go higher
                price = price_range[0] + (price_step * i)
            
            splits.append({
                'quantity': qty,
                'price': round(price, 2),
                'urgency': 'AGGRESSIVE' if i == 0 else ('NORMAL' if i < num_splits//2 else 'PATIENT')
            })
        
        return splits
    
    def execute_extended_hours(self, plan: Dict) -> Dict:
        """
        Execute a trading plan during extended hours.
        
        Args:
            plan: {
                'symbol': 'SPY',
                'side': 'SELL',  # or 'BUY'
                'quantity': 100,
                'price_range': [630.00, 635.00],  # Min/max acceptable prices
                'urgency': 'PATIENT',  # PATIENT, NORMAL, AGGRESSIVE, URGENT
                'terminate_on_open': True,  # Cancel if market opens
                'max_duration': None,  # Max seconds (if None, uses urgency-based timeout)
                'split_strategy': 'NONE',  # NONE, DYNAMIC, FIXED
                'num_splits': 5,  # For FIXED strategy
                'allow_partial': True  # Accept partial fills
            }
        
        Returns:
            Execution result with fills and statistics
        """
        
        plan_id = str(uuid.uuid4())[:8]
        symbol = plan['symbol']
        side = plan['side']
        quantity = plan['quantity']
        price_range = plan['price_range']
        urgency = plan.get('urgency', 'NORMAL')
        split_strategy = plan.get('split_strategy', 'NONE')
        num_splits = plan.get('num_splits', 1)
        
        # Set max duration based on urgency if not specified
        if plan.get('max_duration') is None:
            plan['max_duration'] = self.LIFECYCLE_TIMEOUTS.get(urgency, 180)
        
        print(f"\n🌙 EXTENDED HOURS EXECUTION: {plan_id}")
        print(f"   Symbol: {symbol} {side} x{quantity}")
        print(f"   Price range: ${price_range[0]:.2f} - ${price_range[1]:.2f}")
        print(f"   Split strategy: {split_strategy}")
        print(f"   Urgency: {urgency} (timeout: {plan['max_duration']}s)")
        print(f"   Session: {self.get_current_session().value}")
        
        # Store plan
        self.execution_plans[plan_id] = {
            **plan,
            'start_time': datetime.now(),
            'filled': 0,
            'remaining': quantity,
            'orders': [],
            'fills': []
        }
        
        # Check if we should use splitting
        if split_strategy == 'DYNAMIC':
            result = self._execute_with_dynamic_splits(plan_id)
        elif split_strategy == 'FIXED':
            result = self._execute_with_fixed_splits(plan_id, num_splits)
        else:
            # Execute based on urgency (no splitting)
            if urgency == 'AGGRESSIVE':
                result = self._execute_aggressive(plan_id)
            elif urgency == 'PATIENT':
                result = self._execute_patient(plan_id)
            else:
                result = self._execute_normal(plan_id)
        
        return result
    
    def _execute_aggressive(self, plan_id: str) -> Dict:
        """
        Aggressive execution - cross spread immediately.
        Continuously adjust to stay at best price.
        """
        
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        remaining = plan['remaining']
        price_range = plan['price_range']
        
        print(f"\n🔴 AGGRESSIVE EXECUTION")
        
        start_time = datetime.now()
        max_duration = plan.get('max_duration', 3600)
        
        while remaining > 0:
            # Check termination conditions
            if self._should_terminate(plan):
                print(f"   ⚠️ Terminating - conditions met")
                break
            
            # Check timeout
            if (datetime.now() - start_time).total_seconds() > max_duration:
                print(f"   ⏱️ Timeout reached")
                break
            
            # Get current market data from Alpaca
            snapshot = self.market_data.get_market_snapshot(symbol)
            
            if not snapshot or snapshot['bid'] == 0:
                print(f"   ⚠️ No market data available")
                time.sleep(5)
                continue
            
            bid = snapshot['bid']
            ask = snapshot['ask']
            spread = snapshot['spread']
            
            print(f"\n   Market: ${bid:.2f} x ${ask:.2f} (spread: ${spread:.2f})")
            
            # Determine aggressive price
            if side == 'BUY':
                # For buy, place at ask or higher to get immediate fill
                target_price = min(ask * 1.001, price_range[1])  # Don't exceed max
                
                if target_price < price_range[0]:
                    print(f"   ❌ Ask ${ask:.2f} below minimum ${price_range[0]:.2f}")
                    break
            else:  # SELL
                # For sell, place at bid or lower  
                target_price = max(bid * 0.999, price_range[0])  # Don't go below min
                
                if target_price > price_range[1]:
                    print(f"   ❌ Bid ${bid:.2f} above maximum ${price_range[1]:.2f}")
                    break
            
            # Place or adjust order
            order_id = self._place_extended_hours_order(
                symbol, side, remaining, target_price
            )
            
            if order_id:
                plan['orders'].append(order_id)
                print(f"   📤 Order {order_id}: {side} {remaining} @ ${target_price:.2f}")
                
                # Monitor for quick fill
                filled = self._monitor_order_quick(order_id, timeout=10)
                
                if filled > 0:
                    plan['filled'] += filled
                    remaining -= filled
                    plan['remaining'] = remaining
                    
                    print(f"   ✅ Filled {filled} shares")
                    
                    # Record fill
                    plan['fills'].append({
                        'time': datetime.now().isoformat(),
                        'quantity': filled,
                        'price': target_price,
                        'order_id': order_id
                    })
                else:
                    # Cancel and retry with adjusted price
                    self.client.cancel_order(order_id)
                    print(f"   ❌ No fill - adjusting price")
            
            # Brief pause before next attempt
            time.sleep(2)
        
        # Final results
        return self._summarize_execution(plan_id)
    
    def _execute_patient(self, plan_id: str) -> Dict:
        """
        Patient execution - place at favorable price and wait.
        Slowly improve price if no fills.
        """
        
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        remaining = plan['remaining']
        price_range = plan['price_range']
        
        print(f"\n🟢 PATIENT EXECUTION")
        
        start_time = datetime.now()
        max_duration = plan.get('max_duration', 7200)  # 2 hours default
        
        # Start at favorable end of range
        if side == 'BUY':
            current_price = price_range[0]  # Start at minimum
            price_increment = (price_range[1] - price_range[0]) / 20  # 5% steps
        else:
            current_price = price_range[1]  # Start at maximum
            price_increment = -(price_range[1] - price_range[0]) / 20
        
        last_order_id = None
        no_fill_count = 0
        
        while remaining > 0:
            # Check termination
            if self._should_terminate(plan):
                print(f"   ⚠️ Terminating - conditions met")
                break
            
            if (datetime.now() - start_time).total_seconds() > max_duration:
                print(f"   ⏱️ Timeout reached")
                break
            
            # Cancel previous order if exists
            if last_order_id:
                self.client.cancel_order(last_order_id)
            
            # Place patient limit order
            order_id = self._place_extended_hours_order(
                symbol, side, remaining, current_price
            )
            
            if order_id:
                last_order_id = order_id
                plan['orders'].append(order_id)
                print(f"   📤 Order {order_id}: {side} {remaining} @ ${current_price:.2f}")
                
                # Wait patiently for fill
                filled = self._monitor_order_quick(order_id, timeout=60)
                
                if filled > 0:
                    plan['filled'] += filled
                    remaining -= filled
                    plan['remaining'] = remaining
                    
                    print(f"   ✅ Filled {filled} shares @ ${current_price:.2f}")
                    
                    plan['fills'].append({
                        'time': datetime.now().isoformat(),
                        'quantity': filled,
                        'price': current_price,
                        'order_id': order_id
                    })
                    
                    # Reset no-fill counter
                    no_fill_count = 0
                else:
                    no_fill_count += 1
                    
                    # Improve price after 3 failed attempts
                    if no_fill_count >= 3:
                        current_price += price_increment
                        
                        # Check bounds
                        if side == 'BUY':
                            current_price = min(current_price, price_range[1])
                        else:
                            current_price = max(current_price, price_range[0])
                        
                        print(f"   📈 Improving price to ${current_price:.2f}")
                        no_fill_count = 0
            
            time.sleep(5)
        
        # Cancel any remaining order
        if last_order_id:
            self.client.cancel_order(last_order_id)
        
        return self._summarize_execution(plan_id)
    
    def _execute_normal(self, plan_id: str) -> Dict:
        """
        Normal execution - balanced between speed and price.
        Place near mid, adjust based on fills.
        """
        
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        remaining = plan['remaining']
        price_range = plan['price_range']
        
        print(f"\n🟡 NORMAL EXECUTION")
        
        start_time = datetime.now()
        max_duration = plan.get('max_duration', 3600)
        
        last_order_id = None
        adjustment_count = 0
        
        while remaining > 0:
            # Check termination
            if self._should_terminate(plan):
                print(f"   ⚠️ Terminating - conditions met")
                break
            
            if (datetime.now() - start_time).total_seconds() > max_duration:
                print(f"   ⏱️ Timeout reached")
                break
            
            # Get market data from Alpaca
            snapshot = self.market_data.get_market_snapshot(symbol)
            
            if not snapshot or snapshot['bid'] == 0:
                print(f"   ⚠️ No market data")
                time.sleep(5)
                continue
            
            bid = snapshot['bid']
            ask = snapshot['ask']
            mid = snapshot['mid']
            
            # Calculate target price based on adjustments
            if adjustment_count == 0:
                # First attempt - at mid
                if side == 'BUY':
                    target_price = min(mid, price_range[1])
                else:
                    target_price = max(mid, price_range[0])
            else:
                # Subsequent attempts - move toward market
                aggression_factor = min(adjustment_count * 0.2, 0.8)
                
                if side == 'BUY':
                    target_price = bid + (ask - bid) * aggression_factor
                    target_price = min(target_price, price_range[1])
                else:
                    target_price = ask - (ask - bid) * aggression_factor
                    target_price = max(target_price, price_range[0])
            
            # Cancel previous order
            if last_order_id:
                self.client.cancel_order(last_order_id)
            
            # Place new order
            order_id = self._place_extended_hours_order(
                symbol, side, remaining, target_price
            )
            
            if order_id:
                last_order_id = order_id
                plan['orders'].append(order_id)
                print(f"   📤 Order {order_id}: {side} {remaining} @ ${target_price:.2f}")
                print(f"      Market: ${bid:.2f} x ${ask:.2f}")
                
                # Monitor with medium patience
                filled = self._monitor_order_quick(order_id, timeout=30)
                
                if filled > 0:
                    plan['filled'] += filled
                    remaining -= filled
                    plan['remaining'] = remaining
                    
                    print(f"   ✅ Filled {filled} shares")
                    
                    plan['fills'].append({
                        'time': datetime.now().isoformat(),
                        'quantity': filled,
                        'price': target_price,
                        'order_id': order_id
                    })
                    
                    adjustment_count = 0  # Reset
                else:
                    adjustment_count += 1
                    print(f"   📊 No fill - adjustment #{adjustment_count}")
            
            time.sleep(10)
        
        # Cleanup
        if last_order_id:
            self.client.cancel_order(last_order_id)
        
        return self._summarize_execution(plan_id)
    
    def _place_extended_hours_order(self, symbol: str, side: str, 
                                   quantity: int, price: float) -> Optional[int]:
        """Place an extended hours limit order"""
        
        try:
            contract = self.client.create_stock_contract(symbol)
            
            # Create limit order with extended hours flag
            order = self.client.create_limit_order(side, quantity, price)
            
            # CRITICAL: Enable extended hours trading
            order.outsideRth = True  # Must be True for extended hours
            order.tif = "DAY"  # DAY works for afterhours
            order.transmit = True  # Transmit immediately
            order.eTradeOnly = False  # Allow any exchange
            order.firmQuoteOnly = False  # Accept any quote
            
            # Place order
            parent_id = f"ext-{uuid.uuid4()}"
            order_id = self.client.place_order(parent_id, contract, order)
            
            return order_id
            
        except Exception as e:
            print(f"   ❌ Order placement failed: {e}")
            return None
    
    def _monitor_order_quick(self, order_id: int, timeout: int = 30) -> int:
        """Quick monitor for fills"""
        
        start = datetime.now()
        
        while (datetime.now() - start).total_seconds() < timeout:
            if order_id in self.client.order_statuses:
                status = self.client.order_statuses[order_id]
                
                if status.get('status') == 'Filled':
                    return status.get('filled', 0)
                
                filled = status.get('filled', 0)
                # Convert to float if string
                if isinstance(filled, str):
                    try:
                        filled = float(filled)
                    except (ValueError, TypeError):
                        logger.warning(f"Could not convert filled quantity '{filled}' to float")
                        filled = 0
                
                if filled > 0:
                    # Partial fill
                    return filled
            
            time.sleep(1)
        
        return 0
    
    def _get_market_price(self, symbol: str) -> float:
        """Get current market price for a symbol"""
        
        # Try to get from client's market data
        if self.client and hasattr(self.client, 'market_data'):
            if symbol in self.client.market_data:
                data = self.client.market_data[symbol]
                # Use last price or midpoint
                last = data.get('last', 0)
                if last > 0:
                    return last
                
                bid = data.get('bid', 0)
                ask = data.get('ask', 0)
                if bid > 0 and ask > 0:
                    return (bid + ask) / 2
        
        # Fallback: try Alpha Oracle
        try:
            from alpha_oracle import AlphaOracle
            oracle = AlphaOracle()
            market = oracle.get_market_context(symbol)
            if market and market.get('last'):
                return market.get('last', 0)
        except ImportError:
            logger.debug("AlphaOracle not available")
        except Exception as e:
            logger.debug(f"Could not get price from AlphaOracle for {symbol}: {e}")
        
        # Last resort: use a default price
        default_prices = {
            'AAPL': 220.0,
            'TSLA': 220.0,
            'NVDA': 130.0,
            'SPY': 632.0,
            'QQQ': 569.0
        }
        
        return default_prices.get(symbol, 100.0)
    
    def _get_extended_hours_quote(self, symbol: str) -> Optional[Dict]:
        """Get quote data during extended hours"""
        
        # Try to get real-time bid/ask from IB
        try:
            bid_ask = self.client.get_bid_ask(symbol, timeout=5)
            if bid_ask and bid_ask.get('bid') and bid_ask.get('ask'):
                last = self.client.get_last_price(symbol, timeout=3) or 0
                
                return {
                    'bid': bid_ask['bid'],
                    'ask': bid_ask['ask'],
                    'last': last,
                    'bid_size': bid_ask.get('bid_size', 0),
                    'ask_size': bid_ask.get('ask_size', 0)
                }
        except Exception as e:
            print(f"   ⚠️ Market data error: {e}")
        
        # Fallback to last known price
        last_price = self._get_market_price(symbol)
        if last_price > 0:
            # Simulate bid/ask around last price
            return {
                'bid': last_price - 0.01,
                'ask': last_price + 0.01,
                'last': last_price,
                'volume': 0
            }
        
        return None
    
    def _should_terminate(self, plan: Dict) -> bool:
        """Check if plan should terminate"""
        
        # Check if market opened (if configured)
        if plan.get('terminate_on_open', False):
            if self.get_current_session() == MarketSession.REGULAR:
                return True
        
        # Check if all shares filled
        if plan['remaining'] <= 0:
            return True
        
        # Check if price moved out of range
        symbol = plan['symbol']
        market_data = self._get_extended_hours_quote(symbol)
        
        if market_data:
            last = market_data.get('last', 0)
            price_range = plan['price_range']
            
            if last > 0:
                if last < price_range[0] * 0.98 or last > price_range[1] * 1.02:
                    print(f"   ⚠️ Price ${last:.2f} outside range")
                    return True
        
        return False
    
    def _execute_with_dynamic_splits(self, plan_id: str) -> Dict:
        """
        Execute with dynamic order splitting based on liquidity
        """
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        total_quantity = plan['quantity']
        price_range = plan['price_range']
        max_duration = plan.get('max_duration', 3600)
        allow_partial = plan.get('allow_partial', True)
        
        print(f"\n🎯 DYNAMIC SPLIT EXECUTION")
        
        # Calculate dynamic splits
        splits = self.calculate_dynamic_splits(symbol, total_quantity, side, price_range)
        
        print(f"   Calculated {len(splits)} splits based on liquidity")
        
        # Execute splits
        return self._execute_splits(plan_id, splits)
    
    def _execute_with_fixed_splits(self, plan_id: str, num_splits: int) -> Dict:
        """
        Execute with fixed number of splits
        """
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        total_quantity = plan['quantity']
        price_range = plan['price_range']
        
        print(f"\n📦 FIXED SPLIT EXECUTION ({num_splits} splits)")
        
        # Calculate fixed splits
        splits = self.calculate_fixed_splits(total_quantity, num_splits, price_range, side)
        
        # Execute splits
        return self._execute_splits(plan_id, splits)
    
    def _execute_splits(self, plan_id: str, splits: List[Dict]) -> Dict:
        """
        Execute multiple split orders and monitor for fills
        """
        plan = self.execution_plans[plan_id]
        symbol = plan['symbol']
        side = plan['side']
        max_duration = plan.get('max_duration', 3600)
        allow_partial = plan.get('allow_partial', True)
        
        start_time = datetime.now()
        active_orders = {}  # order_id -> split_info
        total_filled = 0
        
        print(f"\n📤 Placing {len(splits)} split orders...")
        
        # Place all split orders
        for i, split in enumerate(splits):
            order_id = self._place_extended_hours_order(
                symbol, side, split['quantity'], split['price']
            )
            
            if order_id:
                active_orders[order_id] = {
                    'split_index': i,
                    'quantity': split['quantity'],
                    'price': split['price'],
                    'urgency': split['urgency'],
                    'filled': 0,
                    'status': 'WORKING'
                }
                plan['orders'].append(order_id)
                print(f"   Split {i+1}: Order {order_id} - {split['quantity']} @ ${split['price']:.2f} ({split['urgency']})")
            else:
                print(f"   Split {i+1}: Failed to place")
        
        if not active_orders:
            print("   ❌ No orders placed successfully")
            return self._summarize_execution(plan_id)
        
        # Monitor all split orders
        print(f"\n📡 Monitoring {len(active_orders)} split orders...")
        
        monitoring = True
        check_interval = 2
        last_status_update = datetime.now()
        
        while monitoring and (datetime.now() - start_time).total_seconds() < max_duration:
            time.sleep(check_interval)
            
            # Check termination conditions
            if self._should_terminate(plan):
                print(f"   ⚠️ Terminating - conditions met")
                monitoring = False
                break
            
            # Check all active orders
            all_complete = True
            partial_fills = 0
            
            for order_id, split_info in active_orders.items():
                if order_id in self.client.order_statuses:
                    status = self.client.order_statuses[order_id]
                    order_status = status.get('status', 'Unknown')
                    filled = status.get('filled', 0)
                    
                    # Convert to float if string
                    if isinstance(filled, str):
                        try:
                            filled = float(filled)
                        except (ValueError, TypeError):
                            logger.warning(f"Could not convert filled quantity '{filled}' to float for split {symbol}")
                            filled = 0
                    
                    # Check for new fills
                    if filled > split_info['filled']:
                        new_fill = filled - split_info['filled']
                        split_info['filled'] = filled
                        total_filled += new_fill
                        plan['filled'] = total_filled
                        plan['remaining'] = plan['quantity'] - total_filled
                        
                        avg_price = status.get('avgFillPrice', 0)
                        print(f"   ✅ Split {split_info['split_index']+1} fill: {new_fill} shares @ ${avg_price:.2f}")
                        
                        # Record fill
                        plan['fills'].append({
                            'time': datetime.now().isoformat(),
                            'quantity': new_fill,
                            'price': avg_price,
                            'order_id': order_id,
                            'split_index': split_info['split_index']
                        })
                    
                    # Update split status
                    if order_status == 'Filled':
                        split_info['status'] = 'FILLED'
                    elif order_status in ['Cancelled', 'Inactive']:
                        split_info['status'] = 'CANCELLED'
                    elif filled > 0 and filled < split_info['quantity']:
                        split_info['status'] = 'PARTIAL'
                        partial_fills += 1
                        all_complete = False
                    elif order_status in ['PreSubmitted', 'Submitted']:
                        split_info['status'] = 'WORKING'
                        all_complete = False
            
            # Print status update every 10 seconds
            if (datetime.now() - last_status_update).total_seconds() >= 10:
                working = sum(1 for s in active_orders.values() if s['status'] == 'WORKING')
                filled_splits = sum(1 for s in active_orders.values() if s['status'] == 'FILLED')
                print(f"   📊 Status: {total_filled}/{plan['quantity']} filled | {filled_splits} complete | {working} working | {partial_fills} partial")
                last_status_update = datetime.now()
            
            # Check if we should stop
            if all_complete:
                print(f"\n🎉 All splits complete! Total filled: {total_filled} shares")
                monitoring = False
            elif total_filled >= plan['quantity']:
                print(f"\n🎉 Target quantity reached: {total_filled} shares")
                monitoring = False
            elif allow_partial and total_filled > 0:
                # Check if we should accept partial
                elapsed = (datetime.now() - start_time).total_seconds()
                if elapsed > max_duration * 0.8:  # 80% of time elapsed
                    print(f"\n⚠️ Accepting partial fill: {total_filled} shares")
                    monitoring = False
        
        # CRITICAL: Cancel ALL remaining working orders to prevent hanging
        cancelled_count = 0
        for order_id, split_info in active_orders.items():
            if split_info['status'] == 'WORKING':
                self.client.cancel_order(order_id)
                cancelled_count += 1
                print(f"   🚫 Cancelled split {split_info['split_index']+1} order {order_id}")
                # Remove from client's active orders too
                if order_id in self.client.active_orders:
                    del self.client.active_orders[order_id]
        
        if cancelled_count > 0:
            print(f"   ✅ Cleaned up {cancelled_count} hanging orders")
        
        # Update final stats
        plan['filled'] = total_filled
        plan['remaining'] = plan['quantity'] - total_filled
        
        return self._summarize_execution(plan_id)
    
    def kill_all_hanging_orders(self) -> Dict:
        """
        KILL SWITCH: Cancel all hanging orders from this session
        Returns summary of what was cancelled
        """
        print(f"\n🔴 KILL SWITCH ACTIVATED")
        print("="*40)
        
        cancelled = []
        failed = []
        
        # Check all orders in client's active orders
        for order_id in list(self.client.active_orders.keys()):
            try:
                if order_id in self.client.order_statuses:
                    status = self.client.order_statuses[order_id]
                    order_status = status.get('status', '')
                    
                    # Only cancel if still working
                    if order_status in ['PreSubmitted', 'Submitted']:
                        self.client.cancel_order(order_id)
                        cancelled.append(order_id)
                        print(f"   ✅ Cancelled order {order_id}")
                        
                        # Clean up tracking
                        if order_id in self.client.active_orders:
                            del self.client.active_orders[order_id]
            except Exception as e:
                failed.append((order_id, str(e)))
                print(f"   ❌ Failed to cancel {order_id}: {e}")
        
        # Also check orphaned orders
        for order_id in list(self.orphaned_orders):
            try:
                self.client.cancel_order(order_id)
                cancelled.append(order_id)
                self.orphaned_orders.remove(order_id)
                print(f"   ✅ Cancelled orphaned order {order_id}")
            except AttributeError as e:
                logger.warning(f"Order cancellation not supported: {e}")
                failed.append(order_id)
            except Exception as e:
                logger.warning(f"Failed to cancel orphaned order {order_id}: {e}")
                failed.append(order_id)
        
        result = {
            'cancelled_count': len(cancelled),
            'failed_count': len(failed),
            'cancelled_orders': cancelled,
            'failed_orders': failed,
            'timestamp': datetime.now().isoformat()
        }
        
        print(f"\n📊 Kill Switch Summary:")
        print(f"   Cancelled: {len(cancelled)} orders")
        print(f"   Failed: {len(failed)} orders")
        print(f"   Time: {datetime.now().strftime('%I:%M:%S %p ET')}")
        
        return result
    
    def cleanup_old_orders(self, age_minutes: int = 30) -> Dict:
        """
        Clean up orders older than specified age
        Useful for scheduled cleanup (e.g., every 30 minutes)
        """
        print(f"\n🧹 CLEANING UP ORDERS OLDER THAN {age_minutes} MINUTES")
        
        now = datetime.now()
        cancelled = []
        
        for order_id, details in list(self.client.active_orders.items()):
            submitted_at = details.get('submitted_at')
            if submitted_at:
                age = (now - submitted_at).total_seconds() / 60
                
                if age > age_minutes:
                    try:
                        # Check if still active
                        if order_id in self.client.order_statuses:
                            status = self.client.order_statuses[order_id].get('status', '')
                            if status in ['PreSubmitted', 'Submitted']:
                                self.client.cancel_order(order_id)
                                cancelled.append(order_id)
                                print(f"   ✅ Cancelled old order {order_id} (age: {age:.1f} min)")
                                del self.client.active_orders[order_id]
                    except KeyError:
                        logger.debug(f"Order {order_id} already removed from active orders")
                    except AttributeError as e:
                        logger.warning(f"Cannot cancel order - client does not support cancellation: {e}")
                    except Exception as e:
                        logger.warning(f"Failed to cancel old order {order_id}: {e}")
        
        print(f"   Cleaned up {len(cancelled)} old orders")
        return {'cancelled': cancelled, 'count': len(cancelled)}
    
    def _summarize_execution(self, plan_id: str) -> Dict:
        """Summarize execution results"""
        
        plan = self.execution_plans[plan_id]
        
        total_filled = plan['filled']
        total_quantity = plan['quantity']
        fill_rate = (total_filled / total_quantity * 100) if total_quantity > 0 else 0
        
        # Calculate average price
        total_value = sum(f['quantity'] * f['price'] for f in plan['fills'])
        avg_price = (total_value / total_filled) if total_filled > 0 else 0
        
        # Calculate execution time
        exec_time = (datetime.now() - plan['start_time']).total_seconds()
        
        result = {
            'plan_id': plan_id,
            'success': total_filled == total_quantity,
            'filled': total_filled,
            'remaining': plan['remaining'],
            'fill_rate': fill_rate,
            'avg_price': avg_price,
            'execution_time': exec_time,
            'fills': plan['fills'],
            'orders_placed': len(plan['orders']),
            'session': self.get_current_session().value
        }
        
        print(f"\n📊 EXECUTION SUMMARY:")
        print(f"   Filled: {total_filled}/{total_quantity} ({fill_rate:.1f}%)")
        if avg_price > 0:
            print(f"   Avg price: ${avg_price:.2f}")
        print(f"   Time: {exec_time:.1f}s")
        print(f"   Orders: {len(plan['orders'])}")
        
        return result


def test_premarket_executor():
    """Test the premarket executor"""
    
    print("\n" + "="*60)
    print("🧪 TESTING PREMARKET EXECUTOR")
    print("="*60)
    
    from services.broker_gateway.ib_client import IBClient
    
    # Initialize
    client = IBClient()
    executor = PremarketExecutor(client)
    
    # Check current session
    session = executor.get_current_session()
    print(f"\n📅 Current session: {session.value}")
    
    # Test plan
    test_plan = {
        'symbol': 'SPY',
        'side': 'SELL',
        'quantity': 10,
        'price_range': [628.00, 632.00],
        'urgency': 'NORMAL',
        'terminate_on_open': True,
        'max_duration': 300  # 5 minutes test
    }
    
    print(f"\n📋 Test plan:")
    print(f"   Symbol: {test_plan['symbol']}")
    print(f"   Side: {test_plan['side']}")
    print(f"   Quantity: {test_plan['quantity']}")
    print(f"   Price range: ${test_plan['price_range'][0]:.2f} - ${test_plan['price_range'][1]:.2f}")
    
    # Execute
    if session in [MarketSession.PREMARKET, MarketSession.AFTERHOURS]:
        print(f"\n✅ Extended hours active - executing...")
        
        # Connect to TWS
        if client.connect():
            result = executor.execute_extended_hours(test_plan)
            
            print(f"\n✅ Execution complete:")
            print(f"   Success: {result['success']}")
            print(f"   Fill rate: {result['fill_rate']:.1f}%")
            
            client.disconnect()
        else:
            print(f"❌ Failed to connect to TWS")
    else:
        print(f"\n⚠️ Not in extended hours - session is {session.value}")
        print(f"   Premarket: 4:00 AM - 9:30 AM ET")
        print(f"   Afterhours: 4:00 PM - 8:00 PM ET")
    
    return executor


if __name__ == "__main__":
    test_premarket_executor()