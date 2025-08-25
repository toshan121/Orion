#!/usr/bin/env python3
"""
ORION UNIFIED STREAMING COLLECTOR
Enhanced lean-monitor-2 integration that captures messages from our ENTIRE trading system:
- LEAN execution messages  
- Risk Manager alerts and checks
- Order Management System (OMS) events
- Smart Order Router (SOR) decisions
- Position Manager updates
- Transaction Cost Analysis (TCA) results
- Alert System notifications
- Monitoring Service metrics
- Broker Gateway responses

All stored in MongoDB format compatible with lean-monitor-2 for sophisticated visualization!
"""
import asyncio
import json
import logging
import os
import pymongo
import socket
import threading
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from bson import ObjectId
from dotenv import load_dotenv

# Configure comprehensive logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
)
logger = logging.getLogger(__name__)

class OrionUnifiedStreamingCollector:
    """
    Unified streaming collector for the entire Orion trading system
    Compatible with lean-monitor-2 visualization tool
    
    Captures messages from ALL system components:
    - LEAN: Algorithm execution, order events, portfolio updates
    - RISK: Pre-trade checks, violations, kill switch events
    - OMS: Signal processing, position sizing, order creation
    - SOR: Algorithm selection, routing decisions, execution strategies
    - POSITION: Portfolio updates, P&L changes, risk exposure
    - TCA: Execution analysis, slippage metrics, performance
    - ALERTS: Risk violations, system warnings, notifications
    - MONITOR: System health, component status, metrics
    - BROKER: Order responses, fill confirmations, errors
    - MARKET: Price updates, volume changes, market events
    """
    
    def __init__(self, mongodb_uri: str = None, db_name: str = None):
        # Load environment variables
        load_dotenv()
        
        # Use .env credentials or fallback to provided/default values
        self.mongodb_uri = mongodb_uri or os.getenv('MONGODB_URI', 'mongodb://admin:gapmining123@localhost:27017/')
        self.db_name = db_name or os.getenv('MONGO_DATABASE', 'orion')
        self.client = None
        self.db = None
        self.orion_packets_collection = None
        self.server_socket = None
        self.is_running = False
        
        # Define message channels for our trading system
        self.orion_channels = {
            'lean': 'LEAN Algorithm Engine',
            'risk': 'Risk Management System',
            'oms': 'Order Management System', 
            'sor': 'Smart Order Router',
            'position': 'Position Manager',
            'tca': 'Transaction Cost Analysis',
            'alerts': 'Alert System',
            'monitor': 'System Monitoring',
            'broker': 'Broker Gateway',
            'market': 'Market Data Feed'
        }
        
    async def initialize(self):
        """Initialize MongoDB connection and collections for unified system monitoring"""
        try:
            logger.info("🚀 Initializing Orion Unified Streaming Collector...")
            logger.info("📡 Capturing messages from ENTIRE trading system for lean-monitor-2")
            
            # Connect to MongoDB
            self.client = pymongo.MongoClient(self.mongodb_uri)
            self.db = self.client[self.db_name]
            
            # Create orion_packets collection (enhanced lean-monitor-2 format)
            self.orion_packets_collection = self.db['orion_packets']
            
            # Create sophisticated indexes for efficient querying (skip if auth required)
            try:
                self.orion_packets_collection.create_index([("timestamp", -1)])
                self.orion_packets_collection.create_index([("Channel", 1), ("timestamp", -1)])
                self.orion_packets_collection.create_index([("Type", 1), ("timestamp", -1)])
                self.orion_packets_collection.create_index([("Component", 1), ("timestamp", -1)])  # Enhanced field
                self.orion_packets_collection.create_index([("OrderId", 1)])  # Enhanced field
                self.orion_packets_collection.create_index([("Symbol", 1)])   # Enhanced field
                logger.info("✅ MongoDB indexes created successfully")
            except Exception as index_error:
                logger.warning(f"⚠️  Could not create MongoDB indexes (auth required): {index_error}")
                logger.info("   Collections will work without indexes (performance may be slower)")
            
            logger.info("✅ MongoDB connection established for unified system streaming")
            logger.info(f"   Database: {self.db_name}")
            logger.info(f"   Collection: orion_packets (lean-monitor-2 + enhanced)")
            logger.info("📊 Supported System Components:")
            for channel, description in self.orion_channels.items():
                logger.info(f"   • {channel.upper()}: {description}")
            
        except Exception as e:
            logger.error(f"❌ Orion Streaming Collector initialization failed: {type(e).__name__}: {e}", exc_info=True)
            raise
    
    def store_orion_packet(self, 
                          channel: str, 
                          message_type: str, 
                          message: str, 
                          component: str = None,
                          order_id: str = None,
                          symbol: str = None,
                          metadata: Dict[str, Any] = None) -> str:
        """
        Store message from any Orion system component in enhanced lean-monitor-2 format
        
        Args:
            channel: System component channel (lean, risk, oms, sor, position, tca, alerts, monitor, broker, market)
            message_type: Type of message (OrderEvent, RiskAlert, SignalProcessed, etc.)
            message: The actual message content (can be JSON string or plain text)
            component: Specific component name (e.g., 'RiskManager', 'VWAPStrategy')
            order_id: Associated order ID if applicable
            symbol: Trading symbol if applicable
            metadata: Additional structured data
        
        Returns:
            ObjectId string of the stored packet
        """
        try:
            # Enhanced packet structure (lean-monitor-2 compatible + Orion extensions)
            packet = {
                '_id': ObjectId(),
                
                # Required lean-monitor-2 fields
                'Channel': channel.lower(),
                'Type': message_type,
                'Message': message,
                
                # Orion enhancements
                'Component': component or channel.upper(),
                'OrderId': order_id,
                'Symbol': symbol,
                'Metadata': metadata or {},
                'timestamp': datetime.now(timezone.utc)
            }
            
            result = self.orion_packets_collection.insert_one(packet)
            
            # Log with appropriate emoji for channel
            channel_emojis = {
                'lean': '🧠', 'risk': '🛡️', 'oms': '📋', 'sor': '🎯', 'position': '📈',
                'tca': '📊', 'alerts': '🚨', 'monitor': '👁️', 'broker': '🏦', 'market': '📡'
            }
            emoji = channel_emojis.get(channel.lower(), '📦')
            
            logger.debug(f"{emoji} Stored {channel.upper()} packet: {message_type} -> {result.inserted_id}")
            return str(result.inserted_id)
            
        except Exception as e:
            logger.error(f"❌ Failed to store Orion packet [{channel}/{message_type}]: {type(e).__name__}: {e}", exc_info=True)
            return None
    
    def start_unified_tcp_server(self, host: str = 'localhost', port: int = 8888):
        """
        Start TCP server to receive messages from ALL Orion system components
        Enhanced protocol supports structured JSON with component identification
        """
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((host, port))
            self.server_socket.listen(10)  # More connections for multiple components
            
            logger.info(f"🎯 Orion Unified Streaming Server listening on {host}:{port}")
            logger.info("📡 Ready to receive messages from ALL trading system components:")
            logger.info("   • LEAN algorithms, Risk Manager, OMS, SOR, Position Manager")
            logger.info("   • TCA analysis, Alert System, Monitoring, Broker Gateway")
            logger.info("   • Configure each component to send messages to this endpoint")
            
            self.is_running = True
            
            while self.is_running:
                try:
                    client_socket, address = self.server_socket.accept()
                    logger.info(f"📡 System component connected from {address}")
                    
                    # Handle client in separate thread
                    client_thread = threading.Thread(
                        target=self._handle_system_component,
                        args=(client_socket, address),
                        daemon=True
                    )
                    client_thread.start()
                    
                except Exception as e:
                    if self.is_running:
                        logger.error(f"❌ Error accepting component connection: {type(e).__name__}: {e}", exc_info=True)
                    
        except Exception as e:
            logger.error(f"❌ Failed to start Orion unified streaming server: {type(e).__name__}: {e}", exc_info=True)
            raise
    
    def _handle_system_component(self, client_socket, address):
        """Handle incoming messages from any Orion system component"""
        try:
            with client_socket:
                buffer = ""
                component_name = f"Component@{address[0]}:{address[1]}"
                
                while self.is_running:
                    data = client_socket.recv(1024).decode('utf-8')
                    if not data:
                        break
                    
                    buffer += data
                    
                    # Process complete messages (newline-delimited JSON)
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        if line.strip():
                            self._process_component_message(line.strip(), component_name)
            
            logger.info(f"📡 System component {component_name} disconnected")
            
        except Exception as e:
            logger.error(f"❌ Error handling system component {address}: {type(e).__name__}: {e}", exc_info=True)
    
    def _process_component_message(self, message: str, component_name: str):
        """Process message from any Orion system component"""
        try:
            # Try to parse as structured JSON message
            try:
                msg_data = json.loads(message)
                
                # Extract enhanced message fields
                channel = msg_data.get('channel', 'system')
                msg_type = msg_data.get('type', 'SystemMessage')
                content = msg_data.get('message', message)
                component = msg_data.get('component', component_name)
                order_id = msg_data.get('order_id')
                symbol = msg_data.get('symbol')
                metadata = msg_data.get('metadata', {})
                
            except json.JSONDecodeError:
                # If not structured JSON, treat as plain system log
                channel = 'system'
                msg_type = 'LogEntry'
                content = message
                component = component_name
                order_id = None
                symbol = None
                metadata = {}
            
            # Store in MongoDB for lean-monitor-2 and our own analysis
            packet_id = self.store_orion_packet(
                channel=channel,
                message_type=msg_type,
                message=content,
                component=component,
                order_id=order_id,
                symbol=symbol,
                metadata=metadata
            )
            
            # Enhanced logging with channel-specific emojis
            channel_emojis = {
                'lean': '🧠', 'risk': '🛡️', 'oms': '📋', 'sor': '🎯', 'position': '📈',
                'tca': '📊', 'alerts': '🚨', 'monitor': '👁️', 'broker': '🏦', 'market': '📡'
            }
            emoji = channel_emojis.get(channel.lower(), '📦')
            
            logger.info(f"{emoji} {channel.upper()} [{component}]: {msg_type} - {content[:80]}...")
            
        except Exception as e:
            logger.error(f"❌ Error processing component message '{message[:50]}...': {type(e).__name__}: {e}", exc_info=True)
    
    def get_recent_packets(self, limit: int = 100, channel: str = None, component: str = None) -> list:
        """Get recent packets with optional filtering"""
        try:
            query = {}
            if channel:
                query['Channel'] = channel.lower()
            if component:
                query['Component'] = component
            
            packets = list(self.orion_packets_collection
                          .find(query)
                          .sort('timestamp', -1)
                          .limit(limit))
            return packets
        except Exception as e:
            logger.error(f"❌ Error getting recent packets: {type(e).__name__}: {e}", exc_info=True)
            return []
    
    def get_system_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics about the entire trading system"""
        try:
            total_count = self.orion_packets_collection.count_documents({})
            
            # Channel breakdown (system components)
            channel_pipeline = [
                {"$group": {"_id": "$Channel", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}}
            ]
            channel_stats = list(self.orion_packets_collection.aggregate(channel_pipeline))
            
            # Component breakdown (specific services)
            component_pipeline = [
                {"$group": {"_id": "$Component", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}}
            ]
            component_stats = list(self.orion_packets_collection.aggregate(component_pipeline))
            
            # Message type breakdown
            type_pipeline = [
                {"$group": {"_id": "$Type", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}}
            ]
            type_stats = list(self.orion_packets_collection.aggregate(type_pipeline))
            
            # Order activity (enhanced)
            order_pipeline = [
                {"$match": {"OrderId": {"$ne": None}}},
                {"$group": {"_id": "$OrderId", "messages": {"$sum": 1}, "symbols": {"$addToSet": "$Symbol"}}},
                {"$sort": {"messages": -1}}
            ]
            order_stats = list(self.orion_packets_collection.aggregate(order_pipeline))
            
            return {
                'total_messages': total_count,
                'channels': channel_stats,
                'components': component_stats,
                'message_types': type_stats,
                'order_activity': order_stats[:10],  # Top 10 most active orders
                'collection_name': 'orion_packets',
                'lean_monitor_compatible': True
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting system statistics: {type(e).__name__}: {e}", exc_info=True)
            return {}
    
    def stop(self):
        """Stop the unified streaming collector"""
        self.is_running = False
        if self.server_socket:
            self.server_socket.close()
        if self.client:
            self.client.close()
        logger.info("🛑 Orion Unified Streaming Collector stopped")

async def main():
    """Main function to run the unified Orion streaming collector"""
    collector = OrionUnifiedStreamingCollector()
    
    try:
        await collector.initialize()
        
        logger.info("🚀 Starting Orion Unified Streaming Collector")
        logger.info("=" * 80)
        logger.info("📡 CAPTURING MESSAGES FROM ENTIRE TRADING SYSTEM:")
        logger.info("   🧠 LEAN: Algorithm execution, portfolio updates")
        logger.info("   🛡️  RISK: Pre-trade checks, violations, kill switch")
        logger.info("   📋 OMS: Signal processing, position sizing")
        logger.info("   🎯 SOR: Algorithm selection, routing decisions")
        logger.info("   📈 POSITION: Portfolio updates, P&L changes")
        logger.info("   📊 TCA: Execution analysis, slippage metrics")
        logger.info("   🚨 ALERTS: Risk violations, system warnings")
        logger.info("   👁️  MONITOR: System health, component status")
        logger.info("   🏦 BROKER: Order responses, fill confirmations")
        logger.info("   📡 MARKET: Price updates, volume changes")
        logger.info("")
        logger.info("💡 All messages stored in lean-monitor-2 compatible format!")
        logger.info("📊 Use lean-monitor-2 desktop app for sophisticated visualization")
        logger.info("=" * 80)
        
        # Start unified TCP server in separate thread
        server_thread = threading.Thread(
            target=collector.start_unified_tcp_server,
            daemon=False
        )
        server_thread.start()
        
        # Main monitoring loop with enhanced statistics
        while True:
            await asyncio.sleep(60)  # Print comprehensive stats every 60 seconds
            stats = collector.get_system_statistics()
            
            logger.info("📊 ORION SYSTEM ACTIVITY SUMMARY:")
            logger.info(f"   Total Messages: {stats.get('total_messages', 0):,}")
            
            # Channel activity
            if stats.get('channels'):
                logger.info("   📡 Channel Activity:")
                for ch in stats['channels'][:5]:  # Top 5 channels
                    emoji_map = {'lean': '🧠', 'risk': '🛡️', 'oms': '📋', 'sor': '🎯', 'position': '📈'}
                    emoji = emoji_map.get(ch['_id'], '📦')
                    logger.info(f"      {emoji} {ch['_id'].upper()}: {ch['count']:,} messages")
            
            # Component activity  
            if stats.get('components'):
                logger.info("   🔧 Component Activity:")
                for comp in stats['components'][:3]:  # Top 3 components
                    logger.info(f"      • {comp['_id']}: {comp['count']:,} messages")
            
            # Order activity
            if stats.get('order_activity'):
                logger.info(f"   📋 Active Orders: {len(stats['order_activity'])} orders with messages")
                
    except KeyboardInterrupt:
        logger.info("🔴 Shutting down Orion Unified Streaming Collector...")
    finally:
        collector.stop()

if __name__ == "__main__":
    asyncio.run(main())