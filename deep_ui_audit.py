#!/usr/bin/env python3
"""
DEEP UI AUDIT - Find all fakes that need urgent fixing
Comprehensive examination of UI for hardcoded, simulated, or fake data
"""

import requests
import json
import re
import time
from datetime import datetime

def audit_ui_html_content():
    """Audit UI HTML for hardcoded fake values"""
    print("🔍 AUDITING UI HTML CONTENT FOR FAKES")
    print("=" * 60)
    
    try:
        response = requests.get("http://localhost:8080", timeout=10)
        html_content = response.text
        
        # Look for suspicious hardcoded values
        fake_patterns = [
            (r'\b100\.0\b', "Hardcoded 100.0 values"),
            (r'\b10\.0\b', "Hardcoded 10.0 values"),
            (r'SIMULATED', "Simulated data markers"),
            (r'mock|fake|test|dummy', "Mock/fake/test data"),
            (r'\$1000|\$10000', "Hardcoded dollar amounts"),
            (r'example\.com', "Fake URLs"),
            (r'lorem ipsum', "Placeholder text"),
            (r'placeholder.*data', "Placeholder data"),
            (r'demo.*account', "Demo account references"),
            (r'sample.*order', "Sample order data")
        ]
        
        found_issues = []
        for pattern, description in fake_patterns:
            matches = re.findall(pattern, html_content, re.IGNORECASE)
            if matches:
                found_issues.append((description, matches[:5]))  # First 5 matches
        
        if found_issues:
            print("❌ FAKE DATA FOUND IN UI HTML:")
            for description, matches in found_issues:
                print(f"   🚨 {description}: {matches}")
        else:
            print("✅ No obvious fake patterns in HTML")
        
        return found_issues
        
    except Exception as e:
        print(f"❌ HTML audit failed: {e}")
        return []

def audit_dashboard_data():
    """Audit dashboard data for fake statistics"""
    print("\n🔍 AUDITING DASHBOARD DATA FOR FAKES")
    print("=" * 60)
    
    endpoints_to_check = [
        "/api/dashboard-data",
        "/api/chart-data/AAPL",
        "/api/chart-data/DOGEUSD", 
        "/api/stats",
        "/api/overview"
    ]
    
    found_fakes = []
    
    for endpoint in endpoints_to_check:
        try:
            response = requests.get(f"http://localhost:8080{endpoint}", timeout=5)
            if response.status_code == 200:
                data = response.json()
                
                # Check for suspicious patterns
                data_str = json.dumps(data)
                
                # Look for obvious fake patterns
                suspicious_patterns = [
                    (r'"value":\s*100', "Round 100 values"),
                    (r'"price":\s*10\.0', "Hardcoded 10.0 prices"),
                    (r'"volume":\s*1000', "Round 1000 volumes"),
                    (r'"profit":\s*[0-9]+\.00', "Suspiciously round profits"),
                    (r'2020-01-01', "Fake timestamps"),
                    (r'fake|mock|test|sample|demo', "Test data markers")
                ]
                
                for pattern, description in suspicious_patterns:
                    if re.search(pattern, data_str, re.IGNORECASE):
                        found_fakes.append(f"{endpoint}: {description}")
                
                # Check for identical repeated values (sign of hardcoding)
                if isinstance(data, dict):
                    for key, value in data.items():
                        if isinstance(value, list) and len(value) > 3:
                            # Check if all values are identical
                            if len(set(str(v) for v in value)) == 1:
                                found_fakes.append(f"{endpoint}: {key} has identical values: {value[0]}")
                
                print(f"✅ {endpoint}: Available, checking data...")
                
            else:
                print(f"ℹ️  {endpoint}: Not available ({response.status_code})")
                
        except Exception as e:
            print(f"ℹ️  {endpoint}: Error ({e})")
    
    if found_fakes:
        print("\n❌ FAKE DATA FOUND IN DASHBOARD:")
        for fake in found_fakes:
            print(f"   🚨 {fake}")
    else:
        print("\n✅ No obvious fake patterns in dashboard data")
    
    return found_fakes

def audit_chart_data():
    """Audit chart data for fake prices and volumes"""
    print("\n🔍 AUDITING CHART DATA FOR FAKES")
    print("=" * 60)
    
    symbols = ["AAPL", "DOGEUSD", "SPY", "NVDA"]
    found_fakes = []
    
    for symbol in symbols:
        try:
            response = requests.get(f"http://localhost:8080/api/chart-data/{symbol}", timeout=5)
            if response.status_code == 200:
                data = response.json()
                
                # Check for obvious fake chart data
                if 'prices' in data:
                    prices = data['prices']
                    if len(prices) > 5:
                        # Check if all prices are identical
                        if len(set(prices)) == 1:
                            found_fakes.append(f"{symbol}: All prices identical: {prices[0]}")
                        
                        # Check for suspicious round numbers
                        round_prices = [p for p in prices if p % 10 == 0]
                        if len(round_prices) / len(prices) > 0.8:
                            found_fakes.append(f"{symbol}: {len(round_prices)}/{len(prices)} prices are round numbers")
                        
                        # Check for unrealistic price patterns
                        if all(p == 100.0 for p in prices):
                            found_fakes.append(f"{symbol}: All prices hardcoded to 100.0")
                        if all(p == 10.0 for p in prices):
                            found_fakes.append(f"{symbol}: All prices hardcoded to 10.0")
                
                # Check volumes
                if 'volumes' in data:
                    volumes = data['volumes']
                    if len(volumes) > 5 and len(set(volumes)) == 1:
                        found_fakes.append(f"{symbol}: All volumes identical: {volumes[0]}")
                
                print(f"✅ {symbol}: Chart data checked")
                
            else:
                print(f"ℹ️  {symbol}: Chart not available ({response.status_code})")
                
        except Exception as e:
            print(f"ℹ️  {symbol}: Chart error ({e})")
    
    if found_fakes:
        print("\n❌ FAKE CHART DATA FOUND:")
        for fake in found_fakes:
            print(f"   🚨 {fake}")
    else:
        print("\n✅ No obvious fake patterns in chart data")
    
    return found_fakes

def audit_order_execution_interface():
    """Audit algorithm execution interface for fake examples"""
    print("\n🔍 AUDITING ALGORITHM EXECUTION INTERFACE")
    print("=" * 60)
    
    try:
        response = requests.get("http://localhost:8080/algo-execution", timeout=10)
        html_content = response.text
        
        # Look for hardcoded example values in form fields
        fake_patterns = [
            (r'value="AAPL"', "Hardcoded AAPL symbol"),
            (r'value="100"', "Hardcoded quantity 100"),
            (r'value="0\.5"', "Hardcoded signal strength 0.5"),
            (r'placeholder="[^"]*example[^"]*"', "Example placeholders"),
            (r'Test.*Strategy', "Test strategy names"),
            (r'Demo.*Account', "Demo account references")
        ]
        
        found_issues = []
        for pattern, description in fake_patterns:
            if re.search(pattern, html_content, re.IGNORECASE):
                found_issues.append(description)
        
        if found_issues:
            print("❌ FAKE EXAMPLES IN ALGO INTERFACE:")
            for issue in found_issues:
                print(f"   🚨 {issue}")
        else:
            print("✅ No obvious fake examples in algo interface")
        
        return found_issues
        
    except Exception as e:
        print(f"❌ Algo interface audit failed: {e}")
        return []

def audit_live_data_vs_static():
    """Check if displayed data is live or static/fake"""
    print("\n🔍 AUDITING LIVE VS STATIC DATA")
    print("=" * 60)
    
    # Take two snapshots 10 seconds apart
    print("Taking first snapshot...")
    try:
        snap1 = requests.get("http://localhost:8080/api/dashboard-data", timeout=5).json()
    except:
        snap1 = {}
    
    print("Waiting 10 seconds...")
    time.sleep(10)
    
    print("Taking second snapshot...")
    try:
        snap2 = requests.get("http://localhost:8080/api/dashboard-data", timeout=5).json()
    except:
        snap2 = {}
    
    # Compare snapshots
    differences = []
    if snap1 and snap2:
        for key in snap1.keys():
            if key in snap2:
                if snap1[key] != snap2[key]:
                    differences.append(f"{key}: {snap1[key]} -> {snap2[key]}")
        
        if differences:
            print("✅ Data is changing (appears live):")
            for diff in differences[:5]:  # Show first 5 changes
                print(f"   📊 {diff}")
        else:
            print("⚠️  Data appears static (no changes in 10 seconds)")
            print("   🚨 This could indicate fake/cached data")
    else:
        print("ℹ️  Could not compare snapshots")
    
    return len(differences) == 0  # True if no changes (potentially fake)

def audit_performance_metrics():
    """Audit performance metrics for unrealistic values"""
    print("\n🔍 AUDITING PERFORMANCE METRICS FOR FAKES")
    print("=" * 60)
    
    try:
        response = requests.get("http://localhost:8000/api/status", timeout=5)
        data = response.json()
        
        metrics = data.get('metrics', {})
        found_fakes = []
        
        # Check for suspiciously perfect metrics
        if 'fill_rate' in metrics:
            fill_rate = metrics['fill_rate']
            if fill_rate in ["100%", "100.0%", "0%", "0.0%"]:
                found_fakes.append(f"Fill rate suspiciously perfect: {fill_rate}")
        
        if 'total_volume' in metrics:
            volume = metrics['total_volume']
            if isinstance(volume, (int, float)) and volume % 1000 == 0:
                found_fakes.append(f"Volume suspiciously round: {volume}")
        
        # Check for fake buying power
        if 'buying_power' in metrics:
            bp = metrics['buying_power']
            if isinstance(bp, (int, float)):
                if bp == 100000 or bp == 1000000:
                    found_fakes.append(f"Buying power looks fake: ${bp:,.2f}")
        
        if found_fakes:
            print("❌ FAKE PERFORMANCE METRICS:")
            for fake in found_fakes:
                print(f"   🚨 {fake}")
        else:
            print("✅ Performance metrics appear realistic")
        
        return found_fakes
        
    except Exception as e:
        print(f"❌ Performance metrics audit failed: {e}")
        return []

def audit_timestamp_authenticity():
    """Check if timestamps are real or fake"""
    print("\n🔍 AUDITING TIMESTAMP AUTHENTICITY")
    print("=" * 60)
    
    try:
        response = requests.get("http://localhost:8000/api/status", timeout=5)
        data = response.json()
        
        server_time = data.get('server_time')
        if server_time:
            # Parse server time
            try:
                server_dt = datetime.fromisoformat(server_time.replace('Z', '+00:00'))
                current_dt = datetime.now().astimezone()
                
                time_diff = abs((current_dt - server_dt).total_seconds())
                
                if time_diff < 60:  # Within 1 minute
                    print(f"✅ Server timestamp appears real: {server_time}")
                    print(f"   Time difference: {time_diff:.1f} seconds")
                else:
                    print(f"⚠️  Server timestamp may be fake: {server_time}")
                    print(f"   Time difference: {time_diff:.1f} seconds")
                    return True
                    
            except Exception as e:
                print(f"❌ Could not parse timestamp: {e}")
                return True
        else:
            print("⚠️  No server timestamp found")
            return True
        
        return False
        
    except Exception as e:
        print(f"❌ Timestamp audit failed: {e}")
        return True

def main():
    print("🚨 DEEP UI AUDIT - FINDING URGENT FAKES")
    print("=" * 80)
    print("Conducting comprehensive audit of UI for fake data that needs fixing...")
    
    # Run all audits
    html_fakes = audit_ui_html_content()
    dashboard_fakes = audit_dashboard_data()
    chart_fakes = audit_chart_data()
    algo_fakes = audit_order_execution_interface()
    static_data = audit_live_data_vs_static()
    metric_fakes = audit_performance_metrics()
    fake_timestamps = audit_timestamp_authenticity()
    
    # Compile urgent issues
    urgent_issues = []
    
    if html_fakes:
        urgent_issues.extend([f"HTML: {desc}" for desc, _ in html_fakes])
    
    if dashboard_fakes:
        urgent_issues.extend([f"Dashboard: {fake}" for fake in dashboard_fakes])
    
    if chart_fakes:
        urgent_issues.extend([f"Charts: {fake}" for fake in chart_fakes])
    
    if algo_fakes:
        urgent_issues.extend([f"Algo Interface: {fake}" for fake in algo_fakes])
    
    if static_data:
        urgent_issues.append("Data appears static/cached instead of live")
    
    if metric_fakes:
        urgent_issues.extend([f"Metrics: {fake}" for fake in metric_fakes])
    
    if fake_timestamps:
        urgent_issues.append("Server timestamps appear fake/incorrect")
    
    # Final report
    print("\n" + "=" * 80)
    print("🚨 URGENT FAKE ISSUES REQUIRING IMMEDIATE FIXING:")
    print("=" * 80)
    
    if urgent_issues:
        print(f"Found {len(urgent_issues)} critical fake data issues:")
        for i, issue in enumerate(urgent_issues, 1):
            print(f"{i:2}. 🚨 {issue}")
        
        print("\n💀 CRITICAL: These fakes could cause serious issues in live trading!")
        print("🔧 RECOMMENDATION: Fix these immediately before any real money usage")
        
    else:
        print("✅ NO URGENT FAKE DATA ISSUES FOUND!")
        print("🎯 UI appears to be using authentic, live data")
        print("✅ System appears ready for real trading")
    
    return urgent_issues

if __name__ == "__main__":
    urgent_fakes = main()
    exit(len(urgent_fakes))  # Exit code = number of issues found