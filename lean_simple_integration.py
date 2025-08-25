#!/usr/bin/env python3
"""
Simplified LEAN Integration
Just send signals to LEAN and let it handle everything else
"""

import requests
import json
from datetime import datetime
import time

class SimpleLEANBridge:
    """
    Minimal bridge to QuantConnect LEAN
    LEAN handles:
    - Risk management
    - Position sizing
    - Execution algorithms
    - Order routing
    - IB connectivity
    """
    
    def __init__(self):
        self.lean_api = "http://localhost:5612/api"
        
    def send_signal_to_lean(self, signal):
        """
        Send trading signal directly to LEAN
        LEAN will handle all the complexity
        """
        
        # LEAN decides:
        # 1. Risk checks (position limits, buying power, etc.)
        # 2. Position sizing 
        # 3. Execution algorithm (VWAP, TWAP, Adaptive, etc.)
        # 4. Order slicing and timing
        # 5. IB order submission
        
        lean_order = {
            "symbol": signal["symbol"],
            "direction": signal["side"].lower(),
            "quantity": signal["quantity"],
            "urgency": signal.get("urgency", "normal"),
            
            # Let LEAN choose the best execution strategy
            "autoSelectAlgorithm": True,
            
            # Optional: provide hints
            "hints": {
                "signalStrength": signal.get("strength", 0.5),
                "preferredAlgo": "Adaptive"  # LEAN can override
            }
        }
        
        # Send to LEAN
        response = requests.post(
            f"{self.lean_api}/orders/smart",
            json=lean_order
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ LEAN accepted order: {result['orderId']}")
            print(f"   Selected algo: {result['algorithm']}")
            print(f"   Risk check: {result['riskStatus']}")
        else:
            print(f"❌ LEAN rejected: {response.text}")
            
        return response.status_code == 200

# Example usage
if __name__ == "__main__":
    bridge = SimpleLEANBridge()
    
    # Your Oracle generates signals
    test_signals = [
        {"symbol": "AAPL", "side": "BUY", "quantity": 100, "urgency": "normal", "strength": 0.8},
        {"symbol": "GOOGL", "side": "SELL", "quantity": 50, "urgency": "urgent", "strength": 0.9},
        {"symbol": "MSFT", "side": "BUY", "quantity": 1000, "urgency": "patient", "strength": 0.6}
    ]
    
    for signal in test_signals:
        print(f"\n📡 Sending signal: {signal['symbol']} {signal['side']} {signal['quantity']}")
        bridge.send_signal_to_lean(signal)
        time.sleep(1)