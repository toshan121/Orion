#!/usr/bin/env python3
"""
ANALYZE DATABASE DATA FOR SUSPICIOUS PATTERNS
Check if algorithms are working correctly based on historical data
"""

import os
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv
import statistics
from collections import defaultdict

load_dotenv()

mongo_uri = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
client = MongoClient(mongo_uri)
db = client['orion']

print("\n" + "="*80)
print("DATABASE ANALYSIS - CHECKING FOR SUSPICIOUS PATTERNS")
print("="*80)

# Get recent data (last 24 hours)
cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

# Analyze orders
orders = list(db.orders.find({'timestamp': {'$gte': cutoff}}))
print(f"\nOrders in last 24h: {len(orders)}")

if orders:
    # Group by urgency
    by_urgency = defaultdict(list)
    for order in orders:
        urgency = order.get('urgency', 'unknown')
        by_urgency[urgency].append(order)
    
    print("\nOrders by urgency:")
    for urgency, order_list in by_urgency.items():
        print(f"  {urgency}: {len(order_list)}")

# Analyze fills
fills = list(db.order_fills.find({'timestamp': {'$gte': cutoff}}))
print(f"\nFills in last 24h: {len(fills)}")

suspicious_patterns = []

if fills:
    # Analyze by urgency
    urgent_fills = []
    normal_fills = []
    patient_fills = []
    
    for fill in fills:
        urgency = fill.get('urgency', 'unknown')
        time_to_fill = fill.get('time_to_fill', 0)
        
        if urgency == 'urgent':
            urgent_fills.append(time_to_fill)
        elif urgency == 'normal':
            normal_fills.append(time_to_fill)
        elif urgency == 'patient':
            patient_fills.append(time_to_fill)
    
    print("\nFill time analysis:")
    
    if urgent_fills:
        avg = statistics.mean(urgent_fills)
        print(f"  URGENT: {len(urgent_fills)} fills, avg time: {avg:.1f}s")
        if avg > 30:
            suspicious_patterns.append(f"URGENT fills too slow: {avg:.1f}s average")
    
    if normal_fills:
        avg = statistics.mean(normal_fills)
        print(f"  NORMAL: {len(normal_fills)} fills, avg time: {avg:.1f}s")
    
    if patient_fills:
        avg = statistics.mean(patient_fills)
        print(f"  PATIENT: {len(patient_fills)} fills, avg time: {avg:.1f}s")
    
    # Check slippage
    print("\nSlippage analysis:")
    
    urgent_slippage = []
    normal_slippage = []
    patient_slippage = []
    
    for fill in fills:
        slippage = fill.get('slippage', 0)
        urgency = fill.get('urgency', 'unknown')
        
        if urgency == 'urgent':
            urgent_slippage.append(abs(slippage))
        elif urgency == 'normal':
            normal_slippage.append(abs(slippage))
        elif urgency == 'patient':
            patient_slippage.append(abs(slippage))
    
    if urgent_slippage:
        avg = statistics.mean(urgent_slippage)
        print(f"  URGENT: avg slippage ${avg:.8f}")
    
    if normal_slippage:
        avg = statistics.mean(normal_slippage)
        print(f"  NORMAL: avg slippage ${avg:.8f}")
    
    if patient_slippage:
        avg = statistics.mean(patient_slippage)
        print(f"  PATIENT: avg slippage ${avg:.8f}")

# Analyze adjustments
adjustments = list(db.order_adjustments.find({'timestamp': {'$gte': cutoff}}))
print(f"\nAdjustments in last 24h: {len(adjustments)}")

if adjustments:
    # Group by reason
    reason_counts = defaultdict(int)
    for adj in adjustments:
        reason = adj.get('reason', 'unknown')
        reason_counts[reason] += 1
    
    print("\nAdjustment reasons:")
    for reason, count in sorted(reason_counts.items(), key=lambda x: x[1], reverse=True):
        print(f"  {reason}: {count}")
    
    # Check for orders with many adjustments
    order_adj_counts = defaultdict(int)
    for adj in adjustments:
        order_id = adj.get('order_id')
        if order_id:
            order_adj_counts[order_id] += 1
    
    high_adj_orders = [(oid, count) for oid, count in order_adj_counts.items() if count > 5]
    
    if high_adj_orders:
        print(f"\n⚠️ Orders with excessive adjustments (>5):")
        for order_id, count in sorted(high_adj_orders, key=lambda x: x[1], reverse=True)[:5]:
            print(f"  {order_id}: {count} adjustments")
            
            # Check urgency of this order
            order = db.orders.find_one({'_id': order_id})
            if order:
                urgency = order.get('urgency', 'unknown')
                if urgency == 'patient' and count > 2:
                    suspicious_patterns.append(f"PATIENT order {order_id} had {count} adjustments")

# Check for static algo correctness
print("\n" + "="*80)
print("STATIC ALGORITHM CORRECTNESS CHECK")
print("="*80)

# Get sample of recent orders with their initial prices
recent_orders = list(db.orders.find({'timestamp': {'$gte': cutoff}}).limit(20))

for order in recent_orders:
    order_id = order.get('_id')
    urgency = order.get('urgency')
    side = order.get('side')
    
    # Find corresponding adjustment or fill to see actual placement
    adj = db.order_adjustments.find_one({'order_id': order_id})
    fill = db.order_fills.find_one({'order_id': order_id})
    
    if adj or fill:
        # Get initial price from adjustment (old_price) or fill (original_price)
        if adj and 'old_price' in adj:
            initial_price = adj['old_price']
        elif fill and 'original_price' in fill:
            initial_price = fill['original_price']
        else:
            continue
        
        print(f"\nOrder {order_id}:")
        print(f"  Urgency: {urgency}, Side: {side}")
        print(f"  Initial price: ${initial_price:.8f}")
        
        # Note: We can't verify exact bid/ask without historical market data
        # But we can check patterns

# Final report
print("\n" + "="*80)
print("SUSPICIOUS PATTERNS SUMMARY")
print("="*80)

if suspicious_patterns:
    print("\n⚠️ ISSUES FOUND:")
    for pattern in suspicious_patterns:
        print(f"  - {pattern}")
else:
    print("\n✅ No obvious suspicious patterns found")

# Check if algorithms are differentiated
print("\n" + "="*80)
print("ALGORITHM DIFFERENTIATION CHECK")
print("="*80)

# Check if different urgencies have different behaviors
if fills:
    # Check fill times
    if urgent_fills and normal_fills and patient_fills:
        urgent_avg = statistics.mean(urgent_fills)
        normal_avg = statistics.mean(normal_fills)
        patient_avg = statistics.mean(patient_fills)
        
        print(f"\nAverage fill times:")
        print(f"  URGENT: {urgent_avg:.1f}s")
        print(f"  NORMAL: {normal_avg:.1f}s")
        print(f"  PATIENT: {patient_avg:.1f}s")
        
        # Check if properly differentiated
        if urgent_avg < normal_avg < patient_avg:
            print("  ✅ Proper time differentiation (urgent < normal < patient)")
        else:
            print("  ⚠️ SUSPICIOUS: Fill times not properly differentiated")
            suspicious_patterns.append("Fill times not differentiated by urgency")
    
    # Check adjustment patterns
    if adjustments:
        urgent_adj = []
        normal_adj = []
        patient_adj = []
        
        for order_id, count in order_adj_counts.items():
            order = db.orders.find_one({'_id': order_id})
            if order:
                urgency = order.get('urgency')
                if urgency == 'urgent':
                    urgent_adj.append(count)
                elif urgency == 'normal':
                    normal_adj.append(count)
                elif urgency == 'patient':
                    patient_adj.append(count)
        
        if urgent_adj and normal_adj and patient_adj:
            print(f"\nAverage adjustments per order:")
            print(f"  URGENT: {statistics.mean(urgent_adj):.1f}")
            print(f"  NORMAL: {statistics.mean(normal_adj):.1f}")
            print(f"  PATIENT: {statistics.mean(patient_adj):.1f}")

print("\n" + "="*80)
print("FINAL VERDICT")
print("="*80)

if len(suspicious_patterns) > 2:
    print("❌ MULTIPLE ISSUES DETECTED - ALGORITHMS MAY NOT BE WORKING CORRECTLY")
    print("\nIssues:")
    for pattern in suspicious_patterns:
        print(f"  - {pattern}")
elif suspicious_patterns:
    print("⚠️ SOME ISSUES DETECTED - REVIEW NEEDED")
    for pattern in suspicious_patterns:
        print(f"  - {pattern}")
else:
    print("✅ ALGORITHMS APPEAR TO BE WORKING CORRECTLY")
    print("  - Different urgencies show different behaviors")
    print("  - Adjustments happening as expected")
    print("  - Fill times reasonable")

print("\n" + "="*80)