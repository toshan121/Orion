#\!/usr/bin/env python3
"""
Clean up stuck IB connections and restart broker gateway
"""

import subprocess
import time
import sys

def cleanup_connections():
    """Clean up all stuck IB/TWS connections"""
    
    print("🧹 Cleaning up IB connections...")
    
    # Kill any broker gateway processes
    print("   Killing broker_gateway processes...")
    subprocess.run("pkill -f broker_gateway", shell=True)
    time.sleep(2)
    
    # Kill any ib_client processes
    print("   Killing ib_client processes...")
    subprocess.run("pkill -f ib_client", shell=True)
    time.sleep(1)
    
    # Kill any ib_insync processes
    print("   Killing ib_insync processes...")
    subprocess.run("pkill -f ib_insync", shell=True)
    time.sleep(1)
    
    # Check for CLOSED connections on port 7497
    print("   Checking for stuck connections on port 7497...")
    result = subprocess.run(
        "lsof -i :7497 | grep CLOSED",
        shell=True,
        capture_output=True,
        text=True
    )
    
    if result.stdout:
        print("   Found CLOSED connections - TWS may need restart")
        print("   Please restart TWS/IB Gateway")
        return False
    
    # Check if port is listening
    result = subprocess.run(
        "lsof -i :7497 | grep LISTEN",
        shell=True,
        capture_output=True,
        text=True
    )
    
    if result.stdout:
        print("✅ Port 7497 is clean and listening")
        return True
    else:
        print("❌ Port 7497 is not listening - please start TWS")
        return False

if __name__ == "__main__":
    if cleanup_connections():
        print("\n✅ Connections cleaned successfully")
        print("You can now start the broker gateway")
    else:
        print("\n⚠️ Please restart TWS and try again")
        sys.exit(1)