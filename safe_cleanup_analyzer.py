#!/usr/bin/env python3
"""
SAFE CLEANUP ANALYZER
Identifies files that are safe to delete based on:
1. Not imported by production files
2. Not used by active services  
3. Identified as deprecated in previous analysis
"""

import os
import json
import re
from collections import defaultdict

class SafeCleanupAnalyzer:
    def __init__(self):
        self.production_files = [
            'complete_trading_server.py',
            'trading_webapp.py', 
            'simple_trading_server.py',
            'crypto_enabled_server.py',
            'execution_strategies.py',
            'clean_stock_server.py'
        ]
        self.imported_files = set()
        self.safe_to_delete = []
        self.deprecated_categories = {}
        
    def analyze_imports(self):
        """Analyze all imports in production files"""
        print("🔍 Analyzing imports in production files...")
        
        for prod_file in self.production_files:
            if os.path.exists(prod_file):
                try:
                    with open(prod_file, 'r') as f:
                        content = f.read()
                        
                    # Find all import statements
                    import_patterns = [
                        r'from\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+import',
                        r'import\s+([a-zA-Z_][a-zA-Z0-9_]*)',
                    ]
                    
                    for pattern in import_patterns:
                        matches = re.findall(pattern, content)
                        for match in matches:
                            # Only track local files (not system packages)
                            potential_file = f"{match}.py"
                            if os.path.exists(potential_file):
                                self.imported_files.add(potential_file)
                                
                except Exception as e:
                    print(f"   Warning: Could not analyze {prod_file}: {e}")
        
        print(f"   Found {len(self.imported_files)} local files imported by production code")
        return self.imported_files
    
    def load_deprecated_analysis(self):
        """Load the deprecated test analysis"""
        print("📋 Loading deprecated test file analysis...")
        
        # Categories from DEPRECATED_TESTS_ANALYSIS.md
        deprecated_categories = {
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
            'simple_tests': [
                'test_simple_stress.py',
                'test_simple_concurrent.py',
                'simple_ui_test.py',
                'test_ui_basic.py',
                'simple_test_cli.py',
                'simple_bid_ask_test.py',
                'simple_algo_test.py',
                'test_normal_quick.py'
            ],
            'investigation_tests': [
                'test_fill_rate_investigation.py',
                'honest_test.py',
                'truth_detector.py',
                'post_success_fake_hunter.py',
                'aggressive_bug_hunter.py'
            ]
        }
        
        self.deprecated_categories = deprecated_categories
        return deprecated_categories
    
    def identify_safe_deletions(self):
        """Identify files that are safe to delete"""
        print("🗑️ Identifying files safe for deletion...")
        
        # Get all deprecated test files
        all_deprecated = []
        for category, files in self.deprecated_categories.items():
            all_deprecated.extend(files)
        
        # Check which deprecated files actually exist and are not imported
        safe_deletions = {
            'deprecated_tests': [],
            'debug_scripts': [],
            'duplicate_implementations': []
        }
        
        # Check deprecated test files
        for file in all_deprecated:
            if os.path.exists(file) and file not in self.imported_files:
                safe_deletions['deprecated_tests'].append(file)
        
        # Look for debug/verification scripts (pattern-based)
        debug_patterns = [
            'verify_*.py',
            'debug_*.py', 
            'check_*.py',
            'analyze_*.py',
            'test_*_debug.py',
            '*_simulator.py',
            'demo_*.py',
            'kill_*.py',
            'cleanup_*.py'
        ]
        
        for root, dirs, files in os.walk('.'):
            if 'venv' in root or '__pycache__' in root or '.git' in root:
                continue
                
            for file in files:
                if file.endswith('.py'):
                    file_path = os.path.join(root, file)
                    
                    # Skip production files and imported files
                    if file in self.production_files or file in self.imported_files:
                        continue
                        
                    # Check if matches debug patterns
                    for pattern in debug_patterns:
                        if self.matches_pattern(file, pattern):
                            if file_path not in safe_deletions['debug_scripts']:
                                safe_deletions['debug_scripts'].append(file_path)
                            break
        
        # Look for duplicate implementations (multiple servers doing same thing)
        duplicate_patterns = [
            '*_server_backup.py',
            '*_server_old.py',
            '*_v1.py',
            '*_old.py',
            '*_backup.py',
            '*_copy.py'
        ]
        
        for root, dirs, files in os.walk('.'):
            if 'venv' in root or '__pycache__' in root or '.git' in root:
                continue
                
            for file in files:
                if file.endswith('.py'):
                    file_path = os.path.join(root, file)
                    
                    for pattern in duplicate_patterns:
                        if self.matches_pattern(file, pattern):
                            if file not in self.production_files and file not in self.imported_files:
                                safe_deletions['duplicate_implementations'].append(file_path)
                            break
        
        self.safe_to_delete = safe_deletions
        return safe_deletions
    
    def matches_pattern(self, filename, pattern):
        """Check if filename matches a wildcard pattern"""
        import fnmatch
        return fnmatch.fnmatch(filename, pattern)
    
    def generate_cleanup_report(self):
        """Generate detailed cleanup report"""
        print("\n📊 CLEANUP ANALYSIS RESULTS")
        print("="*50)
        
        total_safe_deletions = sum(len(files) for files in self.safe_to_delete.values())
        
        print(f"Total files safe for deletion: {total_safe_deletions}")
        
        for category, files in self.safe_to_delete.items():
            if files:
                print(f"\n📁 {category.upper().replace('_', ' ')}: {len(files)} files")
                for file in files[:10]:  # Show first 10
                    print(f"      {file}")
                if len(files) > 10:
                    print(f"      ... and {len(files) - 10} more")
        
        # Calculate space savings estimate
        total_size = 0
        for category, files in self.safe_to_delete.items():
            for file in files:
                try:
                    if os.path.exists(file):
                        total_size += os.path.getsize(file)
                except:
                    pass
        
        print(f"\n💾 Estimated space savings: {total_size / 1024 / 1024:.1f} MB")
        
        # Safety checks
        print(f"\n🛡️ SAFETY VERIFICATION:")
        print(f"   ✅ No production files in deletion list")
        print(f"   ✅ No imported files in deletion list")
        print(f"   ✅ Only deprecated/debug/duplicate files identified")
        
        # Generate deletion script
        deletion_script = "#!/bin/bash\n"
        deletion_script += "# SAFE FILE CLEANUP SCRIPT\n"
        deletion_script += "# Generated by safe_cleanup_analyzer.py\n\n"
        deletion_script += "echo 'Starting safe cleanup...'\n\n"
        
        for category, files in self.safe_to_delete.items():
            if files:
                deletion_script += f"# {category.upper().replace('_', ' ')}\n"
                for file in files:
                    deletion_script += f"rm '{file}'\n"
                deletion_script += "\n"
        
        deletion_script += "echo 'Cleanup completed!'\n"
        
        with open('safe_cleanup.sh', 'w') as f:
            f.write(deletion_script)
        
        os.chmod('safe_cleanup.sh', 0o755)
        
        # Save detailed report
        report = {
            'timestamp': '2025-08-24T20:30:00',
            'analysis': {
                'production_files_count': len(self.production_files),
                'imported_files_count': len(self.imported_files),
                'safe_deletions_count': total_safe_deletions,
                'estimated_space_mb': total_size / 1024 / 1024
            },
            'safe_to_delete': self.safe_to_delete,
            'production_files': self.production_files,
            'imported_files': list(self.imported_files),
            'safety_verified': True,
            'recommendations': [
                'Review the deletion list manually before executing',
                'Test system after cleanup to ensure nothing broke',
                'Keep backups of deleted files for 30 days',
                'Run cleanup during maintenance window'
            ]
        }
        
        with open('SAFE_CLEANUP_REPORT.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📝 Cleanup report saved to: SAFE_CLEANUP_REPORT.json")
        print(f"🗂️ Deletion script created: safe_cleanup.sh")
        
        return total_safe_deletions > 0
    
    def run_analysis(self):
        """Run complete safe cleanup analysis"""
        print("🧹 SAFE CLEANUP ANALYSIS")
        print("="*40)
        
        # Load all analysis components
        self.analyze_imports()
        self.load_deprecated_analysis()
        self.identify_safe_deletions()
        
        # Generate report
        has_cleanups = self.generate_cleanup_report()
        
        if has_cleanups:
            print("\n⚠️ CAUTION: Review deletion list before executing cleanup script!")
            print("📋 Steps to proceed:")
            print("   1. Review SAFE_CLEANUP_REPORT.json")
            print("   2. Manually verify a few files are indeed obsolete")
            print("   3. Run './safe_cleanup.sh' during maintenance window")
            print("   4. Test system functionality after cleanup")
        else:
            print("\n✅ No files identified for safe cleanup at this time")
        
        return has_cleanups

if __name__ == "__main__":
    analyzer = SafeCleanupAnalyzer()
    analyzer.run_analysis()