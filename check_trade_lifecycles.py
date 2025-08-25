#!/usr/bin/env python3
"""
CHECK TRADE LIFECYCLES
Analyze all trades and find any issues
"""

import sys
sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
from datetime import datetime, timedelta
from typing import Dict, List


def check_canceled_orders():
    """Check for any canceled orders and analyze why"""
    
    # Connect to MongoDB
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    print("🔍 CHECKING TRADE LIFECYCLES")
    print("="*60)
    
    # Check main orders collection
    print("\n📦 Orders Collection:")
    orders = list(db['orders'].find().sort('timestamp', -1).limit(10))
    
    canceled_count = 0
    filled_count = 0
    pending_count = 0
    
    for order in orders:
        status = order.get('status', 'unknown')
        if 'cancel' in status.lower():
            canceled_count += 1
            print(f"\n❌ CANCELED ORDER FOUND:")
            print(f"   Order ID: {order.get('order_id', 'N/A')}")
            print(f"   Symbol: {order.get('symbol', 'N/A')}")
            print(f"   Side: {order.get('side', 'N/A')}")
            print(f"   Quantity: {order.get('quantity', 'N/A')}")
            print(f"   Strategy: {order.get('strategy', 'N/A')}")
            print(f"   Timestamp: {order.get('timestamp', 'N/A')}")
            print(f"   Reason: {order.get('cancel_reason', 'Not specified')}")
        elif 'fill' in status.lower():
            filled_count += 1
        else:
            pending_count += 1
    
    print(f"\n📊 Order Summary:")
    print(f"   Total orders: {len(orders)}")
    print(f"   Filled: {filled_count}")
    print(f"   Canceled: {canceled_count}")
    print(f"   Pending/Other: {pending_count}")
    
    # Check lifecycle collection if it exists
    if 'trade_lifecycles' in db.list_collection_names():
        print("\n📈 Trade Lifecycles:")
        lifecycles = list(db['trade_lifecycles'].find().sort('signal_timestamp', -1).limit(5))
        
        for lc in lifecycles:
            print(f"\n   Lifecycle ID: {lc.get('lifecycle_id', 'N/A')}")
            print(f"   Symbol: {lc.get('symbol')} {lc.get('side')} x{lc.get('quantity')}")
            print(f"   Strategy: {lc.get('strategy_selected')}")
            print(f"   Status: {lc.get('current_status')}")
            
            # Show status history
            if 'status_history' in lc:
                print(f"   Status History:")
                for status in lc['status_history'][-3:]:  # Last 3 statuses
                    print(f"      - {status.get('status', 'N/A')}")
            
            # Show any errors
            if lc.get('errors'):
                print(f"   ⚠️ Errors: {lc['errors']}")
    
    # Check test sessions
    if 'test_sessions' in db.list_collection_names():
        print("\n🧪 Test Sessions:")
        sessions = list(db['test_sessions'].find().sort('start_time', -1).limit(3))
        
        for session in sessions:
            runtime = session.get('runtime_minutes', 0)
            success_rate = session.get('success_rate', 0)
            total = session.get('total_trades', 0)
            
            print(f"\n   Session: {session.get('session_id', 'N/A')[:8]}...")
            print(f"   Runtime: {runtime:.1f} minutes")
            print(f"   Trades: {total}")
            print(f"   Success Rate: {success_rate:.1f}%")
            
            if success_rate >= 99.9:
                print(f"   ✅ PRODUCTION READY!")
            elif success_rate >= 99.0:
                print(f"   ⚠️ Almost ready (target: 99.9%)")
            else:
                print(f"   ❌ Needs improvement")
    
    print("\n" + "="*60)
    print("💡 RECOMMENDATIONS:")
    
    if canceled_count > 0:
        print(f"\n⚠️ Found {canceled_count} canceled orders")
        print("   Common reasons for cancellations:")
        print("   1. Timeout - Order didn't fill within time limit")
        print("   2. Market moved away - Price no longer favorable")
        print("   3. Risk rejection - Failed risk checks")
        print("   4. Manual cancel - User intervention")
        print("\n   Solutions:")
        print("   • Use more aggressive strategies for urgent fills")
        print("   • Adjust price caps for market conditions")
        print("   • Implement order replacement logic")
        print("   • Monitor and adjust based on patterns")
    
    print("\n📝 For tomorrow's testing:")
    print("   1. Run: python lifecycle_testing_framework.py")
    print("   2. Target: 1000 trades minimum")
    print("   3. Goal: 99.9% success rate (0.1% failure)")
    print("   4. Monitor in real-time via Redis:")
    print("      redis-cli hgetall orion:lifecycle:stats")
    
    return {
        'total_orders': len(orders),
        'filled': filled_count,
        'canceled': canceled_count,
        'pending': pending_count
    }


def analyze_complete_lifecycle(order_id: str = None):
    """Analyze a complete trade lifecycle"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    if not order_id:
        # Get most recent order
        recent = db['orders'].find_one(sort=[('timestamp', -1)])
        if recent:
            order_id = recent.get('order_id')
    
    if not order_id:
        print("No orders found")
        return
    
    print(f"\n🔍 COMPLETE LIFECYCLE FOR ORDER: {order_id}")
    print("="*60)
    
    # Find order
    order = db['orders'].find_one({'order_id': order_id})
    if order:
        print("\n📋 Order Details:")
        print(f"   Symbol: {order.get('symbol')}")
        print(f"   Side: {order.get('side')}")
        print(f"   Quantity: {order.get('quantity')}")
        print(f"   Strategy: {order.get('strategy')}")
        print(f"   Status: {order.get('status')}")
        print(f"   Placed at: {order.get('timestamp')}")
        
        if order.get('fill_price'):
            print(f"   Fill price: ${order.get('fill_price'):.2f}")
            print(f"   Slippage: {order.get('slippage_bps', 0):.1f} bps")
    
    # Find related lifecycle
    lifecycle = db['trade_lifecycles'].find_one({'order_id': str(order_id)})
    if lifecycle:
        print("\n📈 Complete Lifecycle:")
        
        # Signal
        print(f"\n   1️⃣ SIGNAL:")
        print(f"      Time: {lifecycle.get('signal_timestamp')}")
        print(f"      Reason: {lifecycle.get('signal_reason')}")
        print(f"      Price: ${lifecycle.get('signal_price', 0):.2f}")
        
        # Strategy
        print(f"\n   2️⃣ STRATEGY:")
        print(f"      Selected: {lifecycle.get('strategy_selected')}")
        print(f"      Parameters: {lifecycle.get('strategy_params', {})}")
        
        # Market Context
        print(f"\n   3️⃣ MARKET CONTEXT:")
        print(f"      Bid: ${lifecycle.get('market_bid', 0):.2f}")
        print(f"      Ask: ${lifecycle.get('market_ask', 0):.2f}")
        print(f"      Spread: {lifecycle.get('spread_bps', 0):.1f} bps")
        
        # Order Placement
        print(f"\n   4️⃣ ORDER PLACEMENT:")
        print(f"      Order ID: {lifecycle.get('order_id')}")
        print(f"      Type: {lifecycle.get('order_type')}")
        print(f"      Placed at: {lifecycle.get('order_placed_at')}")
        
        # Execution
        if lifecycle.get('fill_price'):
            print(f"\n   5️⃣ EXECUTION:")
            print(f"      Fill price: ${lifecycle.get('fill_price'):.2f}")
            print(f"      Fill quantity: {lifecycle.get('fill_quantity')}")
            print(f"      Fill time: {lifecycle.get('fill_timestamp')}")
            print(f"      Slippage: {lifecycle.get('slippage_bps', 0):.1f} bps")
            print(f"      Time to fill: {lifecycle.get('time_to_fill_seconds', 0):.1f} seconds")
        
        # Cancellation/Issues
        if lifecycle.get('cancelled_at'):
            print(f"\n   ❌ CANCELLATION:")
            print(f"      Cancelled at: {lifecycle.get('cancelled_at')}")
            print(f"      Reason: {lifecycle.get('cancel_reason')}")
        
        # Status History
        if lifecycle.get('status_history'):
            print(f"\n   📜 STATUS HISTORY:")
            for status in lifecycle['status_history']:
                print(f"      {status.get('time')}: {status.get('status')}")
        
        # Result
        print(f"\n   ✅ RESULT:")
        print(f"      Success: {lifecycle.get('success')}")
        if lifecycle.get('final_pnl'):
            print(f"      P&L: ${lifecycle.get('final_pnl'):.2f}")


if __name__ == "__main__":
    # Check for canceled orders
    results = check_canceled_orders()
    
    # Analyze a specific lifecycle if needed
    # analyze_complete_lifecycle(order_id="12345")