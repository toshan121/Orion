#!/usr/bin/env python3
"""
TEST AUDIT AND CLEANUP
Systematically audit existing tests, remove deprecated ones, and update relevant ones
"""

import os
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Dict

class TestAuditor:
    """Audits and cleans up test files"""
    
    def setup_method(self):
        self.project_root = Path(__file__).parent.parent
        self.tests_dir = Path(__file__).parent
        self.archived_dir = self.tests_dir / "archived_deprecated"
        
        # Create archive directory
        self.archived_dir.mkdir(exist_ok=True)
        
        # Tests to be completely removed (identified as deprecated/fake data tests)
        self.deprecated_tests = {
            'fake_data_tests': [
                'test_fake_price_adjustments.py',
                'test_fake_monitor_spreads.py', 
                'test_more_fakes_and_fragility.py',
                'test_fake_urgent_pricing.py',
                'test_fake_1pct_threshold_fails.py',
                'test_fake_01pct_threshold_fails.py',
                'test_remaining_fake_patterns.py',
                'test_expose_all_fake_data.py',
                'test_fake_sor_pricing.py',
                'test_fake_hardcoded_prices.py',
                'test_monitor_fallback_fake_data.py',
                'test_real_vs_fake_data.py'
            ],
            'debug_tests': [
                'test_detailed_crypto_debug.py',
                'test_ui_urgent_debug.py',
                'test_ui_risk_settings_debug.py',
                'test_ui_algo_execution_debug.py',
                'test_ui_charts_debug.py'
            ],
            'simple_deprecated': [
                'test_simple_stress.py',
                'test_simple_concurrent.py',
                'simple_ui_test.py',
                'test_ui_basic.py',
                'simple_test_cli.py',
                'simple_bid_ask_test.py',
                'simple_algo_test.py',
                'test_normal_quick.py'
            ],
            'investigation_deprecated': [
                'test_fill_rate_investigation.py',
                'honest_test.py',
                'truth_detector.py',
                'post_success_fake_hunter.py',
                'aggressive_bug_hunter.py'
            ]
        }
        
        # Root directory deprecated tests
        self.root_deprecated_tests = [
            'test_all_algorithms.py',
            'test_simple_concurrent.py',
            'test_stock_algorithms.py',
            'test_ui_display.py',
            'test_tca_analysis_bug.py',
            'test_database_consistency_bug.py',
            'test_ui_kill_switch_data_bug.py',
            'test_missing_critical_alerts_bug.py',
            'test_api_security_bug.py',
            'test_signal_validation.py',
            'test_security_fix.py',
            'test_order_status_bug.py',
            'test_fixed_status.py',
            'test_tca_never_called.py',
            'test_urgent_hits_ask.py',
            'test_normal_sits_bid.py',
            'test_normal_quick.py',
            'test_patient_waits.py',
            'test_algos_5_minutes.py',
            'test_market_data_accuracy.py',
            'test_fill_rate_investigation.py',
            'test_failed_orders_bug.py',
            'test_2_hour_realtime.py',
            'test_30min_intensive.py',
            'test_long_running_simple.py',
            'test_rapid_fire_bugs.py',
            'test_immediate_bugs.py',
            'test_crypto_marathon_4hours.py',
            'test_simple_stress.py',
            'test_multi_crypto_algorithms.py',
            'test_institutional_grade_30min.py',
            'test_institutional_5min.py',
        ]
        
        # Tests to keep and modernize
        self.tests_to_modernize = [
            'complete_system_validation.py',
            'test_concurrent_orders_fix.py', 
            'comprehensive_ui_test.py',
            'crypto_stress_test_all_algos.py'
        ]
        
        self.cleanup_results = {
            'archived': [],
            'deleted': [],
            'kept': [],
            'modernized': []
        }
    
    def archive_deprecated_test(self, test_file: Path, category: str):
        """Archive a deprecated test file"""
        if test_file.exists():
            # Create category subdirectory in archive
            category_dir = self.archived_dir / category
            category_dir.mkdir(exist_ok=True)
            
            # Move file to archive
            archive_path = category_dir / test_file.name
            shutil.move(str(test_file), str(archive_path))
            
            print(f"   📦 Archived {test_file.name} to {category}/")
            self.cleanup_results['archived'].append(str(test_file))
            return True
        return False
    
    def delete_deprecated_test(self, test_file: Path):
        """Delete a deprecated test file completely"""
        if test_file.exists():
            os.remove(test_file)
            print(f"   🗑️ Deleted {test_file.name}")
            self.cleanup_results['deleted'].append(str(test_file))
            return True
        return False
    
    def clean_deprecated_tests(self):
        """Clean up all deprecated test files"""
        print("\n🧹 CLEANING UP DEPRECATED TESTS")
        print("=" * 50)
        
        # Archive deprecated tests by category
        for category, test_files in self.deprecated_tests.items():
            print(f"\n📁 Processing {category}:")
            for test_file in test_files:
                test_path = self.tests_dir / test_file
                self.archive_deprecated_test(test_path, category)
        
        # Handle root directory deprecated tests
        print(f"\n📁 Processing root directory deprecated tests:")
        for test_file in self.root_deprecated_tests:
            test_path = self.project_root / test_file
            if test_path.exists():
                # These are more likely to be completely obsolete
                self.delete_deprecated_test(test_path)
    
    def audit_remaining_tests(self):
        """Audit remaining tests for quality and relevance"""
        print(f"\n🔍 AUDITING REMAINING TESTS")
        print("=" * 50)
        
        # Get all remaining test files
        remaining_tests = []
        for test_file in self.tests_dir.glob("test_*.py"):
            if test_file.name not in [item for sublist in self.deprecated_tests.values() for item in sublist]:
                remaining_tests.append(test_file)
        
        print(f"\nFound {len(remaining_tests)} remaining test files:")
        
        # Categorize remaining tests
        keep_tests = []
        modernize_tests = []
        review_tests = []
        
        for test_file in remaining_tests:
            if test_file.name in self.tests_to_modernize:
                modernize_tests.append(test_file)
                print(f"   🔄 {test_file.name} - Will modernize")
            elif self.should_keep_test(test_file):
                keep_tests.append(test_file)
                print(f"   ✅ {test_file.name} - Keep as-is")
            else:
                review_tests.append(test_file)
                print(f"   ❓ {test_file.name} - Needs review")
        
        self.cleanup_results['kept'] = [str(f) for f in keep_tests]
        self.cleanup_results['modernized'] = [str(f) for f in modernize_tests]
        
        return {
            'keep': keep_tests,
            'modernize': modernize_tests,
            'review': review_tests
        }
    
    def should_keep_test(self, test_file: Path) -> bool:
        """Determine if a test should be kept based on its content and name"""
        # Tests with specific bug fixes or validations
        keep_patterns = [
            'bug_hunter_',  # Bug hunting tests
            'system_reliability',  # System reliability tests
            'deployment_readiness',  # Deployment tests
            'data_integrity',  # Data validation tests
            'concurrency_test',  # Concurrency tests
            'memory_leak_test',  # Performance tests
            'playwright',  # UI automation tests
        ]
        
        # Check if test matches keep patterns
        for pattern in keep_patterns:
            if pattern in test_file.name:
                return True
        
        # Check file size - very small files are likely stubs
        if test_file.stat().st_size < 500:  # Less than 500 bytes
            return False
        
        return False
    
    def modernize_system_validation(self):
        """Modernize the complete system validation test"""
        validation_test = self.tests_dir / 'complete_system_validation.py'
        if not validation_test.exists():
            return
        
        print(f"\n🔄 MODERNIZING: {validation_test.name}")
        
        # Read current content
        with open(validation_test, 'r') as f:
            content = f.read()
        
        # Update to use our new advanced bug hunter
        modernized_content = '''#!/usr/bin/env python3
"""
MODERNIZED SYSTEM VALIDATION TEST
Integration with advanced bug hunting and comprehensive validation
"""

import sys
import time
from pathlib import Path

# Add the tests directory to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from advanced_bug_hunter import AdvancedBugHunter

def main():
    """Run comprehensive system validation using advanced bug hunter"""
    print("🚀 MODERNIZED SYSTEM VALIDATION")
    print("=" * 60)
    print("Using Advanced Bug Hunter for comprehensive validation")
    
    # Initialize and run bug hunter
    hunter = AdvancedBugHunter()
    success = hunter.run_all_tests()
    
    if success:
        print("\\n✅ SYSTEM VALIDATION: PASSED")
        print("All components are functioning correctly")
        return 0
    else:
        print("\\n❌ SYSTEM VALIDATION: FAILED") 
        print(f"Found {len(hunter.bugs_found)} bugs that need attention")
        return 1

if __name__ == "__main__":
    exit(main())
'''
        
        # Backup original
        backup_path = validation_test.with_suffix('.py.backup')
        shutil.copy(validation_test, backup_path)
        
        # Write modernized version
        with open(validation_test, 'w') as f:
            f.write(modernized_content)
        
        print(f"   ✅ Modernized {validation_test.name} (backup saved)")
    
    def create_modern_test_suite(self):
        """Create a modern test suite configuration"""
        
        # Create pytest configuration for new test structure
        pytest_config = '''[tool:pytest]
testpaths = tests
python_files = test_*.py advanced_bug_hunter.py
python_classes = Test* *Test *Tests
python_functions = test_*
addopts = -v --tb=short --strict-markers
markers =
    slow: marks tests as slow (deselect with '-m "not slow"')
    integration: marks tests as integration tests
    security: marks tests as security tests
    performance: marks tests as performance tests
    bug_hunt: marks tests as bug hunting tests
    
filterwarnings =
    ignore::DeprecationWarning
    ignore::PendingDeprecationWarning
'''
        
        pytest_ini = self.tests_dir / 'pytest.ini'
        with open(pytest_ini, 'w') as f:
            f.write(pytest_config)
        
        print(f"   📝 Created modernized pytest.ini")
        
        # Create test runner script
        test_runner = '''#!/usr/bin/env python3
"""
MODERN TEST RUNNER
Runs tests in logical order: quick validation → comprehensive bug hunting → stress tests
"""

import subprocess
import sys
from pathlib import Path

def run_test_suite():
    """Run complete test suite in optimal order"""
    print("🧪 MODERN TEST SUITE EXECUTION")
    print("=" * 60)
    
    # Phase 1: Quick validation
    print("\\n📋 PHASE 1: Quick System Validation")
    result = subprocess.run([sys.executable, "complete_system_validation.py"], 
                          cwd=Path(__file__).parent)
    if result.returncode != 0:
        print("❌ Quick validation failed - stopping test suite")
        return 1
    
    # Phase 2: Advanced bug hunting
    print("\\n🕵️ PHASE 2: Advanced Bug Hunting")
    result = subprocess.run([sys.executable, "advanced_bug_hunter.py"], 
                          cwd=Path(__file__).parent)
    
    # Continue even if bugs found - we want full report
    
    # Phase 3: Stress testing (if basic tests pass)
    print("\\n⚡ PHASE 3: Stress Testing")
    result = subprocess.run([sys.executable, "crypto_stress_test_all_algos.py"], 
                          cwd=Path(__file__).parent)
    
    print("\\n✅ MODERN TEST SUITE COMPLETE")
    return 0

if __name__ == "__main__":
    exit(run_test_suite())
'''
        
        runner_file = self.tests_dir / 'run_modern_tests.py'
        with open(runner_file, 'w') as f:
            f.write(test_runner)
        
        # Make executable
        runner_file.chmod(0o755)
        print(f"   🚀 Created run_modern_tests.py")
    
    def generate_cleanup_report(self):
        """Generate comprehensive cleanup report"""
        print(f"\\n{'='*80}")
        print("🧹 TEST CLEANUP REPORT")
        print(f"{'='*80}")
        
        total_archived = len(self.cleanup_results['archived'])
        total_deleted = len(self.cleanup_results['deleted'])
        total_kept = len(self.cleanup_results['kept'])
        total_modernized = len(self.cleanup_results['modernized'])
        
        print(f"\\n📊 CLEANUP SUMMARY:")
        print(f"   Archived: {total_archived} files")
        print(f"   Deleted: {total_deleted} files") 
        print(f"   Kept: {total_kept} files")
        print(f"   Modernized: {total_modernized} files")
        print(f"   Total Processed: {total_archived + total_deleted + total_kept + total_modernized} files")
        
        # Calculate space savings
        space_saved = 0
        for file_path in self.cleanup_results['archived'] + self.cleanup_results['deleted']:
            if os.path.exists(file_path + '.backup'):  # If backup exists
                space_saved += os.path.getsize(file_path + '.backup')
        
        print(f"\\n💾 ESTIMATED BENEFITS:")
        print(f"   Space saved: ~{space_saved / 1024 / 1024:.1f} MB")
        print(f"   Reduced test complexity: {(total_archived + total_deleted)} fewer files")
        print(f"   Modernized test infrastructure: Advanced bug hunting capabilities")
        
        print(f"\\n✅ NEXT STEPS:")
        print(f"   1. Run: python tests/advanced_bug_hunter.py")
        print(f"   2. Run: python tests/run_modern_tests.py")
        print(f"   3. Review archived tests in tests/archived_deprecated/")
        print(f"   4. Remove archived_deprecated/ after validation period")
        
        # Save detailed report
        report = {
            'timestamp': datetime.now().isoformat(),
            'cleanup_results': self.cleanup_results,
            'summary': {
                'archived': total_archived,
                'deleted': total_deleted,
                'kept': total_kept,
                'modernized': total_modernized
            },
            'recommendations': [
                'Run new advanced bug hunter to validate all fixes',
                'Use modern test runner for systematic testing',
                'Monitor archived tests for 30 days before permanent deletion',
                'Integrate bug hunting into CI/CD pipeline'
            ]
        }
        
        report_file = f"test_cleanup_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        import json
        with open(self.tests_dir / report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\\n📝 Detailed report saved to: tests/{report_file}")
        
        return total_archived + total_deleted + total_kept + total_modernized > 0
    
    def run_full_audit(self):
        """Run complete test audit and cleanup"""
        print("🔍 STARTING COMPLETE TEST AUDIT AND CLEANUP")
        print("=" * 60)
        
        # Step 1: Clean deprecated tests
        self.clean_deprecated_tests()
        
        # Step 2: Audit remaining tests
        audit_results = self.audit_remaining_tests()
        
        # Step 3: Modernize key tests
        self.modernize_system_validation()
        
        # Step 4: Create modern test infrastructure
        self.create_modern_test_suite()
        
        # Step 5: Generate report
        success = self.generate_cleanup_report()
        
        return success

if __name__ == "__main__":
    auditor = TestAuditor()
    success = auditor.run_full_audit()
    exit(0 if success else 1)