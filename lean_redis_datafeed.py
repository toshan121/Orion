#!/usr/bin/env python3
"""
Custom LEAN Data Feed from Redis/Kafka
Consumes existing real-time data streams instead of fetching own data
"""

import redis
import json
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import asyncio
from confluent_kafka import Consumer, KafkaError
import threading
from collections import deque
import time

class RedisLEANDataFeed:
    """
    Custom data feed that bridges Redis/Kafka streams to LEAN
    Prevents duplicate data fetching and network saturation
    """
    
    def __init__(self, redis_host='localhost', redis_port=6379, 
                 kafka_brokers='localhost:9092'):
        # Redis for real-time L1 quotes and trades
        self.redis_client = redis.Redis(
            host=redis_host, 
            port=redis_port, 
            decode_responses=True
        )
        self.redis_pubsub = self.redis_client.pubsub()
        
        # Kafka for tick data and historical data
        self.kafka_consumer = Consumer({
            'bootstrap.servers': kafka_brokers,
            'group.id': 'lean-datafeed',
            'auto.offset.reset': 'latest',
            'enable.auto.commit': True
        })
        
        # Data buffers for LEAN
        self.quote_buffer = deque(maxlen=10000)
        self.trade_buffer = deque(maxlen=10000)
        self.orderbook_buffer = deque(maxlen=1000)
        
        # Symbol subscription management
        self.subscribed_symbols = set()
        
        # Threading for concurrent data consumption
        self.running = False
        self.redis_thread = None
        self.kafka_thread = None
        
    def start(self):
        """Start consuming data from Redis and Kafka"""
        self.running = True
        
        # Start Redis listener thread
        self.redis_thread = threading.Thread(target=self._redis_consumer)
        self.redis_thread.daemon = True
        self.redis_thread.start()
        
        # Start Kafka listener thread
        self.kafka_thread = threading.Thread(target=self._kafka_consumer)
        self.kafka_thread.daemon = True
        self.kafka_thread.start()
        
        print("✅ LEAN data feed started - consuming from Redis/Kafka")
        
    def stop(self):
        """Stop data consumption"""
        self.running = False
        if self.redis_thread:
            self.redis_thread.join(timeout=5)
        if self.kafka_thread:
            self.kafka_thread.join(timeout=5)
        self.kafka_consumer.close()
        
    def subscribe_symbol(self, symbol: str):
        """Subscribe to a symbol's data feed"""
        if symbol not in self.subscribed_symbols:
            self.subscribed_symbols.add(symbol)
            
            # Subscribe to Redis channels for this symbol
            self.redis_pubsub.subscribe(
                f'market:quotes:{symbol}',
                f'market:trades:{symbol}',
                f'market:orderbook:{symbol}'
            )
            
            # Subscribe to Kafka topics
            self.kafka_consumer.subscribe([
                f'market-ticks-{symbol}',
                f'market-depth-{symbol}'
            ])
            
            print(f"📊 Subscribed to {symbol} data feeds")
            
    def unsubscribe_symbol(self, symbol: str):
        """Unsubscribe from a symbol's data feed"""
        if symbol in self.subscribed_symbols:
            self.subscribed_symbols.remove(symbol)
            
            # Unsubscribe from Redis channels
            self.redis_pubsub.unsubscribe(
                f'market:quotes:{symbol}',
                f'market:trades:{symbol}',
                f'market:orderbook:{symbol}'
            )
            
            print(f"🔕 Unsubscribed from {symbol}")
            
    def _redis_consumer(self):
        """Consume real-time data from Redis"""
        while self.running:
            try:
                message = self.redis_pubsub.get_message(timeout=0.1)
                if message and message['type'] == 'message':
                    channel = message['channel']
                    data = json.loads(message['data'])
                    
                    # Route data to appropriate buffer
                    if 'quotes' in channel:
                        self._process_quote(data)
                    elif 'trades' in channel:
                        self._process_trade(data)
                    elif 'orderbook' in channel:
                        self._process_orderbook(data)
                        
            except Exception as e:
                print(f"Redis consumer error: {e}")
                time.sleep(1)
                
    def _kafka_consumer(self):
        """Consume tick data from Kafka"""
        while self.running:
            try:
                msg = self.kafka_consumer.poll(timeout=0.1)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() != KafkaError._PARTITION_EOF:
                        print(f"Kafka error: {msg.error()}")
                    continue
                    
                # Process Kafka message
                topic = msg.topic()
                data = json.loads(msg.value().decode('utf-8'))
                
                if 'ticks' in topic:
                    self._process_tick(data)
                elif 'depth' in topic:
                    self._process_market_depth(data)
                    
            except Exception as e:
                print(f"Kafka consumer error: {e}")
                time.sleep(1)
                
    def _process_quote(self, data: Dict[str, Any]):
        """Process quote data from Redis"""
        lean_quote = {
            'Symbol': data['symbol'],
            'Time': datetime.fromisoformat(data['timestamp']),
            'BidPrice': float(data['bid']),
            'BidSize': int(data['bid_size']),
            'AskPrice': float(data['ask']),
            'AskSize': int(data['ask_size']),
            'Exchange': data.get('exchange', 'SMART')
        }
        self.quote_buffer.append(lean_quote)
        
    def _process_trade(self, data: Dict[str, Any]):
        """Process trade data from Redis"""
        lean_trade = {
            'Symbol': data['symbol'],
            'Time': datetime.fromisoformat(data['timestamp']),
            'Price': float(data['price']),
            'Quantity': int(data['quantity']),
            'Exchange': data.get('exchange', 'SMART'),
            'Conditions': data.get('conditions', '')
        }
        self.trade_buffer.append(lean_trade)
        
    def _process_orderbook(self, data: Dict[str, Any]):
        """Process order book data"""
        lean_orderbook = {
            'Symbol': data['symbol'],
            'Time': datetime.fromisoformat(data['timestamp']),
            'Bids': [(float(b['price']), int(b['size'])) 
                     for b in data.get('bids', [])],
            'Asks': [(float(a['price']), int(a['size'])) 
                     for a in data.get('asks', [])]
        }
        self.orderbook_buffer.append(lean_orderbook)
        
    def _process_tick(self, data: Dict[str, Any]):
        """Process tick data from Kafka"""
        # Convert tick to LEAN format
        if data['type'] == 'trade':
            self._process_trade(data)
        elif data['type'] == 'quote':
            self._process_quote(data)
            
    def _process_market_depth(self, data: Dict[str, Any]):
        """Process market depth data from Kafka"""
        self._process_orderbook(data)
        
    def get_latest_quote(self, symbol: str) -> Optional[Dict]:
        """Get latest quote for a symbol"""
        # First check buffer
        for quote in reversed(self.quote_buffer):
            if quote['Symbol'] == symbol:
                return quote
                
        # If not in buffer, get from Redis cache
        cached = self.redis_client.get(f'cache:quote:{symbol}')
        if cached:
            return json.loads(cached)
            
        return None
        
    def get_latest_trade(self, symbol: str) -> Optional[Dict]:
        """Get latest trade for a symbol"""
        for trade in reversed(self.trade_buffer):
            if trade['Symbol'] == symbol:
                return trade
                
        cached = self.redis_client.get(f'cache:trade:{symbol}')
        if cached:
            return json.loads(cached)
            
        return None
        
    def get_orderbook(self, symbol: str) -> Optional[Dict]:
        """Get latest order book for a symbol"""
        for book in reversed(self.orderbook_buffer):
            if book['Symbol'] == symbol:
                return book
                
        cached = self.redis_client.get(f'cache:orderbook:{symbol}')
        if cached:
            return json.loads(cached)
            
        return None


class LEANDataFeedAdapter:
    """
    Adapter to integrate custom data feed with LEAN's IDataFeed interface
    """
    
    def __init__(self, redis_feed: RedisLEANDataFeed):
        self.feed = redis_feed
        self.feed.start()
        
    def Subscribe(self, symbols: list, resolution: str = 'Tick'):
        """Subscribe to symbols (LEAN interface)"""
        for symbol in symbols:
            self.feed.subscribe_symbol(symbol)
            
    def Unsubscribe(self, symbols: list):
        """Unsubscribe from symbols (LEAN interface)"""
        for symbol in symbols:
            self.feed.unsubscribe_symbol(symbol)
            
    def GetNextTicks(self) -> list:
        """Get next batch of ticks (LEAN interface)"""
        ticks = []
        
        # Drain quote buffer
        while self.feed.quote_buffer:
            quote = self.feed.quote_buffer.popleft()
            ticks.append({
                'Type': 'Quote',
                'Data': quote
            })
            
        # Drain trade buffer
        while self.feed.trade_buffer:
            trade = self.feed.trade_buffer.popleft()
            ticks.append({
                'Type': 'Trade',
                'Data': trade
            })
            
        return ticks
        
    def IsConnected(self) -> bool:
        """Check if data feed is connected"""
        return self.feed.running
        
    def Disconnect(self):
        """Disconnect data feed"""
        self.feed.stop()


# Integration with LEAN Algorithm
class RedisDataAlgorithm:
    """
    LEAN Algorithm that uses Redis/Kafka data feed
    """
    
    def Initialize(self):
        """Initialize algorithm with custom data feed"""
        # Create custom data feed
        redis_feed = RedisLEANDataFeed(
            redis_host='localhost',
            kafka_brokers='localhost:9092'
        )
        
        # Wrap in LEAN adapter
        self.data_feed = LEANDataFeedAdapter(redis_feed)
        
        # Tell LEAN to use our custom data feed
        self.SetDataFeed(self.data_feed)
        
        # Subscribe to symbols
        self.symbols = ['AAPL', 'GOOGL', 'MSFT', 'TSLA']
        self.data_feed.Subscribe(self.symbols)
        
        print("✅ LEAN using Redis/Kafka data feed - no duplicate fetching!")
        
    def OnData(self, data):
        """Process incoming data from Redis/Kafka"""
        # All data comes from your existing streams
        # No additional network calls to brokers/data providers
        for symbol in self.symbols:
            if data.ContainsKey(symbol):
                quote = data[symbol]
                if quote.BidPrice > 0 and quote.AskPrice > 0:
                    self.Log(f"{symbol}: Bid={quote.BidPrice} Ask={quote.AskPrice}")
                    
    def OnOrderEvent(self, orderEvent):
        """Handle order events"""
        self.Log(f"Order {orderEvent.OrderId}: {orderEvent.Status}")


# Standalone Redis to LEAN bridge service
class RedisToLEANBridge:
    """
    Bridge service that runs alongside LEAN Docker container
    Feeds data from Redis/Kafka to LEAN via API
    """
    
    def __init__(self):
        self.feed = RedisLEANDataFeed()
        self.lean_api_url = "http://localhost:5612/api/data"
        
    async def run(self):
        """Main bridge loop"""
        self.feed.start()
        
        while True:
            try:
                # Get latest data from feed
                ticks = []
                
                # Collect quotes
                while self.feed.quote_buffer:
                    quote = self.feed.quote_buffer.popleft()
                    ticks.append(quote)
                    
                # Collect trades
                while self.feed.trade_buffer:
                    trade = self.feed.trade_buffer.popleft()
                    ticks.append(trade)
                    
                # Send to LEAN if we have data
                if ticks:
                    await self._send_to_lean(ticks)
                    
                await asyncio.sleep(0.01)  # 10ms loop
                
            except Exception as e:
                print(f"Bridge error: {e}")
                await asyncio.sleep(1)
                
    async def _send_to_lean(self, ticks: list):
        """Send tick data to LEAN via API"""
        import aiohttp
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.lean_api_url,
                json={'ticks': ticks}
            ) as response:
                if response.status != 200:
                    print(f"Failed to send data to LEAN: {await response.text()}")


if __name__ == "__main__":
    # Example: Run the bridge service
    print("🚀 Starting Redis/Kafka to LEAN data bridge...")
    print("📊 This feeds your existing data streams to LEAN")
    print("🔄 No duplicate data fetching - using existing streams!")
    
    bridge = RedisToLEANBridge()
    
    # Run the bridge
    asyncio.run(bridge.run())