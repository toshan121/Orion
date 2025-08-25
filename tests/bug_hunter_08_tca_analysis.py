#!/usr/bin/env python3
"""BUG HUNTER #8: TCA Analysis - Find transaction cost analysis bugs"""

import requests
import time
import os
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient

load_dotenv()
BASE_URL = "http://localhost:8000"

def test_tca_calculation_accuracy():
    """Test if TCA calculations are accurate"""
    bugs = []
    alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
    
    # Place a small order to generate TCA data
    signal = {
        "symbol": "DOGEUSD", "side": "BUY", "signal_strength": 0.5, "urgency": "normal",
        "strategy_id": f"tca_test_{time.time()}"
    }
    
    response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
    if response.status_code == 200:
        result = response.json()
        if 'alpaca_id' in result:
            # Wait for potential fill and TCA processing
            time.sleep(10)
            
            try:
                # Check if TCA endpoint exists
                tca_response = requests.get(f"{BASE_URL}/api/tca/analysis", timeout=10)
                if tca_response.status_code == 404:
                    bugs.append("TCA analysis endpoint missing")
                elif tca_response.status_code == 200:
                    tca_data = tca_response.json()
                    if not tca_data or len(tca_data) == 0:
                        bugs.append("No TCA analysis data available")
                
                # Cleanup
                alpaca.cancel_order_by_id(result['alpaca_id'])
            except Exception as e:
                bugs.append(f"TCA test exception: {e}")
    
    return bugs

def test_slippage_calculation():
    """Test slippage calculation accuracy"""
    bugs = []
    
    # Test slippage endpoint
    try:
        response = requests.get(f"{BASE_URL}/api/tca/slippage", timeout=10)
        if response.status_code == 404:
            bugs.append("Slippage endpoint missing")
        elif response.status_code == 200:
            data = response.json()
            if 'average_slippage' in data:
                slippage = data['average_slippage']
                if slippage > 1.0:  # More than 100% slippage seems wrong
                    bugs.append(f"Extreme slippage value: {slippage}")
    except Exception as e:
        bugs.append(f"Slippage test failed: {e}")
    
    return bugs

if __name__ == "__main__":
    print("🔍 TCA Analysis Bug Hunter")
    all_bugs = []
    all_bugs.extend(test_tca_calculation_accuracy())
    all_bugs.extend(test_slippage_calculation())
    
    for bug in all_bugs:
        print(f"🐛 {bug}")
    
    print(f"Bugs found: {len(all_bugs)}")
    exit(0 if len(all_bugs) == 0 else 1)