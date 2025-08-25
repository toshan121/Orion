#!/usr/bin/env python3
"""
LEAN IB Client - Minimized version of advanced client
Removes all potential hanging points while keeping core functionality
"""

import threading
import time
from datetime import datetime
from typing import Dict, Any, Optional
from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order
from ibapi.order_state import OrderState
from ibapi.execution import Execution
import structlog
import os


class LeanIBClient(EWrapper, EClient):
    """
    Lean IB client - removes all blocking operations and complex synchronization
    """
    
    def __init__(self, client_id: int = 1):
        EWrapper.__init__(self)
        EClient.__init__(self, self)
        
        self.client_id = client_id
        self.logger = structlog.get_logger("LeanIBClient")
        
        # Connection state
        self.connected = False
        self.next_order_id = None
        
        # Simple tracking without locks or events
        self.active_orders = {}
        self.order_statuses = {}
        self.positions = {}
        self.account_values = {}
        
        # Request ID counter
        self.next_req_id = 1000
        
    # ============== CONNECTION ==============
    
    def connect_lean(self, host: str = "192.168.0.15", port: int = 4002) -> bool:
        """
        Lean connection method - no complex validation or waiting
        """
        try:
            print(f"🔌 Connecting to {host}:{port} (Client ID: {self.client_id})...")
            
            # Simple connect
            self.connect(host, port, self.client_id)
            
            # Start API thread
            api_thread = threading.Thread(target=self.run, daemon=True)
            api_thread.start()
            
            # Simple wait for connection - no complex monitoring
            for i in range(50):  # 5 seconds max
                if self.connected:
                    print(f"✅ Connected! Next order ID: {self.next_order_id}")
                    return True
                time.sleep(0.1)
            
            print("❌ Connection timeout")
            return False
            
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False
    
    def disconnect_lean(self):
        """Simple disconnect without complex cleanup"""
        try:
            if self.isConnected():
                self.disconnect()
                print("🔌 Disconnected")
        except:
            pass  # Ignore disconnect errors
    
    # ============== CALLBACKS (MINIMAL) ==============
    
    def nextValidId(self, orderId: int):
        """Connection established"""
        self.next_order_id = orderId
        self.connected = True
        print(f"✅ Connected with next order ID: {orderId}")
    
    def connectionClosed(self):
        """Connection closed"""
        self.connected = False
        print("🔌 Connection closed")
    
    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        """Handle errors - just log, don't block"""
        if errorCode < 2000:  # Error
            print(f"❌ Error {errorCode}: {errorString}")
        elif errorCode < 2100:  # Warning  
            pass  # Ignore warnings to reduce noise
    
    def orderStatus(self, orderId, status, filled, remaining, avgFillPrice, 
                   permId, parentId, lastFillPrice, clientId, whyHeld, mktCapPrice):
        """Order status update - no locks"""
        self.order_statuses[orderId] = {
            'status': status,
            'filled': filled,
            'remaining': remaining,
            'avg_fill_price': avgFillPrice
        }
        print(f"📊 Order {orderId}: {status} | Filled: {filled} @ ${avgFillPrice:.2f}")
    
    def openOrder(self, orderId, contract: Contract, order: Order, orderState: OrderState):
        """Open order - no complex tracking"""
        print(f"📋 Open order {orderId}: {order.action} {order.totalQuantity} {contract.symbol}")
    
    def execDetails(self, reqId, contract: Contract, execution: Execution):
        """Execution details - simple logging"""
        print(f"✅ Execution: {execution.side} {execution.shares} {contract.symbol} @ ${execution.price:.2f}")
    
    def position(self, account: str, contract: Contract, position: float, avgCost: float):
        """Position update - simple storage"""
        self.positions[contract.symbol] = {
            'position': position,
            'avg_cost': avgCost
        }
        if position != 0:
            print(f"📈 Position: {contract.symbol} = {position} @ ${avgCost:.2f}")
    
    def accountSummary(self, reqId: int, account: str, tag: str, value: str, currency: str):
        """Account summary - simple storage"""
        self.account_values[tag] = value
        if tag in ['NetLiquidation', 'BuyingPower', 'TotalCashValue']:
            print(f"💰 {tag}: {currency} {value}")
    
    # ============== ORDER MANAGEMENT (LEAN) ==============
    
    def place_order(self, internal_order_id: str, contract: Contract, order: Order) -> Optional[int]:
        """
        Place order - no validation, no waiting
        """
        if not self.connected or self.next_order_id is None:
            print("❌ Not connected or no valid order ID")
            return None
        
        try:
            order_id = self.next_order_id
            self.placeOrder(order_id, contract, order)
            print(f"📤 Placed order {order_id}: {order.action} {order.totalQuantity} {contract.symbol}")
            
            # Track order
            self.active_orders[order_id] = {
                'internal_id': internal_order_id,
                'symbol': contract.symbol,
                'action': order.action,
                'quantity': order.totalQuantity
            }
            
            # Increment for next order
            self.next_order_id += 1
            
            return order_id
            
        except Exception as e:
            print(f"❌ Order placement error: {e}")
            return None
    
    def cancel_order(self, order_id: int):
        """
        Cancel order - no waiting for confirmation
        """
        try:
            self.cancelOrder(order_id, "")
            print(f"🚫 Cancel requested for order {order_id}")
        except Exception as e:
            print(f"❌ Cancel error: {e}")
    
    def create_stock_contract(self, symbol: str) -> Contract:
        """Create simple stock contract"""
        contract = Contract()
        contract.symbol = symbol
        contract.secType = "STK"
        contract.exchange = "SMART"
        contract.currency = "USD"
        return contract
    
    def create_limit_order(self, action: str, quantity: int, limit_price: float) -> Order:
        """Create simple limit order"""
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = "LMT"
        order.lmtPrice = limit_price
        order.tif = "DAY"
        order.transmit = True
        return order
    
    def create_market_order(self, action: str, quantity: int) -> Order:
        """Create simple market order"""
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = "MKT"
        order.tif = "DAY"
        order.transmit = True
        return order
    
    def create_adaptive_order(self, action: str, quantity: int, 
                            priority: str = "Patient", limit_price: float = 0) -> Order:
        """Create adaptive algo order"""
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
    
    # ============== SIMPLE GETTERS ==============
    
    def is_connected(self) -> bool:
        """Check if connected"""
        return self.connected
    
    def get_positions(self) -> Dict:
        """Get current positions"""
        return self.positions.copy()
    
    def get_order_status(self, order_id: int) -> Optional[Dict]:
        """Get order status"""
        return self.order_statuses.get(order_id)


# ============== TEST ==============

def test_lean_client():
    """Test the lean IB client"""
    print("="*60)
    print("🚀 LEAN IB CLIENT TEST")
    print("="*60)
    
    client = LeanIBClient(client_id=888)
    
    if client.connect_lean(host="192.168.0.15", port=4002):
        
        # Request positions
        client.reqPositions()
        
        # Request account summary
        client.reqAccountSummary(1, "All", "NetLiquidation,BuyingPower,TotalCashValue")
        
        # Wait a bit for data
        time.sleep(3)
        
        # Show positions
        positions = client.get_positions()
        if positions:
            print("\n📊 Positions:")
            for symbol, data in positions.items():
                print(f"  {symbol}: {data['position']} @ ${data['avg_cost']:.2f}")
        
        # Test order (commented out for safety)
        # contract = client.create_stock_contract("AAPL")
        # order = client.create_limit_order("BUY", 1, 100.00)
        # order_id = client.place_order("test_001", contract, order)
        # if order_id:
        #     time.sleep(2)
        #     client.cancel_order(order_id)
        
        client.disconnect_lean()
        print("\n✅ Test complete")
        return True
    else:
        print("\n❌ Failed to connect")
        return False


if __name__ == "__main__":
    test_lean_client()