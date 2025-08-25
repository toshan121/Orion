#!/usr/bin/env python3
"""
BROKER GATEWAY WITH REDIS
Subscribes to execution_orders, sends to IB, publishes broker events
"""

import sys
import json
import redis
import time
import os
import signal
import atexit
from datetime import datetime, timezone
from typing import Dict, Optional
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from services.risk_manager.market_hours_validator import MarketHoursValidator
from services.broker_gateway.commission_calculator import CommissionCalculator, Broker, CommissionStructure


class BrokerGateway:
    """
    Gateway between SOR and Interactive Brokers
    Handles order execution and status updates
    """
    
    def __init__(self):
        # Get Redis config from environment
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        redis_port = int(os.getenv('REDIS_PORT', '6379'))
        
        # Redis connection pool to prevent connection exhaustion
        self.redis_pool = redis.ConnectionPool(
            host=redis_host,
            port=redis_port,
            decode_responses=True,
            max_connections=10,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
            health_check_interval=30
        )
        
        # Redis connection with timeout and retry settings
        self.redis_client = redis.Redis(connection_pool=self.redis_pool)
        print(f"🔗 Connecting to Redis at {redis_host}:{redis_port}")
        
        # Test connection
        self.redis_client.ping()
        print("✅ Broker Gateway connected to Redis")
        
        # MongoDB connection with auth from .env
        mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        self.mongo_client = MongoClient(mongo_conn)
        self.db = self.mongo_client['orion']
        self.trades_collection = self.db['trades']
        print("✅ Broker Gateway connected to MongoDB")
        
        # IB client
        self.ib_client = None
        
        # Market hours validator (NYSE calendar, Eastern Time)
        self.market_validator = MarketHoursValidator()
        
        # Commission calculator (IB Fixed pricing by default)
        self.commission_calc = CommissionCalculator(
            Broker.IB, 
            CommissionStructure.IB_FIXED
        )
        
        # Subscriber
        print("🚨 DEBUG: Initializing Redis subscriber")
        try:
            self.subscriber = self.redis_client.pubsub()
            print("🚨 DEBUG: Redis subscriber initialized successfully")
        except Exception as e:
            print(f"❌ ERROR initializing Redis subscriber: {e}")
            import traceback
            traceback.print_exc()
        self.running = True
        
        # Statistics
        self.orders_sent = 0
        self.orders_filled = 0
        self.orders_failed = 0
        
        # Risk limits
        self.DAILY_LOSS_LIMIT = float(os.getenv('DAILY_LOSS_LIMIT', '100000'))  # Temporarily increased for testing
        self.MAX_ORDER_SIZE = {
            'default': int(os.getenv('MAX_ORDER_SIZE_DEFAULT', '1000')),
            'SPY': int(os.getenv('MAX_ORDER_SIZE_SPY', '5000')),
            'QQQ': int(os.getenv('MAX_ORDER_SIZE_QQQ', '3000'))
        }
        self.daily_pnl = 0.0
        
        # Register cleanup handlers
        atexit.register(self.cleanup)
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def connect_ib(self) -> bool:
        """Connect to Interactive Brokers"""
        # Get connection details from environment
        host = os.getenv('IB_BROKER_HOST', '192.168.0.15')
        port = int(os.getenv('IB_BROKER_PORT', '4002'))  # Default to Gateway port

        # Use consistent client ID from environment, with fallback
        client_id = int(os.getenv('IBKR_CLIENT_ID', '99'))  # Changed to 99 to avoid blocked IDs
        print(f"   Using client ID: {client_id}")

        print(f"🔌 Connecting to IB Gateway at {host}:{port}...")
        print(f"⚠️ Using BROKER port {port} for order execution (NOT data port)")

        self.ib_client = IBClient(client_id=client_id)

        try:
            print("� Starting IB connection...")
            success = self.ib_client.connect_and_run(host, port, client_id)

            if not success:
                print("❌ IB connection failed")
                return False

            print(f"✅ Connected to IB (order ID: {self.ib_client.next_order_id})")

            # Request current positions
            print("� Requesting current positions...")
            try:
                self.ib_client.reqPositions()
                time.sleep(3)  # Give it time to receive positions

                if hasattr(self.ib_client, 'positions') and self.ib_client.positions:
                    print(f"📊 Loaded {len(self.ib_client.positions)} positions")
                    for symbol, pos_data in self.ib_client.positions.items():
                        position = pos_data.get('position', 0)
                        if position != 0:
                            print(f"   • {symbol}: {position} shares")
                else:
                    print("📊 No positions found")
            except Exception as e:
                print(f"⚠️ Position loading error: {e}")
                # Don't fail connection for position errors

            print("📦 Ready for order execution")
            return True

        except Exception as e:
            # LOUD ERROR REPORTING
            print(f"\n{'🚨'*20}")
            print(f"🚨 CRITICAL IB CONNECTION ERROR 🚨")
            print(f"{'🚨'*20}")
            print(f"❌ Error: {e}")
            print(f"❌ Type: {type(e).__name__}")
            print(f"❌ Host: {host}:{port}")
            print(f"❌ Client ID: {client_id}")
            print(f"❌ Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")

            import traceback
            print(f"\n📋 FULL TRACEBACK:")
            traceback.print_exc()

            print(f"\n🔧 TROUBLESHOOTING STEPS:")
            print(f"1. Check if IB Gateway is running")
            print(f"2. Verify API is enabled in IB Gateway")
            print(f"3. Try different client ID")
            print(f"4. Restart IB Gateway")
            print(f"5. Check network connectivity")
            print(f"{'🚨'*20}\n")

            # Ensure cleanup on failure
            self._cleanup_ib_connection()
            return False

    def _cleanup_ib_connection(self):
        """Clean up IB connection resources"""
        try:
            if hasattr(self, 'ib_client') and self.ib_client:
                print("🔌 Cleaning up IB connection...")
                self.ib_client._force_disconnect()
                self.ib_client = None
                print("✅ IB connection cleanup complete")
        except Exception as e:
            print(f"⚠️ Error during IB cleanup: {e}")

    def shutdown(self):
        """Shutdown broker gateway with proper cleanup"""
        try:
            print("🛑 Shutting down Broker Gateway...")

            # Stop Redis subscriber
            if hasattr(self, 'subscriber_thread') and self.subscriber_thread:
                print("   Stopping Redis subscriber...")
                self.running = False
                if self.subscriber_thread.is_alive():
                    self.subscriber_thread.join(timeout=5)

            # Cleanup IB connection
            self._cleanup_ib_connection()

            # Close Redis connection
            if hasattr(self, 'redis_client') and self.redis_client:
                print("   Closing Redis connection...")
                self.redis_client.close()

            print("✅ Broker Gateway shutdown complete")

        except Exception as e:
            print(f"⚠️ Error during shutdown: {e}")
            import traceback
            traceback.print_exc()
    
    def start(self):
        """Start listening for execution orders and cancel requests"""
        
        print("🚨 DEBUG: start() called")
        
        # Connect to IB first
        try:
            print("🚨 DEBUG: About to call connect_ib()")
            ib_connected = self.connect_ib()
            print(f"🚨 DEBUG: connect_ib() returned: {ib_connected}")
            
            if not ib_connected:
                print("❌ Cannot start without IB connection")
                return
        except Exception as e:
            print(f"🚨🚨🚨 ERROR in connect_ib(): {e}")
            import traceback
            traceback.print_exc()
            return
        
        print("🚨 DEBUG: IB connected successfully, continuing with start()")
        print("🚀 Broker Gateway starting...")
        
        # Display current market status (NYSE calendar, Eastern Time)
        session_info = self.market_validator.get_session_info()
        is_open, session = self.market_validator.is_market_open(extended_hours=True)
        
        print("\n📊 Market Status (NYSE Calendar):")
        print(f"   Current Time ET: {session_info['current_time_et']}")
        print(f"   Session: {session}")
        print(f"   Market Open: {'✅ YES' if is_open else '❌ NO'}")
        
        if session in ['PREMARKET', 'AFTERHOURS']:
            print(f"   ⚡ EXTENDED HOURS MODE - Using custom dynamic peg for pegged orders")
            print(f"   (IB native pegged orders don't work in {session})")
        elif session == 'REGULAR':
            print(f"   📈 REGULAR HOURS - Using native IB pegged orders")
        else:
            print(f"   💤 Market is CLOSED")
            if 'next_open' in session_info:
                print(f"   Next Open: {session_info['next_open']}")
        
        print()
        
        # Subscribe to both execution and cancel channels
        print("🚨 DEBUG: About to subscribe to Redis channels")
        try:
            # Create a fresh subscriber
            self.subscriber = self.redis_client.pubsub(ignore_subscribe_messages=False)
            print("🚨 DEBUG: Created fresh Redis subscriber")
            
            # Subscribe to channels
            self.subscriber.subscribe('orion:execution_orders')
            self.subscriber.subscribe('orion:cancel_requests')
            print("📡 Subscribed to: orion:execution_orders, orion:cancel_requests")
            
            # Verify subscription
            channels = self.subscriber.channels
            print(f"🚨 DEBUG: Subscribed channels: {channels}")
            
            # Process subscription confirmation messages
            for i in range(5):  # Process a few messages to confirm subscription
                message = self.subscriber.get_message(timeout=0.5)
                print(f"🚨 DEBUG: Subscription confirmation message: {message}")
                if not message:
                    break
            
            # Test publish to verify Redis is working
            test_message = {"test": True, "timestamp": time.time()}
            self.redis_client.publish('orion:test', json.dumps(test_message))
            print("🚨 DEBUG: Published test message to orion:test")
            
            # Verify we can receive messages
            print("🚨 DEBUG: Testing message reception...")
            self.redis_client.publish('orion:execution_orders', json.dumps({"test": True, "timestamp": time.time()}))
            time.sleep(1)  # Give time for message to be processed
            test_message = self.subscriber.get_message(timeout=0.5)
            print(f"🚨 DEBUG: Test message received: {test_message}")
            
        except Exception as e:
            print(f"❌ ERROR subscribing to Redis channels: {e}")
            import traceback
            traceback.print_exc()
        
        # Process messages with timeout
        print("🚨 DEBUG: Starting main message processing loop")
        while self.running:
            try:
                # Use get_message with timeout to avoid blocking forever
                message = self.subscriber.get_message(timeout=1.0)
                
                # Debug: Print message received status
                if message:
                    print(f"🚨 DEBUG: Received message: {message}")
                
                if message and message.get('type') == 'message':
                    try:
                        channel = message.get('channel')
                        print(f"🚨 DEBUG: Processing message from channel: {channel}")
                        if channel == 'orion:execution_orders':
                            data = message.get('data', '{}')
                            print(f"🚨 DEBUG: Processing execution order: {data[:100]}...")
                            self.process_execution_order(data)
                        elif channel == 'orion:cancel_requests':
                            data = message.get('data', '{}')
                            print(f"🚨 DEBUG: Processing cancel request: {data[:100]}...")
                            self.process_cancel_request(data)
                    except Exception as e:
                        print(f"❌ Error processing message: {e}")
                        import traceback
                        traceback.print_exc()
                
                # Periodically check for new messages on the channel
                if int(time.time()) % 10 == 0:  # Every 10 seconds
                    print("🚨 DEBUG: Checking for new messages on channels")
                    # Publish a test message to ourselves to verify the channel is working
                    self.redis_client.publish('orion:test', json.dumps({"test": True, "timestamp": time.time()}))
                        
                # Periodic health check
                if int(time.time()) % 30 == 0:
                    try:
                        self.redis_client.ping()
                    except redis.ConnectionError:
                        print("⚠️ Redis connection lost, attempting reconnect...")
                        redis_host = os.getenv('REDIS_HOST', 'localhost')
                        redis_port = int(os.getenv('REDIS_PORT', '6379'))
                        self.redis_pool = redis.ConnectionPool(
                            host=redis_host,
                            port=redis_port,
                            decode_responses=True,
                            max_connections=10,
                            socket_connect_timeout=5,
                            socket_timeout=5,
                            retry_on_timeout=True,
                            health_check_interval=30
                        )
                        self.redis_client = redis.Redis(connection_pool=self.redis_pool)
                        self.subscriber = self.redis_client.pubsub()
                        self.subscriber.subscribe(['orion:execution_orders', 'orion:cancel_requests'])
                        print("✅ Reconnected to Redis")
                        
            except redis.TimeoutError:
                # Normal timeout, continue
                continue
            except redis.ConnectionError as e:
                print(f"❌ Redis connection error: {e}")
                time.sleep(1)
            except Exception as e:
                print(f"❌ Unexpected error: {e}")
                time.sleep(1)
    
    def check_kill_switch(self) -> tuple:
        """Check if kill switch is activated"""
        # Check file
        if os.path.exists('/tmp/orion_kill_switch'):
            return True, "Kill switch file detected"
        
        # Check Redis
        if self.redis_client.get('orion:kill_switch') == '1':
            return True, "Kill switch activated in Redis"
        
        return False, None
    
    def liquidate_all_positions(self):
        """Emergency liquidation of all positions"""
        print("\n🚨 KILL SWITCH ACTIVATED - LIQUIDATING ALL POSITIONS")
        
        if not self.ib_client or not hasattr(self.ib_client, 'positions'):
            print("   ❌ No positions to liquidate")
            return
        
        for symbol, pos_data in self.ib_client.positions.items():
            position = pos_data.get('position', 0)
            if position != 0:
                side = 'SELL' if position > 0 else 'BUY'
                quantity = abs(position)
                
                print(f"   💸 Liquidating {symbol}: {side} {quantity} shares")
                
                # Create emergency market order
                from ibapi.order import Order as IBOrder
                emergency_order = IBOrder()
                emergency_order.action = side
                emergency_order.totalQuantity = quantity
                emergency_order.orderType = "MKT"  # Market order for immediate execution
                emergency_order.tif = "IOC"
                emergency_order.transmit = True
                
                # Place liquidation order
                contract = self.ib_client.create_stock_contract(symbol)
                order_id = self.ib_client.place_order(
                    f"LIQUIDATE_{symbol}_{time.time()}", 
                    contract, 
                    emergency_order
                )
                
                print(f"      Order {order_id} placed for {symbol}")
        
        print("   ✅ All liquidation orders sent")
    
    def process_execution_order(self, message: str):
        """Process an execution order from SOR"""
        
        print(f"🚨 DEBUG: Processing execution order with raw data: {message[:100]}...")
        
        # Decode message if it's bytes
        if isinstance(message, bytes):
            try:
                message = message.decode('utf-8')
                print(f"🚨 DEBUG: Decoded message from bytes: {message[:100]}...")
            except Exception as e:
                print(f"❌ Error decoding message bytes: {e}")
                return
        
        # Parse the JSON message
        try:
            data = json.loads(message)
            print(f"🚨 DEBUG: Parsed JSON message: {data}")
        except Exception as e:
            print(f"❌ Error parsing JSON message: {e}")
            return
        
        # Extract order details
        order = data.get('data', {})
        print(f"🚨 DEBUG: Extracted order data: {order}")
        
        # CRITICAL: Check kill switch FIRST
        kill_active, reason = self.check_kill_switch()
        if kill_active:
            print(f"\n🚨 KILL SWITCH ACTIVE: {reason}")
            print("   ❌ Rejecting all new orders")
            
            # Liquidate if first time detecting
            if not hasattr(self, '_kill_switch_handled'):
                self._kill_switch_handled = True
                self.liquidate_all_positions()
            
            # Reject the order
            self.publish_execution_result(order, {
                'success': False,
                'error': f'KILL SWITCH: {reason}'
            }, 'REJECTED')
            return
        
        # We already parsed the message earlier, no need to parse again
        # This was causing a silent failure - we were parsing the message twice
        # order = data.get('data', {})
        
        print(f"\n📨 Executing order: {order.get('parent_order_id')}")
        print(f"   Symbol: {order.get('symbol')}")
        print(f"   Side: {order.get('side')}")
        print(f"   Quantity: {order.get('quantity')}")
        print(f"   Venue: {order.get('venue')}")
        
        # Check market hours (NYSE calendar, Eastern Time)
        is_open, session = self.market_validator.is_market_open(extended_hours=True)
        session_info = self.market_validator.get_session_info()
        
        print(f"   🕐 Market Session: {session} ({session_info['current_time_et']})")
        
        # CRITICAL: Check daily loss limit
        if self.daily_pnl < -self.DAILY_LOSS_LIMIT:
            print(f"   ❌ DAILY LOSS LIMIT EXCEEDED: ${abs(self.daily_pnl):.2f}")
            self.publish_execution_result(order, {
                'success': False,
                'error': f'Daily loss limit exceeded: ${abs(self.daily_pnl):.2f}'
            }, 'REJECTED')
            # Activate kill switch
            self.redis_client.set('orion:kill_switch', '1')
            print("   🚨 KILL SWITCH ACTIVATED DUE TO LOSS LIMIT")
            return
        
        # Check max order size
        symbol = order.get('symbol')
        quantity = order.get('quantity', 0)
        max_size = self.MAX_ORDER_SIZE.get(symbol, self.MAX_ORDER_SIZE['default'])
        
        if quantity > max_size:
            print(f"   ❌ ORDER SIZE EXCEEDED: {quantity} > {max_size} max")
            self.publish_execution_result(order, {
                'success': False,
                'error': f'Order size {quantity} exceeds max {max_size}'
            }, 'REJECTED')
            return
        
        # CRITICAL: Check positions before SELL orders
        if order.get('side') == 'SELL':
            position_check = self.check_position_for_sell(order.get('symbol'), order.get('quantity'))
            if not position_check['allowed']:
                print(f"   ❌ SELL REJECTED: {position_check['reason']}")
                self.orders_failed += 1
                self.publish_execution_result(order, {
                    'success': False,
                    'error': position_check['reason']
                }, 'REJECTED')
                return
        
        self.orders_sent += 1
        
        # Route to appropriate executor based on venue AND market session
        venue = order.get('venue')
        result = None
        
        try:
            print(f"   🚀 Routing order to venue: {venue}")
            
            # Verify IB client is connected before attempting to execute
            if not self.ib_client or not self.ib_client.connected:
                error_msg = "IB client is not connected"
                print(f"   ❌ ERROR: {error_msg}")
                self.orders_failed += 1
                self.publish_execution_result(order, {'error': error_msg}, 'ERROR')
                return
            
            # Execute based on venue
            if venue == 'IB_PREMARKET':
                result = self.execute_premarket(order)
            elif venue == 'IB_PEGGED':
                result = self.execute_pegged(order)
            elif venue == 'IB_ADAPTIVE':
                result = self.execute_adaptive(order)
            elif venue == 'IB_MARKETABLE_LIMIT':
                result = self.execute_marketable_limit(order)
            else:
                result = self.execute_smart(order)
            
            # Verify result is valid
            if result is None:
                error_msg = "Execution returned None result"
                print(f"   ❌ ERROR: {error_msg}")
                self.orders_failed += 1
                self.publish_execution_result(order, {'error': error_msg}, 'ERROR')
                return
            
            # Process result
            if result and result.get('success'):
                print(f"   ✅ Order executed successfully")
                self.orders_filled += result.get('filled', 0) > 0
                
                # Update daily P&L (simplified - in production use proper calculation)
                if result.get('filled', 0) > 0:
                    fill_value = result.get('filled', 0) * result.get('avg_price', 0)
                    if order.get('side') == 'SELL':
                        self.daily_pnl += fill_value  # Money in
                    else:
                        self.daily_pnl -= fill_value  # Money out
                    print(f"   💰 Daily P&L: ${self.daily_pnl:.2f}")
                
                self.publish_execution_result(order, result, 'SUCCESS')
                
                # Print MongoDB document if complete
                if result.get('filled', 0) >= order.get('quantity', 0):
                    self.print_mongo_document(order, result)
            else:
                error_msg = result.get('error', 'Unknown execution failure')
                print(f"   ❌ Order execution failed: {error_msg}")
                self.orders_failed += 1
                self.publish_execution_result(order, result, 'FAILED')
                
        except Exception as e:
            print(f"   ❌ Execution error: {e}")
            import traceback
            traceback.print_exc()
            self.orders_failed += 1
            self.publish_execution_result(order, {'error': str(e)}, 'ERROR')
    
    def process_cancel_request(self, message: str):
        """Process a cancel request"""
        
        # Parse message
        data = json.loads(message)
        cancel_data = data.get('data', {})
        
        order_id = cancel_data.get('order_id')
        reason = cancel_data.get('reason', 'USER_REQUESTED')
        trace_id = cancel_data.get('trace_id')
        
        print(f"\n🚫 Cancel request: {order_id}")
        print(f"   Reason: {reason}")
        
        # Cancel with IB
        success = False
        if self.ib_client:
            try:
                # Try to get IB order ID
                ib_order_id = None
                for ib_id, status in self.ib_client.order_statuses.items():
                    if status.get('parent_order_id') == order_id:
                        ib_order_id = ib_id
                        break
                
                if ib_order_id:
                    success = self.ib_client.cancel_order(ib_order_id, wait_for_confirmation=True)
                    print(f"   {'✅' if success else '❌'} Cancel {'succeeded' if success else 'failed'}")
                else:
                    print(f"   ❌ Order not found in IB")
                    
            except Exception as e:
                print(f"   ❌ Cancel error: {e}")
        
        # Publish cancel result
        cancel_event = {
            'order_id': order_id,
            'trace_id': trace_id,
            'action': 'CANCEL',
            'success': success,
            'reason': reason,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        self.redis_client.publish(
            'orion:broker_events',
            json.dumps({
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'data': cancel_event
            })
        )
    
    def get_last_price(self, symbol: str) -> float:
        """Get last traded price for a symbol"""
        try:
            if self.ib_client:
                # Try to get from IB
                contract = Stock(symbol, 'SMART', 'USD')
                ticker = self.ib_client.reqMktData(contract)
                self.ib_client.sleep(0.5)  # Wait for data
                
                if ticker.last and ticker.last > 0:
                    return ticker.last
                elif ticker.close and ticker.close > 0:
                    return ticker.close
            
            # Fallback: get from last trade
            last_trade = self.trades_collection.find_one(
                {'symbol': symbol, 'status': 'FILLED'},
                sort=[('completed_at', -1)]
            )
            if last_trade:
                return last_trade.get('avg_price', 0)
            
            return 0
        except Exception as e:
            print(f"   ⚠️ Could not get last price for {symbol}: {e}")
            return 0
    
    def check_position_for_sell(self, symbol: str, quantity: int) -> Dict:
        """Check if we have enough shares to sell"""
        
        # Get current positions from IB
        positions = {}
        if self.ib_client and hasattr(self.ib_client, 'positions'):
            positions = self.ib_client.positions
        
        # Get position data
        pos_data = positions.get(symbol, {})
        if isinstance(pos_data, dict):
            current_position = pos_data.get('position', 0)
        else:
            current_position = 0
        
        if current_position <= 0:
            return {
                'allowed': False,
                'reason': f'No position in {symbol} (have: {current_position}, need: {quantity})'
            }
        
        if current_position < quantity:
            return {
                'allowed': False,
                'reason': f'Insufficient position in {symbol} (have: {current_position}, need: {quantity})'
            }
        
        print(f"   ✅ Position check passed: {symbol} has {current_position} shares")
        return {'allowed': True, 'current_position': current_position}
    
    def execute_direct_ib_order(self, order: Dict, order_type: str = "LMT") -> Dict:
        """Execute order directly through IB"""
        
        print(f"   🎯 Direct IB order execution starting")
        
        # Check if IB client is connected
        if not self.ib_client:
            error_msg = "IB client not initialized"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
            
        if not self.ib_client.connected:
            error_msg = "IB client not connected"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
        
        # Extract order details
        try:
            symbol = order['symbol']
            side = order['side']
            quantity = order['quantity']
            print(f"   📋 Order details: {symbol} {side} {quantity} shares")
        except KeyError as e:
            error_msg = f"Missing required order field: {e}"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
        
        # Get price for limit orders
        last_price = None
        try:
            from services.market_data.alpaca_realtime_prices import get_realtime_price
            last_price = get_realtime_price(symbol)
            print(f"   📊 Using Alpaca price: ${last_price:.2f}")
        except Exception as e:
            print(f"   ⚠️ Alpaca price error: {e}")
            # Try to get price from IB
            try:
                last_price = self.ib_client.get_last_price(symbol, timeout=1)
                print(f"   📊 Using IB price: ${last_price:.2f}")
            except Exception as e2:
                print(f"   ⚠️ IB price error: {e2}")
                last_price = 100.0  # Default fallback
                print(f"   ⚠️ Using default price: ${last_price:.2f}")
        
        # Create IB order
        try:
            from ibapi.order import Order as IBOrder
            ib_order = IBOrder()
            ib_order.action = side
            ib_order.totalQuantity = quantity
            ib_order.orderType = order_type
            
            if order_type == "LMT":
                # Set limit price based on side
                if side == 'BUY':
                    ib_order.lmtPrice = round(last_price * 1.001, 2)  # Slightly above
                else:
                    ib_order.lmtPrice = round(last_price * 0.999, 2)  # Slightly below
                print(f"   💲 Using limit price: ${ib_order.lmtPrice:.2f}")
            
            ib_order.tif = "GTC"
            ib_order.transmit = True
            
            # Place order
            contract = self.ib_client.create_stock_contract(symbol)
            if not contract:
                error_msg = f"Failed to create contract for {symbol}"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
                
            print(f"   🚀 Placing order: {side} {quantity} {symbol} @ {order_type}")
            order_id = None
            try:
                order_id = self.ib_client.place_order(
                    f"ord_{time.time()}", 
                    contract, 
                    ib_order
                )
            except Exception as e:
                error_msg = f"Exception placing order: {str(e)}"
                print(f"   ❌ ERROR: {error_msg}")
                import traceback
                traceback.print_exc()
                return {'success': False, 'error': error_msg}
            
            if not order_id:
                error_msg = "Failed to place order - no order ID returned"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
            
            print(f"   📝 Order placed with ID: {order_id}")
            
            # Wait for fill
            print(f"   ⏱️ Waiting for order status...")
            time.sleep(3)
            
            # Check status
            with self.ib_client.order_status_lock:
                if order_id in self.ib_client.order_statuses:
                    status = self.ib_client.order_statuses[order_id]
                    filled = status.get('filled', 0)
                    if isinstance(filled, str):
                        filled = float(filled)
                    
                    status_str = status.get('status', 'UNKNOWN')
                    print(f"   📊 Order status: {status_str}, filled: {filled}")
                    
                    if filled > 0:
                        avg_price = status.get('avgFillPrice', 0)
                        print(f"   ✅ Order filled: {filled} shares @ ${avg_price:.2f}")
                        return {
                            'success': True,
                            'filled': filled,
                            'avg_price': avg_price,
                            'time': 3
                        }
                    else:
                        error_msg = f"Order not filled (status: {status_str})"
                        print(f"   ⚠️ {error_msg}")
                else:
                    error_msg = f"No status found for order ID: {order_id}"
                    print(f"   ⚠️ {error_msg}")
            
            return {'success': False, 'error': 'Order not filled'}
            
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            print(f"   ❌ ERROR: {error_msg}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': error_msg}
    
    def execute_premarket(self, order: Dict) -> Dict:
        """Execute for premarket - use direct IB order"""
        print(f"   🌅 Executing premarket order")
        
        # Verify IB client is connected
        if not self.ib_client or not self.ib_client.connected:
            error_msg = "IB client not connected"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
        
        try:
            # Extract order details
            symbol = order.get('symbol')
            side = order.get('side')
            quantity = order.get('quantity')
            
            if not symbol or not side or not quantity:
                error_msg = "Missing required order fields"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
            
            print(f"   📋 Premarket order details: {symbol} {side} {quantity} shares")
            
            # Execute using direct IB order with LMT type
            result = self.execute_direct_ib_order(order, "LMT")
            
            if result.get('success'):
                print(f"   ✅ Premarket order executed successfully")
            else:
                print(f"   ❌ Premarket order failed: {result.get('error', 'Unknown error')}")
                
            return result
            
        except Exception as e:
            error_msg = f"Premarket order error: {str(e)}"
            print(f"   ❌ ERROR: {error_msg}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': error_msg}
    
    def execute_pegged(self, order: Dict, limit_price: float = None) -> Dict:
        """Execute pegged order - simplified"""
        print(f"   📌 Executing pegged order")
        
        # Verify IB client is connected
        if not self.ib_client or not self.ib_client.connected:
            error_msg = "IB client not connected"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
        
        try:
            # Extract order details
            symbol = order.get('symbol')
            side = order.get('side')
            quantity = order.get('quantity')
            
            if not symbol or not side or not quantity:
                error_msg = "Missing required order fields"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
            
            print(f"   📋 Pegged order details: {symbol} {side} {quantity} shares")
            
            # Execute using direct IB order with LMT type
            result = self.execute_direct_ib_order(order, "LMT")
            
            if result.get('success'):
                print(f"   ✅ Pegged order executed successfully")
            else:
                print(f"   ❌ Pegged order failed: {result.get('error', 'Unknown error')}")
                
            return result
            
        except Exception as e:
            error_msg = f"Pegged order error: {str(e)}"
            print(f"   ❌ ERROR: {error_msg}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': error_msg}
    
    def execute_adaptive(self, order: Dict) -> Dict:
        """Execute adaptive algorithm that dynamically adjusts based on market conditions"""
        
        # Verify IB client is connected
        if not self.ib_client or not self.ib_client.connected:
            error_msg = "IB client not connected"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
        
        try:
            # Extract order details
            symbol = order.get('symbol')
            side = order.get('side')
            quantity = order.get('quantity')
            
            if not symbol or not side or not quantity:
                error_msg = "Missing required order fields"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
            
            urgency = order.get('urgency', 'normal').upper()
            
            print(f"   🎯 ADAPTIVE ALGO: {symbol} {side} x{quantity}")
            print(f"   Urgency: {urgency}")
            
            # Initialize default values
            last_price = 100.0
            bid = 99.0
            ask = 101.0
            market_data_source = None
            
            # Try to get market data from Alpaca first
            try:
                from services.market_data.alpaca_realtime_prices import get_realtime_quote
                quote_data = get_realtime_quote(symbol)
                if quote_data and quote_data.get('bid_price') and quote_data.get('ask_price'):
                    bid = quote_data.get('bid_price')
                    ask = quote_data.get('ask_price')
                    last_price = quote_data.get('last_price', (bid + ask) / 2)
                    market_data_source = "Alpaca"
                    print(f"   📊 Alpaca market data received")
                else:
                    print(f"   ⚠️ Alpaca data unavailable or incomplete")
            except Exception as alpaca_error:
                print(f"   ⚠️ Alpaca data error: {str(alpaca_error)}")
            
            # Fallback to IB if Alpaca fails
            if not market_data_source:
                # TEMPORARILY SKIP IB MARKET DATA REQUESTS - NO SUBSCRIPTION
                print(f"   ⚠️ SKIPPING IB market data request (no subscription)")
                print(f"   📊 Using default prices for testing")
                market_data_source = "DEFAULT"
                # try:
                #     contract = self.ib_client.create_stock_contract(symbol)
                #     if not contract:
                #         error_msg = f"Failed to create contract for {symbol}"
                #         print(f"   ❌ ERROR: {error_msg}")
                #         return {'success': False, 'error': error_msg}
                        
                #     ticker = self.ib_client.reqMktData(contract)
                #     self.ib_client.sleep(1.0)  # Wait longer for data
                    
                #     if ticker and (ticker.bid > 0 or ticker.ask > 0 or ticker.last > 0):
                #         bid = ticker.bid if ticker.bid and ticker.bid > 0 else last_price * 0.99
                #         ask = ticker.ask if ticker.ask and ticker.ask > 0 else last_price * 1.01
                #         last_price = ticker.last if ticker.last and ticker.last > 0 else (bid + ask) / 2
                #         market_data_source = "IB"
                #         print(f"   📊 IB market data received")
                #     else:
                #         print(f"   ⚠️ IB market data unavailable or incomplete")
                # except Exception as ib_error:
                #     print(f"   ⚠️ IB market data error: {str(ib_error)}")
            
            # Verify we have valid market data
            if bid <= 0 or ask <= 0 or last_price <= 0:
                error_msg = "Unable to get valid market data"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
                
            print(f"   📊 Market ({market_data_source}): Bid ${bid:.2f} / Ask ${ask:.2f} / Last ${last_price:.2f}")
            
            # Calculate spread
            spread = ask - bid
            spread_pct = (spread / last_price) * 100 if last_price > 0 else 0
            print(f"   📈 Spread: ${spread:.2f} ({spread_pct:.2f}%)")
            
            # ADAPTIVE LOGIC: Adjust aggressiveness based on spread and urgency
            if urgency == 'HIGH' or spread_pct > 1.0:
                # Wide spread or urgent: Use aggressive marketable limit
                print(f"   ⚡ Wide spread or urgent - using aggressive pricing")
                if side == 'BUY':
                    limit_price = ask * 1.02  # Cross the ask by 2%
                else:
                    limit_price = bid * 0.98  # Cross the bid by 2%
                algo_type = "AGGRESSIVE"
                
            elif urgency == 'LOW' or spread_pct < 0.1:
                # Tight spread or patient: Use passive limit at mid
                print(f"   🐌 Tight spread or patient - using passive pricing")
                mid = (bid + ask) / 2
                if side == 'BUY':
                    limit_price = mid * 0.999  # Slightly below mid
                else:
                    limit_price = mid * 1.001  # Slightly above mid
                algo_type = "PASSIVE"
                
            else:
                # Normal: Start at mid, will adjust if no fill
                print(f"   📊 Normal conditions - starting at midpoint")
                limit_price = (bid + ask) / 2
                algo_type = "MIDPOINT"
            
            # Ensure limit price is valid
            if not limit_price or limit_price <= 0:
                error_msg = "Invalid limit price calculated"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
            
            # Create IB Adaptive Algo Order
            try:
                from ibapi.order import Order as IBOrder
                from ibapi.tag_value import TagValue
                
                ib_order = IBOrder()
                ib_order.action = side
                ib_order.totalQuantity = quantity
                ib_order.orderType = "LMT"
                ib_order.lmtPrice = round(limit_price, 2)
                ib_order.tif = "DAY"
                ib_order.transmit = True
                
                # Add adaptive params for IB
                ib_order.algoStrategy = "Adaptive"
                ib_order.algoParams = []
                ib_order.algoParams.append(TagValue("adaptivePriority", 
                    "Urgent" if urgency == "HIGH" else "Patient" if urgency == "LOW" else "Normal"))
                
                print(f"   💰 Adaptive {algo_type}: {side} @ ${ib_order.lmtPrice:.2f}")
            except Exception as order_error:
                error_msg = f"Error creating order: {str(order_error)}"
                print(f"   ❌ ERROR: {error_msg}")
                import traceback
                traceback.print_exc()
                return {'success': False, 'error': error_msg}
            
            # Place order
            try:
                order_id = self.ib_client.place_order(
                    f"adpt_{time.time()}", 
                    contract, 
                    ib_order
                )
                
                if not order_id:
                    error_msg = "Failed to place order - no order ID returned"
                    print(f"   ❌ ERROR: {error_msg}")
                    return {'success': False, 'error': error_msg}
                
                print(f"   ✅ Adaptive order placed with ID: {order_id}")
                
                # Wait for initial status
                print(f"   ⏱️ Waiting for order status...")
                time.sleep(3)
                
                # Check status
                with self.ib_client.order_status_lock:
                    if order_id in self.ib_client.order_statuses:
                        status = self.ib_client.order_statuses[order_id]
                        status_str = status.get('status', 'UNKNOWN')
                        print(f"   📊 Order status: {status_str}")
                        
                        return {
                            'success': True,
                            'order_id': order_id,
                            'status': status_str,
                            'message': f"Adaptive {algo_type} order placed"
                        }
                    else:
                        print(f"   ⚠️ No status found for order ID: {order_id}")
                        return {
                            'success': True,
                            'order_id': order_id,
                            'status': 'PENDING',
                            'message': f"Adaptive {algo_type} order placed, awaiting status"
                        }
                
            except Exception as place_error:
                error_msg = f"Error placing order: {str(place_error)}"
                print(f"   ❌ ERROR: {error_msg}")
                import traceback
                traceback.print_exc()
                return {'success': False, 'error': error_msg}
                    
        except Exception as e:
            error_msg = f"Adaptive algo error: {str(e)}"
            print(f"   ❌ ERROR: {error_msg}")
            import traceback
            traceback.print_exc()
            
            # Fallback to marketable limit
            print(f"   🔄 Falling back to marketable limit order")
            try:
                return self.execute_marketable_limit(order)
            except Exception as fallback_error:
                error_msg = f"Fallback also failed: {str(fallback_error)}"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
    
    def execute_smart(self, order: Dict) -> Dict:
        """Execute smart - simplified"""
        print(f"   🧠 Executing smart order")
        
        # Verify IB client is connected
        if not self.ib_client or not self.ib_client.connected:
            error_msg = "IB client not connected"
            print(f"   ❌ ERROR: {error_msg}")
            return {'success': False, 'error': error_msg}
        
        try:
            # Extract order details
            symbol = order.get('symbol')
            side = order.get('side')
            quantity = order.get('quantity')
            
            if not symbol or not side or not quantity:
                error_msg = "Missing required order fields"
                print(f"   ❌ ERROR: {error_msg}")
                return {'success': False, 'error': error_msg}
            
            print(f"   📋 Smart order details: {symbol} {side} {quantity} shares")
            
            # Execute using direct IB order with LMT type
            result = self.execute_direct_ib_order(order, "LMT")
            
            if result.get('success'):
                print(f"   ✅ Smart order executed successfully")
            else:
                print(f"   ❌ Smart order failed: {result.get('error', 'Unknown error')}")
                
            return result
            
        except Exception as e:
            error_msg = f"Smart order error: {str(e)}"
            print(f"   ❌ ERROR: {error_msg}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': error_msg}
    
    def OLD_execute_pegged(self, order: Dict) -> Dict:
        """Execute using pegged orders - auto-switch to custom impl for extended hours"""
        
        params = order.get('order_params', {})
        strategy = params.get('type', 'SMART_PEG')
        urgency = params.get('urgency', 'NORMAL')
        
        # Check market session (NYSE calendar, Eastern Time)
        is_open, session = self.market_validator.is_market_open(extended_hours=True)
        
        # Check if we should force custom implementation (for testing or when preferred)
        use_custom = params.get('force_custom', False)
        
        # CRITICAL: Use our custom dynamic peg for extended hours OR when requested
        # IB's native pegged orders don't work in premarket/afterhours!
        if session in ['PREMARKET', 'AFTERHOURS'] or use_custom:
            if use_custom:
                print(f"   ⚡ Using CUSTOM DYNAMIC PEG (forced) in {session} session")
                print(f"   Urgency: {urgency}")
            else:
                print(f"   ⚡ Using CUSTOM DYNAMIC PEG for {session} session")
                print(f"   (IB native pegged orders don't work in extended hours)")
            
            # Convert urgency to uppercase for consistency
            urgency_upper = urgency.upper() if urgency else "NORMAL"
            
            # Route to our custom implementation based on strategy type
            if strategy == 'MIDPOINT':
                return self.afterhours_peg_simulator.peg_to_midpoint(
                    symbol=order['symbol'],
                    side=order['side'].upper(),
                    quantity=order['quantity'],
                    max_seconds=60,
                    urgency=urgency_upper
                )
            elif strategy == 'PRIMARY':
                return self.afterhours_peg_simulator.peg_to_primary(
                    symbol=order['symbol'],
                    side=order['side'].upper(),
                    quantity=order['quantity'],
                    offset=0.01,
                    max_seconds=60,
                    urgency=urgency_upper
                )
            else:  # SMART_PEG or default
                # Use aggressive peg for urgent, midpoint for others
                if urgency_upper == 'URGENT':
                    return self.afterhours_peg_simulator.aggressive_peg(
                        symbol=order['symbol'],
                        side=order['side'].upper(),
                        quantity=order['quantity'],
                        max_seconds=60,
                        urgency=urgency_upper
                    )
                else:
                    return self.afterhours_peg_simulator.peg_to_midpoint(
                        symbol=order['symbol'],
                        side=order['side'].upper(),
                        quantity=order['quantity'],
                        max_seconds=60,
                        urgency=urgency_upper
                    )
        
        # Regular hours - use standard smart executor with native IB pegged orders
        print(f"   📊 Using standard IB pegged orders for {session} session")
        
        # Handle different pegged strategies
        if strategy == 'MIDPOINT':
            # Force passive midpoint pegging
            urgency = 'PASSIVE'
        elif strategy == 'PRIMARY':
            # Peg to primary exchange (use normal for bid improvement)
            urgency = 'NORMAL'
        elif strategy == 'SMART_PEG':
            # Use the specified urgency
            pass
        
        if order['side'] == 'BUY':
            return self.smart_executor.buy_smart(
                symbol=order['symbol'],
                quantity=order['quantity'],
                urgency=urgency,
                max_seconds=60
            )
        else:
            return self.smart_executor.sell_smart(
                symbol=order['symbol'],
                quantity=order['quantity'],
                urgency=urgency,
                max_seconds=60
            )
    
    def execute_adaptive(self, order: Dict) -> Dict:
        """Execute using adaptive algo"""
        
        # For now, fall back to smart execution
        # TODO: Implement adaptive algo execution
        return self.execute_smart(order)
    
    def execute_marketable_limit(self, order: Dict) -> Dict:
        """Execute using simple marketable limit order"""
        
        # Get current price
        symbol = order['symbol']
        side = order['side']
        quantity = order['quantity']
        
        # Get last price - try Alpaca first, then IB
        last_price = 100.0  # Default
        try:
            from services.market_data.alpaca_realtime_prices import get_realtime_price
            last_price = get_realtime_price(symbol)
            print(f"   📊 Alpaca price: ${last_price:.2f}")
        except Exception as e:
            logger.warning(f"Could not get Alpaca price for {symbol}: {e}")
            if self.ib_client:
                try:
                    last_price = self.ib_client.get_last_price(symbol, timeout=1)
                    print(f"   📊 IB price: ${last_price:.2f}")
                except Exception as e2:
                    logger.warning(f"Could not get IB price for {symbol}: {e2}")
                    print(f"   ⚠️ Using default price: ${last_price:.2f}")
        
        # Create simple limit order with aggressive pricing
        from ibapi.order import Order as IBOrder
        ib_order = IBOrder()
        ib_order.action = side
        ib_order.totalQuantity = quantity
        ib_order.orderType = "LMT"
        
        # MARKETABLE pricing - cross the spread to ensure immediate fill
        # For BUY: Set limit at or above ASK
        # For SELL: Set limit at or below BID
        
        # Small cap stocks need wider margins (10% for small caps, 1% for large caps)
        is_small_cap = last_price < 50  # Simple heuristic: under $50 = small cap
        margin = 0.10 if is_small_cap else 0.01  # 10% for small caps, 1% for large caps
        
        if side == 'BUY':
            # Pay up to margin above last to ensure we hit the ASK
            ib_order.lmtPrice = round(last_price * (1 + margin), 2)
        else:
            # Sell down to margin below last to ensure we hit the BID
            ib_order.lmtPrice = round(last_price * (1 - margin), 2)
        
        ib_order.tif = "IOC"  # Immediate or Cancel
        ib_order.transmit = True
        
        print(f"   💰 Marketable limit: {side} @ ${ib_order.lmtPrice:.2f}")
        
        # Place order
        contract = self.ib_client.create_stock_contract(symbol)
        try:
            order_id = self.ib_client.place_order(
                f"mkt_lmt_{time.time()}", 
                contract, 
                ib_order
            )
            
            if not order_id:
                print("❌ ERROR: IB client returned empty order_id")
                return {'success': False, 'error': 'Failed to place order - empty order ID'}
        except Exception as e:
            print(f"❌ ERROR placing order with IB: {e}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': f'Exception placing order: {str(e)}'}
        
        # Wait for fill (quick since IOC)
        time.sleep(3)
        
        # Check status
        with self.ib_client.order_status_lock:
            if order_id in self.ib_client.order_statuses:
                status = self.ib_client.order_statuses[order_id]
                filled = status.get('filled', 0)
                if isinstance(filled, str):
                    filled = float(filled)
                
                if filled > 0:
                    return {
                        'success': True,
                        'filled': filled,
                        'avg_price': status.get('avgFillPrice', 0),
                        'time': 3
                    }
        
        return {'success': False, 'error': 'Order not filled'}
    
    def execute_smart(self, order: Dict) -> Dict:
        """Execute using smart routing"""
        
        symbol = order.get('symbol')
        side = order.get('side')
        quantity = order.get('quantity')
        urgency = order.get('urgency', 'NORMAL')
        
        print(f"   🧠 Smart execution for {symbol} {side} {quantity} shares (urgency: {urgency})")
        
        # Verify IB client is connected
        if not self.ib_client or not self.ib_client.connected:
            print(f"   ❌ IB client not connected")
            return {'success': False, 'error': 'IB client not connected'}
        
        try:
            # Get current market data
            last_price = 0
            try:
                from services.market_data.alpaca_realtime_prices import get_realtime_quote
                quote_data = get_realtime_quote(symbol)
                if quote_data:
                    last_price = quote_data.get('last_price', 0)
                    print(f"   📊 Market data: ${last_price:.2f}")
            except Exception as e:
                print(f"   ⚠️ Market data error: {e}")
                # IB market data disabled - use default
                print(f"   ⚠️ IB market data disabled, using default price")
                last_price = 100.0  # Default fallback
            
            # Execute using pegged order with improved error handling
            return self.execute_pegged(order)
            
        except Exception as e:
            print(f"   ❌ Smart execution error: {e}")
            import traceback
            traceback.print_exc()
            
            # Fallback to marketable limit
            try:
                print(f"   🔄 Attempting fallback to marketable limit execution")
                return self.execute_marketable_limit(order)
            except Exception as e2:
                print(f"   ❌ Fallback execution error: {e2}")
                traceback.print_exc()
                return {'success': False, 'error': f'Smart execution failed: {e}, fallback failed: {e2}'}
    
    def publish_execution_result(self, order: Dict, result: Dict, status: str):
        """Publish execution result to broker_events with commission"""
        
        # Calculate commission if we have a fill
        commission = 0
        commission_breakdown = {}
        if result.get('filled', 0) > 0 and result.get('avg_price', 0) > 0:
            commission, commission_breakdown = self.commission_calc.calculate_commission(
                quantity=result.get('filled', 0),
                price=result.get('avg_price', 0),
                side=order.get('side', 'BUY').upper()
            )
        
        # CRITICAL: Include trace_id for lifecycle tracking!
        event = {
            'order_id': order.get('parent_order_id'),  # Changed from parent_order_id
            'trace_id': order.get('trace_id'),  # ESSENTIAL for tracking!
            'child_order_id': order.get('child_order_id'),
            'status': status,
            'filled_quantity': result.get('filled', 0),  # Changed key name
            'avg_price': result.get('avg_price', 0),
            'commission': commission,
            'commission_structure': commission_breakdown.get('structure', 'IB Fixed'),
            'execution_time': result.get('execution_time', 0),
            'error': result.get('error'),
            'action': 'EXECUTION_UPDATE'
        }
        
        self.redis_client.publish('orion:broker_events', json.dumps({
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'data': event
        }))
        
        # Update order status
        order_id = order.get('parent_order_id')
        if order_id:
            self.redis_client.setex(
                f"orion:orders:status:{order_id}",
                3600,
                json.dumps({
                    'status': status,
                    'filled': result.get('filled', 0),
                    'updated_at': datetime.now(timezone.utc).isoformat()
                })
            )
        
        print(f"   ➡️ Published result to: orion:broker_events")
    
    def print_mongo_document(self, order: Dict, result: Dict):
        """Save and print final MongoDB document for completed order with commission"""
        
        # Calculate commission
        commission = 0
        commission_structure = 'IB Fixed'
        if result.get('filled', 0) > 0 and result.get('avg_price', 0) > 0:
            commission, breakdown = self.commission_calc.calculate_commission(
                quantity=result.get('filled', 0),
                price=result.get('avg_price', 0),
                side=order.get('side', 'BUY').upper()
            )
            commission_structure = breakdown.get('structure', 'IB Fixed')
        
        # Get arrival price (market price when order was created)
        arrival_price = self.get_last_price(order.get('symbol'))
        
        now = datetime.now(timezone.utc)
        mongo_doc = {
            '_id': order.get('parent_order_id'),
            'parent_order_id': order.get('parent_order_id'),
            'child_order_id': order.get('child_order_id'),
            'trace_id': order.get('trace_id'),  # Added trace_id
            'symbol': order.get('symbol'),
            'side': order.get('side'),
            'requested_quantity': order.get('quantity'),
            'filled_quantity': result.get('filled', 0),
            'avg_price': result.get('avg_price', 0),  # Now will have actual price!
            'arrival_price': arrival_price,  # Market price when order arrived
            'requested_price': order.get('price_hint', result.get('avg_price', 0)),  # What algo wanted
            'commission': commission,
            'commission_structure': commission_structure,
            'net_amount': (result.get('filled', 0) * result.get('avg_price', 0)) - commission if order.get('side') == 'SELL' else
                         (result.get('filled', 0) * result.get('avg_price', 0)) + commission,
            'venue': order.get('venue'),
            'execution_time': result.get('time', 0),  # Fixed: was execution_time
            'status': 'FILLED' if result.get('filled', 0) >= order.get('quantity', 0) else 'PARTIAL',
            'created_at': order.get('created_at', now.isoformat()),  # When order was created
            'completed_at': now.isoformat(),  # When trade completed
            'updated_at': now.isoformat()  # Last update time
        }
        
        # Save to MongoDB
        try:
            self.trades_collection.replace_one(
                {'_id': mongo_doc['_id']},
                mongo_doc,
                upsert=True
            )
            print(f"   💾 Saved to MongoDB trades collection")
        except Exception as e:
            print(f"   ❌ MongoDB save error: {e}")
        
        print(f"\n{'='*60}")
        print("📄 FINAL MONGODB DOCUMENT:")
        print(f"{'='*60}")
        print(json.dumps(mongo_doc, indent=2))
        print(f"{'='*60}\n")
    
    def get_statistics(self) -> Dict:
        """Get broker gateway statistics"""
        return {
            'orders_sent': self.orders_sent,
            'orders_filled': self.orders_filled,
            'orders_failed': self.orders_failed,
            'fill_rate': (self.orders_filled / self.orders_sent * 100) 
                        if self.orders_sent > 0 else 0
        }
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        print(f"\n⚠️ Received signal {signum}, shutting down gracefully...")
        self.shutdown()  # Use new comprehensive shutdown
        sys.exit(0)
    
    def cleanup(self):
        """Clean up all connections"""
        print("\n🧹 Cleaning up connections...")
        
        # Stop running
        self.running = False
        
        # Unsubscribe from Redis
        try:
            if self.subscriber:
                self.subscriber.unsubscribe()
                self.subscriber.close()
        except Exception as e:
            logger.debug(f"Error unsubscribing from Redis: {e}")
        
        # Disconnect from IB
        if self.ib_client:
            try:
                print("   Disconnecting from IB...")
                self.ib_client.disconnect_client()
            except Exception as e:
                logger.debug(f"Error disconnecting from IB: {e}")
        
        # Close MongoDB connection
        try:
            if self.mongo_client:
                self.mongo_client.close()
        except Exception as e:
            logger.debug(f"Error closing MongoDB connection: {e}")
        
        print("   ✅ All connections closed")
    
    def stop(self):
        """Stop the broker gateway"""
        self.cleanup()
        print("🛑 Broker Gateway stopped")


def main():
    """Run the Broker Gateway service"""
    
    print("\n" + "="*60)
    print("🌉 ORION BROKER GATEWAY (Redis Edition)")
    print("="*60)
    
    gateway = BrokerGateway()
    
    try:
        print("🚀 Starting Broker Gateway...")
        gateway.start()
    except KeyboardInterrupt:
        print("\n⚠️ Shutting down...")
        gateway.shutdown()  # Use comprehensive shutdown

        # Print statistics
        stats = gateway.get_statistics()
        print(f"\n📊 Final Statistics:")
        print(f"   Orders Sent: {stats['orders_sent']}")
        print(f"   Orders Filled: {stats['orders_filled']}")
        print(f"   Orders Failed: {stats['orders_failed']}")
        print(f"   Fill Rate: {stats['fill_rate']:.1f}%")
    except Exception as e:
        # LOUD ERROR REPORTING FOR STARTUP FAILURES
        print(f"\n{'🚨'*25}")
        print(f"🚨 BROKER GATEWAY STARTUP FAILED 🚨")
        print(f"{'🚨'*25}")
        print(f"❌ Error: {e}")
        print(f"❌ Type: {type(e).__name__}")
        print(f"❌ Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")

        import traceback
        print(f"\n📋 FULL TRACEBACK:")
        traceback.print_exc()

        print(f"\n🔧 COMMON SOLUTIONS:")
        print(f"1. Check Redis is running (Docker)")
        print(f"2. Check MongoDB is running (Docker)")
        print(f"3. Check IB Gateway is running and API enabled")
        print(f"4. Check environment variables in .env")
        print(f"5. Check network connectivity")
        print(f"6. Restart all services")
        print(f"{'🚨'*25}\n")

        gateway.shutdown()  # Ensure cleanup on any error
        raise
    finally:
        # Final cleanup guarantee
        try:
            gateway.shutdown()
        except Exception as cleanup_error:
            print(f"⚠️ Cleanup error: {cleanup_error}")
            pass


if __name__ == "__main__":
    main()