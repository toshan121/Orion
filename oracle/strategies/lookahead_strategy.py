#!/usr/bin/env python3
"""
Lookahead Strategy for Oracle
Analyzes market data (including simulated future) to generate signals
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
import numpy as np

logger = logging.getLogger('Oracle.Strategy')

class LookaheadStrategy:
    """
    Strategy that uses lookahead data to generate trading signals
    In test mode: Uses future data to make "perfect" decisions
    In production: Uses only real-time data with predictive models
    """
    
    def __init__(self, config):
        self.config = config
        self.min_signal_strength = 0.7
        self.position_limits = {
            'SPY': 100,
            'QQQ': 50,
            'AAPL': 25,
            'TSLA': 10,
            'NVDA': 20
        }
        
        logger.info(f"Strategy initialized - Lookahead: {config.lookahead_minutes} min")
    
    def analyze(self, market_data: Dict[str, pd.DataFrame]) -> List[Dict]:
        """
        Analyze market data and generate signals
        Returns list of trading signals
        """
        signals = []
        
        for symbol, df in market_data.items():
            signal = self._analyze_symbol(symbol, df)
            if signal:
                signals.append(signal)
        
        return signals
    
    def _analyze_symbol(self, symbol: str, df: pd.DataFrame) -> Optional[Dict]:
        """Analyze single symbol data"""
        try:
            if df is None or len(df) < 10:
                return None
            
            # Separate current and future data
            if 'is_future' in df.columns:
                current_data = df[~df['is_future']]
                future_data = df[df['is_future']]
            else:
                # No future data, use prediction
                current_data = df
                future_data = None
            
            # Calculate current metrics
            current_price = current_data['close'].iloc[-1] if len(current_data) > 0 else 0
            
            # Determine signal based on future knowledge or prediction
            if future_data is not None and len(future_data) > 0:
                # TEST MODE: We can see the future!
                signal = self._generate_perfect_signal(
                    symbol, current_price, current_data, future_data
                )
            else:
                # PRODUCTION MODE: Use predictive analysis
                signal = self._generate_predictive_signal(
                    symbol, current_price, current_data
                )
            
            return signal
            
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}")
            return None
    
    def _generate_perfect_signal(self, symbol: str, current_price: float,
                                 current_data: pd.DataFrame, 
                                 future_data: pd.DataFrame) -> Optional[Dict]:
        """
        Generate signal with perfect future knowledge (test mode)
        """
        # Look at price in 10 minutes
        future_price = future_data['close'].iloc[-1]
        price_change = (future_price - current_price) / current_price
        
        # Generate signal based on future price movement
        signal = None
        
        if price_change > 0.002:  # 0.2% up
            # BUY signal - we know price will go up
            signal = {
                'symbol': symbol,
                'side': 'BUY',
                'signal_strength': min(0.95, 0.7 + abs(price_change) * 50),
                'quantity': self._calculate_quantity(symbol, price_change),
                'current_price': current_price,
                'predicted_price': future_price,
                'expected_return': price_change,
                'strategy': 'LOOKAHEAD_PERFECT',
                'order_type_hint': 'LIMIT_AGGRESSIVE',  # Get filled quickly
                'metadata': {
                    'lookahead_minutes': self.config.lookahead_minutes,
                    'price_change_pct': price_change * 100,
                    'confidence': 'HIGH'
                }
            }
            logger.info(f"🔮 {symbol}: Price will rise {price_change*100:.2f}% - BUY signal")
            
        elif price_change < -0.002:  # 0.2% down
            # SELL signal - we know price will drop
            signal = {
                'symbol': symbol,
                'side': 'SELL',
                'signal_strength': min(0.95, 0.7 + abs(price_change) * 50),
                'quantity': self._calculate_quantity(symbol, price_change),
                'current_price': current_price,
                'predicted_price': future_price,
                'expected_return': price_change,
                'strategy': 'LOOKAHEAD_PERFECT',
                'order_type_hint': 'LIMIT_AGGRESSIVE',
                'metadata': {
                    'lookahead_minutes': self.config.lookahead_minutes,
                    'price_change_pct': price_change * 100,
                    'confidence': 'HIGH'
                }
            }
            logger.info(f"🔮 {symbol}: Price will fall {price_change*100:.2f}% - SELL signal")
        else:
            logger.info(f"{symbol}: No significant movement expected ({price_change*100:.2f}%)")
        
        return signal
    
    def _generate_predictive_signal(self, symbol: str, current_price: float,
                                   current_data: pd.DataFrame) -> Optional[Dict]:
        """
        Generate signal using predictive analysis (production mode)
        """
        # Calculate technical indicators
        if len(current_data) < 20:
            return None
        
        # Simple momentum strategy
        returns = current_data['close'].pct_change()
        momentum = returns.rolling(10).mean().iloc[-1]
        volatility = returns.rolling(20).std().iloc[-1]
        
        # RSI calculation
        rsi = self._calculate_rsi(current_data['close'])
        
        # Generate signal based on indicators
        signal = None
        
        if momentum > 0.001 and rsi < 70:
            # Bullish signal
            signal = {
                'symbol': symbol,
                'side': 'BUY',
                'signal_strength': min(0.85, 0.6 + momentum * 100),
                'quantity': self._calculate_quantity(symbol, momentum),
                'current_price': current_price,
                'strategy': 'MOMENTUM_RSI',
                'order_type_hint': 'LIMIT_PATIENT',
                'metadata': {
                    'momentum': momentum,
                    'rsi': rsi,
                    'volatility': volatility
                }
            }
            
        elif momentum < -0.001 and rsi > 30:
            # Bearish signal
            signal = {
                'symbol': symbol,
                'side': 'SELL',
                'signal_strength': min(0.85, 0.6 + abs(momentum) * 100),
                'quantity': self._calculate_quantity(symbol, momentum),
                'current_price': current_price,
                'strategy': 'MOMENTUM_RSI',
                'order_type_hint': 'LIMIT_PATIENT',
                'metadata': {
                    'momentum': momentum,
                    'rsi': rsi,
                    'volatility': volatility
                }
            }
        
        return signal
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> float:
        """Calculate RSI indicator"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi.iloc[-1] if not pd.isna(rsi.iloc[-1]) else 50.0
    
    def _calculate_quantity(self, symbol: str, signal_strength: float) -> int:
        """Calculate order quantity based on signal strength"""
        base_qty = self.position_limits.get(symbol, 10)
        
        # Scale by signal strength
        qty = int(base_qty * min(1.0, abs(signal_strength) * 10))
        
        # Minimum quantity
        return max(1, qty)