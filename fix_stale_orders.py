#!/usr/bin/env python3
"""
FIX STALE ORDERS
Cancel orders that have been open too long
"""

from alpaca.trading.client import TradingClient
import os
from dotenv import load_dotenv
from datetime import datetime, timezone

load_dotenv()

def fix_stale_orders():
    """Cancel all stale orders"""
    
    alpaca = TradingClient(
        os.getenv('ALPACA_API_KEY'),
        os.getenv('ALPACA_SECRET_KEY'),
        paper=True
    )
    
    print("="*60)
    print("FIXING STALE ORDERS")
    print("="*60)
    
    orders = alpaca.get_orders()
    
    if not orders:
        print("✅ No open orders")
        return
    
    stale_threshold = 300  # 5 minutes
    cancelled = 0
    failed = 0
    
    for order in orders:
        age = (datetime.now(timezone.utc) - order.created_at).total_seconds()
        
        if age > stale_threshold:
            print(f"\n{order.symbol} {order.side} x{order.qty} - Age: {int(age)}s")
            print(f"  Status: {order.status}")
            
            try:
                alpaca.cancel_order_by_id(order.id)
                print(f"  ✅ CANCELLED")
                cancelled += 1
            except Exception as e:
                print(f"  ❌ Failed: {str(e)[:50]}")
                failed += 1
        else:
            print(f"\n{order.symbol} - Age: {int(age)}s (still fresh)")
    
    print("\n" + "="*60)
    print(f"RESULTS: {cancelled} cancelled, {failed} failed")
    print("="*60)

if __name__ == "__main__":
    fix_stale_orders()