#!/usr/bin/env python3
"""
Premarket Small-Cap Stock Testing
Test trading system with small-cap stocks during premarket hours
"""

import requests
import time
import json
from datetime import datetime

# Small-cap stocks for premarket testing
small_caps = [
    {'symbol': 'PLTR', 'name': 'Palantir Technologies'},
    {'symbol': 'SOFI', 'name': 'SoFi Technologies'}, 
    {'symbol': 'RIVN', 'name': 'Rivian Automotive'},
    {'symbol': 'LCID', 'name': 'Lucid Group'},
    {'symbol': 'BYND', 'name': 'Beyond Meat'},
    {'symbol': 'WISH', 'name': 'ContextLogic'},
    {'symbol': 'CLOV', 'name': 'Clover Health'},
    {'symbol': 'BBBY', 'name': 'Bed Bath & Beyond'}
]

def test_premarket_stocks():
    print('🏛️ PREMARKET SMALL-CAP STOCK TESTING')
    print('=' * 60)
    print(f'🕐 Test Time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    print('📊 Testing paper trading with small position sizes')
    print()
    
    results = []
    
    for i, stock in enumerate(small_caps):
        symbol = stock['symbol']
        name = stock['name']
        
        print(f'🔍 Testing {symbol} ({name})')
        
        start = time.time()
        try:
            response = requests.post('http://localhost:8000/api/signal', 
                json={
                    'symbol': symbol,
                    'side': 'BUY',
                    'signal_strength': 0.3,  # Medium confidence
                    'strategy_id': f'premarket_smallcap_test_{i}',
                    'urgency': 'normal',
                    'quantity': 10,  # Small position for testing
                    'order_type_hint': 'LIMIT',  # Use limit orders for premarket
                    'metadata': {
                        'test_type': 'premarket_smallcap',
                        'company_name': name
                    }
                },
                timeout=15
            )
            duration = time.time() - start
            
            if response.status_code == 200:
                result = response.json()
                print(f'   ✅ SUCCESS in {duration:.2f}s')
                print(f'   📋 Order ID: {result.get("order_id", "N/A")}')
                print(f'   🔢 Alpaca ID: {result.get("alpaca_id", "N/A")}')
                print(f'   📈 Initial Price: ${result.get("initial_price", "N/A")}')
                print(f'   🚦 Status: {result.get("status", "N/A")}')
                
                results.append({
                    'symbol': symbol,
                    'status': 'SUCCESS',
                    'duration': duration,
                    'order_id': result.get("order_id"),
                    'price': result.get("initial_price")
                })
            else:
                error_text = response.text[:200] if response.text else 'No error message'
                print(f'   ❌ ERROR {response.status_code}: {error_text}')
                
                results.append({
                    'symbol': symbol,
                    'status': f'ERROR_{response.status_code}',
                    'duration': duration,
                    'error': error_text
                })
                
        except requests.exceptions.Timeout:
            duration = time.time() - start
            print(f'   ⏰ TIMEOUT after {duration:.2f}s')
            results.append({
                'symbol': symbol,
                'status': 'TIMEOUT',
                'duration': duration
            })
        except Exception as e:
            duration = time.time() - start
            print(f'   💥 EXCEPTION: {e}')
            results.append({
                'symbol': symbol,
                'status': 'EXCEPTION',
                'duration': duration,
                'error': str(e)
            })
        
        print()
        # Brief pause between orders to avoid overwhelming system
        time.sleep(2)
    
    # Summary
    print('📊 PREMARKET TESTING SUMMARY')
    print('=' * 60)
    
    successful = [r for r in results if r['status'] == 'SUCCESS']
    errors = [r for r in results if r['status'].startswith('ERROR')]
    timeouts = [r for r in results if r['status'] == 'TIMEOUT']
    exceptions = [r for r in results if r['status'] == 'EXCEPTION']
    
    print(f'✅ Successful Orders: {len(successful)}/{len(results)}')
    print(f'❌ Errors: {len(errors)}')
    print(f'⏰ Timeouts: {len(timeouts)}')
    print(f'💥 Exceptions: {len(exceptions)}')
    
    if successful:
        avg_duration = sum(r['duration'] for r in successful) / len(successful)
        print(f'⚡ Average Response Time: {avg_duration:.2f}s')
        
        print('\n🎯 Successful Orders:')
        for r in successful:
            price_str = f"${r['price']}" if r.get('price') else 'N/A'
            print(f'   {r["symbol"]}: {r["order_id"][:20]}... @ {price_str}')
    
    if errors:
        print('\n🚨 Errors Encountered:')
        for r in errors:
            print(f'   {r["symbol"]}: {r["status"]} - {r.get("error", "")[:100]}')
    
    print('\n🏁 Premarket small-cap testing complete!')
    return results

if __name__ == '__main__':
    results = test_premarket_stocks()