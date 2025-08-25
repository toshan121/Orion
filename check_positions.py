#!/usr/bin/env python3
"""
CHECK CURRENT POSITIONS
See what positions we have in the paper trading account
"""

import sys
import time
sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient

def check_positions():
    """Check current positions in IB"""
    
    client = IBClient()
    
    # Connect to IB
    print("🔌 Connecting to IB...")
    port = 7497  # Paper trading port
    client.connect_and_run("127.0.0.1", port, client_id=999)
    
    if not client.connected:
        print("❌ Failed to connect")
        return
        
    print("✅ Connected to IB paper trading")
    
    # Request positions
    print("\n📊 Requesting positions...")
    client.reqPositions()
    
    # Wait for positions to be received
    time.sleep(3)
    
    # Check if we have any positions
    if hasattr(client, 'positions') and client.positions:
        print(f"\n📈 Current Positions:")
        for pos in client.positions:
            print(f"   {pos['symbol']}: {pos['position']} shares @ avg cost ${pos.get('avgCost', 0):.2f}")
    else:
        print("\n📭 No positions found in the account")
        print("   This explains why SELL orders fail - we have nothing to sell!")
        print("   IB paper trading does not allow short selling by default")
    
    # Also check account info
    client.reqAccountSummary(9001, "All", "NetLiquidation,BuyingPower,TotalCashValue")
    time.sleep(2)
    
    print("\n💰 Account Summary:")
    if hasattr(client, 'account_summary'):
        for key, value in client.account_summary.items():
            print(f"   {key}: {value}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Check complete")

if __name__ == "__main__":
    check_positions()