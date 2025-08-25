#!/usr/bin/env python3
"""
LEAN STREAMING MESSAGE COLLECTOR
Captures LEAN StreamingMessageHandler output and stores in MongoDB format compatible with lean-monitor-2
"""
import asyncio
import json
import logging
import pymongo
import socket
import threading
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from bson import ObjectId

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
)
logger = logging.getLogger(__name__)

class LeanStreamingCollector:
    """
    Collects LEAN StreamingMessageHandler output and stores in MongoDB format for lean-monitor-2
    
    Expected MongoDB Packet Structure for lean-monitor-2:
    {
        ObjectId Id,
        string Channel (required),
        string Type (required), 
        string Message (required)
    }
    """
    
    def __init__(self, mongodb_uri: str = "mongodb://localhost:27017", db_name: str = "orion"):
        self.mongodb_uri = mongodb_uri
        self.db_name = db_name
        self.client = None
        self.db = None
        self.lean_packets_collection = None
        self.server_socket = None
        self.is_running = False
        
    async def initialize(self):
        """Initialize MongoDB connection and collections"""
        try:
            logger.info("🔗 Initializing LEAN Streaming Collector...")
            
            # Connect to MongoDB
            self.client = pymongo.MongoClient(self.mongodb_uri)
            self.db = self.client[self.db_name]
            
            # Create lean_packets collection for lean-monitor-2 compatibility
            self.lean_packets_collection = self.db['lean_packets']
            
            # Create indexes for efficient querying
            self.lean_packets_collection.create_index([("timestamp", -1)])
            self.lean_packets_collection.create_index([("Channel", 1)])
            self.lean_packets_collection.create_index([("Type", 1)])
            
            logger.info("✅ MongoDB connection established for LEAN streaming")
            logger.info(f"   Database: {self.db_name}")
            logger.info(f"   Collection: lean_packets (lean-monitor-2 compatible)")
            
        except Exception as e:
            logger.error(f"❌ LEAN Streaming Collector initialization failed: {type(e).__name__}: {e}", exc_info=True)
            raise
    
    def store_lean_packet(self, channel: str, message_type: str, message: str) -> str:
        """
        Store LEAN message in MongoDB format compatible with lean-monitor-2
        
        Args:
            channel: Message channel (e.g., 'log', 'debug', 'order', 'trade')
            message_type: Type of message (e.g., 'OrderEvent', 'LogEntry', 'DebugMessage')
            message: The actual message content
        
        Returns:
            ObjectId string of the stored packet
        """
        try:
            packet = {
                '_id': ObjectId(),
                'Channel': channel,
                'Type': message_type,
                'Message': message,
                'timestamp': datetime.now(timezone.utc)
            }
            
            result = self.lean_packets_collection.insert_one(packet)
            logger.debug(f"📦 Stored LEAN packet: {channel}/{message_type} -> {result.inserted_id}")
            return str(result.inserted_id)
            
        except Exception as e:
            logger.error(f"❌ Failed to store LEAN packet: {type(e).__name__}: {e}", exc_info=True)
            return None
    
    def start_tcp_server(self, host: str = 'localhost', port: int = 8888):
        """
        Start TCP server to receive LEAN StreamingMessageHandler output
        LEAN will connect and send streaming messages to this server
        """
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((host, port))
            self.server_socket.listen(5)
            
            logger.info(f"🎯 LEAN Streaming Server listening on {host}:{port}")
            logger.info("   Configure LEAN to send messages to this endpoint")
            
            self.is_running = True
            
            while self.is_running:
                try:
                    client_socket, address = self.server_socket.accept()
                    logger.info(f"📡 LEAN connection from {address}")
                    
                    # Handle client in separate thread
                    client_thread = threading.Thread(
                        target=self._handle_lean_client,
                        args=(client_socket,),
                        daemon=True
                    )
                    client_thread.start()
                    
                except Exception as e:
                    if self.is_running:
                        logger.error(f"❌ Error accepting LEAN connection: {type(e).__name__}: {e}", exc_info=True)
                    
        except Exception as e:
            logger.error(f"❌ Failed to start LEAN streaming server: {type(e).__name__}: {e}", exc_info=True)
            raise
    
    def _handle_lean_client(self, client_socket):
        """Handle incoming LEAN streaming messages"""
        try:
            with client_socket:
                buffer = ""
                while self.is_running:
                    data = client_socket.recv(1024).decode('utf-8')
                    if not data:
                        break
                    
                    buffer += data
                    
                    # Process complete messages (assuming newline-delimited JSON)
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        if line.strip():
                            self._process_lean_message(line.strip())
            
            logger.info("📡 LEAN client disconnected")
            
        except Exception as e:
            logger.error(f"❌ Error handling LEAN client: {type(e).__name__}: {e}", exc_info=True)
    
    def _process_lean_message(self, message: str):
        """Process individual LEAN streaming message"""
        try:
            # Try to parse as JSON
            try:
                msg_data = json.loads(message)
                channel = msg_data.get('channel', 'default')
                msg_type = msg_data.get('type', 'unknown')
                content = msg_data.get('message', message)
            except json.JSONDecodeError:
                # If not JSON, treat as plain text log message
                channel = 'log'
                msg_type = 'LogEntry'
                content = message
            
            # Store in MongoDB for lean-monitor-2
            packet_id = self.store_lean_packet(channel, msg_type, content)
            
            # Also log for our own monitoring
            logger.info(f"📨 LEAN Message [{channel}/{msg_type}]: {content[:100]}...")
            
        except Exception as e:
            logger.error(f"❌ Error processing LEAN message '{message[:50]}...': {type(e).__name__}: {e}", exc_info=True)
    
    def get_recent_packets(self, limit: int = 50) -> list:
        """Get recent LEAN packets for monitoring"""
        try:
            packets = list(self.lean_packets_collection
                          .find()
                          .sort('timestamp', -1)
                          .limit(limit))
            return packets
        except Exception as e:
            logger.error(f"❌ Error getting recent packets: {type(e).__name__}: {e}", exc_info=True)
            return []
    
    def get_packet_stats(self) -> Dict[str, Any]:
        """Get statistics about stored LEAN packets"""
        try:
            total_count = self.lean_packets_collection.count_documents({})
            
            # Get channel breakdown
            channel_pipeline = [
                {"$group": {"_id": "$Channel", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}}
            ]
            channel_stats = list(self.lean_packets_collection.aggregate(channel_pipeline))
            
            # Get type breakdown
            type_pipeline = [
                {"$group": {"_id": "$Type", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}}
            ]
            type_stats = list(self.lean_packets_collection.aggregate(type_pipeline))
            
            return {
                'total_packets': total_count,
                'channels': channel_stats,
                'types': type_stats
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting packet stats: {type(e).__name__}: {e}", exc_info=True)
            return {}
    
    def stop(self):
        """Stop the streaming collector"""
        self.is_running = False
        if self.server_socket:
            self.server_socket.close()
        if self.client:
            self.client.close()
        logger.info("🛑 LEAN Streaming Collector stopped")

async def main():
    """Main function to run the LEAN streaming collector"""
    collector = LeanStreamingCollector()
    
    try:
        await collector.initialize()
        
        logger.info("🚀 Starting LEAN Streaming Message Collector")
        logger.info("=" * 60)
        logger.info("📋 Instructions:")
        logger.info("   1. Configure LEAN config.json with StreamingMessageHandler")
        logger.info("   2. LEAN will send messages to localhost:8888")
        logger.info("   3. Messages stored in MongoDB 'lean_packets' collection")
        logger.info("   4. Use lean-monitor-2 to visualize the data")
        logger.info("=" * 60)
        
        # Start TCP server in separate thread
        server_thread = threading.Thread(
            target=collector.start_tcp_server,
            daemon=False
        )
        server_thread.start()
        
        # Main monitoring loop
        while True:
            await asyncio.sleep(30)  # Print stats every 30 seconds
            stats = collector.get_packet_stats()
            logger.info(f"📊 LEAN Packet Stats: {stats.get('total_packets', 0)} total packets")
            
            if stats.get('channels'):
                channel_summary = ", ".join([f"{ch['_id']}: {ch['count']}" for ch in stats['channels'][:3]])
                logger.info(f"   Channels: {channel_summary}")
                
    except KeyboardInterrupt:
        logger.info("🔴 Shutting down LEAN Streaming Collector...")
    finally:
        collector.stop()

if __name__ == "__main__":
    asyncio.run(main())