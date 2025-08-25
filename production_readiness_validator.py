#!/usr/bin/env python3
"""
PRODUCTION READINESS VALIDATOR
Comprehensive validation that all features are ready for production deployment.
"""

import os
import time
import json
import requests
from datetime import datetime

class ProductionReadinessValidator:
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.webapp_url = "http://localhost:8080"
        self.validation_results = {}
        self.critical_issues = []
        self.warnings = []
        self.passed_checks = []
        
    def log_result(self, check_name, status, details, severity='info'):
        """Log a validation result"""
        result = {
            'check': check_name,
            'status': status,
            'details': details,
            'timestamp': datetime.now().isoformat(),
            'severity': severity
        }
        
        self.validation_results[check_name] = result
        
        if status == 'PASS':
            self.passed_checks.append(check_name)
            print(f"✅ {check_name}: PASSED")
        elif status == 'FAIL' and severity == 'critical':
            self.critical_issues.append(result)
            print(f"🚨 {check_name}: FAILED (CRITICAL) - {details}")
        elif status == 'FAIL':
            self.warnings.append(result)
            print(f"⚠️ {check_name}: FAILED (WARNING) - {details}")
        else:
            print(f"ℹ️ {check_name}: {status} - {details}")
    
    def validate_core_services(self):
        """Validate core services are running and healthy"""
        print("\n🔍 VALIDATING CORE SERVICES")
        print("="*40)
        
        # Check main trading server
        try:
            response = requests.get(f"{self.base_url}/api/system/health", timeout=10)
            if response.status_code == 200:
                health_data = response.json()
                if health_data.get('status') == 'healthy':
                    self.log_result('main_server_health', 'PASS', 'Main trading server is healthy')
                else:
                    self.log_result('main_server_health', 'FAIL', 'Main server reports unhealthy status', 'critical')
            else:
                self.log_result('main_server_health', 'FAIL', f'Health endpoint returned {response.status_code}', 'critical')
        except Exception as e:
            self.log_result('main_server_health', 'FAIL', f'Cannot connect to main server: {e}', 'critical')
        
        # Check webapp
        try:
            response = requests.get(f"{self.webapp_url}/", timeout=10)
            if response.status_code == 200:
                self.log_result('webapp_accessible', 'PASS', 'Web application is accessible')
            else:
                self.log_result('webapp_accessible', 'FAIL', f'Webapp returned {response.status_code}')
        except Exception as e:
            self.log_result('webapp_accessible', 'FAIL', f'Cannot access webapp: {e}')
    
    def validate_trading_functionality(self):
        """Validate core trading functionality"""
        print("\n🔍 VALIDATING TRADING FUNCTIONALITY") 
        print("="*40)
        
        # Test signal processing endpoint
        try:
            test_signal = {
                "symbol": "DOGEUSD",
                "side": "BUY", 
                "signal_strength": 0.1,  # Small test
                "urgency": "patient",
                "strategy_id": f"production_validation_{int(time.time())}"
            }
            
            response = requests.post(f"{self.base_url}/api/signal", json=test_signal, timeout=30)
            if response.status_code == 200:
                result = response.json()
                if 'error' not in result:
                    self.log_result('signal_processing', 'PASS', 'Signal processing endpoint working')
                    
                    # Clean up test order if created
                    if 'alpaca_id' in result:
                        try:
                            from alpaca.trading.client import TradingClient
                            alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
                            alpaca.cancel_order_by_id(result['alpaca_id'])
                        except:
                            pass
                else:
                    self.log_result('signal_processing', 'FAIL', f'Signal processing error: {result["error"]}')
            else:
                self.log_result('signal_processing', 'FAIL', f'Signal endpoint returned {response.status_code}', 'critical')
                
        except Exception as e:
            self.log_result('signal_processing', 'FAIL', f'Signal processing test failed: {e}', 'critical')
    
    def validate_risk_management(self):
        """Validate risk management features"""
        print("\n🔍 VALIDATING RISK MANAGEMENT")
        print("="*40)
        
        # Test kill switch functionality
        try:
            # Activate kill switch
            kill_response = requests.post(f"{self.base_url}/api/kill", timeout=10)
            if kill_response.status_code == 200:
                # Try to place order with kill switch active
                test_signal = {
                    "symbol": "DOGEUSD", "side": "BUY", "signal_strength": 0.1,
                    "urgency": "normal", "strategy_id": f"kill_switch_test_{int(time.time())}"
                }
                
                signal_response = requests.post(f"{self.base_url}/api/signal", json=test_signal, timeout=10)
                if signal_response.status_code == 200:
                    result = signal_response.json()
                    if 'error' in result and 'kill' in result['error'].lower():
                        self.log_result('kill_switch', 'PASS', 'Kill switch properly blocks orders')
                    elif 'alpaca_id' in result:
                        # Order was placed - kill switch failed!
                        self.log_result('kill_switch', 'FAIL', 'Kill switch failed to block order', 'critical')
                        # Try to cleanup
                        try:
                            from alpaca.trading.client import TradingClient
                            alpaca = TradingClient(os.getenv('ALPACA_API_KEY'), os.getenv('ALPACA_SECRET_KEY'), paper=True)
                            alpaca.cancel_order_by_id(result['alpaca_id'])
                        except:
                            pass
                    else:
                        self.log_result('kill_switch', 'FAIL', 'Kill switch response unclear')
                
                # Deactivate kill switch
                requests.post(f"{self.base_url}/api/kill/deactivate", timeout=10)
            else:
                self.log_result('kill_switch', 'FAIL', 'Cannot activate kill switch', 'critical')
                
        except Exception as e:
            self.log_result('kill_switch', 'FAIL', f'Kill switch test failed: {e}', 'critical')
    
    def validate_data_persistence(self):
        """Validate data persistence and database connectivity"""
        print("\n🔍 VALIDATING DATA PERSISTENCE")
        print("="*40)
        
        # Test database endpoints
        endpoints = [
            ('/api/positions', 'positions'),
            ('/api/orders/active', 'active_orders'),
            ('/api/portfolio/summary', 'portfolio_summary')
        ]
        
        for endpoint, name in endpoints:
            try:
                response = requests.get(f"{self.base_url}{endpoint}", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    self.log_result(f'data_{name}', 'PASS', f'{name} endpoint working')
                else:
                    self.log_result(f'data_{name}', 'FAIL', f'{name} endpoint returned {response.status_code}')
            except Exception as e:
                self.log_result(f'data_{name}', 'FAIL', f'{name} endpoint failed: {e}')
    
    def validate_monitoring_capabilities(self):
        """Validate monitoring and alerting capabilities"""
        print("\n🔍 VALIDATING MONITORING")
        print("="*40)
        
        # Test system metrics
        try:
            response = requests.get(f"{self.base_url}/api/system/health", timeout=10)
            if response.status_code == 200:
                health_data = response.json()
                
                # Check for required monitoring fields
                required_fields = ['status', 'timestamp', 'system']
                missing_fields = [field for field in required_fields if field not in health_data]
                
                if not missing_fields:
                    self.log_result('monitoring_metrics', 'PASS', 'System monitoring data available')
                else:
                    self.log_result('monitoring_metrics', 'FAIL', f'Missing monitoring fields: {missing_fields}')
            else:
                self.log_result('monitoring_metrics', 'FAIL', 'Cannot access monitoring data')
                
        except Exception as e:
            self.log_result('monitoring_metrics', 'FAIL', f'Monitoring test failed: {e}')
    
    def validate_security_features(self):
        """Validate security features"""
        print("\n🔍 VALIDATING SECURITY")
        print("="*40)
        
        # Test for common security issues
        security_tests = [
            # Test path traversal (should be blocked)
            ('/api/signal/../system/health', 'path_traversal_blocked'),
            # Test for error information disclosure
            ('/api/nonexistent', 'error_handling'),
        ]
        
        for test_endpoint, test_name in security_tests:
            try:
                response = requests.get(f"{self.base_url}{test_endpoint}", timeout=10)
                
                if test_name == 'path_traversal_blocked':
                    # Should NOT return 200 for path traversal
                    if response.status_code == 200:
                        self.log_result('security_path_traversal', 'FAIL', 'Path traversal vulnerability detected', 'critical')
                    else:
                        self.log_result('security_path_traversal', 'PASS', 'Path traversal properly blocked')
                
                elif test_name == 'error_handling':
                    # Should return proper 404, not 500 or expose internal info
                    if response.status_code == 404:
                        self.log_result('security_error_handling', 'PASS', 'Proper error handling')
                    elif response.status_code == 500:
                        self.log_result('security_error_handling', 'FAIL', 'Server errors on invalid requests')
                    else:
                        self.log_result('security_error_handling', 'INFO', f'Non-standard error code: {response.status_code}')
                        
            except Exception as e:
                self.log_result(f'security_{test_name}', 'FAIL', f'Security test failed: {e}')
    
    def validate_performance(self):
        """Validate system performance under normal load"""
        print("\n🔍 VALIDATING PERFORMANCE")
        print("="*40)
        
        # Test response times
        try:
            start_time = time.time()
            response = requests.get(f"{self.base_url}/api/system/health", timeout=10)
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                if response_time < 1.0:  # Less than 1 second
                    self.log_result('performance_response_time', 'PASS', f'Good response time: {response_time:.2f}s')
                elif response_time < 3.0:  # Less than 3 seconds
                    self.log_result('performance_response_time', 'WARN', f'Slow response time: {response_time:.2f}s')
                else:
                    self.log_result('performance_response_time', 'FAIL', f'Very slow response: {response_time:.2f}s')
            else:
                self.log_result('performance_response_time', 'FAIL', 'Cannot test performance - health endpoint failed')
                
        except Exception as e:
            self.log_result('performance_response_time', 'FAIL', f'Performance test failed: {e}')
    
    def validate_configuration(self):
        """Validate system configuration"""
        print("\n🔍 VALIDATING CONFIGURATION")
        print("="*40)
        
        # Check for required environment variables
        required_env_vars = ['ALPACA_API_KEY', 'ALPACA_SECRET_KEY', 'MONGO_CONNECTION_STRING']
        
        for var in required_env_vars:
            if os.getenv(var):
                self.log_result(f'config_{var.lower()}', 'PASS', f'{var} configured')
            else:
                self.log_result(f'config_{var.lower()}', 'FAIL', f'{var} missing', 'critical')
        
        # Check for configuration files
        config_files = ['requirements.txt', 'CLAUDE.md']
        for file in config_files:
            if os.path.exists(file):
                self.log_result(f'config_file_{file}', 'PASS', f'{file} present')
            else:
                self.log_result(f'config_file_{file}', 'FAIL', f'{file} missing')
    
    def generate_final_report(self):
        """Generate comprehensive production readiness report"""
        print(f"\n{'='*60}")
        print("🏁 PRODUCTION READINESS FINAL REPORT")
        print(f"{'='*60}")
        
        total_checks = len(self.validation_results)
        passed_checks = len(self.passed_checks)
        critical_issues = len(self.critical_issues)
        warnings = len(self.warnings)
        
        print(f"\n📊 VALIDATION SUMMARY:")
        print(f"   Total Checks: {total_checks}")
        print(f"   Passed: {passed_checks}")
        print(f"   Warnings: {warnings}")
        print(f"   Critical Issues: {critical_issues}")
        
        success_rate = (passed_checks / total_checks * 100) if total_checks > 0 else 0
        print(f"   Success Rate: {success_rate:.1f}%")
        
        # Determine production readiness
        if critical_issues == 0 and success_rate >= 80:
            readiness_status = "✅ READY FOR PRODUCTION"
            readiness_level = "READY"
        elif critical_issues == 0 and success_rate >= 60:
            readiness_status = "⚠️ MOSTLY READY - Minor issues to address"
            readiness_level = "MOSTLY_READY"
        elif critical_issues <= 2:
            readiness_status = "🔶 NOT READY - Critical issues must be fixed"
            readiness_level = "NOT_READY"
        else:
            readiness_status = "🚨 MAJOR ISSUES - Extensive fixes required"
            readiness_level = "MAJOR_ISSUES"
        
        print(f"\n🎯 PRODUCTION READINESS: {readiness_status}")
        
        if self.critical_issues:
            print(f"\n🚨 CRITICAL ISSUES TO FIX:")
            for issue in self.critical_issues:
                print(f"   • {issue['check']}: {issue['details']}")
        
        if self.warnings:
            print(f"\n⚠️ WARNINGS TO ADDRESS:")
            for warning in self.warnings[:5]:  # Show first 5
                print(f"   • {warning['check']}: {warning['details']}")
            if len(self.warnings) > 5:
                print(f"   • ... and {len(self.warnings) - 5} more warnings")
        
        # Generate recommendations
        recommendations = []
        if critical_issues > 0:
            recommendations.append("Fix all critical issues before production deployment")
        if warnings > 5:
            recommendations.append("Address major warnings for better stability")
        if success_rate < 90:
            recommendations.append("Improve system reliability before go-live")
        
        print(f"\n🎯 RECOMMENDATIONS:")
        for i, rec in enumerate(recommendations, 1):
            print(f"   {i}. {rec}")
        
        # Save comprehensive report
        final_report = {
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_checks': total_checks,
                'passed_checks': passed_checks,
                'warnings': warnings,
                'critical_issues': critical_issues,
                'success_rate': success_rate,
                'readiness_level': readiness_level,
                'readiness_status': readiness_status
            },
            'validation_results': self.validation_results,
            'critical_issues': self.critical_issues,
            'warnings': self.warnings,
            'recommendations': recommendations,
            'production_ready': critical_issues == 0 and success_rate >= 80
        }
        
        with open('PRODUCTION_READINESS_REPORT.json', 'w') as f:
            json.dump(final_report, f, indent=2, default=str)
        
        print(f"\n📝 Full report saved to: PRODUCTION_READINESS_REPORT.json")
        
        return final_report['production_ready']
    
    def run_validation(self):
        """Run complete production readiness validation"""
        print("🚀 ORION PRODUCTION READINESS VALIDATION")
        print("="*50)
        print(f"Starting validation at {datetime.now().isoformat()}")
        
        # Run all validation checks
        self.validate_configuration()
        self.validate_core_services()
        self.validate_trading_functionality()
        self.validate_risk_management()
        self.validate_data_persistence()
        self.validate_monitoring_capabilities()
        self.validate_security_features()
        self.validate_performance()
        
        # Generate final report
        return self.generate_final_report()

if __name__ == "__main__":
    validator = ProductionReadinessValidator()
    is_ready = validator.run_validation()
    
    exit(0 if is_ready else 1)