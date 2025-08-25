#!/usr/bin/env python3
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta

load_dotenv()

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
client = MongoClient(mongo_uri)
db = client['trading_db']

print("\n" + "="*60)
print("CHECKING DATABASE FOR FILLS AND ADJUSTMENTS")
print("="*60)

# Check fills
print("\nRecent Fills:")
fills = list(db.order_fills.find().sort('timestamp', -1).limit(5))
if fills:
    for fill in fills:
        print(f"  Order: {fill.get('order_id')}")
        print(f"  Price: ${fill.get('fill_price', 0):.6f}")
        print(f"  Time: {fill.get('timestamp')}")
        print(f"  Adjustments: {fill.get('adjustment_count', 0)}")
        print()
else:
    print("  No fills found")

# Check adjustments
print("\nRecent Adjustments:")
adjustments = list(db.order_adjustments.find().sort('timestamp', -1).limit(5))
if adjustments:
    for adj in adjustments:
        print(f"  Order: {adj.get('order_id')}")
        print(f"  Reason: {adj.get('reason')}")
        print(f"  Price: ${adj.get('old_price', 0):.6f} → ${adj.get('new_price', 0):.6f}")
        print(f"  Time: {adj.get('timestamp')}")
        print()
else:
    print("  No adjustments found")

# Check orders
print("\nRecent Orders:")
orders = list(db.orders.find().sort('timestamp', -1).limit(5))
if orders:
    for order in orders:
        print(f"  ID: {order.get('_id')}")
        print(f"  Order ID: {order.get('order_id')}")
        print(f"  Symbol: {order.get('symbol')}")
        print(f"  Status: {order.get('status')}")
        print()
else:
    print("  No orders found")