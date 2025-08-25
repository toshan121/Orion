#!/usr/bin/env python3
"""
ORACLE SENDER - Simulates strategy sending orders
Sends orders 2 minutes before market close
"""

import requests
import json
import time
from datetime import datetime, timedelta
import redis
import random

BASE_URL = "http://localhost:8000"

class OracleSignalSender:
    """Simulates the oracle/strategy sending signals"""
    
    def __init__(self):
        self.redis = redis.Redis(host='localhost', port=6380, decode_responses=True)
        
    def get_current_price(self, symbol):
        """Get current price from Redis"""
        stream_key = f'alpaca_quotes_{symbol}'
        messages = self.redis.xrevrange(stream_key, count=1)
        
        if messages:
            msg_id, data = messages[0]
            return {
                'bid': float(data.get('bid_price', 0)),
                'ask': float(data.get('ask_price', 0))
            }
        return None
        
    def send_market_close_orders(self):
        """
        Simulate sending orders 2 minutes before close
        These would come from your strategy
        """
        
        print("\n" + "="*60)
        print("🔮 ORACLE: Market Close Orders (T-2min)")
        print("="*60)
        
        # Example orders your strategy might send
        orders = [
            {
                "symbol": "ETHUSD",
                "side": "BUY",
                "quantity": 1,
                "urgency": "urgent",  # Need to get filled before close
                "reason": "End of day momentum signal"
            },
            {
                "symbol": "BTCUSD",
                "side": "SELL",
                "quantity": 1,
                "urgency": "urgent",  # Also urgent for close
                "reason": "Take profit before close"
            },
            {
                "symbol": "SOLUSD",
                "side": "BUY",
                "quantity": 2,
                "urgency": "normal",  # Less urgent
                "reason": "Accumulation position"
            }
        ]
        
        for order in orders:
            # Get current price to set max_price
            price_data = self.get_current_price(order['symbol'])
            
            if price_data:
                # For BUY: max_price = ask + tolerance
                # For SELL: max_price = bid - tolerance (conceptually)
                if order['side'] == 'BUY':
                    max_price = price_data['ask'] * 1.005  # 0.5% above ask
                else:
                    max_price = price_data['bid'] * 0.995  # 0.5% below bid
                    
                # Prepare order request
                order_request = {
                    "symbol": order['symbol'],
                    "side": order['side'],
                    "quantity": order['quantity'],
                    "max_price": round(max_price, 2),
                    "urgency": order['urgency'],
                    "time_limit": 120  # 2 minutes to work the order
                }
                
                print(f"\n📡 Sending: {order['symbol']} {order['side']} x{order['quantity']}")
                print(f"   Reason: {order['reason']}")
                print(f"   Current: Bid=${price_data['bid']:.2f} Ask=${price_data['ask']:.2f}")
                print(f"   Max Price: ${max_price:.2f}")
                print(f"   Urgency: {order['urgency'].upper()}")
                
                # Send to trading server
                response = requests.post(f"{BASE_URL}/api/order", json=order_request)
                
                if response.status_code == 200:
                    data = response.json()
                    print(f"   ✅ Order accepted: {data['order_id']}")
                    print(f"   Initial price: ${data.get('initial_price', 0):.2f}")
                else:
                    print(f"   ❌ Order rejected: {response.text}")
                    
            else:
                print(f"   ⚠️ No market data for {order['symbol']}")
                
        print("\n" + "="*60)
        print("✅ All orders sent")
        print("="*60)
        
    def send_test_signals(self, count=5):
        """Send test signals throughout the day"""
        
        print("\n" + "="*60)
        print("🔮 ORACLE: Sending Test Signals")
        print("="*60)
        
        symbols = ['ETHUSD', 'BTCUSD', 'SOLUSD']
        
        for i in range(count):
            symbol = random.choice(symbols)
            side = random.choice(['BUY', 'SELL'])
            urgency = random.choice(['urgent', 'normal', 'patient'])
            
            price_data = self.get_current_price(symbol)
            
            if price_data:
                if side == 'BUY':
                    max_price = price_data['ask'] * 1.01  # 1% above ask
                else:
                    max_price = price_data['bid'] * 0.99  # 1% below bid
                    
                order_request = {
                    "symbol": symbol,
                    "side": side,
                    "quantity": 1,
                    "max_price": round(max_price, 2),
                    "urgency": urgency,
                    "time_limit": 180
                }
                
                print(f"\nSignal #{i+1}: {symbol} {side} ({urgency})")
                
                response = requests.post(f"{BASE_URL}/api/order", json=order_request)
                
                if response.status_code == 200:
                    data = response.json()
                    print(f"✅ Sent: {data['order_id']}")
                else:
                    print(f"❌ Failed: {response.text}")
                    
            time.sleep(5)  # Wait 5 seconds between signals
            
    def monitor_orders(self, duration=60):
        """Monitor all orders for a duration"""
        
        print("\n" + "="*60)
        print("📊 MONITORING ORDERS")
        print("="*60)
        
        start_time = time.time()
        
        while time.time() - start_time < duration:
            # Get system status
            response = requests.get(f"{BASE_URL}/api/status")
            
            if response.status_code == 200:
                data = response.json()
                print(f"\n⏰ T+{int(time.time() - start_time)}s")
                print(f"   Active Orders: {data['active_orders']}")
                print(f"   Buying Power: ${data['buying_power']:,.2f}")
                
            time.sleep(10)
            
        print("\n✅ Monitoring complete")

def main():
    """Main oracle simulation"""
    
    print("""
    =====================================
    ORACLE SIGNAL SENDER
    =====================================
    Simulates strategy sending orders
    =====================================
    """)
    
    # Check server
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=2)
        print("✅ Trading server is running\n")
    except:
        print("❌ Trading server not running!")
        print("Start it with: python3 simple_trading_server.py")
        return
        
    oracle = OracleSignalSender()
    
    # Menu
    while True:
        print("\nWhat would you like to do?")
        print("1. Send market close orders (urgent)")
        print("2. Send test signals")
        print("3. Monitor active orders")
        print("4. Exit")
        
        choice = input("\nChoice: ")
        
        if choice == "1":
            oracle.send_market_close_orders()
        elif choice == "2":
            count = int(input("How many signals? "))
            oracle.send_test_signals(count)
        elif choice == "3":
            duration = int(input("Monitor for how many seconds? "))
            oracle.monitor_orders(duration)
        elif choice == "4":
            break
        else:
            print("Invalid choice")

if __name__ == "__main__":
    main()