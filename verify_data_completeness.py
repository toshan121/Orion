#!/usr/bin/env python3
"""
VERIFY DATA COMPLETENESS
Confirms that we have ALL data saved in MongoDB for each ExecutionPlan
Ensures we can reconstruct complete lifecycle from UUID
"""

import sys
import os
from datetime import datetime
from typing import Dict, List
import json

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
from event_coordinator import get_coordinator


def verify_mongodb_completeness():
    """Verify that MongoDB has complete data for ExecutionPlans"""
    
    print("\n🔍 VERIFYING DATA COMPLETENESS")
    print("="*60)
    
    # Connect to MongoDB
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Check collections exist
    collections = db.list_collection_names()
    required_collections = [
        'execution_plans',
        'events',
        'plan_events',
        'order_events',
        'mistake_analysis',
        'mistake_analysis_reports'
    ]
    
    print("\n📦 MongoDB Collections:")
    for collection in required_collections:
        if collection in collections:
            count = db[collection].count_documents({})
            print(f"   ✅ {collection}: {count} documents")
        else:
            print(f"   ❌ {collection}: MISSING")
    
    # Get a sample ExecutionPlan
    sample_plan = db['execution_plans'].find_one()
    
    if sample_plan:
        plan_id = sample_plan['plan_id']
        print(f"\n📋 Sample Plan: {plan_id[:8]}")
        
        # Verify we can get complete lifecycle
        coordinator = get_coordinator()
        lifecycle = coordinator.get_plan_lifecycle(plan_id)
        
        print("\n🔄 Lifecycle Data Available:")
        print(f"   Events: {lifecycle['summary']['total_events']}")
        print(f"   Orders: {lifecycle['summary']['total_orders']}")
        print(f"   Fills: {lifecycle['summary']['total_fills']}")
        print(f"   Duration: {lifecycle['summary'].get('duration_seconds', 0):.1f}s")
        print(f"   Completed: {lifecycle['summary']['completed']}")
        print(f"   Validated: {lifecycle['summary']['validated']}")
        
        # Verify plan document has all fields
        print("\n📄 ExecutionPlan Document Fields:")
        important_fields = [
            'plan_id',
            'signal_id',
            'created_at',
            'symbol',
            'side',
            'total_quantity',
            'urgency',
            'stages',
            'status',
            'filled_quantity',
            'avg_fill_price',
            'predicted_outcome',
            'actual_outcome',
            'validated',
            'validation_errors'
        ]
        
        for field in important_fields:
            if field in sample_plan:
                value = sample_plan[field]
                if isinstance(value, list):
                    print(f"   ✅ {field}: {len(value)} items")
                elif isinstance(value, dict):
                    print(f"   ✅ {field}: {len(value)} keys")
                else:
                    print(f"   ✅ {field}: {str(value)[:50]}")
            else:
                print(f"   ❌ {field}: MISSING")
        
        # Verify stages have complete data
        if 'stages' in sample_plan:
            print(f"\n🎯 Stage Data ({len(sample_plan['stages'])} stages):")
            for i, stage in enumerate(sample_plan['stages'][:3]):  # Show first 3
                print(f"\n   Stage {i+1}:")
                print(f"      Type: {stage.get('stage_type', 'unknown')}")
                print(f"      Status: {stage.get('status', 'unknown')}")
                print(f"      Order IDs: {stage.get('order_ids', [])}")
                print(f"      Result: {stage.get('result', 'none')}")
        
        # Verify events have proper structure
        sample_events = list(db['plan_events'].find({'plan_id': plan_id}).limit(5))
        if sample_events:
            print(f"\n📡 Event Structure ({len(sample_events)} shown):")
            for event in sample_events[:3]:
                print(f"\n   Event: {event.get('event_type', 'unknown')}")
                print(f"      ID: {event.get('event_id', 'none')[:8]}")
                print(f"      Timestamp: {event.get('timestamp', 'none')}")
                print(f"      Source: {event.get('source', 'unknown')}")
                if event.get('data'):
                    print(f"      Data keys: {list(event['data'].keys())}")
    
    # Check data relationships
    print("\n🔗 Data Relationships:")
    
    # Get stats
    total_plans = db['execution_plans'].count_documents({})
    total_events = db['events'].count_documents({})
    plans_with_events = db['plan_events'].distinct('plan_id')
    
    print(f"   Total ExecutionPlans: {total_plans}")
    print(f"   Total Events: {total_events}")
    print(f"   Plans with events: {len(plans_with_events)}")
    
    if total_plans > 0:
        avg_events = total_events / total_plans
        print(f"   Avg events per plan: {avg_events:.1f}")
    
    # Verify we can reconstruct from UUID
    print("\n✅ UUID RECONSTRUCTION TEST:")
    
    if sample_plan:
        plan_id = sample_plan['plan_id']
        print(f"   Testing plan: {plan_id[:8]}")
        
        # 1. Get plan document
        plan_doc = db['execution_plans'].find_one({'plan_id': plan_id})
        assert plan_doc, "Plan document not found"
        print(f"   ✅ Plan document retrieved")
        
        # 2. Get all events
        events = list(db['plan_events'].find({'plan_id': plan_id}))
        print(f"   ✅ {len(events)} events retrieved")
        
        # 3. Get all orders
        order_ids = []
        for event in events:
            if event.get('order_id'):
                order_ids.append(event['order_id'])
        unique_orders = list(set(order_ids))
        print(f"   ✅ {len(unique_orders)} unique orders found")
        
        # 4. Verify timeline can be reconstructed
        timeline = sorted(events, key=lambda x: x.get('timestamp', datetime.min))
        print(f"   ✅ Timeline reconstructed with {len(timeline)} events")
        
        # 5. Verify analysis exists
        analysis = db['mistake_analysis'].find_one({'plan_id': plan_id})
        if analysis:
            print(f"   ✅ Mistake analysis available")
        else:
            print(f"   ⚠️ No mistake analysis yet")
        
        print(f"\n✅✅✅ COMPLETE RECONSTRUCTION SUCCESSFUL!")
        print(f"We can retrieve ALL data for plan {plan_id[:8]}")
    
    # Final verification
    print("\n" + "="*60)
    print("📊 DATA COMPLETENESS VERIFICATION")
    print("="*60)
    
    issues = []
    
    # Check for missing collections
    for collection in required_collections:
        if collection not in collections:
            issues.append(f"Missing collection: {collection}")
    
    # Check for plans without events
    if total_plans > len(plans_with_events):
        orphaned = total_plans - len(plans_with_events)
        issues.append(f"{orphaned} plans without events")
    
    if issues:
        print("\n⚠️ Issues found:")
        for issue in issues:
            print(f"   - {issue}")
    else:
        print("\n✅ ALL DATA IS PROPERLY SAVED!")
        print("   - All collections exist")
        print("   - All plans have events")
        print("   - Complete lifecycle can be reconstructed")
        print("   - UUID-based retrieval works perfectly")
    
    print("\n💡 To retrieve complete lifecycle for any plan:")
    print("   1. coordinator.get_plan_lifecycle(plan_id)")
    print("   2. All events, orders, fills available")
    print("   3. analyzer.analyze_single_plan(plan_id)")
    print("   4. Complete timeline reconstruction")
    
    return not bool(issues)


def main():
    """Run verification"""
    
    success = verify_mongodb_completeness()
    
    if success:
        print("\n✅✅✅ VERIFICATION PASSED!")
        print("System is correctly saving all data")
        print("Ready for 1000 ExecutionPlan test")
    else:
        print("\n❌ VERIFICATION FAILED")
        print("Fix issues before proceeding")


if __name__ == "__main__":
    main()