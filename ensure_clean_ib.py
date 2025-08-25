#!/usr/bin/env python3
"""
ENSURE CLEAN IB CONNECTION
Kill any zombies and ensure clean state before starting broker gateway
"""

import os
import signal
import psutil
import time
import sys

def kill_ib_zombies():
    """Find and kill zombie IB connections"""
    
    killed = []
    
    # Find all Python processes
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            # Check if it's a Python process running our IB-related code
            if proc.info['name'] and 'python' in proc.info['name'].lower():
                cmdline = proc.info.get('cmdline', [])
                if cmdline and any('broker_gateway' in str(arg) or 
                                  'ib_client' in str(arg) or
                                  'smart_executor' in str(arg) or
                                  'premarket_executor' in str(arg) or
                                  'afterhours' in str(arg) for arg in cmdline):
                    
                    # Don't kill this script itself
                    if proc.pid != os.getpid():
                        print(f"🔫 Killing zombie process {proc.pid}: {' '.join(cmdline[:2])}")
                        proc.kill()
                        killed.append(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    
    if killed:
        print(f"\n✅ Killed {len(killed)} zombie processes")
        time.sleep(2)  # Give them time to die
    else:
        print("✅ No zombie processes found")
    
    return len(killed)

def check_ib_connectivity():
    """Quick check if we can connect to IB"""
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(('127.0.0.1', 7497))
        sock.close()
        
        if result == 0:
            print("✅ IB Gateway port 7497 is accessible")
            return True
        else:
            print("❌ IB Gateway port 7497 is not accessible")
            print("   Make sure IB Gateway or TWS is running")
            return False
    except Exception as e:
        print(f"❌ Error checking IB connectivity: {e}")
        return False

def main():
    """Ensure clean IB state"""
    
    print("\n" + "="*60)
    print("🧹 ENSURING CLEAN IB CONNECTION STATE")
    print("="*60)
    
    # Kill zombies
    print("\n1. Checking for zombie processes...")
    killed = kill_ib_zombies()
    
    # Check IB connectivity
    print("\n2. Checking IB Gateway connectivity...")
    if not check_ib_connectivity():
        print("\n⚠️ Please start IB Gateway or TWS on port 7497")
        print("   Configuration:")
        print("   - API Port: 7497 (paper trading)")
        print("   - Enable API connections")
        print("   - Allow connections from localhost")
        sys.exit(1)
    
    print("\n" + "="*60)
    print("✅ IB CONNECTION STATE IS CLEAN")
    print("="*60)
    print("\nYou can now start the broker gateway:")
    print("  python3 services/broker_gateway/broker_gateway_redis.py")


if __name__ == "__main__":
    main()