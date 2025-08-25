#!/usr/bin/env python3
"""
EXAMPLE REAL ORACLE - Minimal Signal Generation
This is how your production Oracle should work - SIMPLE!
"""

import os
import redis
import json
import uuid
from datetime import datetime
from typing import Dict
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class RealOracle:
    """
    Example of a real Oracle that sends MINIMAL signals.
    The Oracle ONLY identifies opportunities, not execution details.
    """
    
    def __init__(self):
        # Connect to Redis
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', '6379')),
            decode_responses=True
        )
        
    def send_signal(self, symbol: str, side: str, strength: float, urgency: str = 'medium'):
        """
        Send a MINIMAL trading signal to OMS.
        
        Args:
            symbol: Stock ticker (e.g., 'AAPL')
            side: 'BUY' or 'SELL'
            strength: Confidence 0-1 (e.g., 0.85)
            urgency: 'high', 'medium', or 'low'
        """
        
        # Create MINIMAL signal - that's ALL!
        signal = {
            "signal_id": f"oracle_{uuid.uuid4()}",
            "timestamp_utc": datetime.utcnow().isoformat() + "Z",
            "symbol": symbol,
            "side": side,
            "signal_strength": strength,
            "urgency": urgency,
            "strategy_id": "momentum"  # Just for tracking
        }
        
        # Wrap for OMS
        message = {
            "type": "trade_signal",
            "data": signal
        }
        
        # Send to Redis
        self.redis_client.publish("orion:signals", json.dumps(message))
        
        print(f"📡 Signal sent: {symbol} {side} (strength={strength}, urgency={urgency})")
        return signal


# Example usage
if __name__ == "__main__":
    oracle = RealOracle()
    
    # Example 1: High confidence urgent buy
    oracle.send_signal(
        symbol="AAPL",
        side="BUY",
        strength=0.92,  # Very confident
        urgency="high"   # Act fast
    )
    
    # Example 2: Medium confidence patient sell
    oracle.send_signal(
        symbol="TSLA",
        side="SELL",
        strength=0.65,  # Moderately confident
        urgency="low"    # No rush
    )
    
    # Example 3: Premarket opportunity (system will handle timing)
    oracle.send_signal(
        symbol="SPY",
        side="BUY",
        strength=0.78,
        urgency="medium"
    )
    
    print("""
    ✅ That's it! The Oracle sends ONLY:
    - Symbol (what to trade)
    - Side (buy/sell)
    - Strength (confidence 0-1)
    - Urgency (optional hint)
    
    The OMS/Risk/SOR handle:
    - Position sizing (based on strength + risk)
    - Order type (based on market conditions)
    - Algorithm selection (based on liquidity/urgency)
    - Timing/slicing (based on size/impact)
    """)