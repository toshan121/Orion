#!/usr/bin/env python3
"""
EMERGENCY KILL ALL ORDERS
CRITICAL: Cancels ALL orders with maximum aggression
USE THIS WHEN MONEY IS AT RISK!
"""

import sys
import time
from datetime import datetime

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from redis_communication import RedisCommunicator


def EMERGENCY_KILL_ALL():
    """
    EMERGENCY FUNCTION - KILLS EVERYTHING
    """
    
    print("\n" + "="*60)
    print("🚨🚨🚨 EMERGENCY KILL ALL ORDERS 🚨🚨🚨")
    print("="*60)
    print("THIS WILL CANCEL ALL ORDERS IMMEDIATELY!")
    
    # Step 1: Activate Redis kill switch
    print("\n🔴 STEP 1: Activating kill switch...")
    redis_comm = RedisCommunicator()
    redis_comm.activate_kill_switch("EMERGENCY_KILL_ALL", "EMERGENCY_SCRIPT")
    print("   ✅ Kill switch ACTIVE - no new orders can be placed")
    
    # Step 2: Connect to IB
    print("\n🔴 STEP 2: Connecting to IB Gateway...")
    client = IBClient()
    
    try:
        client.connect_and_run("127.0.0.1", 4001, 1)
        
        if not client.connected:
            print("❌ CRITICAL: Cannot connect to IB!")
            print("⚠️ MANUALLY CANCEL ORDERS IN TWS!")
            return False
            
        print(f"   ✅ Connected (next order ID: {client.next_order_id})")
        
        # Step 3: Request global cancel
        print("\n🔴 STEP 3: Requesting GLOBAL CANCEL...")
        try:
            # This cancels ALL orders for the account
            client.reqGlobalCancel()
            print("   ✅ Global cancel request sent")
        except AttributeError:
            print("   ⚠️ Global cancel not available in this IB API version, cancelling individually...")
        except Exception as e:
            print(f"   ⚠️ Global cancel failed: {e}, cancelling individually...")
        
        # Step 4: Wait for order statuses
        print("\n🔴 STEP 4: Getting all order statuses...")
        time.sleep(2)
        
        total_orders = len(client.order_statuses)
        print(f"   Found {total_orders} orders")
        
        # Step 5: Cancel each order individually
        print("\n🔴 STEP 5: Cancelling each order...")
        
        cancelled = 0
        failed = 0
        already_done = 0
        
        for order_id, status_data in list(client.order_statuses.items()):
            status = status_data.get('status', 'Unknown')
            
            # Check if already cancelled/filled
            if status in ['Cancelled', 'Filled', 'ApiCancelled', 'Inactive']:
                already_done += 1
                print(f"   ✓ Order {order_id} already {status}")
                continue
            
            # FORCE CANCEL
            print(f"   🚫 Cancelling order {order_id} (currently {status})...")
            
            # Try multiple methods
            success = False
            
            # Method 1: Standard cancel with wait
            if client.cancel_order(order_id, wait_for_confirmation=True):
                cancelled += 1
                success = True
                print(f"      ✅ Cancelled successfully")
            else:
                # Method 2: Force cancel with OrderCancel object
                try:
                    from ibapi.order_cancel import OrderCancel
                    order_cancel = OrderCancel()
                    client.cancelOrder(order_id, order_cancel)
                    time.sleep(0.5)
                    cancelled += 1
                    success = True
                    print(f"      ✅ Force cancelled")
                except Exception as e:
                    print(f"      ❌ Error: {e}")
            
            if not success:
                failed += 1
                print(f"      ❌ FAILED TO CANCEL - CHECK MANUALLY!")
        
        # Step 6: Final check
        print("\n🔴 STEP 6: Final verification...")
        time.sleep(2)
        
        remaining_active = 0
        for order_id, status_data in client.order_statuses.items():
            status = status_data.get('status', 'Unknown')
            if status not in ['Cancelled', 'Filled', 'ApiCancelled', 'Inactive']:
                remaining_active += 1
                print(f"   ⚠️ Order {order_id} STILL ACTIVE: {status}")
        
        # Step 7: Report
        print("\n" + "="*60)
        print("📊 EMERGENCY KILL RESULTS:")
        print("="*60)
        print(f"   Total orders found: {total_orders}")
        print(f"   ✅ Cancelled: {cancelled}")
        print(f"   ✓ Already done: {already_done}")
        print(f"   ❌ Failed: {failed}")
        print(f"   ⚠️ Still active: {remaining_active}")
        
        if remaining_active > 0:
            print("\n🚨 CRITICAL WARNING:")
            print(f"   {remaining_active} ORDERS ARE STILL ACTIVE!")
            print("   CHECK TWS IMMEDIATELY!")
            print("   MANUALLY CANCEL ANY REMAINING ORDERS!")
        else:
            print("\n✅ ALL ORDERS CANCELLED SUCCESSFULLY!")
        
        # Step 8: Clear Redis tracking
        print("\n🔴 STEP 8: Clearing Redis tracking...")
        active_orders = redis_comm.get_active_orders()
        for order_id in active_orders:
            redis_comm.remove_active_order(order_id)
        print(f"   ✅ Cleared {len(active_orders)} orders from Redis")
        
        # Disconnect
        client.disconnect_client()
        
        # Log to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = f"EMERGENCY_KILL_LOG_{timestamp}.txt"
        with open(log_file, 'w') as f:
            f.write(f"EMERGENCY KILL ALL EXECUTED AT {datetime.now()}\n")
            f.write(f"Total orders: {total_orders}\n")
            f.write(f"Cancelled: {cancelled}\n")
            f.write(f"Failed: {failed}\n")
            f.write(f"Remaining active: {remaining_active}\n")
            
            if remaining_active > 0:
                f.write("\nACTIVE ORDERS THAT NEED MANUAL ATTENTION:\n")
                for order_id, status_data in client.order_statuses.items():
                    status = status_data.get('status', 'Unknown')
                    if status not in ['Cancelled', 'Filled', 'ApiCancelled', 'Inactive']:
                        f.write(f"Order {order_id}: {status}\n")
        
        print(f"\n📄 Log saved to: {log_file}")
        
        return remaining_active == 0
        
    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")
        print("⚠️ CHECK TWS IMMEDIATELY!")
        print("⚠️ MANUALLY CANCEL ALL ORDERS!")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Run the emergency kill
    success = EMERGENCY_KILL_ALL()
    
    if not success:
        print("\n" + "🚨"*20)
        print("MANUAL INTERVENTION REQUIRED!")
        print("CHECK TWS NOW!")
        print("🚨"*20)
        sys.exit(1)
    else:
        print("\n✅ Emergency kill completed successfully")
        sys.exit(0)