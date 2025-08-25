#!/usr/bin/env python3
"""
CHECK TWS CONFIGURATION
Verify TWS is configured for extended hours trading
"""

import sys
import os
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.append('/Users/toshan/PycharmProjects/Orion')

print("\n" + "="*60)
print("🔧 TWS CONFIGURATION CHECK FOR EXTENDED HOURS")
print("="*60)

print("\n⚠️ IMPORTANT TWS SETTINGS TO VERIFY:")
print("\n1️⃣ In TWS, go to: Configure → Order → Order Presets → Stocks")
print("   ✅ Check: 'Allow order to be activated, triggered or filled outside RTH'")

print("\n2️⃣ In TWS, go to: Configure → Order → Order Presets → Timing")
print("   ✅ Enable: 'Trigger after hours'")

print("\n3️⃣ For Paper Trading Account:")
print("   ⚠️ Paper account is 10-15 minutes delayed")
print("   ⚠️ Some features may be limited in paper trading")

print("\n4️⃣ Order Requirements for Extended Hours:")
print("   • Order Type: LIMIT only (no market orders)")
print("   • Time in Force: DAY (GTC may not work)")
print("   • outsideRth: Must be True")

print("\n5️⃣ Best Stocks for Afterhours (4-8 PM ET):")
print("   • AAPL - Most liquid")
print("   • TSLA - High volume")
print("   • NVDA - Active trading")
print("   • SPY - ETF with good liquidity")
print("   • QQQ - Tech ETF")

# Check current time
et_tz = ZoneInfo("America/New_York")
now = datetime.now(et_tz)
print(f"\n⏰ Current Time: {now.strftime('%I:%M %p ET')}")

if 16 <= now.hour < 20:
    print("   ✅ In AFTERHOURS session (4-8 PM ET)")
elif 4 <= now.hour < 9.5:
    print("   ✅ In PREMARKET session (4-9:30 AM ET)")
elif 9.5 <= now.hour < 16:
    print("   📊 Regular market hours (9:30 AM - 4 PM ET)")
else:
    print("   🌙 Extended hours closed (8 PM - 4 AM ET)")

print("\n" + "="*60)
print("📝 CHECKLIST BEFORE TESTING:")
print("="*60)
print("\n[  ] TWS configured for extended hours")
print("[  ] Using LIMIT orders only")
print("[  ] outsideRth = True in code")
print("[  ] Time in Force = DAY")
print("[  ] Using liquid stocks (AAPL, TSLA, NVDA)")
print("\n✅ Once confirmed, run: python3 test_afterhours_live.py")