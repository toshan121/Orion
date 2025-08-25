#!/usr/bin/env python3
"""
CLEAN ALL ORDERS
Cancel ALL orders and show what's actually happening
"""

import sys
import time

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient


def clean_all_orders():
    """Cancel all orders and show status"""
    
    print("\n" + "="*60)
    print("🧹 CLEANING ALL ORDERS")
    print("="*60)
    
    # Connect to IB
    print("\n🔌 Connecting to IB...")
    client = IBClient()
    
    try:
        client.connect_and_run("127.0.0.1", 4001, 1)
        
        if not client.connected:
            print("❌ Failed to connect")
            return
            
        print(f"✅ Connected (next order ID: {client.next_order_id})")
        
        # Wait for all order statuses to come in
        time.sleep(2)
        
        # Show all current orders
        print(f"\n📋 Found {len(client.order_statuses)} orders:")
        
        orders_by_status = {}
        for order_id, status_data in client.order_statuses.items():
            status = status_data.get('status', 'Unknown')
            if status not in orders_by_status:
                orders_by_status[status] = []
            orders_by_status[status].append(order_id)
        
        # Print by status
        for status, order_ids in orders_by_status.items():
            print(f"\n   {status}: {len(order_ids)} orders")
            for order_id in order_ids[:5]:  # Show first 5
                print(f"      • Order {order_id}")
            if len(order_ids) > 5:
                print(f"      ... and {len(order_ids) - 5} more")
        
        # Cancel ALL orders
        print("\n🚫 Cancelling all orders...")
        
        cancelled_count = 0
        for order_id in list(client.order_statuses.keys()):
            try:
                client.cancel_order(order_id)
                cancelled_count += 1
                print(f"   Cancelled order {order_id}")
            except Exception as e:
                print(f"   ⚠️ Could not cancel {order_id}: {e}")
        
        print(f"\n✅ Cancelled {cancelled_count} orders")
        
        # Wait for cancellations to process
        time.sleep(3)
        
        # Check what's left
        print("\n📋 Checking remaining orders...")
        remaining = 0
        for order_id, status_data in client.order_statuses.items():
            status = status_data.get('status', 'Unknown')
            if status not in ['Cancelled', 'Filled', 'Inactive']:
                remaining += 1
                print(f"   ⚠️ Order {order_id} still {status}")
        
        if remaining == 0:
            print("   ✅ All orders cleared!")
        else:
            print(f"   ⚠️ {remaining} orders still active")
        
        # Disconnect
        client.disconnect_client()
        print("\n✅ Cleanup complete")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    clean_all_orders()