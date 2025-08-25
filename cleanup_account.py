#!/usr/bin/env python3
"""
CLEANUP ALPACA ACCOUNT
Cancels all open orders and shows positions
"""

from alpaca.trading.client import TradingClient
import os
from dotenv import load_dotenv
import time

load_dotenv()

alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

print("="*60)
print("CLEANING UP ALPACA ACCOUNT")
print("="*60)

# Get all open orders
orders = alpaca.get_orders()
print(f"\nFound {len(orders)} open orders")

# Cancel each order
cancelled = 0
failed = 0

for order in orders:
    try:
        print(f"Cancelling {order.symbol} {order.side} x{order.qty} @ ${float(order.limit_price or 0):.2f}...", end=" ")
        alpaca.cancel_order_by_id(order.id)
        print("✅")
        cancelled += 1
        time.sleep(0.1)  # Don't overwhelm the API
    except Exception as e:
        print(f"❌ {str(e)[:50]}")
        failed += 1

print(f"\nCancelled: {cancelled}")
print(f"Failed: {failed}")

# Show remaining positions
print("\n" + "="*60)
print("CURRENT POSITIONS")
print("="*60)

positions = alpaca.get_all_positions()
if positions:
    total_pnl = 0
    for pos in positions:
        qty = float(pos.qty)
        current_price = float(pos.current_price or 0)
        pnl = float(pos.unrealized_pl or 0)
        total_pnl += pnl
        
        print(f"{pos.symbol:8} {qty:10.4f} shares @ ${current_price:8.2f} | P&L: ${pnl:+8.2f}")
    
    print("-"*60)
    print(f"Total Unrealized P&L: ${total_pnl:+.2f}")
else:
    print("No positions")

# Show account summary
print("\n" + "="*60)
print("ACCOUNT SUMMARY")
print("="*60)

account = alpaca.get_account()
print(f"Buying Power: ${float(account.buying_power):,.2f}")
print(f"Cash: ${float(account.cash):,.2f}")
print(f"Portfolio Value: ${float(account.portfolio_value):,.2f}")

print("\n✅ Cleanup complete!")