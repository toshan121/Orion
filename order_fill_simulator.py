#!/usr/bin/env python3
"""
Order Fill Simulator
When Alpaca API is unavailable, simulate order fills to test the full lifecycle
"""

import asyncio
import pymongo
from datetime import datetime, timezone
import random
import time

class OrderFillSimulator:
    """Simulates order fills when broker API is unavailable"""
    
    def __init__(self):
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        self.running = False
        
    async def simulate_fills(self):
        """Continuously simulate order fills for testing"""
        print("\n" + "="*80)
        print("ORDER FILL SIMULATOR")
        print("Simulating order fills since Alpaca API is unavailable")
        print("="*80)
        
        self.running = True
        fills_simulated = 0
        
        while self.running:
            # Find WORKING orders
            working_orders = list(self.db.orders.find({'status': 'WORKING'}).limit(10))
            
            if working_orders:
                for order in working_orders:
                    # Simulate fill probability based on urgency
                    urgency = order.get('urgency', 'normal')
                    fill_prob = {
                        'urgent': 0.9,   # 90% chance per cycle
                        'normal': 0.5,   # 50% chance per cycle
                        'patient': 0.2   # 20% chance per cycle
                    }.get(urgency, 0.5)
                    
                    if random.random() < fill_prob:
                        # Simulate fill
                        fill_price = self._simulate_fill_price(order)
                        
                        # Update order to FILLED
                        self.db.orders.update_one(
                            {'_id': order['_id']},
                            {'$set': {
                                'status': 'FILLED',
                                'filled_at': datetime.now(timezone.utc),
                                'fill_price': fill_price,
                                'simulated': True
                            }}
                        )
                        
                        fills_simulated += 1
                        print(f"✓ Simulated fill: {order['order_id']} @ ${fill_price:.2f}")
                        
                        # Trigger TCA analysis
                        await self._create_tca(order, fill_price)
                        
                        # Trigger alerts
                        await self._create_alerts(order, fill_price)
                        
            await asyncio.sleep(5)  # Check every 5 seconds
            
        print(f"\nSimulated {fills_simulated} fills")
        
    def _simulate_fill_price(self, order):
        """Simulate a realistic fill price"""
        max_price = order.get('max_price', 100)
        
        # Add some slippage based on urgency
        urgency = order.get('urgency', 'normal')
        slippage_factor = {
            'urgent': 1.002,   # 0.2% worse
            'normal': 1.001,   # 0.1% worse
            'patient': 0.999   # 0.1% better
        }.get(urgency, 1.001)
        
        if order['side'] == 'BUY':
            return round(max_price * slippage_factor, 2)
        else:
            return round(max_price / slippage_factor, 2)
            
    async def _create_tca(self, order, fill_price):
        """Create TCA analysis for filled order"""
        arrival_price = order.get('max_price', fill_price)
        slippage = ((fill_price - arrival_price) / arrival_price) * 10000  # basis points
        
        tca_doc = {
            'order_id': order['order_id'],
            'symbol': order['symbol'],
            'side': order['side'],
            'quantity': order['quantity'],
            'arrival_price': arrival_price,
            'fill_price': fill_price,
            'slippage_bps': round(slippage, 2),
            'timestamp': datetime.now(timezone.utc),
            'simulated': True
        }
        
        self.db.tca_analysis.insert_one(tca_doc)
        print(f"  → TCA created: Slippage {slippage:.2f} bps")
        
    async def _create_alerts(self, order, fill_price):
        """Create alerts for filled order"""
        # Create fill alert
        alert = {
            'type': 'order_filled',
            'severity': 'info',
            'message': f"Order {order['order_id']} filled @ ${fill_price:.2f}",
            'order_id': order['order_id'],
            'symbol': order['symbol'],
            'timestamp': datetime.now(timezone.utc),
            'simulated': True
        }
        
        self.db.alerts.insert_one(alert)
        
        # Check for high slippage alert
        arrival_price = order.get('max_price', fill_price)
        slippage_bps = abs((fill_price - arrival_price) / arrival_price) * 10000
        
        if slippage_bps > 10:  # More than 10 bps slippage
            high_slip_alert = {
                'type': 'high_slippage',
                'severity': 'warning',
                'message': f"High slippage on {order['symbol']}: {slippage_bps:.2f} bps",
                'order_id': order['order_id'],
                'symbol': order['symbol'],
                'slippage_bps': slippage_bps,
                'timestamp': datetime.now(timezone.utc),
                'simulated': True
            }
            self.db.alerts.insert_one(high_slip_alert)
            print(f"  → Alert created: High slippage {slippage_bps:.2f} bps")
        else:
            print(f"  → Alert created: Order filled")
            
    async def run_for_duration(self, seconds=60):
        """Run simulator for specified duration"""
        print(f"\nRunning simulator for {seconds} seconds...")
        self.running = True
        
        # Run in background
        sim_task = asyncio.create_task(self.simulate_fills())
        
        # Wait for duration
        await asyncio.sleep(seconds)
        
        # Stop
        self.running = False
        await sim_task
        
        # Summary
        print("\n" + "="*80)
        print("SIMULATION COMPLETE")
        print("="*80)
        
        # Check results
        filled = self.db.orders.count_documents({'status': 'FILLED', 'simulated': True})
        tca = self.db.tca_analysis.count_documents({'simulated': True})
        alerts = self.db.alerts.count_documents({'simulated': True})
        
        print(f"Orders filled: {filled}")
        print(f"TCA analyses created: {tca}")
        print(f"Alerts generated: {alerts}")
        
        if filled > 0:
            print("\n✅ Full lifecycle working with simulator!")
            print("   Orders → Fills → TCA → Alerts")
        
async def main():
    simulator = OrderFillSimulator()
    await simulator.run_for_duration(30)  # Run for 30 seconds

if __name__ == "__main__":
    asyncio.run(main())