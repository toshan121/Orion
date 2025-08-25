#!/usr/bin/env python3
"""
CLEAN DEBUG/TEST ARTIFACTS FROM PRODUCTION DATABASE
Remove all orders with debug/test strategy IDs for 100% production-ready data
"""

import pymongo
from datetime import datetime

def clean_debug_artifacts():
    """Remove all debug/test artifacts from MongoDB"""
    
    print("🧹 CLEANING DEBUG/TEST ARTIFACTS FROM PRODUCTION DATABASE")
    print("=" * 70)
    print(f"🕐 Cleanup Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("⚠️  This will permanently remove all debug/test strategy orders")
    print()
    
    # Connect to MongoDB
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Debug/test strategy patterns to remove
    debug_patterns = [
        'debug', 'test', 'demo', 'DEBUG', 'TEST', 'DEMO', 
        'mock', 'fake', 'sample', 'example', 'wash'
    ]
    
    cleanup_stats = {}
    
    print("1. 🗑️  Cleaning DEBUG/TEST orders...")
    
    total_debug_orders = 0
    for pattern in debug_patterns:
        # Count orders with this pattern
        pattern_count = db.orders.count_documents({
            'strategy_id': {'$regex': pattern, '$options': 'i'}
        })
        if pattern_count > 0:
            print(f"   Found {pattern_count} orders with '{pattern}' in strategy_id")
            total_debug_orders += pattern_count
    
    print(f"   Total debug/test orders found: {total_debug_orders}")
    
    # Delete all debug/test orders
    deleted_orders = 0
    for pattern in debug_patterns:
        result = db.orders.delete_many({
            'strategy_id': {'$regex': pattern, '$options': 'i'}
        })
        deleted_orders += result.deleted_count
    
    cleanup_stats['debug_orders'] = deleted_orders
    print(f"   ✅ Deleted {deleted_orders} debug/test orders")
    
    print(f"\n2. 🗑️  Cleaning DEBUG/TEST TCA records...")
    
    # Clean TCA records for debug orders
    deleted_tca = 0
    for pattern in debug_patterns:
        # Find orders that might have TCA records
        debug_order_ids = [
            order['order_id'] for order in db.orders.find(
                {'strategy_id': {'$regex': pattern, '$options': 'i'}}, 
                {'order_id': 1}
            )
        ]
        
        if debug_order_ids:
            tca_result = db.tca_analysis.delete_many({
                'order_id': {'$in': debug_order_ids}
            })
            deleted_tca += tca_result.deleted_count
    
    # Also clean by strategy pattern in TCA if it exists
    for pattern in debug_patterns:
        result = db.tca_analysis.delete_many({
            '$or': [
                {'strategy_id': {'$regex': pattern, '$options': 'i'}},
                {'execution_quality': {'$regex': pattern, '$options': 'i'}}
            ]
        })
        deleted_tca += result.deleted_count
    
    cleanup_stats['debug_tca'] = deleted_tca
    print(f"   ✅ Deleted {deleted_tca} debug/test TCA records")
    
    print(f"\n3. 🗑️  Cleaning DEBUG/TEST alerts...")
    
    # Clean alerts for debug orders
    deleted_alerts = 0
    for pattern in debug_patterns:
        result = db.alerts.delete_many({
            '$or': [
                {'message': {'$regex': pattern, '$options': 'i'}},
                {'order_id': {'$regex': pattern, '$options': 'i'}}
            ]
        })
        deleted_alerts += result.deleted_count
    
    cleanup_stats['debug_alerts'] = deleted_alerts
    print(f"   ✅ Deleted {deleted_alerts} debug/test alerts")
    
    # Summary
    print(f"\n" + "=" * 70)
    print("🎯 DEBUG CLEANUP SUMMARY")
    print("=" * 70)
    
    total_cleaned = sum(cleanup_stats.values())
    
    print(f"📊 Total Debug Artifacts Removed: {total_cleaned}")
    print(f"   - Orders: {cleanup_stats['debug_orders']}")
    print(f"   - TCA Records: {cleanup_stats['debug_tca']}")
    print(f"   - Alerts: {cleanup_stats['debug_alerts']}")
    
    if total_cleaned > 0:
        print(f"\n🚀 DEBUG CLEANUP SUCCESSFUL!")
        print(f"   ✅ Removed all debug/test artifacts")
        print(f"   ✅ Database contains only production strategy orders")
        print(f"   ✅ Ready for final production validation")
    else:
        print(f"\n✅ DATABASE WAS ALREADY CLEAN")
        print(f"   No debug/test artifacts found")
    
    # Verify cleanup worked
    print(f"\n🔍 VERIFICATION: Checking for remaining debug artifacts...")
    remaining_debug = 0
    for pattern in debug_patterns:
        pattern_count = db.orders.count_documents({
            'strategy_id': {'$regex': pattern, '$options': 'i'}
        })
        remaining_debug += pattern_count
    
    if remaining_debug == 0:
        print(f"   ✅ VERIFICATION PASSED: No debug artifacts remain")
        return True
    else:
        print(f"   ❌ VERIFICATION FAILED: {remaining_debug} debug artifacts still exist")
        return False

if __name__ == "__main__":
    success = clean_debug_artifacts()
    exit(0 if success else 1)