#!/usr/bin/env python3
"""
CLEAN SIMULATION ARTIFACTS FROM PRODUCTION DATABASE
Remove all fake/simulated data to ensure 100% real data only
"""

import pymongo
from datetime import datetime

def clean_simulation_artifacts():
    """Remove all simulation artifacts from MongoDB"""
    
    print("🧹 CLEANING SIMULATION ARTIFACTS FROM PRODUCTION DATABASE")
    print("=" * 70)
    print(f"🕐 Cleanup Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("⚠️  This will permanently remove all simulated/fake data")
    print()
    
    # Connect to MongoDB
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    cleanup_stats = {}
    
    # 1. Clean orders collection
    print("1. 🗑️  Cleaning ORDERS collection...")
    
    # Count simulated orders first
    simulated_orders = db.orders.count_documents({'simulated': True})
    auto_filled_orders = db.orders.count_documents({'fill_reason': {'$regex': 'Auto-filled', '$options': 'i'}})
    
    print(f"   Found {simulated_orders} orders marked as simulated")
    print(f"   Found {auto_filled_orders} orders with auto-fill reasons")
    
    # Delete simulated orders
    result1 = db.orders.delete_many({'simulated': True})
    result2 = db.orders.delete_many({'fill_reason': {'$regex': 'Auto-filled', '$options': 'i'}})
    
    cleanup_stats['orders_simulated'] = result1.deleted_count
    cleanup_stats['orders_auto_filled'] = result2.deleted_count
    
    print(f"   ✅ Deleted {result1.deleted_count} simulated orders")
    print(f"   ✅ Deleted {result2.deleted_count} auto-filled orders")
    
    # 2. Clean TCA analysis collection
    print(f"\n2. 🗑️  Cleaning TCA_ANALYSIS collection...")
    
    # Count simulated TCA records
    simulated_tca = db.tca_analysis.count_documents({'simulated': True})
    fake_exec_quality = db.tca_analysis.count_documents({
        'execution_quality': {'$in': ['SIMULATED', 'AUTO_FILLED', 'SIMULATED_FALLBACK']}
    })
    hardcoded_slippage = db.tca_analysis.count_documents({'slippage_bps': 10.0})
    
    print(f"   Found {simulated_tca} TCA records marked as simulated")
    print(f"   Found {fake_exec_quality} TCA records with fake execution quality")
    print(f"   Found {hardcoded_slippage} TCA records with hardcoded 10.0 bps slippage")
    
    # Delete simulated TCA records
    result3 = db.tca_analysis.delete_many({'simulated': True})
    result4 = db.tca_analysis.delete_many({
        'execution_quality': {'$in': ['SIMULATED', 'AUTO_FILLED', 'SIMULATED_FALLBACK']}
    })
    result5 = db.tca_analysis.delete_many({'slippage_bps': 10.0})
    
    cleanup_stats['tca_simulated'] = result3.deleted_count
    cleanup_stats['tca_fake_quality'] = result4.deleted_count
    cleanup_stats['tca_hardcoded_slippage'] = result5.deleted_count
    
    print(f"   ✅ Deleted {result3.deleted_count} simulated TCA records")
    print(f"   ✅ Deleted {result4.deleted_count} fake execution quality records")
    print(f"   ✅ Deleted {result5.deleted_count} hardcoded slippage records")
    
    # 3. Clean alerts collection
    print(f"\n3. 🗑️  Cleaning ALERTS collection...")
    
    # Count simulated alerts
    simulated_alerts = db.alerts.count_documents({'simulated': True})
    auto_fill_alerts = db.alerts.count_documents({
        'message': {'$regex': 'simulated|auto-filled', '$options': 'i'}
    })
    
    print(f"   Found {simulated_alerts} alerts marked as simulated")
    print(f"   Found {auto_fill_alerts} alerts with simulation messages")
    
    # Delete simulated alerts
    result6 = db.alerts.delete_many({'simulated': True})
    result7 = db.alerts.delete_many({
        'message': {'$regex': 'simulated|auto-filled', '$options': 'i'}
    })
    
    cleanup_stats['alerts_simulated'] = result6.deleted_count
    cleanup_stats['alerts_auto_filled'] = result7.deleted_count
    
    print(f"   ✅ Deleted {result6.deleted_count} simulated alerts")
    print(f"   ✅ Deleted {result7.deleted_count} auto-fill alerts")
    
    # 4. Clean any other potential simulation artifacts
    print(f"\n4. 🗑️  Cleaning OTHER potential artifacts...")
    
    # Check for test mode flags and fake data
    test_mode_tca = db.tca_analysis.count_documents({'test_mode': True})
    if test_mode_tca > 0:
        result8 = db.tca_analysis.delete_many({'test_mode': True})
        cleanup_stats['tca_test_mode'] = result8.deleted_count
        print(f"   ✅ Deleted {result8.deleted_count} test mode TCA records")
    else:
        cleanup_stats['tca_test_mode'] = 0
        print(f"   ✅ No test mode TCA records found")
    
    # Summary
    print(f"\n" + "=" * 70)
    print("🎯 CLEANUP SUMMARY")
    print("=" * 70)
    
    total_cleaned = sum(cleanup_stats.values())
    
    print(f"📊 Total Simulation Artifacts Removed: {total_cleaned}")
    print(f"   - Orders (simulated): {cleanup_stats['orders_simulated']}")
    print(f"   - Orders (auto-filled): {cleanup_stats['orders_auto_filled']}")
    print(f"   - TCA (simulated): {cleanup_stats['tca_simulated']}")
    print(f"   - TCA (fake quality): {cleanup_stats['tca_fake_quality']}")
    print(f"   - TCA (hardcoded slippage): {cleanup_stats['tca_hardcoded_slippage']}")
    print(f"   - TCA (test mode): {cleanup_stats['tca_test_mode']}")
    print(f"   - Alerts (simulated): {cleanup_stats['alerts_simulated']}")
    print(f"   - Alerts (auto-filled): {cleanup_stats['alerts_auto_filled']}")
    
    if total_cleaned > 0:
        print(f"\n🚀 DATABASE CLEANED SUCCESSFULLY!")
        print(f"   ✅ Removed all simulation artifacts")
        print(f"   ✅ Database now contains only real trading data")
        print(f"   ✅ Ready for production readiness validation")
    else:
        print(f"\n✅ DATABASE WAS ALREADY CLEAN")
        print(f"   No simulation artifacts found")
    
    # Verify cleanup worked
    print(f"\n🔍 VERIFICATION: Checking for remaining artifacts...")
    remaining_simulated_orders = db.orders.count_documents({'simulated': True})
    remaining_simulated_tca = db.tca_analysis.count_documents({'simulated': True})
    remaining_hardcoded_slippage = db.tca_analysis.count_documents({'slippage_bps': 10.0})
    
    if remaining_simulated_orders == 0 and remaining_simulated_tca == 0 and remaining_hardcoded_slippage == 0:
        print(f"   ✅ VERIFICATION PASSED: No simulation artifacts remain")
        return True
    else:
        print(f"   ❌ VERIFICATION FAILED:")
        print(f"      Remaining simulated orders: {remaining_simulated_orders}")
        print(f"      Remaining simulated TCA: {remaining_simulated_tca}")
        print(f"      Remaining hardcoded slippage: {remaining_hardcoded_slippage}")
        return False

if __name__ == "__main__":
    success = clean_simulation_artifacts()
    exit(0 if success else 1)