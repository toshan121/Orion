#!/usr/bin/env python3
"""
GET TWS PRICE
Gets the price that TWS paper account sees (10 minutes delayed)
By fetching Alpaca historical data from exactly 10 minutes ago
"""

import os
from datetime import datetime, timedelta
import alpaca_trade_api as tradeapi
from typing import Dict, Optional

# Alpaca credentials from .env
ALPACA_API_KEY = os.getenv("ALPACA_API_KEY", "PKM16GRC47UFPGPN08S4")
ALPACA_SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "EuMPLk95piKD9k8xnEnGY6cBXoDQEeiq5wijT8Kr")
ALPACA_BASE_URL = "https://paper-api.alpaca.markets"


def get_tws_delayed_price(symbol: str) -> Dict:
    """
    Get the price that TWS paper account sees (10 minutes delayed)
    Returns bid, ask, last from exactly 10 minutes ago
    """
    
    alpaca = tradeapi.REST(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY,
        ALPACA_BASE_URL,
        api_version='v2'
    )
    
    try:
        # Get data from 10 minutes ago
        now = datetime.now()
        ten_min_ago = now - timedelta(minutes=10)
        eleven_min_ago = now - timedelta(minutes=11)
        
        # Get 1-minute bars around that time
        bars = alpaca.get_bars(
            symbol,
            '1Min',
            start=eleven_min_ago.isoformat(),
            end=ten_min_ago.isoformat(),
            limit=2
        ).df
        
        if not bars.empty:
            # Get the most recent bar from 10 minutes ago
            last_bar = bars.iloc[-1]
            
            # Get quote data from that time if available
            quotes = alpaca.get_quotes(
                symbol,
                start=ten_min_ago.isoformat(),
                end=ten_min_ago.isoformat(),
                limit=1
            ).df
            
            if not quotes.empty:
                quote = quotes.iloc[-1]
                return {
                    'bid': float(quote.get('bid_price', last_bar['close'])),
                    'ask': float(quote.get('ask_price', last_bar['close'])),
                    'last': float(last_bar['close']),
                    'high': float(last_bar['high']),
                    'low': float(last_bar['low']),
                    'volume': int(last_bar['volume']),
                    'timestamp': ten_min_ago,
                    'is_delayed': True
                }
            else:
                # No quote data, use bar data
                # Estimate bid/ask from bar
                typical_spread = 0.01  # Default 1 cent spread
                mid = last_bar['close']
                
                return {
                    'bid': float(mid - typical_spread/2),
                    'ask': float(mid + typical_spread/2),
                    'last': float(last_bar['close']),
                    'high': float(last_bar['high']),
                    'low': float(last_bar['low']),
                    'volume': int(last_bar['volume']),
                    'timestamp': ten_min_ago,
                    'is_delayed': True
                }
        
    except Exception as e:
        print(f"Error getting delayed price: {e}")
    
    # Fallback - return None to indicate failure
    return None


def get_price_comparison(symbol: str) -> Dict:
    """
    Get both current price and TWS delayed price for comparison
    Shows what we see vs what TWS sees
    """
    
    alpaca = tradeapi.REST(
        ALPACA_API_KEY,
        ALPACA_SECRET_KEY,
        ALPACA_BASE_URL,
        api_version='v2'
    )
    
    # Get current price
    current_quote = alpaca.get_latest_quote(symbol)
    current_trade = alpaca.get_latest_trade(symbol)
    
    # Get delayed price
    delayed = get_tws_delayed_price(symbol)
    
    if hasattr(current_quote, 'bp'):
        current_bid = float(current_quote.bp)
        current_ask = float(current_quote.ap)
    else:
        current_bid = float(current_quote.bid_price)
        current_ask = float(current_quote.ask_price)
    
    if hasattr(current_trade, 'p'):
        current_last = float(current_trade.p)
    else:
        current_last = float(current_trade.price)
    
    comparison = {
        'symbol': symbol,
        'current': {
            'bid': current_bid,
            'ask': current_ask,
            'last': current_last,
            'spread': current_ask - current_bid
        },
        'tws_delayed': delayed,
        'price_movement': {
            'bid_change': current_bid - delayed['bid'] if delayed else 0,
            'ask_change': current_ask - delayed['ask'] if delayed else 0,
            'last_change': current_last - delayed['last'] if delayed else 0,
            'pct_change': ((current_last - delayed['last']) / delayed['last'] * 100) if delayed and delayed['last'] > 0 else 0
        }
    }
    
    return comparison


def test():
    """Test the delayed price fetching"""
    symbol = "SPY"
    
    print("="*60)
    print(f"TESTING TWS DELAYED PRICE FOR {symbol}")
    print("="*60)
    
    comparison = get_price_comparison(symbol)
    
    print(f"\n📊 CURRENT PRICES (What we see):")
    print(f"   Bid: ${comparison['current']['bid']:.2f}")
    print(f"   Ask: ${comparison['current']['ask']:.2f}")
    print(f"   Last: ${comparison['current']['last']:.2f}")
    
    if comparison['tws_delayed']:
        print(f"\n⏰ TWS DELAYED PRICES (What TWS sees - 10 min ago):")
        print(f"   Bid: ${comparison['tws_delayed']['bid']:.2f}")
        print(f"   Ask: ${comparison['tws_delayed']['ask']:.2f}")
        print(f"   Last: ${comparison['tws_delayed']['last']:.2f}")
        
        print(f"\n📈 PRICE MOVEMENT:")
        print(f"   Bid moved: ${comparison['price_movement']['bid_change']:+.2f}")
        print(f"   Ask moved: ${comparison['price_movement']['ask_change']:+.2f}")
        print(f"   Last moved: ${comparison['price_movement']['last_change']:+.2f}")
        print(f"   Percent change: {comparison['price_movement']['pct_change']:+.2f}%")
    else:
        print("\n❌ Could not get delayed price data")
    
    print("\n" + "="*60)


if __name__ == "__main__":
    test()