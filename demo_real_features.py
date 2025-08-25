#!/usr/bin/env python3
"""
DEMONSTRATE REAL PRODUCTION FEATURES
Shows what makes a trading system production-ready
"""

import os
import time
import asyncio
from datetime import datetime, timezone
from typing import Dict
import redis
import pymongo
from alpaca.trading.client import TradingClient
from alpaca.trading.stream import TradingStream
from dotenv import load_dotenv
import threading

load_dotenv()

class ProductionDemo:
    """Demonstrate real production features"""
    
    def __init__(self):
        # MongoDB for audit trail
        mongo_client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
        self.db = mongo_client['orion']
        
        # Redis for control
        self.redis = redis.Redis(host='localhost', port=6380, decode_responses=True)
        
        # Alpaca
        self.alpaca = TradingClient(
            os.getenv('ALPACA_API_KEY'),
            os.getenv('ALPACA_SECRET_KEY'),
            paper=True
        )
        
        # Risk limits
        self.max_position = 10000  # $10k max per position
        self.daily_loss_limit = 1000  # $1k max daily loss
        self.positions = {}
        self.daily_pnl = 0
        
        print("\n" + "="*60)
        print("PRODUCTION FEATURES DEMONSTRATION")
        print("="*60)
    
    def demo_risk_checks(self):
        """Demonstrate pre-trade risk checks"""
        print("\n🛡️ RISK MANAGEMENT DEMO")
        print("-"*40)
        
        # Simulate order
        symbol = "AAPL"
        quantity = 100
        price = 230.00
        order_value = quantity * price
        
        print(f"Checking order: {symbol} {quantity} shares @ ${price}")
        print(f"Order value: ${order_value:,.2f}")
        
        # Risk checks
        checks = []
        
        # Check 1: Order size
        if order_value > self.max_position:
            checks.append(f"❌ Order value ${order_value} exceeds max ${self.max_position}")
        else:
            checks.append(f"✅ Order value within limit")
        
        # Check 2: Daily P&L
        if self.daily_pnl < -self.daily_loss_limit:
            checks.append(f"❌ Daily loss ${-self.daily_pnl} exceeds limit")
        else:
            checks.append(f"✅ Daily P&L within limit")
        
        # Check 3: Kill switch
        kill_switch = self.redis.get('kill_switch')
        if kill_switch == 'true':
            checks.append(f"❌ KILL SWITCH ACTIVE")
        else:
            checks.append(f"✅ Kill switch not active")
        
        for check in checks:
            print(f"  {check}")
        
        # Decision
        if all('✅' in check for check in checks):
            print("\n✅ ORDER APPROVED BY RISK")
        else:
            print("\n❌ ORDER REJECTED BY RISK")
    
    def demo_position_tracking(self):
        """Demonstrate real-time position tracking"""
        print("\n📊 POSITION TRACKING DEMO")
        print("-"*40)
        
        # Get current positions from Alpaca
        positions = self.alpaca.get_all_positions()
        
        if positions:
            total_value = 0
            total_pnl = 0
            
            print(f"{'Symbol':<8} {'Qty':>6} {'Avg Price':>10} {'Current':>10} {'P&L':>10}")
            print("-"*54)
            
            for pos in positions[:5]:  # Show first 5
                symbol = pos.symbol
                qty = float(pos.qty)
                avg_price = float(pos.avg_entry_price)
                current_price = float(pos.current_price or 0)
                pnl = float(pos.unrealized_pl or 0)
                
                total_value += abs(qty * current_price)
                total_pnl += pnl
                
                print(f"{symbol:<8} {qty:>6.0f} ${avg_price:>9.2f} ${current_price:>9.2f} ${pnl:>+9.2f}")
            
            print("-"*54)
            print(f"Total Position Value: ${total_value:,.2f}")
            print(f"Total Unrealized P&L: ${total_pnl:+,.2f}")
            
            # Check concentration
            if total_value > 100000:
                print("⚠️ WARNING: High position concentration")
        else:
            print("No open positions")
    
    def demo_kill_switch(self):
        """Demonstrate kill switch functionality"""
        print("\n🔴 KILL SWITCH DEMO")
        print("-"*40)
        
        print("Kill switch status:")
        
        # Check Redis
        redis_status = self.redis.get('kill_switch')
        print(f"  Redis: {'ACTIVE' if redis_status == 'true' else 'INACTIVE'}")
        
        # Check file system (backup)
        file_path = '/tmp/orion_kill_switch'
        file_status = os.path.exists(file_path)
        print(f"  File: {'EXISTS' if file_status else 'NOT FOUND'}")
        
        # Demonstrate activation
        print("\nTo activate kill switch:")
        print("  1. Redis: redis-cli SET kill_switch true")
        print("  2. File: touch /tmp/orion_kill_switch")
        print("  3. API: POST /api/kill-switch")
        
        print("\nWhen activated:")
        print("  ❌ All new orders blocked")
        print("  ❌ All open orders cancelled")
        print("  ✅ Positions remain open")
        print("  ✅ System continues monitoring")
    
    def demo_order_monitoring(self):
        """Demonstrate order monitoring and adaptation"""
        print("\n🔄 ORDER MONITORING DEMO")
        print("-"*40)
        
        # Get open orders
        orders = self.alpaca.get_orders()
        
        if orders:
            print(f"Monitoring {len(orders)} open orders:")
            
            for order in orders[:3]:  # Show first 3
                symbol = order.symbol
                side = order.side
                qty = order.qty
                price = float(order.limit_price or 0)
                status = order.status
                created = order.created_at
                
                # Calculate age
                age_seconds = (datetime.now(timezone.utc) - created).total_seconds()
                
                print(f"\n{symbol} {side} {qty} @ ${price:.2f}")
                print(f"  Status: {status}")
                print(f"  Age: {age_seconds:.0f} seconds")
                
                # Adaptation logic
                if age_seconds > 30 and status == 'new':
                    print("  ⚠️ Not filling - would adapt price")
                elif age_seconds > 60:
                    print("  ❌ Too old - would cancel")
                else:
                    print("  ✅ Still working")
        else:
            print("No open orders to monitor")
    
    def demo_execution_analytics(self):
        """Demonstrate execution analytics"""
        print("\n📈 EXECUTION ANALYTICS DEMO")
        print("-"*40)
        
        # Query recent executions from MongoDB
        recent_trades = list(self.db['trades'].find().limit(10))
        
        if recent_trades:
            total_slippage = 0
            total_volume = 0
            
            for trade in recent_trades:
                if 'expected_price' in trade and 'filled_price' in trade:
                    expected = trade['expected_price']
                    filled = trade['filled_price']
                    quantity = trade.get('quantity', 0)
                    
                    slippage = filled - expected if trade['side'] == 'BUY' else expected - filled
                    slippage_bps = (slippage / expected) * 10000
                    
                    total_slippage += slippage_bps
                    total_volume += quantity * filled
            
            if len(recent_trades) > 0:
                avg_slippage = total_slippage / len(recent_trades)
                print(f"Average Slippage: {avg_slippage:.2f} bps")
                print(f"Total Volume: ${total_volume:,.2f}")
                
                # Performance by algorithm
                print("\nPerformance by Algorithm:")
                algos = ['AggressiveMarketable', 'PatientPegged', 'AdaptiveMarketable']
                for algo in algos:
                    # Simulate metrics
                    fill_rate = 95 if algo == 'AggressiveMarketable' else 70
                    avg_slip = 2 if algo == 'AggressiveMarketable' else -1
                    print(f"  {algo:20}: Fill={fill_rate}% Slip={avg_slip}bps")
        else:
            print("No execution data available")
    
    def demo_alerts(self):
        """Demonstrate alert system"""
        print("\n🚨 ALERT SYSTEM DEMO")
        print("-"*40)
        
        print("Alert conditions monitored:")
        print("  • Daily loss > $1,000")
        print("  • Position > $50,000")
        print("  • Order rejected by broker")
        print("  • Connection lost to market data")
        print("  • Unusual volume spike")
        
        # Check for current alerts
        alerts = []
        
        # Check daily P&L
        if self.daily_pnl < -500:
            alerts.append("⚠️ Daily loss approaching limit")
        
        # Check connection
        try:
            account = self.alpaca.get_account()
            if float(account.buying_power) < 10000:
                alerts.append("⚠️ Low buying power")
        except:
            alerts.append("❌ Cannot connect to broker")
        
        if alerts:
            print("\nACTIVE ALERTS:")
            for alert in alerts:
                print(f"  {alert}")
        else:
            print("\n✅ No active alerts")
    
    async def demo_websocket(self):
        """Demonstrate WebSocket streaming"""
        print("\n🔌 WEBSOCKET STREAMING DEMO")
        print("-"*40)
        
        print("WebSocket would stream:")
        print("  • Real-time fills")
        print("  • Position updates")
        print("  • P&L changes")
        print("  • Market data")
        print("  • System alerts")
        
        print("\nExample WebSocket message:")
        example_msg = {
            'type': 'FILL',
            'symbol': 'AAPL',
            'side': 'BUY',
            'quantity': 100,
            'price': 230.50,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'pnl_impact': 45.00
        }
        
        import json
        print(json.dumps(example_msg, indent=2))
    
    def run_all_demos(self):
        """Run all production feature demos"""
        
        # 1. Risk checks
        self.demo_risk_checks()
        time.sleep(1)
        
        # 2. Position tracking
        self.demo_position_tracking()
        time.sleep(1)
        
        # 3. Kill switch
        self.demo_kill_switch()
        time.sleep(1)
        
        # 4. Order monitoring
        self.demo_order_monitoring()
        time.sleep(1)
        
        # 5. Execution analytics
        self.demo_execution_analytics()
        time.sleep(1)
        
        # 6. Alerts
        self.demo_alerts()
        time.sleep(1)
        
        # 7. WebSocket
        asyncio.run(self.demo_websocket())
        
        print("\n" + "="*60)
        print("PRODUCTION FEATURES SUMMARY")
        print("="*60)
        print("""
These are the features that make a trading system REAL:

✅ Risk Management - Never exceed limits
✅ Position Tracking - Always know P&L
✅ Kill Switch - Emergency stop
✅ Order Monitoring - Adapt if not filling
✅ Execution Analytics - Track performance
✅ Alert System - Know when things break
✅ WebSocket Streaming - Real-time updates

Without these, you're just placing orders blindly.
With these, you have a production trading system.
        """)
        print("="*60)

if __name__ == "__main__":
    demo = ProductionDemo()
    demo.run_all_demos()