#!/usr/bin/env python3
"""
Find the ROOT CAUSE of missing risk checks
NO SILENT FAILURES - EXPOSE ALL ISSUES
"""

import pymongo
from datetime import datetime, timezone
import json

mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
db = mongo_client['orion']

print("=" * 80)
print("FINDING ROOT CAUSE OF MISSING RISK CHECKS")
print("=" * 80)

# Get ALL orders from today
today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
all_orders = list(db.orders.find(
    {'timestamp': {'$gte': today_start}},
    {'order_id': 1, 'timestamp': 1, 'status': 1, 'source': 1}
).sort('timestamp', -1))

print(f"\nTotal orders today: {len(all_orders)}")

# Check each order for risk checks
missing_risk = []
has_risk = []

for order in all_orders:
    risk_check = db.risk_checks.find_one({'order_id': order['order_id']})
    if not risk_check:
        missing_risk.append(order)
    else:
        has_risk.append(order)

print(f"\n✓ Orders WITH risk checks: {len(has_risk)}")
print(f"✗ Orders WITHOUT risk checks: {len(missing_risk)}")

if missing_risk:
    print("\n" + "=" * 80)
    print("ORDERS MISSING RISK CHECKS:")
    print("=" * 80)
    
    for order in missing_risk:
        print(f"\nOrder ID: {order['order_id']}")
        print(f"  Timestamp: {order['timestamp']}")
        print(f"  Status: {order.get('status', 'UNKNOWN')}")
        print(f"  Source: {order.get('source', 'UNKNOWN')}")
        
        # Check if this order went through the webapp
        if 'execute-algo' in order.get('order_id', ''):
            print("  ⚠️  This came from webapp /api/execute-algo endpoint")
            print("  ⚠️  WEBAPP IS BYPASSING RISK CHECKS!")

# Check for orphaned risk checks (risk checks without orders)
all_risk_checks = list(db.risk_checks.find({}, {'order_id': 1}))
orphaned_risks = []

for risk in all_risk_checks:
    if 'order_id' in risk:
        order = db.orders.find_one({'order_id': risk['order_id']})
        if not order:
            orphaned_risks.append(risk['order_id'])

if orphaned_risks:
    print("\n" + "=" * 80)
    print(f"ORPHANED RISK CHECKS (risk checks without orders): {len(orphaned_risks)}")
    print("=" * 80)
    for risk_id in orphaned_risks[:5]:  # Show first 5
        print(f"  - {risk_id}")

# Check for data integrity issues
print("\n" + "=" * 80)
print("DATA INTEGRITY CHECKS:")
print("=" * 80)

# Check for impossible values
impossible_orders = list(db.orders.find({
    '$or': [
        {'quantity': {'$lte': 0}},
        {'max_price': {'$lte': 0}},
        {'quantity': None},
        {'max_price': None}
    ]
}))

if impossible_orders:
    print(f"\n✗ CRITICAL: Found {len(impossible_orders)} orders with IMPOSSIBLE values:")
    for order in impossible_orders[:5]:
        print(f"  - {order['order_id']}: qty={order.get('quantity')}, price={order.get('max_price')}")
else:
    print("\n✓ No orders with impossible values")

# Check for duplicate order IDs
pipeline = [
    {'$group': {'_id': '$order_id', 'count': {'$sum': 1}}},
    {'$match': {'count': {'$gt': 1}}}
]
duplicates = list(db.orders.aggregate(pipeline))

if duplicates:
    print(f"\n✗ CRITICAL: Found {len(duplicates)} DUPLICATE order IDs:")
    for dup in duplicates[:5]:
        print(f"  - {dup['_id']}: appears {dup['count']} times")
else:
    print("\n✓ No duplicate order IDs")

print("\n" + "=" * 80)
print("ROOT CAUSE ANALYSIS:")
print("=" * 80)

if missing_risk:
    # Analyze patterns
    sources = {}
    for order in missing_risk:
        source = order.get('source', 'unknown')
        sources[source] = sources.get(source, 0) + 1
    
    print("\nMissing risk checks by source:")
    for source, count in sources.items():
        print(f"  - {source}: {count} orders")
    
    # Check timestamp patterns
    first_missing = min(missing_risk, key=lambda x: x['timestamp'])
    last_missing = max(missing_risk, key=lambda x: x['timestamp'])
    
    print(f"\nTime range of missing risk checks:")
    print(f"  First: {first_missing['timestamp']}")
    print(f"  Last: {last_missing['timestamp']}")
    
    # ROOT CAUSE IDENTIFIED
    print("\n🔴 ROOT CAUSE IDENTIFIED:")
    if 'webapp' in sources or 'execute-algo' in str(missing_risk):
        print("  The webapp's /api/execute-algo endpoint is BYPASSING the main server!")
        print("  It's going directly to MongoDB without risk checks!")
    else:
        print("  Orders are being created but risk check pipeline is failing silently!")

print("\n" + "=" * 80)