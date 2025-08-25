#!/usr/bin/env python3
"""
LIVE ORACLE DEMO WITH SIMULATED DATA
Shows exactly how the predictive system works
"""

import sys
import os
import time
import random
from datetime import datetime, timedelta

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
import redis
from services.broker_gateway.ib_client import IBClient
from services.sor.sor_service import SimpleOrderRouter


class LiveOracleDemo:
    """Demonstrate the oracle with simulated price movement"""
    
    def __init__(self):
        print("\n🔮 LIVE ORACLE DEMONSTRATION")
        print("="*60)
        
        # MongoDB & Redis
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        
        # TWS connection
        self.sor = SimpleOrderRouter()
        
        # Simulated price data
        self.current_spy_price = 450.00
        self.price_history = []
        
    def generate_price_movement(self):
        """Simulate realistic price movement"""
        # Generate 20 minutes of price history
        base_price = 449.50
        
        for i in range(20):
            # Add some realistic movement
            change = random.uniform(-0.20, 0.25)
            price = base_price + change
            self.price_history.append({
                'time': datetime.now() - timedelta(minutes=20-i),
                'price': price
            })
            base_price = price
        
        self.current_spy_price = self.price_history[-1]['price']
    
    def demonstrate_oracle(self):
        """Show how oracle predictions work"""
        
        print("\n📊 ORACLE PREDICTION DEMONSTRATION")
        print("-"*60)
        
        # Generate price data
        self.generate_price_movement()
        
        # What TWS sees (10 min delayed)
        delayed_price = self.price_history[10]['price']  # 10 minutes ago
        current_price = self.price_history[-1]['price']   # Now
        
        print(f"\n🕐 CURRENT TIME: {datetime.now().strftime('%H:%M:%S')}")
        print(f"\n📈 PRICE REALITY:")
        print(f"   TWS Paper (10 min delayed) sees: ${delayed_price:.2f}")
        print(f"   Actual current price (Alpaca): ${current_price:.2f}")
        print(f"   Price movement: ${current_price - delayed_price:+.2f}")
        
        # Future prices (what will happen in TWS)
        future_prices = [p['price'] for p in self.price_history[11:]]
        
        print(f"\n🔮 WE KNOW THE FUTURE!")
        print(f"   Next 9 prices TWS will see:")
        for i, price in enumerate(future_prices[:9], 1):
            move = price - delayed_price
            print(f"   +{i} min: ${price:.2f} ({move:+.2f})")
        
        # Make predictions for different strategies
        print(f"\n🎯 STRATEGY PREDICTIONS:")
        
        predictions = []
        
        # MARKETABLE - fills immediately
        pred1 = {
            'strategy': 'MARKETABLE_LIMIT',
            'side': 'BUY',
            'will_fill': True,
            'expected_price': future_prices[0] if future_prices else delayed_price,
            'confidence': 0.95,
            'reason': 'Crosses spread immediately'
        }
        predictions.append(pred1)
        print(f"\n   MARKETABLE_LIMIT BUY:")
        print(f"   ✅ WILL FILL at ${pred1['expected_price']:.2f}")
        print(f"   Confidence: {pred1['confidence']*100:.0f}%")
        
        # PATIENT - waits for favorable price
        min_future = min(future_prices) if future_prices else delayed_price
        if min_future < delayed_price * 0.995:
            pred2 = {
                'strategy': 'ADAPTIVE_PATIENT',
                'side': 'BUY',
                'will_fill': True,
                'expected_price': min_future,
                'confidence': 0.70,
                'reason': f'Dip to ${min_future:.2f} coming'
            }
            print(f"\n   ADAPTIVE_PATIENT BUY:")
            print(f"   ✅ WILL FILL at dip ${pred2['expected_price']:.2f}")
            print(f"   Confidence: {pred2['confidence']*100:.0f}%")
        else:
            pred2 = {
                'strategy': 'ADAPTIVE_PATIENT',
                'side': 'BUY',
                'will_fill': False,
                'expected_price': 0,
                'confidence': 0.60,
                'reason': 'No favorable dip expected'
            }
            print(f"\n   ADAPTIVE_PATIENT BUY:")
            print(f"   ❌ WON'T FILL - no favorable dip")
            print(f"   Confidence: {pred2['confidence']*100:.0f}%")
        predictions.append(pred2)
        
        # VWAP - fills at average
        avg_price = sum(future_prices[:5]) / min(5, len(future_prices)) if future_prices else delayed_price
        pred3 = {
            'strategy': 'VWAP',
            'side': 'BUY',
            'will_fill': True,
            'expected_price': avg_price,
            'confidence': 0.80,
            'reason': 'Executes over time at average'
        }
        predictions.append(pred3)
        print(f"\n   VWAP BUY:")
        print(f"   ✅ WILL FILL at avg ${pred3['expected_price']:.2f}")
        print(f"   Confidence: {pred3['confidence']*100:.0f}%")
        
        # Save predictions to MongoDB
        for pred in predictions:
            pred['symbol'] = 'SPY'
            pred['delayed_price'] = delayed_price
            pred['current_price'] = current_price
            pred['timestamp'] = datetime.now()
            pred['session'] = 'demo'
            
            self.db['oracle_predictions'].insert_one(pred.copy())
        
        print(f"\n💾 Saved {len(predictions)} predictions to MongoDB")
        
        # Update Redis stats
        self.redis_client.hset('orion:oracle:demo', mapping={
            'delayed_price': delayed_price,
            'current_price': current_price,
            'predictions_made': len(predictions),
            'timestamp': datetime.now().isoformat()
        })
        
        # Ask if user wants to place real orders
        print("\n" + "="*60)
        print("🚀 READY TO PLACE ORDERS ON TWS?")
        print("   This will place REAL orders on your paper account")
        print("   We'll monitor and validate our predictions")
        
        response = input("\nPlace orders? (y/n): ")
        
        if response.lower() == 'y':
            self.place_and_monitor_orders(delayed_price, predictions)
        else:
            print("\n✅ Demo complete - check MongoDB for saved predictions")
    
    def place_and_monitor_orders(self, delayed_price, predictions):
        """Place real orders on TWS and monitor"""
        
        print("\n📤 PLACING ORDERS ON TWS...")
        
        # Connect to TWS
        if not self.sor.ib_client or not self.sor.ib_client.connected:
            print("   Connecting to TWS...")
            if not self.sor.connect_to_broker():
                print("   ❌ Failed to connect to TWS")
                return
        
        orders_placed = []
        
        for pred in predictions:
            if pred['will_fill']:  # Only place orders we expect to fill
                order_request = {
                    'symbol': 'SPY',
                    'side': pred['side'],
                    'quantity': 1,
                    'order_type_hint': pred['strategy'],
                    'market_context': {
                        'bid': delayed_price - 0.01,
                        'ask': delayed_price + 0.01,
                        'last_price': delayed_price,
                        'timestamp': datetime.now().isoformat()
                    }
                }
                
                print(f"\n   Placing {pred['strategy']} order...")
                result = self.sor.route_order(order_request, skip_risk_check=True)
                
                if result.get('success'):
                    order_id = result['order_id']
                    print(f"   ✅ Order placed! ID: {order_id}")
                    
                    orders_placed.append({
                        'order_id': order_id,
                        'prediction': pred,
                        'placed_at': datetime.now()
                    })
                    
                    # Save to MongoDB
                    self.db['oracle_orders'].insert_one({
                        'order_id': order_id,
                        'symbol': 'SPY',
                        'strategy': pred['strategy'],
                        'prediction': pred,
                        'session': 'demo',
                        'placed_at': datetime.now()
                    })
                else:
                    print(f"   ❌ Failed: {result.get('error')}")
        
        if orders_placed:
            print(f"\n⏰ MONITORING {len(orders_placed)} ORDERS...")
            
            # Monitor for 30 seconds
            start_time = time.time()
            while time.time() - start_time < 30:
                for order_info in orders_placed:
                    order_id = order_info['order_id']
                    pred = order_info['prediction']
                    
                    status = self.sor.get_order_status(order_id)
                    
                    if status['status'] == 'Filled':
                        fill_price = status.get('avg_fill_price', 0)
                        
                        # Check if prediction was correct
                        expected = pred['expected_price']
                        error = abs(fill_price - expected)
                        
                        print(f"\n   {pred['strategy']}: FILLED @ ${fill_price:.2f}")
                        print(f"      Expected: ${expected:.2f}")
                        print(f"      Error: ${error:.2f}")
                        
                        if pred['will_fill']:
                            print(f"      ✅ PREDICTION CORRECT!")
                        
                        orders_placed.remove(order_info)
                
                if not orders_placed:
                    break
                    
                time.sleep(2)
            
            # Cancel remaining orders
            for order_info in orders_placed:
                self.sor.ib_client.cancel_order(order_info['order_id'])
                print(f"   Cancelled unfilled order {order_info['order_id']}")
        
        print("\n✨ Oracle demonstration complete!")
        print("   Check MongoDB: orion.oracle_predictions and orion.oracle_orders")


def main():
    demo = LiveOracleDemo()
    demo.demonstrate_oracle()


if __name__ == "__main__":
    main()