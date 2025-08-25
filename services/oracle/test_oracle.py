#!/usr/bin/env python3
"""
Test Oracle Service
Generates random trading signals at intervals for testing the pipeline
"""

import sys
import json
import redis
import random
import time
import uuid
from datetime import datetime
from typing import List, Dict

sys.path.append('/Users/toshan/PycharmProjects/Orion')


class TestOracle:
    """Test oracle that generates random signals"""
    
    def __init__(self, interval_seconds: int = 30):
        self.interval = interval_seconds
        
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # Test connection
        self.redis_client.ping()
        print("✅ Test Oracle connected to Redis")
        
        # Test symbols
        self.symbols = ['AAPL', 'GOOGL', 'MSFT', 'AMZN', 'TSLA', 'META', 'NVDA', 'SPY', 'QQQ']
        
        # Track sent signals
        self.signals_sent = 0
    
    def generate_signal(self) -> Dict:
        """Generate a random test signal"""
        
        signal_id = f"oracle_{self.signals_sent}_{int(time.time())}"
        symbol = random.choice(self.symbols)
        side = random.choice(['BUY', 'SELL'])
        signal_strength = random.uniform(0.5, 0.95)
        urgency = random.choice(['high', 'medium', 'low'])
        
        # Smaller quantities for testing
        quantity = random.choice([1, 5, 10, 25, 50])
        
        signal = {
            'signal_id': signal_id,
            'timestamp_utc': datetime.utcnow().isoformat(),
            'strategy_id': 'TEST_ORACLE',
            'symbol': symbol,
            'side': side,
            'signal_strength': signal_strength,
            'urgency': urgency,
            'quantity': quantity,  # Explicit quantity for testing
            'order_type_hint': 'MARKETABLE_LIMIT',
            'algorithm_hint': 'IB_MARKETABLE_LIMIT'
        }
        
        return signal
    
    def send_signal(self, signal: Dict):
        """Send signal to OMS via Redis"""
        
        print(f"\n{'='*60}")
        print(f"🔮 [ORACLE] GENERATING SIGNAL #{self.signals_sent}")
        print(f"   Symbol: {signal['symbol']}")
        print(f"   Side: {signal['side']}")
        print(f"   Quantity: {signal['quantity']}")
        print(f"   Strength: {signal['signal_strength']:.2f}")
        print(f"   Urgency: {signal['urgency']}")
        
        # Publish to orion:signals channel
        message = {
            'type': 'trade_signal',
            'timestamp': datetime.utcnow().isoformat(),
            'data': signal
        }
        
        self.redis_client.publish('orion:signals', json.dumps(message))
        print(f"   ➡️  SENT TO OMS via orion:signals")
        print(f"{'='*60}\n")
        
        self.signals_sent += 1
    
    def run(self):
        """Main loop - generate signals at intervals"""
        
        print("\n" + "="*60)
        print("🔮 TEST ORACLE SERVICE")
        print(f"Generating signals every {self.interval} seconds")
        print("Press Ctrl+C to stop")
        print("="*60)
        
        try:
            while True:
                # Generate and send signal
                signal = self.generate_signal()
                self.send_signal(signal)
                
                # Wait for next signal
                print(f"⏳ Waiting {self.interval} seconds until next signal...")
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print(f"\n🛑 Oracle stopped. Sent {self.signals_sent} signals total.")


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Oracle Service')
    parser.add_argument('--interval', type=int, default=30,
                        help='Seconds between signals (default: 30)')
    
    args = parser.parse_args()
    
    oracle = TestOracle(interval_seconds=args.interval)
    oracle.run()