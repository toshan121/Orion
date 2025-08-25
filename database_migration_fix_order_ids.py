#!/usr/bin/env python3
"""
DATABASE MIGRATION: Fix Missing order_id Fields
This script fixes the critical issue where 318 orders are missing the order_id field.
"""

import pymongo
from datetime import datetime
import uuid

def fix_missing_order_ids():
    """Fix orders that are missing order_id field"""
    
    # Connect to database
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    print("🔧 STARTING DATABASE MIGRATION: Fix Missing order_id Fields")
    print("=" * 70)
    
    # Find all orders missing order_id field
    missing_order_id_query = {'order_id': {'$exists': False}}
    orders_missing_id = list(db.orders.find(missing_order_id_query))
    
    print(f"📊 Found {len(orders_missing_id)} orders missing order_id field")
    
    if len(orders_missing_id) == 0:
        print("✅ No orders missing order_id field - migration not needed")
        return True
    
    # Fix each order by adding a unique order_id
    fixed_count = 0
    errors = []
    
    for i, order in enumerate(orders_missing_id):
        try:
            # Generate a unique order_id based on existing data or create new one
            if 'trace_id' in order and order['trace_id']:
                # Use trace_id as basis if available
                new_order_id = order['trace_id']
            elif 'timestamp' in order:
                # Create order_id from timestamp and index
                timestamp_str = str(order['timestamp']).replace('-', '').replace(':', '').replace('.', '')[:15]
                new_order_id = f"migrated-{timestamp_str}-{i}"
            else:
                # Fallback: create completely new order_id
                new_order_id = f"migrated-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{i}"
            
            # Update the order with the new order_id
            result = db.orders.update_one(
                {'_id': order['_id']},
                {'$set': {'order_id': new_order_id, 'migrated': True, 'migration_date': datetime.now()}}
            )
            
            if result.modified_count == 1:
                fixed_count += 1
                if fixed_count % 50 == 0:
                    print(f"   🔄 Progress: Fixed {fixed_count}/{len(orders_missing_id)} orders")
            else:
                errors.append(f"Failed to update order {order.get('_id')}")
                
        except Exception as e:
            errors.append(f"Error processing order {order.get('_id')}: {str(e)}")
    
    print(f"\n✅ Migration completed:")
    print(f"   Fixed: {fixed_count} orders")
    print(f"   Errors: {len(errors)}")
    
    if errors:
        print(f"\n❌ Errors encountered:")
        for error in errors[:10]:  # Show first 10 errors
            print(f"   • {error}")
        if len(errors) > 10:
            print(f"   • ... and {len(errors) - 10} more errors")
    
    # Verify the fix
    remaining_missing = db.orders.count_documents({'order_id': {'$exists': False}})
    print(f"\n🔍 Verification: {remaining_missing} orders still missing order_id")
    
    if remaining_missing == 0:
        print("🎉 SUCCESS: All orders now have order_id field!")
        return True
    else:
        print(f"⚠️ WARNING: {remaining_missing} orders still need fixing")
        return False

def cleanup_orphaned_risk_checks():
    """Clean up orphaned risk checks that don't have corresponding orders"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    print("\n🔧 CLEANING UP ORPHANED RISK CHECKS")
    print("=" * 50)
    
    # Get all unique order_ids from orders collection
    order_ids = set([doc['order_id'] for doc in db.orders.find({}, {'order_id': 1}) if 'order_id' in doc])
    print(f"📊 Found {len(order_ids)} valid order_ids in orders collection")
    
    # Get all risk checks
    risk_checks = list(db.risk_checks.find({}, {'order_id': 1}))
    print(f"📊 Found {len(risk_checks)} risk check records")
    
    # Find orphaned risk checks
    orphaned_risk_checks = []
    for risk_check in risk_checks:
        if 'order_id' in risk_check and risk_check['order_id'] not in order_ids:
            orphaned_risk_checks.append(risk_check['_id'])
    
    print(f"📊 Found {len(orphaned_risk_checks)} orphaned risk checks")
    
    if len(orphaned_risk_checks) == 0:
        print("✅ No orphaned risk checks found")
        return True
    
    # Delete orphaned risk checks in batches
    batch_size = 100
    deleted_count = 0
    
    for i in range(0, len(orphaned_risk_checks), batch_size):
        batch = orphaned_risk_checks[i:i+batch_size]
        result = db.risk_checks.delete_many({'_id': {'$in': batch}})
        deleted_count += result.deleted_count
        
        if deleted_count % 500 == 0:
            print(f"   🔄 Progress: Deleted {deleted_count}/{len(orphaned_risk_checks)} orphaned records")
    
    print(f"✅ Cleanup completed: Deleted {deleted_count} orphaned risk checks")
    
    # Verify cleanup
    remaining_orphaned = 0
    for risk_check in db.risk_checks.find({}, {'order_id': 1}):
        if 'order_id' in risk_check and risk_check['order_id'] not in order_ids:
            remaining_orphaned += 1
    
    print(f"🔍 Verification: {remaining_orphaned} orphaned risk checks remaining")
    return remaining_orphaned == 0

def add_missing_database_indexes():
    """Add missing database indexes for performance"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    print("\n🔧 ADDING MISSING DATABASE INDEXES")
    print("=" * 40)
    
    # Define indexes to add for each collection
    indexes_to_add = {
        'orders': [
            ('order_id', 1),
            ('timestamp', -1),
            ('symbol', 1),
            ('status', 1)
        ],
        'signals': [
            ('order_id', 1),
            ('timestamp', -1),
            ('symbol', 1),
            ('strategy_id', 1)
        ],
        'risk_checks': [
            ('order_id', 1),
            ('timestamp', -1),
            ('symbol', 1)
        ],
        'order_fills': [
            ('order_id', 1),
            ('timestamp', -1),
            ('symbol', 1)
        ]
    }
    
    indexes_added = 0
    
    for collection_name, indexes in indexes_to_add.items():
        if collection_name in db.list_collection_names():
            collection = db[collection_name]
            
            # Get existing indexes
            existing_indexes = set([idx['name'] for idx in collection.list_indexes()])
            
            print(f"\n📁 Collection: {collection_name}")
            print(f"   Existing indexes: {len(existing_indexes)}")
            
            for field, direction in indexes:
                index_name = f"{field}_{direction}"
                
                if index_name not in existing_indexes:
                    try:
                        collection.create_index([(field, direction)], name=index_name)
                        print(f"   ✅ Added index: {index_name}")
                        indexes_added += 1
                    except Exception as e:
                        print(f"   ❌ Failed to add index {index_name}: {str(e)}")
                else:
                    print(f"   ⚪ Index already exists: {index_name}")
    
    print(f"\n✅ Index creation completed: Added {indexes_added} new indexes")
    return True

if __name__ == "__main__":
    print("🚀 ORION DATABASE MIGRATION & CLEANUP")
    print("=" * 80)
    
    success = True
    
    # Step 1: Fix missing order_id fields
    try:
        if not fix_missing_order_ids():
            success = False
    except Exception as e:
        print(f"❌ Error in order_id migration: {str(e)}")
        success = False
    
    # Step 2: Clean up orphaned risk checks
    try:
        if not cleanup_orphaned_risk_checks():
            success = False
    except Exception as e:
        print(f"❌ Error in risk check cleanup: {str(e)}")
        success = False
    
    # Step 3: Add missing indexes
    try:
        if not add_missing_database_indexes():
            success = False
    except Exception as e:
        print(f"❌ Error adding indexes: {str(e)}")
        success = False
    
    print(f"\n{'='*80}")
    if success:
        print("🎉 DATABASE MIGRATION COMPLETED SUCCESSFULLY!")
        print("   All critical data integrity issues have been resolved")
    else:
        print("⚠️ DATABASE MIGRATION COMPLETED WITH ISSUES")
        print("   Some problems may require manual intervention")
    
    exit(0 if success else 1)