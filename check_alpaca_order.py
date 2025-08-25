#!/usr/bin/env python3
from alpaca.trading.client import TradingClient
import os
from dotenv import load_dotenv

load_dotenv()

client = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)

try:
    order = client.get_order_by_id('31b0a28f-651e-4d87-9f6d-564b2b131e8d')
    print(f'Order found on Alpaca!')
    print(f'  Symbol: {order.symbol}')
    print(f'  Status: {order.status}')
    print(f'  Qty: {order.qty}')
    print(f'  Limit: ${order.limit_price}')
except Exception as e:
    print(f'Order NOT found: {e}')

# Check all open orders
orders = client.get_orders()
print(f'\nTotal orders on Alpaca: {len(orders)}')
for o in orders[:5]:
    print(f'  {o.id}: {o.symbol} {o.side} {o.qty} @ ${o.limit_price} - {o.status}')