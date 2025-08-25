#!/usr/bin/env python3
"""
ORION STREAMING CLIENT
Helper class to send messages from any Orion system component to the unified streaming collector
Compatible with lean-monitor-2 visualization
"""
import json
import socket
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class OrionStreamingClient:
    """
    Client to send messages from any Orion component to the unified streaming collector
    Automatically handles connection, formatting, and error recovery
    """
    
    def __init__(self, 
                 component_name: str,
                 collector_host: str = 'localhost',
                 collector_port: int = 8888):
        self.component_name = component_name
        self.collector_host = collector_host
        self.collector_port = collector_port
        self.socket = None
        self.connected = False
        
    def connect(self) -> bool:
        """Connect to the unified streaming collector"""
        try:
            if self.connected and self.socket:
                return True
                
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5.0)  # 5 second timeout
            self.socket.connect((self.collector_host, self.collector_port))
            self.connected = True
            
            logger.info(f"✅ {self.component_name} connected to streaming collector")
            return True
            
        except Exception as e:
            logger.warning(f"⚠️  {self.component_name} could not connect to streaming collector: {e}")
            self.connected = False
            return False
    
    def send_message(self, 
                    channel: str,
                    message_type: str, 
                    message: str,
                    order_id: str = None,
                    symbol: str = None,
                    metadata: Dict[str, Any] = None):
        """Send structured message to streaming collector"""
        if not self.connected and not self.connect():
            return False
            
        try:
            # Create structured message
            stream_msg = {
                'channel': channel.lower(),
                'type': message_type,
                'message': message,
                'component': self.component_name,
                'order_id': order_id,
                'symbol': symbol,
                'metadata': metadata or {},
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
            # Send as newline-delimited JSON
            message_json = json.dumps(stream_msg) + '\n'
            self.socket.send(message_json.encode('utf-8'))
            
            return True
            
        except Exception as e:
            logger.warning(f"⚠️  {self.component_name} failed to send message: {e}")
            self.connected = False
            return False
    
    def send_risk_message(self, message: str, order_id: str = None, symbol: str = None, 
                         risk_type: str = "RiskCheck", metadata: Dict = None):
        """Send risk management message"""
        return self.send_message('risk', risk_type, message, order_id, symbol, metadata)
    
    def send_oms_message(self, message: str, order_id: str = None, symbol: str = None,
                        oms_type: str = "OMSEvent", metadata: Dict = None):
        """Send Order Management System message"""
        return self.send_message('oms', oms_type, message, order_id, symbol, metadata)
    
    def send_sor_message(self, message: str, order_id: str = None, symbol: str = None,
                        sor_type: str = "RoutingDecision", metadata: Dict = None):
        """Send Smart Order Router message"""
        return self.send_message('sor', sor_type, message, order_id, symbol, metadata)
    
    def send_lean_message(self, message: str, order_id: str = None, symbol: str = None,
                         lean_type: str = "LeanExecution", metadata: Dict = None):
        """Send LEAN algorithm message"""
        return self.send_message('lean', lean_type, message, order_id, symbol, metadata)
    
    def send_position_message(self, message: str, order_id: str = None, symbol: str = None,
                            position_type: str = "PositionUpdate", metadata: Dict = None):
        """Send Position Manager message"""
        return self.send_message('position', position_type, message, order_id, symbol, metadata)
    
    def send_tca_message(self, message: str, order_id: str = None, symbol: str = None,
                        tca_type: str = "TCAAnalysis", metadata: Dict = None):
        """Send Transaction Cost Analysis message"""
        return self.send_message('tca', tca_type, message, order_id, symbol, metadata)
    
    def send_alert_message(self, message: str, order_id: str = None, symbol: str = None,
                          alert_type: str = "SystemAlert", metadata: Dict = None):
        """Send Alert System message"""
        return self.send_message('alerts', alert_type, message, order_id, symbol, metadata)
    
    def send_monitor_message(self, message: str, order_id: str = None, symbol: str = None,
                           monitor_type: str = "SystemHealth", metadata: Dict = None):
        """Send Monitoring System message"""
        return self.send_message('monitor', monitor_type, message, order_id, symbol, metadata)
    
    def send_broker_message(self, message: str, order_id: str = None, symbol: str = None,
                           broker_type: str = "BrokerResponse", metadata: Dict = None):
        """Send Broker Gateway message"""
        return self.send_message('broker', broker_type, message, order_id, symbol, metadata)
    
    def send_market_message(self, message: str, order_id: str = None, symbol: str = None,
                           market_type: str = "MarketData", metadata: Dict = None):
        """Send Market Data message"""
        return self.send_message('market', market_type, message, order_id, symbol, metadata)
    
    def disconnect(self):
        """Disconnect from streaming collector"""
        if self.socket:
            try:
                self.socket.close()
            except Exception as close_error:
                logger.debug(f"⚠️ Socket close error (expected if already closed): {type(close_error).__name__}: {close_error}")
                # This is typically expected if socket is already closed
            self.socket = None
        self.connected = False
        logger.info(f"📡 {self.component_name} disconnected from streaming collector")

# Convenience function to create streaming clients for each component
def create_streaming_client(component_name: str) -> OrionStreamingClient:
    """Create a streaming client for any Orion component"""
    return OrionStreamingClient(component_name)

# Pre-configured clients for major system components
def create_risk_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("RiskManager")

def create_oms_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("OrderManagementSystem")

def create_sor_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("SmartOrderRouter")

def create_lean_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("LEANExecutor")

def create_position_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("PositionManager")

def create_tca_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("TransactionCostAnalyzer")

def create_broker_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("BrokerGateway")

def create_monitor_streaming_client() -> OrionStreamingClient:
    return OrionStreamingClient("SystemMonitor")