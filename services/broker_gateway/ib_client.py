"""
STRIPPED DOWN IB Client - Absolute minimum for order execution
No market data, no complex monitoring, no locks, no waiting
"""

import threading
import time
from datetime import datetime
from typing import Dict, Optional
from collections import defaultdict
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.order_state import OrderState
from ibapi.execution import Execution
import structlog


class IBClient(EWrapper, EClient):
    """
    Stripped down IB client - absolute minimum
    """
    
    def __init__(self, client_id: int = 1):
        EWrapper.__init__(self)
        EClient.__init__(self, self)
        
        self.client_id = client_id
        self.logger = structlog.get_logger("IBClient")
        
        # Basic state
        self.connected = False
        self.next_order_id = None
        
        # Simple tracking - no locks, no thread-safe dicts
        self.active_orders = {}
        self.order_statuses = {}
        self.positions = {}
        self.account_values = {}
        self.executions = defaultdict(list)
        
        # Callbacks
        self.event_callback = None
        
    # ============== MINIMAL CONNECTION ==============
    
    def connect_and_run(self, host: str, port: int, client_id: int):
        """Ultra simple connection"""
        try:
            print(f"🔌 Connecting to {host}:{port} (client_id={client_id})...")
            
            # Connect
            self.connect(host, port, client_id)
            
            # Start thread
            api_thread = threading.Thread(target=self.run, daemon=True)
            api_thread.start()
            
            # Simple wait - 5 seconds max
            for i in range(50):
                if self.connected:
                    print(f"✅ Connected! Next order ID: {self.next_order_id}")
                    return True
                time.sleep(0.1)
            
            print("❌ Connection timeout")
            return False
            
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False
    
    def disconnect(self):
        """Simple disconnect"""
        try:
            if self.isConnected():
                super().disconnect()
                print("🔌 Disconnected from IB")
            self.connected = False
        except Exception as e:
            print(f"⚠️ Disconnect error: {e}")
            self.connected = False
    
    def _force_disconnect(self):
        """Force disconnect - same as disconnect for stripped version"""
        self.disconnect()
    
    # ============== ESSENTIAL CALLBACKS ==============
    
    def connectAck(self):
        """Connection acknowledged - need to start API"""
        print("📡 Connection acknowledged, starting API...")
        self.startApi()
    
    def nextValidId(self, orderId: int):
        """Connection established"""
        self.next_order_id = orderId
        self.connected = True
        print(f"✅ Connected with next order ID: {orderId}")
    
    def connectionClosed(self):
        """Connection closed"""
        self.connected = False
        print("❌ Connection closed")
    
    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        """Handle errors - just print"""
        if errorCode < 2000:
            print(f"Error {errorCode}: {errorString}")
    
    def orderStatus(self, orderId, status, filled, remaining, avgFillPrice, 
                   permId, parentId, lastFillPrice, clientId, whyHeld, mktCapPrice):
        """Order status update"""
        self.order_statuses[orderId] = {
            'status': status,
            'filled': filled,
            'remaining': remaining,
            'avg_fill_price': avgFillPrice
        }
        print(f"📊 Order {orderId}: {status} | Filled: {filled}/{filled+remaining} @ ${avgFillPrice:.2f}")
        
        # Simple callback if set
        if self.event_callback:
            try:
                from shared.models import BrokerEvent, EventType
                event = BrokerEvent(
                    event_type=EventType.ORDER_STATUS,
                    order_id=str(orderId),
                    data={
                        'status': status,
                        'filled': filled,
                        'avg_price': avgFillPrice
                    }
                )
                self.event_callback(event)
            except AttributeError:
                pass  # Event callback not set
            except Exception as e:
                print(f"Error sending event: {e}")
    
    def openOrder(self, orderId, contract: Contract, order: Order, orderState: OrderState):
        """Open order"""
        print(f"📋 Open order {orderId}: {order.action} {order.totalQuantity} {contract.symbol}")
    
    def execDetails(self, reqId, contract: Contract, execution: Execution):
        """Execution details"""
        self.executions[execution.orderId].append(execution)
        print(f"✅ Execution: {execution.side} {execution.shares} {contract.symbol} @ ${execution.price:.2f}")
        
        # Simple callback if set
        if self.event_callback:
            try:
                from shared.models import BrokerEvent, EventType
                event = BrokerEvent(
                    event_type=EventType.FILL,
                    order_id=str(execution.orderId),
                    data={
                        'symbol': contract.symbol,
                        'side': execution.side,
                        'shares': execution.shares,
                        'price': execution.price
                    }
                )
                self.event_callback(event)
            except AttributeError:
                pass  # Event callback not set
            except Exception as e:
                print(f"Error sending event: {e}")
    
    def position(self, account: str, contract: Contract, position: float, avgCost: float):
        """Position update"""
        self.positions[contract.symbol] = {
            'position': position,
            'avg_cost': avgCost
        }
        if position != 0:
            print(f"📈 Position: {contract.symbol} = {position} @ ${avgCost:.2f}")
    
    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        """Account summary"""
        self.account_values[tag] = value
    
    # ============== ORDER MANAGEMENT ==============
    
    def place_order(self, internal_order_id: str, contract: Contract, order: Order) -> Optional[int]:
        """Place order - no validation, no waiting"""
        if not self.connected or self.next_order_id is None:
            print("❌ Not connected")
            return None
        
        try:
            order_id = self.next_order_id
            
            # Track it
            self.active_orders[order_id] = {
                'internal_id': internal_order_id,
                'symbol': contract.symbol,
                'action': order.action,
                'quantity': order.totalQuantity
            }
            
            # Place it
            self.placeOrder(order_id, contract, order)
            print(f"📤 Placed order {order_id}: {order.action} {order.totalQuantity} {contract.symbol}")
            
            # Increment for next
            self.next_order_id += 1
            
            return order_id
            
        except Exception as e:
            print(f"❌ Order error: {e}")
            return None
    
    def cancel_order(self, order_id: int):
        """Cancel order - fire and forget"""
        try:
            self.cancelOrder(order_id, "")
            print(f"🚫 Cancel sent for order {order_id}")
            return True
        except Exception as e:
            print(f"Failed to cancel order {order_id}: {e}")
            return False
    
    # ============== HELPER METHODS ==============
    
    def create_stock_contract(self, symbol: str) -> Contract:
        """Create stock contract"""
        contract = Contract()
        contract.symbol = symbol
        contract.secType = "STK"
        contract.exchange = "SMART"
        contract.currency = "USD"
        return contract
    
    def create_limit_order(self, action: str, quantity: int, limit_price: float) -> Order:
        """Create limit order"""
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = "LMT"
        order.lmtPrice = limit_price
        order.tif = "DAY"
        order.transmit = True
        return order
    
    def create_market_order(self, action: str, quantity: int) -> Order:
        """Create market order"""
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = "MKT"
        order.tif = "DAY"
        order.transmit = True
        return order
    
    def create_adaptive_order(self, action: str, quantity: int, 
                            priority: str = "Patient", limit_price: float = 0) -> Order:
        """Create adaptive order"""
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = "LMT" if limit_price > 0 else "MKT"
        if limit_price > 0:
            order.lmtPrice = limit_price
        order.algoStrategy = "Adaptive"
        order.algoParams = []
        order.algoParams.append(("adaptivePriority", priority))
        order.tif = "DAY"
        order.transmit = True
        return order
    
    # ============== STUBS FOR DISABLED FEATURES ==============
    
    def get_last_price(self, symbol: str, timeout: float = 5.0) -> Optional[float]:
        """DISABLED - No market data"""
        return None
    
    def get_bid_ask(self, symbol: str, timeout: float = 5.0) -> Optional[Dict[str, float]]:
        """DISABLED - No market data"""
        return None
    
    def get_historical_data(self, symbol: str, duration: str = "1 D", 
                           bar_size: str = "1 min", what_to_show: str = "TRADES",
                           timeout: float = 10.0) -> Optional[list]:
        """DISABLED - No historical data"""
        return []
    
    def tickPrice(self, reqId: int, tickType: int, price: float, attrib):
        """DISABLED - Ignore market data"""
        pass
    
    def tickSize(self, reqId: int, tickType: int, size: int):
        """DISABLED - Ignore market data"""
        pass
    
    def historicalData(self, reqId: int, bar):
        """DISABLED - Ignore historical data"""
        pass
    
    def historicalDataEnd(self, reqId: int, start: str, end: str):
        """DISABLED - Ignore historical data"""
        pass


# ============== TEST ==============

if __name__ == "__main__":
    print("="*60)
    print("🧪 TESTING STRIPPED IB CLIENT")
    print("="*60)
    
    client = IBClient(client_id=777)
    
    if client.connect_and_run("192.168.0.15", 4002, 777):
        # Request positions
        client.reqPositions()
        
        # Request account
        client.reqAccountSummary(1, "All", "NetLiquidation,BuyingPower")
        
        # Wait for data
        time.sleep(3)
        
        # Show positions
        if client.positions:
            print("\n📊 Positions:")
            for symbol, data in client.positions.items():
                print(f"  {symbol}: {data['position']} @ ${data['avg_cost']:.2f}")
        
        # Disconnect
        client.disconnect()
        print("\n✅ Test complete")
    else:
        print("\n❌ Failed to connect")