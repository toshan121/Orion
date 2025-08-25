#!/usr/bin/env python3
"""
Helper script to find or set up Alpaca credentials
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv, dotenv_values

print("""
========================================
ALPACA CREDENTIALS HELPER
========================================
""")

# Check multiple possible .env locations
env_locations = [
    '.env',
    '../.env',
    '../../.env',
    os.path.expanduser('~/.env'),
    os.path.expanduser('~/.alpaca/.env'),
]

print("📁 Searching for existing credentials...")
print("-" * 40)

found_any = False

for location in env_locations:
    if os.path.exists(location):
        print(f"\n✅ Found: {location}")
        values = dotenv_values(location)
        
        # Check for Alpaca keys
        for key in values:
            if 'ALPACA' in key.upper() or 'APCA' in key.upper():
                value = values[key]
                # Mask the value for security
                if len(value) > 10:
                    masked = value[:6] + "..." + value[-4:]
                else:
                    masked = value[:3] + "..."
                print(f"  {key}: {masked}")
                found_any = True

if not found_any:
    print("❌ No Alpaca credentials found in any .env files")

print("\n" + "=" * 40)
print("IMPORTANT: Alpaca Authentication Info")
print("=" * 40)

print("""
Alpaca recently changed their authentication system.
There are now TWO possible scenarios:

1️⃣  OLD SYSTEM (Key + Secret):
   - API Key: PKTEST... or AKFZ...
   - Secret Key: Long random string
   - Both required for authentication

2️⃣  NEW SYSTEM (Single Token):
   - Access Token: Single long token
   - No separate secret key
   - Token includes both key and secret
""")

print("\n🔍 CHECKING YOUR ALPACA DASHBOARD:")
print("-" * 40)

print("""
1. Go to: https://app.alpaca.markets/paper/dashboard/overview

2. Look for "API Keys" section (usually on the right)

3. You might see ONE of these:
   
   a) TWO FIELDS (old style):
      - API Key ID: PKTEST...
      - Secret Key: [View] or [Regenerate] button
      
   b) SINGLE FIELD (new style):
      - API Token: Long string
      - Or "Access Token"
      
   c) OAUTH STYLE:
      - "Generate Token" button
      - Downloads a JSON file
""")

print("\n📝 WHAT TO DO:")
print("-" * 40)

print("""
If you see only ONE key/token:
1. Click "Regenerate" or "Generate New"
2. You'll get BOTH key and secret shown ONCE
3. Copy them immediately!

If using OAuth/Token:
1. The single token works as both key and secret
2. Use the same value for both fields
""")

print("\n💡 QUICK FIX:")
print("-" * 40)

api_key = input("\nPaste your API Key/Token here (or press Enter to skip): ").strip()

if api_key:
    # Check if it looks like a combined token
    if len(api_key) > 50 and ('.' in api_key or '_' in api_key):
        print("\n🔐 This looks like a combined token.")
        print("   Using same value for both key and secret...")
        secret_key = api_key
    else:
        print("\n🔑 This looks like just the API key.")
        secret_key = input("Paste your Secret Key (or press Enter to use same as API key): ").strip()
        
        if not secret_key:
            secret_key = api_key
            print("   Using API key as secret (OAuth style)...")
    
    # Save to .env
    print("\n💾 Saving to .env...")
    
    with open('.env', 'w') as f:
        f.write(f"# Alpaca Paper Trading\n")
        f.write(f"ALPACA_API_KEY={api_key}\n")
        f.write(f"ALPACA_SECRET={secret_key}\n")
        f.write(f"ALPACA_PAPER=true\n")
        f.write(f"\n# Redis\n")
        f.write(f"REDIS_HOST=localhost\n")
        f.write(f"REDIS_PORT=6380\n")
        f.write(f"\n# Risk Limits\n")
        f.write(f"MAX_ORDER_SIZE=1000\n")
        f.write(f"MAX_POSITION_SIZE=10000\n")
        f.write(f"DAILY_LOSS_LIMIT=100\n")
    
    print("✅ Saved to .env file!")
    
    # Test the connection
    print("\n🧪 Testing connection...")
    
    try:
        from alpaca.trading.client import TradingClient
        
        client = TradingClient(
            api_key=api_key,
            secret_key=secret_key,
            paper=True
        )
        
        account = client.get_account()
        print(f"\n✅ CONNECTION SUCCESSFUL!")
        print(f"   Account Status: {account.status}")
        print(f"   Buying Power: ${account.buying_power}")
        print(f"\n🎉 You're ready to trade!")
        print("\nRun: python3 test_alpaca_now.py")
        
    except Exception as e:
        error_msg = str(e)
        
        if "401" in error_msg or "unauthorized" in error_msg.lower():
            print(f"\n❌ Authentication failed!")
            print("   The credentials are incorrect.")
            print("\n   Try regenerating your API keys in Alpaca dashboard")
            
        elif "403" in error_msg:
            print(f"\n❌ Access forbidden!")
            print("   Make sure you're using PAPER trading keys")
            
        else:
            print(f"\n❌ Connection failed: {error_msg}")
            
        print("\n📋 NEXT STEPS:")
        print("1. Go to Alpaca dashboard")
        print("2. Click 'Regenerate API Key'")
        print("3. Copy BOTH values immediately")
        print("4. Run this script again")

else:
    print("\nSkipped credential setup")
    print("\n📋 To get your credentials:")
    print("1. Go to https://app.alpaca.markets/paper/dashboard/overview")
    print("2. Find 'API Keys' section")
    print("3. Click 'Regenerate' to get new key + secret")
    print("4. Run this script again with your credentials")