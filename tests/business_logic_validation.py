#!/usr/bin/env python3
"""
BUSINESS LOGIC VALIDATION TESTS - ITERATION #2
Mathematical consistency, risk calculations, and trading rule validation.
Manual inspection of business logic to catch calculation errors.
"""

import json
import time
import requests
import uuid
import pymongo
import os
from datetime import datetime, timezone
from typing import Dict, Any
from dotenv import load_dotenv

load_dotenv()

# Test configuration
TRADING_SERVER_URL = "http://localhost:8000"
MONGO_CONNECTION_STRING = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

class BusinessLogicValidator:
    """Mathematical and business logic validation"""

    def __init__(self):
        self.mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
        self.db = self.mongo_client['orion']
        
    def log_with_context(self, message: str, context: Dict[str, Any] = None):
        """Enhanced logging with full context for debugging"""
        timestamp = datetime.now(timezone.utc).isoformat()
        context_str = f", Context: {json.dumps(context, default=str)}" if context else ""
        print(f"[{timestamp}] {message}{context_str}")

    def test_mathematical_consistency(self):
        """
        BUG TARGET: Mathematical calculation errors in position sizing
        VALIDATION: Position Value = Quantity × Price (within 1% tolerance)
        """
        self.log_with_context("🔍 Testing mathematical consistency...")
        
        # Test with different signal strengths to verify scaling
        test_cases = [
            {"signal_strength": 0.25, "expected_risk_range": (6, 7)},   # 62.5% of £10 = £6.25
            {"signal_strength": 0.50, "expected_risk_range": (7, 8)},   # 75% of £10 = £7.50
            {"signal_strength": 0.75, "expected_risk_range": (8, 9)},   # 87.5% of £10 = £8.75
            {"signal_strength": 1.00, "expected_risk_range": (9, 11)}, # 100% of £10 = £10.00
        ]
        
        bugs_found = []
        results = []
        
        for test_case in test_cases:
            # Send test signal
            test_signal = {
                "signal_id": f"math_test_{uuid.uuid4()}",
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "symbol": "DOGEUSD",
                "side": "BUY", 
                "signal_strength": test_case["signal_strength"],
                "urgency": "normal",
                "strategy_id": "business_logic_test"
            }
            
            response = requests.post(f"{TRADING_SERVER_URL}/api/signal", json=test_signal, timeout=30)
            if response.status_code != 200:
                bugs_found.append(f"Signal rejected: {response.text}")
                continue
                
            order_response = response.json()
            if "order_id" not in order_response:
                bugs_found.append(f"No order_id returned for strength {test_case['signal_strength']}")
                continue
                
            order_id = order_response["order_id"]
            signal_id = test_signal["signal_id"]
            
            # Wait for processing
            time.sleep(2)
            
            # Fetch all data
            signal_doc = self.db.signals.find_one({"signal_id": signal_id})
            order_doc = self.db.orders.find_one({"order_id": order_id})
            position_doc = self.db.position_sizing.find_one({"signal_id": signal_id})
            
            if not all([signal_doc, order_doc, position_doc]):
                bugs_found.append(f"Missing data for strength {test_case['signal_strength']}")
                continue
            
            # MATHEMATICAL VALIDATION 1: Position Value ≈ Quantity × Price (allowing for spread differences)
            quantity = order_doc.get("quantity", 0)
            order_price = order_doc.get("max_price", 0)
            stored_position_value = position_doc.get("position_value_gbp", 0)
            market_price = position_doc.get("market_price", 0)
            
            # Position value should be close to quantity * market_price (used for position sizing)
            expected_position_value = quantity * market_price
            if abs(expected_position_value - stored_position_value) > (stored_position_value * 0.02):  # 2% tolerance
                bugs_found.append(
                    f"Position value calculation error (strength {test_case['signal_strength']}): "
                    f"expected={expected_position_value:.4f} vs stored={stored_position_value:.4f}"
                )
            
            # MATHEMATICAL VALIDATION 2: Max Loss = 15% of Position Value (gap risk model)
            expected_max_loss = stored_position_value * 0.15
            actual_max_loss = position_doc.get("max_loss_gbp", 0)
            
            if abs(expected_max_loss - actual_max_loss) > (expected_max_loss * 0.02):  # 2% tolerance
                bugs_found.append(
                    f"Max loss calculation error (strength {test_case['signal_strength']}): "
                    f"expected={expected_max_loss:.4f} vs actual={actual_max_loss:.4f}"
                )
            
            # MATHEMATICAL VALIDATION 3: Risk Amount Scaling with Signal Strength
            expected_min, expected_max = test_case["expected_risk_range"]
            if not (expected_min <= actual_max_loss <= expected_max):
                bugs_found.append(
                    f"Risk scaling error (strength {test_case['signal_strength']}): "
                    f"max_loss={actual_max_loss:.2f} not in range £{expected_min}-£{expected_max}"
                )
            
            # MATHEMATICAL VALIDATION 4: Crypto Quantity is Integer
            if not isinstance(quantity, (int, float)) or quantity != int(quantity):
                bugs_found.append(
                    f"Non-integer crypto quantity (strength {test_case['signal_strength']}): {quantity}"
                )
                
            # MATHEMATICAL VALIDATION 5: Price Reasonableness for DOGEUSD
            if not (0.05 <= order_price <= 2.0):
                bugs_found.append(
                    f"Unreasonable DOGEUSD price (strength {test_case['signal_strength']}): ${order_price}"
                )
            
            results.append({
                "signal_strength": test_case["signal_strength"],
                "quantity": quantity,
                "order_price": order_price,
                "market_price": market_price,
                "position_value": stored_position_value,
                "max_loss": actual_max_loss,
                "expected_position": expected_position_value,
                "expected_max_loss": expected_max_loss,
                "scaling_check": f"£{expected_min}-£{expected_max}"
            })
        
        self.log_with_context(
            f"Mathematical consistency validation complete: {len(bugs_found)} bugs found",
            {
                "bugs_found": bugs_found,
                "test_results": results
            }
        )
        
        if bugs_found:
            raise AssertionError(f"🐛 MATHEMATICAL LOGIC BUGS FOUND:\\n" + "\\n".join(f"  - {bug}" for bug in bugs_found))
        
        return {
            "test": "mathematical_consistency",
            "status": "PASSED",
            "test_cases": len(test_cases),
            "validations_per_case": 5,
            "results": results
        }


if __name__ == "__main__":
    validator = BusinessLogicValidator()
    
    print("🧮 Running Iteration #2: Business Logic Validation...")
    
    try:
        # Test 1: Mathematical Consistency
        print("\\nTesting Mathematical Consistency...")
        math_result = validator.test_mathematical_consistency()
        print(f"✅ Mathematical consistency: {math_result['status']}")
        print(f"   Validated {math_result['test_cases']} signal strengths with {math_result['validations_per_case']} checks each")
        
        print("\\n🎉 Mathematical consistency validation PASSED!")
        exit(0)
        
    except Exception as e:
        print(f"❌ Business logic validation FAILED: {e}")
        exit(1)