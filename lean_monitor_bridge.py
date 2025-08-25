#!/usr/bin/env python3
"""
LEAN Monitor Bridge - Convert Orion data to lean-monitor-2 compatible format
Transforms our rich MongoDB data into the schema lean-monitor-2 expects
"""

import pymongo
import json
from datetime import datetime
import time

def create_lean_monitor_collection():
    """Create a collection with lean-monitor-2 compatible schema"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Create lean-monitor compatible collection
    lean_monitor_collection = db['lean_monitor_packets']
    
    print("🔗 Creating lean-monitor-2 compatible data...")
    
    # Get our recent orders with complete data
    recent_orders = list(db.orders.find({
        'order_id': {'$regex': 'ord-20250824'},
        'status': {'$in': ['WORKING', 'FILLED']}
    }).sort('timestamp', -1).limit(10))
    
    packets = []
    
    for order in recent_orders:
        # Create lean-monitor-2 compatible packet
        packet = {
            "Channel": f"order-{order.get('symbol', 'UNKNOWN')}",
            "Type": "OrderEvent", 
            "Message": json.dumps({
                "OrderId": order.get('order_id'),
                "Symbol": order.get('symbol'),
                "Side": order.get('side'),
                "Quantity": order.get('quantity', 0),
                "Status": order.get('status'),
                "Price": order.get('max_price', 0),
                "Timestamp": order.get('timestamp', datetime.now()).isoformat(),
                "AlpacaId": order.get('alpaca_id'),
                "Strategy": order.get('strategy_id'),
                "Urgency": order.get('urgency'),
                "LeanData": order.get('multi_broker_result', {})
            })
        }
        
        packets.append(packet)
        print(f"   📦 Created packet for {order.get('order_id')} - {order.get('symbol')}")
    
    # Insert lean-monitor compatible packets
    if packets:
        lean_monitor_collection.insert_many(packets)
        print(f"✅ Inserted {len(packets)} lean-monitor compatible packets")
    
    # Create index for better performance
    lean_monitor_collection.create_index("Channel")
    lean_monitor_collection.create_index("Type")
    
    print("🎯 lean-monitor-2 compatible collection created!")
    print("   Collection: lean_monitor_packets")
    print("   Fields: Channel, Type, Message")
    print("   Use this collection in lean-monitor-2")
    
    return len(packets)

def create_minimal_test_data():
    """Create minimal test data to verify lean-monitor-2 works"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Create simple test collection
    test_collection = db['lean_test']
    
    # Simple test packets
    test_packets = [
        {
            "Channel": "test-channel",
            "Type": "TestEvent",
            "Message": "Test message 1"
        },
        {
            "Channel": "order-DOGEUSD", 
            "Type": "OrderEvent",
            "Message": json.dumps({
                "OrderId": "test-order-1",
                "Symbol": "DOGEUSD",
                "Side": "BUY",
                "Quantity": 100,
                "Status": "FILLED",
                "Price": 0.23,
                "Timestamp": datetime.now().isoformat()
            })
        }
    ]
    
    test_collection.insert_many(test_packets)
    print("✅ Created lean_test collection with simple test data")
    print("   Try this collection first in lean-monitor-2")
    
    return len(test_packets)

if __name__ == "__main__":
    print("🚀 LEAN MONITOR BRIDGE")
    print("=" * 50)
    
    # Create test data first
    test_count = create_minimal_test_data()
    
    # Create full compatible data
    packet_count = create_lean_monitor_collection()
    
    print(f"\n🎯 READY FOR LEAN-MONITOR-2:")
    print(f"   1. Try collection: 'lean_test' ({test_count} simple packets)")
    print(f"   2. Try collection: 'lean_monitor_packets' ({packet_count} full packets)")
    print(f"   Database: orion")
    print(f"   Connection: mongodb://admin:gapmining123@localhost:27017/orion?authSource=admin")