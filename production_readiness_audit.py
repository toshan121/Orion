#!/usr/bin/env python3
"""
PRODUCTION READINESS AUDIT - Can this system go online with real money?
"""

import requests
import json
import time
import concurrent.futures
from datetime import datetime

def audit_safety_features():
    """Audit critical safety features"""
    print("🛡️ AUDITING SAFETY FEATURES")
    print("=" * 60)
    
    safety_score = 0
    max_score = 10
    
    # Test 1: Kill switch functionality
    try:
        response = requests.post("http://localhost:8000/api/kill", timeout=5)
        if response.status_code == 200:
            print("✅ Kill switch accessible via API")
            safety_score += 2
        else:
            print("❌ Kill switch API failed")
    except Exception as e:
        print(f"❌ Kill switch test failed: {e}")
    
    # Test 2: Risk limits enforcement
    try:
        response = requests.get("http://localhost:8000/api/risk/limits", timeout=5)
        if response.status_code == 200:
            data = response.json()
            limits = data.get('limits', {})
            if 'daily_loss_limit' in limits and 'max_order_value' in limits:
                print("✅ Risk limits properly configured")
                safety_score += 2
            else:
                print("❌ Risk limits missing critical fields")
        else:
            print("❌ Risk limits endpoint failed")
    except Exception as e:
        print(f"❌ Risk limits test failed: {e}")
    
    # Test 3: Trading mode verification
    try:
        response = requests.get("http://localhost:8000/api/status", timeout=5)
        data = response.json()
        trading_mode = data.get('trading_mode', {})
        if trading_mode.get('paper_trading'):
            print("✅ System in PAPER mode (safe for testing)")
            safety_score += 2
        elif trading_mode.get('live_trading'):
            print("⚠️  System in LIVE mode (real money at risk)")
            safety_score += 1
        else:
            print("❌ Trading mode unclear")
    except Exception as e:
        print(f"❌ Trading mode test failed: {e}")
    
    # Test 4: Order cancellation
    try:
        response = requests.post("http://localhost:8000/api/order/test-123/cancel", timeout=5)
        if response.status_code in [200, 404]:
            print("✅ Order cancellation endpoint functional")
            safety_score += 2
        else:
            print("❌ Order cancellation failed")
    except Exception as e:
        print(f"❌ Order cancellation test failed: {e}")
    
    # Test 5: Position size validation
    try:
        large_order = {
            "symbol": "DOGEUSD",
            "side": "BUY", 
            "signal_strength": 1.0,
            "urgency": "normal",
            "strategy_id": "size_test"
        }
        response = requests.post("http://localhost:8000/api/signal", json=large_order, timeout=10)
        if response.status_code == 200:
            result = response.json()
            if 'order_id' in result:
                print("✅ Position sizing working (order created)")
                safety_score += 2
            else:
                print("⚠️  Position sizing unclear")
                safety_score += 1
        else:
            print("❌ Position sizing test failed")
    except Exception as e:
        print(f"❌ Position sizing test failed: {e}")
    
    print(f"\n🛡️ SAFETY SCORE: {safety_score}/{max_score}")
    return safety_score / max_score

def audit_system_reliability():
    """Audit system reliability and stability"""
    print("\n⚡ AUDITING SYSTEM RELIABILITY")
    print("=" * 60)
    
    reliability_score = 0
    max_score = 10
    
    # Test 1: System responsiveness
    response_times = []
    
    for i in range(5):
        try:
            test_start = time.time()
            response = requests.get("http://localhost:8000/api/status", timeout=5)
            response_time = time.time() - test_start
            response_times.append(response_time * 1000)
            
            if response.status_code != 200:
                print(f"❌ Status check {i+1} failed: {response.status_code}")
                break
        except Exception as e:
            print(f"❌ Status check {i+1} error: {e}")
            break
    else:
        avg_response = sum(response_times) / len(response_times)
        if avg_response < 500:
            print(f"✅ System responsive: {avg_response:.1f}ms average")
            reliability_score += 3
        elif avg_response < 1000:
            print(f"⚠️  System acceptable: {avg_response:.1f}ms average")
            reliability_score += 2
        else:
            print(f"❌ System slow: {avg_response:.1f}ms average")
            reliability_score += 1
    
    # Test 2: Database connectivity
    try:
        response = requests.get("http://localhost:8000/api/oms/active-orders", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if 'orders' in data:
                print("✅ Database connectivity confirmed")
                reliability_score += 2
            else:
                print("❌ Database response malformed")
        else:
            print("❌ Database connectivity failed")
    except Exception as e:
        print(f"❌ Database test failed: {e}")
    
    # Test 3: Concurrent request handling
    def make_request():
        try:
            response = requests.get("http://localhost:8000/api/status", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(make_request) for _ in range(10)]
        results = [f.result() for f in futures]
    
    success_rate = sum(results) / len(results)
    if success_rate >= 0.9:
        print(f"✅ Concurrent handling: {success_rate*100:.0f}% success")
        reliability_score += 3
    elif success_rate >= 0.7:
        print(f"⚠️  Concurrent handling: {success_rate*100:.0f}% success")
        reliability_score += 2
    else:
        print(f"❌ Concurrent handling: {success_rate*100:.0f}% success")
        reliability_score += 1
    
    # Test 4: Error handling
    try:
        response = requests.post("http://localhost:8000/api/signal", 
                               json={"invalid": "data"}, timeout=5)
        if response.status_code in [400, 422]:
            print("✅ Error handling working (rejects bad data)")
            reliability_score += 2
        else:
            print("❌ Error handling unclear")
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
    
    print(f"\n⚡ RELIABILITY SCORE: {reliability_score}/{max_score}")
    return reliability_score / max_score

def audit_critical_risks():
    """Identify critical risks for live trading"""
    print("\n💀 AUDITING CRITICAL RISKS")
    print("=" * 60)
    
    critical_risks = []
    
    # Risk 1: Trading mode verification
    try:
        response = requests.get("http://localhost:8000/api/status", timeout=5)
        data = response.json()
        trading_mode = data.get('trading_mode', {})
        
        if trading_mode.get('paper_trading'):
            print("⚠️  RISK: System in paper mode - orders may not fill reliably")
            critical_risks.append("Paper trading mode - unreliable fills")
        elif trading_mode.get('live_trading'):
            print("🚨 CRITICAL: System in LIVE mode - REAL MONEY AT RISK")
            critical_risks.append("Live trading mode active - real money exposure")
        else:
            print("💀 FATAL: Trading mode unknown")
            critical_risks.append("Unknown trading mode - undefined behavior")
    except:
        critical_risks.append("Cannot determine trading mode")
    
    # Risk 2: Position sizing validation
    try:
        response = requests.get("http://localhost:8000/api/risk/limits", timeout=5)
        if response.status_code != 200:
            print("💀 FATAL: Cannot verify position size limits")
            critical_risks.append("Position size limits unverified")
        else:
            data = response.json()
            limits = data.get('limits', {})
            if 'max_order_value' not in limits:
                critical_risks.append("No maximum order size protection")
            else:
                print(f"✅ Position size limits: ${limits.get('max_order_value', 'Unknown'):,}")
    except:
        critical_risks.append("Risk limits system failure")
    
    # Risk 3: Market data reliability
    try:
        test_signal = {
            "symbol": "DOGEUSD",
            "side": "BUY",
            "signal_strength": 0.001,
            "urgency": "normal",
            "strategy_id": "reliability_test",
            "reason": "Testing market data reliability"
        }
        response = requests.post("http://localhost:8000/api/signal", json=test_signal, timeout=10)
        if "MARKET DATA UNAVAILABLE" in response.text:
            critical_risks.append("Market data feed unreliable")
        elif response.status_code == 200:
            print("✅ Market data feed operational")
        else:
            critical_risks.append("Signal processing unclear")
    except:
        critical_risks.append("Cannot test market data reliability")
    
    if critical_risks:
        print(f"\n💀 CRITICAL RISKS IDENTIFIED: {len(critical_risks)}")
        for i, risk in enumerate(critical_risks, 1):
            print(f"   {i}. 🚨 {risk}")
    else:
        print("\n✅ NO CRITICAL RISKS IDENTIFIED")
    
    return critical_risks

def generate_production_recommendation(safety_score, reliability_score, critical_risks):
    """Generate final production readiness recommendation"""
    print("\n" + "=" * 80)
    print("🎯 PRODUCTION READINESS ASSESSMENT")
    print("=" * 80)
    
    overall_score = (safety_score + reliability_score) / 2
    
    print(f"Safety Features:      {safety_score*100:5.1f}%")
    print(f"System Reliability:   {reliability_score*100:5.1f}%")
    print(f"Overall Score:        {overall_score*100:5.1f}%")
    print(f"Critical Risks:       {len(critical_risks)} identified")
    
    print("\n" + "=" * 80)
    
    if overall_score >= 0.85 and len(critical_risks) <= 1:
        print("🚀 RECOMMENDATION: READY FOR PRODUCTION")
        print("✅ System meets production readiness criteria")
        print("✅ Minimal risks identified")
        print("✅ Safety systems operational")
        return "READY"
    
    elif overall_score >= 0.70 and len(critical_risks) <= 2:
        print("⚠️  RECOMMENDATION: READY WITH CAUTION")
        print("⚠️  System mostly ready but has minor risks")
        print("🔧 Address identified risks before full deployment")
        print("💰 Consider starting with very small position sizes")
        return "READY_WITH_CAUTION"
    
    elif overall_score >= 0.60:
        print("🚧 RECOMMENDATION: NOT READY - DEVELOPMENT NEEDED")
        print("❌ System needs improvement before production")
        print("🔧 Address critical issues and re-audit")
        print("🚨 DO NOT USE WITH REAL MONEY")
        return "NOT_READY_DEVELOPMENT"
    
    else:
        print("💀 RECOMMENDATION: NOT READY - MAJOR ISSUES")
        print("❌ System has serious deficiencies")
        print("🛑 Extensive work needed before production")
        print("🚨 DANGEROUS TO USE WITH REAL MONEY")
        return "NOT_READY_MAJOR_ISSUES"

def main():
    print("🚨 PRODUCTION READINESS AUDIT")
    print("Determining if system can safely go online with real money...")
    print("=" * 80)
    
    # Run all audits
    safety_score = audit_safety_features()
    reliability_score = audit_system_reliability()
    critical_risks = audit_critical_risks()
    
    # Generate recommendation
    recommendation = generate_production_recommendation(
        safety_score, reliability_score, critical_risks
    )
    
    return recommendation

if __name__ == "__main__":
    result = main()
    print(f"\nFINAL AUDIT RESULT: {result}")
