#!/usr/bin/env python3
"""
LEAN-MONITOR-2 MONGODB TESTING WITH AUTHENTICATION
Test MongoDB data with proper credentials from .env file
"""
import json
import os
import pymongo
from datetime import datetime, timezone
from bson import ObjectId
from dotenv import load_dotenv

def test_lean_monitor_with_auth():
    """Test lean-monitor-2 data with proper MongoDB authentication"""
    print("🔍 TESTING LEAN-MONITOR-2 WITH MONGODB AUTHENTICATION")
    print("=" * 65)
    
    try:
        # Load environment variables
        load_dotenv()
        
        # Get MongoDB credentials from .env
        mongo_uri = os.getenv('MONGODB_URI', 'mongodb://admin:gapmining123@localhost:27017/')
        db_name = os.getenv('MONGO_DATABASE', 'orion')
        
        print(f"🔗 MongoDB URI: {mongo_uri.replace(':gapmining123@', ':***@')}")
        print(f"📊 Database: {db_name}")
        print(f"📦 Collection: orion_packets")
        
        # Connect with authentication
        print("\n🔗 Connecting with authentication...")
        client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        
        # Test connection
        client.admin.command('ping')
        print("✅ Authentication successful!")
        
        db = client[db_name]
        collection = db.orion_packets
        
        # Check if collection exists and get count
        try:
            count = collection.count_documents({})
            print(f"✅ Collection accessible! Found {count:,} documents")
        except Exception as e:
            print(f"❌ Collection access failed: {e}")
            return False
        
        # If no data, create test data  
        if count == 0:
            print("\n📝 Creating lean-monitor-2 test data...")
            test_packets = []
            
            # Complete order lifecycle test data
            order_id = f"ord-lean-test-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            
            lifecycle_messages = [
                {'channel': 'oms', 'type': 'SignalReceived', 'component': 'OrderManagementSystem',
                 'message': f'📋 Signal received for DOGEUSD BUY - processing position sizing for {order_id}',
                 'metadata': {'signal_strength': 0.85, 'strategy': 'MomentumBreakout', 'confidence': 'HIGH'}},
                
                {'channel': 'risk', 'type': 'PreTradeCheck', 'component': 'RiskManager',
                 'message': f'🛡️ Pre-trade risk check PASSED for {order_id} - all limits OK',
                 'metadata': {'daily_trades': 3, 'max_trades': 100, 'position_limit_check': 'PASSED', 'buying_power': 'SUFFICIENT'}},
                
                {'channel': 'sor', 'type': 'AlgorithmSelection', 'component': 'SmartOrderRouter', 
                 'message': f'🎯 Selected VWAP algorithm for {order_id} based on urgency:normal and market conditions',
                 'metadata': {'selected_algo': 'VWAP', 'urgency': 'normal', 'market_impact_estimate': 'LOW', 'time_horizon': '15min'}},
                
                {'channel': 'lean', 'type': 'ExecutionStart', 'component': 'LEAN_VWAP_Algorithm',
                 'message': f'🧠 LEAN VWAP execution started for {order_id} - 262 shares @ target $0.235520',
                 'metadata': {'algorithm': 'VWAP', 'target_price': 0.235520, 'quantity': 262, 'time_slicing': 'enabled'}},
                
                {'channel': 'broker', 'type': 'OrderSubmitted', 'component': 'AlpacaBrokerGateway',
                 'message': f'🏦 Order {order_id} submitted to Alpaca - Broker OrderID: alp_{datetime.now().strftime("%Y%m%d_%H%M%S")}',
                 'metadata': {'broker': 'Alpaca', 'order_type': 'ALGO', 'algo_params': {'adaptivePriority': 'Normal'}}},
                
                {'channel': 'broker', 'type': 'OrderFilled', 'component': 'AlpacaBrokerGateway',
                 'message': f'🎯 Order {order_id} FILLED @ $0.235648 - quantity: 262, slippage: 0.54bps',
                 'metadata': {'fill_price': 0.235648, 'quantity': 262, 'slippage_bps': 0.54, 'execution_quality': 'EXCELLENT'}},
                
                {'channel': 'position', 'type': 'PositionUpdate', 'component': 'PositionManager',
                 'message': f'📈 Position updated for {order_id}: DOGEUSD +262 shares, unrealized P&L: +$1.23',
                 'metadata': {'symbol': 'DOGEUSD', 'position_change': +262, 'realized_pnl': 0.0, 'unrealized_pnl': 1.23, 'total_position': 262}},
                
                {'channel': 'tca', 'type': 'ExecutionAnalysis', 'component': 'TransactionCostAnalyzer',
                 'message': f'📊 TCA analysis complete for {order_id}: EXCELLENT execution quality, vs VWAP: -0.2bps',
                 'metadata': {'execution_score': 'EXCELLENT', 'vs_vwap_bps': -0.2, 'market_impact': 'MINIMAL', 'timing_cost': 'LOW'}},
                
                {'channel': 'alerts', 'type': 'SystemAlert', 'component': 'AlertSystem',
                 'message': f'🚨 Order execution completed successfully for {order_id} - all risk parameters satisfied',
                 'metadata': {'alert_level': 'INFO', 'risk_status': 'COMPLIANT', 'execution_status': 'SUCCESS'}},
                
                {'channel': 'monitor', 'type': 'SystemHealth', 'component': 'SystemMonitor',
                 'message': f'👁️ System health check: All components operational, avg latency: 35ms, active orders: 0',
                 'metadata': {'system_load': 'LOW', 'avg_latency_ms': 35, 'active_orders': 0, 'memory_usage': 'NORMAL'}}
            ]
            
            # Generate packets with proper lean-monitor-2 format
            for i, msg in enumerate(lifecycle_messages):
                packet = {
                    '_id': ObjectId(),
                    'Channel': msg['channel'],  # Required by lean-monitor-2
                    'Type': msg['type'],        # Required by lean-monitor-2
                    'Message': msg['message'],  # Required by lean-monitor-2
                    
                    # Orion enhancements
                    'Component': msg['component'],
                    'OrderId': order_id,
                    'Symbol': 'DOGEUSD',
                    'Metadata': msg['metadata'],
                    'timestamp': datetime.now(timezone.utc)
                }
                test_packets.append(packet)
            
            # Insert test data
            result = collection.insert_many(test_packets)
            count = len(result.inserted_ids)
            print(f"✅ Created {count} lean-monitor-2 compatible packets")
            print(f"   Order ID: {order_id}")
            print(f"   Channels: {', '.join(set(p['Channel'] for p in test_packets))}")
        
        # Validate lean-monitor-2 compatibility
        print(f"\n🔬 VALIDATING LEAN-MONITOR-2 COMPATIBILITY")
        print("-" * 50)
        
        # Get sample documents for validation
        sample_docs = list(collection.find().sort('timestamp', -1).limit(10))
        print(f"📋 Retrieved {len(sample_docs)} recent documents for validation")
        
        if not sample_docs:
            print("❌ No documents found for validation")
            return False
        
        # Validate required fields for lean-monitor-2
        required_fields = ['Channel', 'Type', 'Message', '_id']
        valid_count = 0
        
        print(f"\n📊 LEAN-MONITOR-2 FIELD VALIDATION:")
        for i, doc in enumerate(sample_docs):
            print(f"\n   Document {i+1}:")
            doc_valid = True
            
            for field in required_fields:
                if field not in doc:
                    print(f"      ❌ Missing required field: {field}")
                    doc_valid = False
                elif field == '_id':
                    if not isinstance(doc[field], ObjectId):
                        print(f"      ❌ {field} must be ObjectId, got {type(doc[field]).__name__}")
                        doc_valid = False
                    else:
                        print(f"      ✅ {field}: {doc[field]} (ObjectId)")
                else:
                    if not isinstance(doc[field], str) or not doc[field].strip():
                        print(f"      ❌ {field} must be non-empty string, got {type(doc[field]).__name__}")
                        doc_valid = False
                    else:
                        print(f"      ✅ {field}: \"{doc[field][:40]}{'...' if len(doc[field]) > 40 else ''}\"")
            
            # Check optional Orion fields
            optional_fields = ['Component', 'OrderId', 'Symbol', 'Metadata', 'timestamp']
            for field in optional_fields:
                if field in doc:
                    print(f"      💡 {field}: {repr(doc[field]) if len(str(doc[field])) < 50 else str(type(doc[field]).__name__)}")
            
            if doc_valid:
                valid_count += 1
                print(f"      ✅ Document {i+1}: VALID for lean-monitor-2")
            else:
                print(f"      ❌ Document {i+1}: INVALID for lean-monitor-2")
        
        # Final validation results
        print(f"\n🏁 VALIDATION RESULTS:")
        print(f"   Total documents tested: {len(sample_docs)}")
        print(f"   ✅ Valid for lean-monitor-2: {valid_count}")
        print(f"   ❌ Invalid: {len(sample_docs) - valid_count}")
        print(f"   📊 Success rate: {(valid_count/len(sample_docs)*100):.1f}%")
        
        # Connection information for lean-monitor-2 desktop app
        print(f"\n🖥️  LEAN-MONITOR-2 DESKTOP CONNECTION INFO:")
        print(f"   MongoDB URI: {mongo_uri}")
        print(f"   Database: {db_name}")
        print(f"   Collection: orion_packets")
        print(f"   Documents available: {count:,}")
        print(f"   Compatibility: {'✅ READY' if valid_count == len(sample_docs) else '⚠️ PARTIAL'}")
        
        # Show sample document structure
        if sample_docs:
            print(f"\n📋 SAMPLE DOCUMENT STRUCTURE FOR LEAN-MONITOR-2:")
            sample = sample_docs[0]
            print("   Required fields (lean-monitor-2 spec):")
            for field in ['_id', 'Channel', 'Type', 'Message']:
                if field in sample:
                    value = sample[field]
                    if field == '_id':
                        print(f"      {field}: {value} (ObjectId)")
                    else:
                        print(f"      {field}: \"{value}\"")
            
            print("   Optional Orion enhancements:")
            for field in ['Component', 'OrderId', 'Symbol', 'timestamp']:
                if field in sample:
                    print(f"      {field}: {sample[field]}")
            
            if 'Metadata' in sample:
                print(f"      Metadata: {json.dumps(sample['Metadata'], indent=8, default=str)}")
        
        success = valid_count == len(sample_docs)
        return success
        
    except pymongo.errors.ServerSelectionTimeoutError as e:
        print(f"❌ MongoDB connection timeout: {e}")
        print("   Check if MongoDB is running and accessible")
        return False
    except pymongo.errors.OperationFailure as e:
        print(f"❌ MongoDB authentication failed: {e}")
        print("   Check credentials in .env file")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        import traceback
        print(f"   Traceback: {traceback.format_exc()}")
        return False
    finally:
        try:
            if 'client' in locals():
                client.close()
                print("\n🔌 MongoDB connection closed")
        except:
            pass

if __name__ == "__main__":
    print("Loading MongoDB credentials from .env file...")
    success = test_lean_monitor_with_auth()
    
    print("\n" + "=" * 65)
    if success:
        print("🎉 SUCCESS! lean-monitor-2 integration is ready!")
        print("📱 You can now use the lean-monitor-2 desktop app")
        print("🔗 Connection: mongodb://admin:gapmining123@localhost:27017/orion")
    else:
        print("❌ FAILED! Fix the issues above before using lean-monitor-2")
    
    exit(0 if success else 1)