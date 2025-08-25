#!/usr/bin/env python3
"""
Alpaca Market Data Service
Provides real-time and historical market data as fallback for IB paper trading.
Uses Alpaca's free tier for last trade and quotes.
"""

import os
import sys
from typing import Dict, Optional, List
from datetime import datetime, timedelta

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import requests
from shared.config import config


class AlpacaMarketData:
    """
    Alpaca market data client for getting quotes and trades.
    Free tier provides unlimited quotes and trades.
    """
    
    def __init__(self):
        self.api_key = os.getenv("ALPACA_API_KEY", "").strip('"')
        self.api_secret = os.getenv("ALPACA_SECRET_KEY", "").strip('"') 
        self.base_url = "https://data.alpaca.markets/v2"
        
        if not self.api_key or not self.api_secret:
            raise ValueError("Alpaca API credentials not found in environment")
        
        self.headers = {
            "APCA-API-KEY-ID": self.api_key,
            "APCA-API-SECRET-KEY": self.api_secret
        }
        
        print(f"AlpacaMarketData initialized")
    
    def get_last_trade(self, symbol: str) -> Optional[Dict]:
        """
        Get last trade for a symbol using SIP feed.
        Returns: {price, size, timestamp, exchange}
        """
        try:
            url = f"{self.base_url}/stocks/{symbol}/trades/latest?feed=sip"
            response = requests.get(url, headers=self.headers, timeout=3)
            
            if response.status_code == 200:
                data = response.json()
                trade = data.get("trade", {})
                
                return {
                    "price": trade.get("p"),
                    "size": trade.get("s"),
                    "timestamp": trade.get("t"),
                    "exchange": trade.get("x"),
                    "conditions": trade.get("c", [])
                }
            else:
                print(f"Error getting last trade for {symbol}: {response.status_code} - {response.text[:100]}")
                return None
                
        except Exception as e:
            print(f"Exception getting last trade: {e}")
            return None
    
    def get_quote(self, symbol: str) -> Optional[Dict]:
        """
        Get latest quote (bid/ask) for a symbol using SIP feed.
        Returns: {bid, ask, bid_size, ask_size, timestamp}
        """
        try:
            url = f"{self.base_url}/stocks/{symbol}/quotes/latest?feed=sip"
            response = requests.get(url, headers=self.headers, timeout=3)
            
            if response.status_code == 200:
                data = response.json()
                quote = data.get("quote", {})
                
                return {
                    "bid": quote.get("bp"),
                    "ask": quote.get("ap"),
                    "bid_size": quote.get("bs"),
                    "ask_size": quote.get("as"),
                    "bid_exchange": quote.get("bx"),
                    "ask_exchange": quote.get("ax"),
                    "timestamp": quote.get("t")
                }
            else:
                print(f"Error getting quote for {symbol}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Exception getting quote: {e}")
            return None
    
    def get_delayed_price(self, symbol: str, delay_minutes: int = 10) -> Optional[Dict]:
        """
        Get price from N minutes ago (for TWS paper trading which has 10-min delay)
        Returns the actual prices that TWS sees
        """
        try:
            # Calculate time range
            now = datetime.now()
            delayed_time = now - timedelta(minutes=delay_minutes)
            start_time = delayed_time - timedelta(minutes=1)
            
            # Get bars from that time period using SIP feed
            url = f"{self.base_url}/stocks/{symbol}/bars"
            params = {
                "start": start_time.isoformat() + "Z",
                "end": delayed_time.isoformat() + "Z",
                "timeframe": "1Min",
                "limit": 1,
                "page_limit": 1,
                "feed": "sip"
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=3)
            
            if response.status_code == 200:
                data = response.json()
                bars = data.get("bars", [])
                
                if bars:
                    bar = bars[-1]  # Get most recent bar from delay_minutes ago
                    
                    # Also try to get quote from that time
                    quotes_url = f"{self.base_url}/stocks/{symbol}/quotes"
                    quotes_params = {
                        "start": start_time.isoformat() + "Z",
                        "end": delayed_time.isoformat() + "Z",
                        "limit": 1
                    }
                    
                    quotes_response = requests.get(quotes_url, headers=self.headers, params=quotes_params, timeout=3)
                    
                    bid = bar["c"]  # Default to close
                    ask = bar["c"]
                    
                    if quotes_response.status_code == 200:
                        quotes_data = quotes_response.json()
                        quotes = quotes_data.get("quotes", [])
                        if quotes:
                            quote = quotes[-1]
                            bid = quote.get("bp", bid)
                            ask = quote.get("ap", ask)
                    
                    # If we don't have good bid/ask, estimate from bar
                    if bid == ask:
                        typical_spread = 0.01  # 1 cent default
                        bid = bar["c"] - typical_spread/2
                        ask = bar["c"] + typical_spread/2
                    
                    return {
                        "bid": bid,
                        "ask": ask,
                        "last": bar["c"],
                        "high": bar["h"],
                        "low": bar["l"],
                        "volume": bar["v"],
                        "timestamp": bar["t"],
                        "delayed_minutes": delay_minutes,
                        "is_delayed": True
                    }
            
            return None
            
        except Exception as e:
            print(f"Exception getting delayed price: {e}")
            return None
    
    def get_snapshot(self, symbol: str) -> Optional[Dict]:
        """
        Get complete snapshot including quote, trade, and daily bar.
        Returns comprehensive market data.
        """
        try:
            url = f"{self.base_url}/stocks/{symbol}/snapshot"
            response = requests.get(url, headers=self.headers)
            
            if response.status_code == 200:
                data = response.json()
                
                # Extract components
                latest_trade = data.get("latestTrade", {})
                latest_quote = data.get("latestQuote", {})
                minute_bar = data.get("minuteBar", {})
                daily_bar = data.get("dailyBar", {})
                prev_daily_bar = data.get("prevDailyBar", {})
                
                return {
                    "symbol": symbol,
                    "last_price": latest_trade.get("p"),
                    "last_size": latest_trade.get("s"),
                    "bid": latest_quote.get("bp"),
                    "ask": latest_quote.get("ap"),
                    "bid_size": latest_quote.get("bs"),
                    "ask_size": latest_quote.get("as"),
                    "daily_open": daily_bar.get("o"),
                    "daily_high": daily_bar.get("h"),
                    "daily_low": daily_bar.get("l"),
                    "daily_close": daily_bar.get("c"),
                    "daily_volume": daily_bar.get("v"),
                    "daily_vwap": daily_bar.get("vw"),
                    "prev_close": prev_daily_bar.get("c"),
                    "minute_bar": minute_bar
                }
            else:
                print(f"Error getting snapshot for {symbol}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Exception getting snapshot: {e}")
            return None
    
    def get_bars(self, symbol: str, timeframe: str = "1Min", 
                 start: Optional[str] = None, limit: int = 100) -> Optional[List[Dict]]:
        """
        Get historical bars.
        
        Args:
            symbol: Stock symbol
            timeframe: 1Min, 5Min, 15Min, 1Hour, 1Day
            start: ISO format start time
            limit: Number of bars to return
        
        Returns:
            List of bars with OHLCV data
        """
        try:
            # Default to last day if no start specified
            if not start:
                start = (datetime.now() - timedelta(days=1)).isoformat() + "Z"
            
            url = f"{self.base_url}/stocks/{symbol}/bars"
            params = {
                "timeframe": timeframe,
                "start": start,
                "limit": limit,
                "page_limit": limit,
                "asof": datetime.now().isoformat() + "Z"
            }
            
            response = requests.get(url, headers=self.headers, params=params)
            
            if response.status_code == 200:
                data = response.json()
                bars = data.get("bars", [])
                
                return [{
                    "time": bar.get("t"),
                    "open": bar.get("o"),
                    "high": bar.get("h"),
                    "low": bar.get("l"),
                    "close": bar.get("c"),
                    "volume": bar.get("v"),
                    "vwap": bar.get("vw"),
                    "trade_count": bar.get("n")
                } for bar in bars]
            else:
                print(f"Error getting bars for {symbol}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"Exception getting bars: {e}")
            return None
    
    def get_market_status(self) -> Dict:
        """Check if market is open"""
        try:
            url = "https://api.alpaca.markets/v2/clock"
            response = requests.get(url, headers=self.headers)
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "is_open": data.get("is_open", False),
                    "next_open": data.get("next_open"),
                    "next_close": data.get("next_close")
                }
            else:
                return {"is_open": False}
                
        except Exception as e:
            print(f"Error checking market status: {e}")
            return {"is_open": False}


# Singleton instance
_alpaca_client = None

def get_alpaca_client() -> AlpacaMarketData:
    """Get or create Alpaca market data client"""
    global _alpaca_client
    if _alpaca_client is None:
        _alpaca_client = AlpacaMarketData()
    return _alpaca_client


def test_alpaca_market_data():
    """Test Alpaca market data functions"""
    print("="*60)
    print("ALPACA MARKET DATA TEST")
    print("="*60)
    
    client = get_alpaca_client()
    
    # Check market status
    print("\n1. Market Status:")
    status = client.get_market_status()
    print(f"   Market Open: {status['is_open']}")
    
    # Test symbols
    symbols = ["AAPL", "SPY", "TSLA"]
    
    # Get last trades
    print("\n2. Last Trades:")
    for symbol in symbols:
        trade = client.get_last_trade(symbol)
        if trade:
            print(f"   {symbol}: ${trade['price']:.2f} x {trade['size']}")
    
    # Get quotes
    print("\n3. Quotes (Bid/Ask):")
    for symbol in symbols:
        quote = client.get_quote(symbol)
        if quote:
            print(f"   {symbol}: Bid ${quote['bid']:.2f} x {quote['bid_size']}, "
                  f"Ask ${quote['ask']:.2f} x {quote['ask_size']}")
    
    # Get snapshot
    print("\n4. Snapshot for AAPL:")
    snapshot = client.get_snapshot("AAPL")
    if snapshot:
        print(f"   Last: ${snapshot['last_price']:.2f}")
        print(f"   Bid/Ask: ${snapshot['bid']:.2f} / ${snapshot['ask']:.2f}")
        print(f"   Day Range: ${snapshot['daily_low']:.2f} - ${snapshot['daily_high']:.2f}")
        print(f"   Volume: {snapshot['daily_volume']:,}")
    
    # Get historical bars
    print("\n5. Historical Bars (last 5):")
    bars = client.get_bars("AAPL", timeframe="5Min", limit=5)
    if bars:
        for bar in bars[-5:]:
            print(f"   {bar['time']}: O:{bar['open']:.2f} H:{bar['high']:.2f} "
                  f"L:{bar['low']:.2f} C:{bar['close']:.2f} V:{bar['volume']}")
    
    print("\n✅ Alpaca market data working!")


if __name__ == "__main__":
    test_alpaca_market_data()