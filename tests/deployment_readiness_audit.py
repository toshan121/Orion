#!/usr/bin/env python3
"""
DEPLOYMENT READINESS AUDIT - HUGE MONEY ON THE LINE
Comprehensive audit for production deployment with real money trading
ZERO TOLERANCE for any issues that could impact financial operations
"""

import requests
import time
import json
import pymongo
import subprocess
import os
import psutil
from datetime import datetime, timedelta
import sys

# Add tests directory to path
sys.path.insert(0, os.path.dirname(__file__))
from tests.suspicious_data_detector import SuspiciousDataDetector, SuspiciousDataException

class DeploymentAuditor:
    def __init__(self):
        self.detector = SuspiciousDataDetector()
        self.audit_results = {}
        self.critical_issues = []
        self.warnings = []
        
    def audit_data_integrity(self):
        """CRITICAL: Audit all data for production readiness"""
        print("🔍 AUDITING DATA INTEGRITY...")
        print("-" * 50)
        
        try:
            # Check for simulation artifacts
            self.detector.assert_production_ready()
            print("   ✅ No simulation artifacts in database")
            
            # Connect to MongoDB and check data quality
            client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
            db = client['orion']
            
            # Check orders collection
            total_orders = db.orders.count_documents({})
            real_orders = db.orders.count_documents({'simulated': {'$ne': True}})
            
            if total_orders == 0:
                self.warnings.append("No orders in database - system may be untested")
            else:
                real_percentage = (real_orders / total_orders) * 100
                print(f"   📊 Orders: {total_orders} total, {real_orders} real ({real_percentage:.1f}%)")
                
                if real_percentage < 95:
                    self.critical_issues.append(f"Only {real_percentage:.1f}% real orders - too much test data")
                else:
                    print("   ✅ High percentage of real orders")
            
            # Check TCA data quality
            total_tca = db.tca_analysis.count_documents({})
            real_tca = db.tca_analysis.count_documents({'simulated': {'$ne': True}})
            
            if total_tca > 0:
                tca_percentage = (real_tca / total_tca) * 100
                print(f"   📊 TCA Records: {total_tca} total, {real_tca} real ({tca_percentage:.1f}%)")
                
                if tca_percentage < 95:
                    self.critical_issues.append(f"Only {tca_percentage:.1f}% real TCA data")
                else:
                    print("   ✅ High quality TCA data")
            
            # Check for hardcoded values
            hardcoded_slippage = db.tca_analysis.count_documents({'slippage_bps': 10.0})
            if hardcoded_slippage > 0:
                self.critical_issues.append(f"Found {hardcoded_slippage} records with hardcoded 10.0 bps slippage")
            else:
                print("   ✅ No hardcoded slippage values")
            
            self.audit_results['data_integrity'] = True
            
        except SuspiciousDataException as e:
            self.critical_issues.append(f"Data integrity failure: {str(e)}")
            self.audit_results['data_integrity'] = False
        except Exception as e:
            self.critical_issues.append(f"Data integrity check failed: {str(e)}")
            self.audit_results['data_integrity'] = False
    
    def audit_system_performance(self):
        """CRITICAL: Check system performance and resource usage"""
        print("\n⚡ AUDITING SYSTEM PERFORMANCE...")
        print("-" * 50)
        
        try:
            # Check CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            print(f"   💻 CPU Usage: {cpu_percent}%")
            
            if cpu_percent > 80:
                self.critical_issues.append(f"High CPU usage: {cpu_percent}%")
            elif cpu_percent > 60:
                self.warnings.append(f"Elevated CPU usage: {cpu_percent}%")
            else:
                print("   ✅ CPU usage within normal range")
            
            # Check memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            print(f"   🧠 Memory Usage: {memory_percent}%")
            
            if memory_percent > 85:
                self.critical_issues.append(f"High memory usage: {memory_percent}%")
            elif memory_percent > 70:
                self.warnings.append(f"Elevated memory usage: {memory_percent}%")
            else:
                print("   ✅ Memory usage within normal range")
            
            # Check disk space
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            print(f"   💾 Disk Usage: {disk_percent:.1f}%")
            
            if disk_percent > 90:
                self.critical_issues.append(f"High disk usage: {disk_percent:.1f}%")
            elif disk_percent > 80:
                self.warnings.append(f"Elevated disk usage: {disk_percent:.1f}%")
            else:
                print("   ✅ Disk usage within normal range")
            
            self.audit_results['system_performance'] = True
            
        except Exception as e:
            self.critical_issues.append(f"System performance check failed: {str(e)}")
            self.audit_results['system_performance'] = False
    
    def audit_service_health(self):
        """CRITICAL: Check all services are running and healthy"""
        print("\n🏥 AUDITING SERVICE HEALTH...")
        print("-" * 50)
        
        services_healthy = True
        
        # Check web UI
        try:
            response = requests.get('http://localhost:8080', timeout=10)
            if response.status_code == 200:
                print("   ✅ Web UI responsive")
            else:
                self.critical_issues.append(f"Web UI returned {response.status_code}")
                services_healthy = False
        except Exception as e:
            self.critical_issues.append(f"Web UI not accessible: {e}")
            services_healthy = False
        
        # Check API endpoints
        api_endpoints = [
            '/api/health',
            '/api/system-status',
            '/api/dashboard/summary'
        ]
        
        healthy_apis = 0
        for endpoint in api_endpoints:
            try:
                response = requests.get(f'http://localhost:8080{endpoint}', timeout=5)
                if response.status_code == 200:
                    print(f"   ✅ {endpoint} healthy")
                    healthy_apis += 1
                else:
                    self.warnings.append(f"{endpoint} returned {response.status_code}")
            except Exception as e:
                self.warnings.append(f"{endpoint} failed: {e}")
        
        if healthy_apis < len(api_endpoints) / 2:
            self.critical_issues.append("Most API endpoints not responding")
            services_healthy = False
        
        # Check database connectivity
        try:
            client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/', serverSelectionTimeoutMS=5000)
            client.server_info()
            print("   ✅ MongoDB accessible")
        except Exception as e:
            self.critical_issues.append(f"MongoDB not accessible: {e}")
            services_healthy = False
        
        self.audit_results['service_health'] = services_healthy
    
    def audit_algorithm_capabilities(self):
        """CRITICAL: Verify algorithm capabilities are working"""
        print("\n🤖 AUDITING ALGORITHM CAPABILITIES...")
        print("-" * 50)
        
        try:
            # Test algorithm execution through API
            test_signal = {
                'symbol': 'AAPL',
                'side': 'BUY',
                'signal_strength': 0.05,  # Very small test
                'strategy_id': 'deployment_audit_test',
                'urgency': 'normal',
                'quantity': 1,
                'reason': 'Deployment readiness verification'
            }
            
            response = requests.post('http://localhost:8080/api/signal', 
                                   json=test_signal, timeout=15)
            
            if response.status_code == 200:
                result = response.json()
                
                # Validate response with suspicious data detector
                try:
                    self.detector.validate_order_response(result, result.get('order_id', ''))
                    print("   ✅ Algorithm execution produces real data")
                    
                    # Check if order was actually created
                    order_id = result.get('order_id', '')
                    if order_id:
                        print(f"   ✅ Order created: {order_id}")
                        
                        # Validate no simulation artifacts in database
                        self.detector.validate_no_simulation_artifacts(order_id)
                        print("   ✅ No simulation artifacts in order data")
                    
                    self.audit_results['algorithm_capabilities'] = True
                    
                except SuspiciousDataException as e:
                    self.critical_issues.append(f"Algorithm produced suspicious data: {str(e)}")
                    self.audit_results['algorithm_capabilities'] = False
                    
            else:
                self.critical_issues.append(f"Algorithm execution failed: {response.status_code}")
                self.audit_results['algorithm_capabilities'] = False
                
        except Exception as e:
            self.critical_issues.append(f"Algorithm capability test failed: {e}")
            self.audit_results['algorithm_capabilities'] = False
    
    def audit_risk_controls(self):
        """CRITICAL: Verify risk management systems are active"""
        print("\n🛡️ AUDITING RISK CONTROLS...")
        print("-" * 50)
        
        risk_controls_active = True
        
        try:
            # Check if risk limits are configured
            client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
            db = client['orion']
            
            # Look for risk settings or recent risk decisions
            recent_orders = list(db.orders.find().sort('timestamp', -1).limit(10))
            
            if recent_orders:
                print(f"   📊 Found {len(recent_orders)} recent orders")
                
                # Check if orders have risk-related fields
                risk_checked_orders = 0
                for order in recent_orders:
                    if any(field in order for field in ['risk_checked', 'position_size', 'buying_power']):
                        risk_checked_orders += 1
                
                risk_percentage = (risk_checked_orders / len(recent_orders)) * 100
                print(f"   📊 Risk-checked orders: {risk_percentage:.1f}%")
                
                if risk_percentage < 80:
                    self.critical_issues.append(f"Only {risk_percentage:.1f}% of orders show risk checking")
                    risk_controls_active = False
                else:
                    print("   ✅ Risk controls appear active")
            else:
                self.warnings.append("No recent orders found - risk controls untested")
            
            # Check for kill switch mechanism
            kill_switch_paths = [
                '/etc/orion/kill_switch',
                './kill_switch',
                './emergency_stop'
            ]
            
            kill_switch_found = False
            for path in kill_switch_paths:
                if os.path.exists(path):
                    print(f"   ✅ Kill switch mechanism found: {path}")
                    kill_switch_found = True
                    break
            
            if not kill_switch_found:
                self.warnings.append("No kill switch mechanism found")
            
            self.audit_results['risk_controls'] = risk_controls_active
            
        except Exception as e:
            self.critical_issues.append(f"Risk controls audit failed: {e}")
            self.audit_results['risk_controls'] = False
    
    def audit_security_measures(self):
        """CRITICAL: Check security configuration for production"""
        print("\n🔒 AUDITING SECURITY MEASURES...")
        print("-" * 50)
        
        security_issues = []
        
        # Check for environment variables and secrets
        critical_vars = ['ALPACA_API_KEY', 'ALPACA_SECRET_KEY']
        
        for var in critical_vars:
            if var in os.environ:
                print(f"   ✅ {var} configured")
            else:
                security_issues.append(f"{var} not configured")
        
        # Check if running in paper mode
        paper_mode = os.environ.get('ORION_PAPER_MODE', 'true').lower()
        if paper_mode == 'true':
            self.warnings.append("System running in PAPER TRADING MODE")
            print("   ⚠️  System in paper trading mode")
        else:
            print("   💰 System in LIVE TRADING mode")
        
        # Check database security
        try:
            client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
            db = client['orion']
            
            # Check if default credentials are being used (security risk)
            if 'gapmining123' in str(client):
                security_issues.append("Default MongoDB credentials detected")
            
        except Exception:
            pass  # Database connection already tested
        
        if security_issues:
            for issue in security_issues:
                self.critical_issues.append(f"Security issue: {issue}")
            self.audit_results['security_measures'] = False
        else:
            print("   ✅ Basic security measures in place")
            self.audit_results['security_measures'] = True
    
    def generate_deployment_report(self):
        """Generate comprehensive deployment readiness report"""
        print("\n" + "=" * 80)
        print("📋 DEPLOYMENT READINESS AUDIT REPORT")
        print("=" * 80)
        print(f"🕐 Audit Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("💰 Audit Level: PRODUCTION (HUGE MONEY ON THE LINE)")
        print()
        
        # Audit results summary
        passed_audits = sum(1 for result in self.audit_results.values() if result)
        total_audits = len(self.audit_results)
        success_rate = (passed_audits / total_audits * 100) if total_audits > 0 else 0
        
        print("📊 AUDIT RESULTS:")
        for audit_name, result in self.audit_results.items():
            status = "✅ PASSED" if result else "❌ FAILED"
            print(f"   {audit_name.replace('_', ' ').title()}: {status}")
        
        print(f"\n📈 Overall Success Rate: {success_rate:.1f}% ({passed_audits}/{total_audits})")
        
        # Critical issues
        if self.critical_issues:
            print("\n🚨 CRITICAL ISSUES (MUST FIX BEFORE DEPLOYMENT):")
            for i, issue in enumerate(self.critical_issues, 1):
                print(f"   {i}. {issue}")
        else:
            print("\n✅ NO CRITICAL ISSUES FOUND")
        
        # Warnings
        if self.warnings:
            print("\n⚠️  WARNINGS (RECOMMENDED TO ADDRESS):")
            for i, warning in enumerate(self.warnings, 1):
                print(f"   {i}. {warning}")
        else:
            print("\n✅ NO WARNINGS")
        
        # Final recommendation
        print("\n" + "=" * 80)
        print("🎯 DEPLOYMENT RECOMMENDATION")
        print("=" * 80)
        
        if not self.critical_issues and success_rate >= 90:
            print("🚀 SYSTEM IS READY FOR PRODUCTION DEPLOYMENT!")
            print("   ✅ All critical systems operational")
            print("   ✅ No simulation artifacts detected")
            print("   ✅ Risk controls active")
            print("   ✅ Performance within acceptable ranges")
            print("   ✅ Security measures in place")
            print("\n💰 CLEARED FOR REAL MONEY TRADING OPERATIONS")
            return True
            
        elif not self.critical_issues and success_rate >= 80:
            print("⚠️  SYSTEM IS MOSTLY READY - ADDRESS WARNINGS")
            print("   ✅ Critical systems operational")
            print("   ⚠️  Some minor issues to address")
            print("   🔧 Recommended to fix warnings before deployment")
            print("\n💰 CONDITIONAL APPROVAL - Monitor closely")
            return True
            
        else:
            print("❌ SYSTEM NOT READY FOR PRODUCTION DEPLOYMENT")
            print("   🚨 Critical issues must be resolved")
            print("   ⚠️  Too many systems failing")
            print("   🔧 Fix all critical issues before proceeding")
            print("\n💰 DEPLOYMENT BLOCKED - HIGH FINANCIAL RISK")
            return False

def main():
    auditor = DeploymentAuditor()
    
    print("🎯 DEPLOYMENT READINESS AUDIT - PRODUCTION ENVIRONMENT")
    print("=" * 80)
    print("💰 HUGE MONEY ON THE LINE - ZERO TOLERANCE FOR ISSUES")
    print("🔍 Comprehensive audit of all critical systems")
    print()
    
    # Run all audits
    auditor.audit_data_integrity()
    auditor.audit_system_performance()
    auditor.audit_service_health()
    auditor.audit_algorithm_capabilities()
    auditor.audit_risk_controls()
    auditor.audit_security_measures()
    
    # Generate final report
    deployment_ready = auditor.generate_deployment_report()
    
    return deployment_ready

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)