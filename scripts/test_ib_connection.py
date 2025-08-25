#!/usr/bin/env python3
"""
Quick test script to verify IB connection and place test orders.
Run this to test your TWS connection.
"""

import sys
import time

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from services.broker_gateway.ib_client import IBClient
from shared.config import config


def test_connection():
    """Test basic IB connection"""
    print("Testing IB Connection...")
    print(f"Host: {config.ibkr.host}")
    print(f"Port: {config.ibkr.port}")
    print(f"Account Type: {config.ibkr.account_type}")
    
    client = IBClient(client_id=99)
    
    try:
        # Connect
        success = client.connect_and_run(
            host=config.ibkr.host,
            port=config.ibkr.port,
            client_id=99
        )
        
        if not success:
            print("❌ Failed to connect to IB")
            return False
        
        print(f"✅ Connected successfully!")
        print(f"✅ Next valid order ID: {client.next_order_id}")
        
        # Wait for account data
        time.sleep(2)
        
        # Show positions
        if client.positions:
            print("\nCurrent Positions:")
            for symbol, pos in client.positions.items():
                print(f"  {symbol}: {pos['position']} shares @ ${pos['avg_cost']}")
        else:
            print("\nNo open positions")
        
        # Show account values
        if client.account_values:
            print("\nAccount Info:")
            important_fields = ['NetLiquidation', 'BuyingPower', 'TotalCashValue']
            for field in important_fields:
                if field in client.account_values:
                    print(f"  {field}: {client.account_values[field]['value']}")
        
        # Disconnect
        client.disconnect_client()
        print("\n✅ Disconnected successfully")
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def place_test_order():
    """Place a test limit order (far from market to avoid fill)"""
    print("\n" + "="*50)
    print("Placing Test Order...")
    
    client = IBClient(client_id=100)
    
    # Track events
    events = []
    def log_event(event):
        events.append(event)
        print(f"  Event: {event.event_type.value} - {event.data}")
    
    client.event_callback = log_event
    
    try:
        # Connect
        client.connect_and_run(
            host=config.ibkr.host,
            port=config.ibkr.port,
            client_id=100
        )
        
        # Create a limit order for AAPL far from market
        contract = client.create_stock_contract("AAPL")
        order = client.create_limit_order("BUY", 1, 100.00)  # $100 limit (far below market)
        
        # Place order
        order_id = client.place_order("test-order-001", contract, order)
        print(f"✅ Placed order {order_id}")
        
        # Wait for status
        print("Waiting for order status...")
        time.sleep(3)
        
        # Cancel order
        print("Cancelling order...")
        client.cancel_order(order_id)
        
        # Wait for cancellation
        time.sleep(2)
        
        print(f"✅ Test order completed. Received {len(events)} events")
        
        # Disconnect
        client.disconnect_client()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    print("="*60)
    print("ORION - IB CONNECTION TEST")
    print("="*60)
    print("\nMake sure TWS is running on port 4001 with API enabled")
    print("Settings > API > Settings:")
    print("  - Enable ActiveX and Socket Clients: ✓")
    print("  - Socket port: 4001")
    print("  - Allow connections from localhost only: ✓")
    print("="*60)
    
    # Test connection
    if test_connection():
        # Automatically place test order
        print("\nAutomatically placing test order...")
        place_test_order()
    
    print("\n✅ Test complete!")


if __name__ == "__main__":
    main()