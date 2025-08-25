#!/usr/bin/env python3
"""Check recent Alpaca orders"""

from alpaca.trading.client import TradingClient
import os
from dotenv import load_dotenv
load_dotenv()

client = TradingClient(
    os.getenv('ALPACA_API_KEY'),
    os.getenv('ALPACA_SECRET_KEY'),
    paper=True
)

# Get recent orders
from alpaca.trading.requests import GetOrdersRequest
from alpaca.trading.enums import QueryOrderStatus

request = GetOrdersRequest(status=QueryOrderStatus.ALL, limit=10)
orders = client.get_orders(request)

print('RECENT ALPACA ORDERS:')
print('-'*60)
for order in orders:
    print(f'{order.symbol}: {order.qty} @ {order.order_type}')
    print(f'  Status: {order.status}')
    print(f'  Submitted: {order.submitted_at}')
    if order.filled_qty:
        print(f'  Filled: {order.filled_qty} @ ${order.filled_avg_price}')
    print()