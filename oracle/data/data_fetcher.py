#!/usr/bin/env python3
"""
Data Fetcher for Oracle
Fetches market data with simulated lookahead capability
"""

import os
import sys
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

# Add parent to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

logger = logging.getLogger('Oracle.DataFetcher')

class DataFetcher:
    """
    Fetches market data with simulated lookahead
    In testing: adds simulated future data
    In production: uses real-time data only
    """
    
    def __init__(self, config):
        self.config = config
        self.data_source = config.data_source
        
        # Initialize data sources
        if self.data_source == "alpaca":
            self._init_alpaca()
        elif self.data_source == "ib":
            self._init_ib()
        else:
            self._init_simulated()
    
    def _init_alpaca(self):
        """Initialize Alpaca data connection"""
        try:
            from alpaca.data import StockHistoricalDataClient
            from alpaca.data.requests import StockBarsRequest
            from alpaca.data.timeframe import TimeFrame
            
            api_key = os.getenv('ALPACA_API_KEY')
            secret_key = os.getenv('ALPACA_SECRET_KEY')
            
            # Use the new alpaca-py client
            self.alpaca_client = StockHistoricalDataClient(api_key, secret_key)
            self.TimeFrame = TimeFrame
            self.StockBarsRequest = StockBarsRequest
            
            logger.info("✅ Alpaca data connection initialized with alpaca-py")
        except Exception as e:
            logger.error(f"Failed to init Alpaca: {e}")
            self._init_simulated()
    
    def _init_ib(self):
        """Initialize IB data connection"""
        # IB data port is 4001
        self.ib_data_port = int(os.getenv('IB_DATA_PORT', '4001'))
        logger.info(f"IB data will use port {self.ib_data_port}")
    
    def _init_simulated(self):
        """Initialize simulated data"""
        logger.info("Using simulated data source")
        self.simulated = True
    
    async def fetch_all_symbols(self) -> Dict[str, pd.DataFrame]:
        """Fetch data for all configured symbols"""
        market_data = {}
        
        for symbol in self.config.symbols:
            data = await self.fetch_symbol_data(symbol)
            if data is not None:
                market_data[symbol] = data
        
        return market_data
    
    async def fetch_symbol_data(self, symbol: str) -> Optional[pd.DataFrame]:
        """
        Fetch data for a single symbol
        Returns DataFrame with columns: time, open, high, low, close, volume
        """
        try:
            if self.data_source == "alpaca":
                return await self._fetch_alpaca_data(symbol)
            elif self.data_source == "ib":
                return await self._fetch_ib_data(symbol)
            else:
                return await self._fetch_simulated_data(symbol)
        except Exception as e:
            logger.error(f"Error fetching {symbol}: {e}")
            return None
    
    async def _fetch_alpaca_data(self, symbol: str) -> pd.DataFrame:
        """Fetch from Alpaca"""
        try:
            # Get last 30 minutes of data
            end = datetime.now()
            start = end - timedelta(minutes=30)
            
            bars = self.alpaca.get_bars(
                symbol,
                '1Min',
                start=start.strftime('%Y-%m-%d'),
                end=end.strftime('%Y-%m-%d')
            )
            
            if not bars:
                return None
            
            df = bars.df
            df.reset_index(inplace=True)
            df.columns = ['time', 'open', 'high', 'low', 'close', 'volume', 'trade_count', 'vwap']
            
            # Add simulated lookahead data in test mode
            if self.config.environment == 'test':
                df = self._add_lookahead_data(df, symbol)
            
            return df[['time', 'open', 'high', 'low', 'close', 'volume']]
            
        except Exception as e:
            logger.error(f"Alpaca fetch error for {symbol}: {e}")
            return None
    
    async def _fetch_ib_data(self, symbol: str) -> pd.DataFrame:
        """Fetch from IB data port"""
        # Would connect to IB on port 4001 for data
        logger.info(f"Would fetch {symbol} from IB port {self.ib_data_port}")
        # For now, return simulated
        return await self._fetch_simulated_data(symbol)
    
    async def _fetch_simulated_data(self, symbol: str) -> pd.DataFrame:
        """Generate simulated data"""
        now = datetime.now()
        
        # Base prices for symbols
        base_prices = {
            'SPY': 638.0,
            'QQQ': 569.0,
            'AAPL': 230.0,
            'TSLA': 320.0,
            'NVDA': 131.0
        }
        
        base_price = base_prices.get(symbol, 100.0)
        
        # Generate 20 minutes of past data + 10 minutes of "future" data
        times = []
        prices = []
        is_future = []
        
        for i in range(-20, self.config.lookahead_minutes):
            t = now + timedelta(minutes=i)
            times.append(t)
            
            # Add some randomness
            noise = np.random.normal(0, 0.002) * base_price
            trend = 0.0001 * i * base_price  # Slight upward trend
            price = base_price + noise + trend
            prices.append(price)
            
            # Mark future data
            is_future.append(i >= 0)
        
        df = pd.DataFrame({
            'time': times,
            'open': prices,
            'high': [p * 1.001 for p in prices],
            'low': [p * 0.999 for p in prices],
            'close': prices,
            'volume': [np.random.randint(10000, 100000) for _ in prices],
            'is_future': is_future
        })
        
        return df
    
    def _add_lookahead_data(self, df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """
        Add simulated future data for testing
        This simulates looking 10 minutes into the future
        """
        if len(df) == 0:
            return df
        
        last_time = df['time'].iloc[-1]
        last_price = df['close'].iloc[-1]
        
        # Generate future data points
        future_data = []
        for i in range(1, self.config.lookahead_minutes + 1):
            future_time = last_time + timedelta(minutes=i)
            
            # Simulate price movement
            # In reality, this would be your alpha model
            drift = np.random.choice([-1, 1]) * np.random.uniform(0.001, 0.003)
            future_price = last_price * (1 + drift)
            
            future_data.append({
                'time': future_time,
                'open': future_price,
                'high': future_price * 1.001,
                'low': future_price * 0.999,
                'close': future_price,
                'volume': np.random.randint(10000, 100000),
                'is_future': True  # Mark as future data
            })
            
            last_price = future_price
        
        # Combine with existing data
        future_df = pd.DataFrame(future_data)
        df['is_future'] = False
        
        return pd.concat([df, future_df], ignore_index=True)