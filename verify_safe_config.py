#!/usr/bin/env python3
"""
VERIFY SAFE CONFIGURATION
Ensure we're using paper trading ports and clean up any issues
"""

import os
import time
import socket
import psutil
import sys

# CRITICAL PORT DEFINITIONS
SAFE_PORTS = {
    'TWS_PAPER': 7497,      # TWS Paper Trading
    'GATEWAY_PAPER': 7497,  # IB Gateway Paper Trading  
}

DANGEROUS_PORTS = {
    'TWS_LIVE': 7496,       # TWS Live Trading
    'GATEWAY_LIVE': 4001,   # IB Gateway Live Trading
    'DATA_LIVE': 4001,      # Live Market Data
}

def check_port_accessibility(port):
    """Check if a port is accessible"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(('127.0.0.1', port))
        sock.close()
        return result == 0
    except (socket.error, OSError) as e:
        logger.debug(f"Port {port} check failed: {e}")
        return False

def kill_ib_zombies():
    """Kill any hanging IB connections"""
    killed = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['name'] and 'python' in proc.info['name'].lower():
                cmdline = proc.info.get('cmdline', [])
                if cmdline and any('ib_client' in str(arg) or 
                                 'broker_gateway' in str(arg) for arg in cmdline):
                    if proc.pid != os.getpid():
                        proc.kill()
                        killed.append(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    
    if killed:
        print(f"🔫 Killed {len(killed)} zombie processes")
        time.sleep(1)
    return len(killed)

def verify_environment():
    """Verify environment variables"""
    issues = []
    
    # Check IB_BROKER_PORT
    broker_port = os.getenv('IB_BROKER_PORT', '7497')
    if broker_port in ['4001', '7496']:
        issues.append(f"CRITICAL: IB_BROKER_PORT={broker_port} is LIVE trading port!")
    
    # Check for any 4001 references
    if os.getenv('IB_DATA_PORT') == '4001':
        issues.append("WARNING: IB_DATA_PORT=4001 is live data port")
    
    return issues

def main():
    print("="*80)
    print("🔒 SAFETY VERIFICATION - PAPER TRADING ONLY")
    print("="*80)
    
    # 1. Kill zombies first
    print("\n📍 STEP 1: CLEANING UP ZOMBIES")
    print("-"*40)
    killed = kill_ib_zombies()
    if killed == 0:
        print("✅ No zombie processes found")
    
    # 2. Check port accessibility
    print("\n📍 STEP 2: PORT SAFETY CHECK")
    print("-"*40)
    
    # Check dangerous ports
    danger_detected = False
    for name, port in DANGEROUS_PORTS.items():
        if check_port_accessibility(port):
            print(f"🚨 DANGER: {name} port {port} is accessible!")
            danger_detected = True
    
    # Check safe ports
    safe_port_found = False
    for name, port in SAFE_PORTS.items():
        if check_port_accessibility(port):
            print(f"✅ SAFE: {name} port {port} is accessible")
            safe_port_found = True
    
    if danger_detected:
        print("\n⚠️ WARNING: Live trading ports detected!")
        print("Make sure you're connected to PAPER account in TWS/Gateway")
    
    if not safe_port_found:
        print("\n❌ No paper trading ports accessible")
        print("Please start TWS or IB Gateway with:")
        print("  - Port: 7497 (paper trading)")
        print("  - Enable API connections")
        sys.exit(1)
    
    # 3. Verify environment
    print("\n📍 STEP 3: ENVIRONMENT CHECK")
    print("-"*40)
    issues = verify_environment()
    if issues:
        for issue in issues:
            print(f"❌ {issue}")
    else:
        print("✅ Environment variables are safe")
    
    # 4. Set correct environment
    print("\n📍 STEP 4: SETTING SAFE DEFAULTS")
    print("-"*40)
    os.environ['IB_BROKER_PORT'] = '7497'
    os.environ['IB_BROKER_HOST'] = '127.0.0.1'
    os.environ['IBKR_CLIENT_ID'] = '1'
    print("✅ Set IB_BROKER_PORT=7497 (paper)")
    print("✅ Set IB_BROKER_HOST=127.0.0.1")
    print("✅ Set IBKR_CLIENT_ID=1")
    
    # 5. Final status
    print("\n" + "="*80)
    if not danger_detected and safe_port_found and not issues:
        print("✅ SYSTEM IS SAFE FOR PAPER TRADING")
        print("\nYou can now run:")
        print("  python services/broker_gateway/broker_gateway_redis.py")
    else:
        print("⚠️ PLEASE REVIEW WARNINGS ABOVE")
    print("="*80)

if __name__ == "__main__":
    main()