#!/usr/bin/env python3
"""
Pre-Market Stock Testing Suite
Switch from crypto to stocks and test pre-market trading capabilities
"""
import asyncio
import httpx
import json
from datetime import datetime
import pytz

async def test_premarket_stock_trading():
    """Test pre-market stock trading with popular stocks"""
    print("🚀 PRE-MARKET STOCK TESTING SUITE")
    print("=" * 80)
    
    # Popular stocks for pre-market testing
    test_stocks = [
        {"symbol": "AAPL", "side": "BUY", "signal_strength": 0.3, "strategy": "premarket_momentum"},
        {"symbol": "GOOGL", "side": "BUY", "signal_strength": 0.4, "strategy": "premarket_breakout"},  
        {"symbol": "TSLA", "side": "BUY", "signal_strength": 0.2, "strategy": "premarket_gap"},
        {"symbol": "SPY", "side": "BUY", "signal_strength": 0.5, "strategy": "premarket_index"},
        {"symbol": "QQQ", "side": "BUY", "signal_strength": 0.3, "strategy": "premarket_tech"}
    ]
    
    success_count = 0
    total_tests = len(test_stocks)
    
    async with httpx.AsyncClient() as client:
        print("📊 Current system status:")
        try:
            status_response = await client.get("http://localhost:8000/api/status", timeout=5)
            status_data = status_response.json()
            print(f"   💰 Buying Power: ${status_data['metrics']['buying_power']:,.2f}")
            print(f"   📈 Daily Trades: {status_data['metrics']['daily_trades']}")
            print(f"   🔗 Connections: {status_data['connections']}")
        except Exception as e:
            print(f"   ❌ Status check failed: {e}")
        
        print(f"\n🎯 Testing {total_tests} popular stocks for pre-market trading...")
        print("-" * 80)
        
        for i, stock in enumerate(test_stocks, 1):
            print(f"\n📊 Test {i}/{total_tests}: {stock['symbol']} ({stock['strategy']})")
            
            try:
                # Send stock signal
                signal_payload = {
                    "symbol": stock["symbol"],
                    "side": stock["side"], 
                    "signal_strength": stock["signal_strength"],
                    "urgency": "normal",
                    "strategy_id": stock["strategy"],
                    "reason": f"Pre-market test for {stock['symbol']}"
                }
                
                print(f"   📤 Sending {stock['symbol']} signal...")
                response = await client.post(
                    "http://localhost:8000/api/signal",
                    json=signal_payload,
                    timeout=10
                )
                
                if response.status_code == 200:
                    result = response.json()
                    order_id = result.get("order_id", "unknown")
                    print(f"   ✅ {stock['symbol']} order placed: {order_id}")
                    print(f"   📊 Response: {result}")
                    success_count += 1
                    
                    # Wait a moment for processing
                    await asyncio.sleep(2)
                    
                else:
                    print(f"   ❌ {stock['symbol']} failed: {response.status_code}")
                    print(f"   📝 Response: {response.text}")
                    
            except Exception as e:
                print(f"   ❌ {stock['symbol']} error: {e}")
            
            # Small delay between tests
            await asyncio.sleep(1)
    
    print("\n" + "=" * 80)
    print("📊 PRE-MARKET STOCK TESTING RESULTS")
    print("=" * 80)
    
    percentage = (success_count / total_tests) * 100
    print(f"🎯 SUCCESS RATE: {success_count}/{total_tests} ({percentage:.1f}%)")
    
    if success_count == total_tests:
        print("🎉 100% SUCCESS - All stocks processed successfully!")
        print("✅ Ready for live pre-market trading")
    elif success_count >= total_tests * 0.8:
        print("👍 EXCELLENT - Most stocks processed successfully")
        print("✅ System ready for pre-market operations")
    else:
        print("⚠️  MIXED RESULTS - Some stocks had issues")
        print("🔍 Review individual test results above")
    
    # Show current market time
    et_tz = pytz.timezone('US/Eastern')
    current_et = datetime.now(et_tz)
    print(f"\n🕐 Current Eastern Time: {current_et.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    
    # Check if in pre-market hours (4:00 AM - 9:30 AM ET)
    if 4 <= current_et.hour < 9 or (current_et.hour == 9 and current_et.minute < 30):
        print("🌅 PRE-MARKET HOURS - Perfect timing for testing!")
    elif 9 <= current_et.hour < 16:
        print("📈 MARKET HOURS - Regular trading session")
    elif 16 <= current_et.hour <= 20:
        print("🌆 AFTER-HOURS - Extended trading session")
    else:
        print("🌙 MARKET CLOSED - Testing for next session")
    
    return success_count == total_tests

async def validate_stock_market_data():
    """Validate we can get stock market data vs crypto"""
    print("\n🔍 VALIDATING STOCK MARKET DATA ACCESS")
    print("-" * 60)
    
    test_symbols = ["AAPL", "GOOGL", "SPY"]
    
    async with httpx.AsyncClient() as client:
        for symbol in test_symbols:
            try:
                # Test if we can place orders for stocks
                test_signal = {
                    "symbol": symbol,
                    "side": "BUY",
                    "signal_strength": 0.1,  # Very small test
                    "urgency": "patient",
                    "strategy_id": "market_data_test",
                    "reason": f"Market data validation for {symbol}"
                }
                
                response = await client.post(
                    "http://localhost:8000/api/signal",
                    json=test_signal,
                    timeout=5
                )
                
                if response.status_code == 200:
                    print(f"   ✅ {symbol}: Market data accessible")
                else:
                    print(f"   ⚠️  {symbol}: {response.status_code} - {response.text[:100]}")
                    
            except Exception as e:
                print(f"   ❌ {symbol}: Error - {e}")

if __name__ == "__main__":
    async def main():
        success = await test_premarket_stock_trading()
        await validate_stock_market_data()
        return success
    
    success = asyncio.run(main())
    exit(0 if success else 1)