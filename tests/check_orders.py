from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOrdersRequest
from alpaca.trading.enums import QueryOrderStatus
import os
from dotenv import load_dotenv
load_dotenv()

client = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)

# Get all orders
request = GetOrdersRequest(status=QueryOrderStatus.ALL, limit=20)
orders = client.get_orders(filter=request)
print(f'Total recent orders: {len(orders)}')
for order in orders[:10]:
    print(f'{order.symbol}: {order.status} - {order.created_at} - {order.order_type} ${order.limit_price} x {order.qty}')
