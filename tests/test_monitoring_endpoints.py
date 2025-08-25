#!/usr/bin/env python3
"""
TEST MONITORING SERVICE ENDPOINTS
Verifies all Monitoring Service endpoints work correctly with real system data
"""

import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

BASE_URL = "http://localhost:8000"

class MonitoringEndpointTest:
    def __init__(self):
        self.results = {}
        self.failures = []
        
    def test_system_health(self) -> bool:
        """Test GET /api/monitoring/health"""
        print("\n1. Testing System Health endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitoring/health", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['overall_status', 'external_dependencies', 'internal_components', 'summary', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            overall = data['overall_status']
            dependencies = data['external_dependencies']
            components = data['internal_components']
            summary = data['summary']
            
            print(f"  ✅ Overall status: {overall}")
            print(f"  ✅ Healthy dependencies: {summary['healthy_dependencies']}/{summary['total_dependencies']}")
            print(f"  ✅ Healthy components: {summary['healthy_components']}/{summary['total_components']}")
            
            # Show dependency health
            print(f"  📊 External dependencies:")
            for dep, status in dependencies.items():
                health = status.get('status', 'unknown')
                emoji = "✅" if health == "healthy" else "❌" if health == "unhealthy" else "⚠️"
                print(f"    {emoji} {dep}: {health}")
                if 'buying_power' in status:
                    print(f"      Buying power: ${status['buying_power']:,.2f}")
            
            # Show component health
            print(f"  📊 Internal components:")
            for comp, status in components.items():
                health = status.get('status', 'unknown')
                emoji = "✅" if health == "healthy" else "❌"
                class_name = status.get('class', 'N/A')
                print(f"    {emoji} {comp}: {health} ({class_name})")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_system_metrics(self) -> bool:
        """Test GET /api/monitoring/metrics"""
        print("\n2. Testing System Metrics endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitoring/metrics", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            
            # Handle case where psutil is not available
            if 'error' in data and 'psutil not available' in data['error']:
                print(f"  ⚠️  psutil not available - showing basic metrics")
                basic = data.get('basic_metrics', {})
                print(f"  ✅ Database connected: {basic.get('database_connected', False)}")
                print(f"  ✅ Server running: {basic.get('server_running', False)}")
                return True
            
            required_fields = ['system_metrics', 'process_metrics', 'database_metrics', 'trading_metrics', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            system = data['system_metrics']
            process = data['process_metrics']
            database = data['database_metrics']
            trading = data['trading_metrics']
            
            print(f"  ✅ CPU usage: {system['cpu_percent']:.1f}%")
            print(f"  ✅ Memory usage: {system['memory_percent']:.1f}%")
            print(f"  ✅ Disk usage: {system['disk_percent']:.1f}%")
            print(f"  ✅ Process CPU: {process['cpu_percent']:.1f}%")
            print(f"  ✅ Process memory: {process['memory_mb']:.1f} MB")
            print(f"  ✅ Process threads: {process['threads']}")
            print(f"  ✅ Uptime: {process['uptime_seconds']:.0f} seconds")
            
            # Database metrics
            if 'error' not in database:
                print(f"  📊 Database metrics:")
                print(f"    - Total orders: {database.get('total_orders', 0):,}")
                print(f"    - TCA records: {database.get('total_tca_records', 0):,}")
                print(f"    - Orders today: {database.get('orders_today', 0)}")
                print(f"    - Connection: {database.get('connection_status', 'unknown')}")
            
            # Trading metrics
            if 'error' not in trading:
                print(f"  📊 Trading metrics:")
                print(f"    - Active positions: {trading.get('active_positions', 0)}")
                print(f"    - Buying power: ${trading.get('buying_power', 0):,.2f}")
                print(f"    - Portfolio value: ${trading.get('portfolio_value', 0):,.2f}")
                print(f"    - Daily P&L: ${trading.get('daily_pnl', 0):,.2f}")
                print(f"    - Orders monitored: {trading.get('active_orders_monitored', 0)}")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_system_logs(self) -> bool:
        """Test GET /api/monitoring/logs"""
        print("\n3. Testing System Logs endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitoring/logs", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['recent_logs', 'recent_alerts', 'log_summary', 'alert_summary', 'totals', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            logs = data['recent_logs']
            alerts = data['recent_alerts']
            log_summary = data['log_summary']
            alert_summary = data['alert_summary']
            totals = data['totals']
            
            print(f"  ✅ Logs (24h): {totals['logs_24h']}")
            print(f"  ✅ Alerts (24h): {totals['alerts_24h']}")
            print(f"  ✅ Unacknowledged alerts: {totals['unacknowledged_alerts']}")
            
            # Show log breakdown
            print(f"  📊 Log levels:")
            for level, count in log_summary.items():
                if count > 0:
                    print(f"    - {level}: {count}")
            
            # Show alert breakdown
            if any(count > 0 for count in alert_summary.values()):
                print(f"  📊 Alert severity:")
                for severity, count in alert_summary.items():
                    if count > 0:
                        print(f"    - {severity}: {count}")
            
            # Show recent logs
            if logs:
                print(f"  📊 Recent logs:")
                for log in logs[:3]:  # Show first 3
                    level = log.get('level', 'INFO')
                    component = log.get('component', 'system')
                    message = log.get('message', '')[:50] + '...' if len(log.get('message', '')) > 50 else log.get('message', '')
                    print(f"    - [{level}] {component}: {message}")
            
            # Show recent alerts
            if alerts:
                print(f"  📊 Recent alerts:")
                for alert in alerts[:3]:  # Show first 3
                    severity = alert.get('severity', 'LOW')
                    alert_type = alert.get('type', 'system')
                    message = alert.get('message', '')[:50] + '...' if len(alert.get('message', '')) > 50 else alert.get('message', '')
                    ack = "✅" if alert.get('acknowledged', False) else "❌"
                    print(f"    - [{severity}] {alert_type}: {message} (Ack: {ack})")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def test_monitoring_rules(self) -> bool:
        """Test GET /api/monitoring/rules"""
        print("\n4. Testing Monitoring Rules endpoint...")
        try:
            response = requests.get(f"{BASE_URL}/api/monitoring/rules", timeout=15)
            if response.status_code != 200:
                print(f"  ❌ Status: {response.status_code}")
                return False
                
            data = response.json()
            required_fields = ['monitoring_rules', 'recent_violations', 'summary', 'rule_categories', 'timestamp']
            for field in required_fields:
                if field not in data:
                    print(f"  ❌ Missing field: {field}")
                    return False
            
            rules = data['monitoring_rules']
            violations = data['recent_violations']
            summary = data['summary']
            categories = data['rule_categories']
            
            print(f"  ✅ Total rules: {summary['total_rules']}")
            print(f"  ✅ Active rules: {summary['active_rules']}")
            print(f"  ✅ Rules in breach: {summary['rules_in_breach']}")
            print(f"  ✅ Violations (7d): {summary['violations_7d']}")
            print(f"  ✅ Rule categories: {', '.join(categories)}")
            
            # Show rule status
            print(f"  📊 Rule status:")
            for rule in rules:
                rule_id = rule.get('rule_id', 'unknown')
                name = rule.get('name', 'Unknown')
                status = rule.get('status', 'UNKNOWN')
                current = rule.get('current_value', 'N/A')
                threshold = rule.get('threshold', 'N/A')
                enabled = rule.get('enabled', False)
                
                status_emoji = {
                    'OK': '✅',
                    'WARNING': '⚠️',
                    'BREACH': '❌',
                    'ACTIVE': '🔴',
                    'INACTIVE': '⚪'
                }.get(status, '❓')
                
                enabled_str = "✅" if enabled else "❌"
                print(f"    {status_emoji} {name}: {status} (Current: {current}, Threshold: {threshold}) [Enabled: {enabled_str}]")
            
            # Show recent violations
            if violations:
                print(f"  📊 Recent violations:")
                for violation in violations[:3]:  # Show first 3
                    rule_id = violation.get('rule_id', 'unknown')
                    timestamp = violation.get('timestamp', 'unknown')
                    print(f"    - {rule_id} at {timestamp}")
            else:
                print(f"  ✅ No recent rule violations")
            
            return True
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all Monitoring Service endpoint tests"""
        print("\n" + "="*60)
        print("MONITORING SERVICE ENDPOINT TESTING")
        print("="*60)
        print("Note: All data is from real system state and metrics")
        
        tests = [
            ("System Health", self.test_system_health),
            ("System Metrics", self.test_system_metrics),
            ("System Logs", self.test_system_logs),
            ("Monitoring Rules", self.test_monitoring_rules)
        ]
        
        passed = 0
        total = len(tests)
        
        for test_name, test_func in tests:
            try:
                success = test_func()
                self.results[test_name] = success
                if success:
                    passed += 1
            except Exception as e:
                print(f"\n❌ {test_name} crashed: {e}")
                self.results[test_name] = False
        
        print(f"\n" + "="*60)
        print("MONITORING SERVICE TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:.<30} {status}")
        
        print("="*60)
        print(f"RESULTS: {passed}/{total} Monitoring Service endpoints working")
        
        success = passed == total
        if success:
            print("\n✅ ALL MONITORING SERVICE ENDPOINTS WORKING")
        else:
            print(f"\n❌ {total - passed} MONITORING SERVICE ENDPOINTS FAILED")
        
        return success

def main():
    """Run Monitoring Service endpoint tests"""
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/api/status", timeout=5)
        if response.status_code != 200:
            print("❌ Trading server not responding.")
            return 1
    except:
        print("❌ Trading server not running.")
        return 1
    
    print("🚀 Testing Monitoring Service endpoints...")
    test = MonitoringEndpointTest()
    success = test.run_all_tests()
    
    return 0 if success else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())