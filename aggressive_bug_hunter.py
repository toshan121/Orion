#!/usr/bin/env python3
"""
AGGRESSIVE BUG HUNTER 🐛🔫
Find ALL the fake implementations, edge case failures, and hidden bugs!
No mercy - expose everything that's broken!
"""

import asyncio
import sys
import traceback
import time
import json
from datetime import datetime
sys.path.append('.')

# Import everything to test
from complete_trading_server import CompleteTradingServer, SignalRequest
from lean_algorithm_executor import LeanAlgorithmExecutor, ExecutionUrgency

class AggressiveBugHunter:
    """Ruthless bug finder - exposes fake implementations and edge cases"""
    
    def __init__(self):
        self.bugs_found = []
        self.fake_implementations = []
        self.edge_case_failures = []
        self.performance_issues = []
        
    def log_bug(self, category, description, severity="HIGH"):
        """Log discovered bugs"""
        bug = {
            'timestamp': datetime.now().isoformat(),
            'category': category,
            'description': description,
            'severity': severity
        }
        self.bugs_found.append(bug)
        print(f"🚨 {severity} BUG: {description}")
    
    async def test_lean_fake_vs_real(self):
        """EXPOSE: Is LEAN actually working or just simulation?"""
        print("\n🔍 TESTING: LEAN Fake vs Real Implementation")
        print("=" * 60)
        
        # Test 1: Check if .NET runtime is actually available
        try:
            import clr
            print("✅ Python.NET imported successfully")
            
            # Try to actually load .NET assemblies
            clr.AddReference("System")
            from System import DateTime
            print("✅ .NET System assembly loaded")
            
            # Try to load QuantConnect assemblies
            try:
                clr.AddReference("QuantConnect.Common")
                clr.AddReference("QuantConnect.Algorithm")
                from QuantConnect import QCAlgorithm
                print("✅ QuantConnect assemblies loaded - REAL LEAN available!")
                return True
            except Exception as e:
                self.log_bug("LEAN_FAKE", f"QuantConnect assemblies not available: {e}")
                return False
                
        except Exception as e:
            self.log_bug("LEAN_FAKE", f"Python.NET not working: {e}", "CRITICAL")
            return False
    
    async def test_lean_executor_deception(self):
        """EXPOSE: LEAN executor claiming real execution but doing simulation"""
        print("\n🎭 TESTING: LEAN Executor Deception")
        print("=" * 50)
        
        executor = LeanAlgorithmExecutor()
        await executor.initialize()
        
        # Test if it claims to be real but is actually fake
        result = await executor.execute_order(
            {'symbol': 'DOGEUSD', 'side': 'BUY', 'quantity': 100},
            ExecutionUrgency.URGENT
        )
        
        if result.get('status') == 'SIMULATED':
            print("✅ Honest about simulation mode")
        elif result.get('status') == 'EXECUTED':
            if result.get('simulation_mode', False):
                self.log_bug("LEAN_DECEPTION", "Claims 'EXECUTED' but is simulation mode!")
            else:
                # Test if execution prices are too perfect (sign of fake execution)
                price = result.get('execution_price', 0)
                if price > 0:
                    # Real executions have some randomness, fake ones might be too clean
                    decimals = len(str(price).split('.')[-1])
                    if decimals > 6:
                        self.log_bug("LEAN_SUSPICIOUS", f"Execution price has {decimals} decimals - too precise for real execution")
        
        return result
    
    async def test_redis_fake_data(self):
        """EXPOSE: Is Redis data real or generated fake data?"""
        print("\n📡 TESTING: Redis Data Authenticity")
        print("=" * 45)
        
        executor = LeanAlgorithmExecutor()
        await executor.initialize()
        
        # Get multiple quotes quickly
        quotes = []
        for i in range(5):
            quote = await executor.data_feed.get_latest_quote('DOGEUSD')
            if quote:
                quotes.append({
                    'time': time.time(),
                    'bid': quote.bid,
                    'ask': quote.ask,
                    'spread': quote.ask - quote.bid
                })
            await asyncio.sleep(0.1)
        
        if len(quotes) < 2:
            self.log_bug("REDIS_FAKE", "No Redis data available - system is fake!")
            return False
        
        # Test for fake data patterns
        # Real market data changes over time
        price_changes = [abs(quotes[i]['bid'] - quotes[i-1]['bid']) for i in range(1, len(quotes))]
        if all(change == 0 for change in price_changes):
            self.log_bug("REDIS_SUSPICIOUS", "Redis prices never change - might be static fake data")
        
        # Test for unrealistic spreads
        avg_spread = sum(q['spread'] for q in quotes) / len(quotes)
        spread_bps = (avg_spread / quotes[0]['bid']) * 10000
        
        if spread_bps > 1000:  # >100bps is suspicious for major crypto
            self.log_bug("REDIS_SUSPICIOUS", f"Spread {spread_bps:.1f}bps too wide - fake data?")
        elif spread_bps < 1:   # <1bp is too tight for real retail data
            self.log_bug("REDIS_SUSPICIOUS", f"Spread {spread_bps:.1f}bps too tight - fake professional data?")
        
        print(f"📊 Redis Analysis: {len(quotes)} quotes, avg spread {spread_bps:.1f}bps")
        return True
    
    async def test_order_execution_fake(self):
        """EXPOSE: Are orders actually going to Alpaca or fake execution?"""
        print("\n💸 TESTING: Order Execution Reality Check")  
        print("=" * 50)
        
        server = CompleteTradingServer()
        await server.initialize_lean_integration()
        
        # Create a very specific order to track
        test_signal = SignalRequest(
            symbol='DOGEUSD',
            side='BUY', 
            signal_strength=0.95,
            urgency='urgent',
            strategy_id='bug_hunter_test_12345'
        )
        
        start_time = time.time()
        result = await server.process_signal(test_signal)
        execution_time = time.time() - start_time
        
        print(f"⏱️  Execution time: {execution_time:.3f}s")
        
        # Red flags for fake execution:
        if execution_time < 0.1:
            self.log_bug("EXECUTION_FAKE", f"Execution too fast ({execution_time:.3f}s) - likely fake")
        
        if 'alpaca_id' in result:
            alpaca_id = result['alpaca_id']
            print(f"📋 Alpaca ID: {alpaca_id}")
            
            # Test if Alpaca ID looks real
            if len(alpaca_id) < 30 or '-' not in alpaca_id:
                self.log_bug("EXECUTION_FAKE", f"Alpaca ID '{alpaca_id}' doesn't look like real UUID")
            
            # Wait a bit then check if order actually exists in Alpaca
            await asyncio.sleep(2)
            try:
                # Try to get order from Alpaca
                order_status = server.alpaca.get_order_by_id(alpaca_id)
                print(f"✅ Order verified in Alpaca: {order_status.status}")
            except Exception as e:
                self.log_bug("EXECUTION_FAKE", f"Order {alpaca_id} not found in Alpaca: {e}", "CRITICAL")
        else:
            self.log_bug("EXECUTION_FAKE", "No alpaca_id returned - order never submitted!")
        
        return result
    
    async def test_edge_case_failures(self):
        """EXPOSE: Edge cases that break the system"""
        print("\n💥 TESTING: Edge Case Stress Tests")
        print("=" * 45)
        
        server = CompleteTradingServer()
        await server.initialize_lean_integration()
        
        edge_cases = [
            # Invalid symbols
            {'symbol': 'FAKECOIN', 'side': 'BUY', 'urgency': 'urgent', 'strength': 0.9},
            {'symbol': '', 'side': 'BUY', 'urgency': 'urgent', 'strength': 0.9},
            {'symbol': 'BTC', 'side': 'BUY', 'urgency': 'urgent', 'strength': 0.9},  # Wrong format
            
            # Invalid quantities
            {'symbol': 'DOGEUSD', 'side': 'BUY', 'urgency': 'urgent', 'strength': 0.0},  # Zero strength
            {'symbol': 'DOGEUSD', 'side': 'BUY', 'urgency': 'urgent', 'strength': 1.5},  # > 1.0 strength
            {'symbol': 'DOGEUSD', 'side': 'BUY', 'urgency': 'urgent', 'strength': -0.5}, # Negative
            
            # Invalid sides/urgency
            {'symbol': 'DOGEUSD', 'side': 'INVALID', 'urgency': 'urgent', 'strength': 0.9},
            {'symbol': 'DOGEUSD', 'side': 'BUY', 'urgency': 'super_urgent', 'strength': 0.9},
            {'symbol': 'DOGEUSD', 'side': '', 'urgency': 'urgent', 'strength': 0.9},
        ]
        
        for i, case in enumerate(edge_cases):
            print(f"\n🧪 Edge Case {i+1}: {case}")
            try:
                signal = SignalRequest(
                    symbol=case['symbol'],
                    side=case['side'],
                    signal_strength=case['strength'],
                    urgency=case['urgency'],
                    strategy_id=f'edge_test_{i}'
                )
                
                result = await server.process_signal(signal)
                
                # If edge case succeeds, that might be a bug!
                if result.get('status') == 'WORKING':
                    self.log_bug("EDGE_CASE", f"Edge case {i+1} should have failed but succeeded: {case}")
                else:
                    print(f"   ✅ Properly rejected: {result.get('status')}")
                    
            except Exception as e:
                print(f"   ✅ Properly failed with exception: {type(e).__name__}")
    
    async def test_performance_issues(self):
        """EXPOSE: Performance problems and bottlenecks"""
        print("\n⚡ TESTING: Performance Issues")
        print("=" * 40)
        
        server = CompleteTradingServer()
        await server.initialize_lean_integration()
        
        # Test rapid-fire orders
        print("🔥 Testing rapid order submission...")
        times = []
        
        for i in range(5):
            start = time.time()
            
            signal = SignalRequest(
                symbol='DOGEUSD',
                side='BUY',
                signal_strength=0.8,
                urgency='normal',
                strategy_id=f'perf_test_{i}'
            )
            
            result = await server.process_signal(signal)
            
            execution_time = time.time() - start
            times.append(execution_time)
            print(f"   Order {i+1}: {execution_time:.3f}s")
            
            await asyncio.sleep(0.5)  # Brief pause
        
        avg_time = sum(times) / len(times)
        max_time = max(times)
        
        print(f"📊 Performance: Avg {avg_time:.3f}s, Max {max_time:.3f}s")
        
        if avg_time > 5.0:
            self.log_bug("PERFORMANCE", f"Average execution time {avg_time:.3f}s too slow")
        
        if max_time > 10.0:
            self.log_bug("PERFORMANCE", f"Max execution time {max_time:.3f}s unacceptable")
    
    async def test_monitoring_fake(self):
        """EXPOSE: Is order monitoring actually working or fake?"""
        print("\n👁️ TESTING: Order Monitoring Reality")
        print("=" * 45)
        
        server = CompleteTradingServer()
        
        # Check if monitoring tasks are actually running
        initial_tasks = len(server.monitor.monitoring_tasks)
        print(f"Initial monitoring tasks: {initial_tasks}")
        
        # Submit an order
        signal = SignalRequest(
            symbol='DOGEUSD',
            side='BUY',
            signal_strength=0.8,
            urgency='patient',  # Patient orders should be monitored longer
            strategy_id='monitoring_test'
        )
        
        result = await server.process_signal(signal)
        
        await asyncio.sleep(1)  # Let monitoring start
        
        # Check if monitoring actually started
        active_tasks = len(server.monitor.monitoring_tasks)
        print(f"Active monitoring tasks: {active_tasks}")
        
        if active_tasks <= initial_tasks:
            self.log_bug("MONITORING_FAKE", "No monitoring tasks started after order submission!")
        
        # Check if monitoring tasks actually do work
        if active_tasks > 0:
            print("⏳ Monitoring for 10 seconds to see if tasks are active...")
            await asyncio.sleep(10)
            
            # Tasks should still be running for PATIENT orders
            still_active = len(server.monitor.monitoring_tasks)
            if still_active == 0:
                print("⚠️  All monitoring tasks completed quickly")
            else:
                print(f"✅ {still_active} monitoring tasks still active")
    
    async def run_all_tests(self):
        """Run complete aggressive bug hunting suite"""
        print("🐛🔫 AGGRESSIVE BUG HUNTER STARTING")
        print("Finding ALL the fake implementations and hidden bugs!")
        print("=" * 70)
        
        tests = [
            ("LEAN Real vs Fake", self.test_lean_fake_vs_real),
            ("LEAN Execution Deception", self.test_lean_executor_deception),
            ("Redis Data Authenticity", self.test_redis_fake_data),
            ("Order Execution Reality", self.test_order_execution_fake),
            ("Edge Case Failures", self.test_edge_case_failures),
            ("Performance Issues", self.test_performance_issues),
            ("Monitoring Reality", self.test_monitoring_fake),
        ]
        
        for test_name, test_func in tests:
            print(f"\n{'='*20} {test_name} {'='*20}")
            try:
                await test_func()
                print(f"✅ {test_name} completed")
            except Exception as e:
                self.log_bug("TEST_CRASH", f"{test_name} crashed: {e}", "CRITICAL")
                print(f"💥 {test_name} CRASHED: {e}")
                traceback.print_exc()
        
        self.print_final_report()
    
    def print_final_report(self):
        """Print comprehensive bug report"""
        print("\n" + "="*70)
        print("🐛 AGGRESSIVE BUG HUNTER FINAL REPORT")
        print("="*70)
        
        if not self.bugs_found:
            print("😱 NO BUGS FOUND - This is suspicious! System might be hiding issues.")
            return
        
        print(f"🚨 TOTAL BUGS FOUND: {len(self.bugs_found)}")
        print()
        
        # Group by severity
        critical = [b for b in self.bugs_found if b['severity'] == 'CRITICAL']
        high = [b for b in self.bugs_found if b['severity'] == 'HIGH']
        medium = [b for b in self.bugs_found if b['severity'] == 'MEDIUM']
        
        if critical:
            print(f"💀 CRITICAL BUGS ({len(critical)}):")
            for bug in critical:
                print(f"   • {bug['category']}: {bug['description']}")
        
        if high:
            print(f"\n🚨 HIGH SEVERITY BUGS ({len(high)}):")
            for bug in high:
                print(f"   • {bug['category']}: {bug['description']}")
        
        if medium:
            print(f"\n⚠️  MEDIUM SEVERITY BUGS ({len(medium)}):")
            for bug in medium:
                print(f"   • {bug['category']}: {bug['description']}")
        
        # Export detailed report
        with open('/Users/toshan/PycharmProjects/Orion/bug_hunter_report.json', 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'total_bugs': len(self.bugs_found),
                'bugs': self.bugs_found
            }, f, indent=2)
        
        print(f"\n📄 Detailed report saved to bug_hunter_report.json")

async def main():
    """Run aggressive bug hunting"""
    hunter = AggressiveBugHunter()
    await hunter.run_all_tests()

if __name__ == "__main__":
    asyncio.run(main())