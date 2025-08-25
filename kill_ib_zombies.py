#!/usr/bin/env python3
"""
KILL IB ZOMBIE CONNECTIONS
Clean up any hanging IB client connections
"""

import os
import signal
import psutil
import time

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

if __name__ == "__main__":
    print("🧟 Hunting IB zombie connections...")
    kill_ib_zombies()