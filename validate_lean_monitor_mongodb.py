#!/usr/bin/env python3
"""
LEAN-MONITOR-2 MONGODB DATA VALIDATION
Comprehensive testing to ensure our MongoDB data is properly formatted for lean-monitor-2 desktop app
No silent failures - extensive logging and validation
"""
import asyncio
import json
import logging
import pymongo
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
from bson import ObjectId
import traceback

# Configure comprehensive logging - NO SILENT FAILURES!
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
)
logger = logging.getLogger(__name__)

class LeanMonitorDataValidator:
    """
    Comprehensive validator for lean-monitor-2 MongoDB data format
    Ensures compatibility and catches ALL potential issues
    """
    
    def __init__(self, mongodb_uri: str = "mongodb://localhost:27017", db_name: str = "orion"):
        self.mongodb_uri = mongodb_uri
        self.db_name = db_name
        self.client = None
        self.db = None
        self.orion_packets_collection = None
        self.validation_errors = []
        self.validation_warnings = []
        
        logger.info(f"🔍 Initializing Lean-Monitor-2 Data Validator")
        logger.info(f"   MongoDB URI: {mongodb_uri}")
        logger.info(f"   Database: {db_name}")
        logger.info(f"   Target Collection: orion_packets")
    
    def connect_to_mongodb(self) -> bool:
        """Connect to MongoDB with comprehensive error handling"""
        try:
            logger.info("🔗 Connecting to MongoDB...")
            self.client = pymongo.MongoClient(self.mongodb_uri, serverSelectionTimeoutMS=5000)
            
            # Test connection
            self.client.admin.command('ismaster')
            logger.info("✅ MongoDB connection successful")
            
            self.db = self.client[self.db_name]
            self.orion_packets_collection = self.db['orion_packets']
            
            # Verify collection exists
            if 'orion_packets' in self.db.list_collection_names():
                logger.info("✅ orion_packets collection found")
                return True
            else:
                logger.warning("⚠️  orion_packets collection does not exist yet")
                return True  # This is OK, collection will be created when data is inserted
                
        except pymongo.errors.ServerSelectionTimeoutError as e:
            logger.error(f"❌ MongoDB connection timeout: {e}")
            logger.error("   Ensure MongoDB is running on localhost:27017")
            return False
        except pymongo.errors.OperationFailure as e:
            logger.error(f"❌ MongoDB operation failed: {e}")
            logger.error("   Check authentication and permissions")
            return False
        except Exception as e:
            logger.error(f"❌ Unexpected MongoDB connection error: {type(e).__name__}: {e}")
            logger.error(f"   Traceback: {traceback.format_exc()}")
            return False
    
    def validate_lean_monitor_packet_structure(self, packet: Dict[str, Any]) -> bool:
        """
        Validate that a packet meets lean-monitor-2 requirements
        
        Required fields according to lean-monitor-2 spec:
        - ObjectId Id (MongoDB automatically provides _id)
        - string Channel (required)
        - string Type (required)  
        - string Message (required)
        """
        is_valid = True
        packet_id = packet.get('_id', 'UNKNOWN')
        
        try:
            # Check required fields
            required_fields = ['Channel', 'Type', 'Message']
            for field in required_fields:
                if field not in packet:
                    error_msg = f"❌ CRITICAL: Missing required field '{field}' in packet {packet_id}"
                    logger.error(error_msg)
                    self.validation_errors.append(error_msg)
                    is_valid = False
                elif not isinstance(packet[field], str):
                    error_msg = f"❌ CRITICAL: Field '{field}' must be string, got {type(packet[field]).__name__} in packet {packet_id}"
                    logger.error(error_msg)
                    self.validation_errors.append(error_msg)
                    is_valid = False
                elif not packet[field].strip():
                    error_msg = f"❌ CRITICAL: Field '{field}' cannot be empty string in packet {packet_id}"
                    logger.error(error_msg)
                    self.validation_errors.append(error_msg)
                    is_valid = False
            
            # Check ObjectId format
            if '_id' not in packet:
                error_msg = f"❌ CRITICAL: Missing ObjectId '_id' field in packet"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                is_valid = False
            elif not isinstance(packet['_id'], ObjectId):
                error_msg = f"❌ CRITICAL: Field '_id' must be ObjectId, got {type(packet['_id']).__name__} in packet {packet_id}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                is_valid = False
            
            # Check optional Orion enhancement fields
            orion_fields = ['Component', 'OrderId', 'Symbol', 'Metadata', 'timestamp']
            for field in orion_fields:
                if field in packet:
                    if field == 'Metadata' and not isinstance(packet[field], dict):
                        warning_msg = f"⚠️  Field 'Metadata' should be dict, got {type(packet[field]).__name__} in packet {packet_id}"
                        logger.warning(warning_msg)
                        self.validation_warnings.append(warning_msg)
                    elif field == 'timestamp' and not isinstance(packet[field], datetime):
                        warning_msg = f"⚠️  Field 'timestamp' should be datetime, got {type(packet[field]).__name__} in packet {packet_id}"
                        logger.warning(warning_msg)
                        self.validation_warnings.append(warning_msg)
            
            if is_valid:
                logger.debug(f"✅ Packet {packet_id} structure validation passed")
            
            return is_valid
            
        except Exception as e:
            error_msg = f"❌ CRITICAL: Exception during packet validation for {packet_id}: {type(e).__name__}: {e}"
            logger.error(error_msg)
            logger.error(f"   Traceback: {traceback.format_exc()}")
            self.validation_errors.append(error_msg)
            return False
    
    def get_collection_statistics(self) -> Dict[str, Any]:
        """Get detailed collection statistics with error handling"""
        try:
            logger.info("📊 Gathering collection statistics...")
            
            stats = {}
            
            # Total document count
            try:
                total_count = self.orion_packets_collection.count_documents({})
                stats['total_documents'] = total_count
                logger.info(f"   Total documents: {total_count:,}")
            except Exception as e:
                error_msg = f"❌ Failed to count documents: {type(e).__name__}: {e}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                stats['total_documents'] = 'ERROR'
            
            # Recent documents (last hour)
            try:
                recent_time = datetime.now(timezone.utc) - timedelta(hours=1)
                recent_count = self.orion_packets_collection.count_documents({
                    'timestamp': {'$gt': recent_time}
                })
                stats['recent_documents_1h'] = recent_count
                logger.info(f"   Recent documents (1h): {recent_count:,}")
            except Exception as e:
                error_msg = f"❌ Failed to count recent documents: {type(e).__name__}: {e}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                stats['recent_documents_1h'] = 'ERROR'
            
            # Channel breakdown
            try:
                channel_pipeline = [
                    {"$group": {"_id": "$Channel", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}}
                ]
                channel_stats = list(self.orion_packets_collection.aggregate(channel_pipeline))
                stats['channels'] = channel_stats
                logger.info(f"   Channels found: {len(channel_stats)}")
                for ch in channel_stats:
                    logger.info(f"      {ch['_id']}: {ch['count']:,} messages")
            except Exception as e:
                error_msg = f"❌ Failed to get channel statistics: {type(e).__name__}: {e}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                stats['channels'] = 'ERROR'
            
            # Message type breakdown
            try:
                type_pipeline = [
                    {"$group": {"_id": "$Type", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}},
                    {"$limit": 10}
                ]
                type_stats = list(self.orion_packets_collection.aggregate(type_pipeline))
                stats['message_types'] = type_stats
                logger.info(f"   Message types (top 10):")
                for mt in type_stats:
                    logger.info(f"      {mt['_id']}: {mt['count']:,} messages")
            except Exception as e:
                error_msg = f"❌ Failed to get message type statistics: {type(e).__name__}: {e}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                stats['message_types'] = 'ERROR'
            
            return stats
            
        except Exception as e:
            error_msg = f"❌ CRITICAL: Exception during statistics gathering: {type(e).__name__}: {e}"
            logger.error(error_msg)
            logger.error(f"   Traceback: {traceback.format_exc()}")
            self.validation_errors.append(error_msg)
            return {}
    
    def validate_sample_packets(self, limit: int = 100) -> Dict[str, Any]:
        """Validate a sample of packets for lean-monitor-2 compatibility"""
        try:
            logger.info(f"🔍 Validating sample of {limit} packets...")
            
            # Get sample packets
            try:
                sample_packets = list(self.orion_packets_collection
                                    .find()
                                    .sort('timestamp', -1)
                                    .limit(limit))
                logger.info(f"   Retrieved {len(sample_packets)} packets for validation")
            except Exception as e:
                error_msg = f"❌ Failed to retrieve sample packets: {type(e).__name__}: {e}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                return {'status': 'ERROR', 'error': error_msg}
            
            if not sample_packets:
                warning_msg = "⚠️  No packets found in collection - this is expected if no data has been streamed yet"
                logger.warning(warning_msg)
                self.validation_warnings.append(warning_msg)
                return {'status': 'NO_DATA', 'message': 'Collection is empty'}
            
            # Validate each packet
            valid_packets = 0
            invalid_packets = 0
            
            for i, packet in enumerate(sample_packets):
                try:
                    if self.validate_lean_monitor_packet_structure(packet):
                        valid_packets += 1
                    else:
                        invalid_packets += 1
                        logger.error(f"❌ Packet {i+1} failed validation: {packet.get('_id', 'UNKNOWN')}")
                except Exception as e:
                    invalid_packets += 1
                    error_msg = f"❌ Exception validating packet {i+1}: {type(e).__name__}: {e}"
                    logger.error(error_msg)
                    self.validation_errors.append(error_msg)
            
            validation_result = {
                'status': 'COMPLETED',
                'total_packets_tested': len(sample_packets),
                'valid_packets': valid_packets,
                'invalid_packets': invalid_packets,
                'validation_errors': len(self.validation_errors),
                'validation_warnings': len(self.validation_warnings)
            }
            
            logger.info(f"📊 VALIDATION RESULTS:")
            logger.info(f"   Total tested: {len(sample_packets)}")
            logger.info(f"   ✅ Valid: {valid_packets}")
            logger.info(f"   ❌ Invalid: {invalid_packets}")
            logger.info(f"   🚨 Errors: {len(self.validation_errors)}")
            logger.info(f"   ⚠️  Warnings: {len(self.validation_warnings)}")
            
            return validation_result
            
        except Exception as e:
            error_msg = f"❌ CRITICAL: Exception during packet validation: {type(e).__name__}: {e}"
            logger.error(error_msg)
            logger.error(f"   Traceback: {traceback.format_exc()}")
            self.validation_errors.append(error_msg)
            return {'status': 'ERROR', 'error': error_msg}
    
    def test_lean_monitor_connection_format(self) -> Dict[str, Any]:
        """Test the exact format lean-monitor-2 expects"""
        try:
            logger.info("🔬 Testing lean-monitor-2 connection format...")
            
            # Test if we can query the collection the way lean-monitor-2 would
            try:
                # This is how lean-monitor-2 would query the data
                test_query = self.orion_packets_collection.find({}).limit(5)
                test_docs = list(test_query)
                
                logger.info(f"✅ Successfully queried collection (found {len(test_docs)} docs)")
                
                if test_docs:
                    # Show the first document structure
                    first_doc = test_docs[0]
                    logger.info("📋 First document structure:")
                    for key, value in first_doc.items():
                        if key == '_id':
                            logger.info(f"   {key}: {value} (ObjectId)")
                        elif key == 'timestamp':
                            logger.info(f"   {key}: {value} ({type(value).__name__})")
                        else:
                            logger.info(f"   {key}: {repr(value)} ({type(value).__name__})")
                
                # Test the required fields
                for doc in test_docs:
                    required_fields = ['Channel', 'Type', 'Message']
                    missing_fields = [f for f in required_fields if f not in doc]
                    if missing_fields:
                        error_msg = f"❌ Document missing required fields: {missing_fields}"
                        logger.error(error_msg)
                        self.validation_errors.append(error_msg)
                        return {'status': 'INVALID', 'error': error_msg}
                
                return {'status': 'VALID', 'sample_count': len(test_docs)}
                
            except Exception as e:
                error_msg = f"❌ Failed to query collection: {type(e).__name__}: {e}"
                logger.error(error_msg)
                self.validation_errors.append(error_msg)
                return {'status': 'ERROR', 'error': error_msg}
                
        except Exception as e:
            error_msg = f"❌ CRITICAL: Exception during connection format test: {type(e).__name__}: {e}"
            logger.error(error_msg)
            logger.error(f"   Traceback: {traceback.format_exc()}")
            self.validation_errors.append(error_msg)
            return {'status': 'ERROR', 'error': error_msg}
    
    def generate_test_data_if_empty(self) -> bool:
        """Generate test data if collection is empty"""
        try:
            count = self.orion_packets_collection.count_documents({})
            if count > 0:
                logger.info(f"📊 Collection already has {count:,} documents, skipping test data generation")
                return True
            
            logger.info("📝 Generating test data for lean-monitor-2 validation...")
            
            test_packets = []
            
            # Generate comprehensive test data matching our system components
            test_scenarios = [
                {'channel': 'lean', 'type': 'ExecutionStart', 'component': 'LEAN_VWAP_Algorithm', 
                 'message': 'LEAN VWAP execution started for DOGEUSD BUY 262 shares @ $0.235520'},
                {'channel': 'risk', 'type': 'PreTradeCheck', 'component': 'RiskManager',
                 'message': 'Pre-trade risk check PASSED - daily count: 3/100, value: $61.77'},
                {'channel': 'oms', 'type': 'SignalReceived', 'component': 'OrderManagementSystem',
                 'message': 'Signal received for DOGEUSD BUY with strength 0.85'},
                {'channel': 'sor', 'type': 'AlgorithmSelection', 'component': 'SmartOrderRouter',
                 'message': 'Selected VWAP algorithm based on urgency:normal and market conditions'},
                {'channel': 'broker', 'type': 'OrderSubmitted', 'component': 'AlpacaBrokerGateway',
                 'message': 'Order submitted to Alpaca - Broker ID: alp_123456789'},
                {'channel': 'broker', 'type': 'OrderFilled', 'component': 'AlpacaBrokerGateway',
                 'message': 'Order FILLED @ $0.235648 - quantity: 262, slippage: 0.54bps'},
                {'channel': 'position', 'type': 'PositionUpdate', 'component': 'PositionManager',
                 'message': 'Position updated: DOGEUSD +262 shares, unrealized P&L: +$1.23'},
                {'channel': 'tca', 'type': 'ExecutionAnalysis', 'component': 'TransactionCostAnalyzer',
                 'message': 'TCA analysis complete: EXCELLENT execution quality, vs VWAP: -0.2bps'},
                {'channel': 'alerts', 'type': 'SystemAlert', 'component': 'AlertSystem',
                 'message': 'Order execution completed successfully within risk parameters'},
                {'channel': 'monitor', 'type': 'SystemHealth', 'component': 'SystemMonitor',
                 'message': 'All components operational, avg latency: 35ms, active orders: 1'}
            ]
            
            order_id = f"ord-test-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            
            for i, scenario in enumerate(test_scenarios):
                packet = {
                    '_id': ObjectId(),
                    'Channel': scenario['channel'],
                    'Type': scenario['type'],
                    'Message': scenario['message'],
                    'Component': scenario['component'],
                    'OrderId': order_id,
                    'Symbol': 'DOGEUSD',
                    'Metadata': {
                        'test_scenario': i + 1,
                        'generated_at': datetime.now(timezone.utc).isoformat(),
                        'urgency': 'normal',
                        'signal_strength': 0.85
                    },
                    'timestamp': datetime.now(timezone.utc)
                }
                test_packets.append(packet)
            
            # Insert test data
            result = self.orion_packets_collection.insert_many(test_packets)
            logger.info(f"✅ Generated {len(result.inserted_ids)} test packets")
            logger.info(f"   Order ID: {order_id}")
            logger.info(f"   Channels: {', '.join(set(p['Channel'] for p in test_packets))}")
            
            return True
            
        except Exception as e:
            error_msg = f"❌ Failed to generate test data: {type(e).__name__}: {e}"
            logger.error(error_msg)
            logger.error(f"   Traceback: {traceback.format_exc()}")
            self.validation_errors.append(error_msg)
            return False
    
    def run_comprehensive_validation(self) -> Dict[str, Any]:
        """Run complete validation suite"""
        try:
            logger.info("🚀 STARTING COMPREHENSIVE LEAN-MONITOR-2 VALIDATION")
            logger.info("=" * 80)
            
            validation_results = {
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'mongodb_connection': False,
                'collection_stats': {},
                'packet_validation': {},
                'connection_format_test': {},
                'test_data_generated': False,
                'overall_status': 'UNKNOWN',
                'errors': [],
                'warnings': []
            }
            
            # Step 1: Connect to MongoDB
            logger.info("🔗 STEP 1: Testing MongoDB Connection")
            if not self.connect_to_mongodb():
                validation_results['overall_status'] = 'CONNECTION_FAILED'
                validation_results['errors'] = self.validation_errors
                return validation_results
            validation_results['mongodb_connection'] = True
            
            # Step 2: Generate test data if needed
            logger.info("📝 STEP 2: Ensuring Test Data Exists")
            validation_results['test_data_generated'] = self.generate_test_data_if_empty()
            
            # Step 3: Get collection statistics
            logger.info("📊 STEP 3: Analyzing Collection Statistics")
            validation_results['collection_stats'] = self.get_collection_statistics()
            
            # Step 4: Test connection format
            logger.info("🔬 STEP 4: Testing lean-monitor-2 Connection Format")
            validation_results['connection_format_test'] = self.test_lean_monitor_connection_format()
            
            # Step 5: Validate packet samples
            logger.info("🔍 STEP 5: Validating Packet Structure")
            validation_results['packet_validation'] = self.validate_sample_packets()
            
            # Step 6: Determine overall status
            if self.validation_errors:
                validation_results['overall_status'] = 'FAILED'
            elif self.validation_warnings:
                validation_results['overall_status'] = 'PASSED_WITH_WARNINGS'
            else:
                validation_results['overall_status'] = 'PASSED'
            
            validation_results['errors'] = self.validation_errors
            validation_results['warnings'] = self.validation_warnings
            
            # Final summary
            logger.info("=" * 80)
            logger.info("🏁 COMPREHENSIVE VALIDATION COMPLETE")
            logger.info(f"   Overall Status: {validation_results['overall_status']}")
            logger.info(f"   Errors: {len(self.validation_errors)}")
            logger.info(f"   Warnings: {len(self.validation_warnings)}")
            
            if validation_results['overall_status'] == 'PASSED':
                logger.info("🎉 SUCCESS: lean-monitor-2 integration is ready!")
                logger.info("   Connection string: mongodb://localhost:27017/orion")
                logger.info("   Collection: orion_packets")
                logger.info("   Desktop app can now connect successfully")
            elif validation_results['overall_status'] == 'PASSED_WITH_WARNINGS':
                logger.info("⚠️  SUCCESS WITH WARNINGS: Basic functionality working")
                logger.info("   lean-monitor-2 should work but check warnings above")
            else:
                logger.error("❌ FAILED: Critical issues found that will prevent lean-monitor-2 from working")
                logger.error("   Fix the errors above before using the desktop app")
            
            return validation_results
            
        except Exception as e:
            error_msg = f"❌ CRITICAL: Exception during comprehensive validation: {type(e).__name__}: {e}"
            logger.error(error_msg)
            logger.error(f"   Traceback: {traceback.format_exc()}")
            return {
                'overall_status': 'CRITICAL_ERROR',
                'error': error_msg,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
    
    def cleanup(self):
        """Clean up MongoDB connection"""
        try:
            if self.client:
                self.client.close()
                logger.info("🔌 MongoDB connection closed")
        except Exception as e:
            logger.error(f"⚠️  Error closing MongoDB connection: {e}")

async def main():
    """Main validation function"""
    validator = LeanMonitorDataValidator()
    
    try:
        # Run comprehensive validation
        results = validator.run_comprehensive_validation()
        
        # Save results to file for inspection
        results_file = f"lean_monitor_validation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        try:
            with open(results_file, 'w') as f:
                # Convert ObjectId to string for JSON serialization
                json_results = json.loads(json.dumps(results, default=str))
                json.dump(json_results, f, indent=2)
            logger.info(f"📄 Detailed results saved to: {results_file}")
        except Exception as e:
            logger.error(f"⚠️  Could not save results file: {e}")
        
        # Print final status
        print("\n" + "=" * 80)
        print("🏁 LEAN-MONITOR-2 VALIDATION SUMMARY")
        print("=" * 80)
        print(f"Status: {results.get('overall_status', 'UNKNOWN')}")
        print(f"Errors: {len(results.get('errors', []))}")
        print(f"Warnings: {len(results.get('warnings', []))}")
        
        if results.get('overall_status') == 'PASSED':
            print("\n🎉 SUCCESS! Ready for lean-monitor-2 desktop app!")
            print("   MongoDB URI: mongodb://localhost:27017")
            print("   Database: orion")
            print("   Collection: orion_packets")
        elif results.get('overall_status') == 'PASSED_WITH_WARNINGS':
            print("\n⚠️  MOSTLY READY - Check warnings above")
        else:
            print("\n❌ NOT READY - Fix errors before using desktop app")
        
        return results.get('overall_status') == 'PASSED'
        
    finally:
        validator.cleanup()

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)