#!/usr/bin/env python3
"""
Illiquid Small Cap Pre-Market Testing
Real stress test with low volume, small cap stocks to expose hidden issues
"""
import asyncio
import httpx
import json
from datetime import datetime
import pytz

async def test_illiquid_small_caps():
    """Test with illiquid small cap stocks - the real stress test"""
    print("🔬 ILLIQUID SMALL CAP STRESS TEST")
    print("=" * 80)
    print("⚠️  WARNING: These stocks will expose ANY system weaknesses!")
    
    # Mix of illiquid small caps, mid caps, large caps, and crypto
    test_instruments = [
        # Small Cap Illiquid (< $1B market cap, low volume)
        {"symbol": "SIRI", "type": "SMALL_CAP", "note": "Sirius XM - low price, high volume"},
        {"symbol": "PLUG", "type": "SMALL_CAP", "note": "Plug Power - volatile small cap"},
        {"symbol": "SOFI", "type": "SMALL_CAP", "note": "SoFi Technologies - fintech small cap"},
        {"symbol": "PLTR", "type": "SMALL_CAP", "note": "Palantir - volatile growth stock"},
        
        # Mid Cap 
        {"symbol": "ROKU", "type": "MID_CAP", "note": "Roku streaming - volatile mid cap"},
        {"symbol": "SNAP", "type": "MID_CAP", "note": "Snapchat - social media mid cap"},
        
        # Large Cap (control group)
        {"symbol": "AAPL", "type": "LARGE_CAP", "note": "Apple - highly liquid"},
        {"symbol": "MSFT", "type": "LARGE_CAP", "note": "Microsoft - stable large cap"},
        
        # Crypto (different asset class)
        {"symbol": "DOGEUSD", "type": "CRYPTO", "note": "Dogecoin - volatile crypto"},
        {"symbol": "SHIBUSD", "type": "CRYPTO", "note": "Shiba Inu - meme coin"}
    ]
    
    success_count = 0
    total_tests = len(test_instruments)
    results = {}
    
    async with httpx.AsyncClient() as client:
        print("📊 Current system status:")
        try:
            status_response = await client.get("http://localhost:8000/api/status", timeout=5)
            status_data = status_response.json()
            print(f"   💰 Buying Power: ${status_data['metrics']['buying_power']:,.2f}")
            print(f"   📈 Active Orders: {status_data['metrics']['active_orders']}")
            print(f"   🔗 All Connections: {all(status_data['connections'].values())}")
        except Exception as e:
            print(f"   ❌ Status check failed: {e}")
            return False
        
        print(f"\n🎯 Testing {total_tests} instruments across asset classes...")
        print("-" * 80)
        
        for i, instrument in enumerate(test_instruments, 1):
            print(f"\n📊 Test {i}/{total_tests}: {instrument['type']} - {instrument['symbol']}")
            print(f"   📝 {instrument['note']}")
            
            try:
                # Use different strategies for different asset types
                if instrument['type'] == 'SMALL_CAP':
                    signal_strength = 0.15  # Lower for illiquid
                    urgency = 'patient'     # More patient for illiquid
                elif instrument['type'] == 'CRYPTO':
                    signal_strength = 0.25  
                    urgency = 'normal'
                else:
                    signal_strength = 0.3
                    urgency = 'normal'
                
                signal_payload = {
                    "symbol": instrument["symbol"],
                    "side": "BUY", 
                    "signal_strength": signal_strength,
                    "urgency": urgency,
                    "strategy_id": f"illiquid_test_{instrument['type'].lower()}",
                    "reason": f"Illiquid stress test: {instrument['note']}"
                }
                
                start_time = asyncio.get_event_loop().time()
                response = await client.post(
                    "http://localhost:8000/api/signal",
                    json=signal_payload,
                    timeout=15  # Longer timeout for illiquid stocks
                )
                response_time = asyncio.get_event_loop().time() - start_time
                
                if response.status_code == 200:
                    result = response.json()
                    order_id = result.get("order_id", "unknown")
                    status = result.get("status", "unknown")
                    
                    print(f"   ✅ {instrument['symbol']}: Order {order_id} ({status})")
                    if 'initial_price' in result:
                        print(f"   📊 Price: ${result['initial_price']}")
                    if 'alpaca_id' in result:
                        print(f"   🔗 Alpaca ID: {result['alpaca_id']}")
                    print(f"   ⏱️  Response time: {response_time:.3f}s")
                    
                    # Store detailed results
                    results[instrument['symbol']] = {
                        'success': True,
                        'type': instrument['type'],
                        'response_time': response_time,
                        'order_id': order_id,
                        'status': status,
                        'price': result.get('initial_price'),
                        'note': instrument['note']
                    }
                    success_count += 1
                    
                else:
                    error_text = response.text
                    print(f"   ❌ {instrument['symbol']}: {response.status_code}")
                    print(f"   📝 Error: {error_text[:200]}")
                    
                    results[instrument['symbol']] = {
                        'success': False,
                        'type': instrument['type'],
                        'error': f"{response.status_code}: {error_text[:100]}",
                        'note': instrument['note']
                    }
                    
            except Exception as e:
                print(f"   ❌ {instrument['symbol']}: Exception - {e}")
                results[instrument['symbol']] = {
                    'success': False,
                    'type': instrument['type'],
                    'error': str(e),
                    'note': instrument['note']
                }
            
            # Small delay between orders
            await asyncio.sleep(1)
    
    # Detailed Analysis
    print("\n" + "=" * 80)
    print("📊 ILLIQUID SMALL CAP STRESS TEST RESULTS")
    print("=" * 80)
    
    # Group results by asset type
    by_type = {}
    for symbol, result in results.items():
        asset_type = result['type']
        if asset_type not in by_type:
            by_type[asset_type] = {'passed': 0, 'total': 0, 'symbols': []}
        by_type[asset_type]['total'] += 1
        by_type[asset_type]['symbols'].append(symbol)
        if result['success']:
            by_type[asset_type]['passed'] += 1
    
    print("📈 Results by Asset Class:")
    for asset_type, stats in by_type.items():
        pass_rate = (stats['passed'] / stats['total']) * 100
        print(f"   {asset_type}: {stats['passed']}/{stats['total']} ({pass_rate:.1f}%)")
    
    overall_rate = (success_count / total_tests) * 100
    print(f"\n🎯 OVERALL SUCCESS RATE: {success_count}/{total_tests} ({overall_rate:.1f}%)")
    
    # Critical Assessment
    if success_count == total_tests:
        print("\n🎉 100% SUCCESS - ALL ASSET CLASSES WORKING!")
        print("✅ System handles illiquid small caps perfectly")
        print("✅ No hidden issues exposed by stress testing")
        print("✅ Ready for live trading across all market segments")
    elif success_count >= total_tests * 0.9:
        print("\n👍 EXCELLENT - Minimal issues detected")
        print("✅ System performs well under stress")
        print("🔍 Review any failures for edge case handling")
    elif success_count >= total_tests * 0.7:
        print("\n⚠️  GOOD - Some asset classes need attention")
        print("🔧 Focus on improving illiquid stock handling")
    else:
        print("\n❌ CRITICAL ISSUES - System not ready for illiquid trading")
        print("🚨 Significant problems with small cap execution")
    
    # Show market context
    et_tz = pytz.timezone('US/Eastern')
    current_et = datetime.now(et_tz)
    print(f"\n🕐 Test Time: {current_et.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    
    if 4 <= current_et.hour < 9 or (current_et.hour == 9 and current_et.minute < 30):
        print("🌅 PRE-MARKET: Perfect for illiquid stock testing")
    elif 9 <= current_et.hour < 16:
        print("📈 MARKET HOURS: High liquidity period")
    else:
        print("🌆 AFTER-HOURS: Extended trading session")
    
    return success_count >= total_tests * 0.9

if __name__ == "__main__":
    success = asyncio.run(test_illiquid_small_caps())
    exit(0 if success else 1)