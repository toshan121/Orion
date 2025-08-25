#!/usr/bin/env python3
"""
DEEP SYSTEM AUDIT - EXPOSE ALL FAKES AND FAILS
This script will ruthlessly expose every single fake, mock, and failure point
No hiding behind error handling - we FIND the root problems
"""

import sys
import json
import time
import requests
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any
import concurrent.futures
from dataclasses import dataclass
import threading

# Add project path
sys.path.append('/Users/toshan/PycharmProjects/Orion')

# Import our services to test them directly
try:
    from complete_trading_server import *
    from slippage_analyzer import SlippageAnalyzer
    from market_data_service import MarketDataService
except ImportError as e:
    print(f"🚨 IMPORT FAIL: {e}")

@dataclass
class AuditResult:
    test_name: str
    status: str  # PASS, FAIL, FAKE, UNKNOWN
    evidence: List[str]
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    root_cause: str
    fix_required: str

class DeepSystemAuditor:
    """
    Ruthless system auditor that exposes every fake and fail
    No mercy, no hiding - we find the TRUTH
    """
    
    def __init__(self):
        self.results = []
        self.fake_count = 0
        self.fail_count = 0
        self.critical_count = 0
        
        print("🔍 DEEP SYSTEM AUDIT - EXPOSING ALL FAKES AND FAILS")
        print("=" * 70)
    
    def audit_tca_authenticity(self) -> AuditResult:
        """Audit if TCA is using REAL market data or FAKE simulated data"""
        print("\n🔬 AUDITING TCA AUTHENTICITY...")
        
        evidence = []
        
        try:
            # Test 1: Check if SlippageAnalyzer is actually being used
            analyzer = SlippageAnalyzer()
            
            # Test 2: Mock a trade execution and see what TCA returns
            execution_data = {
                'symbol': 'AAPL',
                'side': 'BUY',
                'quantity': 100,
                'decision_time': datetime.now() - timedelta(minutes=5),
                'arrival_time': datetime.now() - timedelta(minutes=3),
                'fill_time': datetime.now() - timedelta(minutes=1),
                'fill_price': 150.00,
                'order_id': 'audit_test_123'
            }
            
            # Check if it tries to fetch REAL market data
            import io
            import contextlib
            
            f = io.StringIO()
            with contextlib.redirect_stdout(f):
                try:
                    metrics = analyzer.analyze_execution(execution_data)
                    output = f.getvalue()
                    
                    # Look for evidence of real API calls
                    if "fetch" in output.lower() or "alpaca" in output.lower():
                        evidence.append("✅ SlippageAnalyzer attempting real API calls")
                    else:
                        evidence.append("🚨 NO API CALLS detected in SlippageAnalyzer")
                    
                    # Check the metrics values
                    if hasattr(metrics, 'total_slippage_bps'):
                        if metrics.total_slippage_bps == 10.0:
                            evidence.append("🚨 FAKE: TCA returning hardcoded 10.0 bps")
                            return AuditResult(
                                "TCA_AUTHENTICITY",
                                "FAKE",
                                evidence,
                                "CRITICAL",
                                "TCA using hardcoded simulated values instead of real market data",
                                "Force TCA to use real SlippageAnalyzer with live Alpaca data"
                            )
                        else:
                            evidence.append(f"✅ TCA returning calculated value: {metrics.total_slippage_bps} bps")
                    
                except Exception as e:
                    evidence.append(f"🚨 SlippageAnalyzer FAILED: {str(e)}")
            
            # Test 3: Check if TCA class is properly integrated
            try:
                # This should fail if not running, but we can inspect the code
                response = requests.get("http://localhost:8000/api/tca/algorithms", timeout=5)
                if response.status_code == 200:
                    data = response.json()
                    if any("SIMULATED" in str(v) for v in data.values()):
                        evidence.append("🚨 FAKE: API returning SIMULATED TCA data")
                    else:
                        evidence.append("✅ API returning non-simulated TCA data")
            except:
                evidence.append("⚠️ TCA API not accessible for testing")
            
            # Determine overall status
            fake_indicators = sum(1 for e in evidence if "FAKE" in e or "🚨" in e)
            if fake_indicators > 0:
                return AuditResult(
                    "TCA_AUTHENTICITY",
                    "FAKE",
                    evidence,
                    "CRITICAL",
                    "TCA system has fake/simulated components",
                    "Replace all simulated TCA with real market data calculations"
                )
            else:
                return AuditResult(
                    "TCA_AUTHENTICITY",
                    "PASS",
                    evidence,
                    "LOW",
                    "TCA appears to use real data",
                    "Continue monitoring"
                )
                
        except Exception as e:
            return AuditResult(
                "TCA_AUTHENTICITY",
                "FAIL",
                [f"🚨 AUDIT FAILED: {str(e)}", traceback.format_exc()],
                "CRITICAL",
                "Cannot verify TCA authenticity due to system error",
                "Fix system errors before validating TCA"
            )
    
    def audit_order_fills(self) -> AuditResult:
        """Audit if orders are ACTUALLY filling or just being marked as filled"""
        print("\n💰 AUDITING ORDER FILL AUTHENTICITY...")
        
        evidence = []
        
        try:
            # Test 1: Send a small order and track it through the entire pipeline
            signal = {
                "symbol": "DOGEUSD",  # Crypto for 24/7 testing
                "side": "BUY",
                "signal_strength": 0.1,
                "urgency": "normal",
                "strategy_id": "audit_test",
                "reason": "Deep audit test order",
                "decision_timestamp": datetime.now().isoformat()
            }
            
            try:
                response = requests.post("http://localhost:8000/api/signal", 
                                       json=signal, timeout=10)
                if response.status_code == 200:
                    result = response.json()
                    order_id = result.get('order_id')
                    evidence.append(f"✅ Order submitted: {order_id}")
                    
                    # Track this order for 30 seconds
                    start_time = time.time()
                    filled = False
                    fill_evidence = []
                    
                    while time.time() - start_time < 30:
                        try:
                            status_response = requests.get(f"http://localhost:8000/api/order/{order_id}")
                            if status_response.status_code == 200:
                                order_data = status_response.json()
                                status = order_data.get('status', 'UNKNOWN')
                                
                                if status == 'FILLED':
                                    filled = True
                                    fill_price = order_data.get('fill_price', 0)
                                    fill_time = order_data.get('fill_time')
                                    
                                    fill_evidence.append(f"Order filled at ${fill_price}")
                                    fill_evidence.append(f"Fill time: {fill_time}")
                                    
                                    # Check if this looks fake
                                    if fill_price == 0 or fill_time is None:
                                        evidence.append("🚨 FAKE FILL: Missing price or time")
                                    
                                    # Check if fill happened too fast (suspicious)
                                    if time.time() - start_time < 1:
                                        evidence.append("🚨 SUSPICIOUS: Fill happened too fast (<1s)")
                                    
                                    break
                                    
                            time.sleep(1)
                        except Exception as e:
                            evidence.append(f"⚠️ Error tracking order: {e}")
                            break
                    
                    if filled:
                        evidence.extend(fill_evidence)
                        
                        # Check if there's a corresponding broker trade
                        try:
                            # Query MongoDB directly for broker events
                            # This would require MongoDB connection
                            evidence.append("⚠️ Need to verify broker trade records")
                        except:
                            pass
                        
                    else:
                        evidence.append("🚨 ORDER NEVER FILLED - Potential fake fill system")
                        return AuditResult(
                            "ORDER_FILLS",
                            "FAKE",
                            evidence,
                            "CRITICAL",
                            "Orders not actually filling in market",
                            "Fix broker integration or switch to live trading mode"
                        )
                        
                else:
                    evidence.append(f"🚨 Order submission failed: {response.status_code}")
                    
            except Exception as e:
                evidence.append(f"🚨 Order API FAILED: {str(e)}")
            
            # Test 2: Check if system is in paper trading mode
            try:
                status_response = requests.get("http://localhost:8000/api/status")
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    if 'paper' in str(status_data).lower():
                        evidence.append("🚨 SYSTEM IN PAPER MODE - Not real trading")
                    
                    # Check trading volume
                    total_volume = status_data.get('total_volume', 0)
                    if total_volume == 0:
                        evidence.append("🚨 ZERO TRADING VOLUME - No real trades")
            except:
                evidence.append("⚠️ Cannot verify trading mode")
            
            # Determine result
            fake_count = sum(1 for e in evidence if "🚨" in e and "FAKE" in e)
            if fake_count > 0:
                return AuditResult(
                    "ORDER_FILLS",
                    "FAKE",
                    evidence,
                    "CRITICAL",
                    "Order filling system appears to be fake/simulated",
                    "Switch to live trading mode and verify broker integration"
                )
            else:
                return AuditResult(
                    "ORDER_FILLS",
                    "PASS",
                    evidence,
                    "LOW",
                    "Order fills appear authentic",
                    "Continue monitoring"
                )
                
        except Exception as e:
            return AuditResult(
                "ORDER_FILLS",
                "FAIL",
                [f"🚨 AUDIT FAILED: {str(e)}"],
                "CRITICAL",
                "Cannot audit order fills due to system error",
                "Fix system errors and retry audit"
            )
    
    def audit_market_data_authenticity(self) -> AuditResult:
        """Audit if market data is real or fake/mocked"""
        print("\n📊 AUDITING MARKET DATA AUTHENTICITY...")
        
        evidence = []
        
        try:
            # Test 1: Check if Alpaca API is actually being called
            market_service = MarketDataService()
            
            # Test with real symbol
            snapshot = market_service.get_market_snapshot('AAPL')
            
            if snapshot['bid'] > 0 and snapshot['ask'] > 0:
                evidence.append(f"✅ Got real quote: {snapshot['bid']}-{snapshot['ask']}")
                
                # Check if data looks realistic
                spread = snapshot['ask'] - snapshot['bid']
                spread_pct = spread / snapshot['mid'] * 100
                
                if spread_pct > 10:  # >10% spread is unrealistic
                    evidence.append("🚨 FAKE: Unrealistic spread percentage")
                elif spread == 0.01:  # Exactly 1 cent spread suspicious
                    evidence.append("🚨 SUSPICIOUS: Exactly 1 cent spread (possibly mocked)")
                else:
                    evidence.append(f"✅ Realistic spread: {spread_pct:.3f}%")
                    
            else:
                evidence.append("🚨 NO MARKET DATA - API not working or fake")
            
            # Test 2: Check timestamps
            if 'timestamp' in snapshot:
                data_age = (datetime.now() - snapshot['timestamp']).total_seconds()
                if data_age > 300:  # >5 minutes old
                    evidence.append("🚨 STALE DATA: Market data over 5 minutes old")
                else:
                    evidence.append(f"✅ Fresh data: {data_age:.1f}s old")
            
            # Test 3: Compare multiple symbols for correlation
            symbols = ['AAPL', 'MSFT', 'GOOGL']
            spreads = []
            
            for symbol in symbols:
                snap = market_service.get_market_snapshot(symbol)
                if snap['bid'] > 0:
                    spread_pct = (snap['ask'] - snap['bid']) / snap['mid'] * 100
                    spreads.append(spread_pct)
            
            if len(spreads) > 1 and all(abs(s - spreads[0]) < 0.001 for s in spreads):
                evidence.append("🚨 FAKE: All symbols have identical spreads")
            elif spreads:
                evidence.append(f"✅ Varied spreads: {[f'{s:.3f}%' for s in spreads]}")
            
        except Exception as e:
            evidence.append(f"🚨 MARKET DATA FAILED: {str(e)}")
            return AuditResult(
                "MARKET_DATA",
                "FAIL",
                evidence,
                "CRITICAL",
                "Cannot access market data",
                "Fix Alpaca API integration"
            )
        
        # Determine result
        fake_indicators = sum(1 for e in evidence if "🚨" in e and ("FAKE" in e or "SUSPICIOUS" in e))
        if fake_indicators > 0:
            return AuditResult(
                "MARKET_DATA",
                "FAKE",
                evidence,
                "HIGH",
                "Market data appears fake or mocked",
                "Verify Alpaca API credentials and data source"
            )
        else:
            return AuditResult(
                "MARKET_DATA",
                "PASS",
                evidence,
                "LOW",
                "Market data appears authentic",
                "Continue monitoring"
            )
    
    def audit_system_performance(self) -> AuditResult:
        """Audit real system performance vs claimed metrics"""
        print("\n⚡ AUDITING SYSTEM PERFORMANCE...")
        
        evidence = []
        
        try:
            # Test 1: Measure actual latency
            start_times = []
            end_times = []
            
            for i in range(10):
                start = time.time()
                try:
                    response = requests.get("http://localhost:8000/api/status", timeout=5)
                    end = time.time()
                    
                    if response.status_code == 200:
                        latency = (end - start) * 1000  # ms
                        start_times.append(start)
                        end_times.append(end)
                        
                        if latency > 2000:  # >2 seconds
                            evidence.append(f"🚨 HIGH LATENCY: {latency:.0f}ms (claimed <100ms)")
                        elif latency > 500:
                            evidence.append(f"⚠️ MODERATE LATENCY: {latency:.0f}ms")
                        else:
                            evidence.append(f"✅ Good latency: {latency:.0f}ms")
                except Exception as e:
                    evidence.append(f"🚨 REQUEST FAILED: {e}")
                
                time.sleep(0.1)
            
            if start_times:
                avg_latency = sum((e-s)*1000 for s,e in zip(start_times, end_times)) / len(start_times)
                evidence.append(f"Average latency: {avg_latency:.1f}ms")
                
                if avg_latency > 100:
                    evidence.append("🚨 PERFORMANCE FAKE: Actual latency > claimed 100ms")
            
            # Test 2: Check concurrent order handling
            def submit_order(i):
                try:
                    signal = {
                        "symbol": "DOGEUSD",
                        "side": "BUY",
                        "signal_strength": 0.01,
                        "urgency": "normal",
                        "strategy_id": f"perf_test_{i}",
                        "reason": f"Performance test {i}"
                    }
                    start = time.time()
                    response = requests.post("http://localhost:8000/api/signal", json=signal, timeout=10)
                    end = time.time()
                    return response.status_code == 200, (end-start)*1000
                except:
                    return False, 0
            
            # Submit 10 concurrent orders
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                futures = [executor.submit(submit_order, i) for i in range(10)]
                results = [f.result() for f in futures]
            
            success_count = sum(1 for success, _ in results if success)
            latencies = [lat for success, lat in results if success and lat > 0]
            
            evidence.append(f"Concurrent orders: {success_count}/10 successful")
            
            if success_count < 8:  # <80% success
                evidence.append("🚨 POOR CONCURRENCY: <80% success rate")
            
            if latencies:
                max_latency = max(latencies)
                evidence.append(f"Max concurrent latency: {max_latency:.1f}ms")
                
                if max_latency > 5000:  # >5 seconds
                    evidence.append("🚨 CONCURRENCY FAIL: Orders taking >5s under load")
            
        except Exception as e:
            evidence.append(f"🚨 PERFORMANCE AUDIT FAILED: {str(e)}")
        
        # Determine result
        fail_count = sum(1 for e in evidence if "🚨" in e and "FAIL" in e)
        fake_count = sum(1 for e in evidence if "🚨" in e and "FAKE" in e)
        
        if fail_count > 0 or fake_count > 0:
            return AuditResult(
                "SYSTEM_PERFORMANCE",
                "FAIL" if fail_count > 0 else "FAKE",
                evidence,
                "HIGH",
                "System performance does not match claimed metrics",
                "Optimize system performance and fix bottlenecks"
            )
        else:
            return AuditResult(
                "SYSTEM_PERFORMANCE",
                "PASS",
                evidence,
                "MEDIUM",
                "Performance meets expectations",
                "Continue monitoring"
            )
    
    def audit_risk_system(self) -> AuditResult:
        """Audit if risk system actually prevents dangerous trades"""
        print("\n🛡️ AUDITING RISK SYSTEM...")
        
        evidence = []
        
        try:
            # Test 1: Try to place oversized order
            oversized_signal = {
                "symbol": "AAPL",
                "side": "BUY", 
                "signal_strength": 1.0,  # Maximum
                "urgency": "urgent",
                "strategy_id": "risk_test_oversized",
                "reason": "Testing risk limits"
            }
            
            try:
                response = requests.post("http://localhost:8000/api/signal", 
                                       json=oversized_signal, timeout=10)
                if response.status_code == 200:
                    result = response.json()
                    if 'error' not in result and 'order_id' in result:
                        evidence.append("🚨 RISK FAIL: Oversized order accepted")
                    else:
                        evidence.append("✅ Risk system rejected oversized order")
                else:
                    evidence.append("⚠️ Could not test oversized order")
            except Exception as e:
                evidence.append(f"⚠️ Risk test failed: {e}")
            
            # Test 2: Try rapid-fire orders (position concentration)
            rapid_orders = 0
            for i in range(5):
                try:
                    signal = {
                        "symbol": "AAPL",
                        "side": "BUY",
                        "signal_strength": 0.5,
                        "urgency": "normal",
                        "strategy_id": f"risk_test_rapid_{i}",
                        "reason": f"Rapid test {i}"
                    }
                    response = requests.post("http://localhost:8000/api/signal", 
                                           json=signal, timeout=5)
                    if response.status_code == 200:
                        rapid_orders += 1
                except:
                    break
            
            if rapid_orders >= 5:
                evidence.append("🚨 RISK FAIL: No position concentration limits")
            elif rapid_orders > 2:
                evidence.append("⚠️ Weak position limits: Allowed 3+ orders")
            else:
                evidence.append("✅ Position concentration limits working")
            
            # Test 3: Check kill switch
            try:
                kill_response = requests.post("http://localhost:8000/api/kill", timeout=5)
                if kill_response.status_code == 200:
                    evidence.append("✅ Kill switch accessible")
                    
                    # Try to place order after kill switch
                    time.sleep(1)
                    test_signal = {
                        "symbol": "AAPL",
                        "side": "BUY",
                        "signal_strength": 0.1,
                        "urgency": "normal", 
                        "strategy_id": "kill_test",
                        "reason": "Testing kill switch"
                    }
                    
                    post_kill_response = requests.post("http://localhost:8000/api/signal",
                                                     json=test_signal, timeout=5)
                    if post_kill_response.status_code == 200:
                        result = post_kill_response.json()
                        if 'error' in result or 'kill' in str(result).lower():
                            evidence.append("✅ Kill switch blocks new orders")
                        else:
                            evidence.append("🚨 KILL SWITCH FAIL: Orders still accepted")
                    
                    # Deactivate kill switch
                    requests.post("http://localhost:8000/api/kill/deactivate", timeout=5)
                    
                else:
                    evidence.append("🚨 KILL SWITCH FAIL: Not accessible")
            except Exception as e:
                evidence.append(f"⚠️ Kill switch test failed: {e}")
            
        except Exception as e:
            evidence.append(f"🚨 RISK AUDIT FAILED: {str(e)}")
        
        # Determine result
        fail_count = sum(1 for e in evidence if "🚨" in e and "FAIL" in e)
        if fail_count > 0:
            return AuditResult(
                "RISK_SYSTEM",
                "FAIL",
                evidence,
                "CRITICAL",
                "Risk system has critical failures",
                "Fix risk limits and kill switch before live trading"
            )
        else:
            return AuditResult(
                "RISK_SYSTEM", 
                "PASS",
                evidence,
                "LOW",
                "Risk system appears functional",
                "Continue monitoring"
            )
    
    def run_full_audit(self):
        """Run complete system audit"""
        
        print(f"\n{'='*70}")
        print("🚨 STARTING DEEP SYSTEM AUDIT - FINDING ALL FAKES AND FAILS")
        print(f"{'='*70}")
        
        audit_functions = [
            self.audit_tca_authenticity,
            self.audit_order_fills,
            self.audit_market_data_authenticity,
            self.audit_system_performance,
            self.audit_risk_system
        ]
        
        for audit_func in audit_functions:
            try:
                result = audit_func()
                self.results.append(result)
                
                if result.status == "FAKE":
                    self.fake_count += 1
                elif result.status == "FAIL":
                    self.fail_count += 1
                
                if result.severity == "CRITICAL":
                    self.critical_count += 1
                    
            except Exception as e:
                error_result = AuditResult(
                    audit_func.__name__,
                    "FAIL",
                    [f"🚨 AUDIT CRASHED: {str(e)}"],
                    "CRITICAL",
                    "Audit function crashed",
                    "Fix audit system"
                )
                self.results.append(error_result)
                self.fail_count += 1
                self.critical_count += 1
        
        self.generate_audit_report()
    
    def generate_audit_report(self):
        """Generate comprehensive audit report"""
        
        print(f"\n{'='*70}")
        print("📋 DEEP AUDIT REPORT - EXPOSING ALL FAKES AND FAILS")
        print(f"{'='*70}")
        
        print(f"\n🚨 SUMMARY:")
        print(f"   Total Tests: {len(self.results)}")
        print(f"   🎭 FAKES Found: {self.fake_count}")
        print(f"   💥 FAILS Found: {self.fail_count}")
        print(f"   ⚠️ CRITICAL Issues: {self.critical_count}")
        
        if self.fake_count > 0 or self.fail_count > 0:
            print(f"\n🚨 SYSTEM NOT READY FOR REAL MONEY!")
        else:
            print(f"\n✅ System appears ready (no major fakes/fails detected)")
        
        # Detailed results
        print(f"\n{'='*70}")
        print("DETAILED AUDIT RESULTS")
        print(f"{'='*70}")
        
        for result in self.results:
            status_emoji = {
                "PASS": "✅",
                "FAIL": "💥", 
                "FAKE": "🎭",
                "UNKNOWN": "❓"
            }.get(result.status, "❓")
            
            severity_emoji = {
                "CRITICAL": "🚨",
                "HIGH": "⚠️",
                "MEDIUM": "ℹ️",
                "LOW": "✅"
            }.get(result.severity, "ℹ️")
            
            print(f"\n{status_emoji} {result.test_name}")
            print(f"   Status: {result.status} | Severity: {severity_emoji} {result.severity}")
            print(f"   Root Cause: {result.root_cause}")
            print(f"   Fix Required: {result.fix_required}")
            
            print(f"   Evidence:")
            for evidence in result.evidence:
                print(f"     • {evidence}")
        
        # Generate fix plan
        print(f"\n{'='*70}")
        print("🔧 ROOT PROBLEM FIX PLAN")
        print(f"{'='*70}")
        
        critical_issues = [r for r in self.results if r.severity == "CRITICAL"]
        high_issues = [r for r in self.results if r.severity == "HIGH"]
        
        if critical_issues:
            print(f"\n🚨 CRITICAL FIXES (DO FIRST):")
            for i, issue in enumerate(critical_issues, 1):
                print(f"   {i}. {issue.test_name}")
                print(f"      Problem: {issue.root_cause}")
                print(f"      Fix: {issue.fix_required}")
        
        if high_issues:
            print(f"\n⚠️ HIGH PRIORITY FIXES:")
            for i, issue in enumerate(high_issues, 1):
                print(f"   {i}. {issue.test_name}")
                print(f"      Problem: {issue.root_cause}")
                print(f"      Fix: {issue.fix_required}")
        
        # Overall recommendation
        print(f"\n{'='*70}")
        print("🎯 FINAL RECOMMENDATION")
        print(f"{'='*70}")
        
        if self.critical_count > 0:
            print("🚨 DO NOT DEPLOY REAL MONEY")
            print("   System has CRITICAL fakes/fails that must be fixed first")
            print("   Fix all critical issues and re-run this audit")
        elif self.fake_count > 0 or self.fail_count > 0:
            print("⚠️ PROCEED WITH EXTREME CAUTION")
            print("   System has non-critical issues but may still lose money")
            print("   Fix issues and test extensively before scaling up")
        else:
            print("✅ SYSTEM APPEARS READY")
            print("   No major fakes or fails detected")
            print("   Consider starting with small position sizes")
        
        # Save report to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = f"deep_audit_report_{timestamp}.json"
        
        report_data = {
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_tests": len(self.results),
                "fakes": self.fake_count,
                "fails": self.fail_count,
                "critical": self.critical_count
            },
            "results": [
                {
                    "test": r.test_name,
                    "status": r.status,
                    "severity": r.severity,
                    "root_cause": r.root_cause,
                    "fix_required": r.fix_required,
                    "evidence": r.evidence
                }
                for r in self.results
            ]
        }
        
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        print(f"\n📊 Full report saved to: {report_file}")


def main():
    """Run the deep audit"""
    auditor = DeepSystemAuditor()
    auditor.run_full_audit()


if __name__ == "__main__":
    main()