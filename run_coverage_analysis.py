#!/usr/bin/env python3
"""
COVERAGE ANALYSIS RUNNER
Analyzes code coverage for the Orion trading system to identify untested code.
"""

import os
import sys
import time
import json
import subprocess
from datetime import datetime

class CoverageAnalyzer:
    def __init__(self):
        self.coverage_data = {}
        self.untested_files = []
        self.low_coverage_files = []
        
    def run_coverage_analysis(self):
        """Run coverage analysis on the main trading systems"""
        print("📊 ORION COVERAGE ANALYSIS")
        print("="*50)
        
        # Main files to analyze
        main_files = [
            'complete_trading_server.py',
            'trading_webapp.py', 
            'simple_trading_server.py',
            'crypto_enabled_server.py',
            'execution_strategies.py'
        ]
        
        print("🔍 Analyzing coverage for main system files...")
        
        # Run coverage on main files
        for file in main_files:
            if os.path.exists(file):
                print(f"\n📁 Analyzing {file}...")
                try:
                    # Run coverage on the file 
                    cmd = f"coverage run --source=. {file} --help"
                    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
                    
                    if result.returncode == 0:
                        print(f"   ✅ {file} is executable")
                    else:
                        print(f"   ⚠️ {file} execution issues")
                        
                except subprocess.TimeoutExpired:
                    print(f"   ⏰ {file} timeout during analysis")
                except Exception as e:
                    print(f"   ❌ {file} error: {e}")
        
        # Analyze test coverage
        print(f"\n🧪 Analyzing test coverage...")
        self.analyze_test_coverage()
        
        # Identify untested code
        print(f"\n🔍 Identifying untested code...")
        self.identify_untested_code()
        
        # Generate report
        self.generate_coverage_report()
        
    def analyze_test_coverage(self):
        """Analyze which parts of the code are covered by tests"""
        
        # Get all Python files
        python_files = []
        for root, dirs, files in os.walk('.'):
            # Skip virtual environment and cache directories
            if 'venv' in root or '__pycache__' in root or '.git' in root:
                continue
                
            for file in files:
                if file.endswith('.py') and not file.startswith('.'):
                    python_files.append(os.path.join(root, file))
        
        print(f"   Found {len(python_files)} Python files to analyze")
        
        # Categorize files
        test_files = [f for f in python_files if 'test' in f.lower() or 'bug_hunter' in f.lower()]
        main_files = [f for f in python_files if f not in test_files]
        
        print(f"   Main files: {len(main_files)}")
        print(f"   Test files: {len(test_files)}")
        
        self.coverage_data = {
            'total_python_files': len(python_files),
            'main_files': len(main_files),
            'test_files': len(test_files),
            'files': {
                'main': main_files,
                'test': test_files
            }
        }
        
    def identify_untested_code(self):
        """Identify code that has no corresponding tests"""
        
        main_files = self.coverage_data['files']['main']
        test_files = self.coverage_data['files']['test']
        
        # Look for main files without corresponding tests
        untested = []
        low_coverage = []
        
        for main_file in main_files:
            file_name = os.path.basename(main_file)
            
            # Skip certain utility files
            if file_name in ['__init__.py', 'setup.py', 'config.py']:
                continue
            
            # Check if there are tests for this file
            base_name = file_name.replace('.py', '')
            has_test = False
            
            for test_file in test_files:
                if base_name in test_file.lower():
                    has_test = True
                    break
            
            if not has_test:
                untested.append(main_file)
            else:
                # File has tests - check if it's comprehensive
                if self.is_likely_low_coverage(main_file, test_files):
                    low_coverage.append(main_file)
        
        self.untested_files = untested
        self.low_coverage_files = low_coverage
        
        print(f"   📊 Coverage Analysis Results:")
        print(f"      Completely untested files: {len(untested)}")
        print(f"      Low coverage files: {len(low_coverage)}")
        
    def is_likely_low_coverage(self, main_file, test_files):
        """Heuristic to determine if a file likely has low test coverage"""
        
        try:
            with open(main_file, 'r') as f:
                content = f.read()
                
            # Count functions and classes
            functions = content.count('def ')
            classes = content.count('class ')
            total_definitions = functions + classes
            
            # If file has many functions/classes, it likely needs extensive testing
            if total_definitions > 10:
                # Check if test files seem comprehensive
                base_name = os.path.basename(main_file).replace('.py', '')
                
                relevant_tests = [t for t in test_files if base_name in t.lower()]
                
                if len(relevant_tests) < 2:  # Less than 2 test files
                    return True
                    
                # Check total size of test files
                total_test_size = 0
                for test_file in relevant_tests:
                    try:
                        with open(test_file, 'r') as tf:
                            total_test_size += len(tf.read())
                    except:
                        pass
                
                # If main file is much larger than test files, likely low coverage
                if len(content) > total_test_size * 2:
                    return True
                    
        except:
            pass
            
        return False
        
    def generate_coverage_report(self):
        """Generate detailed coverage report"""
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_python_files': self.coverage_data['total_python_files'],
                'main_files': self.coverage_data['main_files'],
                'test_files': self.coverage_data['test_files'],
                'untested_files_count': len(self.untested_files),
                'low_coverage_files_count': len(self.low_coverage_files)
            },
            'untested_files': self.untested_files,
            'low_coverage_files': self.low_coverage_files,
            'recommendations': []
        }
        
        print(f"\n📋 COVERAGE REPORT SUMMARY:")
        print(f"   Total Python Files: {report['summary']['total_python_files']}")
        print(f"   Main Code Files: {report['summary']['main_files']}")
        print(f"   Test Files: {report['summary']['test_files']}")
        print(f"   Untested Files: {report['summary']['untested_files_count']}")
        print(f"   Low Coverage Files: {report['summary']['low_coverage_files_count']}")
        
        if self.untested_files:
            print(f"\n🚨 COMPLETELY UNTESTED FILES:")
            for file in self.untested_files[:10]:  # Show first 10
                print(f"      {file}")
            if len(self.untested_files) > 10:
                print(f"      ... and {len(self.untested_files) - 10} more")
                
        if self.low_coverage_files:
            print(f"\n⚠️ LIKELY LOW COVERAGE FILES:")
            for file in self.low_coverage_files[:10]:  # Show first 10
                print(f"      {file}")
            if len(self.low_coverage_files) > 10:
                print(f"      ... and {len(self.low_coverage_files) - 10} more")
        
        # Generate recommendations
        recommendations = []
        
        if len(self.untested_files) > 0:
            recommendations.append("Create tests for completely untested files")
            recommendations.append("Prioritize testing for main trading system files")
            
        if len(self.low_coverage_files) > 0:
            recommendations.append("Improve test coverage for large, complex files")
            recommendations.append("Add edge case tests for core components")
            
        if len(self.untested_files) + len(self.low_coverage_files) > 20:
            recommendations.append("Consider using automated test generation tools")
            recommendations.append("Implement continuous coverage monitoring")
        
        report['recommendations'] = recommendations
        
        print(f"\n🎯 RECOMMENDATIONS:")
        for i, rec in enumerate(recommendations, 1):
            print(f"   {i}. {rec}")
        
        # Coverage score
        coverage_score = max(0, 100 - (len(self.untested_files) * 10) - (len(self.low_coverage_files) * 5))
        report['coverage_score'] = coverage_score
        
        print(f"\n📊 ESTIMATED COVERAGE SCORE: {coverage_score}%")
        
        if coverage_score >= 80:
            print("   ✅ Good coverage")
        elif coverage_score >= 60:
            print("   ⚠️ Moderate coverage - room for improvement")
        else:
            print("   🚨 Low coverage - significant gaps")
        
        # Save report
        with open('COVERAGE_ANALYSIS_REPORT.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📝 Full coverage report saved to: COVERAGE_ANALYSIS_REPORT.json")
        
        return coverage_score >= 60

if __name__ == "__main__":
    analyzer = CoverageAnalyzer()
    good_coverage = analyzer.run_coverage_analysis()
    
    exit(0 if good_coverage else 1)