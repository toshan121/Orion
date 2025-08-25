#!/usr/bin/env python3
"""
Diagnose why orders aren't filling
"""

import asyncio
import pymongo
from datetime import datetime, timezone
import requests
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, GetOrdersRequest
from alpaca.trading.enums import OrderSide, TimeInForce, OrderStatus

class FillDiagnosis:
    def __init__(self):
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        self.trading_server = "http://localhost:8000"
        
        # Connect directly to Alpaca
        self.alpaca = TradingClient(
            api_key='PKLBPTX0HJHXYAG6R3DH',
            secret_key='Io3uYoayF2OlGfhMZOQx0IOEVXqsFRMGlkmL8238',
            paper=True
        )
        
    def check_market_hours(self):
        """Check if market is open"""
        print("\n" + "="*60)
        print("CHECKING MARKET HOURS")
        print("="*60)
        
        clock = self.alpaca.get_clock()
        print(f"Market open: {clock.is_open}")
        print(f"Next open: {clock.next_open}")
        print(f"Next close: {clock.next_close}")
        
        return clock.is_open
        
    def check_alpaca_orders(self):
        """Check recent Alpaca orders directly"""
        print("\n" + "="*60)
        print("CHECKING ALPACA ORDERS DIRECTLY")
        print("="*60)
        
        try:
            # Get all orders
            orders = self.alpaca.get_orders(GetOrdersRequest(status=OrderStatus.ALL, limit=10))
            
            if not orders:
                print("No orders found")
                return
                
            for order in orders[:5]:
                print(f"\n{order.symbol}: {order.side} {order.qty}")
                print(f"  Status: {order.status}")
                print(f"  Type: {order.order_type}")
                if hasattr(order, 'limit_price') and order.limit_price:
                    print(f"  Limit: ${order.limit_price}")
                print(f"  Created: {order.created_at}")
                if order.filled_qty:
                    print(f"  Filled: {order.filled_qty} @ ${order.filled_avg_price}")
                    
            # Count by status
            status_counts = {}
            for order in orders:
                status_counts[order.status] = status_counts.get(order.status, 0) + 1
            
            print(f"\nOrder status summary:")
            for status, count in status_counts.items():
                print(f"  {status}: {count}")
                
        except Exception as e:
            print(f"Error checking orders: {e}")
            
    async def test_crypto_order(self):
        """Test with crypto which trades 24/7"""
        print("\n" + "="*60)
        print("TESTING CRYPTO ORDER (24/7 TRADING)")
        print("="*60)
        
        try:
            # Place a tiny BTC order
            order = self.alpaca.submit_order(
                MarketOrderRequest(
                    symbol="BTC/USD",
                    qty=0.0001,  # Very small amount
                    side=OrderSide.BUY,
                    time_in_force=TimeInForce.GTC
                )
            )
            
            print(f"Placed crypto order: {order.id}")
            print(f"Symbol: {order.symbol}")
            print(f"Qty: {order.qty}")
            print(f"Status: {order.status}")
            
            # Wait a bit
            await asyncio.sleep(5)
            
            # Check status
            updated = self.alpaca.get_order_by_id(order.id)
            print(f"\nAfter 5 seconds:")
            print(f"  Status: {updated.status}")
            if updated.filled_qty:
                print(f"  ✅ FILLED: {updated.filled_qty} @ ${updated.filled_avg_price}")
                return True
            else:
                print(f"  ❌ NOT FILLED")
                return False
                
        except Exception as e:
            print(f"Error with crypto order: {e}")
            return False
            
    async def test_stock_market_order(self):
        """Test with a true MARKET order during market hours"""
        print("\n" + "="*60)
        print("TESTING STOCK MARKET ORDER")
        print("="*60)
        
        try:
            # Place a small AAPL market order
            order = self.alpaca.submit_order(
                MarketOrderRequest(
                    symbol="AAPL",
                    qty=1,
                    side=OrderSide.BUY,
                    time_in_force=TimeInForce.DAY
                )
            )
            
            print(f"Placed market order: {order.id}")
            print(f"Symbol: {order.symbol}")
            print(f"Type: MARKET")
            print(f"Status: {order.status}")
            
            # Wait a bit
            await asyncio.sleep(5)
            
            # Check status
            updated = self.alpaca.get_order_by_id(order.id)
            print(f"\nAfter 5 seconds:")
            print(f"  Status: {updated.status}")
            if updated.filled_qty:
                print(f"  ✅ FILLED: {updated.filled_qty} @ ${updated.filled_avg_price}")
                return True
            else:
                print(f"  ❌ NOT FILLED")
                if updated.status == 'rejected':
                    print(f"  Reject reason: Market likely closed")
                return False
                
        except Exception as e:
            print(f"Error with market order: {e}")
            return False
            
    async def diagnose_all(self):
        """Run all diagnostics"""
        print("\n" + "="*80)
        print("FILL DIAGNOSIS")
        print("="*80)
        
        # Check market hours
        market_open = self.check_market_hours()
        
        # Check existing orders
        self.check_alpaca_orders()
        
        # Test crypto (24/7)
        crypto_filled = await self.test_crypto_order()
        
        # Test stock if market open
        if market_open:
            stock_filled = await self.test_stock_market_order()
        else:
            print("\nSkipping stock test - market closed")
            stock_filled = False
            
        # Diagnosis
        print("\n" + "="*80)
        print("DIAGNOSIS RESULTS")
        print("="*80)
        
        if crypto_filled:
            print("✅ Crypto orders CAN fill")
            print("✅ Alpaca connection working")
            print("❌ Stock orders not filling because:")
            if not market_open:
                print("   - Market is CLOSED")
            else:
                print("   - Limit prices too far from market")
        else:
            print("❌ Even crypto orders not filling")
            print("Possible issues:")
            print("  - Alpaca account restrictions")
            print("  - API credentials invalid")
            print("  - Paper trading disabled")
            
        print("\nRECOMMENDATION:")
        if not market_open:
            print("  Wait for market to open (9:30 AM - 4:00 PM ET)")
            print("  OR use crypto symbols for 24/7 testing")
        print("  Use MARKET orders for guaranteed fills during testing")

async def main():
    diag = FillDiagnosis()
    await diag.diagnose_all()

if __name__ == "__main__":
    asyncio.run(main())