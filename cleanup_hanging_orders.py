#!/usr/bin/env python3
"""
CLEANUP HANGING ORDERS
Kill switch to cancel all hanging orders in IB
"""

import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from premarket_executor import PremarketExecutor


def cleanup_all_orders():
    """Clean up all hanging orders"""
    
    print("\n" + "="*60)
    print("🔴 HANGING ORDER CLEANUP")
    print("="*60)
    
    # Current time
    et_tz = ZoneInfo("America/New_York")
    now = datetime.now(et_tz)
    print(f"\n⏰ Time: {now.strftime('%I:%M:%S %p ET')}")
    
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
    
    print(f"✅ Connected (order ID: {client.next_order_id})")
    
    # Check current orders
    print("\n📋 Checking active orders...")
    
    active_count = 0
    hanging_orders = []
    
    # Look through order statuses
    for order_id, status in client.order_statuses.items():
        order_status = status.get('status', '')
        if order_status in ['PreSubmitted', 'Submitted']:
            active_count += 1
            filled = status.get('filled', 0)
            remaining = status.get('remaining', 0)
            
            # Get order details if available
            symbol = 'Unknown'
            if order_id in client.active_orders:
                contract = client.active_orders[order_id].get('contract')
                if contract:
                    symbol = contract.symbol
            
            hanging_orders.append({
                'id': order_id,
                'symbol': symbol,
                'status': order_status,
                'filled': filled,
                'remaining': remaining
            })
            
            print(f"   Order {order_id}: {symbol} - Status: {order_status}, Filled: {filled}")
    
    if active_count == 0:
        print("   ✅ No hanging orders found!")
        client.disconnect_client()
        return
    
    print(f"\n⚠️ Found {active_count} hanging orders")
    
    # Ask for confirmation
    print("\n" + "="*60)
    print("🚨 KILL SWITCH CONFIRMATION")
    print("="*60)
    print(f"About to cancel {active_count} orders:")
    
    for order in hanging_orders:
        print(f"  • Order {order['id']}: {order['symbol']} ({order['status']})")
    
    # Auto-confirm for now
    print("\n🚀 Auto-confirming cancellation...")
    
    # Cancel orders directly
    print("\n🔴 CANCELLING ORDERS DIRECTLY...")
    
    cancelled_count = 0
    failed_count = 0
    
    for order in hanging_orders:
        order_id = order['id']
        try:
            client.cancel_order(order_id)
            cancelled_count += 1
            print(f"   ✅ Cancelled order {order_id}")
        except Exception as e:
            failed_count += 1
            print(f"   ❌ Failed to cancel {order_id}: {e}")
    
    # Initialize executor and use kill switch for any remaining
    executor = PremarketExecutor(client)
    
    print("\n🔴 EXECUTING KILL SWITCH FOR REMAINING...")
    result = executor.kill_all_hanging_orders()
    
    # Also clean up old orders
    print("\n🧹 Cleaning up old orders (>30 min)...")
    cleanup_result = executor.cleanup_old_orders(age_minutes=30)
    
    # Final summary
    print("\n" + "="*60)
    print("✅ CLEANUP COMPLETE")
    print("="*60)
    
    print(f"\n📊 Results:")
    print(f"  • Cancelled: {result['cancelled_count']} orders")
    print(f"  • Failed: {result['failed_count']} orders")
    print(f"  • Old orders cleaned: {cleanup_result['count']}")
    
    if result['cancelled_count'] > 0:
        print(f"\n📝 Cancelled Order IDs:")
        for order_id in result['cancelled_orders']:
            print(f"  • {order_id}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Cleanup complete!")


if __name__ == "__main__":
    cleanup_all_orders()