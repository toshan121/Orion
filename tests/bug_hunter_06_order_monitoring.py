#!/usr/bin/env python3
"""
BUG HUNTER TEST #6: ORDER MONITORING COMPONENT BUGS
Focused unit tests designed to FIND BUGS in order monitoring, adjustments, and timeout handling.
"""

import os
import time
import requests
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient

load_dotenv()

BASE_URL = "http://localhost:8000"

class OrderMonitoringBugHunter:
    def __init__(self):
        self.bugs_found = []
        self.alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
        self.test_orders = []
        
    def log_bug(self, test_name, description, evidence):
        self.bugs_found.append({
            'test': test_name,
            'description': description,
            'evidence': evidence
        })
        print(f"🐛 {test_name}: {description}")
        
    def test_patient_order_adjustments(self):
        """Test if patient orders get adjusted properly"""
        signal = {
            "symbol": "DOGEUSD", "side": "BUY", "signal_strength": 0.4, "urgency": "patient",
            "strategy_id": f"patient_adjustment_test_{time.time()}"
        }
        
        response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
        if response.status_code == 200:
            result = response.json()
            if 'alpaca_id' in result:
                self.test_orders.append(result['alpaca_id'])
                time.sleep(35)  # Wait for adjustments
                
                try:
                    order = self.alpaca.get_order_by_id(result['alpaca_id'])
                    if order.status == 'new':  # Still unfilled
                        self.log_bug("patient_no_adjustment", "Patient order not adjusted after 35s", f"Order: {result['alpaca_id']}")
                except Exception as e:
                    self.log_bug("order_check_failed", "Could not verify order status", str(e))
    
    def test_urgent_order_execution(self):
        """Test if urgent orders execute quickly"""
        signal = {
            "symbol": "DOGEUSD", "side": "BUY", "signal_strength": 0.8, "urgency": "urgent",
            "strategy_id": f"urgent_execution_test_{time.time()}"
        }
        
        start_time = time.time()
        response = requests.post(f"{BASE_URL}/api/signal", json=signal, timeout=30)
        if response.status_code == 200:
            result = response.json()
            if 'alpaca_id' in result:
                self.test_orders.append(result['alpaca_id'])
                
                for _ in range(15):  # Check for 15 seconds
                    try:
                        order = self.alpaca.get_order_by_id(result['alpaca_id'])
                        if order.status == 'filled':
                            fill_time = time.time() - start_time
                            if fill_time > 10:  # Took more than 10s
                                self.log_bug("urgent_too_slow", "Urgent order took too long to fill", f"{fill_time:.1f}s")
                            return
                    except:
                        pass
                    time.sleep(1)
                
                self.log_bug("urgent_not_filled", "Urgent order not filled in 15s", f"Order: {result['alpaca_id']}")
    
    def cleanup(self):
        for order_id in self.test_orders:
            try:
                self.alpaca.cancel_order_by_id(order_id)
            except:
                pass
    
    def run_tests(self):
        print("🔍 Order Monitoring Bug Hunter")
        try:
            self.test_patient_order_adjustments()
            self.test_urgent_order_execution()
        finally:
            self.cleanup()
        
        print(f"Bugs found: {len(self.bugs_found)}")
        return len(self.bugs_found) == 0

if __name__ == "__main__":
    hunter = OrderMonitoringBugHunter()
    hunter.run_tests()