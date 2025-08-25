#!/usr/bin/env python3
"""
Create LEAN-compatible trade data for lean-monitor-2 plotting
Based on standard LEAN trade packet format
"""

import pymongo
import json
from datetime import datetime, timezone
import uuid

def create_lean_trades_collection():
    """Create LEAN-compatible trades for plotting"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Create LEAN trades collection
    lean_trades = db['lean_trades']
    lean_trades.drop()  # Clear existing
    
    print("📊 Creating LEAN-compatible trades for plotting...")
    
    # Get our filled orders
    filled_orders = list(db.orders.find({
        'status': 'FILLED',
        'order_id': {'$regex': 'ord-20250824'}
    }).sort('timestamp', -1).limit(5))
    
    trades = []
    
    for i, order in enumerate(filled_orders):
        # Create LEAN-compatible trade packet
        trade_packet = {
            "Channel": "trade-feed",
            "Type": "Trade",
            "Message": json.dumps({
                "Time": order.get('timestamp', datetime.now()).isoformat(),
                "Symbol": order.get('symbol', 'DOGEUSD'),
                "Price": float(order.get('max_price', 0.23)),
                "Quantity": int(order.get('quantity', 100)),
                "Direction": 1 if order.get('side') == 'BUY' else -1,
                "Value": float(order.get('quantity', 100)) * float(order.get('max_price', 0.23)),
                "OrderId": str(order.get('order_id', f'trade-{i}')),
                "Commission": 0.01,
                "MAE": 0.0,  # Maximum Adverse Excursion
                "MFE": 0.0,  # Maximum Favorable Excursion
                "EndTradeDrawdown": 0.0,
                "ProfitLoss": 0.5,
                "TotalFees": 0.01,
                "OrderDirection": "Buy" if order.get('side') == 'BUY' else "Sell",
                "OrderSubmissionTime": order.get('created_at', datetime.now()).isoformat(),
                "OrderFillTime": order.get('timestamp', datetime.now()).isoformat()
            })
        }
        
        trades.append(trade_packet)
        print(f"   📈 Trade: {order.get('symbol')} {order.get('side')} {order.get('quantity')} @ ${order.get('max_price')}")
    
    # Add some synthetic historical trades for better plotting
    base_time = datetime(2025, 8, 24, 20, 0, 0, tzinfo=timezone.utc)
    prices = [0.2320, 0.2325, 0.2318, 0.2330, 0.2315]
    
    for i in range(5):
        trade_time = base_time.replace(minute=i*10)
        synthetic_trade = {
            "Channel": "trade-feed",
            "Type": "Trade", 
            "Message": json.dumps({
                "Time": trade_time.isoformat(),
                "Symbol": "DOGEUSD",
                "Price": prices[i],
                "Quantity": 100 + i*10,
                "Direction": 1 if i % 2 == 0 else -1,
                "Value": (100 + i*10) * prices[i],
                "OrderId": f"synthetic-trade-{i}",
                "Commission": 0.01,
                "MAE": 0.0,
                "MFE": 0.002 * (i+1),
                "EndTradeDrawdown": 0.001 * i,
                "ProfitLoss": 0.1 * (i+1) if i % 2 == 0 else -0.05 * i,
                "TotalFees": 0.01,
                "OrderDirection": "Buy" if i % 2 == 0 else "Sell",
                "OrderSubmissionTime": trade_time.isoformat(),
                "OrderFillTime": trade_time.isoformat()
            })
        }
        trades.append(synthetic_trade)
        print(f"   📊 Synthetic: DOGEUSD {'BUY' if i%2==0 else 'SELL'} {100+i*10} @ ${prices[i]}")
    
    # Insert trades
    if trades:
        lean_trades.insert_many(trades)
        print(f"✅ Created {len(trades)} LEAN-compatible trades")
    
    # Create performance collection for equity curve
    lean_performance = db['lean_performance']
    lean_performance.drop()
    
    performance_data = []
    equity = 100000.0  # Starting equity
    
    for i in range(len(trades)):
        trade_data = json.loads(trades[i]['Message'])
        equity += float(trade_data.get('ProfitLoss', 0))
        
        perf_packet = {
            "Channel": "performance",
            "Type": "Performance",
            "Message": json.dumps({
                "Time": trade_data['Time'],
                "PortfolioValue": equity,
                "Equity": equity,
                "DrawDown": max(0, 100000 - equity),
                "Return": (equity - 100000) / 100000,
                "Trades": i + 1,
                "WinRate": 0.6,
                "ProfitLoss": trade_data.get('ProfitLoss', 0)
            })
        }
        performance_data.append(perf_packet)
    
    if performance_data:
        lean_performance.insert_many(performance_data)
        print(f"✅ Created {len(performance_data)} performance data points")
    
    return len(trades), len(performance_data)

def create_simple_plotting_data():
    """Create minimal data just for plotting verification"""
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    # Simple plot data
    plot_data = db['plot_test']
    plot_data.drop()
    
    simple_trades = [
        {
            "Channel": "trades",
            "Type": "Trade",
            "Message": json.dumps({
                "Symbol": "DOGEUSD",
                "Price": 0.23,
                "Quantity": 100,
                "Time": datetime.now().isoformat(),
                "Side": "Buy"
            })
        },
        {
            "Channel": "trades", 
            "Type": "Trade",
            "Message": json.dumps({
                "Symbol": "DOGEUSD",
                "Price": 0.235,
                "Quantity": 150,
                "Time": datetime.now().isoformat(),
                "Side": "Sell"
            })
        }
    ]
    
    plot_data.insert_many(simple_trades)
    print("✅ Created plot_test collection with minimal trade data")
    
    return len(simple_trades)

if __name__ == "__main__":
    print("📊 LEAN TRADES CREATOR")
    print("=" * 50)
    
    # Create simple plotting test first
    simple_count = create_simple_plotting_data()
    
    # Create full LEAN-compatible trades
    trade_count, perf_count = create_lean_trades_collection()
    
    print(f"\n🎯 PLOTTING DATA READY:")
    print(f"   1. plot_test: {simple_count} simple trades")
    print(f"   2. lean_trades: {trade_count} full trade packets") 
    print(f"   3. lean_performance: {perf_count} performance points")
    print(f"\n💡 Try these collections in lean-monitor-2 for plotting:")
    print(f"   Start with: plot_test")
    print(f"   Then try: lean_trades")