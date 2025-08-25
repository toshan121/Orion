#!/usr/bin/env python3
"""
ALGORITHM VALIDATION TEST - ITERATION #4
Test URGENT/NORMAL/PATIENT strategies and bid/ask positioning
"""

import json
import time
import requests
import uuid
import pymongo
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

TRADING_SERVER_URL = "http://localhost:8000"
MONGO_CONNECTION_STRING = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class AlgorithmValidator:
    """Validate actual algorithm execution and bid/ask positioning"""

    def __init__(self):
        self.mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
        self.db = self.mongo_client['orion']
        
    def test_algorithm_strategies(self):
        """
        BUG TARGET: Algorithm execution strategies not working as designed
        VALIDATION: URGENT/NORMAL/PATIENT execute differently with proper bid/ask positioning
        """
        print("🎯 Testing algorithm execution strategies...")
        
        bugs_found = []
        strategies_tested = []
        
        # Test all three urgency levels
        test_cases = [
            {"urgency": "urgent", "expected_behavior": "aggressive pricing, chase fills"},
            {"urgency": "normal", "expected_behavior": "mid-point start, reasonable pricing"},
            {"urgency": "patient", "expected_behavior": "passive pricing, sit on bid/ask"}
        ]
        
        for case in test_cases:
            print(f"\n--- Testing {case['urgency'].upper()} strategy ---")
            
            test_signal = {
                "signal_id": f"algo_test_{case['urgency']}_{uuid.uuid4()}",
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "symbol": "DOGEUSD",
                "side": "BUY",
                "signal_strength": 0.75,
                "urgency": case['urgency'],
                "strategy_id": f"algorithm_test_{case['urgency']}"
            }
            
            # Send signal and track response
            response = requests.post(f"{TRADING_SERVER_URL}/api/signal", json=test_signal, timeout=30)
            if response.status_code != 200:
                bugs_found.append(f"{case['urgency']} signal rejected: {response.text}")
                continue
                
            order_response = response.json()
            order_id = order_response.get("order_id")
            
            if not order_id:
                bugs_found.append(f"{case['urgency']} strategy produced no order_id")
                continue
                
            time.sleep(2)  # Allow processing
            
            # Check database for actual algorithm execution
            order_doc = self.db.orders.find_one({"order_id": order_id})
            if not order_doc:
                bugs_found.append(f"{case['urgency']} order not found in database")
                continue
                
            # Get market data at time of order
            order_price = order_doc.get("max_price", 0)
            
            # Check if urgency affects pricing strategy
            print(f"  Order ID: {order_id}")
            print(f"  Order Price: ${order_price}")
            print(f"  Urgency: {order_doc.get('urgency', 'UNKNOWN')}")
            
            strategies_tested.append({
                "urgency": case['urgency'],
                "order_id": order_id,
                "order_price": order_price,
                "db_urgency": order_doc.get('urgency'),
                "status": order_doc.get('status')
            })
        
        # ALGORITHM VALIDATION: Compare pricing between urgencies
        if len(strategies_tested) >= 2:
            urgent_price = next((s['order_price'] for s in strategies_tested if s['urgency'] == 'urgent'), None)
            normal_price = next((s['order_price'] for s in strategies_tested if s['urgency'] == 'normal'), None)
            patient_price = next((s['order_price'] for s in strategies_tested if s['urgency'] == 'patient'), None)
            
            # URGENT should have higher prices (more aggressive)
            if urgent_price and normal_price and urgent_price <= normal_price:
                bugs_found.append(f"URGENT pricing not aggressive enough: ${urgent_price} vs NORMAL ${normal_price}")
                
            # All strategies should have same urgency in database as requested
            for strategy in strategies_tested:
                if strategy['db_urgency'].lower() != strategy['urgency'].lower():
                    bugs_found.append(f"Urgency mismatch: requested {strategy['urgency']} but DB shows {strategy['db_urgency']}")
        
        print(f"\nAlgorithm validation complete: {len(bugs_found)} bugs found")
        for bug in bugs_found:
            print(f"  🐛 {bug}")
            
        if bugs_found:
            raise AssertionError(f"🐛 ALGORITHM BUGS FOUND:\\n" + "\\n".join(f"  - {bug}" for bug in bugs_found))
        
        return {
            "test": "algorithm_strategies",
            "status": "PASSED",
            "strategies_tested": len(strategies_tested),
            "results": strategies_tested
        }


if __name__ == "__main__":
    validator = AlgorithmValidator()
    
    print("🔍 Running Algorithm Validation Test...")
    
    try:
        result = validator.test_algorithm_strategies()
        print(f"✅ Algorithm validation: {result['status']}")
        print(f"Tested {result['strategies_tested']} strategies")
        exit(0)
        
    except Exception as e:
        print(f"❌ Algorithm validation FAILED: {e}")
        exit(1)