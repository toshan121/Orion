#!/usr/bin/env python3
"""
PLAN VERIFIER
Manually and automatically verify ALL data for each ExecutionPlan
Pull everything by UUID and confirm integrity
"""

import sys
import os
from typing import Dict, List, Any
from datetime import datetime
import json

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from event_coordinator import EventCoordinator
from execution_engine import ExecutionEngine
import redis
from pymongo import MongoClient

class PlanVerifier:
    """
    Comprehensive verification system for ExecutionPlans
    Both manual inspection and automated error detection
    """
    
    def __init__(self):
        self.coordinator = EventCoordinator()
        # Use authenticated MongoDB connection from .env
        mongo_uri = os.environ.get('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        self.mongo_client = MongoClient(mongo_uri)
        self.db = self.mongo_client['orion']
        self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        
        # Collections to check
        self.collections_to_verify = [
            'execution_plans',
            'plan_events', 
            'events',
            'orders',
            'fills'
        ]
        
        # Error tracking
        self.verification_errors = []
        self.data_inconsistencies = []
    
    def verify_plan_complete(self, plan_id: str, verbose: bool = True) -> Dict:
        """
        COMPLETE VERIFICATION OF A PLAN BY UUID
        Pull ALL data and verify integrity
        """
        
        print(f"\n{'='*60}")
        print(f"🔍 VERIFYING PLAN: {plan_id[:8]}...")
        print(f"{'='*60}")
        
        verification = {
            'plan_id': plan_id,
            'timestamp': datetime.now().isoformat(),
            'checks_passed': [],
            'checks_failed': [],
            'data_found': {},
            'integrity_score': 0,
            'errors': [],
            'warnings': []
        }
        
        # 1. GET EXECUTION PLAN FROM MONGODB
        print(f"\n1️⃣ Checking ExecutionPlan in MongoDB...")
        plan_doc = self.db.execution_plans.find_one({'plan_id': plan_id})
        
        if plan_doc:
            print(f"   ✅ Found ExecutionPlan document")
            verification['checks_passed'].append('plan_document_exists')
            verification['data_found']['execution_plan'] = {
                'symbol': plan_doc.get('symbol'),
                'side': plan_doc.get('side'),
                'quantity': plan_doc.get('total_quantity'),
                'filled': plan_doc.get('filled_quantity', 0),
                'status': plan_doc.get('status'),
                'validated': plan_doc.get('validated', False)
            }
            
            if verbose:
                print(f"   📊 Plan Details:")
                print(f"      Symbol: {plan_doc.get('symbol')}")
                print(f"      Side: {plan_doc.get('side')}")
                print(f"      Quantity: {plan_doc.get('total_quantity')}")
                print(f"      Filled: {plan_doc.get('filled_quantity', 0)}")
                print(f"      Status: {plan_doc.get('status')}")
                print(f"      Validated: {plan_doc.get('validated', False)}")
        else:
            print(f"   ❌ ExecutionPlan document NOT FOUND")
            verification['checks_failed'].append('plan_document_missing')
            verification['errors'].append('ExecutionPlan document not in MongoDB')
        
        # 2. GET COMPLETE LIFECYCLE
        print(f"\n2️⃣ Getting complete lifecycle...")
        lifecycle = self.coordinator.get_plan_lifecycle(plan_id)
        
        if lifecycle['events']:
            print(f"   ✅ Found {len(lifecycle['events'])} events")
            verification['checks_passed'].append('events_exist')
            verification['data_found']['event_count'] = len(lifecycle['events'])
            
            if verbose:
                print(f"   📊 Event Breakdown:")
                event_types = {}
                for event in lifecycle['events']:
                    evt_type = event.get('event_type', 'unknown')
                    event_types[evt_type] = event_types.get(evt_type, 0) + 1
                
                for evt_type, count in sorted(event_types.items()):
                    print(f"      {evt_type}: {count}")
        else:
            print(f"   ⚠️ No events found")
            verification['warnings'].append('No events recorded')
        
        # 3. CHECK ORDERS
        print(f"\n3️⃣ Checking orders...")
        if lifecycle['orders']:
            print(f"   ✅ Found {len(lifecycle['orders'])} orders")
            verification['checks_passed'].append('orders_exist')
            verification['data_found']['order_count'] = len(lifecycle['orders'])
            
            # Verify each order
            for order_id in lifecycle['orders']:
                order_doc = self.db.orders.find_one({'order_id': order_id})
                if order_doc:
                    print(f"      ✅ Order {order_id}: Found in DB")
                else:
                    print(f"      ❌ Order {order_id}: NOT in DB")
                    verification['errors'].append(f"Order {order_id} missing from DB")
        else:
            print(f"   ⚠️ No orders found")
            verification['warnings'].append('No orders placed')
        
        # 4. CHECK FILLS
        print(f"\n4️⃣ Checking fills...")
        if lifecycle['fills']:
            print(f"   ✅ Found {len(lifecycle['fills'])} fills")
            verification['checks_passed'].append('fills_exist')
            verification['data_found']['fill_count'] = len(lifecycle['fills'])
            
            total_filled = 0
            for fill in lifecycle['fills']:
                qty = fill.get('data', {}).get('quantity', 0)
                price = fill.get('data', {}).get('price', 0)
                total_filled += qty
                print(f"      Fill: {qty} @ ${price:.2f}")
            
            verification['data_found']['total_filled_qty'] = total_filled
        else:
            print(f"   ⚠️ No fills found")
            if plan_doc and plan_doc.get('filled_quantity', 0) > 0:
                print(f"   ❌ INCONSISTENCY: Plan shows filled but no fill events!")
                verification['errors'].append('Fill quantity mismatch')
        
        # 5. CHECK REDIS DATA
        print(f"\n5️⃣ Checking Redis data...")
        redis_stats = self.redis_client.hgetall(f'orion:plan:{plan_id}:stats')
        
        if redis_stats:
            print(f"   ✅ Found Redis stats")
            verification['checks_passed'].append('redis_stats_exist')
            verification['data_found']['redis_stats'] = redis_stats
            
            if verbose:
                print(f"   📊 Redis Stats:")
                for key, value in redis_stats.items():
                    print(f"      {key}: {value}")
        else:
            print(f"   ⚠️ No Redis stats")
            verification['warnings'].append('No Redis stats found')
        
        # 6. VERIFY DATA CONSISTENCY
        print(f"\n6️⃣ Verifying data consistency...")
        consistency_errors = self._check_consistency(plan_doc, lifecycle, redis_stats)
        
        if not consistency_errors:
            print(f"   ✅ All data consistent")
            verification['checks_passed'].append('data_consistent')
        else:
            print(f"   ❌ Found {len(consistency_errors)} inconsistencies:")
            for error in consistency_errors:
                print(f"      - {error}")
                verification['errors'].append(error)
            verification['checks_failed'].append('data_inconsistent')
        
        # 7. CHECK FOR ORPHANED DATA
        print(f"\n7️⃣ Checking for orphaned data...")
        orphans = self._check_orphaned_data(plan_id)
        
        if not orphans:
            print(f"   ✅ No orphaned data")
            verification['checks_passed'].append('no_orphans')
        else:
            print(f"   ⚠️ Found orphaned data:")
            for orphan in orphans:
                print(f"      - {orphan}")
                verification['warnings'].append(f"Orphaned: {orphan}")
        
        # 8. CALCULATE INTEGRITY SCORE
        total_checks = len(verification['checks_passed']) + len(verification['checks_failed'])
        if total_checks > 0:
            verification['integrity_score'] = (len(verification['checks_passed']) / total_checks) * 100
        
        # 9. FINAL VERDICT
        print(f"\n{'='*60}")
        print(f"📊 VERIFICATION COMPLETE")
        print(f"{'='*60}")
        print(f"✅ Checks Passed: {len(verification['checks_passed'])}")
        print(f"❌ Checks Failed: {len(verification['checks_failed'])}")
        print(f"⚠️ Warnings: {len(verification['warnings'])}")
        print(f"🎯 Integrity Score: {verification['integrity_score']:.1f}%")
        
        if verification['integrity_score'] == 100:
            print(f"\n✅ PLAN FULLY VERIFIED - ALL DATA INTACT")
        elif verification['integrity_score'] >= 80:
            print(f"\n⚠️ PLAN MOSTLY VERIFIED - MINOR ISSUES")
        else:
            print(f"\n❌ PLAN VERIFICATION FAILED - MAJOR ISSUES")
        
        # Save verification result
        self.db.plan_verifications.insert_one(verification)
        
        return verification
    
    def _check_consistency(self, plan_doc: Dict, lifecycle: Dict, redis_stats: Dict) -> List[str]:
        """Check for data consistency across all sources"""
        errors = []
        
        if not plan_doc:
            return errors
        
        # Check fill quantity consistency
        plan_filled = plan_doc.get('filled_quantity', 0)
        event_filled = sum(f.get('data', {}).get('quantity', 0) for f in lifecycle['fills'])
        
        if abs(plan_filled - event_filled) > 0.01:  # Allow small rounding differences
            errors.append(f"Fill quantity mismatch: Plan shows {plan_filled}, events show {event_filled}")
        
        # Check order count consistency
        plan_orders = len([s for s in plan_doc.get('stages', []) for o in s.get('order_ids', [])])
        lifecycle_orders = len(lifecycle['orders'])
        
        if plan_orders != lifecycle_orders:
            errors.append(f"Order count mismatch: Plan shows {plan_orders}, lifecycle shows {lifecycle_orders}")
        
        # Check Redis consistency
        if redis_stats:
            redis_fills = int(redis_stats.get('fills', 0))
            event_fills = len(lifecycle['fills'])
            
            if redis_fills != event_fills:
                errors.append(f"Redis fill count mismatch: Redis shows {redis_fills}, events show {event_fills}")
        
        return errors
    
    def _check_orphaned_data(self, plan_id: str) -> List[str]:
        """Check for orphaned data that should be cleaned up"""
        orphans = []
        
        # Check for events without plan
        orphan_events = self.db.plan_events.count_documents({
            'plan_id': {'$exists': False}
        })
        if orphan_events > 0:
            orphans.append(f"{orphan_events} events without plan_id")
        
        # Check for orders without plan reference
        plan_order_ids = []
        plan_doc = self.db.execution_plans.find_one({'plan_id': plan_id})
        if plan_doc:
            for stage in plan_doc.get('stages', []):
                plan_order_ids.extend(stage.get('order_ids', []))
        
        # Check if all orders are accounted for
        for order_id in plan_order_ids:
            order_doc = self.db.orders.find_one({'order_id': order_id})
            if not order_doc:
                orphans.append(f"Order {order_id} referenced but not found")
        
        return orphans
    
    def verify_batch(self, plan_ids: List[str]) -> Dict:
        """Verify a batch of plans"""
        
        print(f"\n{'='*60}")
        print(f"🔍 BATCH VERIFICATION")
        print(f"{'='*60}")
        print(f"Verifying {len(plan_ids)} plans...")
        
        results = {
            'total': len(plan_ids),
            'fully_verified': 0,
            'partially_verified': 0,
            'failed': 0,
            'errors': [],
            'avg_integrity': 0
        }
        
        integrity_scores = []
        
        for i, plan_id in enumerate(plan_ids, 1):
            print(f"\n[{i}/{len(plan_ids)}] Verifying {plan_id[:8]}...")
            
            try:
                verification = self.verify_plan_complete(plan_id, verbose=False)
                
                integrity = verification['integrity_score']
                integrity_scores.append(integrity)
                
                if integrity == 100:
                    results['fully_verified'] += 1
                    print(f"   ✅ Fully verified (100%)")
                elif integrity >= 80:
                    results['partially_verified'] += 1
                    print(f"   ⚠️ Partially verified ({integrity:.0f}%)")
                else:
                    results['failed'] += 1
                    print(f"   ❌ Failed verification ({integrity:.0f}%)")
                    results['errors'].extend(verification['errors'])
                
            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"Error verifying {plan_id}: {str(e)}")
                print(f"   ❌ Error: {e}")
        
        if integrity_scores:
            results['avg_integrity'] = sum(integrity_scores) / len(integrity_scores)
        
        print(f"\n{'='*60}")
        print(f"📊 BATCH RESULTS")
        print(f"{'='*60}")
        print(f"✅ Fully Verified: {results['fully_verified']}/{results['total']}")
        print(f"⚠️ Partially Verified: {results['partially_verified']}/{results['total']}")
        print(f"❌ Failed: {results['failed']}/{results['total']}")
        print(f"🎯 Average Integrity: {results['avg_integrity']:.1f}%")
        
        if results['errors']:
            print(f"\n❌ Top Errors:")
            for error in results['errors'][:5]:
                print(f"   - {error}")
        
        return results
    
    def automated_error_detection(self, plan_id: str) -> List[Dict]:
        """
        AUTOMATED ERROR DETECTION SYSTEM
        Detects various error patterns automatically
        """
        
        errors_detected = []
        
        # Get all data
        plan_doc = self.db.execution_plans.find_one({'plan_id': plan_id})
        lifecycle = self.coordinator.get_plan_lifecycle(plan_id)
        
        # Pattern 1: Order placed but no status updates
        for order_id in lifecycle['orders']:
            order_events = [e for e in lifecycle['events'] if e.get('order_id') == order_id]
            if len(order_events) < 2:  # Should have at least placed and status
                errors_detected.append({
                    'type': 'MISSING_ORDER_STATUS',
                    'severity': 'HIGH',
                    'details': f'Order {order_id} has no status updates'
                })
        
        # Pattern 2: Plan completed but no fills
        if plan_doc:
            if plan_doc.get('status') == 'completed' and plan_doc.get('filled_quantity', 0) == 0:
                errors_detected.append({
                    'type': 'COMPLETED_WITHOUT_FILLS',
                    'severity': 'HIGH',
                    'details': 'Plan marked completed but no fills recorded'
                })
        
        # Pattern 3: Validation failed without errors
        if plan_doc and not plan_doc.get('validated') and not plan_doc.get('validation_errors'):
            errors_detected.append({
                'type': 'VALIDATION_FAILURE_NO_REASON',
                'severity': 'MEDIUM',
                'details': 'Validation failed but no errors recorded'
            })
        
        # Pattern 4: Time gaps in execution
        if lifecycle['timeline']:
            for i in range(1, len(lifecycle['timeline'])):
                prev_time = lifecycle['timeline'][i-1]['time']
                curr_time = lifecycle['timeline'][i]['time']
                gap = (curr_time - prev_time).total_seconds()
                
                if gap > 60:  # More than 1 minute gap
                    errors_detected.append({
                        'type': 'EXECUTION_GAP',
                        'severity': 'LOW',
                        'details': f'{gap:.0f}s gap between events'
                    })
        
        # Pattern 5: Duplicate events
        event_hashes = set()
        for event in lifecycle['events']:
            event_hash = f"{event.get('event_type')}_{event.get('order_id', '')}_{event.get('timestamp')}"
            if event_hash in event_hashes:
                errors_detected.append({
                    'type': 'DUPLICATE_EVENT',
                    'severity': 'MEDIUM',
                    'details': f'Duplicate event: {event.get("event_type")}'
                })
            event_hashes.add(event_hash)
        
        return errors_detected


def main():
    """Test the verifier"""
    
    verifier = PlanVerifier()
    
    # Get recent plans to verify
    engine = ExecutionEngine()
    recent_plans = list(engine.execution_plans_collection.find().sort('_id', -1).limit(3))
    
    if recent_plans:
        print(f"\n🔍 Found {len(recent_plans)} recent plans to verify")
        
        # Verify each plan individually with full details
        for plan in recent_plans[:1]:  # Just the most recent one in detail
            plan_id = plan['plan_id']
            verification = verifier.verify_plan_complete(plan_id, verbose=True)
            
            # Run automated error detection
            print(f"\n🤖 Running automated error detection...")
            auto_errors = verifier.automated_error_detection(plan_id)
            
            if auto_errors:
                print(f"   ⚠️ Detected {len(auto_errors)} potential issues:")
                for error in auto_errors:
                    print(f"      [{error['severity']}] {error['type']}: {error['details']}")
            else:
                print(f"   ✅ No automated errors detected")
        
        # Batch verify all
        if len(recent_plans) > 1:
            plan_ids = [p['plan_id'] for p in recent_plans]
            batch_results = verifier.verify_batch(plan_ids)
    else:
        print("No plans found to verify")


if __name__ == "__main__":
    main()