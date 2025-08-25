#!/usr/bin/env python3
import pymongo
import os
from dotenv import load_dotenv
load_dotenv()

MONGO_CONNECTION_STRING = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
db = mongo_client['orion']

# Check our test order
test_order_id = 'ord-20250824-052400-1'
order_doc = db.orders.find_one({'order_id': test_order_id})
fill_doc = db.order_fills.find_one({'order_id': test_order_id})

print(f"🧪 Checking test order: {test_order_id}")
if order_doc:
    status = order_doc.get('status', 'NOT_FOUND')
    print(f"  Order status: {status}")
    if 'filled_at' in order_doc:
        print(f"  Filled at: {order_doc['filled_at']}")

if fill_doc:
    fill_price = fill_doc.get('fill_price', 'NOT_FOUND') 
    print(f"  Fill price: ${fill_price}")
    print(f"  Fill logged: ✅")
else:
    print(f"  Fill record: ❌ Not found")

if order_doc and fill_doc and order_doc.get('status') == 'FILLED':
    print(f"✅ BUG #4 FIXED: Order status correctly updated to FILLED!")
elif order_doc and fill_doc:
    print(f"❌ BUG #4 STILL EXISTS: Order filled but status is {order_doc.get('status')}")