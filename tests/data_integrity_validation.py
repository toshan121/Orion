#!/usr/bin/env python3
"""
DATA INTEGRITY VALIDATION TESTS
Manual inspection of actual order data to find logic bugs.
We examine the complete lifecycle and validate that all data makes sense.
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

class DataIntegrityValidator:
    """Manual data inspection to catch real logic bugs"""

    def __init__(self):
        self.mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
        self.db = self.mongo_client['orion']
        
    def log_with_context(self, message: str, context: Dict[str, Any] = None):
        """Enhanced logging with full context for debugging"""
        timestamp = datetime.now(timezone.utc).isoformat()
        context_str = f", Context: {json.dumps(context, default=str)}" if context else ""
        print(f"[{timestamp}] {message}{context_str}")

    def test_complete_lifecycle_data_integrity(self):
        """
        BUG TARGET: Data inconsistencies in the complete signal→order→execution flow
        MANUAL INSPECTION: Check every field makes logical sense
        """
        self.log_with_context("🔍 Testing complete lifecycle data integrity...")
        
        # Create a test signal and track its complete journey
        test_signal = {
            "signal_id": f"integrity_test_{uuid.uuid4()}",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.75,
            "urgency": "normal",
            "strategy_id": "data_integrity_test"
        }
        
        # Send signal and get response
        response = requests.post(f"{TRADING_SERVER_URL}/api/signal", json=test_signal, timeout=30)
        order_response = response.json()
        
        if "order_id" not in order_response:
            raise AssertionError(f"🐛 LIFECYCLE BUG: No order_id in response: {order_response}")
        
        order_id = order_response["order_id"]
        signal_id = test_signal["signal_id"]
        
        # Wait for processing
        time.sleep(3)
        
        # MANUAL INSPECTION: Fetch all related data
        signal_doc = self.db.signals.find_one({"signal_id": signal_id})
        order_doc = self.db.orders.find_one({"order_id": order_id})
        position_doc = self.db.position_sizing.find_one({"signal_id": signal_id})
        risk_doc = self.db.risk_checks.find_one({"order_id": order_id})
        
        bugs_found = []
        
        # INSPECTION 1: Signal data integrity
        if not signal_doc:
            bugs_found.append("Signal not saved to database")
        else:
            if signal_doc["symbol"] != test_signal["symbol"]:
                bugs_found.append(f"Signal symbol mismatch: DB={signal_doc['symbol']} vs Sent={test_signal['symbol']}")
            if signal_doc["side"] != test_signal["side"]:
                bugs_found.append(f"Signal side mismatch: DB={signal_doc['side']} vs Sent={test_signal['side']}")
            if abs(signal_doc["strength"] - test_signal["signal_strength"]) > 0.001:
                bugs_found.append(f"Signal strength mismatch: DB={signal_doc['signal_strength']} vs Sent={test_signal['signal_strength']}")
        
        # INSPECTION 2: Order data integrity
        if not order_doc:
            bugs_found.append("Order not saved to database")
        else:
            if order_doc.get("signal_id") != signal_id:
                bugs_found.append(f"Order-Signal link broken: Order.signal_id={order_doc.get('signal_id')} vs {signal_id}")
            if order_doc["symbol"] != test_signal["symbol"]:
                bugs_found.append(f"Order symbol mismatch: DB={order_doc['symbol']} vs Signal={test_signal['symbol']}")
            if order_doc["side"] != test_signal["side"]:
                bugs_found.append(f"Order side mismatch: DB={order_doc['side']} vs Signal={test_signal['side']}")
            
            # Check quantity is positive number
            quantity = order_doc.get("quantity", 0)
            if not isinstance(quantity, (int, float)) or quantity <= 0:
                bugs_found.append(f"Invalid order quantity: {quantity} (should be positive number)")
            
            # Check price is reasonable for DOGEUSD (should be between $0.10 and $1.00)
            price = order_doc.get("max_price", 0)  # Orders use max_price field
            if not isinstance(price, (int, float)) or price < 0.05 or price > 2.0:
                bugs_found.append(f"Suspicious order price for DOGEUSD: ${price} (expected $0.05-$2.00)")
        
        # INSPECTION 3: Position sizing logic
        if not position_doc:
            bugs_found.append("Position sizing not recorded")
        else:
            # Check risk calculation makes sense
            risk_amount = position_doc.get("max_loss_gbp", 0)  # Position sizing uses max_loss_gbp
            if risk_amount <= 0 or risk_amount > 20:  # Should be around £10
                bugs_found.append(f"Invalid risk amount: £{risk_amount} (expected £5-£15)")
            
            # Check position value vs quantity makes sense
            position_value = position_doc.get("position_value", 0)
            calculated_quantity = position_doc.get("calculated_quantity", 0)
            if position_value > 0 and calculated_quantity > 0:
                implied_price = position_value / calculated_quantity
                if order_doc and abs(implied_price - order_doc.get("max_price", 0)) > 0.1:
                    bugs_found.append(f"Position sizing price inconsistency: implied=${implied_price:.4f} vs order=${order_doc.get('max_price', 0):.4f}")
        
        # INSPECTION 4: Risk check logic
        if not risk_doc:
            bugs_found.append("Risk check not recorded")
        else:
            # Risk check should have passed for this normal order
            risk_approved = risk_doc.get("approved", False)
            if not risk_approved:
                bugs_found.append(f"Risk check not approved: {risk_approved} (expected True)")
        
        # INSPECTION 5: Cross-collection consistency
        if signal_doc and order_doc and position_doc:
            # Timeline should make sense: signal → position → order
            signal_time = signal_doc.get("timestamp")
            order_time = order_doc.get("timestamp")
            position_time = position_doc.get("timestamp")
            
            if signal_time and position_time and signal_time > position_time:
                bugs_found.append("Timeline bug: Signal timestamp after position sizing")
            if position_time and order_time and position_time > order_time:
                bugs_found.append("Timeline bug: Position sizing timestamp after order")
        
        # INSPECTION 6: Check for phantom/duplicate data
        duplicate_signals = list(self.db.signals.find({"signal_id": signal_id}))
        if len(duplicate_signals) > 1:
            bugs_found.append(f"Duplicate signal records: {len(duplicate_signals)} found")
        
        duplicate_orders = list(self.db.orders.find({"order_id": order_id}))
        if len(duplicate_orders) > 1:
            bugs_found.append(f"Duplicate order records: {len(duplicate_orders)} found")
        
        self.log_with_context(
            f"Data integrity inspection complete: {len(bugs_found)} bugs found",
            {
                "signal_id": signal_id,
                "order_id": order_id,
                "bugs_found": bugs_found,
                "data_samples": {
                    "signal": {k: v for k, v in (signal_doc or {}).items() if k != "_id"},
                    "order": {k: str(v)[:50] + "..." if isinstance(v, str) and len(str(v)) > 50 else v 
                             for k, v in (order_doc or {}).items() if k != "_id"} if order_doc else None,
                    "position": {k: v for k, v in (position_doc or {}).items() if k != "_id"} if position_doc else None,
                    "risk": {k: v for k, v in (risk_doc or {}).items() if k != "_id"} if risk_doc else None
                }
            }
        )
        
        # BUG DETECTION: Assert no bugs found
        if bugs_found:
            raise AssertionError(f"🐛 DATA INTEGRITY BUGS FOUND:\n" + "\n".join(f"  - {bug}" for bug in bugs_found))
        
        return {
            "test": "complete_lifecycle_data_integrity",
            "status": "PASSED",
            "inspected_records": {
                "signal": bool(signal_doc),
                "order": bool(order_doc), 
                "position": bool(position_doc),
                "risk": bool(risk_doc)
            }
        }


if __name__ == "__main__":
    validator = DataIntegrityValidator()
    
    print("Running complete lifecycle data integrity test...")
    try:
        result = validator.test_complete_lifecycle_data_integrity()
        print(f"✅ Data integrity test: {result['status']}")
        print(f"Records inspected: {result['inspected_records']}")
        exit(0)
    except Exception as e:
        print(f"❌ Data integrity test FAILED: {e}")
        exit(1)