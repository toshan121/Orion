#!/usr/bin/env python3
"""
LEAN Backtesting Setup
Configure and run backtests with LEAN CLI without Docker
"""

import os
import json
import subprocess
import asyncio
from datetime import datetime, timedelta
from pathlib import Path

class LeanBacktestManager:
    """Manage LEAN backtesting without Docker"""
    
    def __init__(self, project_dir='/Users/toshan/PycharmProjects/Orion/lean_projects'):
        self.project_dir = Path(project_dir)
        self.lean_config_dir = self.project_dir / 'config'
        self.algorithms_dir = self.project_dir / 'algorithms'
        self.results_dir = self.project_dir / 'results'
        
        # Create directories
        for dir_path in [self.project_dir, self.lean_config_dir, self.algorithms_dir, self.results_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
    
    def create_lean_config(self):
        """Create LEAN configuration for local backtesting"""
        config = {
            "environment": "backtesting",
            "algorithm-type-name": "OrionTradingAlgorithm",
            "algorithm-language": "Python",
            "algorithm-location": str(self.algorithms_dir / "orion_trading_algorithm.py"),
            "data-folder": str(self.project_dir / "data"),
            "cache-location": str(self.project_dir / "cache"),
            "debugging": True,
            "debugging-method": "PTVSD",
            "log-handler": "FileLogHandler",
            "messaging-handler": "FileMessagingHandler",
            "job-queue-handler": "FileJobQueueHandler",
            "api-handler": "FileApiHandler",
            "map-file-provider": "LocalDiskMapFileProvider",
            "factor-file-provider": "LocalDiskFactorFileProvider",
            "data-provider": "DefaultDataProvider",
            "alpha-handler": "DefaultAlphaHandler",
            "data-channel-provider": "DataChannelProvider",
            "object-store": "LocalObjectStore",
            "data-permission-manager": "DataPermissionManager"
        }
        
        config_path = self.lean_config_dir / 'config.json'
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        
        print(f"✅ LEAN config created: {config_path}")
        return config_path
    
    def create_sample_algorithm(self):
        """Create a sample trading algorithm using LEAN execution models"""
        algorithm_code = '''
import clr
clr.AddReference("System")
clr.AddReference("QuantConnect.Algorithm")
clr.AddReference("QuantConnect.Common")

from System import *
from QuantConnect import *
from QuantConnect.Algorithm import *
from QuantConnect.Data import *
from QuantConnect.Orders import *
from QuantConnect.Algorithm.Framework.Execution import *

class OrionTradingAlgorithm(QCAlgorithm):
    """
    Orion Trading Algorithm with LEAN execution models
    Tests URGENT/NORMAL/PATIENT execution strategies
    """
    
    def Initialize(self):
        self.SetStartDate(2024, 1, 1)
        self.SetEndDate(2024, 12, 31)  
        self.SetCash(100000)
        
        # Add crypto asset
        self.crypto = self.AddCrypto("BTCUSD", Resolution.Minute)
        self.symbol = self.crypto.Symbol
        
        # Test different execution models
        self.urgent_model = ImmediateExecutionModel()
        self.normal_model = VolumeWeightedAveragePriceExecutionModel()
        self.patient_model = StandardDeviationExecutionModel()
        
        # Track execution performance
        self.executions = []
        self.current_strategy = "urgent"  # Start with urgent
        
        # Set execution model
        self.SetExecution(self.urgent_model)
        
        # Schedule strategy switches to test all models
        self.Schedule.On(
            self.DateRules.MonthStart("BTCUSD"), 
            self.TimeRules.At(9, 30),
            self.SwitchStrategy
        )
    
    def OnData(self, data):
        """Execute trades using current strategy"""
        if not data.ContainsKey(self.symbol):
            return
            
        price = data[self.symbol].Close
        
        # Simple momentum strategy for testing
        if not self.Portfolio.Invested:
            # Buy signal
            order_ticket = self.MarketOrder(self.symbol, 0.1)
            
            self.executions.append({
                'timestamp': self.Time,
                'strategy': self.current_strategy,
                'action': 'BUY',
                'price': price,
                'order_id': order_ticket.OrderId
            })
            
            self.Log(f"BUY order placed using {self.current_strategy} strategy @ ${price}")
            
        elif self.Time.day % 5 == 0:  # Sell every 5 days
            order_ticket = self.MarketOrder(self.symbol, -0.1)
            
            self.executions.append({
                'timestamp': self.Time,
                'strategy': self.current_strategy, 
                'action': 'SELL',
                'price': price,
                'order_id': order_ticket.OrderId
            })
            
            self.Log(f"SELL order placed using {self.current_strategy} strategy @ ${price}")
    
    def SwitchStrategy(self):
        """Switch between execution strategies to test all"""
        if self.current_strategy == "urgent":
            self.current_strategy = "normal"
            self.SetExecution(self.normal_model)
            self.Log("Switched to NORMAL (VWAP) execution model")
        elif self.current_strategy == "normal":
            self.current_strategy = "patient"
            self.SetExecution(self.patient_model)
            self.Log("Switched to PATIENT (Standard Deviation) execution model")
        else:
            self.current_strategy = "urgent"
            self.SetExecution(self.urgent_model)
            self.Log("Switched to URGENT (Immediate) execution model")
    
    def OnOrderEvent(self, orderEvent):
        """Track order execution quality"""
        if orderEvent.Status == OrderStatus.Filled:
            execution_info = {
                'order_id': orderEvent.OrderId,
                'fill_price': orderEvent.FillPrice,
                'fill_quantity': orderEvent.FillQuantity,
                'strategy': self.current_strategy,
                'timestamp': self.Time
            }
            
            self.Log(f"Order {orderEvent.OrderId} filled @ ${orderEvent.FillPrice} using {self.current_strategy} strategy")
    
    def OnEndOfAlgorithm(self):
        """Log final performance metrics"""
        self.Log(f"Backtest completed with {len(self.executions)} executions")
        self.Log(f"Final portfolio value: ${self.Portfolio.TotalPortfolioValue}")
        
        # Calculate strategy performance
        for strategy in ["urgent", "normal", "patient"]:
            strategy_executions = [e for e in self.executions if e['strategy'] == strategy]
            self.Log(f"{strategy.upper()} strategy: {len(strategy_executions)} executions")
'''
        
        algorithm_path = self.algorithms_dir / 'orion_trading_algorithm.py'
        with open(algorithm_path, 'w') as f:
            f.write(algorithm_code)
        
        print(f"✅ Sample algorithm created: {algorithm_path}")
        return algorithm_path
    
    def run_backtest(self, start_date='2024-01-01', end_date='2024-03-31'):
        """Run backtest using LEAN CLI"""
        print(f"🚀 Starting LEAN backtest: {start_date} to {end_date}")
        
        try:
            # Check if lean command is available
            result = subprocess.run(['lean', '--version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                print("❌ LEAN CLI not available. Install with: pip install lean")
                return None
            
            print(f"✅ LEAN CLI version: {result.stdout.strip()}")
            
            # Create backtest command
            cmd = [
                'lean', 'backtest',
                '--algorithm-location', str(self.algorithms_dir),
                '--data-folder', str(self.project_dir / 'data'),
                '--results', str(self.results_dir),
                '--start', start_date,
                '--end', end_date
            ]
            
            print(f"Running: {' '.join(cmd)}")
            
            # Run backtest
            result = subprocess.run(cmd, 
                                  capture_output=True, text=True, 
                                  cwd=str(self.project_dir),
                                  timeout=300)  # 5 minute timeout
            
            if result.returncode == 0:
                print("✅ Backtest completed successfully!")
                print("📊 Results:")
                print(result.stdout)
                
                # Look for results files
                result_files = list(self.results_dir.glob('*.json'))
                if result_files:
                    print(f"📁 Results saved to: {result_files[0]}")
                    return result_files[0]
            else:
                print("❌ Backtest failed:")
                print("STDOUT:", result.stdout)
                print("STDERR:", result.stderr)
                return None
                
        except subprocess.TimeoutExpired:
            print("❌ Backtest timed out (5 minutes)")
            return None
        except Exception as e:
            print(f"❌ Backtest error: {e}")
            return None
    
    def analyze_results(self, results_file):
        """Analyze backtest results"""
        if not results_file or not results_file.exists():
            print("❌ No results file to analyze")
            return
        
        try:
            with open(results_file, 'r') as f:
                results = json.load(f)
            
            print("\n📊 BACKTEST ANALYSIS")
            print("=" * 50)
            
            # Key metrics
            if 'Statistics' in results:
                stats = results['Statistics']
                print(f"📈 Total Return: {stats.get('Total Performance', {}).get('Portfolio Statistics', {}).get('Total Return', 'N/A')}")
                print(f"📉 Max Drawdown: {stats.get('Total Performance', {}).get('Portfolio Statistics', {}).get('Maximum Drawdown', 'N/A')}")
                print(f"🎯 Sharpe Ratio: {stats.get('Total Performance', {}).get('Portfolio Statistics', {}).get('Sharpe Ratio', 'N/A')}")
            
            # Order analysis
            if 'Orders' in results:
                orders = results['Orders']
                print(f"📋 Total Orders: {len(orders)}")
                
                # Group by execution model (if tracked)
                urgent_orders = [o for o in orders if 'urgent' in str(o).lower()]
                normal_orders = [o for o in orders if 'normal' in str(o).lower()]
                patient_orders = [o for o in orders if 'patient' in str(o).lower()]
                
                print(f"⚡ URGENT orders: {len(urgent_orders)}")
                print(f"⚖️  NORMAL orders: {len(normal_orders)}")
                print(f"🐌 PATIENT orders: {len(patient_orders)}")
            
        except Exception as e:
            print(f"❌ Results analysis error: {e}")

def main():
    """Run LEAN backtesting setup and test"""
    print("🎯 LEAN BACKTESTING SETUP")
    print("=" * 50)
    
    # Initialize manager
    manager = LeanBacktestManager()
    
    print("\n1. Creating LEAN configuration...")
    config_path = manager.create_lean_config()
    
    print("\n2. Creating sample algorithm...")
    algorithm_path = manager.create_sample_algorithm()
    
    print("\n3. Testing LEAN CLI availability...")
    try:
        result = subprocess.run(['lean', '--version'], 
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print(f"✅ LEAN CLI available: {result.stdout.strip()}")
            
            # Try to run a simple backtest
            print("\n4. Running sample backtest...")
            results_file = manager.run_backtest('2024-01-01', '2024-01-31')  # Short test period
            
            if results_file:
                print("\n5. Analyzing results...")
                manager.analyze_results(results_file)
            
        else:
            print("❌ LEAN CLI not working properly")
            print("STDERR:", result.stderr)
    except FileNotFoundError:
        print("❌ LEAN CLI not installed. Install with:")
        print("   pip install lean")
    except Exception as e:
        print(f"❌ Error checking LEAN CLI: {e}")
    
    print(f"\n📁 Project created in: {manager.project_dir}")
    print("You can manually run backtests with:")
    print(f"  cd {manager.project_dir}")
    print("  lean backtest --algorithm-location algorithms/")

if __name__ == "__main__":
    main()