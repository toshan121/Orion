#!/usr/bin/env python3
"""
FILL RATE INVESTIGATION - Critical Production Issue
39.5% fill rate is unacceptably low - find out why orders aren't filling
"""

import pymongo
import os
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

MONGO_CONNECTION_STRING = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')

def investigate_fill_rate_problem():
    """
    BUG TARGET: 39.5% fill rate - why aren't orders filling?
    INVESTIGATION: Check unfilled orders, pricing, timing
    """
    print("🔍 INVESTIGATING CRITICAL FILL RATE PROBLEM (39.5%)")
    print("=" * 50)
    
    mongo_client = pymongo.MongoClient(MONGO_CONNECTION_STRING)
    db = mongo_client['orion']
    
    # Get order statistics
    total_orders = db.orders.count_documents({})
    working_orders = db.orders.count_documents({"status": "WORKING"})
    filled_orders = db.order_fills.count_documents({})
    
    print(f"Total orders: {total_orders}")
    print(f"Working (unfilled): {working_orders}")
    print(f"Filled orders: {filled_orders}")
    
    if total_orders > 0:
        actual_fill_rate = (filled_orders / total_orders) * 100
        print(f"Actual fill rate: {actual_fill_rate:.1f}%")
    
    # Check recent unfilled orders
    print("\n🔍 Recent unfilled orders:")
    unfilled = list(db.orders.find({"status": "WORKING"}).sort("timestamp", -1).limit(10))
    
    for order in unfilled:
        order_time = order.get("timestamp", datetime.now(timezone.utc))
        if order_time.tzinfo is None:
            order_time = order_time.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - order_time).total_seconds() / 3600
        print(f"  {order['order_id']}: {order['symbol']} {order['side']} @ ${order.get('max_price', 0)} (age: {age_hours:.1f}h)")
    
    # Check recent fills to see what works
    print("\n✅ Recent successful fills:")
    fills = list(db.order_fills.find().sort("timestamp", -1).limit(5))
    
    for fill in fills:
        print(f"  {fill['order_id']}: @ ${fill.get('fill_price', 'N/A')} at {fill.get('timestamp', 'N/A')}")
    
    # CRITICAL ISSUES FOUND
    issues = []
    
    if working_orders > 50:
        issues.append(f"TOO MANY STUCK ORDERS: {working_orders} orders not filling (memory leak risk)")
    
    if total_orders > 0 and (filled_orders / total_orders) < 0.6:
        issues.append(f"UNACCEPTABLE FILL RATE: {(filled_orders / total_orders) * 100:.1f}% (should be >80%)")
    
    # Check if orders are sitting too long
    old_orders = []
    for o in unfilled:
        order_time = o.get("timestamp", datetime.now(timezone.utc))
        if order_time.tzinfo is None:
            order_time = order_time.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - order_time).total_seconds() > 3600:  # 1 hour+
            old_orders.append(o)
    if len(old_orders) > 10:
        issues.append(f"STALE ORDERS: {len(old_orders)} orders sitting for >1 hour without filling")
    
    return issues


if __name__ == "__main__":
    print("🚨 CRITICAL FILL RATE INVESTIGATION")
    
    try:
        issues = investigate_fill_rate_problem()
        
        if issues:
            print(f"\n❌ CRITICAL PRODUCTION ISSUES FOUND: {len(issues)}")
            for i, issue in enumerate(issues, 1):
                print(f"  {i}. {issue}")
            print("\n🚨 SYSTEM NOT READY FOR PRODUCTION!")
            exit(1)
        else:
            print("\n✅ Fill rate investigation passed")
            exit(0)
            
    except Exception as e:
        print(f"❌ Fill rate investigation FAILED: {e}")
        exit(1)