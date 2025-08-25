#!/usr/bin/env python3
"""
Signal Publisher for Oracle
Publishes trading signals to OMS via Redis
"""

import os
import json
import logging
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, Optional
import uuid
import redis

logger = logging.getLogger('Oracle.Publisher')

class SignalPublisher:
    """
    Publishes trading signals to the OMS via Redis
    """
    
    def __init__(self, config):
        self.config = config
        self.endpoint = config.signal_endpoint
        self.session = None
        
        # Initialize Redis
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', '6379')),
            decode_responses=True
        )
        
        # Test Redis connection
        try:
            self.redis_client.ping()
            logger.info("✅ Connected to Redis for signal publishing")
        except redis.ConnectionError:
            logger.error("❌ Failed to connect to Redis")
            raise
        
        logger.info(f"Publisher configured - Redis Channel: orion:trade_signals")
    
    async def _get_session(self):
        """Get or create aiohttp session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def publish(self, signal: Dict) -> bool:
        """
        Publish a trading signal to OMS via Redis
        Returns True if successful
        """
        try:
            # Format signal for OMS
            formatted_signal = self._format_signal(signal)
            
            # Publish to Redis channel
            channel = "orion:signals"
            # Wrap signal in expected format for OMS
            wrapped_message = {
                "type": "trade_signal",
                "data": formatted_signal
            }
            message = json.dumps(wrapped_message)
            
            # Use Redis publish
            num_subscribers = self.redis_client.publish(channel, message)
            
            if num_subscribers > 0:
                logger.info(f"✅ Signal published to {num_subscribers} subscribers: {formatted_signal['signal_id']}")
                logger.info(f"   {signal['symbol']} {signal['side']} x{signal.get('quantity', 1)}")
                return True
            else:
                logger.warning("⚠️ No subscribers listening for signals")
                return False
                    
        except Exception as e:
            logger.error(f"Error publishing signal: {e}")
            return False
    
    async def publish_http(self, signal: Dict) -> bool:
        """
        Fallback: Publish via HTTP if needed
        """
        try:
            formatted_signal = self._format_signal(signal)
            session = await self._get_session()
            
            async with session.post(
                self.endpoint,
                json=formatted_signal,
                timeout=aiohttp.ClientTimeout(total=5)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Signal published via HTTP: {result.get('order_id')}")
                    return True
                else:
                    text = await response.text()
                    logger.error(f"Failed to publish signal: {response.status} - {text}")
                    return False
                    
        except asyncio.TimeoutError:
            logger.error("Timeout publishing signal")
            return False
        except Exception as e:
            logger.error(f"Error publishing signal via HTTP: {e}")
            return False
    
    def _format_signal(self, signal: Dict) -> Dict:
        """Format MINIMAL signal for OMS - Institutional style"""
        
        # Generate unique ID
        signal_id = f"oracle_{uuid.uuid4()}"
        
        # MINIMAL signal - OMS/SOR handle everything else
        formatted = {
            "signal_id": signal_id,
            "timestamp_utc": datetime.utcnow().isoformat() + "Z",
            "symbol": signal['symbol'],
            "side": signal['side'],
            "signal_strength": signal.get('signal_strength', 0.8),
            # Optional hints only
            "urgency": signal.get('urgency', 'medium'),  # high/medium/low
            "strategy_id": signal.get('strategy', 'momentum'),  # For attribution only
            "metadata": {
                "source": "oracle",
                "current_price": signal.get('current_price'),
                "predicted_price": signal.get('predicted_price'),
                "expected_return": signal.get('expected_return'),
                **signal.get('metadata', {})
            }
        }
        
        return formatted
    
    async def close(self):
        """Close the publisher session"""
        if self.session:
            await self.session.close()
            self.session = None