#!/usr/bin/env python3
"""
LIFECYCLE MONITOR
Tracks all orders to ensure proper lifecycle completion
Provides crash recovery and orphan detection
"""

import sys
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient


class LifecycleMonitor:
    """
    Monitors order lifecycles and ensures proper cleanup
    Maintains persistent state for crash recovery
    """
    
    def __init__(self, state_file: str = "lifecycle_state.json"):
        self.state_file = Path(state_file)
        self.et_tz = ZoneInfo("America/New_York")
        
        # Load or initialize state
        self.state = self._load_state()
        
        # Track active lifecycles
        self.active_plans = {}  # plan_id -> plan details
        self.order_lifecycles = {}  # order_id -> lifecycle info
        
    def _load_state(self) -> Dict:
        """Load persistent state from file"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        
        return {
            'active_orders': {},
            'completed_orders': {},
            'orphaned_orders': [],
            'last_check': None
        }
    
    def _save_state(self):
        """Save state to file for crash recovery"""
        with open(self.state_file, 'w') as f:
            json.dump(self.state, f, indent=2, default=str)
    
    def register_plan(self, plan_id: str, plan: Dict):
        """Register a new execution plan"""
        self.active_plans[plan_id] = {
            'plan': plan,
            'start_time': datetime.now(self.et_tz),
            'max_duration': plan.get('max_duration', 600),
            'orders': [],
            'status': 'ACTIVE'
        }
        
        self.state['active_orders'][plan_id] = {
            'symbol': plan.get('symbol'),
            'side': plan.get('side'),
            'quantity': plan.get('quantity'),
            'start_time': datetime.now(self.et_tz).isoformat(),
            'orders': []
        }
        
        self._save_state()
        
    def register_order(self, plan_id: str, order_id: int, details: Dict):
        """Register an order as part of a plan"""
        lifecycle = {
            'order_id': order_id,
            'plan_id': plan_id,
            'symbol': details.get('symbol'),
            'side': details.get('side'),
            'quantity': details.get('quantity'),
            'price': details.get('price'),
            'created_at': datetime.now(self.et_tz),
            'max_lifetime': details.get('max_lifetime', 300),  # 5 min default
            'status': 'PENDING',
            'filled': 0,
            'cancelled': False
        }
        
        self.order_lifecycles[order_id] = lifecycle
        
        # Update plan
        if plan_id in self.active_plans:
            self.active_plans[plan_id]['orders'].append(order_id)
        
        # Update persistent state
        if plan_id in self.state['active_orders']:
            self.state['active_orders'][plan_id]['orders'].append(order_id)
        
        self._save_state()
        
    def update_order_status(self, order_id: int, status: str, filled: float = 0):
        """Update order status in lifecycle"""
        if order_id in self.order_lifecycles:
            lifecycle = self.order_lifecycles[order_id]
            lifecycle['status'] = status
            lifecycle['filled'] = filled
            lifecycle['last_update'] = datetime.now(self.et_tz)
            
            # Check if complete
            if status in ['Filled', 'Cancelled', 'Inactive']:
                lifecycle['completed_at'] = datetime.now(self.et_tz)
                self._complete_order(order_id)
    
    def _complete_order(self, order_id: int):
        """Mark order as complete"""
        if order_id in self.order_lifecycles:
            lifecycle = self.order_lifecycles[order_id]
            plan_id = lifecycle['plan_id']
            
            # Move to completed
            self.state['completed_orders'][str(order_id)] = {
                'plan_id': plan_id,
                'completed_at': datetime.now(self.et_tz).isoformat(),
                'status': lifecycle['status'],
                'filled': lifecycle['filled']
            }
            
            # Remove from active
            if plan_id in self.state['active_orders']:
                orders = self.state['active_orders'][plan_id].get('orders', [])
                if order_id in orders:
                    orders.remove(order_id)
            
            self._save_state()
    
    def check_orphans(self, client: IBClient) -> List[int]:
        """Check for orphaned orders that need cleanup"""
        orphans = []
        now = datetime.now(self.et_tz)
        
        # Check all tracked orders
        for order_id, lifecycle in self.order_lifecycles.items():
            if lifecycle['status'] not in ['Filled', 'Cancelled', 'Inactive']:
                # Check age
                age = (now - lifecycle['created_at']).total_seconds()
                
                if age > lifecycle['max_lifetime']:
                    # This order has exceeded its lifetime
                    orphans.append(order_id)
                    print(f"⚠️ Orphan detected: Order {order_id} (age: {age:.0f}s)")
        
        # Check IB for any untracked orders
        if client and client.order_statuses:
            for order_id, status in client.order_statuses.items():
                if status.get('status') in ['PreSubmitted', 'Submitted']:
                    if order_id not in self.order_lifecycles:
                        # Untracked order found
                        orphans.append(order_id)
                        print(f"⚠️ Untracked order found: {order_id}")
        
        # Record orphans
        self.state['orphaned_orders'] = list(set(self.state['orphaned_orders'] + orphans))
        self._save_state()
        
        return orphans
    
    def cleanup_orphans(self, client: IBClient, orphans: List[int]) -> Dict:
        """Cancel orphaned orders"""
        results = {
            'cancelled': [],
            'failed': []
        }
        
        for order_id in orphans:
            try:
                client.cancel_order(order_id)
                results['cancelled'].append(order_id)
                print(f"   ✅ Cancelled orphan order {order_id}")
                
                # Update lifecycle
                if order_id in self.order_lifecycles:
                    self.order_lifecycles[order_id]['status'] = 'Cancelled'
                    self.order_lifecycles[order_id]['cancelled'] = True
                    self._complete_order(order_id)
            except Exception as e:
                results['failed'].append((order_id, str(e)))
                print(f"   ❌ Failed to cancel {order_id}: {e}")
        
        return results
    
    def check_plan_completion(self, plan_id: str) -> bool:
        """Check if a plan has completed its lifecycle"""
        if plan_id not in self.active_plans:
            return True
        
        plan_info = self.active_plans[plan_id]
        now = datetime.now(self.et_tz)
        
        # Check timeout
        age = (now - plan_info['start_time']).total_seconds()
        if age > plan_info['max_duration']:
            print(f"⏱️ Plan {plan_id} exceeded max duration ({plan_info['max_duration']}s)")
            return True
        
        # Check if all orders complete
        all_complete = True
        for order_id in plan_info['orders']:
            if order_id in self.order_lifecycles:
                lifecycle = self.order_lifecycles[order_id]
                if lifecycle['status'] not in ['Filled', 'Cancelled', 'Inactive']:
                    all_complete = False
                    break
        
        return all_complete
    
    def complete_plan(self, plan_id: str, result: Dict):
        """Mark execution plan as complete and print MongoDB document"""
        
        if plan_id not in self.active_plans:
            return
        
        plan_info = self.active_plans[plan_id]
        
        # Calculate totals
        total_filled = 0
        total_commission = 0
        fills = []
        
        for order_id in plan_info['orders']:
            if order_id in self.order_lifecycles:
                lifecycle = self.order_lifecycles[order_id]
                total_filled += lifecycle.get('filled', 0)
                if lifecycle.get('filled', 0) > 0:
                    fills.append({
                        'order_id': order_id,
                        'quantity': lifecycle.get('filled', 0),
                        'price': lifecycle.get('price', 0),
                        'status': lifecycle.get('status', 'Unknown')
                    })
        
        # Create MongoDB document
        mongo_doc = {
            '_id': plan_id,
            'plan_id': plan_id,
            'symbol': plan_info['plan'].get('symbol'),
            'side': plan_info['plan'].get('side'),
            'requested_quantity': plan_info['plan'].get('quantity'),
            'filled_quantity': total_filled,
            'status': 'COMPLETED',
            'created_at': plan_info['start_time'].isoformat(),
            'completed_at': datetime.now(self.et_tz).isoformat(),
            'execution_time_seconds': (datetime.now(self.et_tz) - plan_info['start_time']).total_seconds(),
            'order_ids': plan_info['orders'],
            'fills': fills,
            'avg_price': result.get('avg_price', 0),
            'total_commission': total_commission,
            'strategy_id': plan_info['plan'].get('strategy_id'),
            'urgency': plan_info['plan'].get('urgency'),
            'result': result
        }
        
        # Print MongoDB document
        print(f"\n{'='*60}")
        print("📄 FINAL MONGODB DOCUMENT:")
        print(f"{'='*60}")
        print(json.dumps(mongo_doc, indent=2))
        print(f"{'='*60}\n")
        
        # Update state
        plan_info['status'] = 'COMPLETED'
        plan_info['result'] = result
        plan_info['completed_at'] = datetime.now(self.et_tz).isoformat()
        
        # Move to completed in persistent state
        self.state['completed_orders'][plan_id] = mongo_doc
        
        # Remove from active
        if plan_id in self.state['active_orders']:
            del self.state['active_orders'][plan_id]
        
        # Save state
        self._save_state()
        
        # Remove from active plans
        del self.active_plans[plan_id]
        
        print(f"   ✅ Plan {plan_id} completed")
    
    def get_status_report(self) -> Dict:
        """Get comprehensive status report"""
        now = datetime.now(self.et_tz)
        
        # Active orders by age
        active_orders = []
        for order_id, lifecycle in self.order_lifecycles.items():
            if lifecycle['status'] not in ['Filled', 'Cancelled', 'Inactive']:
                age = (now - lifecycle['created_at']).total_seconds()
                active_orders.append({
                    'order_id': order_id,
                    'plan_id': lifecycle['plan_id'],
                    'symbol': lifecycle['symbol'],
                    'status': lifecycle['status'],
                    'age_seconds': age,
                    'max_lifetime': lifecycle['max_lifetime'],
                    'at_risk': age > lifecycle['max_lifetime'] * 0.8
                })
        
        # Active plans
        active_plans = []
        for plan_id, plan_info in self.active_plans.items():
            if plan_info['status'] == 'ACTIVE':
                age = (now - plan_info['start_time']).total_seconds()
                active_plans.append({
                    'plan_id': plan_id,
                    'symbol': plan_info['plan'].get('symbol'),
                    'orders_count': len(plan_info['orders']),
                    'age_seconds': age,
                    'max_duration': plan_info['max_duration'],
                    'near_timeout': age > plan_info['max_duration'] * 0.8
                })
        
        return {
            'timestamp': now.isoformat(),
            'active_orders': active_orders,
            'active_plans': active_plans,
            'orphan_count': len(self.state.get('orphaned_orders', [])),
            'completed_count': len(self.state.get('completed_orders', {}))
        }
    
    def crash_recovery(self, client: IBClient) -> Dict:
        """Recover from crash - check all active orders"""
        print("\n🔧 CRASH RECOVERY MODE")
        print("="*40)
        
        results = {
            'recovered': [],
            'orphaned': [],
            'cancelled': []
        }
        
        # Load state
        if 'active_orders' in self.state:
            for plan_id, plan_data in self.state['active_orders'].items():
                print(f"\n📋 Checking plan {plan_id}")
                
                for order_id in plan_data.get('orders', []):
                    # Check if order still exists in IB
                    if client and order_id in client.order_statuses:
                        status = client.order_statuses[order_id]
                        order_status = status.get('status')
                        
                        if order_status in ['PreSubmitted', 'Submitted']:
                            # Still active - check age
                            start_time = datetime.fromisoformat(plan_data['start_time'])
                            age = (datetime.now(self.et_tz) - start_time).total_seconds()
                            
                            if age > 1800:  # 30 minutes
                                # Too old - cancel
                                client.cancel_order(order_id)
                                results['cancelled'].append(order_id)
                                print(f"   ❌ Cancelled old order {order_id}")
                            else:
                                results['recovered'].append(order_id)
                                print(f"   ✅ Recovered active order {order_id}")
                        else:
                            # Order completed
                            print(f"   ✓ Order {order_id} already {order_status}")
                    else:
                        # Order doesn't exist
                        results['orphaned'].append(order_id)
                        print(f"   ⚠️ Order {order_id} not found")
        
        print(f"\n📊 Recovery Summary:")
        print(f"  Recovered: {len(results['recovered'])} orders")
        print(f"  Cancelled: {len(results['cancelled'])} orders")
        print(f"  Orphaned: {len(results['orphaned'])} orders")
        
        return results


def test_lifecycle_monitor():
    """Test the lifecycle monitor"""
    
    print("\n" + "="*60)
    print("🔬 TESTING LIFECYCLE MONITOR")
    print("="*60)
    
    # Initialize monitor
    monitor = LifecycleMonitor("test_lifecycle.json")
    
    # Connect to IB
    print("\n🔌 Connecting to IB Gateway...")
    client = IBClient()
    
    try:
        client.connect_and_run(
            host="127.0.0.1",
            port=4001,
            client_id=1
        )
    except Exception as e:
        print(f"❌ Failed to connect: {e}")
        return
    
    if not client.connected:
        print("❌ Not connected")
        return
    
    print(f"✅ Connected")
    
    # Run crash recovery
    print("\n🔧 Running crash recovery...")
    recovery = monitor.crash_recovery(client)
    
    # Check for orphans
    print("\n🔍 Checking for orphans...")
    orphans = monitor.check_orphans(client)
    
    if orphans:
        print(f"Found {len(orphans)} orphans")
        cleanup = monitor.cleanup_orphans(client, orphans)
        print(f"Cleaned up {len(cleanup['cancelled'])} orders")
    
    # Get status report
    print("\n📊 STATUS REPORT")
    print("="*40)
    
    report = monitor.get_status_report()
    
    print(f"\nActive Orders: {len(report['active_orders'])}")
    for order in report['active_orders']:
        risk = "⚠️ AT RISK" if order['at_risk'] else "✅"
        print(f"  {risk} Order {order['order_id']}: {order['symbol']} - Age: {order['age_seconds']:.0f}s")
    
    print(f"\nActive Plans: {len(report['active_plans'])}")
    for plan in report['active_plans']:
        risk = "⚠️ NEAR TIMEOUT" if plan['near_timeout'] else "✅"
        print(f"  {risk} Plan {plan['plan_id']}: {plan['symbol']} - {plan['orders_count']} orders")
    
    print(f"\nCompleted Orders: {report['completed_count']}")
    print(f"Orphaned Orders: {report['orphan_count']}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Test complete!")
    
    return monitor


if __name__ == "__main__":
    test_lifecycle_monitor()