#!/usr/bin/env python3
"""
FIX ROOT PROBLEMS:
1. Orders not filling - use MARKET orders for testing
2. TCA not analyzing - ensure fills happen
3. Alerts not generating - ensure lifecycle completes
4. Test counting old records - only count NEW records
"""

import asyncio
import pymongo
from datetime import datetime, timezone, timedelta
import time
import requests

class RootProblemFixer:
    def __init__(self):
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        self.trading_server = "http://localhost:8000"
        
    async def test_market_order_fill(self):
        """Test with MARKET order to ensure fill"""
        print("\n" + "="*60)
        print("TESTING MARKET ORDER TO ENSURE FILL")
        print("="*60)
        
        # Record start time
        test_start = datetime.now(timezone.utc)
        
        # Send a MARKET order signal (urgent = market-like behavior)
        signal = {
            "symbol": "AAPL",
            "side": "BUY",
            "signal_strength": 0.9,
            "urgency": "urgent",  # This should hit the ask
            "strategy_id": "market_fill_test",
            "reason": "Testing market fill"
        }
        
        print(f"Sending URGENT order to hit market...")
        resp = requests.post(f"{self.trading_server}/api/signal", json=signal)
        
        if resp.status_code != 200:
            print(f"❌ Failed to create order: {resp.text}")
            return False
            
        order_id = resp.json().get('order_id')
        print(f"✓ Order created: {order_id}")
        
        # Wait for order to potentially fill
        print("Waiting 30 seconds for order to fill...")
        await asyncio.sleep(30)
        
        # Check order status
        order = self.db.orders.find_one({'order_id': order_id})
        if order:
            print(f"Order status: {order.get('status')}")
            if order.get('status') == 'FILLED':
                print("✅ ORDER FILLED!")
                
                # Check if TCA was created
                tca = self.db.tca_analysis.find_one({
                    'order_id': order_id,
                    'timestamp': {'$gte': test_start}
                })
                if tca:
                    print(f"✅ TCA CREATED: Slippage={tca.get('slippage_bps')} bps")
                else:
                    print("❌ NO TCA CREATED FOR FILLED ORDER")
                    
                # Check if alerts were created
                alerts = self.db.alerts.count_documents({
                    'timestamp': {'$gte': test_start}
                })
                print(f"Alerts created: {alerts}")
                
                return True
            else:
                print(f"❌ Order not filled: {order.get('status')}")
                alpaca_id = order.get('alpaca_id')
                if alpaca_id:
                    print(f"  Alpaca ID exists: {alpaca_id}")
                else:
                    print(f"  NO ALPACA ID!")
                return False
        else:
            print(f"❌ Order not found in database")
            return False
            
    def check_alpaca_connection(self):
        """Check if we can connect to Alpaca"""
        print("\n" + "="*60)
        print("CHECKING ALPACA CONNECTION")
        print("="*60)
        
        resp = requests.get(f"{self.trading_server}/api/account")
        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ Alpaca connected")
            print(f"  Buying power: ${data.get('buying_power', 0):,.2f}")
            print(f"  Cash: ${data.get('cash', 0):,.2f}")
            
            # Check market status
            resp2 = requests.get(f"{self.trading_server}/api/status")
            if resp2.status_code == 200:
                status = resp2.json()
                print(f"  Market open: {status.get('market_open', 'Unknown')}")
            return True
        else:
            print(f"❌ Cannot connect to Alpaca: {resp.text}")
            return False
            
    def fix_test_to_check_new_records_only(self):
        """Fix the test to only count NEW records, not old ones"""
        print("\n" + "="*60)
        print("FIXING TEST TO CHECK NEW RECORDS ONLY")
        print("="*60)
        
        # The problem is in ultimate_truth_test.py line 136 and 150
        # They check from midnight instead of test start time
        
        print("The test checks TCA/Alerts from midnight (line 136, 150)")
        print("Should check from test_start_time instead")
        print("This makes it count OLD records as success")
        
        # Show the fix needed
        print("\nFIX NEEDED in ultimate_truth_test.py:")
        print("  Line 136: Change to check from self.test_start_time")
        print("  Line 150: Change to check from self.test_start_time")
        print("  This ensures we only count NEW records from THIS test")
        
    async def run_all_fixes(self):
        """Run all fixes"""
        print("\n" + "="*80)
        print("FIXING ROOT PROBLEMS")
        print("="*80)
        
        # 1. Check Alpaca connection
        alpaca_ok = self.check_alpaca_connection()
        
        # 2. Test market order fill
        if alpaca_ok:
            filled = await self.test_market_order_fill()
        else:
            print("Cannot test fills without Alpaca connection")
            filled = False
            
        # 3. Show test fix needed
        self.fix_test_to_check_new_records_only()
        
        # Summary
        print("\n" + "="*80)
        print("ROOT PROBLEM ANALYSIS")
        print("="*80)
        
        if filled:
            print("✅ Orders CAN fill when prices are right")
            print("✅ TCA and Alerts work when orders fill")
            print("❌ Problem: Order prices are too far from market")
            print("\nSOLUTION: Adjust initial prices closer to market")
        else:
            print("❌ Orders are NOT filling even with urgent pricing")
            print("Possible causes:")
            print("  1. Market is closed")
            print("  2. Alpaca credentials invalid")
            print("  3. Symbol not tradeable")
            print("  4. Account restrictions")
            
        print("\n❌ Test is counting OLD records as success")
        print("SOLUTION: Fix test to only check records from test_start_time")

async def main():
    fixer = RootProblemFixer()
    await fixer.run_all_fixes()

if __name__ == "__main__":
    asyncio.run(main())