#!/usr/bin/env python3
"""
TRUTH DETECTOR - Shows what's REAL vs FAKE
No hiding, no lies - just the truth
"""

import requests
import pymongo
import redis
from datetime import datetime, timezone, timedelta
import time
import json
from alpaca.trading.client import TradingClient

def test_all_services():
    """Test every service and show REAL vs FAKE"""
    
    print("\n" + "="*80)
    print("TRUTH DETECTOR - REAL vs FAKE")
    print("="*80)
    
    results = {}
    
    # MongoDB
    try:
        client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/', serverSelectionTimeoutMS=2000)
        client.server_info()
        results['MongoDB'] = "✅ REAL - Connected"
    except:
        results['MongoDB'] = "❌ FAKE - Not connected"
    
    # Redis
    try:
        r = redis.Redis(host='localhost', port=6380, decode_responses=True, socket_connect_timeout=2)
        r.ping()
        results['Redis'] = "✅ REAL - Connected"
    except:
        results['Redis'] = "❌ FAKE - Not connected"
    
    # Trading Server
    try:
        resp = requests.get("http://localhost:8000/api/status", timeout=2)
        if resp.status_code == 200:
            results['Trading Server'] = "✅ REAL - Running"
        else:
            results['Trading Server'] = "⚠️  PARTIAL - Running but errors"
    except:
        results['Trading Server'] = "❌ FAKE - Not running"
    
    # Web App
    try:
        resp = requests.get("http://localhost:8080/api/status", timeout=2)
        if resp.status_code == 200 and resp.json().get('status') == 'healthy':
            results['Web App'] = "✅ REAL - Healthy"
        else:
            results['Web App'] = "⚠️  PARTIAL - Running but unhealthy"
    except:
        results['Web App'] = "❌ FAKE - Not running"
    
    # Alpaca API
    try:
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        alpaca = TradingClient(
            api_key=os.getenv('ALPACA_API_KEY'),
            secret_key=os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        account = alpaca.get_account()
        results['Alpaca API'] = f"✅ REAL - Connected (${account.buying_power})"
    except Exception as e:
        if "403" in str(e) or "forbidden" in str(e).lower():
            results['Alpaca API'] = "❌ FAKE - Invalid credentials (403 Forbidden)"
        else:
            results['Alpaca API'] = f"❌ FAKE - Error: {str(e)[:50]}"
    
    # Order Lifecycle
    print("\nTesting Order Lifecycle...")
    lifecycle_works = False
    if 'MongoDB' in results and results['MongoDB'].startswith("✅"):
        db = client['orion']
        
        # Create test order
        try:
            signal = {
                "symbol": "TEST",
                "side": "BUY",
                "signal_strength": 0.5,
                "urgency": "normal",
                "strategy_id": "truth_test",
                "reason": "Testing lifecycle"
            }
            
            resp = requests.post("http://localhost:8000/api/signal", json=signal, timeout=5)
            if resp.status_code == 200:
                order_id = resp.json().get('order_id')
                time.sleep(1)
                
                # Check what happened
                order = db.orders.find_one({'order_id': order_id})
                risk = db.risk_checks.find_one({'order_id': order_id})
                
                if order and risk:
                    # Check if it fills automatically
                    time.sleep(35)  # Wait for monitor cycle
                    order = db.orders.find_one({'order_id': order_id})
                    
                    if order['status'] == 'FILLED':
                        tca = db.tca_analysis.find_one({'order_id': order_id})
                        alert = db.alerts.find_one({'order_id': order_id})
                        
                        if tca and alert:
                            results['Order Lifecycle'] = "✅ REAL - Complete (Order→Risk→Fill→TCA→Alert)"
                            lifecycle_works = True
                        else:
                            results['Order Lifecycle'] = "⚠️  PARTIAL - Fills but no TCA/Alerts"
                    else:
                        results['Order Lifecycle'] = "❌ FAKE - Orders never fill (timeout after 120s)"
                else:
                    results['Order Lifecycle'] = "❌ FAKE - Orders not created properly"
            else:
                results['Order Lifecycle'] = "❌ FAKE - Can't create orders"
        except Exception as e:
            results['Order Lifecycle'] = f"❌ FAKE - Error: {str(e)[:50]}"
    else:
        results['Order Lifecycle'] = "❌ FAKE - MongoDB not connected"
    
    # Check for simulated fills
    if 'MongoDB' in results and results['MongoDB'].startswith("✅"):
        simulated = db.orders.count_documents({'simulated': True})
        real_fills = db.orders.count_documents({'status': 'FILLED', 'simulated': {'$ne': True}})
        
        if simulated > 0 and real_fills == 0:
            results['Order Fills'] = f"⚠️  SIMULATED - {simulated} simulated fills, 0 real"
        elif real_fills > 0:
            results['Order Fills'] = f"✅ REAL - {real_fills} real fills"
        else:
            results['Order Fills'] = "❌ FAKE - No fills at all"
    
    # Print results
    print("\n" + "="*80)
    print("SERVICE STATUS:")
    print("="*80)
    
    for service, status in results.items():
        print(f"{service:20} {status}")
    
    # Count real vs fake
    real_count = sum(1 for v in results.values() if v.startswith("✅"))
    fake_count = sum(1 for v in results.values() if v.startswith("❌"))
    partial_count = sum(1 for v in results.values() if v.startswith("⚠️"))
    
    print("\n" + "="*80)
    print("SUMMARY:")
    print(f"  ✅ REAL: {real_count}")
    print(f"  ⚠️  PARTIAL: {partial_count}")
    print(f"  ❌ FAKE: {fake_count}")
    
    if fake_count > 0:
        print("\nFAKE SERVICES NEED FIXING:")
        for service, status in results.items():
            if status.startswith("❌"):
                print(f"  - {service}: {status[7:]}")  # Remove "❌ FAKE - "
    
    print("="*80)
    
    # Return detailed results
    return {
        'results': results,
        'real': real_count,
        'fake': fake_count,
        'partial': partial_count,
        'alpaca_working': results.get('Alpaca API', '').startswith("✅"),
        'lifecycle_working': lifecycle_works
    }

if __name__ == "__main__":
    results = test_all_services()
    
    # Save results
    with open('truth_report.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\nReport saved to truth_report.json")
    
    # Exit code based on fakes
    exit(0 if results['fake'] == 0 else 1)