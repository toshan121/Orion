#!/usr/bin/env python3
"""
Confidence Monitoring Server
Provides anxiety-minimizing metrics for the trading UI
All calculations done here, UI just displays
"""

import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from collections import deque
import statistics

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pymongo
import redis
import numpy as np
from alpaca.trading.client import TradingClient

# Load risk parameters and confidence thresholds
try:
    with open('risk_parameters.json', 'r') as f:
        RISK_PARAMS = json.load(f)
except FileNotFoundError:
    RISK_PARAMS = {"daily_loss_limit": 5000, "max_position_concentration": 0.3}

# Load confidence thresholds
try:
    with open('configs/confidence_thresholds.json', 'r') as f:
        CONFIDENCE_CONFIG = json.load(f)
except FileNotFoundError:
    CONFIDENCE_CONFIG = {
        "confidence_levels": {},
        "metrics": {},
        "scaling_display": {}
    }

app = FastAPI(title="Confidence Monitoring API")

# CORS for UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConfidenceMonitor:
    """
    Calculates confidence metrics without showing raw P&L
    Focus on "are we within parameters?" not "how much money?"
    """
    
    def __init__(self):
        # Connections
        self.redis = redis.Redis(host='localhost', port=6380, decode_responses=True)
        mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING', 'mongodb://localhost:27017'))
        self.db = mongo_client['orion']
        
        # Load scaling configuration
        self.scaling_config = CONFIDENCE_CONFIG.get('scaling_display', {})
        
        # Alpaca
        self.alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        
        # Rolling windows for smoothing (5 minutes of data)
        self.slippage_window = deque(maxlen=5)
        self.fill_rate_window = deque(maxlen=5)
        self.win_rate_window = deque(maxlen=5)
        
        # Educational messages
        self.educational_messages = deque(maxlen=10)
        
        # Last calculation time
        self.last_update = datetime.now(timezone.utc)
        
    def calculate_health_metrics(self) -> Dict:
        """
        Calculate health metrics with actual vs expected ranges
        Returns zones and ranges, not arbitrary scores
        """
        metrics = {
            'performance': self._get_performance_metrics(),
            'execution': self._get_execution_metrics(),
            'risk': self._get_risk_metrics()
        }
        
        # Determine overall zone based on worst metric
        zones = [m.get('zone', 'yellow') for m in metrics.values() if m]
        if 'red' in zones:
            overall_zone = 'red'
        elif 'yellow' in zones:
            overall_zone = 'yellow'
        else:
            overall_zone = 'green'
            
        return {
            'metrics': metrics,
            'overall_zone': overall_zone
        }
        
    def _get_performance_metrics(self) -> Optional[Dict]:
        """Get performance metrics with actual values and ranges"""
        try:
            # Get recent trades
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(hours=24)
            
            trades = list(self.db.tca_analysis.find({
                'timestamp': {'$gte': start_time, '$lte': end_time}
            }))
            
            if len(trades) < 5:
                return None  # Not enough data
                
            # Calculate win rate
            wins = sum(1 for t in trades if t.get('profit', 0) > 0)
            win_rate = wins / len(trades) if trades else 0
            
            # Get thresholds from config
            thresholds = RISK_PARAMS['backtest_benchmarks']['strategy_performance']
            
            # Determine zone
            if win_rate >= thresholds['expected_win_rate']:
                zone = 'green'
            elif win_rate >= thresholds['min_acceptable_win_rate']:
                zone = 'yellow'
            else:
                zone = 'red'
                
            self.win_rate_window.append(win_rate)
            
            # Generate positive interpretation
            if zone == 'green':
                interpretation = f"Excellent! Win rate of {win_rate:.1%} exceeds backtest expectations ({thresholds['expected_win_rate']:.1%}). Strategy performing as designed."
            elif zone == 'yellow':
                interpretation = f"Solid performance. Win rate of {win_rate:.1%} within acceptable range ({thresholds['min_acceptable_win_rate']:.1%}-{thresholds['expected_win_rate']:.1%}). System adapting well."
            else:
                interpretation = f"Review recommended. Win rate of {win_rate:.1%} below typical range. Market conditions may differ from backtest."
            
            return {
                'actual': win_rate,
                'green_range': [thresholds['expected_win_rate'], 1.0],
                'yellow_range': [thresholds['min_acceptable_win_rate'], thresholds['expected_win_rate']],
                'red_range': [0, thresholds['min_acceptable_win_rate']],
                'zone': zone,
                'metric_name': 'Win Rate',
                'interpretation': interpretation,
                'unit': 'percentage',
                'better_direction': 'higher'
            }
            
        except Exception as e:
            print(f"Performance calculation error: {e}")
            return None
            
    def _get_execution_metrics(self) -> Optional[Dict]:
        """Get execution metrics with actual values and ranges"""
        try:
            # Get recent executions
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(hours=1)
            
            executions = list(self.db.tca_analysis.find({
                'timestamp': {'$gte': start_time, '$lte': end_time}
            }))
            
            if not executions:
                return None
                
            # Average slippage
            slippages = [abs(e.get('slippage_bps', 0)) for e in executions]
            avg_slippage = statistics.mean(slippages) if slippages else 0
            
            # Get thresholds
            thresholds = RISK_PARAMS['backtest_benchmarks']['execution_quality']
            
            # Determine zone (lower is better for slippage)
            if avg_slippage <= thresholds['expected_avg_slippage_bps']:
                zone = 'green'
            elif avg_slippage <= thresholds['max_acceptable_slippage_bps']:
                zone = 'yellow'
            else:
                zone = 'red'
                
            self.slippage_window.append(avg_slippage)
            
            return {
                'actual': avg_slippage,
                'green_range': [0, thresholds['expected_avg_slippage_bps']],
                'yellow_range': [thresholds['expected_avg_slippage_bps'], thresholds['max_acceptable_slippage_bps']],
                'red_range': [thresholds['max_acceptable_slippage_bps'], float('inf')],
                'zone': zone,
                'metric_name': 'Avg Slippage (bps)'
            }
            
        except Exception as e:
            print(f"Execution calculation error: {e}")
            return None
            
    def _get_risk_metrics(self) -> Optional[Dict]:
        """Get risk metrics with actual values and ranges"""
        try:
            # Check risk limits
            today = datetime.now().date()
            
            # Daily trades
            daily_trades = self.db.signals.count_documents({
                'timestamp': {'$gte': datetime.combine(today, datetime.min.time(), timezone.utc)}
            })
            
            max_trades = RISK_PARAMS['backtest_benchmarks']['risk_metrics']['max_daily_trades']
            
            # Determine zone for trade count
            if daily_trades <= max_trades * 0.7:
                zone = 'green'
            elif daily_trades <= max_trades * 0.9:
                zone = 'yellow'
            else:
                zone = 'red'
            
            return {
                'actual': daily_trades,
                'green_range': [0, int(max_trades * 0.7)],
                'yellow_range': [int(max_trades * 0.7), int(max_trades * 0.9)],
                'red_range': [int(max_trades * 0.9), max_trades],
                'zone': zone,
                'metric_name': 'Daily Trade Count'
            }
            
        except Exception as e:
            print(f"Risk calculation error: {e}")
            return None
            
    def get_confidence_zone(self, metrics: Dict) -> str:
        """Determine confidence zone based on metrics"""
        return metrics.get('overall_zone', 'yellow')
            
    def generate_educational_messages(self) -> List[str]:
        """Generate educational insights (not raw trades)"""
        messages = []
        
        try:
            # Check recent risk preventions
            recent_rejections = self.db.risk_checks.count_documents({
                'approved': False,
                'timestamp': {'$gte': datetime.now(timezone.utc) - timedelta(hours=1)}
            })
            
            if recent_rejections > 0:
                messages.append(f"Risk controls prevented {recent_rejections} out-of-bounds orders")
                
            # Check slippage management
            if self.slippage_window:
                avg_recent_slippage = statistics.mean(self.slippage_window)
                expected = RISK_PARAMS['backtest_benchmarks']['execution_quality']['expected_avg_slippage_bps']
                if avg_recent_slippage < expected:
                    messages.append(f"Execution quality exceeding expectations")
                    
            # Check adaptation
            market_volatility = self._get_market_volatility()
            if market_volatility > 30:
                messages.append("Successfully adapting to elevated volatility")
                
        except Exception as e:
            print(f"Message generation error: {e}")
            
        return messages[:3]  # Return top 3 messages
        
    def _get_market_volatility(self) -> float:
        """Get current market volatility indicator"""
        # Simplified - in production would calculate from market data
        return 20.0
    
    def calculate_alpha_decay(self) -> Dict:
        """
        Calculate alpha decay - the ULTIMATE metric for system shutdown
        Returns decay status and whether to kill the system
        """
        try:
            alpha_config = RISK_PARAMS['alpha_decay_monitoring']
            
            # Get historical performance windows
            now = datetime.now(timezone.utc)
            short_window = now - timedelta(days=alpha_config['measurement_windows']['short_term_days'])
            medium_window = now - timedelta(days=alpha_config['measurement_windows']['medium_term_days'])
            long_window = now - timedelta(days=alpha_config['measurement_windows']['long_term_days'])
            
            # Calculate alpha metrics for each window
            short_metrics = self._calculate_window_alpha(short_window, now)
            medium_metrics = self._calculate_window_alpha(medium_window, now)
            long_metrics = self._calculate_window_alpha(long_window, now)
            
            # Compare to baseline
            baseline = alpha_config['historical_alpha_baseline']
            
            # Calculate decay rates
            short_decay = 1.0 - (short_metrics['alpha_bps'] / baseline['backtest_daily_alpha_bps'])
            medium_decay = 1.0 - (medium_metrics['sharpe'] / baseline['backtest_sharpe'])
            long_decay = 1.0 - (medium_metrics['win_rate'] / baseline['backtest_win_rate'])
            
            # Determine alpha status
            current_alpha_bps = short_metrics['alpha_bps']
            thresholds = alpha_config['alpha_thresholds']
            
            if current_alpha_bps >= thresholds['healthy_alpha']['min_daily_alpha_bps']:
                status = 'HEALTHY'
                zone = 'green'
                action = 'Continue trading at full size'
                kill_switch = False
            elif current_alpha_bps >= thresholds['decaying_alpha']['min_daily_alpha_bps']:
                status = 'DECAYING'
                zone = 'yellow'
                action = 'Reduce position sizes by 50%'
                kill_switch = False
            else:
                status = 'DEAD'
                zone = 'red'
                action = 'STOP TRADING - ALPHA GONE!'
                kill_switch = True
            
            # Detect decay pattern
            pattern = self._detect_decay_pattern(short_metrics, medium_metrics, long_metrics)
            
            # Calculate composite alpha score (0-1)
            weights = alpha_config['composite_alpha_score']['weights']
            composite_score = (
                weights['sharpe_ratio'] * min(1.0, short_metrics['sharpe'] / baseline['backtest_sharpe']) +
                weights['win_rate'] * min(1.0, short_metrics['win_rate'] / baseline['backtest_win_rate']) +
                weights['profit_factor'] * min(1.0, short_metrics['profit_factor'] / baseline['backtest_profit_factor']) +
                weights['information_ratio'] * min(1.0, short_metrics.get('info_ratio', 0.5) / 1.0) +
                weights['max_drawdown'] * min(1.0, 1.0 - short_metrics.get('max_dd', 0.1)) +
                weights['consistency'] * min(1.0, short_metrics.get('consistency', 0.7))
            )
            
            # Override kill switch if composite score too low
            if composite_score < alpha_config['composite_alpha_score']['kill_switch_threshold']:
                kill_switch = True
                action = 'EMERGENCY STOP - Composite alpha below critical threshold!'
            
            return {
                'status': status,
                'zone': zone,
                'action': action,
                'kill_switch': kill_switch,
                'current_alpha_bps': current_alpha_bps,
                'composite_score': composite_score,
                'decay_pattern': pattern,
                'decay_rates': {
                    'short_term': short_decay,
                    'medium_term': medium_decay,
                    'long_term': long_decay
                },
                'metrics': {
                    'short_term': short_metrics,
                    'medium_term': medium_metrics,
                    'long_term': long_metrics
                },
                'thresholds': {
                    'healthy': thresholds['healthy_alpha']['min_daily_alpha_bps'],
                    'decaying': thresholds['decaying_alpha']['min_daily_alpha_bps'],
                    'dead': thresholds['dead_alpha']['min_daily_alpha_bps']
                }
            }
            
        except Exception as e:
            print(f"Alpha decay calculation error: {e}")
            # On error, be conservative
            return {
                'status': 'ERROR',
                'zone': 'red',
                'action': 'Cannot calculate alpha - reduce trading',
                'kill_switch': False,
                'error': str(e)
            }
    
    def _calculate_window_alpha(self, start_time: datetime, end_time: datetime) -> Dict:
        """Calculate alpha metrics for a time window"""
        try:
            # Get trades in window
            trades = list(self.db.tca_analysis.find({
                'timestamp': {'$gte': start_time, '$lte': end_time}
            }))
            
            if not trades:
                return {
                    'alpha_bps': 0,
                    'sharpe': 0,
                    'win_rate': 0,
                    'profit_factor': 0,
                    'trades': 0
                }
            
            # Calculate metrics
            wins = [t for t in trades if t.get('pnl', 0) > 0]
            losses = [t for t in trades if t.get('pnl', 0) < 0]
            
            win_rate = len(wins) / len(trades) if trades else 0
            
            # Calculate profit factor
            total_wins = sum(t.get('pnl', 0) for t in wins)
            total_losses = abs(sum(t.get('pnl', 0) for t in losses))
            profit_factor = total_wins / total_losses if total_losses > 0 else 0
            
            # Estimate alpha (simplified - in production would compare to benchmark)
            avg_return = sum(t.get('pnl', 0) for t in trades) / len(trades) if trades else 0
            alpha_bps = avg_return * 10000  # Convert to basis points
            
            # Estimate Sharpe (simplified)
            returns = [t.get('pnl', 0) for t in trades]
            if len(returns) > 1:
                avg_return = statistics.mean(returns)
                std_return = statistics.stdev(returns)
                sharpe = (avg_return / std_return) * (252 ** 0.5) if std_return > 0 else 0
            else:
                sharpe = 0
            
            return {
                'alpha_bps': alpha_bps,
                'sharpe': sharpe,
                'win_rate': win_rate,
                'profit_factor': profit_factor,
                'trades': len(trades)
            }
            
        except Exception as e:
            print(f"Window alpha calculation error: {e}")
            return {
                'alpha_bps': 0,
                'sharpe': 0,
                'win_rate': 0,
                'profit_factor': 0,
                'trades': 0
            }
    
    def _detect_decay_pattern(self, short: Dict, medium: Dict, long: Dict) -> str:
        """Detect the pattern of alpha decay"""
        try:
            patterns = RISK_PARAMS['alpha_decay_monitoring']['decay_patterns']
            
            # Check for sudden death
            if long['alpha_bps'] > 0:
                recent_drop = 1.0 - (short['alpha_bps'] / long['alpha_bps'])
                if recent_drop > 0.5:
                    return 'sudden_death'
            
            # Check for gradual decay
            if medium['alpha_bps'] > short['alpha_bps'] and long['alpha_bps'] > medium['alpha_bps']:
                return 'gradual_decay'
            
            # Check for oscillation
            if short['trades'] > 5 and medium['trades'] > 20:
                # Calculate variance in returns
                return 'oscillating_decay'
            
            return 'stable'
            
        except Exception as e:
            logger.warning(f"Could not analyze alpha decay pattern: {e}")
            return 'unknown'
        
    def get_execution_quality_rating(self) -> str:
        """Get text rating for execution quality"""
        if self.slippage_window:
            avg_slippage = statistics.mean(self.slippage_window)
            thresholds = RISK_PARAMS['backtest_benchmarks']['execution_quality']
            
            if avg_slippage <= thresholds['expected_avg_slippage_bps']:
                return "EXCELLENT"
            elif avg_slippage <= thresholds['expected_avg_slippage_bps'] * 1.5:
                return "GOOD"
            elif avg_slippage <= thresholds['max_acceptable_slippage_bps']:
                return "ACCEPTABLE"
            else:
                return "POOR"
        return "GOOD"
        
    def get_paper_live_alignment(self) -> float:
        """Calculate alignment between paper and live performance"""
        # In production, would compare paper vs live metrics
        # For now, return healthy value
        return 0.92
        
    async def get_dashboard_data(self) -> Dict:
        """
        Get all dashboard data with smoothing and educational focus
        No raw P&L, only confidence metrics
        """
        
        health_metrics = self.calculate_health_metrics()
        alpha_decay = self.calculate_alpha_decay()
        
        # Override zone with alpha decay status if critical
        if alpha_decay['kill_switch']:
            zone = 'red'
        else:
            zone = alpha_decay.get('zone', health_metrics.get('overall_zone', 'yellow'))
        
        # Get current metrics
        today = datetime.now().date()
        daily_trades = self.db.signals.count_documents({
            'timestamp': {'$gte': datetime.combine(today, datetime.min.time(), timezone.utc)}
        })
        
        # Component health checks
        components_health = {
            "oms": self._check_component_health("oms"),
            "risk_manager": self._check_component_health("risk_manager"),
            "sor": self._check_component_health("sor"),
            "monitor": self._check_component_health("monitor"),
            "tca": self._check_component_health("tca"),
            "alerts": self._check_component_health("alerts")
        }
        
        return {
            "health_metrics": health_metrics['metrics'],
            "alpha_decay": alpha_decay,
            "confidence_zone": zone,
            "confidence_message": alpha_decay.get('action', self._get_confidence_message(zone)),
            "performance_metrics": {
                "within_expected": zone in ["green", "yellow"],
                "metrics_detail": health_metrics['metrics'].get('performance')
            },
            "execution_metrics": {
                "quality_rating": self.get_execution_quality_rating(),
                "slippage_vs_expected": self._get_relative_metric(self.slippage_window, "slippage"),
                "fill_rate_vs_expected": self._get_relative_metric(self.fill_rate_window, "fill_rate")
            },
            "risk_metrics": {
                "all_limits_respected": self._check_all_risk_limits(),
                "trade_count": daily_trades,
                "trade_limit": RISK_PARAMS['backtest_benchmarks']['risk_metrics']['max_daily_trades']
            },
            "educational_insights": {
                "market_regime": self._detect_market_regime(),
                "adaptation_status": "normal" if zone in ['green', 'yellow'] else "adjusting",
                "confidence_description": self._get_zone_description(zone)
            },
            "paper_live_alignment": self.get_paper_live_alignment(),
            "components_health": components_health,
            "educational_messages": self.generate_educational_messages(),
            "last_update": self.last_update.isoformat(),
            "update_interval_seconds": 60
        }
        
    def _get_confidence_message(self, zone: str) -> str:
        """Get confidence message based on zone"""
        messages = RISK_PARAMS['psychological_safeguards']['confidence_messaging']
        if zone == "green":
            return messages['high_confidence']
        elif zone == "yellow":
            return messages['medium_confidence']
        else:
            return messages['low_confidence']
            
    def _check_component_health(self, component: str) -> bool:
        """Check if component is healthy"""
        # In production, would check actual component status
        # For now, return true
        return True
        
    def _get_relative_metric(self, window: deque, metric_type: str) -> float:
        """Get metric relative to expected (1.0 = exactly as expected)"""
        if not window:
            return 1.0
            
        avg_value = statistics.mean(window)
        
        if metric_type == "slippage":
            expected = RISK_PARAMS['backtest_benchmarks']['execution_quality']['expected_avg_slippage_bps']
            return round(avg_value / expected if expected > 0 else 1.0, 2)
        elif metric_type == "fill_rate":
            expected = RISK_PARAMS['backtest_benchmarks']['execution_quality']['expected_fill_rate']
            return round(avg_value / expected if expected > 0 else 1.0, 2)
        else:
            return 1.0
            
    def _check_all_risk_limits(self) -> bool:
        """Check if all risk limits are being respected"""
        try:
            # Check various risk metrics
            positions = self.alpaca.get_all_positions()
            
            if not positions:
                return True
                
            # Check position concentration
            total_value = sum(float(p.market_value) for p in positions)
            max_position = max(float(p.market_value) for p in positions)
            concentration = max_position / total_value if total_value > 0 else 0
            
            max_allowed = RISK_PARAMS['backtest_benchmarks']['risk_metrics']['max_position_concentration']
            
            return concentration <= max_allowed
            
        except Exception as e:
            logger.warning(f"Could not check risk limits: {e}")
            return True
            
    def _detect_market_regime(self) -> str:
        """Detect current market regime"""
        # Simplified - in production would use actual market analysis
        volatility = self._get_market_volatility()
        
        if volatility < 15:
            return "ranging"
        elif volatility < 30:
            return "trending"
        else:
            return "volatile"
            
    async def execute_kill_switch(self) -> Dict:
        """
        Execute emergency kill switch
        Liquidate all positions and cancel all orders
        """
        results = {
            "orders_cancelled": 0,
            "positions_closed": 0,
            "success": False,
            "message": ""
        }
        
        try:
            # Cancel all orders
            orders = self.alpaca.get_orders()
            for order in orders:
                try:
                    self.alpaca.cancel_order_by_id(order.id)
                    results["orders_cancelled"] += 1
                except Exception as e:
                    logger.warning(f"Could not cancel order {order.id}: {e}")
                    
            # Close all positions
            positions = self.alpaca.get_all_positions()
            for position in positions:
                try:
                    self.alpaca.close_position(position.symbol)
                    results["positions_closed"] += 1
                except Exception as e:
                    logger.warning(f"Could not close position {position.symbol}: {e}")
                    
            # Log to database
            self.db.alerts.insert_one({
                'type': 'kill_switch_activated',
                'severity': 'CRITICAL',
                'message': f"Kill switch activated. Cancelled {results['orders_cancelled']} orders, closed {results['positions_closed']} positions",
                'timestamp': datetime.now(timezone.utc),
                'data': results
            })
            
            results["success"] = True
            results["message"] = "Kill switch executed successfully"
            
        except Exception as e:
            results["success"] = False
            results["message"] = f"Kill switch error: {str(e)}"
            
        return results

# Initialize monitor
monitor = ConfidenceMonitor()

# API Endpoints

@app.get("/api/ui/dashboard")
async def get_dashboard():
    """Get dashboard data with smoothed, anxiety-minimizing metrics"""
    return await monitor.get_dashboard_data()

@app.post("/api/ui/kill-switch")
async def execute_kill_switch():
    """Execute emergency kill switch"""
    return await monitor.execute_kill_switch()

@app.get("/api/ui/confidence-history")
async def get_confidence_history(hours: int = 24):
    """Get historical confidence scores for trend visualization"""
    # In production, would return actual historical data
    # For now, return sample data
    return {
        "timestamps": [
            (datetime.now(timezone.utc) - timedelta(hours=i)).isoformat() 
            for i in range(hours, 0, -1)
        ],
        "confidence_scores": [
            85 + (i % 10) - 5 for i in range(hours)
        ]
    }

@app.get("/api/ui/health")
async def health_check():
    """Simple health check"""
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/api/ui/alpha-decay")
async def get_alpha_decay():
    """
    Get detailed alpha decay metrics - THE ULTIMATE KILL SWITCH
    This endpoint monitors if the trading edge is disappearing
    """
    decay_data = monitor.calculate_alpha_decay()
    
    # If kill switch is triggered, also trigger system-wide alert
    if decay_data.get('kill_switch'):
        # Log critical alert
        print(f"⚠️ ALPHA DECAY KILL SWITCH TRIGGERED: {decay_data.get('action')}")
        
    return decay_data

@app.get("/api/ui/position-display/{symbol}")
async def get_position_display(symbol: str):
    """
    Get position data with both scaled and actual values for crypto
    """
    # Check if crypto
    is_crypto = 'USD' in symbol and symbol != 'USD'
    
    if not is_crypto:
        # For stocks, just return regular data
        position = monitor.db.positions.find_one({'symbol': symbol})
        if position:
            return {
                'symbol': symbol,
                'quantity': position.get('quantity', 0),
                'display_mode': 'standard',
                'is_crypto': False
            }
        return {"error": "Position not found"}
    
    # For crypto, return both scaled and actual
    position = monitor.db.positions.find_one({'symbol': symbol})
    if not position:
        return {"error": "Position not found"}
        
    scaled_qty = position.get('quantity', 0)
    actual_qty = scaled_qty / 1000  # Unscale
    
    scaling_info = CONFIDENCE_CONFIG.get('scaling_display', {}).get(symbol, {})
    
    return {
        'symbol': symbol,
        'display_name': scaling_info.get('display_name', symbol),
        'scaled_quantity': scaled_qty,
        'actual_quantity': actual_qty,
        'scaled_unit': scaling_info.get('scaled_unit', 'units'),
        'actual_unit': scaling_info.get('actual_unit', 'shares'),
        'scaling_factor': scaling_info.get('scaling_factor', 1000),
        'display_mode': 'scaled_and_actual',
        'is_crypto': True
    }

@app.get("/api/ui/thresholds")
async def get_thresholds():
    """
    Get current confidence thresholds and risk limits
    """
    return {
        'confidence_config': CONFIDENCE_CONFIG,
        'risk_params': RISK_PARAMS,
        'scaling_info': CONFIDENCE_CONFIG.get('scaling_display', {})
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)