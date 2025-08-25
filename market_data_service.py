#!/usr/bin/env python3
"""
MARKET DATA SERVICE
Uses Alpaca Premium SIP feed for all market data
Replaces unreliable IB paper trading data
"""

import os
import sys
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

sys.path.append('/Users/toshan/PycharmProjects/Orion')
load_dotenv()

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest, StockLatestTradeRequest
from alpaca.data.live import StockDataStream


class MarketDataService:
    """
    Unified market data service using Alpaca Premium API
    Provides real-time and historical data for all trading operations
    """
    
    def __init__(self):
        # Initialize Alpaca client with premium credentials
        self.client = StockHistoricalDataClient(
            api_key=os.getenv('ALPACA_API_KEY'),
            secret_key=os.getenv('ALPACA_SECRET_KEY')
        )
        
        # For live streaming (if needed)
        self.stream = None
        
        # Cache for latest quotes
        self.quote_cache = {}
        self.cache_ttl = 5  # Cache for 5 seconds
        
        print("✅ MarketDataService initialized with Alpaca Premium SIP feed")
    
    def get_quote(self, symbol: str) -> Optional[Dict]:
        """
        Get latest quote (bid/ask) for a symbol
        Returns: {bid, ask, bid_size, ask_size, timestamp}
        """
        try:
            # Check cache first
            if symbol in self.quote_cache:
                cached = self.quote_cache[symbol]
                # Use timezone-aware datetime for consistent comparison
                now = datetime.now(ZoneInfo("America/New_York"))
                cache_time = cached['cached_at']
                
                # Ensure cache_time is timezone-aware
                if cache_time.tzinfo is None:
                    cache_time = cache_time.replace(tzinfo=ZoneInfo("America/New_York"))
                
                if (now - cache_time).total_seconds() < self.cache_ttl:
                    return cached['data']
            
            # Fetch fresh quote
            req = StockLatestQuoteRequest(symbol_or_symbols=[symbol])
            response = self.client.get_stock_latest_quote(req)
            
            if response and symbol in response:
                quote = response[symbol]
                
                data = {
                    'bid': float(quote.bid_price),
                    'ask': float(quote.ask_price),
                    'bid_size': int(quote.bid_size),
                    'ask_size': int(quote.ask_size),
                    'timestamp': quote.timestamp,
                    'spread': float(quote.ask_price - quote.bid_price)
                }
                
                # Cache it with timezone-aware timestamp
                self.quote_cache[symbol] = {
                    'data': data,
                    'cached_at': datetime.now(ZoneInfo("America/New_York"))
                }
                
                return data
                
        except Exception as e:
            print(f"⚠️ Error getting quote for {symbol}: {e}")
            return None
    
    def get_last_trade(self, symbol: str) -> Optional[Dict]:
        """
        Get last trade for a symbol
        Returns: {price, size, timestamp, exchange}
        """
        try:
            req = StockLatestTradeRequest(symbol_or_symbols=[symbol])
            response = self.client.get_stock_latest_trade(req)
            
            if response and symbol in response:
                trade = response[symbol]
                
                return {
                    'price': float(trade.price),
                    'size': int(trade.size),
                    'timestamp': trade.timestamp,
                    'exchange': trade.exchange if hasattr(trade, 'exchange') else 'UNK'
                }
                
        except Exception as e:
            print(f"⚠️ Error getting last trade for {symbol}: {e}")
            return None
    
    def get_market_snapshot(self, symbol: str) -> Dict:
        """
        Get complete market snapshot for a symbol
        Combines quote and trade data
        """
        quote = self.get_quote(symbol)
        trade = self.get_last_trade(symbol)
        
        # Build snapshot
        snapshot = {
            'symbol': symbol,
            'timestamp': datetime.now(ZoneInfo("America/New_York")),
            'bid': 0,
            'ask': 0,
            'last': 0,
            'spread': 0,
            'bid_size': 0,
            'ask_size': 0,
            'volume': 0
        }
        
        if quote:
            snapshot.update({
                'bid': quote['bid'],
                'ask': quote['ask'],
                'spread': quote['spread'],
                'bid_size': quote['bid_size'],
                'ask_size': quote['ask_size'],
                'mid': (quote['bid'] + quote['ask']) / 2
            })
        
        if trade:
            snapshot.update({
                'last': trade['price'],
                'last_size': trade['size'],
                'last_exchange': trade.get('exchange', 'UNK')
            })
        
        # If no quote but have trade, estimate bid/ask
        if not quote and trade:
            last = trade['price']
            snapshot.update({
                'bid': last - 0.01,
                'ask': last + 0.01,
                'spread': 0.02,
                'mid': last
            })
        
        return snapshot
    
    def get_afterhours_liquidity(self, symbol: str) -> Dict:
        """
        Check afterhours liquidity for a symbol
        Useful for determining if symbol is tradeable afterhours
        """
        snapshot = self.get_market_snapshot(symbol)
        
        # Analyze liquidity
        liquidity = {
            'symbol': symbol,
            'has_quotes': snapshot['bid'] > 0 and snapshot['ask'] > 0,
            'spread': snapshot['spread'],
            'spread_pct': (snapshot['spread'] / snapshot['mid'] * 100) if snapshot.get('mid', 0) > 0 else 0,
            'bid_size': snapshot['bid_size'],
            'ask_size': snapshot['ask_size'],
            'is_liquid': False,
            'liquidity_score': 0
        }
        
        # Calculate liquidity score (0-100)
        score = 0
        
        # Has quotes? +40 points
        if liquidity['has_quotes']:
            score += 40
        
        # Tight spread? +30 points
        if liquidity['spread_pct'] < 0.1:  # Less than 0.1%
            score += 30
        elif liquidity['spread_pct'] < 0.5:  # Less than 0.5%
            score += 20
        elif liquidity['spread_pct'] < 1.0:  # Less than 1%
            score += 10
        
        # Good size? +30 points
        total_size = liquidity['bid_size'] + liquidity['ask_size']
        if total_size > 1000:
            score += 30
        elif total_size > 500:
            score += 20
        elif total_size > 100:
            score += 10
        
        liquidity['liquidity_score'] = score
        liquidity['is_liquid'] = score >= 50
        
        # Determine liquidity level
        if score >= 80:
            liquidity['level'] = 'EXCELLENT'
        elif score >= 60:
            liquidity['level'] = 'GOOD'
        elif score >= 40:
            liquidity['level'] = 'FAIR'
        elif score >= 20:
            liquidity['level'] = 'POOR'
        else:
            liquidity['level'] = 'NONE'
        
        return liquidity
    
    def get_optimal_price(self, symbol: str, side: str, urgency: str = 'NORMAL') -> Optional[float]:
        """
        Get optimal price for order placement based on market conditions
        
        Args:
            symbol: Stock symbol
            side: 'BUY' or 'SELL'
            urgency: 'PATIENT', 'NORMAL', 'AGGRESSIVE', 'URGENT'
        
        Returns:
            Optimal limit price or None
        """
        snapshot = self.get_market_snapshot(symbol)
        
        if not snapshot or snapshot['mid'] == 0:
            return None
        
        bid = snapshot['bid']
        ask = snapshot['ask']
        mid = snapshot['mid']
        spread = snapshot['spread']
        
        # Calculate price based on urgency
        if side == 'BUY':
            if urgency == 'PATIENT':
                # Start below bid
                price = bid - spread * 0.5
            elif urgency == 'NORMAL':
                # Start at mid
                price = mid
            elif urgency == 'AGGRESSIVE':
                # Start near ask
                price = ask - spread * 0.1
            elif urgency == 'URGENT':
                # Cross spread immediately
                price = ask + spread * 0.1
            else:
                price = mid
        else:  # SELL
            if urgency == 'PATIENT':
                # Start above ask
                price = ask + spread * 0.5
            elif urgency == 'NORMAL':
                # Start at mid
                price = mid
            elif urgency == 'AGGRESSIVE':
                # Start near bid
                price = bid + spread * 0.1
            elif urgency == 'URGENT':
                # Cross spread immediately
                price = bid - spread * 0.1
            else:
                price = mid
        
        return round(price, 2)


def test_market_data_service():
    """Test the market data service"""
    
    print("\n" + "="*60)
    print("🧪 TESTING ALPACA MARKET DATA SERVICE")
    print("="*60)
    
    service = MarketDataService()
    
    # Test symbols
    symbols = ['AAPL', 'TSLA', 'NVDA', 'SPY']
    
    print("\n📊 MARKET SNAPSHOTS:")
    print("-" * 40)
    
    for symbol in symbols:
        print(f"\n{symbol}:")
        
        # Get snapshot
        snapshot = service.get_market_snapshot(symbol)
        
        if snapshot['bid'] > 0:
            print(f"  Bid: ${snapshot['bid']:.2f} x {snapshot['bid_size']}")
            print(f"  Ask: ${snapshot['ask']:.2f} x {snapshot['ask_size']}")
            print(f"  Last: ${snapshot.get('last', 0):.2f}")
            print(f"  Spread: ${snapshot['spread']:.3f} ({snapshot['spread']/snapshot['mid']*100:.2f}%)")
        else:
            print("  ⚠️ No quote data available")
    
    print("\n🌙 AFTERHOURS LIQUIDITY:")
    print("-" * 40)
    
    for symbol in symbols:
        liquidity = service.get_afterhours_liquidity(symbol)
        
        status = "✅" if liquidity['is_liquid'] else "❌"
        print(f"\n{symbol}: {status} {liquidity['level']}")
        print(f"  Score: {liquidity['liquidity_score']}/100")
        print(f"  Spread: {liquidity['spread_pct']:.2f}%")
        print(f"  Size: {liquidity['bid_size']} x {liquidity['ask_size']}")
    
    print("\n💰 OPTIMAL PRICES:")
    print("-" * 40)
    
    for symbol in ['AAPL', 'SPY']:
        print(f"\n{symbol}:")
        for urgency in ['PATIENT', 'NORMAL', 'AGGRESSIVE', 'URGENT']:
            buy_price = service.get_optimal_price(symbol, 'BUY', urgency)
            sell_price = service.get_optimal_price(symbol, 'SELL', urgency)
            if buy_price and sell_price:
                print(f"  {urgency:10s}: BUY ${buy_price:.2f} | SELL ${sell_price:.2f}")
    
    print("\n✅ Market data service test complete!")
    
    return service


if __name__ == "__main__":
    test_market_data_service()