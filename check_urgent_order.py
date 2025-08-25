#!/usr/bin/env python3
from pymongo import MongoClient
from datetime import datetime, timezone, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
client = MongoClient(mongo_uri)
db = client['orion']

# Get the most recent order
order = db.orders.find_one({'_id': 'ord-20250817-195528-9'})
if order:
    print('Order found:')
    print(f"  Status: {order.get('status')}")
    print(f"  Symbol: {order.get('symbol')}")
    print(f"  Urgency: {order.get('urgency')}")
    print(f"  Type: {order.get('order_type')}")
    print(f"  Alpaca ID: {order.get('alpaca_id')}")

# Check for adjustments
adjs = list(db.order_adjustments.find({'order_id': 'ord-20250817-195528-9'}))
print(f"\nAdjustments: {len(adjs)}")

# Check for fills
fill = db.order_fills.find_one({'order_id': 'ord-20250817-195528-9'})
if fill:
    print(f"\nFilled at: ${fill.get('fill_price', 0):.6f}")
    print(f"Time to fill: {fill.get('time_to_fill', 0):.1f}s")

# Check recent orders
print("\nRecent orders (last 5):")
orders = list(db.orders.find().sort('timestamp', -1).limit(5))
for o in orders:
    print(f"  {o.get('_id')}: {o.get('status')} - {o.get('urgency')}")