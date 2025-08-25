#!/usr/bin/env python3
"""
TARGETED BUG TESTS - Focus on specific issues found from metrics analysis
"""

import asyncio
import aiohttp
import time
import json
from datetime import datetime, timezone

BASE_URL = "http://localhost:8000"

async def test_market_data_errors():
    """Test symbols that cause market data failures"""
    
    print("🔍" + "=" * 60)
    print("🔍 TESTING MARKET DATA ERROR PATTERNS")
    print("=" * 60)
    
    # Test symbols that showed market data errors
    problem_symbols = [
        ("ADAUSD", "ADA market data KeyError"),
        ("SHIBUSD", "SHIB zero price calculation"),
        ("ETHUSD", "ETH potential data issues"),
        ("SOLUSD", "SOL market data validation")
    ]
    
    async with aiohttp.ClientSession() as session:
        for symbol, description in problem_symbols:
            print(f"\n🧪 Testing {symbol} - {description}")
            
            # Test market data endpoint directly
            try:
                async with session.get(f"{BASE_URL}/api/market/{symbol}", timeout=5) as response:
                    if response.status == 200:
                        data = await response.json()
                        print(f"   ✅ Market data: BID=${data.get('bid', 0):.6f}, ASK=${data.get('ask', 0):.6f}")
                        
                        # Check for suspicious values
                        bid = data.get('bid', 0)
                        ask = data.get('ask', 0)
                        
                        if bid <= 0 or ask <= 0:
                            print(f"   🚨 ZERO PRICE BUG: BID=${bid}, ASK=${ask}")
                        if abs(ask - bid) / ((ask + bid) / 2) > 0.1:  # >10% spread
                            print(f"   ⚠️  WIDE SPREAD: {abs(ask-bid)/((ask+bid)/2)*100:.1f}%")
                    else:
                        print(f"   ❌ Market data failed: HTTP {response.status}")
                        text = await response.text()
                        print(f"      Error: {text[:100]}")
                        
            except Exception as e:
                print(f"   💥 Market data exception: {e}")
            
            await asyncio.sleep(1)

async def test_position_sizing_edge_cases():
    """Test position sizing calculations that showed anomalies"""
    
    print(f"\n📊" + "=" * 60)
    print("📊 TESTING POSITION SIZING ANOMALIES")
    print("=" * 60)
    
    # Test cases that showed suspicious position sizing
    edge_cases = [
        {"symbol": "SHIBUSD", "strength": 0.8, "expected_issue": "Zero price causing massive quantity"},
        {"symbol": "DOGEUSD", "strength": 0.0001, "expected_issue": "Near-zero signal strength"},
        {"symbol": "DOGEUSD", "strength": 0.9999, "expected_issue": "Near-maximum signal strength"},
    ]
    
    async with aiohttp.ClientSession() as session:
        for i, case in enumerate(edge_cases):
            print(f"\n🧪 Position Sizing Test {i+1}: {case['expected_issue']}")
            
            signal = {
                "signal_id": f"pos_test_{i:03d}",
                "strategy_id": "PositionSizeTest",
                "symbol": case["symbol"],
                "side": "BUY",
                "signal_strength": case["strength"],
                "urgency": "normal"
            }
            
            try:
                async with session.post(f"{BASE_URL}/api/signal", json=signal, timeout=10) as response:
                    text = await response.text()
                    print(f"   Status: {response.status}")
                    
                    if response.status == 200:
                        data = json.loads(text)
                        print(f"   Order ID: {data.get('order_id', 'N/A')}")
                        initial_price = data.get('initial_price', 0)
                        print(f"   Initial Price: ${initial_price:.6f}")
                        
                        # Check for suspicious price values
                        if initial_price == 0:
                            print("   🚨 ZERO INITIAL PRICE BUG!")
                        elif initial_price < 0:
                            print("   🚨 NEGATIVE PRICE BUG!")
                        elif initial_price > 1000000:  # >$1M price
                            print("   🚨 EXTREME PRICE BUG!")
                    else:
                        print(f"   Response: {text}")
                        
            except Exception as e:
                print(f"   💥 Exception: {e}")
            
            await asyncio.sleep(2)

async def test_data_freshness_validation():
    """Test for data freshness anomalies like negative timestamps"""
    
    print(f"\n⏰" + "=" * 60)
    print("⏰ TESTING DATA FRESHNESS VALIDATION") 
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        # Test multiple symbols to check data freshness patterns
        symbols_to_test = ["DOGEUSD", "ETHUSD", "SOLUSD"]
        
        for symbol in symbols_to_test:
            print(f"\n🧪 Testing data freshness for {symbol}")
            
            try:
                # Get market data and check timestamps
                async with session.get(f"{BASE_URL}/api/market/{symbol}", timeout=5) as response:
                    if response.status == 200:
                        data = await response.json()
                        timestamp_str = data.get('timestamp', '')
                        age_seconds = data.get('age_seconds', -1)
                        
                        print(f"   Timestamp: {timestamp_str}")
                        print(f"   Age: {age_seconds}s")
                        
                        # Check for suspicious values
                        if age_seconds < 0:
                            print("   🚨 NEGATIVE AGE BUG!")
                        elif age_seconds > 300:  # >5 minutes old
                            print("   ⚠️  STALE DATA WARNING!")
                        
                        # Try to parse timestamp
                        try:
                            ts = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                            now = datetime.now(timezone.utc)
                            actual_age = (now - ts).total_seconds()
                            
                            if abs(actual_age - age_seconds) > 5:  # >5 second difference
                                print(f"   🚨 AGE CALCULATION BUG: Reported {age_seconds}s, actual {actual_age:.1f}s")
                                
                        except Exception:
                            print("   ⚠️  Invalid timestamp format")
                    else:
                        print(f"   ❌ Failed to get market data: {response.status}")
                        
            except Exception as e:
                print(f"   💥 Exception: {e}")
                
            await asyncio.sleep(1)

async def test_order_lifecycle_completeness():
    """Test if trade lifecycle metrics are printed for all order outcomes"""
    
    print(f"\n📋" + "=" * 60)
    print("📋 TESTING TRADE LIFECYCLE METRICS COMPLETENESS")
    print("=" * 60)
    
    # Test different order scenarios to ensure metrics are always printed
    test_scenarios = [
        {"desc": "Normal successful order", "symbol": "DOGEUSD", "strength": 0.6, "urgency": "normal"},
        {"desc": "Rejected order (blocked symbol)", "symbol": "BTCUSD", "strength": 0.5, "urgency": "normal"},
        {"desc": "Error order (bad market data)", "symbol": "ADAUSD", "strength": 0.7, "urgency": "urgent"},
    ]
    
    async with aiohttp.ClientSession() as session:
        for i, scenario in enumerate(test_scenarios):
            print(f"\n🧪 Lifecycle Test {i+1}: {scenario['desc']}")
            
            signal = {
                "signal_id": f"lifecycle_{i:03d}",
                "strategy_id": "LifecycleTest",
                "symbol": scenario["symbol"],
                "side": "BUY",
                "signal_strength": scenario["strength"],
                "urgency": scenario["urgency"]
            }
            
            start_time = time.time()
            
            try:
                async with session.post(f"{BASE_URL}/api/signal", json=signal, timeout=10) as response:
                    end_time = time.time()
                    text = await response.text()
                    
                    print(f"   Status: {response.status}")
                    print(f"   Processing time: {end_time - start_time:.3f}s")
                    
                    if response.status == 200:
                        data = json.loads(text)
                        order_id = data.get('order_id')
                        status = data.get('status')
                        print(f"   Order: {order_id}, Status: {status}")
                        
                        # Note: Check server logs for trade lifecycle metrics print
                        print("   💡 Check server logs for '📊 TRADE LIFECYCLE METRICS' print")
                        
                    else:
                        print(f"   Error response: {text}")
                        
            except Exception as e:
                print(f"   💥 Exception: {e}")
                
            await asyncio.sleep(3)  # Wait for potential metrics prints

async def main():
    """Run all targeted bug tests"""
    
    print(f"🕐 Targeted Bug Testing Started: {datetime.now(timezone.utc).isoformat()}")
    
    # Run each test category
    await test_market_data_errors()
    await test_position_sizing_edge_cases() 
    await test_data_freshness_validation()
    await test_order_lifecycle_completeness()
    
    print("\n" + "=" * 80)
    print("📋 TARGETED BUG TESTING COMPLETE")
    print("=" * 80)
    print("💡 KEY FINDINGS TO CHECK IN SERVER LOGS:")
    print("   • Look for '📊 TRADE LIFECYCLE METRICS' prints")
    print("   • Check for zero/negative prices in position sizing")
    print("   • Verify data freshness calculations")
    print("   • Monitor order cancellation patterns")
    print("   • Watch for market data KeyError exceptions")
    print(f"\n🕐 Testing Completed: {datetime.now(timezone.utc).isoformat()}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Targeted bug testing interrupted")
    except Exception as e:
        print(f"❌ Testing failed: {e}")
        import traceback
        traceback.print_exc()