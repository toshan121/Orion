#!/usr/bin/env python3
"""
TRADING MODE CONFIGURATION
Switch between paper and live trading modes safely
"""

import os
import sys
from datetime import datetime

def set_paper_mode():
    """Configure system for paper trading (safe testing)"""
    print("🔧 CONFIGURING PAPER TRADING MODE")
    print("=" * 50)
    
    # Set environment variable
    os.environ['ORION_PAPER_MODE'] = 'true'
    
    # Write to .env file
    env_lines = []
    env_file = '.env'
    
    # Read existing .env
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            env_lines = f.readlines()
    
    # Update or add ORION_PAPER_MODE
    updated = False
    for i, line in enumerate(env_lines):
        if line.startswith('ORION_PAPER_MODE='):
            env_lines[i] = 'ORION_PAPER_MODE=true\n'
            updated = True
            break
    
    if not updated:
        env_lines.append('ORION_PAPER_MODE=true\n')
    
    # Write back to .env
    with open(env_file, 'w') as f:
        f.writelines(env_lines)
    
    print("✅ Paper trading mode enabled")
    print("   • Orders will go to Alpaca paper trading")
    print("   • No real money at risk")
    print("   • Paper orders may not fill reliably")
    print("   • Use this for testing and development")
    print("")
    print("🔄 Restart the trading server for changes to take effect")

def set_live_mode():
    """Configure system for live trading (REAL MONEY)"""
    print("🚨 CONFIGURING LIVE TRADING MODE")
    print("=" * 50)
    print("⚠️  WARNING: THIS WILL USE REAL MONEY!")
    print("⚠️  WARNING: LOSSES CAN OCCUR!")
    print("⚠️  WARNING: MAKE SURE ALL TESTS PASS FIRST!")
    print("")
    
    # Safety confirmation
    confirmation = input("Type 'LIVE_TRADING_CONFIRMED' to proceed: ")
    if confirmation != 'LIVE_TRADING_CONFIRMED':
        print("❌ Live trading setup cancelled")
        return
    
    # Second confirmation
    print("")
    print("🚨 FINAL WARNING: Live trading will execute with REAL MONEY")
    final_confirm = input("Type 'I_UNDERSTAND_REAL_MONEY' to confirm: ")
    if final_confirm != 'I_UNDERSTAND_REAL_MONEY':
        print("❌ Live trading setup cancelled")
        return
    
    # Set environment variable
    os.environ['ORION_PAPER_MODE'] = 'false'
    
    # Write to .env file
    env_lines = []
    env_file = '.env'
    
    # Read existing .env
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            env_lines = f.readlines()
    
    # Update or add ORION_PAPER_MODE
    updated = False
    for i, line in enumerate(env_lines):
        if line.startswith('ORION_PAPER_MODE='):
            env_lines[i] = 'ORION_PAPER_MODE=false\n'
            updated = True
            break
    
    if not updated:
        env_lines.append('ORION_PAPER_MODE=false\n')
    
    # Write back to .env
    with open(env_file, 'w') as f:
        f.writelines(env_lines)
    
    # Log this action
    with open('live_trading_log.txt', 'a') as f:
        f.write(f"{datetime.now().isoformat()} - Live trading mode enabled\n")
    
    print("🚨 LIVE TRADING MODE ENABLED")
    print("   • Orders will execute with REAL MONEY")
    print("   • Losses can and will occur")
    print("   • Monitor the system closely")
    print("   • Start with small position sizes")
    print("")
    print("🔄 Restart the trading server for changes to take effect")

def check_current_mode():
    """Check current trading mode"""
    current_mode = os.getenv('ORION_PAPER_MODE', 'true').lower() == 'true'
    
    print("📊 CURRENT TRADING MODE")
    print("=" * 30)
    
    if current_mode:
        print("✅ PAPER TRADING MODE")
        print("   • Safe for testing")
        print("   • No real money at risk")
        print("   • Orders may not fill reliably")
    else:
        print("🚨 LIVE TRADING MODE")
        print("   • REAL MONEY AT RISK")
        print("   • Profits and losses are real")
        print("   • Monitor closely")
    
    return current_mode

def main():
    print("🔧 ORION TRADING MODE CONFIGURATION")
    print("=" * 50)
    print("")
    
    # Show current mode
    current_paper = check_current_mode()
    print("")
    
    print("Available options:")
    print("1. Configure Paper Trading (Safe)")
    print("2. Configure Live Trading (REAL MONEY)")
    print("3. Check Current Mode")
    print("4. Exit")
    print("")
    
    choice = input("Select option (1-4): ").strip()
    
    if choice == '1':
        set_paper_mode()
    elif choice == '2':
        set_live_mode()
    elif choice == '3':
        check_current_mode()
    elif choice == '4':
        print("Exit")
    else:
        print("❌ Invalid option")

if __name__ == "__main__":
    main()