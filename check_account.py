#!/usr/bin/env python3
"""Check Alpaca account status"""

import requests
import json
from alpaca.trading.client import TradingClient
import os
from dotenv import load_dotenv

load_dotenv()

# Get current orders from Alpaca
alpaca = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

print('CHECKING ALPACA ORDERS:')
print('-'*40)

orders = alpaca.get_orders()
for order in orders[:10]:
    price = float(order.limit_price) if order.limit_price else 0.0
    print(f'{order.symbol:5} {order.side:4} {order.qty:3} @ ${price:7.2f} - {order.status}')

print()
print('CHECKING POSITIONS:')
print('-'*40)

positions = alpaca.get_all_positions()
for pos in positions:
    pnl = float(pos.unrealized_pl or 0)
    print(f'{pos.symbol:5}: {pos.qty:4} shares, P&L: ${pnl:+.2f}')

print()
print('CHECKING ACCOUNT:')
print('-'*40)

account = alpaca.get_account()
print(f'Buying Power: ${float(account.buying_power):,.2f}')
print(f'Cash: ${float(account.cash):,.2f}')
print(f'Portfolio Value: ${float(account.portfolio_value):,.2f}')
print(f'Day Trade Count: {account.daytrade_count}')
print(f'Pattern Day Trader: {account.pattern_day_trader}')