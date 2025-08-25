#!/usr/bin/env python3
"""Debug TWS connection issue"""

import socket
import struct
import time

def test_raw_socket():
    """Test raw socket to TWS"""
    
    print("Testing raw socket connection to TWS on 7497...")
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    
    try:
        # Connect
        print("1. Connecting...")
        sock.connect(('127.0.0.1', 7497))
        print("✅ Socket connected")
        
        # TWS 10.x expects a specific handshake
        # Try different API versions
        versions_to_try = [
            b"API\x00\x00\x00\x00\x09v100..176",  # Standard v100
            b"API\x00\x00\x00\x00\x09v100..184",  # Newer version
            b"v100..176\x00",                      # Old format
            b"API\x00",                             # Minimal
        ]
        
        for i, version_string in enumerate(versions_to_try):
            print(f"\n2. Trying handshake {i+1}: {version_string[:20]}...")
            
            # New connection for each attempt
            sock.close()
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect(('127.0.0.1', 7497))
            
            # Send version
            sock.send(version_string)
            print("   Sent handshake")
            
            # Try to receive response
            time.sleep(0.5)
            sock.settimeout(2)
            
            try:
                data = sock.recv(1024)
                if data:
                    print(f"   ✅ Got response: {data[:50]}")
                    print(f"   Hex: {data.hex()[:100]}")
                    return True
                else:
                    print("   ❌ Empty response")
            except socket.timeout:
                print("   ❌ No response (timeout)")
            except Exception as e:
                print(f"   ❌ Error: {e}")
                
    except Exception as e:
        print(f"❌ Connection error: {e}")
    finally:
        sock.close()
    
    return False

def test_ib_gateway_version():
    """Check if this is Gateway vs TWS issue"""
    
    print("\n" + "="*50)
    print("Checking TWS vs Gateway...")
    
    # TWS uses 7497 for paper
    # Gateway uses 4002 for paper
    ports_to_check = [
        (7497, "TWS Paper"),
        (7496, "TWS Live"),
        (4002, "Gateway Paper"),
        (4001, "Gateway Live"),
    ]
    
    for port, name in ports_to_check:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        try:
            sock.connect(('127.0.0.1', port))
            print(f"✅ Port {port} ({name}) is OPEN")
            sock.close()
        except:
            print(f"❌ Port {port} ({name}) is closed")
            
def main():
    print("="*50)
    print("TWS API DEBUG")
    print("="*50)
    
    test_ib_gateway_version()
    print("\n" + "="*50)
    test_raw_socket()
    
if __name__ == "__main__":
    main()