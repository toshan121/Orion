#!/usr/bin/env python3
"""
Debug script to test IB TWS connection
Helps diagnose connection issues with Interactive Brokers TWS
"""

import socket
import time
import threading
from ibapi.client import EClient
from ibapi.wrapper import EWrapper

class TestIBConnection(EWrapper, EClient):
    def __init__(self):
        EWrapper.__init__(self)
        EClient.__init__(self, self)
        self.connected = False
        self.next_order_id = None
        self.connection_time = None
        self.error_messages = []
        
    def nextValidId(self, orderId: int):
        """Called when connection is successful"""
        self.next_order_id = orderId
        self.connected = True
        self.connection_time = time.time()
        print(f"✅ SUCCESS: Connected! Next order ID: {orderId}")
        
    def connectAck(self):
        """Called when connection is acknowledged"""
        print("📡 Connection acknowledged by TWS")
        
    def connectionClosed(self):
        """Called when connection is closed"""
        print("❌ Connection closed by TWS")
        self.connected = False
        
    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        """Handle errors"""
        error_msg = f"Error {errorCode}: {errorString}"
        self.error_messages.append(error_msg)
        print(f"⚠️ {error_msg}")
        
        # Common error codes
        if errorCode == 502:
            print("   → This usually means TWS API is not enabled")
            print("   → Go to TWS → Configure → API → Settings")
            print("   → Check 'Enable ActiveX and Socket Clients'")
        elif errorCode == 504:
            print("   → This means the client ID is already in use")
            print("   → Try a different client ID")
        elif errorCode == 1100:
            print("   → Connection lost")
        elif errorCode == 2104:
            print("   → Market data farm connection OK (this is normal)")
        elif errorCode == 2106:
            print("   → HMDS data farm connection OK (this is normal)")

def test_socket_connection(host, port):
    """Test basic socket connection"""
    print(f"\n🔌 Testing socket connection to {host}:{port}...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((host, port))
        sock.close()
        
        if result == 0:
            print(f"✅ Socket connection successful to {host}:{port}")
            return True
        else:
            print(f"❌ Socket connection failed to {host}:{port}")
            return False
    except Exception as e:
        print(f"❌ Socket error: {e}")
        return False

def test_ib_api_connection(host, port, client_id):
    """Test IB API connection"""
    print(f"\n📡 Testing IB API connection to {host}:{port} with client_id={client_id}...")
    
    app = TestIBConnection()
    
    try:
        # Connect
        app.connect(host, port, client_id)
        
        # Start API thread
        api_thread = threading.Thread(target=app.run, daemon=True)
        api_thread.start()
        
        # Wait for connection
        timeout = 15
        start_time = time.time()
        
        while not app.connected and time.time() - start_time < timeout:
            time.sleep(0.1)
            
        if app.connected:
            connection_time = time.time() - start_time
            print(f"✅ IB API connection successful in {connection_time:.1f}s")
            print(f"   Next order ID: {app.next_order_id}")
            
            # Disconnect
            app.disconnect()
            return True
        else:
            print(f"❌ IB API connection timeout after {timeout}s")
            if app.error_messages:
                print("   Error messages received:")
                for msg in app.error_messages:
                    print(f"     {msg}")
            app.disconnect()
            return False
            
    except Exception as e:
        print(f"❌ IB API connection error: {e}")
        return False

def main():
    """Main diagnostic function"""
    print("=" * 60)
    print("🔍 IB TWS CONNECTION DIAGNOSTIC")
    print("=" * 60)
    
    # Test different common configurations
    test_configs = [
        ("127.0.0.1", 7497, 1),    # Paper trading, client ID 1
        ("127.0.0.1", 7497, 2),    # Paper trading, client ID 2
        ("127.0.0.1", 7496, 1),    # Live trading, client ID 1
        ("localhost", 7497, 1),    # Paper trading, localhost
    ]
    
    successful_configs = []
    
    for host, port, client_id in test_configs:
        print(f"\n{'='*40}")
        print(f"Testing: {host}:{port} (client_id={client_id})")
        print(f"{'='*40}")
        
        # Test socket first
        socket_ok = test_socket_connection(host, port)
        
        if socket_ok:
            # Test IB API
            api_ok = test_ib_api_connection(host, port, client_id)
            if api_ok:
                successful_configs.append((host, port, client_id))
        
        time.sleep(1)  # Brief pause between tests
    
    # Summary
    print(f"\n{'='*60}")
    print("📊 DIAGNOSTIC SUMMARY")
    print(f"{'='*60}")
    
    if successful_configs:
        print("✅ Working configurations found:")
        for host, port, client_id in successful_configs:
            print(f"   • {host}:{port} with client_id={client_id}")
        
        print(f"\n💡 Recommended configuration:")
        host, port, client_id = successful_configs[0]
        print(f"   IB_BROKER_HOST={host}")
        print(f"   IB_BROKER_PORT={port}")
        print(f"   IBKR_CLIENT_ID={client_id}")
        
    else:
        print("❌ No working configurations found!")
        print("\n🔧 Troubleshooting steps:")
        print("1. Check that TWS is running")
        print("2. In TWS, go to Configure → API → Settings")
        print("3. Check 'Enable ActiveX and Socket Clients'")
        print("4. Set Socket port to 7497 (paper) or 7496 (live)")
        print("5. Add '127.0.0.1' to Trusted IPs if needed")
        print("6. Restart TWS after making changes")
        
    print(f"\n{'='*60}")

if __name__ == "__main__":
    main()
