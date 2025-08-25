#!/usr/bin/env python3
"""
COMPREHENSIVE FAKE DATA DETECTION TEST
Hunts down ALL instances of synthetic/fake/hardcoded data in the system
"""

import requests
import re
import os

def test_expose_all_fake_data():
    print("🔍 COMPREHENSIVE FAKE DATA DETECTION")
    print("="*60)
    
    fake_data_found = []
    
    # Read the main trading server file
    with open('/Users/toshan/PycharmProjects/Orion/complete_trading_server.py', 'r') as f:
        content = f.read()
        lines = content.split('\n')
    
    print("1. HUNTING FOR SYNTHETIC PRICE CALCULATIONS...")
    
    # Pattern 1: price * 0.xxx or price * 1.xxx
    synthetic_patterns = [
        r'price\s*\*\s*0\.\d+',
        r'price\s*\*\s*1\.\d+', 
        r'bid\s*\*\s*0\.\d+',
        r'ask\s*\*\s*1\.\d+',
        r'market\[.*\]\s*\*\s*[0-1]\.\d+',
        r'current_price\s*\*\s*[0-1]\.\d+'
    ]
    
    for i, line in enumerate(lines, 1):
        for pattern in synthetic_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                fake_data_found.append(f"Line {i}: SYNTHETIC CALCULATION - {line.strip()}")
    
    print("2. HUNTING FOR HARDCODED FALLBACK PRICES...")
    
    # Pattern 2: Hardcoded prices
    hardcoded_patterns = [
        r'return\s+50000\.0',
        r'return\s+3000\.0', 
        r'return\s+100\.0',
        r'return\s+150\.0',
        r'= 50000\.0',
        r'= 3000\.0',
        r'= 100\.0', 
        r'= 150\.0'
    ]
    
    for i, line in enumerate(lines, 1):
        for pattern in hardcoded_patterns:
            if re.search(pattern, line):
                fake_data_found.append(f"Line {i}: HARDCODED PRICE - {line.strip()}")
    
    print("3. HUNTING FOR PERCENTAGE-BASED FAKE LOGIC...")
    
    # Pattern 3: Percentage adjustments that create fake prices
    percentage_patterns = [
        r'\* 0\.99[0-9]*[^0-9]',  # * 0.99, 0.999, etc
        r'\* 1\.00[1-9]',         # * 1.001, 1.002, etc  
        r'\* 0\.00[0-9]',         # * 0.001, 0.002, etc
        r'spread.*\*',             # Any spread multiplication
        r'buffer.*\*.*0\.',        # Buffer calculations
    ]
    
    for i, line in enumerate(lines, 1):
        for pattern in percentage_patterns:
            if re.search(pattern, line):
                fake_data_found.append(f"Line {i}: PERCENTAGE FAKE - {line.strip()}")
    
    print("4. HUNTING FOR SYNTHETIC SPREAD CREATION...")
    
    # Pattern 4: Creating spreads artificially
    spread_patterns = [
        r'spread.*=.*price.*\*',
        r'bid.*=.*price.*-',
        r'ask.*=.*price.*\+', 
        r'Create.*spread',
        r'synthetic',
        r'artificial'
    ]
    
    for i, line in enumerate(lines, 1):
        for pattern in spread_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                fake_data_found.append(f"Line {i}: SYNTHETIC SPREAD - {line.strip()}")
    
    print("5. RESULTS ANALYSIS...")
    print(f"   Total fake data instances found: {len(fake_data_found)}")
    
    if fake_data_found:
        print(f"\\n❌ FAKE DATA DETECTED:")
        for i, fake in enumerate(fake_data_found[:10], 1):  # Show first 10
            print(f"   {i}. {fake}")
        
        if len(fake_data_found) > 10:
            print(f"   ... and {len(fake_data_found) - 10} more instances!")
        
        print(f"\\n❌ SYSTEM CONTAINS EXTENSIVE FAKE DATA")
        print(f"   • Synthetic price calculations")
        print(f"   • Hardcoded fallback prices") 
        print(f"   • Percentage-based fake adjustments")
        print(f"   • Artificial spread generation")
        
        return False
    else:
        print("✅ No fake data patterns detected")
        return True

if __name__ == "__main__":
    success = test_expose_all_fake_data()
    exit(0 if success else 1)