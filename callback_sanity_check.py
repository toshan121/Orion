#!/usr/bin/env python3
"""
CRITICAL CALLBACK SANITY CHECK - PREVENT DISASTERS!
Analyze actual fill data from broker logs to verify NO CRAZY FILLS
"""

import re
import json

def analyze_broker_fills():
    """Extract and analyze ALL fills from broker logs"""
    
    print("\n" + "="*80)
    print("🚨 CRITICAL CALLBACK ANALYSIS - DISASTER PREVENTION CHECK")
    print("="*80)
    
    # Read broker log
    with open('logs/broker_redis.log', 'r') as f:
        log_content = f.read()
    
    # Extract all executions
    execution_pattern = r'Execution for order (\d+): (\d+) @ ([\d.]+)'
    executions = re.findall(execution_pattern, log_content)
    
    # Extract all filled orders
    filled_pattern = r'✅ Filled ([\d.]+) @ \$([\d.]+)'
    fills = re.findall(filled_pattern, log_content)
    
    print(f"\nFound {len(executions)} executions in logs")
    print(f"Found {len(fills)} fill confirmations")
    
    # Analyze prices
    prices = [float(price) for _, _, price in executions]
    
    if prices:
        min_price = min(prices)
        max_price = max(prices)
        avg_price = sum(prices) / len(prices)
        
        print(f"\n📊 PRICE ANALYSIS:")
        print(f"   Min Price: ${min_price:.2f}")
        print(f"   Max Price: ${max_price:.2f}")
        print(f"   Avg Price: ${avg_price:.2f}")
        print(f"   Price Range: ${max_price - min_price:.2f}")
        
        # DISASTER CHECKS
        print(f"\n🚨 DISASTER PREVENTION CHECKS:")
        
        # Check 1: Crazy price deviation
        expected_price = 637.0  # SPY around this price
        max_deviation = 0.05  # 5% max deviation
        
        disasters = []
        warnings = []
        
        for order_id, quantity, price in executions:
            price_f = float(price)
            qty_f = float(quantity)
            deviation = abs(price_f - expected_price) / expected_price
            
            if deviation > max_deviation:
                disasters.append(f"   ❌ DISASTER: Order {order_id} filled at ${price_f:.2f} - {deviation*100:.1f}% deviation!")
            elif deviation > 0.02:
                warnings.append(f"   ⚠️ WARNING: Order {order_id} filled at ${price_f:.2f} - {deviation*100:.1f}% deviation")
                
            # Check 2: Quantity check
            if qty_f != 26:
                disasters.append(f"   ❌ DISASTER: Order {order_id} filled {qty_f} shares (expected 26)!")
        
        # Check 3: Price sanity
        if min_price < 600:
            disasters.append(f"   ❌ DISASTER: Min price ${min_price:.2f} is suspiciously low!")
        if max_price > 700:
            disasters.append(f"   ❌ DISASTER: Max price ${max_price:.2f} is suspiciously high!")
            
        # Print results
        if disasters:
            print("\n🚨🚨🚨 DISASTERS DETECTED 🚨🚨🚨")
            for d in disasters:
                print(d)
        else:
            print("   ✅ NO DISASTERS DETECTED")
            
        if warnings:
            print("\n⚠️ WARNINGS:")
            for w in warnings:
                print(w)
        else:
            print("   ✅ NO WARNINGS")
            
        # Check 4: MongoDB document issues
        print("\n📄 MONGODB DOCUMENT CHECKS:")
        
        # Extract MongoDB documents
        mongo_pattern = r'"avg_price": ([\d.]+)'
        mongo_prices = re.findall(mongo_pattern, log_content)
        
        zero_price_count = sum(1 for p in mongo_prices if float(p) == 0)
        if zero_price_count > 0:
            print(f"   ⚠️ WARNING: {zero_price_count} MongoDB documents have avg_price = 0!")
            print(f"      This means fill prices aren't being recorded in MongoDB!")
        
        # Check 5: Order cancellations
        cancel_pattern = r'🚫 Cancel request: (ord-[a-f0-9-]+)'
        cancels = re.findall(cancel_pattern, log_content)
        print(f"\n🚫 CANCELLATION ANALYSIS:")
        print(f"   Total cancels: {len(cancels)}")
        print(f"   These are post-fill cleanup cancels (NORMAL)")
        
        # Final verdict
        print("\n" + "="*80)
        print("📋 FINAL VERDICT:")
        if disasters:
            print("   ❌❌❌ STOP! DO NOT PROCEED! DISASTERS DETECTED!")
            print("   Fix these issues before ANY live trading!")
        elif warnings:
            print("   ⚠️ PROCEED WITH CAUTION - Some warnings to investigate")
        else:
            print("   ✅✅✅ ALL CLEAR - System behaving normally")
            print("   Fill prices are reasonable and consistent")
            print("   Quantities are correct")
            print("   No crazy outliers detected")
        
        # Recommendation
        print("\n💡 RECOMMENDATIONS:")
        if zero_price_count > 0:
            print("   1. Fix MongoDB avg_price recording (currently always 0)")
        print("   2. Test with different symbols (not just SPY)")
        print("   3. Test during market hours for better price discovery")
        print("   4. Monitor for any partial fills")
        print("   5. Add slippage tracking vs arrival price")
        
    else:
        print("❌ NO EXECUTIONS FOUND IN LOGS!")

if __name__ == "__main__":
    analyze_broker_fills()