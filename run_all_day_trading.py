#!/usr/bin/env python3
"""
ALL DAY TRADING SCRIPT
Executes trades throughout the day with mixed liquid/illiquid stocks
Rotates through all algorithms and generates end-of-day reports
"""

import subprocess
import time
import random
import os
import signal
import sys
from datetime import datetime, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv
import json

load_dotenv()

# Python path from venv
PYTHON = '/Users/toshan/PycharmProjects/Orion/venv/bin/python'

# Trading configuration
LIQUID_STOCKS = ['SPY', 'QQQ', 'AAPL', 'NVDA', 'TSLA']
ILLIQUID_STOCKS = ['ARCC', 'STAG', 'PSEC', 'MAIN', 'GAIN']
ALL_STOCKS = LIQUID_STOCKS + ILLIQUID_STOCKS

ALGORITHMS = [
    'IB_MARKETABLE_LIMIT',
    'IB_PEGGED',
    'IB_ADAPTIVE',
    'IB_SMART',
    'IB_PREMARKET'
]

# Trading parameters
MIN_TRADE_INTERVAL = 300  # 5 minutes
MAX_TRADE_INTERVAL = 600  # 10 minutes
DEFAULT_QUANTITY = 10
ILLIQUID_QUANTITY = 5

# MongoDB connection
mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
client = MongoClient(mongo_conn)
db = client['orion']

# Track positions locally
positions = {}
trade_count = 0
start_time = datetime.now()

def signal_handler(sig, frame):
    """Handle shutdown gracefully"""
    print("\n🛑 Shutting down trading engine...")
    generate_final_report()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def check_kill_switch():
    """Check if kill switch is activated"""
    return os.path.exists('/tmp/orion_kill_switch')

def get_market_hours():
    """Determine current market session"""
    now = datetime.now()
    hour = now.hour
    
    if hour < 9 or (hour == 9 and now.minute < 30):
        return 'PREMARKET'
    elif hour < 16:
        return 'REGULAR'
    elif hour < 20:
        return 'AFTERHOURS'
    else:
        return 'CLOSED'

def select_stock_and_side():
    """Select a stock and determine buy/sell based on positions"""
    market_session = get_market_hours()
    
    # In pre/after market, focus on liquid stocks
    if market_session in ['PREMARKET', 'AFTERHOURS']:
        stock_pool = LIQUID_STOCKS
    else:
        # During regular hours, mix liquid and illiquid
        stock_pool = ALL_STOCKS if random.random() > 0.3 else LIQUID_STOCKS
    
    stock = random.choice(stock_pool)
    
    # Determine side based on current position
    current_pos = positions.get(stock, 0)
    if current_pos >= 100:  # Max position
        side = 'sell'
    elif current_pos <= -100:  # Max short
        side = 'buy'
    else:
        # Random with bias toward flattening
        if current_pos > 50:
            side = 'sell' if random.random() > 0.3 else 'buy'
        elif current_pos < -50:
            side = 'buy' if random.random() > 0.3 else 'sell'
        else:
            side = random.choice(['buy', 'sell'])
    
    return stock, side

def select_algorithm(market_session, stock):
    """Select appropriate algorithm based on market conditions"""
    if market_session == 'PREMARKET':
        # Use marketable limit for pre-market
        return 'IB_MARKETABLE_LIMIT'
    elif market_session == 'AFTERHOURS':
        # Use pegged for after-hours
        return 'IB_PEGGED'
    else:
        # Regular hours - rotate through all
        if stock in ILLIQUID_STOCKS:
            # Prefer certain algos for illiquid
            weights = [0.4, 0.2, 0.3, 0.1, 0.0]  # Favor MARKETABLE_LIMIT and ADAPTIVE
        else:
            # Equal weights for liquid
            weights = [0.2, 0.2, 0.2, 0.2, 0.2]
        
        return random.choices(ALGORITHMS, weights=weights)[0]

def execute_trade(symbol, side, quantity, algo):
    """Execute a single trade using the Oracle CLI"""
    cmd = [
        PYTHON, 'oracle/intelligent_oracle_cli.py', 'trade',
        '--symbol', symbol,
        '--side', side,
        '--quantity', str(quantity),
        '--algo', algo
    ]
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            cwd='/Users/toshan/PycharmProjects/Orion'
        )
        
        if result.returncode == 0:
            # Update local position tracking
            qty_change = quantity if side == 'buy' else -quantity
            positions[symbol] = positions.get(symbol, 0) + qty_change
            return True
        else:
            print(f"⚠️  Trade failed: {result.stderr[:200]}")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"⏱️ Trade timeout for {symbol}")
        return False
    except Exception as e:
        print(f"❌ Error executing trade: {e}")
        return False

def generate_interim_report():
    """Generate a quick status report"""
    runtime = datetime.now() - start_time
    hours_run = runtime.total_seconds() / 3600
    
    print("\n" + "="*60)
    print(f"📊 INTERIM STATUS - {datetime.now().strftime('%H:%M:%S')}")
    print("="*60)
    print(f"Trades Executed: {trade_count}")
    print(f"Runtime: {hours_run:.1f} hours")
    print(f"Trades/Hour: {trade_count/hours_run:.1f}" if hours_run > 0 else "N/A")
    print("\nCurrent Positions:")
    for symbol, qty in positions.items():
        if qty != 0:
            print(f"  {symbol}: {qty:+d}")
    print("="*60)

def generate_final_report():
    """Generate end-of-day report"""
    print("\n" + "="*80)
    print("📊 FINAL TRADING REPORT")
    print("="*80)
    
    runtime = datetime.now() - start_time
    print(f"Trading Duration: {runtime}")
    print(f"Total Trades Attempted: {trade_count}")
    
    # Generate detailed report
    subprocess.run([
        PYTHON, 'oracle/intelligent_oracle_cli.py', 'report'
    ])
    
    # Save report to MongoDB
    report_data = {
        'date': datetime.now().isoformat(),
        'trades_executed': trade_count,
        'runtime_hours': runtime.total_seconds() / 3600,
        'final_positions': positions,
        'algorithms_used': ALGORITHMS,
        'stocks_traded': list(set(positions.keys()))
    }
    
    db.daily_reports.insert_one(report_data)
    print(f"📁 Report saved to MongoDB: daily_reports collection")

def main():
    """Main trading loop"""
    global trade_count
    
    print("="*80)
    print("🚀 ORION ALL-DAY TRADING ENGINE STARTED")
    print("="*80)
    print(f"Start Time: {datetime.now()}")
    print(f"Liquid Stocks: {', '.join(LIQUID_STOCKS)}")
    print(f"Illiquid Stocks: {', '.join(ILLIQUID_STOCKS)}")
    print(f"Algorithms: {', '.join(ALGORITHMS)}")
    print("="*80)
    
    last_report_time = datetime.now()
    
    while True:
        # Check kill switch
        if check_kill_switch():
            print("🛑 Kill switch activated! Stopping trading...")
            break
        
        # Check market hours
        market_session = get_market_hours()
        if market_session == 'CLOSED':
            print("🌙 Market closed. Waiting...")
            time.sleep(1800)  # Wait 30 minutes
            continue
        
        # Select trade parameters
        stock, side = select_stock_and_side()
        algo = select_algorithm(market_session, stock)
        quantity = ILLIQUID_QUANTITY if stock in ILLIQUID_STOCKS else DEFAULT_QUANTITY
        
        # Execute trade
        print(f"\n📊 Trade #{trade_count + 1}: {side.upper()} {quantity} {stock} using {algo}")
        print(f"   Market: {market_session}, Time: {datetime.now().strftime('%H:%M:%S')}")
        
        if execute_trade(stock, side, quantity, algo):
            trade_count += 1
            print(f"   ✅ Trade executed successfully")
        else:
            print(f"   ⚠️  Trade failed or skipped")
        
        # Generate interim report every hour
        if datetime.now() - last_report_time > timedelta(hours=1):
            generate_interim_report()
            last_report_time = datetime.now()
        
        # Wait before next trade
        wait_time = random.randint(MIN_TRADE_INTERVAL, MAX_TRADE_INTERVAL)
        print(f"   ⏳ Waiting {wait_time//60} minutes until next trade...")
        time.sleep(wait_time)
    
    # Generate final report
    generate_final_report()

if __name__ == "__main__":
    main()