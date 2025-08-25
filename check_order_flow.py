#!/usr/bin/env python3
from pymongo import MongoClient
import os
from dotenv import load_dotenv
import sys

load_dotenv()

client = MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
db = client['orion']

order_id = sys.argv[1] if len(sys.argv) > 1 else 'ord-oracle_26d64b01-a6ba-4efb-b0fc-76ffe8669054'

print(f"Checking order: {order_id}")
print("="*50)

# Check order
order = db.orders.find_one({'_id': order_id})
if order:
    print('1️⃣ OMS: Order created ✅')
    print(f'   Status: {order.get("status")}')
    print(f'   Quantity: {order.get("total_quantity")}')
else:
    print('1️⃣ OMS: Order NOT found ❌')

# Check risk
risk = db.risk_checks.find_one({'order_id': order_id})
if risk:
    print('2️⃣ Risk Manager: Checked ✅')
    print(f'   Approved: {risk.get("approved")}')
    if not risk.get('approved'):
        print(f'   Reason: {risk.get("rejection_reason")}')
else:
    print('2️⃣ Risk Manager: NOT checked ❌')

# Check trade
trade = db.trades.find_one({'_id': order_id})
if trade:
    print('3️⃣ Broker: Trade executed ✅')
    print(f'   Status: {trade.get("status")}')
    print(f'   Filled: {trade.get("filled_quantity")} @ ${trade.get("avg_price", 0):.2f}')
else:
    print('3️⃣ Broker: NOT executed ⏳')