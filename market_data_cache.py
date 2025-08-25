#!/usr/bin/env python3
"""
MARKET DATA CACHE
Continuously collect and cache market data for better realism validation.
Since Alpaca free tier doesn't provide historical data, we build our own.
"""

import os
import sys
import json
import time
import threading
from datetime import datetime, timedelta
from collections import deque
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

sys.path.append('/Users/toshan/PycharmProjects/Orion')
load_dotenv()

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest, StockLatestTradeRequest


class MarketDataCache:
    """
    Caches market data locally to provide historical context for validation.
    Continuously polls and stores quotes/trades.
    """
    
    def __init__(self, symbols: List[str] = None):
        self.symbols = symbols or ['SPY', 'QQQ', 'IWM']
        
        # Initialize Alpaca client
        self.client = StockHistoricalDataClient(
            api_key=os.getenv('ALPACA_API_KEY'),
            secret_key=os.getenv('ALPACA_SECRET_KEY')
        )
        
        # Cache structure: symbol -> deque of (timestamp, data)
        # Keep last 30 minutes of data
        self.quote_cache = {symbol: deque(maxlen=1800) for symbol in self.symbols}  # 30min at 1/sec
        self.trade_cache = {symbol: deque(maxlen=1800) for symbol in self.symbols}
        
        # MongoDB for persistent storage
        from pymongo import MongoClient
        mongo_uri = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
        self.db = MongoClient(mongo_uri)['orion']
        self.market_data_collection = self.db['market_data_cache']
        
        # Polling control
        self.polling_thread = None
        self.stop_polling = False
        self.poll_interval = 1  # seconds
        
        print(f"✅ MarketDataCache initialized for {self.symbols}")
    
    def start_polling(self):
        """Start continuous polling of market data"""
        
        if self.polling_thread and self.polling_thread.is_alive():
            print("⚠️ Polling already running")
            return
        
        self.stop_polling = False
        self.polling_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.polling_thread.start()
        
        print("📊 Started market data polling")
    
    def stop_polling(self):
        """Stop polling"""
        self.stop_polling = True
        if self.polling_thread:
            self.polling_thread.join(timeout=5)
        print("⛔ Stopped market data polling")
    
    def _poll_loop(self):
        """Main polling loop"""
        
        while not self.stop_polling:
            try:
                # Get latest quotes
                req = StockLatestQuoteRequest(symbol_or_symbols=self.symbols)
                quotes = self.client.get_stock_latest_quote(req)
                
                # Get latest trades
                req = StockLatestTradeRequest(symbol_or_symbols=self.symbols)
                trades = self.client.get_stock_latest_trade(req)
                
                timestamp = datetime.now(ZoneInfo("UTC"))
                
                # Cache the data
                for symbol in self.symbols:
                    if symbol in quotes:
                        quote = quotes[symbol]
                        quote_data = {
                            'timestamp': timestamp.isoformat(),
                            'bid': float(quote.bid_price),
                            'ask': float(quote.ask_price),
                            'bid_size': int(quote.bid_size),
                            'ask_size': int(quote.ask_size)
                        }
                        self.quote_cache[symbol].append((timestamp, quote_data))
                    
                    if symbol in trades:
                        trade = trades[symbol]
                        trade_data = {
                            'timestamp': timestamp.isoformat(),
                            'price': float(trade.price),
                            'size': int(trade.size)
                        }
                        self.trade_cache[symbol].append((timestamp, trade_data))
                
                # Periodically save to MongoDB (every 30 seconds)
                if int(timestamp.timestamp()) % 30 == 0:
                    self._save_to_mongodb()
                
            except Exception as e:
                print(f"⚠️ Polling error: {e}")
            
            time.sleep(self.poll_interval)
    
    def _save_to_mongodb(self):
        """Save current cache to MongoDB"""
        
        try:
            for symbol in self.symbols:
                # Save recent quotes
                if self.quote_cache[symbol]:
                    recent_quotes = list(self.quote_cache[symbol])[-60:]  # Last minute
                    doc = {
                        'symbol': symbol,
                        'type': 'quotes',
                        'timestamp': datetime.now(ZoneInfo("UTC")),
                        'data': [q[1] for q in recent_quotes]
                    }
                    self.market_data_collection.insert_one(doc)
                
                # Save recent trades
                if self.trade_cache[symbol]:
                    recent_trades = list(self.trade_cache[symbol])[-60:]
                    doc = {
                        'symbol': symbol,
                        'type': 'trades',
                        'timestamp': datetime.now(ZoneInfo("UTC")),
                        'data': [t[1] for t in recent_trades]
                    }
                    self.market_data_collection.insert_one(doc)
            
        except Exception as e:
            print(f"⚠️ MongoDB save error: {e}")
    
    def get_historical_data(self, symbol: str, timestamp: datetime, 
                          window_minutes: int = 2) -> Dict:
        """
        Get historical data around a timestamp.
        
        Args:
            symbol: Stock symbol
            timestamp: Target timestamp (UTC)
            window_minutes: Minutes before/after to include
        
        Returns:
            Dict with quotes and trades
        """
        
        # Ensure timestamp is UTC
        if not timestamp.tzinfo:
            timestamp = timestamp.replace(tzinfo=ZoneInfo("UTC"))
        elif timestamp.tzinfo != ZoneInfo("UTC"):
            timestamp = timestamp.astimezone(ZoneInfo("UTC"))
        
        start = timestamp - timedelta(minutes=window_minutes)
        end = timestamp + timedelta(minutes=window_minutes)
        
        result = {
            'quotes': [],
            'trades': []
        }
        
        # First check memory cache
        if symbol in self.quote_cache:
            for ts, data in self.quote_cache[symbol]:
                if start <= ts <= end:
                    result['quotes'].append(data)
        
        if symbol in self.trade_cache:
            for ts, data in self.trade_cache[symbol]:
                if start <= ts <= end:
                    result['trades'].append(data)
        
        # If not enough data, check MongoDB
        if len(result['quotes']) < 10 or len(result['trades']) < 10:
            try:
                # Find relevant MongoDB documents
                mongo_docs = self.market_data_collection.find({
                    'symbol': symbol,
                    'timestamp': {
                        '$gte': start,
                        '$lte': end
                    }
                })
                
                for doc in mongo_docs:
                    if doc['type'] == 'quotes':
                        result['quotes'].extend(doc['data'])
                    elif doc['type'] == 'trades':
                        result['trades'].extend(doc['data'])
                
            except Exception as e:
                print(f"⚠️ MongoDB query error: {e}")
        
        print(f"📊 Found {len(result['quotes'])} quotes, {len(result['trades'])} trades for {symbol}")
        
        return result


# Global cache instance
_cache_instance = None


def get_market_cache() -> MarketDataCache:
    """Get or create the global market data cache"""
    global _cache_instance
    
    if _cache_instance is None:
        _cache_instance = MarketDataCache()
        _cache_instance.start_polling()
    
    return _cache_instance


def test_cache():
    """Test the market data cache"""
    
    print("\n" + "="*60)
    print("🧪 TESTING MARKET DATA CACHE")
    print("="*60)
    
    cache = get_market_cache()
    
    print(f"\n📊 Collecting data for 10 seconds...")
    time.sleep(10)
    
    # Check what we collected
    for symbol in cache.symbols:
        quotes = len(cache.quote_cache[symbol])
        trades = len(cache.trade_cache[symbol])
        print(f"   {symbol}: {quotes} quotes, {trades} trades")
    
    # Test historical retrieval
    now = datetime.now(ZoneInfo("UTC"))
    data = cache.get_historical_data('SPY', now, window_minutes=1)
    
    print(f"\n📊 Historical data for SPY:")
    print(f"   Quotes: {len(data['quotes'])}")
    print(f"   Trades: {len(data['trades'])}")
    
    if data['quotes']:
        latest = data['quotes'][-1]
        print(f"   Latest quote: ${latest['bid']:.2f} x ${latest['ask']:.2f}")
    
    if data['trades']:
        latest = data['trades'][-1]
        print(f"   Latest trade: ${latest['price']:.2f} x {latest['size']}")
    
    return cache


if __name__ == "__main__":
    test_cache()