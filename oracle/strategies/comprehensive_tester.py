#!/usr/bin/env python3
"""
COMPREHENSIVE ALGORITHM TESTING STRATEGY
Tests all available algorithms including:
- Pegged orders (premarket/afterhours)
- Adaptive (Patient, Normal, Urgent)
- VWAP/TWAP
- Phased execution
- Smart routing
"""

import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class ComprehensiveTestStrategy:
    """
    Comprehensive testing strategy that cycles through all algorithms
    Tests each with various market conditions and parameters
    """
    
    def __init__(self):
        self.test_scenarios = self._build_test_scenarios()
        self.current_scenario_idx = 0
        self.last_signal_time = None
        self.min_interval_seconds = 30  # Minimum time between signals
        
    def _build_test_scenarios(self) -> List[Dict]:
        """Build comprehensive test scenarios for all algorithms"""
        
        symbols = ['AAPL', 'MSFT', 'TSLA', 'SPY', 'QQQ', 'NVDA', 'META', 'GOOGL']
        
        scenarios = []
        
        # 1. PEGGED ORDERS (Critical for premarket/afterhours)
        for peg_type in ['MIDPOINT', 'BID', 'ASK', 'PRIMARY']:
            scenarios.append({
                'name': f'pegged_{peg_type.lower()}',
                'symbol': random.choice(symbols),
                'side': random.choice(['BUY', 'SELL']),
                'quantity': random.randint(10, 100),
                'order_type_hint': 'pegged',
                'algo_params': {
                    'peg_type': peg_type,
                    'offset': random.uniform(-0.05, 0.05),
                    'outside_rth': True  # Critical for premarket
                },
                'test_purpose': f'Test {peg_type} pegging in premarket/afterhours',
                'critical': True
            })
        
        # 2. ADAPTIVE ALGORITHMS (IB's smart execution)
        for urgency in ['Patient', 'Normal', 'Urgent']:
            scenarios.append({
                'name': f'adaptive_{urgency.lower()}',
                'symbol': random.choice(symbols),
                'side': random.choice(['BUY', 'SELL']),
                'quantity': random.randint(50, 500),
                'order_type_hint': 'adaptive',
                'algo_params': {
                    'urgency': urgency,
                    'max_pct_vol': 0.1  # 10% of volume
                },
                'test_purpose': f'Test Adaptive algo with {urgency} urgency',
                'critical': urgency == 'Normal'
            })
        
        # 3. VWAP STRATEGY (Volume-weighted execution)
        scenarios.append({
            'name': 'vwap_standard',
            'symbol': random.choice(symbols),
            'side': 'BUY',
            'quantity': random.randint(100, 1000),
            'order_type_hint': 'vwap',
            'algo_params': {
                'start_time': None,  # Will be set at runtime
                'end_time': None,    # Will be set at runtime
                'max_pct_vol': 0.15,
                'allow_past_end_time': True
            },
            'test_purpose': 'Test VWAP execution for large orders',
            'critical': False
        })
        
        # 4. TWAP STRATEGY (Time-weighted execution)
        scenarios.append({
            'name': 'twap_standard',
            'symbol': random.choice(symbols),
            'side': 'SELL',
            'quantity': random.randint(100, 1000),
            'order_type_hint': 'twap',
            'algo_params': {
                'duration_minutes': 30,
                'randomize_size': True,
                'randomize_time': True
            },
            'test_purpose': 'Test TWAP for consistent execution',
            'critical': False
        })
        
        # 5. PHASED END-OF-DAY STRATEGY
        scenarios.append({
            'name': 'phased_eod',
            'symbol': random.choice(symbols),
            'side': random.choice(['BUY', 'SELL']),
            'quantity': random.randint(200, 2000),
            'order_type_hint': 'phased',
            'algo_params': {
                'phases': [
                    {'pct': 0.3, 'strategy': 'adaptive_patient'},
                    {'pct': 0.5, 'strategy': 'adaptive_normal'},
                    {'pct': 0.2, 'strategy': 'adaptive_urgent'}
                ]
            },
            'test_purpose': 'Test phased execution for EOD signals',
            'critical': True
        })
        
        # 6. MARKET ORDERS (Simple but important)
        scenarios.append({
            'name': 'market_immediate',
            'symbol': random.choice(symbols),
            'side': random.choice(['BUY', 'SELL']),
            'quantity': random.randint(1, 50),
            'order_type_hint': 'market',
            'algo_params': {},
            'test_purpose': 'Test immediate market execution',
            'critical': False
        })
        
        # 7. LIMIT ORDERS WITH SMART ROUTING
        scenarios.append({
            'name': 'smart_limit',
            'symbol': random.choice(symbols),
            'side': random.choice(['BUY', 'SELL']),
            'quantity': random.randint(10, 100),
            'order_type_hint': 'limit',
            'algo_params': {
                'price_offset': random.uniform(-0.10, 0.10),  # % from mid
                'time_in_force': 'GTC',
                'outside_rth': True
            },
            'test_purpose': 'Test smart limit order routing',
            'critical': False
        })
        
        # 8. PEGGED TO BENCHMARK (Special pegged type)
        scenarios.append({
            'name': 'pegged_benchmark',
            'symbol': 'SPY',  # Use index ETF
            'side': random.choice(['BUY', 'SELL']),
            'quantity': random.randint(50, 200),
            'order_type_hint': 'pegged_benchmark',
            'algo_params': {
                'benchmark': 'VWAP',
                'offset': 0.0,
                'outside_rth': True
            },
            'test_purpose': 'Test pegging to VWAP benchmark',
            'critical': True
        })
        
        # 9. STRESS TEST - RAPID FIRE
        for i in range(3):
            scenarios.append({
                'name': f'stress_rapid_{i}',
                'symbol': random.choice(symbols),
                'side': random.choice(['BUY', 'SELL']),
                'quantity': random.randint(1, 10),
                'order_type_hint': random.choice(['market', 'limit', 'pegged']),
                'algo_params': {
                    'test_mode': 'rapid_fire',
                    'delay_ms': 100
                },
                'test_purpose': f'Stress test with rapid order {i}',
                'critical': False
            })
        
        # 10. EDGE CASES
        # Very small order
        scenarios.append({
            'name': 'edge_tiny',
            'symbol': 'AAPL',
            'side': 'BUY',
            'quantity': 1,
            'order_type_hint': 'adaptive',
            'algo_params': {'urgency': 'Patient'},
            'test_purpose': 'Test minimum order size handling',
            'critical': False
        })
        
        # Very large order
        scenarios.append({
            'name': 'edge_large',
            'symbol': 'SPY',
            'side': 'SELL',
            'quantity': 10000,
            'order_type_hint': 'vwap',
            'algo_params': {'max_pct_vol': 0.05},
            'test_purpose': 'Test large order handling and splitting',
            'critical': True
        })
        
        return scenarios
    
    def should_generate_signal(self) -> bool:
        """Check if we should generate a new signal"""
        now = datetime.now()
        
        # Check minimum interval
        if self.last_signal_time:
            elapsed = (now - self.last_signal_time).total_seconds()
            if elapsed < self.min_interval_seconds:
                return False
        
        return True
    
    def generate_signal(self) -> Optional[Dict]:
        """Generate next test signal"""
        
        if not self.should_generate_signal():
            return None
        
        # Get current scenario
        if self.current_scenario_idx >= len(self.test_scenarios):
            self.current_scenario_idx = 0  # Loop back
            logger.info("🔄 Completed full test cycle, restarting...")
        
        scenario = self.test_scenarios[self.current_scenario_idx]
        
        # Build signal
        signal = {
            'signal_id': f"test_{scenario['name']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'timestamp_utc': datetime.utcnow().isoformat() + 'Z',
            'strategy_id': f"TEST_{scenario['name'].upper()}",
            'symbol': scenario['symbol'],
            'side': scenario['side'],
            'quantity': scenario['quantity'],
            'signal_strength': 0.5 if not scenario['critical'] else 0.9,
            'order_type_hint': scenario['order_type_hint'],
            'algo_params': scenario['algo_params'],
            'metadata': {
                'test_scenario': scenario['name'],
                'test_purpose': scenario['test_purpose'],
                'critical_test': scenario['critical'],
                'scenario_index': self.current_scenario_idx,
                'total_scenarios': len(self.test_scenarios)
            }
        }
        
        # Special handling for time-based algos
        if scenario['order_type_hint'] == 'vwap':
            now = datetime.now()
            signal['algo_params']['start_time'] = now.isoformat()
            signal['algo_params']['end_time'] = (now + timedelta(hours=1)).isoformat()
        
        # Log test details
        logger.info(f"""
╔══════════════════════════════════════════════════════════════╗
║ TEST SCENARIO: {scenario['name']:45} ║
╠══════════════════════════════════════════════════════════════╣
║ Purpose: {scenario['test_purpose']:52} ║
║ Symbol: {scenario['symbol']:8} Side: {scenario['side']:4} Qty: {scenario['quantity']:6}              ║
║ Algorithm: {scenario['order_type_hint']:50} ║
║ Critical: {'YES ⚠️' if scenario['critical'] else 'NO':52} ║
║ Progress: {self.current_scenario_idx + 1}/{len(self.test_scenarios)} scenarios                            ║
╚══════════════════════════════════════════════════════════════╝
        """)
        
        # Move to next scenario
        self.current_scenario_idx += 1
        self.last_signal_time = datetime.now()
        
        return signal
    
    def get_status(self) -> Dict:
        """Get current testing status"""
        return {
            'current_scenario': self.current_scenario_idx,
            'total_scenarios': len(self.test_scenarios),
            'current_test': self.test_scenarios[min(self.current_scenario_idx, len(self.test_scenarios)-1)]['name'] if self.test_scenarios else 'None',
            'last_signal_time': self.last_signal_time.isoformat() if self.last_signal_time else None,
            'completion_percentage': (self.current_scenario_idx / len(self.test_scenarios)) * 100 if self.test_scenarios else 0
        }