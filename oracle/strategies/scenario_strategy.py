#!/usr/bin/env python3
"""
Scenario-Based Strategy for Oracle
Generates various trading scenarios for comprehensive testing
"""

import logging
import random
from datetime import datetime
from typing import Dict, List, Optional
import numpy as np

logger = logging.getLogger('Oracle.ScenarioStrategy')

class ScenarioStrategy:
    """
    Strategy that generates various scenarios for testing:
    - Winning trades
    - Losing trades  
    - Risk limit triggers
    - Rapid fire signals
    - Market stress conditions
    """
    
    def __init__(self):
        self.scenario_counter = 0
        self.scenarios = [
            'winning_trade',
            'losing_trade',
            'large_position',
            'rapid_fire',
            'volatility_spike',
            'kill_switch_trigger',
            'normal_trade',
            'no_signal'
        ]
        
        # Track recent signals for rapid fire
        self.recent_signals = []
        self.last_signal_time = None
        
        logger.info("Scenario Strategy initialized")
    
    def generate_signals(self, symbols: List[str]) -> List[Dict]:
        """Generate signals based on rotating scenarios"""
        
        # Pick scenario
        scenario = self._pick_scenario()
        logger.info(f"🎭 Scenario: {scenario}")
        
        if scenario == 'winning_trade':
            return self._generate_winning_trades(symbols)
        elif scenario == 'losing_trade':
            return self._generate_losing_trades(symbols)
        elif scenario == 'large_position':
            return self._generate_large_positions(symbols)
        elif scenario == 'rapid_fire':
            return self._generate_rapid_fire(symbols)
        elif scenario == 'volatility_spike':
            return self._generate_volatility_trades(symbols)
        elif scenario == 'kill_switch_trigger':
            return self._generate_kill_switch_scenario(symbols)
        elif scenario == 'normal_trade':
            return self._generate_normal_trades(symbols)
        else:
            logger.info("No signal scenario")
            return []
    
    def _pick_scenario(self) -> str:
        """Pick next scenario based on counter and randomness"""
        self.scenario_counter += 1
        
        # Cycle through scenarios with some randomness
        if self.scenario_counter % 10 == 0:
            # Every 10th signal, try kill switch
            return 'kill_switch_trigger'
        elif self.scenario_counter % 5 == 0:
            # Every 5th signal, large position
            return 'large_position'
        elif self.scenario_counter % 3 == 0:
            # Every 3rd signal, losing trade
            return 'losing_trade'
        elif random.random() < 0.2:
            # 20% chance of rapid fire
            return 'rapid_fire'
        elif random.random() < 0.3:
            # 30% chance of no signal
            return 'no_signal'
        elif random.random() < 0.5:
            # 50% chance of normal trade
            return 'normal_trade'
        else:
            # Default to winning trade
            return 'winning_trade'
    
    def _generate_winning_trades(self, symbols: List[str]) -> List[Dict]:
        """Generate high-confidence winning signals"""
        signals = []
        
        for symbol in symbols[:2]:  # Pick 2 symbols
            side = random.choice(['BUY', 'SELL'])
            signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': random.uniform(0.85, 0.95),
                'quantity': random.randint(5, 20),
                'strategy': 'HIGH_CONFIDENCE',
                'order_type_hint': 'LIMIT_AGGRESSIVE',
                'metadata': {
                    'scenario': 'winning_trade',
                    'expected_pnl': random.uniform(50, 200),
                    'confidence': 'HIGH',
                    'stop_loss': 0.005,  # 0.5% stop
                    'take_profit': 0.015  # 1.5% target
                }
            }
            signals.append(signal)
            logger.info(f"✅ Winning signal: {symbol} {side}")
        
        return signals
    
    def _generate_losing_trades(self, symbols: List[str]) -> List[Dict]:
        """Generate signals that will likely lose (for testing risk management)"""
        signals = []
        
        symbol = random.choice(symbols)
        # Deliberately pick wrong direction
        side = random.choice(['BUY', 'SELL'])
        
        signal = {
            'symbol': symbol,
            'side': side,
            'signal_strength': random.uniform(0.6, 0.7),  # Lower confidence
            'quantity': random.randint(10, 30),
            'strategy': 'CONTRARIAN',
            'order_type_hint': 'LIMIT_PATIENT',
            'metadata': {
                'scenario': 'losing_trade',
                'expected_pnl': random.uniform(-100, -50),
                'confidence': 'LOW',
                'warning': 'Test losing scenario'
            }
        }
        signals.append(signal)
        logger.info(f"❌ Losing signal: {symbol} {side}")
        
        return signals
    
    def _generate_large_positions(self, symbols: List[str]) -> List[Dict]:
        """Generate large position signals to test risk limits"""
        signals = []
        
        symbol = random.choice(symbols)
        side = random.choice(['BUY', 'SELL'])
        
        signal = {
            'symbol': symbol,
            'side': side,
            'signal_strength': 0.9,
            'quantity': random.randint(100, 500),  # Large size
            'strategy': 'MOMENTUM_BREAKOUT',
            'order_type_hint': 'LIMIT_AGGRESSIVE',
            'metadata': {
                'scenario': 'large_position',
                'risk_check': 'Should trigger position limits',
                'max_position_test': True
            }
        }
        signals.append(signal)
        logger.info(f"📊 Large position: {symbol} {side} x{signal['quantity']}")
        
        return signals
    
    def _generate_rapid_fire(self, symbols: List[str]) -> List[Dict]:
        """Generate multiple signals quickly"""
        signals = []
        
        # Generate 5-10 signals at once
        num_signals = random.randint(5, 10)
        
        for i in range(num_signals):
            symbol = random.choice(symbols)
            side = random.choice(['BUY', 'SELL'])
            
            signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': random.uniform(0.7, 0.85),
                'quantity': random.randint(1, 10),
                'strategy': 'RAPID_SCALP',
                'order_type_hint': 'IOC',  # Immediate or cancel
                'metadata': {
                    'scenario': 'rapid_fire',
                    'batch': i + 1,
                    'total_batch': num_signals
                }
            }
            signals.append(signal)
        
        logger.info(f"🔥 Rapid fire: {num_signals} signals")
        return signals
    
    def _generate_volatility_trades(self, symbols: List[str]) -> List[Dict]:
        """Generate signals for volatile market conditions"""
        signals = []
        
        for symbol in symbols[:3]:
            side = random.choice(['BUY', 'SELL'])
            
            signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': random.uniform(0.75, 0.9),
                'quantity': random.randint(5, 15),
                'strategy': 'VOLATILITY_CAPTURE',
                'order_type_hint': 'LIMIT_PATIENT',
                'metadata': {
                    'scenario': 'volatility_spike',
                    'implied_vol': random.uniform(30, 60),
                    'wide_spread': True,
                    'adjust_limits': True
                }
            }
            signals.append(signal)
        
        logger.info(f"📈 Volatility trades: {len(signals)} signals")
        return signals
    
    def _generate_kill_switch_scenario(self, symbols: List[str]) -> List[Dict]:
        """Generate scenario to trigger kill switch"""
        signals = []
        
        # Generate multiple large losing trades
        for i in range(5):
            symbol = random.choice(symbols)
            side = random.choice(['BUY', 'SELL'])
            
            signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': 0.95,  # High confidence but wrong
                'quantity': random.randint(50, 100),
                'strategy': 'AGGRESSIVE_LOSS',
                'order_type_hint': 'MARKET',
                'metadata': {
                    'scenario': 'kill_switch_trigger',
                    'test_emergency_stop': True,
                    'expected_loss': random.uniform(-500, -1000),
                    'batch': i + 1
                }
            }
            signals.append(signal)
        
        logger.warning(f"🚨 Kill switch scenario: {len(signals)} aggressive signals")
        return signals
    
    def _generate_normal_trades(self, symbols: List[str]) -> List[Dict]:
        """Generate normal trading signals"""
        signals = []
        
        num_signals = random.randint(1, 3)
        
        for _ in range(num_signals):
            symbol = random.choice(symbols)
            side = random.choice(['BUY', 'SELL'])
            
            signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': random.uniform(0.7, 0.85),
                'quantity': random.randint(5, 25),
                'strategy': 'STANDARD',
                'order_type_hint': 'LIMIT_PATIENT',
                'metadata': {
                    'scenario': 'normal_trade',
                    'routine': True
                }
            }
            signals.append(signal)
        
        logger.info(f"📍 Normal trades: {len(signals)} signals")
        return signals