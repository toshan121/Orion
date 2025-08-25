#!/usr/bin/env python3
"""
OPTIMIZATION LOOP
Run ExecutionPlans repeatedly, learn from mistakes, improve success rate
Goal: 0% → 99.9% success on 1000 ExecutionPlans
"""

import sys
import os
import time
import random
from datetime import datetime
from typing import List, Dict

sys.path.append('/Users/toshan/PycharmProjects/Orion')

os.environ['APCA_API_KEY_ID'] = 'PKM16GRC47UFPGPN08S4'
os.environ['APCA_API_SECRET_KEY'] = 'EuMPLk95piKD9k8xnEnGY6cBXoDQEeiq5wijT8Kr'

from execution_engine import ExecutionEngine
from event_coordinator import EventCoordinator
from mistake_analyzer import MistakeAnalyzer
from plan_verifier import PlanVerifier

class OptimizationLoop:
    """
    Run optimization loop to improve success rate
    Each iteration learns from previous mistakes
    """
    
    def __init__(self):
        self.engine = ExecutionEngine()
        self.coordinator = EventCoordinator()
        self.analyzer = MistakeAnalyzer()
        self.verifier = PlanVerifier()
        
        # Track performance
        self.iteration_results = []
        self.cumulative_success_rate = 0
        self.target_success_rate = 99.9
        self.verification_failures = []
        
        # Test configurations
        self.symbols = ['SPY', 'QQQ', 'IWM', 'DIA', 'AAPL']
        self.strategies = [
            'SIMPLE_LIMIT',
            'PATIENT_WITH_ESCALATION',
            'AGGRESSIVE_LIMIT',
            'ADAPTIVE_NORMAL'
        ]
    
    def generate_test_batch(self, size: int = 10) -> List[Dict]:
        """Generate a batch of test intents"""
        intents = []
        
        for _ in range(size):
            intent = {
                'symbol': random.choice(self.symbols),
                'side': random.choice(['BUY', 'SELL']),
                'quantity': 1,  # Keep simple for testing
                'urgency': random.choice(['PATIENT', 'NORMAL', 'URGENT']),
                'strategy': random.choice(self.strategies),
                'metadata': {
                    'batch_id': f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                    'test': True
                }
            }
            intents.append(intent)
        
        return intents
    
    def run_iteration(self, iteration_num: int, batch_size: int = 10) -> Dict:
        """Run one iteration of the optimization loop"""
        
        print(f"\n{'='*60}")
        print(f"🔄 ITERATION {iteration_num}")
        print(f"{'='*60}")
        
        # Generate test batch
        intents = self.generate_test_batch(batch_size)
        
        results = {
            'iteration': iteration_num,
            'total_plans': len(intents),
            'successful': 0,
            'failed': 0,
            'validated': 0,
            'errors': [],
            'avg_fill_time': 0,
            'avg_price_accuracy': 0
        }
        
        print(f"\n📋 Running {len(intents)} ExecutionPlans...")
        
        for i, intent in enumerate(intents, 1):
            try:
                print(f"\n[{i}/{len(intents)}] {intent['symbol']} {intent['side']} - {intent['strategy']}")
                
                # Create and execute plan
                plan = self.engine.create_plan(intent)
                self.engine.execute_plan(plan)
                
                # Get results
                final_plan = self.engine.execution_plans_collection.find_one({'plan_id': plan.plan_id})
                
                if final_plan:
                    # VERIFY THE PLAN WITH TRACE ID
                    print(f"   🔍 Verifying plan {plan.plan_id[:8]}...")
                    verification = self.verifier.verify_plan_complete(plan.plan_id, verbose=False)
                    
                    # Check verification integrity
                    if verification['integrity_score'] < 100:
                        print(f"   ⚠️ VERIFICATION ISSUE: Integrity {verification['integrity_score']:.0f}%")
                        if verification['errors']:
                            print(f"      Errors: {verification['errors'][0]}")
                        self.verification_failures.append({
                            'plan_id': plan.plan_id,
                            'integrity': verification['integrity_score'],
                            'errors': verification['errors']
                        })
                    
                    # Check automated error detection
                    auto_errors = self.verifier.automated_error_detection(plan.plan_id)
                    if auto_errors:
                        print(f"   🤖 Auto-detected {len(auto_errors)} issues")
                        for err in auto_errors[:2]:
                            print(f"      [{err['severity']}] {err['type']}")
                    
                    if final_plan.get('filled_quantity', 0) > 0:
                        results['successful'] += 1
                        print(f"   ✅ Filled @ ${final_plan.get('avg_fill_price', 0):.2f}")
                    else:
                        results['failed'] += 1
                        print(f"   ❌ Not filled")
                        results['errors'].append({
                            'plan_id': plan.plan_id,
                            'symbol': intent['symbol'],
                            'error': 'No fill'
                        })
                    
                    if final_plan.get('validated'):
                        results['validated'] += 1
                
            except Exception as e:
                results['failed'] += 1
                results['errors'].append({
                    'symbol': intent.get('symbol', 'UNKNOWN'),
                    'error': str(e)
                })
                print(f"   ❌ Error: {e}")
            
            # Brief pause between plans
            time.sleep(1)
        
        # Calculate success rate
        results['success_rate'] = (results['successful'] / results['total_plans']) * 100
        results['validation_rate'] = (results['validated'] / results['total_plans']) * 100
        
        return results
    
    def analyze_iteration(self, results: Dict) -> Dict:
        """Analyze iteration results and identify improvements"""
        
        print(f"\n📊 ITERATION {results['iteration']} ANALYSIS")
        print(f"{'='*60}")
        
        # Basic metrics
        print(f"Success Rate: {results['success_rate']:.1f}%")
        print(f"Validation Rate: {results['validation_rate']:.1f}%")
        print(f"Failed Plans: {results['failed']}/{results['total_plans']}")
        
        # Analyze failures
        if results['errors']:
            print(f"\n❌ TOP FAILURES:")
            error_counts = {}
            for error in results['errors']:
                error_type = error.get('error', 'Unknown')
                error_counts[error_type] = error_counts.get(error_type, 0) + 1
            
            for error_type, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:3]:
                print(f"   - {error_type}: {count} times")
        
        # Get mistake analysis
        recent_plans = list(self.engine.execution_plans_collection.find().sort('_id', -1).limit(results['total_plans']))
        analysis = self.analyzer.analyze_batch([p['plan_id'] for p in recent_plans])
        
        improvements = {
            'identified_issues': [],
            'recommendations': [],
            'adjustments': []
        }
        
        # Identify patterns
        if analysis['failure_patterns']:
            print(f"\n🔍 PATTERNS IDENTIFIED:")
            for pattern in analysis['failure_patterns'][:3]:
                print(f"   - {pattern['pattern']}: {pattern['count']} occurrences")
                improvements['identified_issues'].append(pattern['pattern'])
        
        # Generate recommendations
        if results['success_rate'] < 50:
            improvements['recommendations'].append("Increase monitoring time for fills")
            improvements['recommendations'].append("Use more aggressive pricing")
            improvements['adjustments'].append({'monitoring_time': 20})
        elif results['success_rate'] < 80:
            improvements['recommendations'].append("Fine-tune order timing")
            improvements['recommendations'].append("Improve market data accuracy")
            improvements['adjustments'].append({'use_adaptive': True})
        elif results['success_rate'] < 95:
            improvements['recommendations'].append("Optimize for edge cases")
            improvements['adjustments'].append({'edge_case_handling': True})
        
        if improvements['recommendations']:
            print(f"\n💡 RECOMMENDATIONS:")
            for rec in improvements['recommendations']:
                print(f"   - {rec}")
        
        return improvements
    
    def apply_improvements(self, improvements: Dict) -> None:
        """Apply improvements based on analysis"""
        
        if not improvements['adjustments']:
            return
        
        print(f"\n🔧 APPLYING IMPROVEMENTS:")
        
        for adjustment in improvements['adjustments']:
            for key, value in adjustment.items():
                print(f"   - {key}: {value}")
                
                # Apply actual adjustments
                if key == 'monitoring_time':
                    # Would update monitoring time in engine
                    pass
                elif key == 'use_adaptive':
                    # Would prefer adaptive strategies
                    self.strategies = ['ADAPTIVE_PATIENT', 'ADAPTIVE_NORMAL', 'ADAPTIVE_URGENT']
                elif key == 'edge_case_handling':
                    # Would add edge case handling
                    pass
    
    def run_optimization(self, max_iterations: int = 10, batch_size: int = 10):
        """Run the complete optimization loop"""
        
        print("\n" + "="*60)
        print("🚀 STARTING OPTIMIZATION LOOP")
        print(f"Target: {self.target_success_rate}% success rate")
        print(f"Max Iterations: {max_iterations}")
        print(f"Batch Size: {batch_size} plans per iteration")
        print("="*60)
        
        for iteration in range(1, max_iterations + 1):
            # Run iteration
            results = self.run_iteration(iteration, batch_size)
            self.iteration_results.append(results)
            
            # Analyze results
            improvements = self.analyze_iteration(results)
            
            # Apply improvements
            self.apply_improvements(improvements)
            
            # Update cumulative success rate
            total_successful = sum(r['successful'] for r in self.iteration_results)
            total_plans = sum(r['total_plans'] for r in self.iteration_results)
            self.cumulative_success_rate = (total_successful / total_plans) * 100
            
            print(f"\n📈 CUMULATIVE SUCCESS RATE: {self.cumulative_success_rate:.1f}%")
            
            # Check if target reached
            if results['success_rate'] >= self.target_success_rate:
                print(f"\n🎯 TARGET REACHED! {results['success_rate']:.1f}% >= {self.target_success_rate}%")
                break
            
            # Pause between iterations
            if iteration < max_iterations:
                print(f"\n⏳ Pausing before next iteration...")
                time.sleep(5)
        
        # Final summary
        self.print_final_summary()
    
    def print_final_summary(self):
        """Print final optimization summary"""
        
        print("\n" + "="*60)
        print("📊 OPTIMIZATION COMPLETE")
        print("="*60)
        
        total_successful = sum(r['successful'] for r in self.iteration_results)
        total_plans = sum(r['total_plans'] for r in self.iteration_results)
        final_success_rate = (total_successful / total_plans) * 100
        
        print(f"\n📈 FINAL RESULTS:")
        print(f"   Total Iterations: {len(self.iteration_results)}")
        print(f"   Total Plans Executed: {total_plans}")
        print(f"   Successful Plans: {total_successful}")
        print(f"   Final Success Rate: {final_success_rate:.1f}%")
        
        # VERIFICATION SUMMARY
        print(f"\n🔍 VERIFICATION SUMMARY:")
        if self.verification_failures:
            print(f"   ⚠️ Verification Issues: {len(self.verification_failures)}")
            avg_integrity = sum(vf['integrity'] for vf in self.verification_failures) / len(self.verification_failures)
            print(f"   Average Integrity: {avg_integrity:.1f}%")
            
            # Show common verification errors
            error_types = {}
            for vf in self.verification_failures:
                for error in vf['errors']:
                    error_types[error] = error_types.get(error, 0) + 1
            
            if error_types:
                print(f"   Common Issues:")
                for error, count in sorted(error_types.items(), key=lambda x: x[1], reverse=True)[:3]:
                    print(f"      - {error}: {count} times")
        else:
            print(f"   ✅ All plans fully verified!")
        
        print(f"\n📊 ITERATION PROGRESSION:")
        for result in self.iteration_results:
            print(f"   Iteration {result['iteration']}: {result['success_rate']:.1f}% success")
        
        # Get final recommendations
        final_analysis = self.analyzer.generate_recommendations()
        
        if final_analysis:
            print(f"\n💡 FINAL RECOMMENDATIONS:")
            for rec in final_analysis[:5]:
                print(f"   - {rec}")
        
        print(f"\n{'✅ SUCCESS!' if final_success_rate >= self.target_success_rate else '⚠️ Target not reached'}")
        print(f"Final Rate: {final_success_rate:.1f}% vs Target: {self.target_success_rate}%")


def main():
    """Run the optimization loop"""
    
    # Parse arguments
    import argparse
    parser = argparse.ArgumentParser(description='Run optimization loop')
    parser.add_argument('--iterations', type=int, default=5, help='Number of iterations')
    parser.add_argument('--batch-size', type=int, default=5, help='Plans per iteration')
    parser.add_argument('--target', type=float, default=80.0, help='Target success rate')
    
    args = parser.parse_args()
    
    # Create and run optimizer
    optimizer = OptimizationLoop()
    optimizer.target_success_rate = args.target
    
    try:
        optimizer.run_optimization(
            max_iterations=args.iterations,
            batch_size=args.batch_size
        )
    except KeyboardInterrupt:
        print("\n\n⚠️ Optimization interrupted by user")
        optimizer.print_final_summary()
    except Exception as e:
        print(f"\n❌ Optimization failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()