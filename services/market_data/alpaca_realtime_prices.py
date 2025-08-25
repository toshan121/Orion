#!/usr/bin/env python3
"""
Alpaca Market Data Service - Streams real-time quotes to Redis
Monitors 15 symbols (5 large, 5 medium, 5 small cap)
Memory-efficient with automatic cache rotation
"""

import redis
import json
import time
import logging
import sys
from datetime import datetime, timezone
from typing import Dict, Optional
from alpaca.data.live import StockDataStream
from alpaca.data.requests import StockBarsRequest, StockQuotesRequest
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.timeframe import TimeFrame
import os
from collections import deque
import threading

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class AlpacaMarketDataService:
    def __init__(self):
        # Alpaca credentials
        self.api_key = os.getenv('ALPACA_API_KEY', 'PKQN8KU6L19A0ID33DUC')
        self.api_secret = os.getenv('ALPACA_API_SECRET', 'HN2pVCMbiTCudosjSMo4iEQBDaEUNPsRy9rhXsOa')
        
        # Initialize Alpaca clients
        self.data_client = StockHistoricalDataClient(self.api_key, self.api_secret)
        self.stream = StockDataStream(self.api_key, self.api_secret)
        
        # Redis connection
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            decode_responses=True,
            socket_keepalive=True,
            socket_keepalive_options={
                1: 1,  # TCP_KEEPIDLE
                2: 1,  # TCP_KEEPINTVL
                3: 5,  # TCP_KEEPCNT
            }
        )
        
        # Symbols to monitor (15 total for memory efficiency)
        self.symbols = {
            'large_cap': ['AAPL', 'MSFT', 'GOOGL', 'NVDA', 'META'],  # > $100B market cap
            'mid_cap': ['AMD', 'SHOP', 'SQ', 'SNAP', 'ROKU'],        # $10B - $100B
            'small_cap': ['PLTR', 'SOFI', 'HOOD', 'RBLX', 'LCID']    # < $10B
        }
        
        # Flatten symbols list
        self.all_symbols = []
        for category in self.symbols.values():
            self.all_symbols.extend(category)
        
        # Memory-efficient storage (keep only last 100 quotes per symbol)
        self.quote_buffers = {symbol: deque(maxlen=100) for symbol in self.all_symbols}
        self.last_prices = {}
        self.last_quotes = {}
        
        # Stats tracking
        self.stats = {
            'quotes_received': 0,
            'trades_received': 0,
            'redis_publishes': 0,
            'start_time': time.time()
        }
        
        logger.info(f"📊 Alpaca Market Data Service initialized")
        logger.info(f"   Monitoring {len(self.all_symbols)} symbols across 3 categories")
        
    def connect(self):
        """Connect to Alpaca and start streaming"""
        try:
            # Test Redis connection
            self.redis_client.ping()
            logger.info("✅ Connected to Redis")
            
            # Subscribe to quote updates for all symbols
            async def quote_handler(data):
                """Handle incoming quote data"""
                try:
                    symbol = data.symbol
                    
                    # Update last quote
                    self.last_quotes[symbol] = {
                        'bid': float(data.bid_price),
                        'ask': float(data.ask_price),
                        'bid_size': int(data.bid_size),
                        'ask_size': int(data.ask_size),
                        'timestamp': data.timestamp.isoformat()
                    }
                    
                    # Calculate mid price
                    mid_price = (float(data.bid_price) + float(data.ask_price)) / 2
                    self.last_prices[symbol] = mid_price
                    
                    # Publish to Redis (multiple channels for flexibility)
                    market_data = {
                        'symbol': symbol,
                        'bid': float(data.bid_price),
                        'ask': float(data.ask_price),
                        'bid_size': int(data.bid_size),
                        'ask_size': int(data.ask_size),
                        'mid': mid_price,
                        'spread': float(data.ask_price) - float(data.bid_price),
                        'spread_pct': ((float(data.ask_price) - float(data.bid_price)) / mid_price * 100) if mid_price > 0 else 0,
                        'timestamp': data.timestamp.isoformat()
                    }
                    
                    # Publish to symbol-specific channel
                    self.redis_client.publish(f'orion:quotes:{symbol}', json.dumps(market_data))
                    
                    # Also set in Redis for direct access (with 5 second TTL to save memory)
                    self.redis_client.setex(
                        f'orion:last_quote:{symbol}',
                        5,  # 5 second TTL
                        json.dumps(market_data)
                    )
                    
                    # Store in memory buffer (auto-rotates due to deque maxlen)
                    self.quote_buffers[symbol].append(market_data)
                    
                    # Update stats
                    self.stats['quotes_received'] += 1
                    self.stats['redis_publishes'] += 1
                    
                    # Log every 100th quote to avoid spam
                    if self.stats['quotes_received'] % 100 == 0:
                        logger.info(f"📈 Quote #{self.stats['quotes_received']}: {symbol} @ ${mid_price:.2f} (spread: {market_data['spread_pct']:.2f}%)")
                        
                except Exception as e:
                    logger.error(f"Error handling quote: {e}")
            
            async def trade_handler(data):
                """Handle incoming trade data"""
                try:
                    symbol = data.symbol
                    
                    # Update last price
                    self.last_prices[symbol] = float(data.price)
                    
                    # Publish trade to Redis
                    trade_data = {
                        'symbol': symbol,
                        'price': float(data.price),
                        'size': int(data.size),
                        'timestamp': data.timestamp.isoformat()
                    }
                    
                    self.redis_client.publish(f'orion:trades:{symbol}', json.dumps(trade_data))
                    
                    # Update stats
                    self.stats['trades_received'] += 1
                    
                except Exception as e:
                    logger.error(f"Error handling trade: {e}")
            
            # Subscribe to data streams
            for symbol in self.all_symbols:
                self.stream.subscribe_quotes(quote_handler, symbol)
                self.stream.subscribe_trades(trade_handler, symbol)
            
            logger.info(f"📡 Subscribed to quotes and trades for {len(self.all_symbols)} symbols")
            
            # Start stats reporter in background
            stats_thread = threading.Thread(target=self.report_stats, daemon=True)
            stats_thread.start()
            
            # Run the stream
            logger.info("🚀 Starting Alpaca data stream...")
            self.stream.run()
            
        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            raise
    
    def report_stats(self):
        """Report statistics every 30 seconds"""
        while True:
            try:
                time.sleep(30)
                
                runtime = time.time() - self.stats['start_time']
                quotes_per_sec = self.stats['quotes_received'] / runtime if runtime > 0 else 0
                
                # Memory usage estimate
                buffer_size = sum(len(buffer) for buffer in self.quote_buffers.values())
                memory_mb = (buffer_size * 500) / (1024 * 1024)  # Rough estimate: 500 bytes per quote
                
                logger.info(f"""
📊 MARKET DATA STATS
====================
Runtime: {runtime:.0f}s
Quotes: {self.stats['quotes_received']:,} ({quotes_per_sec:.1f}/sec)
Trades: {self.stats['trades_received']:,}
Redis Publishes: {self.stats['redis_publishes']:,}
Active Symbols: {len(self.last_prices)}
Memory Usage: ~{memory_mb:.2f} MB
Latest Prices:
  Large Cap: {', '.join(f"{s}=${self.last_prices.get(s, 0):.2f}" for s in self.symbols['large_cap'][:3] if s in self.last_prices)}
  Mid Cap: {', '.join(f"{s}=${self.last_prices.get(s, 0):.2f}" for s in self.symbols['mid_cap'][:3] if s in self.last_prices)}
  Small Cap: {', '.join(f"{s}=${self.last_prices.get(s, 0):.2f}" for s in self.symbols['small_cap'][:3] if s in self.last_prices)}
""")
                
                # Also publish stats to Redis
                self.redis_client.setex(
                    'orion:market_data:stats',
                    60,  # 60 second TTL
                    json.dumps({
                        'quotes_received': self.stats['quotes_received'],
                        'trades_received': self.stats['trades_received'],
                        'quotes_per_sec': quotes_per_sec,
                        'active_symbols': len(self.last_prices),
                        'memory_mb': memory_mb,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    })
                )
                
            except Exception as e:
                logger.error(f"Error reporting stats: {e}")
    
    def get_historical_bars(self, symbol: str, days: int = 1) -> Optional[Dict]:
        """Get historical bars for VWAP calculation"""
        try:
            request = StockBarsRequest(
                symbol_or_symbols=symbol,
                timeframe=TimeFrame.Minute,
                start=datetime.now(timezone.utc).replace(hour=9, minute=30),
                end=datetime.now(timezone.utc)
            )
            
            bars = self.data_client.get_stock_bars(request)
            
            if symbol in bars:
                bars_data = bars[symbol]
                total_volume = sum(bar.volume for bar in bars_data)
                vwap = sum(bar.close * bar.volume for bar in bars_data) / total_volume if total_volume > 0 else 0
                
                return {
                    'vwap': vwap,
                    'volume': total_volume,
                    'bars': len(bars_data)
                }
                
        except Exception as e:
            logger.error(f"Error getting historical bars: {e}")
            return None
    
    def cleanup(self):
        """Clean up connections"""
        try:
            logger.info("🧹 Cleaning up connections...")
            self.stream.stop()
            self.redis_client.close()
            logger.info("✅ Cleanup complete")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")

def get_realtime_quote(symbol: str) -> Optional[Dict]:
    """Get real-time quote for a symbol
    
    Args:
        symbol: The stock symbol to get quote for
        
    Returns:
        Dictionary with quote data or None if error
    """
    try:
        # Check Redis cache first
        redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            decode_responses=True
        )
        
        # Try to get from cache
        cached_quote = redis_client.get(f"orion:market_data:quote:{symbol}")
        if cached_quote:
            return json.loads(cached_quote)
        
        # If not in cache, get from Alpaca
        # Alpaca credentials
        api_key = os.getenv('ALPACA_API_KEY', 'PKQN8KU6L19A0ID33DUC')
        api_secret = os.getenv('ALPACA_API_SECRET', 'HN2pVCMbiTCudosjSMo4iEQBDaEUNPsRy9rhXsOa')
        
        # Initialize Alpaca client
        data_client = StockHistoricalDataClient(api_key, api_secret)
        
        # Get latest quote
        request = StockQuotesRequest(symbol_or_symbols=symbol, limit=1)
        quotes = data_client.get_stock_quotes(request)
        
        if symbol in quotes and len(quotes[symbol]) > 0:
            latest_quote = quotes[symbol][-1]
            
            # Format the response
            quote_data = {
                'symbol': symbol,
                'bid_price': latest_quote.bid_price,
                'ask_price': latest_quote.ask_price,
                'bid_size': latest_quote.bid_size,
                'ask_size': latest_quote.ask_size,
                'last_price': (latest_quote.bid_price + latest_quote.ask_price) / 2,  # Midpoint as last price
                'timestamp': latest_quote.timestamp.isoformat()
            }
            
            # Cache in Redis
            redis_client.setex(
                f"orion:market_data:quote:{symbol}",
                30,  # 30 second TTL
                json.dumps(quote_data)
            )
            
            logger.info(f"Retrieved real-time quote for {symbol}")
            return quote_data
        else:
            logger.warning(f"No quote data available for {symbol}")
            return None
            
    except Exception as e:
        logger.error(f"Error getting real-time quote for {symbol}: {e}")
        return None

def main():
    """Main entry point"""
    print("\n" + "="*60)
    print("🚀 ALPACA MARKET DATA SERVICE")
    print("="*60)
    
    service = AlpacaMarketDataService()
    
    try:
        service.connect()
    except KeyboardInterrupt:
        logger.info("⚠️ Received interrupt signal")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
    finally:
        service.cleanup()

if __name__ == "__main__":
    main()