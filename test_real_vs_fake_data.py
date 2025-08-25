#!/usr/bin/env python3
"""
TEST: Real vs Fake Data Validation
Exposes the synthetic spread problem and validates real Alpaca data
"""

import requests
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
load_dotenv()

def test_real_vs_fake_data():
    print("🔍 TESTING REAL VS FAKE DATA PROBLEM")
    print("="*60)
    
    # Step 1: Get REAL Alpaca data directly
    print("1. Getting REAL Alpaca bid/ask quotes...")
    
    try:
        from alpaca.data import CryptoHistoricalDataClient
        from alpaca.data.requests import CryptoLatestQuoteRequest
        
        crypto_client = CryptoHistoricalDataClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY')
        )
        
        request = CryptoLatestQuoteRequest(symbol_or_symbols='DOGE/USD')
        quote = crypto_client.get_crypto_latest_quote(request)
        
        doge_quote = quote['DOGE/USD']
        real_bid = float(doge_quote.bid_price)
        real_ask = float(doge_quote.ask_price)
        real_spread = real_ask - real_bid
        real_spread_bps = (real_spread / ((real_bid + real_ask) / 2)) * 10000
        
        print(f"   REAL BID: ${real_bid:.8f}")
        print(f"   REAL ASK: ${real_ask:.8f}")
        print(f"   REAL SPREAD: ${real_spread:.8f} ({real_spread_bps:.1f}bps)")
        
    except Exception as e:
        print(f"   ❌ Failed to get real Alpaca data: {e}")
        return False
    
    # Step 2: Get what our system returns
    print("\n2. Getting what our system returns...")
    
    try:
        response = requests.get("http://localhost:8000/api/market/DOGEUSD", timeout=10)
        if response.status_code == 200:
            system_data = response.json()
            system_bid = system_data['bid']
            system_ask = system_data['ask']
            system_spread = system_ask - system_bid
            system_spread_bps = (system_spread / ((system_bid + system_ask) / 2)) * 10000
            
            print(f"   SYSTEM BID: ${system_bid:.8f}")
            print(f"   SYSTEM ASK: ${system_ask:.8f}")
            print(f"   SYSTEM SPREAD: ${system_spread:.8f} ({system_spread_bps:.1f}bps)")
        else:
            print(f"   ❌ System API error: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ System API failed: {e}")
        return False
    
    # Step 3: Compare and validate
    print("\n3. VALIDATION:")
    
    bid_diff = abs(real_bid - system_bid)
    ask_diff = abs(real_ask - system_ask)
    spread_diff = abs(real_spread_bps - system_spread_bps)
    
    print(f"   BID difference: ${bid_diff:.8f}")
    print(f"   ASK difference: ${ask_diff:.8f}")
    print(f"   Spread difference: {spread_diff:.1f}bps")
    
    # Test failures that expose the problem
    failures = []
    
    if system_spread_bps == 10.0:
        failures.append("SYNTHETIC SPREAD DETECTED: System always returns 10.0bps - this is fake!")
    
    if bid_diff > 0.001 or ask_diff > 0.001:
        failures.append(f"BID/ASK MISMATCH: System data differs significantly from real Alpaca quotes")
    
    if spread_diff > 5.0:
        failures.append(f"SPREAD MISMATCH: {spread_diff:.1f}bps difference indicates synthetic data")
    
    # Step 4: Results
    print(f"\n4. TEST RESULTS:")
    
    if failures:
        print("❌ FAKE DATA DETECTED:")
        for failure in failures:
            print(f"   • {failure}")
        print(f"\n❌ SYSTEM IS USING SYNTHETIC/FAKE MARKET DATA")
        print(f"   Real algorithms cannot work with fake bid/ask spreads!")
        return False
    else:
        print("✅ System is using REAL market data")
        return True

if __name__ == "__main__":
    success = test_real_vs_fake_data()
    exit(0 if success else 1)