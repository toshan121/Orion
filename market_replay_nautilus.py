#!/usr/bin/env python3
"""
MARKET REPLAY WITH NAUTILUS TRADER
Production-grade backtesting and market replay using Nautilus
Much better than building from scratch!
"""

import os
import sys
import json
from datetime import datetime
from typing import Optional, List, Dict
import pandas as pd
import pyarrow.parquet as pq

# Check if we should use Nautilus or a simpler solution
try:
    from nautilus_trader.backtest.engine import BacktestEngine
    from nautilus_trader.model.identifiers import Venue
    from nautilus_trader.model.instruments import Equity
    from nautilus_trader.model.currencies import USD
    USE_NAUTILUS = True
except ImportError:
    USE_NAUTILUS = False
    print("⚠️ Nautilus not installed. Using alternative solution.")


# OPTION 1: Using ib_insync for better IB integration
try:
    import ib_insync
    from ib_insync import IB, Stock, MarketOrder, LimitOrder, util
    USE_IB_INSYNC = True
except ImportError:
    USE_IB_INSYNC = False


def setup_recommended_solution():
    """
    Recommend the best open-source solution for market replay
    """
    
    print("\n" + "="*70)
    print("🎯 RECOMMENDED OPEN-SOURCE SOLUTIONS")
    print("="*70)
    
    print("\n📊 For IB-specific market replay and backtesting:\n")
    
    print("1️⃣ **ib_insync** (RECOMMENDED for IB)")
    print("   pip install ib_insync")
    print("   ✅ Better async IB API")
    print("   ✅ Built-in paper trading support")
    print("   ✅ Event-driven architecture")
    print("   ✅ Works with IB Paper Trading account")
    print("   ✅ Can replay historical data")
    
    print("\n2️⃣ **Nautilus Trader** (Professional grade)")
    print("   pip install nautilus-trader")
    print("   ✅ High-performance C++ core")
    print("   ✅ Professional market simulation")
    print("   ✅ Multiple venue support")
    print("   ✅ Realistic order book simulation")
    print("   ✅ Used by prop trading firms")
    
    print("\n3️⃣ **Backtrader** (Simple and popular)")
    print("   pip install backtrader")
    print("   ✅ Easy to use")
    print("   ✅ IB broker integration")
    print("   ✅ Good documentation")
    print("   ✅ Large community")
    
    print("\n4️⃣ **VectorBT** (Ultra-fast backtesting)")
    print("   pip install vectorbt")
    print("   ✅ Vectorized operations")
    print("   ✅ 1000x faster than loops")
    print("   ✅ Good for parameter optimization")
    
    print("\n5️⃣ **Zipline-reloaded** (Quantopian's engine)")
    print("   pip install zipline-reloaded")
    print("   ✅ Battle-tested by Quantopian")
    print("   ✅ Realistic slippage models")
    print("   ✅ Good for equity strategies")


class IBInsyncMarketReplay:
    """
    Market replay using ib_insync - the BEST solution for IB
    """
    
    def __init__(self, mode='paper'):
        """
        Initialize ib_insync replay
        
        Args:
            mode: 'paper' for IB paper account, 'backtest' for historical
        """
        self.mode = mode
        self.ib = IB()
        
        # Configuration
        self.host = '127.0.0.1'
        self.port = 7497 if mode == 'paper' else 4001  # 7497 for paper TWS
        self.client_id = 1
        
        print(f"✅ Using ib_insync in {mode} mode")
    
    def connect(self):
        """Connect to IB (paper or live)"""
        self.ib.connect(self.host, self.port, clientId=self.client_id)
        print(f"✅ Connected to IB at {self.host}:{self.port}")
    
    def replay_historical_data(self, symbol: str, start_date: str, end_date: str):
        """
        Replay historical data through IB
        This uses REAL IB historical data!
        """
        
        # Create contract
        contract = Stock(symbol, 'SMART', 'USD')
        
        # Get historical data from IB
        bars = self.ib.reqHistoricalData(
            contract,
            endDateTime=end_date,
            durationStr='1 D',
            barSizeSetting='1 min',
            whatToShow='TRADES',
            useRTH=True,
            formatDate=1
        )
        
        print(f"📊 Got {len(bars)} bars of historical data")
        
        # Convert to DataFrame for easy manipulation
        df = util.df(bars)
        
        return df
    
    def simulate_execution(self, df: pd.DataFrame, strategy_func):
        """
        Simulate strategy execution on historical data
        
        Args:
            df: Historical data
            strategy_func: Your strategy function
        """
        
        positions = {}
        trades = []
        
        for index, row in df.iterrows():
            # Call strategy
            signal = strategy_func(row, positions)
            
            if signal:
                # Simulate execution
                if signal['action'] == 'BUY':
                    fill_price = row['close'] * 1.0001  # 1bp slippage
                else:
                    fill_price = row['close'] * 0.9999
                
                trade = {
                    'time': index,
                    'symbol': signal['symbol'],
                    'action': signal['action'],
                    'quantity': signal['quantity'],
                    'price': fill_price
                }
                
                trades.append(trade)
                
                # Update positions
                if signal['symbol'] not in positions:
                    positions[signal['symbol']] = 0
                
                if signal['action'] == 'BUY':
                    positions[signal['symbol']] += signal['quantity']
                else:
                    positions[signal['symbol']] -= signal['quantity']
        
        return trades, positions


class BacktraderIntegration:
    """
    Use Backtrader for market replay - simpler alternative
    """
    
    @staticmethod
    def get_setup_code():
        return """
import backtrader as bt
import backtrader.feeds as btfeeds

class MyStrategy(bt.Strategy):
    def __init__(self):
        self.sma = bt.indicators.SimpleMovingAverage(self.data.close, period=20)
    
    def next(self):
        if self.data.close[0] > self.sma[0]:
            if not self.position:
                self.buy(size=100)
        elif self.position:
            self.sell(size=100)

# Create cerebro
cerebro = bt.Cerebro()

# Add strategy
cerebro.addstrategy(MyStrategy)

# Add data feed (can be from IB)
data = bt.feeds.IBData(
    dataname='SPY',
    fromdate=datetime(2024, 1, 1),
    todate=datetime(2024, 12, 31)
)
cerebro.adddata(data)

# Set broker settings
cerebro.broker.setcash(100000.0)
cerebro.broker.setcommission(commission=0.001)  # 0.1%

# Add analyzers
cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')

# Run
results = cerebro.run()

# Print results
print(f'Sharpe Ratio: {results[0].analyzers.sharpe.get_analysis()}')
print(f'Drawdown: {results[0].analyzers.drawdown.get_analysis()}')
"""


class NautilusTraderIntegration:
    """
    Professional-grade market replay with Nautilus
    """
    
    @staticmethod
    def get_setup_code():
        return """
from nautilus_trader.backtest.engine import BacktestEngine
from nautilus_trader.model.data.tick import QuoteTick
from nautilus_trader.model.identifiers import Venue
from nautilus_trader.model.objects import Price, Quantity
from nautilus_trader.core.datetime import dt_to_unix_nanos

# Configure backtest engine
config = BacktestEngineConfig(
    strategies=[YourStrategy()],
    venues=[
        BacktestVenueConfig(
            name="NYSE",
            oms_type=OmsType.HEDGING,
            account_type=AccountType.MARGIN,
            base_currency=USD,
            starting_balances=[Money(1_000_000, USD)],
        )
    ],
)

# Create engine
engine = BacktestEngine(config)

# Add historical data
engine.add_instrument(instrument)
engine.add_data(data)

# Run backtest
engine.run()

# Get results
engine.trader.generate_order_fills_report()
engine.trader.generate_positions_report()
engine.trader.generate_account_report()
"""


def create_production_ready_replay():
    """
    Create a production-ready market replay system
    """
    
    print("\n" + "="*70)
    print("🚀 PRODUCTION-READY MARKET REPLAY")
    print("="*70)
    
    config = """
# config.yaml
market_replay:
  # Use IB paper account for realistic execution
  broker: ib_paper
  
  # Data source
  data_source: ib_historical  # or kafka, redis, parquet
  
  # Execution model
  execution:
    slippage_model: "square_root"  # or fixed, linear
    commission: 0.001  # $1 per 1000 shares
    market_impact:
      temporary: 0.1
      permanent: 0.05
    
  # Speed
  replay_speed: 10.0  # 10x realtime
  
  # Risk limits
  risk:
    max_position: 10000
    max_order_size: 1000
    max_daily_loss: 10000
    
# Integration with your system
integration:
  redis:
    enabled: true
    channels:
      - market_replay:quotes
      - market_replay:trades
      - market_replay:orders
  
  kafka:
    enabled: true
    topics:
      - market_data
      - executions
      - positions
    
  mongodb:
    enabled: true
    collections:
      - backtest_results
      - execution_analytics
      - slippage_analysis
"""
    
    print("📄 RECOMMENDED CONFIGURATION:")
    print(config)
    
    print("\n🏆 BEST PRACTICE ARCHITECTURE:")
    print("""
    ┌─────────────────┐
    │  Market Data    │ (Kafka/Redis/Files)
    │     Source      │
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │   IB Paper      │ (Real IB paper account)
    │   Account       │ (7497 for TWS, 7496 for Gateway)
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │   ib_insync     │ (Better IB API)
    │   Controller    │
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │   Your Algo     │ (Unchanged!)
    │     Code        │
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │   Backtest      │ (Nautilus/Backtrader)
    │    Engine       │
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │   Analytics     │ (Slippage, PnL, etc)
    │   & Reports     │
    └─────────────────┘
    """)
    
    print("\n✅ ADVANTAGES OF THIS APPROACH:")
    print("1. Use IB's own paper trading - most realistic")
    print("2. ib_insync handles async properly")
    print("3. Professional backtesting engines")
    print("4. Your algo code stays unchanged")
    print("5. Proper slippage and market impact models")
    print("6. Battle-tested by trading firms")
    
    print("\n📝 QUICK START:")
    print("1. Install: pip install ib_insync backtrader")
    print("2. Start IB TWS/Gateway in paper mode")
    print("3. Run your algo against paper account")
    print("4. Use historical data for backtesting")
    
    return True


if __name__ == "__main__":
    # Show recommendations
    setup_recommended_solution()
    
    # Create production setup
    create_production_ready_replay()
    
    print("\n" + "="*70)
    print("💡 RECOMMENDATION")
    print("="*70)
    print("\n🏆 For your needs, I recommend:")
    print("\n1. **ib_insync** for IB integration")
    print("   - Async, clean API")
    print("   - Works with paper account")
    print("   - No protocol implementation needed")
    print("\n2. **IB Paper Account** for execution")
    print("   - Most realistic execution")
    print("   - Real IB matching engine")
    print("   - Actual market data")
    print("\n3. **Backtrader or Nautilus** for backtesting")
    print("   - Professional grade")
    print("   - Realistic slippage")
    print("   - Fast execution")
    print("\nThis gives you the best of both worlds:")
    print("• Real IB execution in paper mode")
    print("• Professional backtesting")
    print("• No need to simulate IB protocol")
    print("• Your existing code works unchanged!")