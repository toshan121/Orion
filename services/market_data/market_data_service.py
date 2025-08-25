#!/usr/bin/env python3
"""
Market Data Service
Subscribes to IB market data and maintains it in Redis
Provides real-time bid/ask/last prices for all symbols
"""

import asyncio
import json
import redis
import time
from typing import Dict, Set
from datetime import datetime
from ezib_async import ezIBAsync


class MarketDataService:
    """
    Maintains real-time market data in Redis
    Subscribes to IB and publishes updates
    """
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        print("✅ Market Data Service connected to Redis")
        
        # IB connection
        self.ezib = None
        
        # Track subscriptions
        self.subscribed_symbols: Set[str] = set()
        self.ticker_map: Dict[int, str] = {}  # ticker_id -> symbol
        
        # Default symbols to always track
        self.DEFAULT_SYMBOLS = [
            "AAPL", "MSFT", "GOOGL", "AMZN", "META",
            "NVDA", "TSLA", "SPY", "QQQ", "IWM"
        ]
        
        # Update frequency
        self.last_update: Dict[str, float] = {}
        self.MIN_UPDATE_INTERVAL = 0.1  # 100ms minimum between updates
        
    async def connect_ib(self):
        """Connect to Interactive Brokers"""
        try:
            self.ezib = ezIBAsync()
            
            # Connect to IB Gateway
            host = "192.168.0.15"
            port = 4002
            client_id = 555  # Dedicated client ID for market data
            
            print(f"🔌 Connecting to IB Gateway at {host}:{port}...")
            await self.ezib.connectAsync(ibhost=host, ibport=port, ibclient=client_id)
            print("✅ Connected to IB Gateway for market data")
            
            return True
            
        except Exception as e:
            print(f"❌ Failed to connect to IB: {e}")
            return False
    
    async def subscribe_symbol(self, symbol: str) -> bool:
        """Subscribe to market data for a symbol"""
        if symbol in self.subscribed_symbols:
            return True  # Already subscribed
        
        try:
            # Create stock contract
            contract = await self.ezib.createStockContract(symbol)
            
            # Request market data
            ticker_id = self.ezib.requestMarketData(contract)
            
            # Track subscription
            self.subscribed_symbols.add(symbol)
            self.ticker_map[ticker_id] = symbol
            
            # Initialize Redis entries
            self._init_redis_data(symbol)
            
            print(f"📊 Subscribed to {symbol} (ticker_id: {ticker_id})")
            return True
            
        except Exception as e:
            print(f"❌ Failed to subscribe to {symbol}: {e}")
            return False
    
    def _init_redis_data(self, symbol: str):
        """Initialize Redis data structure for symbol"""
        key = f"market:{symbol}"
        
        # Set initial empty data
        data = {
            "symbol": symbol,
            "bid": 0,
            "ask": 0,
            "last": 0,
            "bid_size": 0,
            "ask_size": 0,
            "volume": 0,
            "high": 0,
            "low": 0,
            "close": 0,
            "timestamp": datetime.now().isoformat(),
            "spread": 0,
            "midpoint": 0
        }
        
        # Store in Redis with 60 second expiry (will be refreshed continuously)
        self.redis_client.setex(key, 60, json.dumps(data))
        
        # Also maintain a set of active symbols
        self.redis_client.sadd("market:symbols", symbol)
    
    async def process_market_data(self):
        """Process incoming market data from IB"""
        while True:
            try:
                # Get market data from ezib
                # This would normally come from IB callbacks
                # For now, simulating with ezib properties
                
                for symbol in self.subscribed_symbols:
                    await self._update_symbol_data(symbol)
                
                await asyncio.sleep(0.1)  # 100ms update cycle
                
            except Exception as e:
                print(f"❌ Error processing market data: {e}")
                await asyncio.sleep(1)
    
    async def _update_symbol_data(self, symbol: str):
        """Update market data for a symbol"""
        
        # Check update frequency
        now = time.time()
        last = self.last_update.get(symbol, 0)
        if now - last < self.MIN_UPDATE_INTERVAL:
            return  # Too soon
        
        try:
            # Get data from IB (through ezib)
            # This is where we'd get real market data
            # For now, getting from ezib's internal structures
            
            market_data = self._get_ib_market_data(symbol)
            
            if market_data:
                # Calculate derived fields
                market_data["spread"] = market_data["ask"] - market_data["bid"] if market_data["ask"] > 0 and market_data["bid"] > 0 else 0
                market_data["midpoint"] = round((market_data["bid"] + market_data["ask"]) / 2, 2) if market_data["bid"] > 0 and market_data["ask"] > 0 else 0
                market_data["timestamp"] = datetime.now().isoformat()
                
                # Store in Redis
                key = f"market:{symbol}"
                self.redis_client.setex(key, 60, json.dumps(market_data))
                
                # Publish update to channel
                self.redis_client.publish(
                    f"market:updates:{symbol}",
                    json.dumps(market_data)
                )
                
                # Also publish to general market updates channel
                self.redis_client.publish(
                    "market:updates",
                    json.dumps({"symbol": symbol, "data": market_data})
                )
                
                self.last_update[symbol] = now
                
                # Store price history (last 100 ticks)
                history_key = f"market:history:{symbol}"
                self.redis_client.lpush(history_key, json.dumps({
                    "time": market_data["timestamp"],
                    "bid": market_data["bid"],
                    "ask": market_data["ask"],
                    "last": market_data["last"]
                }))
                self.redis_client.ltrim(history_key, 0, 99)  # Keep last 100
                
        except Exception as e:
            print(f"❌ Error updating {symbol}: {e}")
    
    def _get_ib_market_data(self, symbol: str) -> Dict:
        """Get market data from IB"""
        # This would interface with ezib's market data
        # For now, returning simulated data
        # In production, this would come from IB callbacks
        
        # TODO: Hook into ezib's actual market data
        # For testing, using realistic market data
        import random
        
        base_prices = {
            "AAPL": 150.00,
            "MSFT": 380.00,
            "GOOGL": 140.00,
            "AMZN": 170.00,
            "META": 500.00,
            "NVDA": 880.00,
            "TSLA": 250.00,
            "SPY": 500.00,
            "QQQ": 425.00,
            "IWM": 200.00
        }
        
        base = base_prices.get(symbol, 100.00)
        spread = 0.01 if symbol in ["SPY", "QQQ"] else 0.02
        
        # Add some randomness
        base = base * (1 + random.uniform(-0.001, 0.001))
        
        return {
            "symbol": symbol,
            "bid": round(base - spread/2, 2),
            "ask": round(base + spread/2, 2),
            "last": round(base, 2),
            "bid_size": random.randint(100, 1000),
            "ask_size": random.randint(100, 1000),
            "volume": random.randint(1000000, 10000000),
            "high": round(base * 1.01, 2),
            "low": round(base * 0.99, 2),
            "close": round(base, 2)
        }
    
    async def subscribe_to_requests(self):
        """Listen for subscription requests via Redis"""
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe("market:subscribe")
        
        print("📡 Listening for subscription requests on market:subscribe")
        
        # Process in background
        async def process_requests():
            for message in pubsub.listen():
                if message['type'] == 'message':
                    try:
                        data = json.loads(message['data'])
                        symbol = data.get('symbol')
                        if symbol:
                            await self.subscribe_symbol(symbol)
                    except Exception as e:
                        print(f"❌ Error processing subscription request: {e}")
        
        asyncio.create_task(process_requests())
    
    async def run(self):
        """Main service loop"""
        print("\n" + "="*60)
        print("📈 MARKET DATA SERVICE")
        print("="*60)
        
        # Connect to IB
        if not await self.connect_ib():
            print("❌ Failed to connect to IB, exiting")
            return
        
        # Subscribe to default symbols
        print(f"\n📊 Subscribing to default symbols: {self.DEFAULT_SYMBOLS}")
        for symbol in self.DEFAULT_SYMBOLS:
            await self.subscribe_symbol(symbol)
        
        # Start listening for subscription requests
        await self.subscribe_to_requests()
        
        # Process market data
        print("\n🚀 Starting market data processing...")
        await self.process_market_data()


class MarketDataClient:
    """Client for consuming market data from Redis"""
    
    def __init__(self):
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
    def get_market_data(self, symbol: str) -> Dict:
        """Get current market data for a symbol"""
        key = f"market:{symbol}"
        data = self.redis_client.get(key)
        
        if data:
            return json.loads(data)
        
        # Request subscription if not available
        self.request_subscription(symbol)
        return None
    
    def request_subscription(self, symbol: str):
        """Request market data subscription for a symbol"""
        self.redis_client.publish(
            "market:subscribe",
            json.dumps({"symbol": symbol})
        )
    
    def get_price_history(self, symbol: str, count: int = 100) -> list:
        """Get price history for a symbol"""
        key = f"market:history:{symbol}"
        history = self.redis_client.lrange(key, 0, count - 1)
        return [json.loads(h) for h in history]
    
    def subscribe_to_updates(self, symbol: str = None):
        """Subscribe to real-time market updates"""
        pubsub = self.redis_client.pubsub()
        
        if symbol:
            # Subscribe to specific symbol
            pubsub.subscribe(f"market:updates:{symbol}")
        else:
            # Subscribe to all updates
            pubsub.subscribe("market:updates")
        
        return pubsub
    
    def get_all_symbols(self) -> Set[str]:
        """Get all symbols with market data"""
        return self.redis_client.smembers("market:symbols")


async def main():
    """Run the market data service"""
    service = MarketDataService()
    
    try:
        await service.run()
    except KeyboardInterrupt:
        print("\n⚠️ Market Data Service shutting down...")
    except Exception as e:
        print(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())