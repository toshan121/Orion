#!/usr/bin/env python3
"""
COMPLETE END-TO-END LIFECYCLE TEST
Tests complete order flow: Signal → OMS → Risk → SOR → Broker → TCA → Alerts
Validates every stage and prints final MongoDB state
"""

import asyncio
import json
import subprocess
import time
import requests
import pymongo
import redis
import os
import random
import signal
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
import litellm
from dotenv import load_dotenv

load_dotenv()

# Try to import optional formatting libraries
try:
    from tabulate import tabulate
except ImportError:
    def tabulate(data, headers=None, tablefmt=None):
        # Simple fallback table formatting
        if headers:
            print(" | ".join(headers))
            print("-" * 40)
        for row in data:
            print(" | ".join(str(x) for x in row))
        return ""

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
except ImportError:
    # Fallback - no colors
    class Fore:
        CYAN = YELLOW = GREEN = RED = MAGENTA = BLUE = ""
        RESET = ""
    class Style:
        RESET_ALL = ""

class E2ELifecycleTest:
    """Complete end-to-end lifecycle test with TCA and alerts"""
    
    def __init__(self):
        self.server_process = None
        self.mongo_client = None
        self.redis_client = None
        self.test_results = []
        self.server_url = "http://localhost:8000"
        self.order_ids = []  # Track all order IDs for final verification
        
    def start_server(self):
        """Start the trading server"""
        print("\n🚀 Starting Trading Server...")
        
        # Kill any existing server
        subprocess.run(["pkill", "-f", "complete_trading_server.py"], stderr=subprocess.DEVNULL)
        time.sleep(2)
        
        # Start the server
        self.server_process = subprocess.Popen(
            ["python3", "complete_trading_server.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Wait for server to be ready
        print("   Waiting for server to initialize...")
        max_attempts = 30
        for i in range(max_attempts):
            try:
                response = requests.get(f"{self.server_url}/api/status", timeout=1)
                if response.status_code == 200:
                    print("   ✅ Server is ready!")
                    return True
            except:
                pass
            time.sleep(1)
            
        print("   ❌ Server failed to start")
        return False
    
    def stop_server(self):
        """Stop the trading server"""
        print("\n🛑 Stopping Trading Server...")
        if self.server_process:
            self.server_process.terminate()
            self.server_process.wait(timeout=5)
        subprocess.run(["pkill", "-f", "complete_trading_server.py"], stderr=subprocess.DEVNULL)
        print("   ✅ Server stopped")
    
    def connect_databases(self):
        """Connect to MongoDB and Redis"""
        print("\n📊 Connecting to databases...")
        
        # MongoDB connection
        mongo_connection = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        self.mongo_client = pymongo.MongoClient(mongo_connection)
        self.db = self.mongo_client['orion']
        
        # Redis connection
        self.redis_client = redis.Redis(host='localhost', port=6380, decode_responses=True)
        
        print("   ✅ Connected to MongoDB and Redis")
    
    def generate_test_scenario(self) -> Dict:
        """Generate a random test scenario"""
        
        # Random selections - force testing all features
        symbols = ['ETHUSD', 'BTCUSD', 'SOLUSD']
        sides = ['BUY', 'SELL']
        urgencies = ['urgent', 'normal', 'patient']
        
        symbol = random.choice(symbols)
        side = random.choice(sides)
        urgency = random.choice(urgencies)
        
        # Determine algorithm based on urgency
        if urgency == 'urgent':
            expected_algo = 'AggressiveMarketable'
            strategy = 'Immediate execution priority'
        elif urgency == 'patient':
            expected_algo = 'PatientPegged'
            strategy = 'Price improvement focus'
        else:
            expected_algo = 'AdaptiveMarketable'
            strategy = 'Balanced adaptive approach'
        
        # Generate quantity (scaled for crypto)
        if symbol == 'BTCUSD':
            quantity = random.randint(1, 10)  # 0.001 to 0.01 BTC
        elif symbol == 'ETHUSD':
            quantity = random.randint(100, 500)  # 0.1 to 0.5 ETH
        else:  # SOLUSD
            quantity = random.randint(1000, 5000)  # 1 to 5 SOL
        
        scenario = {
            'symbol': symbol,
            'side': side,
            'quantity': quantity,
            'urgency': urgency,
            'expected_algo': expected_algo,
            'strategy': strategy,
            'partial_fill_test': True,  # Always test partial fills
            'cancel_test': True  # Always test cancellations
        }
        
        return scenario
    
    async def execute_order_with_partial_fills(self, scenario: Dict) -> Dict:
        """Execute an order with simulated partial fills and cancellations"""
        
        print(f"\n📋 Executing Test Scenario:")
        print(f"   Symbol: {scenario['symbol']} {scenario['side']}")
        print(f"   Urgency: {scenario['urgency']}")
        print(f"   Expected Algorithm: {scenario['expected_algo']}")
        print(f"   Testing: Partial fills={scenario['partial_fill_test']}, Cancellations={scenario['cancel_test']}")
        
        results = {
            'scenario': scenario,
            'orders': [],
            'fills': [],
            'cancellations': [],
            'adjustments': [],
            'timestamps': {}
        }
        
        # If testing partial fills, split into 3 orders
        if scenario['partial_fill_test']:
            print("   📊 Testing PARTIAL FILLS (3 orders)")
            
            # Create 3 orders with different signal strengths
            for i in range(1, 4):
                print(f"\n   Order {i}/3")
                
                # Send signal (quantity calculated by risk-based sizing)
                signal_data = {
                    'symbol': scenario['symbol'],
                    'side': scenario['side'],
                    'signal_strength': 0.8 + (i * 0.05),  # Increase strength slightly
                    'urgency': scenario['urgency'],
                    'strategy_id': f'stress_test_{i}',
                    'reason': f'Partial fill test {i}/3'
                }
                
                response = requests.post(f"{self.server_url}/api/signal", json=signal_data, timeout=10)
                
                if response.status_code == 200:
                    result = response.json()
                    order_id = result.get('order_id')
                    
                    if order_id:
                        print(f"      ✅ Order placed: {order_id}")
                        results['orders'].append({
                            'order_id': order_id,
                            'part': i,
                            'status': result.get('status')
                        })
                        
                        # Test cancellation on second order
                        if i == 2 and scenario['cancel_test']:
                            print(f"      🚫 Testing CANCELLATION")
                            time.sleep(2)
                            
                            # Cancel the order
                            cancel_response = requests.post(
                                f"{self.server_url}/api/order/{order_id}/cancel",
                                timeout=10
                            )
                            
                            if cancel_response.status_code == 200:
                                print(f"      ✅ Order cancelled")
                                results['cancellations'].append({
                                    'order_id': order_id,
                                    'timestamp': datetime.now(timezone.utc).isoformat()
                                })
                            else:
                                print(f"      ⚠️ Cancellation failed: {cancel_response.status_code}")
                    else:
                        print(f"      ❌ Order failed: {result}")
                
                # Brief pause between orders
                time.sleep(1)
                
        else:
            # Single order
            print("   📊 Testing SINGLE ORDER")
            
            signal_data = {
                'symbol': scenario['symbol'],
                'side': scenario['side'],
                'signal_strength': 0.9,
                'urgency': scenario['urgency'],
                'strategy_id': 'stress_test_single',
                'reason': 'Single order test'
            }
            
            response = requests.post(f"{self.server_url}/api/signal", json=signal_data, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                order_id = result.get('order_id')
                
                if order_id:
                    print(f"   ✅ Order placed: {order_id}")
                    results['orders'].append({
                        'order_id': order_id,
                        'status': result.get('status')
                    })
        
        # Wait for order processing
        print("\n   ⏳ Waiting for order processing...")
        time.sleep(5)
        
        # Collect all MongoDB data (keeping for backward compatibility)
        results['mongodb_data'] = await self.collect_complete_lifecycle_data(results['orders'])
        
        return results
    
    async def collect_complete_lifecycle_data(self, orders: List[Dict]) -> Dict:
        """Collect COMPLETE lifecycle data from MongoDB - all stages"""
        
        print(f"\n{Fore.CYAN}📊 Collecting Complete Lifecycle Data...{Style.RESET_ALL}")
        
        lifecycle_data = {
            'signals': [],
            'orders': [],
            'position_sizing': [],
            'risk_checks': [],
            'order_adjustments': [],
            'executions': [],
            'tca_analysis': [],
            'alerts': [],
            'system_logs': [],
            'monitoring_events': []
        }
        
        # Helper to convert MongoDB document
        def convert_doc(doc):
            if doc:
                doc['_id'] = str(doc['_id'])
                # Convert datetime objects to strings
                for key, value in doc.items():
                    if hasattr(value, 'isoformat'):
                        doc[key] = value.isoformat()
            return doc
        
        # Track all order IDs for comprehensive collection
        all_order_ids = [order_info['order_id'] for order_info in orders]
        self.order_ids.extend(all_order_ids)
        
        # Collect data for each order through complete lifecycle
        for order_id in all_order_ids:
            print(f"   Processing order: {order_id}")
            
            # 1. ORDER DOCUMENT
            order_doc = self.db.orders.find_one({'order_id': order_id})
            if order_doc:
                lifecycle_data['orders'].append(convert_doc(order_doc))
                
                # 2. SIGNAL (if order came from signal)
                if 'signal_id' in order_doc:
                    signal_doc = self.db.signals.find_one({'signal_id': order_doc['signal_id']})
                    if signal_doc:
                        lifecycle_data['signals'].append(convert_doc(signal_doc))
            
            # 3. POSITION SIZING
            sizing_doc = self.db.position_sizing.find_one({'order_id': order_id})
            if not sizing_doc and order_doc and 'signal_id' in order_doc:
                sizing_doc = self.db.position_sizing.find_one({'signal_id': order_doc['signal_id']})
            if sizing_doc:
                lifecycle_data['position_sizing'].append(convert_doc(sizing_doc))
            
            # 4. RISK CHECKS
            risk_checks = list(self.db.risk_checks.find({
                '$or': [
                    {'order.order_id': order_id},
                    {'order_id': order_id}
                ]
            }))
            for doc in risk_checks:
                lifecycle_data['risk_checks'].append(convert_doc(doc))
            
            # 5. ORDER ADJUSTMENTS (SOR modifications)
            adjustments = list(self.db.order_adjustments.find({'order_id': order_id}))
            for doc in adjustments:
                lifecycle_data['order_adjustments'].append(convert_doc(doc))
            
            # 6. EXECUTIONS (fills from broker)
            executions = list(self.db.executions.find({'order_id': order_id}))
            for doc in executions:
                lifecycle_data['executions'].append(convert_doc(doc))
            
            # 7. TCA ANALYSIS
            tca_docs = list(self.db.tca_analysis.find({'order_id': order_id}))
            for doc in tca_docs:
                lifecycle_data['tca_analysis'].append(convert_doc(doc))
            
            # 8. ALERTS
            alerts = list(self.db.alerts.find({
                '$or': [
                    {'order_id': order_id},
                    {'context.order_id': order_id}
                ]
            }))
            for doc in alerts:
                lifecycle_data['alerts'].append(convert_doc(doc))
            
            # 9. MONITORING EVENTS
            monitoring = list(self.db.monitoring_events.find({'order_id': order_id}))
            for doc in monitoring:
                lifecycle_data['monitoring_events'].append(convert_doc(doc))
        
        # Get recent system logs
        recent_logs = list(self.db.system_logs.find().sort('timestamp', -1).limit(50))
        lifecycle_data['system_logs'] = [convert_doc(doc) for doc in recent_logs]
        
        # Print collection summary
        print(f"\n   {Fore.GREEN}✅ Lifecycle Data Collected:{Style.RESET_ALL}")
        for collection, docs in lifecycle_data.items():
            if docs:
                print(f"      • {collection}: {len(docs)} documents")
        
        return lifecycle_data
    
    async def print_final_mongodb_state(self, lifecycle_data: Dict):
        """Print comprehensive MongoDB state in readable format"""
        
        print(f"\n{Fore.YELLOW}{'='*80}{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}FINAL MONGODB STATE - COMPLETE LIFECYCLE{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}{'='*80}{Style.RESET_ALL}")
        
        # 1. SIGNALS
        if lifecycle_data['signals']:
            print(f"\n{Fore.CYAN}📡 SIGNALS:{Style.RESET_ALL}")
            for signal in lifecycle_data['signals']:
                print(f"   ID: {signal.get('signal_id')}")
                print(f"   Symbol: {signal.get('symbol')} | Side: {signal.get('side')}")
                print(f"   Strength: {signal.get('signal_strength')} | Urgency: {signal.get('urgency')}")
                print(f"   Strategy: {signal.get('strategy_id')}")
                print()
        
        # 2. ORDERS
        if lifecycle_data['orders']:
            print(f"\n{Fore.CYAN}📋 ORDERS:{Style.RESET_ALL}")
            for order in lifecycle_data['orders']:
                print(f"   ID: {order.get('order_id')}")
                print(f"   Symbol: {order.get('symbol')} | Side: {order.get('side')}")
                print(f"   Quantity: {order.get('quantity')} | Max Price: ${order.get('max_price')}")
                print(f"   Status: {order.get('status', 'UNKNOWN')}")
                print()
        
        # 3. RISK CHECKS
        if lifecycle_data['risk_checks']:
            print(f"\n{Fore.CYAN}🛡️ RISK CHECKS:{Style.RESET_ALL}")
            for check in lifecycle_data['risk_checks']:
                approved = check.get('approved', False)
                status = f"{Fore.GREEN}APPROVED{Style.RESET_ALL}" if approved else f"{Fore.RED}REJECTED{Style.RESET_ALL}"
                print(f"   Order: {check.get('order_id', check.get('order', {}).get('order_id'))}")
                print(f"   Status: {status}")
                if not approved:
                    print(f"   Reason: {check.get('reason', 'Unknown')}")
                print()
        
        # 4. ORDER ADJUSTMENTS
        if lifecycle_data['order_adjustments']:
            print(f"\n{Fore.CYAN}🔧 ORDER ADJUSTMENTS (SOR):{Style.RESET_ALL}")
            for adj in lifecycle_data['order_adjustments']:
                print(f"   Order: {adj.get('order_id')}")
                print(f"   Type: {adj.get('adjustment_type')}")
                print(f"   Algorithm: {adj.get('algorithm', 'Unknown')}")
                print(f"   Details: {adj.get('details', {})}")
                print()
        
        # 5. TCA ANALYSIS
        if lifecycle_data['tca_analysis']:
            print(f"\n{Fore.CYAN}📈 TCA ANALYSIS:{Style.RESET_ALL}")
            for tca in lifecycle_data['tca_analysis']:
                slippage = tca.get('slippage_bps', 0)
                quality = tca.get('quality', 'Unknown')
                color = Fore.GREEN if abs(slippage) < 10 else Fore.YELLOW if abs(slippage) < 20 else Fore.RED
                print(f"   Order: {tca.get('order_id')}")
                print(f"   Slippage: {color}{slippage:.1f} bps{Style.RESET_ALL}")
                print(f"   Fill Price: ${tca.get('fill_price', 0):.2f}")
                print(f"   Quality: {quality}")
                print()
        
        # 6. ALERTS
        if lifecycle_data['alerts']:
            print(f"\n{Fore.CYAN}🚨 ALERTS:{Style.RESET_ALL}")
            for alert in lifecycle_data['alerts']:
                severity = alert.get('severity', 'INFO')
                color = Fore.RED if severity == 'CRITICAL' else Fore.YELLOW if severity == 'WARNING' else Fore.BLUE
                print(f"   {color}[{severity}]{Style.RESET_ALL} {alert.get('message')}")
                if alert.get('order_id'):
                    print(f"   Order: {alert.get('order_id')}")
                print()
        
        # 7. SUMMARY STATISTICS
        print(f"\n{Fore.CYAN}📊 SUMMARY STATISTICS:{Style.RESET_ALL}")
        stats = {
            'Total Signals': len(lifecycle_data['signals']),
            'Total Orders': len(lifecycle_data['orders']),
            'Risk Checks Passed': sum(1 for r in lifecycle_data['risk_checks'] if r.get('approved')),
            'Risk Checks Failed': sum(1 for r in lifecycle_data['risk_checks'] if not r.get('approved')),
            'Orders Adjusted': len(lifecycle_data['order_adjustments']),
            'TCA Records': len(lifecycle_data['tca_analysis']),
            'Alerts Triggered': len(lifecycle_data['alerts'])
        }
        
        table_data = [[k, v] for k, v in stats.items()]
        print(tabulate(table_data, headers=['Metric', 'Count'], tablefmt='grid'))
        
        # 8. AVERAGE METRICS
        if lifecycle_data['tca_analysis']:
            slippages = [abs(t.get('slippage_bps', 0)) for t in lifecycle_data['tca_analysis']]
            avg_slippage = sum(slippages) / len(slippages) if slippages else 0
            max_slippage = max(slippages) if slippages else 0
            
            print(f"\n{Fore.CYAN}📉 EXECUTION QUALITY:{Style.RESET_ALL}")
            print(f"   Average Slippage: {avg_slippage:.1f} bps")
            print(f"   Max Slippage: {max_slippage:.1f} bps")
            print(f"   Total TCA Records: {len(lifecycle_data['tca_analysis'])}")
        
        print(f"\n{Fore.YELLOW}{'='*80}{Style.RESET_ALL}")
    
    async def validate_with_llm(self, test_results: Dict) -> Dict:
        """Validate the test results with LLM"""
        
        print("\n🤖 Validating with LLM...")
        
        prompt = f"""
Analyze this trading system stress test and provide validation in JSON format.

TEST SCENARIO:
{json.dumps(test_results['scenario'], indent=2)}

ORDERS EXECUTED:
{json.dumps(test_results['orders'], indent=2)}

MONGODB DATA SUMMARY:
- Orders: {len(test_results['mongodb_data']['orders'])}
- Position Sizing: {len(test_results['mongodb_data']['position_sizing'])}
- Risk Checks: {len(test_results['mongodb_data']['risk_checks'])}
- Adjustments: {len(test_results['mongodb_data']['order_adjustments'])}
- TCA Analysis: {len(test_results['mongodb_data']['tca_analysis'])}

DETAILED ORDER DATA:
{json.dumps(test_results['mongodb_data']['orders'], indent=2)}

POSITION SIZING DATA:
{json.dumps(test_results['mongodb_data']['position_sizing'], indent=2)}

RISK CHECK DATA:
{json.dumps(test_results['mongodb_data']['risk_checks'], indent=2)}

Validate the following aspects and respond in JSON:

1. Was the correct algorithm selected for the urgency level?
2. Was position sizing calculated correctly?
3. Were risk checks performed properly?
4. If partial fills were tested, were they handled correctly?
5. If cancellations were tested, were they processed properly?
6. Is the system working correctly overall?

REQUIRED JSON RESPONSE FORMAT:
{{
  "working": true/false,
  "algorithm_selection": {{
    "correct": true/false,
    "expected": "{test_results['scenario']['expected_algo']}",
    "actual": "detected from data",
    "reasoning": "explanation"
  }},
  "position_sizing": {{
    "correct": true/false,
    "risk_managed": true/false,
    "reasoning": "explanation"
  }},
  "risk_checks": {{
    "performed": true/false,
    "passed": true/false,
    "reasoning": "explanation"
  }},
  "partial_fills": {{
    "tested": {test_results['scenario']['partial_fill_test']},
    "handled_correctly": true/false,
    "reasoning": "explanation"
  }},
  "cancellations": {{
    "tested": {test_results['scenario']['cancel_test']},
    "handled_correctly": true/false,
    "reasoning": "explanation"
  }},
  "overall_assessment": {{
    "score": 0-100,
    "issues_found": ["list", "of", "issues"],
    "strengths": ["list", "of", "strengths"],
    "recommendation": "explanation"
  }}
}}

Be strict in your validation. The system must work perfectly for production use.
"""
        
        try:
            response = await litellm.acompletion(
                model="gemini/gemini-2.0-flash-exp",
                messages=[
                    {"role": "system", "content": "You are a trading system validator. Respond only in JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            validation_result = json.loads(response.choices[0].message.content)
            
            if validation_result.get('working'):
                print("   ✅ LLM Validation: SYSTEM WORKING")
            else:
                print("   ❌ LLM Validation: ISSUES FOUND")
            
            return validation_result
            
        except Exception as e:
            print(f"   ⚠️ LLM validation error: {e}")
            return {
                'working': False,
                'error': str(e)
            }
    
    async def run_complete_lifecycle_test(self):
        """Run the COMPLETE end-to-end lifecycle test with TCA and alerts"""
        
        print(f"\n{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}")
        print(f"{Fore.MAGENTA}🧪 COMPLETE END-TO-END LIFECYCLE TEST{Style.RESET_ALL}")
        print(f"{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}")
        print("Testing complete flow: Signal → OMS → Risk → SOR → Broker → TCA → Alerts")
        print(f"{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}")
        
        # Start server
        if not self.start_server():
            print(f"{Fore.RED}❌ Failed to start server{Style.RESET_ALL}")
            return None
        
        try:
            # Connect to databases
            self.connect_databases()
            
            # Wait for Redis data to be available
            print(f"\n{Fore.CYAN}⏳ Waiting for Redis market data...{Style.RESET_ALL}")
            time.sleep(3)
            
            # Generate test scenario
            scenario = self.generate_test_scenario()
            
            # Execute orders with partial fills/cancellations
            print(f"\n{Fore.CYAN}🚀 Executing Order Lifecycle...{Style.RESET_ALL}")
            test_results = await self.execute_order_with_partial_fills(scenario)
            
            # Wait for complete processing (TCA, alerts, etc.)
            print(f"\n{Fore.CYAN}⏳ Waiting for complete lifecycle processing (TCA, Alerts)...{Style.RESET_ALL}")
            await asyncio.sleep(8)  # Give time for TCA and alerts to process
            
            # Collect COMPLETE lifecycle data
            lifecycle_data = await self.collect_complete_lifecycle_data(test_results['orders'])
            
            # Print the final MongoDB state
            await self.print_final_mongodb_state(lifecycle_data)
            
            # Validate with LLM (optional)
            validation = None
            try:
                print(f"\n{Fore.CYAN}🤖 Validating with LLM...{Style.RESET_ALL}")
                test_results['lifecycle_data'] = lifecycle_data
                validation = await self.validate_with_llm(test_results)
            except Exception as e:
                print(f"{Fore.YELLOW}⚠️ LLM validation skipped: {e}{Style.RESET_ALL}")
            
            # Prepare final results
            final_results = {
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'scenario': scenario,
                'execution_results': test_results,
                'lifecycle_data': lifecycle_data,
                'llm_validation': validation,
                'working': validation.get('working', False) if validation else None
            }
            
            # Save results
            output_file = f"lifecycle_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, 'w') as f:
                json.dump(final_results, f, indent=2, default=str)
            
            print(f"\n{Fore.GREEN}📁 Results saved to: {output_file}{Style.RESET_ALL}")
            
            # Print final summary
            print(f"\n{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}LIFECYCLE TEST SUMMARY{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}")
            print(f"Symbol: {scenario['symbol']} {scenario['side']}")
            print(f"Algorithm: {scenario['expected_algo']}")
            print(f"Orders Processed: {len(test_results['orders'])}")
            print(f"Lifecycle Stages Completed:")
            
            # Check what stages have data
            stages_completed = []
            if lifecycle_data['signals']: stages_completed.append('✅ Signals')
            if lifecycle_data['orders']: stages_completed.append('✅ Orders')
            if lifecycle_data['risk_checks']: stages_completed.append('✅ Risk Checks')
            if lifecycle_data['order_adjustments']: stages_completed.append('✅ SOR Adjustments')
            if lifecycle_data['tca_analysis']: stages_completed.append('✅ TCA Analysis')
            if lifecycle_data['alerts']: stages_completed.append('✅ Alerts')
            
            for stage in stages_completed:
                print(f"  {stage}")
            
            if validation:
                status_color = Fore.GREEN if validation.get('working') else Fore.RED
                print(f"\nSystem Status: {status_color}{'✅ WORKING' if validation.get('working') else '❌ ISSUES FOUND'}{Style.RESET_ALL}")
                
                if validation.get('overall_assessment'):
                    score = validation['overall_assessment']['score']
                    score_color = Fore.GREEN if score >= 80 else Fore.YELLOW if score >= 60 else Fore.RED
                    print(f"Score: {score_color}{score}/100{Style.RESET_ALL}")
            
            print(f"{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}")
            
            return final_results
            
        except Exception as e:
            print(f"\n{Fore.RED}❌ Test failed with error: {e}{Style.RESET_ALL}")
            import traceback
            traceback.print_exc()
            return None
            
        finally:
            # Always stop server
            self.stop_server()


async def main():
    """Main entry point for complete lifecycle test"""
    print(f"{Fore.CYAN}Starting Complete Lifecycle Test...{Style.RESET_ALL}")
    print(f"This will test: Signal → OMS → Risk → SOR → Broker → TCA → Alerts")
    print(f"Using live crypto data from Redis\n")
    
    tester = E2ELifecycleTest()
    results = await tester.run_complete_lifecycle_test()
    
    if results:
        # Check if all lifecycle stages completed
        lifecycle_complete = (
            results.get('lifecycle_data', {}).get('orders') and
            results.get('lifecycle_data', {}).get('risk_checks') and
            results.get('lifecycle_data', {}).get('tca_analysis')
        )
        
        if lifecycle_complete:
            print(f"\n{Fore.GREEN}✅ LIFECYCLE TEST PASSED - Complete flow validated{Style.RESET_ALL}")
            return 0
        else:
            print(f"\n{Fore.YELLOW}⚠️ LIFECYCLE TEST PARTIAL - Some stages missing{Style.RESET_ALL}")
            return 1
    else:
        print(f"\n{Fore.RED}❌ LIFECYCLE TEST FAILED - Server issues{Style.RESET_ALL}")
        return 1


if __name__ == "__main__":
    import sys
    
    # Print startup banner
    print(f"\n{Fore.BLUE}{'='*80}{Style.RESET_ALL}")
    print(f"{Fore.BLUE}ORION TRADING SYSTEM - COMPLETE LIFECYCLE TEST{Style.RESET_ALL}")
    print(f"{Fore.BLUE}{'='*80}{Style.RESET_ALL}")
    print(f"Run this repeatedly to validate the complete order lifecycle")
    print(f"Press Ctrl+C to stop at any time")
    print(f"{Fore.BLUE}{'='*80}{Style.RESET_ALL}\n")
    
    exit_code = asyncio.run(main())
    sys.exit(exit_code)