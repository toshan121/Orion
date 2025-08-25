#!/usr/bin/env python3
"""
COMPLETE TRADING LIFECYCLE TEST
Tests the entire trading system end-to-end
"""

import requests
import json
import time
import random
from datetime import datetime

def main():
    print('='*70)
    print('COMPLETE TRADING LIFECYCLE TEST')
    print('='*70)
    print()

    # Test stocks
    stocks = ['SPY', 'AAPL', 'MSFT', 'NVDA', 'TSLA', 'META']
    urgencies = ['urgent', 'normal', 'patient']
    sides = ['BUY', 'SELL']

    results = []
    order_ids = []

    print('PHASE 1: SIGNAL GENERATION & ORDER CREATION')
    print('-'*50)

    for i in range(10):
        stock = random.choice(stocks)
        urgency = random.choice(urgencies)
        side = random.choice(sides)
        strength = round(random.uniform(0.5, 0.95), 2)
        
        signal = {
            'symbol': stock,
            'side': side,
            'signal_strength': strength,
            'urgency': urgency,
            'strategy_id': f'test_strategy_{i}',
            'reason': f'Test signal {i} - {urgency} {side}'
        }
        
        print(f'Signal {i+1}: {stock:5} {side:4} ({urgency:8}) strength={strength}')
        
        try:
            response = requests.post('http://localhost:8000/api/signal', json=signal)
            result = response.json()
            
            if result.get('status') == 'WORKING':
                algo = result.get('algorithm', 'Unknown')
                order_id = result.get('order_id')
                alpaca_id = result.get('alpaca_id')
                price = result.get('initial_price', 0)
                
                print(f'  ✅ Order created: {order_id[:20]}...')
                print(f'     Algorithm: {algo}')
                print(f'     Price: ${price:.2f}')
                
                order_ids.append(order_id)
                results.append({
                    'order_id': order_id,
                    'symbol': stock,
                    'side': side,
                    'urgency': urgency,
                    'algorithm': algo,
                    'price': price
                })
            else:
                print(f'  ❌ Failed: {result.get("error", result.get("status"))}')
        except Exception as e:
            print(f'  ❌ Error: {str(e)[:50]}')
        
        time.sleep(0.5)

    print()
    print('PHASE 2: ORDER STATUS CHECK')
    print('-'*50)

    time.sleep(3)  # Wait for orders to fill

    for order_id in order_ids[:5]:  # Check first 5 orders
        try:
            response = requests.get(f'http://localhost:8000/api/order/{order_id}')
            if response.status_code == 200:
                status = response.json()
                print(f'{order_id[:20]}... Status: {status.get("status", "Unknown")}')
                if status.get('filled_qty'):
                    print(f'  Filled: {status["filled_qty"]} @ ${status.get("avg_price", 0):.2f}')
        except Exception as e:
            print(f'{order_id[:20]}... Error: {str(e)[:30]}')

    print()
    print('PHASE 3: CANCEL REMAINING ORDERS')
    print('-'*50)

    cancelled = 0
    for order_id in order_ids[-3:]:  # Try to cancel last 3 orders
        try:
            response = requests.post(f'http://localhost:8000/api/order/{order_id}/cancel')
            if response.status_code == 200:
                print(f'✅ Cancelled: {order_id[:20]}...')
                cancelled += 1
            else:
                print(f'❌ Could not cancel: {order_id[:20]}...')
        except Exception as e:
            print(f'❌ Error cancelling: {str(e)[:30]}')

    print()
    print('PHASE 4: MARKET DATA CHECK')
    print('-'*50)

    for symbol in ['SPY', 'AAPL', 'TSLA']:
        try:
            response = requests.get(f'http://localhost:8000/api/market/{symbol}')
            if response.status_code == 200:
                market = response.json()
                print(f'{symbol}: Bid ${market["bid"]:.2f} Ask ${market["ask"]:.2f} Spread ${market["spread"]:.2f}')
        except Exception as e:
            print(f'{symbol}: Error - {str(e)[:30]}')

    print()
    print('='*70)
    print('LIFECYCLE TEST SUMMARY')
    print('='*70)
    print(f'Orders Created: {len(order_ids)}')
    print(f'Orders Cancelled: {cancelled}')
    print()
    print('Algorithm Distribution:')
    algos = {}
    for r in results:
        algo = r['algorithm']
        algos[algo] = algos.get(algo, 0) + 1

    for algo, count in algos.items():
        print(f'  {algo:20}: {count} orders')

    print()
    print('✅ Full lifecycle test complete!')
    print('='*70)

if __name__ == "__main__":
    main()