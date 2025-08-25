#!/usr/bin/env python3
"""
MINIMAL IB Client - Orders, Positions, Portfolio ONLY
No market data, no historical data, no complex features
Just the essentials for order execution and position tracking
"""

import threading
import time
from typing import Dict, Optional
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.order_state import OrderState
from ibapi.execution import Execution


class MinimalIBClient(EWrapper, EClient):
    """
    Minimal IB client for order execution and position tracking only.
    No market data subscriptions that could cause hangs.
    """
    
    def __init__(self, client_id: int = 1):
        EWrapper.__init__(self)
        EClient.__init__(self, self)
        
        self.client_id = client_id
        self.connected = False
        self.next_order_id = None
        
        # Order tracking
        self.order_statuses = {}  # order_id -> {status, filled, remaining}
        self.executions = {}  # order_id -> [executions]
        
        # Position and account tracking  
        self.positions = {}  # symbol -> {position, avg_cost}
        self.account_values = {}  # key -> value
        
        # Connection event
        self.connection_event = threading.Event()
        
    # ============== CONNECTION CALLBACKS ==============
    
    def nextValidId(self, orderId: int):
        """Called when connection is established"""
        self.next_order_id = orderId
        self.connected = True
        self.connection_event.set()
        print(f"✅ Connected! Next order ID: {orderId}")
        
    def connectionClosed(self):
        """Called when connection is closed"""
        self.connected = False
        print("❌ Connection closed")
        
    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        """Handle errors"""
        if errorCode == 502:  # Cannot connect
            print(f"❌ Cannot connect to TWS/Gateway: {errorString}")
        elif errorCode == 504:  # Not connected
            print(f"❌ Not connected to TWS/Gateway")
        elif errorCode == 2103:  # Market data farm connection broken
            pass  # Ignore market data errors
        elif errorCode == 2104:  # Market data farm connection OK
            pass  # Ignore market data errors
        elif errorCode == 2106:  # HMDS data farm connection broken
            pass  # Ignore historical data errors
        elif errorCode == 2158:  # Sec-def data farm connection broken
            pass  # Ignore
        elif errorCode >= 2000:  # Warning
            if errorCode != 2104 and errorCode != 2106 and errorCode != 2158:
                print(f"⚠️  Warning {errorCode}: {errorString}")
        else:
            print(f"Error {errorCode}: {errorString}")
            
    # ============== ORDER CALLBACKS ==============
    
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
        
    def openOrder(self, orderId, contract: Contract, order: Order, orderState: OrderState):
        """Open order callback"""
        print(f"📋 Open Order {orderId}: {order.action} {order.totalQuantity} {contract.symbol}")
        
    def execDetails(self, reqId, contract: Contract, execution: Execution):
        """Execution details"""
        if execution.orderId not in self.executions:
            self.executions[execution.orderId] = []
        self.executions[execution.orderId].append(execution)
        print(f"✅ Execution: {execution.side} {execution.shares} {contract.symbol} @ ${execution.price:.2f}")
        
    # ============== POSITION CALLBACKS ==============
    
    def position(self, account: str, contract: Contract, position: float, avgCost: float):
        """Position update"""
        self.positions[contract.symbol] = {
            'position': position,
            'avg_cost': avgCost
        }
        if position != 0:
            print(f"📈 Position: {contract.symbol} = {position} @ ${avgCost:.2f}")
            
    def positionEnd(self):
        """End of position updates"""
        print(f"📊 Total positions: {len(self.positions)}")
        
    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        """Account summary update"""
        self.account_values[tag] = value
        if tag in ['NetLiquidation', 'BuyingPower', 'TotalCashValue']:
            print(f"💰 {tag}: {currency} {value}")
            
    def accountSummaryEnd(self, reqId: int):
        """End of account summary"""
        print("📊 Account summary complete")
        
    # ============== SIMPLE CONNECTION METHOD ==============
    
    def connect_simple(self, host: str = "192.168.0.15", port: int = 4002) -> bool:
        """
        Simple connection method without market data
        Returns True if connected successfully
        """
        try:
            print(f"\n🔌 Connecting to {host}:{port} (Client ID: {self.client_id})...")
            
            # Connect
            self.connect(host, port, self.client_id)
            
            # Start message processing thread
            api_thread = threading.Thread(target=self.run, daemon=True)
            api_thread.start()
            
            # Wait for connection (max 10 seconds)
            if self.connection_event.wait(timeout=10):
                print("✅ Connection successful!")
                
                # Request positions
                self.reqPositions()
                
                # Request account summary (minimal)
                self.reqAccountSummary(1, "All", "NetLiquidation,TotalCashValue,BuyingPower")
                
                return True
            else:
                print("❌ Connection timeout")
                self.disconnect()
                return False
                
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False
            
    # ============== ORDER MANAGEMENT ==============
    
    def place_order(self, symbol: str, action: str, quantity: int, 
                   order_type: str = "MKT", limit_price: float = 0) -> Optional[int]:
        """
        Place a simple order
        Returns order ID if successful
        """
        if not self.connected:
            print("❌ Not connected")
            return None
            
        if self.next_order_id is None:
            print("❌ No valid order ID")
            return None
            
        # Create contract
        contract = Contract()
        contract.symbol = symbol
        contract.secType = "STK"
        contract.exchange = "SMART"
        contract.currency = "USD"
        
        # Create order
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = order_type
        if order_type == "LMT":
            order.lmtPrice = limit_price
        order.tif = "DAY"
        
        # Place order
        order_id = self.next_order_id
        self.placeOrder(order_id, contract, order)
        print(f"📤 Placed order {order_id}: {action} {quantity} {symbol} @ {order_type}")
        
        # Increment order ID
        self.next_order_id += 1
        
        return order_id
        
    def cancel_order(self, order_id: int) -> bool:
        """Cancel an order"""
        if not self.connected:
            print("❌ Not connected")
            return False
            
        self.cancelOrder(order_id, "")
        print(f"🚫 Cancelled order {order_id}")
        return True
        
    def get_positions(self) -> Dict:
        """Get current positions"""
        return self.positions.copy()
        
    def get_account_value(self, key: str) -> Optional[str]:
        """Get specific account value"""
        return self.account_values.get(key)
        
    def is_connected(self) -> bool:
        """Check if connected"""
        return self.connected


# ============== TEST FUNCTION ==============

def test_minimal_client():
    """Test the minimal IB client"""
    print("="*60)
    print("🚀 MINIMAL IB CLIENT TEST")
    print("="*60)
    
    # Create client
    client = MinimalIBClient(client_id=999)
    
    # Connect
    if client.connect_simple(host="192.168.0.15", port=4002):
        
        # Wait a bit for initial data
        time.sleep(3)
        
        # Show positions
        positions = client.get_positions()
        if positions:
            print("\n📊 Current Positions:")
            for symbol, data in positions.items():
                print(f"  {symbol}: {data['position']} @ ${data['avg_cost']:.2f}")
        else:
            print("\n📊 No positions")
            
        # Show account values
        print("\n💰 Account Values:")
        for key in ['NetLiquidation', 'BuyingPower', 'TotalCashValue']:
            value = client.get_account_value(key)
            if value:
                print(f"  {key}: ${value}")
                
        # Test order placement (commented out for safety)
        # order_id = client.place_order("AAPL", "BUY", 1, "LMT", 100.00)
        # if order_id:
        #     time.sleep(2)
        #     client.cancel_order(order_id)
        
        # Disconnect
        client.disconnect()
        print("\n✅ Test complete")
        
    else:
        print("\n❌ Failed to connect")


if __name__ == "__main__":
    test_minimal_client()