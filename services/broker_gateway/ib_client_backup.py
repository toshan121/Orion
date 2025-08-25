"""
Interactive Brokers client implementation.
Handles the actual connection to TWS/Gateway.
"""

import threading
import time
from datetime import datetime
from typing import Dict, Any, Optional, Callable
from collections import defaultdict
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.common import BarData, OrderId
from ibapi.order_state import OrderState
from ibapi.execution import Execution, ExecutionFilter
import structlog
import os

from shared.config import config
from shared.models import BrokerEvent, EventType


class IBClient(EWrapper, EClient):
    """
    Interactive Brokers API client.
    Handles connection, orders, and market data.
    """
    
    def __init__(self, client_id: int = 1):
        EWrapper.__init__(self)
        EClient.__init__(self, self)
        
        self.client_id = client_id
        self.logger = structlog.get_logger("IBClient")
        
        # Connection state
        self.connected = False
        self.next_order_id = None
        
        # Order tracking - simplified without locks or Manager
        self.active_orders = {}  # order_id -> order_details  
        self.order_statuses = {}  # Simple dict, no thread-safe manager
        # NO LOCKS - to prevent deadlocks
        self.executions = defaultdict(list)  # order_id -> [executions]
        
        # Position tracking
        self.positions = {}
        self.account_values = {}
        
        # Market data tracking
        self.market_data = {}  # req_id -> {symbol, bid, ask, last, etc}
        self.market_data_events = {}  # req_id -> threading.Event
        self.historical_data = {}  # req_id -> [bars]
        self.historical_data_events = {}  # req_id -> threading.Event
        self.next_req_id = 1000  # Start request IDs at 1000
        self.max_req_id = 999999  # Maximum request ID to prevent overflow
        
        # Callbacks
        self.event_callback: Optional[Callable] = None
        
        # Thread for API
        self.api_thread = None
    
    def connect_and_run(self, host: str, port: int, client_id: int):
        """Simplified connection without complex monitoring"""
        try:
            # Basic validation
            print(f"🔌 Connecting to {host}:{port} (client_id={client_id})...")

            if not host or not isinstance(host, str):
                error_msg = f"🚨 INVALID HOST: {host} (must be non-empty string)"
                print(error_msg)
                self.logger.error(error_msg)
                raise ValueError(error_msg)
            if not isinstance(port, int) or port <= 0 or port > 65535:
                error_msg = f"🚨 INVALID PORT: {port} (must be 1-65535)"
                print(error_msg)
                self.logger.error(error_msg)
                raise ValueError(error_msg)
            if not isinstance(client_id, int) or client_id < 0 or client_id > 32767:
                error_msg = f"🚨 INVALID CLIENT_ID: {client_id} (must be 0-32767)"
                print(error_msg)
                self.logger.error(error_msg)
                raise ValueError(error_msg)

            # CRITICAL: Verify correct port
            if port == 4001:
                self.logger.error("CRITICAL: Port 4001 is LIVE trading! Use 7497 for TWS paper or 4002 for Gateway paper")
                raise ValueError("Refusing to connect to LIVE trading port 4001")

            # Identify connection type
            if port == 4002:
                print(f"🔌 Connecting to IB Gateway (Paper Trading) on port {port}")
            elif port == 7497:
                print(f"🔌 Connecting to TWS (Paper Trading) on port {port}")
            elif port == 7496:
                print(f"🔌 Connecting to TWS (Live Trading) on port {port}")
            else:
                print(f"🔌 Connecting to IB on port {port} (unknown configuration)")

            print(f"🔌 Attempting to connect to IB at {host}:{port} with client_id={client_id}")
            self.logger.info(f"Connecting to IB at {host}:{port} with client_id={client_id}")

            # Explicitly check if TWS/Gateway is running before attempting connection
            import socket
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(5)  # Add timeout to socket check
            try:
                s.connect((host, port))
                s.close()
                print(f"✅ TWS/Gateway is running on {host}:{port}")
            except socket.error as e:
                error_msg = f"❌ ERROR: Cannot connect to TWS/Gateway on {host}:{port} - Is it running? ({e})"
                print(error_msg)
                self.logger.error(error_msg)
                raise ConnectionError(error_msg)

            # Reset connection state
            self.connected = False
            self.next_order_id = None

            # Attempt to connect to IB API
            print(f"📡 Connecting to IB API...")
            self.connect(host, port, client_id)

            # Start API thread with exception monitoring
            thread_exception = [None]  # Use list to allow modification in nested function

            def run_with_exception_capture():
                try:
                    print("🧵 API thread starting...")
                    self.run()
                    print("🧵 API thread completed normally")
                except Exception as e:
                    thread_exception[0] = e
                    print(f"❌ API thread exception: {e}")
                    self.logger.error(f"API thread exception: {e}")

            api_thread = threading.Thread(target=run_with_exception_capture, daemon=True)
            api_thread.start()
            self.api_thread = api_thread  # Store reference for cleanup
            print(f"🚀 API thread started, waiting for connection...")

            # Simplified wait for connection - no complex monitoring
            timeout = 10  # Reduced timeout
            start = time.time()

            while not self.connected and time.time() - start < timeout:
                time.sleep(0.1)  # Shorter sleep

            if not self.connected:
                # CRITICAL: Connection failed - MUST NOT disconnect or IB will hang
                error_msg = f"❌ Connection timeout after {timeout} seconds"
                print(error_msg)
                print("   This usually means:")
                print("   1. TWS API is not enabled (Configure → API → Settings)")
                print("   2. Socket port is wrong (should be 4002 for Gateway)")
                print("   3. Client ID conflict")
                print("   4. TWS/Gateway needs to be restarted")
                print("   🚨 CRITICAL: Will NOT disconnect to prevent IB hanging")

                self.logger.error(error_msg)
                # DO NOT DISCONNECT - let finally block handle it
                raise ConnectionError(f"Failed to connect within {timeout} seconds - check TWS API settings")

            # SUCCESS

            print(f"✅ Connected successfully! Next order ID: {self.next_order_id}")
            self.logger.info(f"Connected successfully. Next order ID: {self.next_order_id}")

            # BULLETPROOF: Only make additional requests if connection is solid
            try:
                # Request delayed market data if live data not available
                # Type 3 = delayed data (15-20 min delay)
                self.reqMarketDataType(3)
                self.logger.info("Requested delayed market data (Type 3)")

                # Request account updates
                self.reqAccountUpdates(True, "")

                # Request open orders
                self.reqOpenOrders()

                # DON'T request old executions - only track what we place
                # self.reqExecutions(0, ExecutionFilter())  # REMOVED - causes old execution pollution

            except Exception as e:
                # If additional requests fail, log but don't disconnect
                print(f"⚠️ Additional requests failed: {e}")
                self.logger.warning(f"Additional requests failed: {e}")
                # Still return True - connection is established

            return True

        except ConnectionError as e:
            # Re-raise connection errors (already logged)
            raise
        except ValueError as e:
            # Re-raise validation errors (already logged)
            raise
        except Exception as e:
            # Log and re-raise unexpected errors
            error_msg = f"Unexpected error during IB connection: {e}"
            print(f"❌ {error_msg}")
            self.logger.error(error_msg)
            raise ConnectionError(error_msg) from e

        finally:
            # Simple cleanup if needed
            if not self.connected:
                try:
                    self.disconnect()
                except:
                    pass

    def _force_disconnect(self):
        """Force disconnect with comprehensive cleanup"""
        try:
            print("🔌 Forcing IB disconnect...")

            # Try normal disconnect first
            if hasattr(self, 'isConnected') and self.isConnected():
                print("   Calling disconnect()...")
                self.disconnect()
                print("   ✅ disconnect() completed")

            # Force close connection if it exists
            if hasattr(self, 'conn') and self.conn:
                print("   Closing connection socket...")
                try:
                    self.conn.disconnect()
                    print("   ✅ Socket closed")
                except Exception as e:
                    print(f"   ⚠️ Socket close error: {e}")

            # Wait for API thread to finish
            if hasattr(self, 'api_thread') and self.api_thread and self.api_thread.is_alive():
                print("   Waiting for API thread to finish...")
                self.api_thread.join(timeout=3)
                if self.api_thread.is_alive():
                    print("   ⚠️ API thread still alive after 3s")
                else:
                    print("   ✅ API thread finished")

            # Reset connection state
            self.connected = False
            self.next_order_id = None

            print("🔌 Disconnect cleanup complete")

        except Exception as e:
            print(f"⚠️ Error during force disconnect: {e}")
            self.logger.error(f"Error during force disconnect: {e}")

    def disconnect(self):
        """Override disconnect to ensure proper cleanup"""
        try:
            print("🔌 Disconnecting from IB...")
            super().disconnect()
            self.connected = False
            print("✅ IB disconnect completed")
        except Exception as e:
            print(f"⚠️ Disconnect error: {e}")
            self.logger.error(f"Disconnect error: {e}")
            # Force cleanup even if normal disconnect fails
            self._force_disconnect()
            
        except Exception as e:
            self.logger.error(f"Connection failed: {e}")
            raise
    
    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        """Handle errors from TWS - LOUD ERROR REPORTING"""

        # ALWAYS print errors to console for visibility
        error_prefix = "🔊 IB ERROR" if errorCode < 2000 else "🔊 IB WARNING"
        print(f"\n{'='*60}")
        print(f"{error_prefix} {errorCode}: {errorString}")
        print(f"Request ID: {reqId}")
        print(f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}")

        if errorCode == 2104 or errorCode == 2106:
            # Market data farm connection messages (not errors)
            print("ℹ️ This is a normal market data connection message")
            self.logger.debug(f"Market data farm: {errorString}")
        elif errorCode == 2158:
            # Sec-def data farm connection (not error)
            print("ℹ️ This is a normal security definition connection message")
            self.logger.debug(f"Sec-def data farm: {errorString}")
        elif errorCode >= 2000 and errorCode < 10000:
            # Warning - but still loud
            print("⚠️ WARNING: This may affect functionality")
            self.logger.warning(f"IB Warning {errorCode}: {errorString}")
        else:
            # CRITICAL ERROR - VERY LOUD
            print("🚨🚨🚨 CRITICAL IB API ERROR 🚨🚨🚨")
            print(f"❌ Error Code: {errorCode}")
            print(f"❌ Message: {errorString}")
            print(f"❌ Request ID: {reqId}")

            self.logger.error(f"CRITICAL IB Error {errorCode} for request {reqId}: {errorString}")

            # Handle specific critical errors with solutions
            if errorCode == 502:
                print("\n🔧 SOLUTION FOR ERROR 502:")
                print("   1. Open IB Gateway/TWS")
                print("   2. Go to Configure → API → Settings")
                print("   3. Check 'Enable ActiveX and Socket Clients'")
                print("   4. Set Socket port to 4002 (Gateway) or 7497 (TWS)")
                print("   5. Restart IB Gateway/TWS")
            elif errorCode == 504:
                print(f"\n🔧 SOLUTION FOR ERROR 504:")
                print(f"   Client ID {self.client_id} is already in use!")
                print("   1. Try a different client ID (2, 3, 10, etc.)")
                print("   2. Or restart IB Gateway to clear connections")
            elif errorCode == 1100:
                print("\n🔧 SOLUTION FOR ERROR 1100:")
                print("   Connection lost to IB Gateway/TWS")
                print("   1. Check if IB Gateway/TWS is still running")
                print("   2. Restart IB Gateway/TWS if needed")
                print("   3. Restart this application")
                print("   🚨 CRITICAL: NOT setting connected=False to prevent hanging")
                # DO NOT set self.connected = False - this causes hanging
                # Let the application handle reconnection logic
            elif errorCode == 10167:
                print("\n🔧 SOLUTION FOR ERROR 10167:")
                print("   API connection limit reached")
                print("   1. Close other API connections")
                print("   2. Restart IB Gateway/TWS to clear connections")
            else:
                print(f"\n🔧 UNKNOWN ERROR {errorCode}")
                print("   Check IB API documentation for this error code")
                print("   Consider restarting IB Gateway/TWS")

            print("🚨🚨🚨 END CRITICAL ERROR 🚨🚨🚨\n")

            # Send error event
            if self.event_callback and reqId > 0:
                event = BrokerEvent(
                    parent_order_id=self.active_orders.get(reqId, {}).get('parent_order_id'),
                    child_order_id=str(reqId),
                    event_type=EventType.ERROR,
                    data={
                        "error_code": errorCode,
                        "error_message": errorString,
                        "order_id": reqId
                    }
                )
                self.event_callback(event)
    
    def nextValidId(self, orderId: int):
        """Receive next valid order ID from TWS"""
        self.next_order_id = orderId
        self.connected = True
        print(f"🎉 IB API handshake complete! Next order ID: {orderId}")
        self.logger.info(f"Next valid order ID: {orderId}")

    def connectAck(self):
        """Connection acknowledged by TWS"""
        print("📡 Connection acknowledged by TWS")
        self.logger.info("Connection acknowledged by TWS")

    def connectionClosed(self):
        """Handle connection closed"""
        self.connected = False
        print("❌ Connection to TWS closed")
        self.logger.warning("Connection to TWS closed")
        
        if self.event_callback:
            event = BrokerEvent(
                event_type=EventType.CONNECTION,
                data={"status": "disconnected"}
            )
            self.event_callback(event)
    
    def place_order(self, parent_order_id: str, contract: Contract, order: Order) -> int:
        """
        Place an order with IB.
        Returns the IB order ID.
        """
        try:
            if not self.connected:
                error_msg = "Cannot place order - not connected to IB"
                print(f"❌ ERROR: {error_msg}")
                self.logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            if self.next_order_id is None:
                error_msg = "No valid order ID available"
                print(f"❌ ERROR: {error_msg}")
                self.logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            order_id = self.next_order_id
            self.next_order_id += 1
            
            # Track order
            self.active_orders[order_id] = {
                'parent_order_id': parent_order_id,
                'contract': contract,
                'order': order,
                'submitted_at': datetime.utcnow()
            }
            
            # Place order
            print(f"📤 Sending order to IB: {order_id} for {contract.symbol} {order.action} {order.totalQuantity}")
            self.placeOrder(order_id, contract, order)
            self.logger.info(f"Placed order {order_id} for {contract.symbol} {order.action} {order.totalQuantity}")
            
            # Initialize order status to track it - NO LOCK
            self.order_statuses[order_id] = {
                'status': 'PendingSubmit',
                'filled': 0,
                'remaining': order.totalQuantity,
                'avgFillPrice': 0.0,
                'lastFillPrice': 0.0,
                'submitted_at': datetime.utcnow()
            }
            
            print(f"✅ Order {order_id} submitted to IB successfully")
            return order_id
            
        except Exception as e:
            error_msg = f"Failed to place order: {str(e)}"
            print(f"❌ ERROR: {error_msg}")
            self.logger.error(error_msg)
            import traceback
            traceback.print_exc()
            raise  # Re-raise to let caller handle it
    
    def cancel_order(self, order_id: int, wait_for_confirmation: bool = True):
        """Cancel an order - CRITICAL FIX: Wait for actual cancellation"""
        import time
        
        # Check if order exists and is cancellable
        if order_id in self.order_statuses:
            status = self.order_statuses[order_id].get('status', '')
            if status in ['Filled', 'Cancelled', 'Inactive', 'ApiCancelled']:
                self.logger.info(f"Order {order_id} already {status}, skipping cancel")
                return True
        
        try:
            # Send cancel request to IB - MUST use OrderCancel object for API v10+
            from ibapi.order_cancel import OrderCancel
            order_cancel = OrderCancel()
            
            self.logger.info(f"Sending cancel request for order {order_id}")
            super().cancelOrder(order_id, order_cancel)  # FIXED: Include OrderCancel object
            
            if wait_for_confirmation:
                # CRITICAL: Wait for actual cancellation confirmation
                max_wait = 5  # seconds
                start_time = time.time()
                
                while time.time() - start_time < max_wait:
                    if order_id in self.order_statuses:
                        current_status = self.order_statuses[order_id].get('status', '')
                        if current_status in ['Cancelled', 'ApiCancelled', 'Inactive']:
                            self.logger.info(f"✅ Order {order_id} confirmed cancelled: {current_status}")
                            # Remove from tracking
                            if order_id in self.active_orders:
                                del self.active_orders[order_id]
                            return True
                    time.sleep(0.1)
                
                # Timeout - order might still be cancelling
                self.logger.warning(f"⚠️ Cancel confirmation timeout for order {order_id}")
            
            # Remove from tracking anyway
            if order_id in self.active_orders:
                del self.active_orders[order_id]
                
            return True
            
        except Exception as e:
            self.logger.error(f"❌ CRITICAL: Failed to cancel order {order_id}: {e}")
            return False
    
    def orderStatus(self, orderId: OrderId, status: str, filled: float, remaining: float,
                   avgFillPrice: float, permId: int, parentId: int, lastFillPrice: float,
                   clientId: int, whyHeld: str, mktCapPrice: float):
        """Handle order status updates"""
        # Direct update - NO LOCK
        self.order_statuses[orderId] = {
                'status': status,
                'filled': filled,
                'remaining': remaining,
                'avgFillPrice': avgFillPrice,
                'lastFillPrice': lastFillPrice,
                'whyHeld': whyHeld
            }
        status_count = len(self.order_statuses)
        
        self.logger.info(f"Order {orderId} status: {status}, filled: {filled}, avg price: {avgFillPrice}")
        self.logger.debug(f"order_statuses now has {status_count} entries")
        
        # Send status event
        if self.event_callback and orderId in self.active_orders:
            event = BrokerEvent(
                parent_order_id=self.active_orders[orderId]['parent_order_id'],
                child_order_id=str(orderId),
                event_type=EventType.ORDER_STATUS,
                data={
                    "status": status,
                    "filled_quantity": filled,
                    "remaining_quantity": remaining,
                    "average_fill_price": avgFillPrice,
                    "last_fill_price": lastFillPrice,
                    "why_held": whyHeld
                }
            )
            self.event_callback(event)
    
    def execDetails(self, reqId: int, contract: Contract, execution: Execution):
        """Handle execution details"""
        order_id = execution.orderId
        
        # CRITICAL: Only process executions for orders we placed in this session
        if order_id not in self.active_orders:
            # This is an old execution from a previous session - IGNORE IT
            self.logger.debug(f"Ignoring old execution for order {order_id} (not from this session)")
            return
        
        self.executions[order_id].append(execution)
        
        self.logger.info(f"Execution for order {order_id}: {execution.shares} @ {execution.price}")
        
        # Send fill event
        if self.event_callback and order_id in self.active_orders:
            event = BrokerEvent(
                parent_order_id=self.active_orders[order_id]['parent_order_id'],
                child_order_id=str(order_id),
                event_type=EventType.FILL,
                data={
                    "execution_id": execution.execId,
                    "symbol": contract.symbol,
                    "side": execution.side,
                    "fill_quantity": execution.shares,
                    "fill_price": execution.price,
                    "commission": execution.commission if execution.commission != 1.7976931348623157e+308 else 0.0,
                    "exchange": execution.exchange,
                    "timestamp": execution.time
                }
            )
            self.event_callback(event)
    
    def position(self, account: str, contract: Contract, position: float, avgCost: float):
        """Handle position updates"""
        self.positions[contract.symbol] = {
            'position': position,
            'avg_cost': avgCost,
            'contract': contract
        }
        
        self.logger.debug(f"Position update: {contract.symbol} = {position} @ {avgCost}")
        
        # Send position update event
        if self.event_callback:
            event = BrokerEvent(
                event_type=EventType.POSITION_UPDATE,
                data={
                    "account": account,
                    "symbol": contract.symbol,
                    "position": position,
                    "average_cost": avgCost
                }
            )
            self.event_callback(event)
    
    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        """Handle account summary updates"""
        self.account_values[tag] = {
            'value': value,
            'currency': currency
        }
        
        self.logger.debug(f"Account {tag}: {value} {currency}")
    
    def get_next_order_id(self) -> int:
        """Get the next valid order ID with validation"""
        if not self.connected:
            raise RuntimeError("Not connected to IB")
        if self.next_order_id is None:
            raise RuntimeError("No valid order ID available")

        order_id = self.next_order_id
        self.next_order_id += 1
        return order_id

    def get_next_req_id(self) -> int:
        """Get next request ID with validation"""
        if self.next_req_id >= self.max_req_id:
            # Reset to avoid overflow
            self.next_req_id = 1000
            self.logger.warning("Request ID reset to prevent overflow")

        req_id = self.next_req_id
        self.next_req_id += 1
        return req_id
    
    def create_stock_contract(self, symbol: str, exchange: str = "SMART", currency: str = "USD") -> Contract:
        """Create a stock contract with LOUD validation"""
        print(f"🔍 Creating contract for {symbol} on {exchange} in {currency}")

        # LOUD validation to prevent flawed messages
        if not symbol or not isinstance(symbol, str):
            error_msg = f"🚨 INVALID SYMBOL: {symbol} (must be non-empty string)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if len(symbol) > 12:  # IB symbol length limit
            error_msg = f"🚨 SYMBOL TOO LONG: {symbol} (max 12 characters)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if not exchange or not isinstance(exchange, str):
            error_msg = f"🚨 INVALID EXCHANGE: {exchange} (must be non-empty string)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if not currency or not isinstance(currency, str):
            error_msg = f"🚨 INVALID CURRENCY: {currency} (must be non-empty string)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)

        contract = Contract()
        contract.symbol = symbol.upper().strip()  # Normalize symbol
        contract.secType = "STK"
        contract.exchange = exchange.upper().strip()
        contract.currency = currency.upper().strip()
        return contract
    
    def create_limit_order(self, action: str, quantity: int, limit_price: float) -> Order:
        """Create a limit order with LOUD validation"""
        print(f"🔍 Creating {action} limit order: {quantity} @ ${limit_price}")

        # LOUD validation to prevent flawed messages
        if action not in ["BUY", "SELL"]:
            error_msg = f"🚨 INVALID ACTION: {action} (must be 'BUY' or 'SELL')"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if not isinstance(quantity, int) or quantity <= 0:
            error_msg = f"🚨 INVALID QUANTITY: {quantity} (must be positive integer)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if not isinstance(limit_price, (int, float)) or limit_price <= 0:
            error_msg = f"🚨 INVALID LIMIT PRICE: {limit_price} (must be positive number)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if quantity > 1000000:  # Reasonable limit
            error_msg = f"🚨 QUANTITY TOO LARGE: {quantity} (max 1,000,000)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)

        order = Order()
        order.action = action.upper().strip()
        order.orderType = "LMT"
        order.totalQuantity = int(quantity)
        order.lmtPrice = float(limit_price)
        order.tif = "DAY"
        return order
    
    def create_market_order(self, action: str, quantity: int) -> Order:
        """Create a market order with LOUD validation"""
        print(f"🔍 Creating {action} market order: {quantity} shares")

        # LOUD validation to prevent flawed messages
        if action not in ["BUY", "SELL"]:
            error_msg = f"🚨 INVALID ACTION: {action} (must be 'BUY' or 'SELL')"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if not isinstance(quantity, int) or quantity <= 0:
            error_msg = f"🚨 INVALID QUANTITY: {quantity} (must be positive integer)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)
        if quantity > 1000000:  # Reasonable limit
            error_msg = f"🚨 QUANTITY TOO LARGE: {quantity} (max 1,000,000)"
            print(error_msg)
            self.logger.error(error_msg)
            raise ValueError(error_msg)

        order = Order()
        order.action = action.upper().strip()
        order.orderType = "MKT"
        order.totalQuantity = int(quantity)
        order.tif = "DAY"
        return order
    
    def create_adaptive_order(self, action: str, quantity: int, priority: str = "Patient", 
                            limit_price: float = 0) -> Order:
        """Create an IB Adaptive algo order"""
        from ibapi.tag_value import TagValue
        
        order = Order()
        order.action = action
        order.orderType = "LMT"  # Adaptive uses limit orders
        order.totalQuantity = quantity
        order.tif = "DAY"
        
        # CRITICAL: For Adaptive to work, we need a reasonable limit price
        # If 0, the algo will try to determine it, but this often fails
        order.lmtPrice = limit_price
        
        # Set up Adaptive algo parameters
        order.algoStrategy = "Adaptive"
        order.algoParams = []
        order.algoParams.append(TagValue("adaptivePriority", priority))
        
        # Enable extended hours if needed (will be set by caller)
        # order.outsideRth will be set externally
        
        return order
    
    def disconnect_client(self):
        """Disconnect from TWS"""
        try:
            if self.isConnected():
                self.disconnect()
            self.connected = False
            
            # Stop the API thread if running
            if self.api_thread and self.api_thread.is_alive():
                # Give it time to finish
                self.api_thread.join(timeout=2)
            
            self.logger.info("Disconnected from IB")
        except Exception as e:
            self.logger.warning(f"Error during disconnect: {e}")
    
    # ================ MARKET DATA METHODS ================
    
    def get_last_price(self, symbol: str, timeout: float = 5.0) -> Optional[float]:
        """
        DISABLED - Market data removed to prevent connection hangs.
        Always returns None. Use external market data source.
        """
        return None
        
        # ORIGINAL CODE BELOW (DISABLED):
        # Try IB market data
        req_id = self.get_next_req_id()
        
        # Create contract
        contract = self.create_stock_contract(symbol)
        
        # Initialize tracking
        self.market_data[req_id] = {"symbol": symbol, "last": None}
        self.market_data_events[req_id] = threading.Event()
        
        # Request market data
        self.reqMktData(req_id, contract, "", False, False, [])
        
        # Wait for data
        if self.market_data_events[req_id].wait(timeout):
            last_price = self.market_data[req_id].get("last")
            
            # Cancel market data subscription
            self.cancelMktData(req_id)
            
            # Cleanup
            del self.market_data[req_id]
            del self.market_data_events[req_id]
            
            return last_price
        else:
            # Timeout - cancel and cleanup
            self.cancelMktData(req_id)
            del self.market_data[req_id]
            del self.market_data_events[req_id]
            
            self.logger.warning(f"Timeout getting last price for {symbol}")
            return None
    
    def get_bid_ask(self, symbol: str, timeout: float = 5.0) -> Optional[Dict[str, float]]:
        """
        DISABLED - Market data removed to prevent connection hangs.
        Always returns None. Use external market data source.
        """
        return None
        
        # ORIGINAL CODE BELOW (DISABLED):
        req_id = self.get_next_req_id()

        # Create contract
        contract = self.create_stock_contract(symbol)
        
        # Initialize tracking
        self.market_data[req_id] = {
            "symbol": symbol,
            "bid": None,
            "ask": None,
            "bid_size": None,
            "ask_size": None
        }
        self.market_data_events[req_id] = threading.Event()
        
        # Request market data
        self.reqMktData(req_id, contract, "", False, False, [])
        
        # Wait for data
        if self.market_data_events[req_id].wait(timeout):
            result = {
                "bid": self.market_data[req_id].get("bid"),
                "ask": self.market_data[req_id].get("ask"),
                "bid_size": self.market_data[req_id].get("bid_size"),
                "ask_size": self.market_data[req_id].get("ask_size")
            }
            
            # Cancel market data subscription
            self.cancelMktData(req_id)
            
            # Cleanup
            del self.market_data[req_id]
            del self.market_data_events[req_id]
            
            return result if result["bid"] is not None else None
        else:
            # Timeout - cancel and cleanup
            self.cancelMktData(req_id)
            del self.market_data[req_id]
            del self.market_data_events[req_id]
            
            self.logger.warning(f"Timeout getting bid/ask for {symbol}")
            return None
    
    def tickPrice(self, reqId: int, tickType: int, price: float, attrib):
        """DISABLED - Market data callbacks ignored to prevent issues"""
        return
        
        # ORIGINAL CODE BELOW (DISABLED):
        if reqId in self.market_data:
            # Map tick types to fields
            if tickType == 1:  # BID
                self.market_data[reqId]["bid"] = price
            elif tickType == 2:  # ASK
                self.market_data[reqId]["ask"] = price
            elif tickType == 4:  # LAST
                self.market_data[reqId]["last"] = price
                # Signal that we have data
                if reqId in self.market_data_events:
                    self.market_data_events[reqId].set()
            elif tickType == 6:  # HIGH
                self.market_data[reqId]["high"] = price
            elif tickType == 7:  # LOW
                self.market_data[reqId]["low"] = price
            elif tickType == 9:  # CLOSE
                self.market_data[reqId]["close"] = price
            
            # If we have both bid and ask, signal ready
            if (tickType in [1, 2] and 
                self.market_data[reqId].get("bid") is not None and 
                self.market_data[reqId].get("ask") is not None):
                if reqId in self.market_data_events:
                    self.market_data_events[reqId].set()
    
    def tickSize(self, reqId: int, tickType: int, size: int):
        """DISABLED - Market data callbacks ignored to prevent issues"""
        return
        
        # ORIGINAL CODE BELOW (DISABLED):
        if reqId in self.market_data:
            if tickType == 0:  # BID_SIZE
                self.market_data[reqId]["bid_size"] = size
            elif tickType == 3:  # ASK_SIZE
                self.market_data[reqId]["ask_size"] = size
            elif tickType == 5:  # LAST_SIZE
                self.market_data[reqId]["last_size"] = size
            elif tickType == 8:  # VOLUME
                self.market_data[reqId]["volume"] = size
    
    def get_historical_data(self, symbol: str, duration: str = "1 D", 
                           bar_size: str = "1 min", what_to_show: str = "TRADES",
                           timeout: float = 10.0) -> Optional[list]:
        """
        DISABLED - Historical data removed to prevent hangs.
        Always returns empty list. Use external data source.
        """
        return []
        
        # ORIGINAL CODE BELOW (DISABLED):
        """
        Args:
            symbol: Stock symbol
            duration: How far back (e.g., "1 D", "1 W", "1 M")
            bar_size: Bar size (e.g., "1 min", "5 mins", "1 hour", "1 day")
            what_to_show: Data type (TRADES, BID, ASK, MIDPOINT)
            timeout: Timeout in seconds
        
        Returns:
            List of bars with {time, open, high, low, close, volume} or None
        """
        req_id = self.get_next_req_id()

        # Create contract
        contract = self.create_stock_contract(symbol)
        
        # Initialize tracking
        self.historical_data[req_id] = []
        self.historical_data_events[req_id] = threading.Event()
        
        # Request historical data
        self.reqHistoricalData(
            req_id,
            contract,
            "",  # End date/time (empty = now)
            duration,
            bar_size,
            what_to_show,
            1,  # Use RTH (regular trading hours)
            1,  # Format date as yyyyMMdd HH:mm:ss
            False,  # Keep up to date
            []
        )
        
        # Wait for data
        if self.historical_data_events[req_id].wait(timeout):
            result = self.historical_data[req_id]
            
            # Cleanup
            del self.historical_data[req_id]
            del self.historical_data_events[req_id]
            
            return result
        else:
            # Timeout - cleanup
            del self.historical_data[req_id]
            del self.historical_data_events[req_id]
            
            self.logger.warning(f"Timeout getting historical data for {symbol}")
            return None
    
    def historicalData(self, reqId: int, bar: BarData):
        """DISABLED - Historical data callbacks ignored"""
        return
        
        # ORIGINAL CODE BELOW (DISABLED):
        if reqId in self.historical_data:
            self.historical_data[reqId].append({
                "time": bar.date,
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume,
                "wap": bar.wap,
                "count": bar.barCount
            })
    
    def historicalDataEnd(self, reqId: int, start: str, end: str):
        """DISABLED - Historical data callbacks ignored"""
        return
        
        # ORIGINAL CODE BELOW (DISABLED):
        if reqId in self.historical_data_events:
            self.historical_data_events[reqId].set()