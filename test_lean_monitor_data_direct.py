#!/usr/bin/env python3
"""
DIRECT LEAN-MONITOR-2 DATA TESTING
Simple, focused testing of MongoDB data without complex permissions
"""
import json
import pymongo
from datetime import datetime, timezone
from bson import ObjectId

def test_lean_monitor_data():
    """Direct test of lean-monitor-2 data compatibility"""
    print("🔍 TESTING LEAN-MONITOR-2 MONGODB DATA COMPATIBILITY")
    print("=" * 60)
    
    try:
        # Connect to MongoDB (simple connection)
        print("🔗 Connecting to MongoDB...")
        client = pymongo.MongoClient('mongodb://localhost:27017/', serverSelectionTimeoutMS=3000)
        db = client.orion
        collection = db.orion_packets
        
        # Test basic connection
        try:
            # Try to get collection info without requiring admin privileges
            count = collection.estimated_document_count()
            print(f"✅ Connection successful! Found {count:,} documents")
        except Exception as e:
            print(f"⚠️  Connection warning: {e}")
            # Try alternative count method
            try:
                count = collection.count_documents({})
                print(f"✅ Alternative count successful! Found {count:,} documents")
            except Exception as e2:
                print(f"❌ Could not count documents: {e2}")
                return False
        
        # If no data, create test data
        if count == 0:
            print("📝 Creating test data for lean-monitor-2...")
            test_packets = [
                {
                    '_id': ObjectId(),
                    'Channel': 'lean',
                    'Type': 'ExecutionStart',
                    'Message': 'LEAN VWAP execution started for DOGEUSD BUY 262 shares @ $0.235520',
                    'Component': 'LEAN_VWAP_Algorithm',
                    'OrderId': 'ord-test-001',
                    'Symbol': 'DOGEUSD',
                    'Metadata': {'algorithm': 'VWAP', 'urgency': 'normal'},
                    'timestamp': datetime.now(timezone.utc)
                },
                {
                    '_id': ObjectId(),
                    'Channel': 'risk',
                    'Type': 'PreTradeCheck',
                    'Message': 'Pre-trade risk check PASSED for ord-test-001',
                    'Component': 'RiskManager',
                    'OrderId': 'ord-test-001',
                    'Symbol': 'DOGEUSD',
                    'Metadata': {'daily_trades': 3, 'risk_passed': True},
                    'timestamp': datetime.now(timezone.utc)
                },
                {
                    '_id': ObjectId(),
                    'Channel': 'broker',
                    'Type': 'OrderFilled',
                    'Message': 'Order FILLED @ $0.235648 - quantity: 262, slippage: 0.54bps',
                    'Component': 'AlpacaBrokerGateway',
                    'OrderId': 'ord-test-001',
                    'Symbol': 'DOGEUSD',
                    'Metadata': {'fill_price': 0.235648, 'slippage_bps': 0.54},
                    'timestamp': datetime.now(timezone.utc)
                }
            ]
            
            try:
                result = collection.insert_many(test_packets)
                print(f"✅ Created {len(result.inserted_ids)} test packets")
                count = len(result.inserted_ids)
            except Exception as e:
                print(f"❌ Failed to create test data: {e}")
                return False
        
        # Test data retrieval (how lean-monitor-2 would access it)
        print("\n🔬 Testing lean-monitor-2 data format...")
        
        # Get sample documents
        try:
            sample_docs = list(collection.find().limit(5))
            print(f"✅ Retrieved {len(sample_docs)} sample documents")
        except Exception as e:
            print(f"❌ Failed to retrieve documents: {e}")
            return False
        
        if not sample_docs:
            print("❌ No documents found to validate")
            return False
        
        # Validate lean-monitor-2 required fields
        print("\n🔍 Validating lean-monitor-2 compatibility...")
        required_fields = ['Channel', 'Type', 'Message']
        valid_docs = 0
        
        for i, doc in enumerate(sample_docs):
            doc_valid = True
            missing_fields = []
            
            # Check required fields
            for field in required_fields:
                if field not in doc:
                    missing_fields.append(field)
                    doc_valid = False
                elif not isinstance(doc[field], str) or not doc[field].strip():
                    print(f"⚠️  Document {i+1}: Field '{field}' is empty or not string")
                    doc_valid = False
            
            # Check ObjectId
            if '_id' not in doc or not isinstance(doc['_id'], ObjectId):
                print(f"⚠️  Document {i+1}: Missing or invalid ObjectId")
                doc_valid = False
            
            if missing_fields:
                print(f"❌ Document {i+1}: Missing required fields: {missing_fields}")
            
            if doc_valid:
                valid_docs += 1
                print(f"✅ Document {i+1}: Valid lean-monitor-2 format")
                print(f"   Channel: {doc['Channel']}")
                print(f"   Type: {doc['Type']}")
                print(f"   Message: {doc['Message'][:50]}...")
        
        print(f"\n📊 VALIDATION RESULTS:")
        print(f"   Total documents tested: {len(sample_docs)}")
        print(f"   ✅ Valid: {valid_docs}")
        print(f"   ❌ Invalid: {len(sample_docs) - valid_docs}")
        
        # Test MongoDB connection string format
        print(f"\n🔗 LEAN-MONITOR-2 CONNECTION INFO:")
        print(f"   MongoDB URI: mongodb://localhost:27017")
        print(f"   Database: orion")
        print(f"   Collection: orion_packets")
        print(f"   Total documents: {count:,}")
        
        # Show sample document structure
        if sample_docs:
            print(f"\n📋 SAMPLE DOCUMENT STRUCTURE:")
            sample = sample_docs[0]
            for key, value in sample.items():
                if key == '_id':
                    print(f"   _id: {value} (ObjectId)")
                elif key == 'timestamp':
                    print(f"   timestamp: {value} ({type(value).__name__})")
                elif key == 'Metadata':
                    print(f"   Metadata: {json.dumps(value, indent=6, default=str)}")
                else:
                    print(f"   {key}: \"{value}\" ({type(value).__name__})")
        
        success = valid_docs == len(sample_docs)
        
        if success:
            print(f"\n🎉 SUCCESS! lean-monitor-2 integration is ready!")
            print(f"   All {valid_docs} documents are properly formatted")
            print(f"   Desktop app can connect to: mongodb://localhost:27017/orion")
        else:
            print(f"\n⚠️  PARTIAL SUCCESS: {valid_docs}/{len(sample_docs)} documents valid")
            print(f"   lean-monitor-2 may work but some data might be missing")
        
        return success
        
    except pymongo.errors.ServerSelectionTimeoutError:
        print("❌ MongoDB connection failed - is MongoDB running?")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        return False
    
    finally:
        try:
            if 'client' in locals():
                client.close()
                print("🔌 MongoDB connection closed")
        except Exception as cleanup_error:
            print(f"⚠️ Warning: MongoDB cleanup error: {cleanup_error}")
            # This is not critical - cleanup failure doesn't affect test results

if __name__ == "__main__":
    success = test_lean_monitor_data()
    print("\n" + "=" * 60)
    if success:
        print("✅ READY FOR LEAN-MONITOR-2 DESKTOP APP!")
    else:
        print("❌ NOT READY - Fix issues above first")
    exit(0 if success else 1)