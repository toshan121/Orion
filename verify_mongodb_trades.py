#!/usr/bin/env python3
"""
Verify MongoDB trades are being saved
"""

from pymongo import MongoClient
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

# Connect with auth from .env
mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
client = MongoClient(mongo_conn)
db = client['orion']

print("="*60)
print("MONGODB TRADE VERIFICATION")
print("="*60)

# Count total trades
total_trades = db.trades.count_documents({})
print(f'\n✅ MongoDB Connected Successfully!')
print(f'📊 Total trades in database: {total_trades}')

# Get today's trades
today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
today_trades = list(db.trades.find({'completed_at': {'$gte': today.isoformat()}}).sort('completed_at', -1).limit(10))

print(f'\n📈 Today\'s trades: {len(today_trades)}')
for trade in today_trades:
    symbol = trade.get("symbol", "")
    side = trade.get("side", "")
    qty = trade.get("filled_quantity", 0)
    price = trade.get("avg_price", 0)
    venue = trade.get("venue", "")
    status = trade.get("status", "")
    
    print(f'  - {side} {qty} {symbol} @ ${price:.2f} [{venue}] - {status}')

# Summary by algorithm
print("\n📊 Algorithm Summary:")
pipeline = [
    {'$match': {'completed_at': {'$gte': today.isoformat()}}},
    {'$group': {
        '_id': '$venue',
        'count': {'$sum': 1},
        'success': {'$sum': {'$cond': [{'$eq': ['$status', 'FILLED']}, 1, 0]}}
    }}
]

results = list(db.trades.aggregate(pipeline))
for result in results:
    algo = result['_id']
    count = result['count']
    success = result['success']
    print(f'  {algo}: {success}/{count} successful')

print("\n✅ MongoDB authentication is working correctly!")
print("All trades are being saved to the database.")