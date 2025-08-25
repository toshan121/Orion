#!/usr/bin/env python3
"""
MISTAKE ANALYZER
Analyzes ExecutionPlans to find where things went wrong
Learns from mistakes and suggests improvements
Critical for achieving 99.9% success rate
"""

import sys
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
import pandas as pd
from event_coordinator import get_coordinator, EventType


class MistakeType:
    """Categories of mistakes"""
    PREDICTION_ERROR = "prediction_error"  # Oracle predicted wrong
    TIMING_ERROR = "timing_error"  # Took too long or too fast
    PRICE_ERROR = "price_error"  # Filled at bad price
    REJECTION = "rejection"  # Order rejected
    STAGE_FAILURE = "stage_failure"  # Stage didn't complete
    RISK_VIOLATION = "risk_violation"  # Risk check failed
    CONNECTIVITY = "connectivity"  # Lost connection
    MARKET_IMPACT = "market_impact"  # Moved market against us
    INCOMPLETE = "incomplete"  # Plan didn't complete
    VALIDATION_FAILURE = "validation_failure"  # Didn't match expected


class MistakeAnalyzer:
    """
    LEARNS FROM EVERY MISTAKE
    This is how we get to 99.9% success
    """
    
    def __init__(self):
        print("\n🔍 MISTAKE ANALYZER INITIALIZED")
        print("="*60)
        
        # MongoDB
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        
        # Event coordinator for getting lifecycles
        self.coordinator = get_coordinator()
        
        # Track patterns
        self.mistake_patterns = defaultdict(int)
        self.success_patterns = defaultdict(int)
        
        print("✅ Analyzer ready")
    
    def analyze_all_plans(self, limit: int = 100) -> Dict:
        """Analyze recent ExecutionPlans to find patterns"""
        
        print(f"\n📊 Analyzing last {limit} ExecutionPlans...")
        
        # Get recent plans
        plans = list(self.db['execution_plans'].find().sort('created_at', -1).limit(limit))
        
        analysis = {
            'total_plans': len(plans),
            'successful': 0,
            'failed': 0,
            'mistakes_by_type': defaultdict(int),
            'mistakes_by_strategy': defaultdict(int),
            'mistakes_by_symbol': defaultdict(int),
            'common_patterns': [],
            'recommendations': []
        }
        
        # Analyze each plan
        for plan in plans:
            plan_id = plan['plan_id']
            
            # Get complete lifecycle
            lifecycle = self.coordinator.get_plan_lifecycle(plan_id)
            
            # Analyze this plan
            mistakes = self.analyze_single_plan(plan_id, plan, lifecycle)
            
            if mistakes['has_mistakes']:
                analysis['failed'] += 1
                
                # Track mistake types
                for mistake in mistakes['mistakes']:
                    analysis['mistakes_by_type'][mistake['type']] += 1
                    
                    # Track by strategy
                    strategy = plan.get('conditions', {}).get('strategy', 'unknown')
                    analysis['mistakes_by_strategy'][strategy] += 1
                    
                    # Track by symbol
                    symbol = plan.get('symbol', 'unknown')
                    analysis['mistakes_by_symbol'][symbol] += 1
            else:
                analysis['successful'] += 1
        
        # Find patterns
        analysis['common_patterns'] = self.find_patterns(analysis)
        
        # Generate recommendations
        analysis['recommendations'] = self.generate_recommendations(analysis)
        
        # Calculate success rate
        if analysis['total_plans'] > 0:
            analysis['success_rate'] = (analysis['successful'] / analysis['total_plans']) * 100
        else:
            analysis['success_rate'] = 0
        
        # Print summary
        self.print_analysis_summary(analysis)
        
        # Save analysis
        self.db['mistake_analysis_reports'].insert_one({
            'timestamp': datetime.now(),
            'analysis': analysis
        })
        
        return analysis
    
    def analyze_single_plan(self, plan_id: str, plan: Dict, lifecycle: Dict) -> Dict:
        """Deep analysis of a single ExecutionPlan"""
        
        mistakes = {
            'plan_id': plan_id,
            'has_mistakes': False,
            'mistakes': [],
            'severity': 'none'
        }
        
        # 1. Check if plan completed
        if not lifecycle['summary'].get('completed'):
            mistakes['has_mistakes'] = True
            mistakes['mistakes'].append({
                'type': MistakeType.INCOMPLETE,
                'description': 'Plan did not complete',
                'severity': 'high'
            })
        
        # 2. Check prediction accuracy
        if plan.get('predicted_outcome') and plan.get('actual_outcome'):
            if plan['predicted_outcome'] != plan['actual_outcome']:
                mistakes['has_mistakes'] = True
                mistakes['mistakes'].append({
                    'type': MistakeType.PREDICTION_ERROR,
                    'description': f"Predicted {plan['predicted_outcome']}, got {plan['actual_outcome']}",
                    'severity': 'medium'
                })
        
        # 3. Check price accuracy
        if plan.get('predicted_fill_price') and plan.get('actual_fill_price'):
            price_error = abs(plan['predicted_fill_price'] - plan['actual_fill_price'])
            if price_error > 1.00:  # More than $1 error
                mistakes['has_mistakes'] = True
                mistakes['mistakes'].append({
                    'type': MistakeType.PRICE_ERROR,
                    'description': f"Price error: ${price_error:.2f}",
                    'severity': 'medium'
                })
        
        # 4. Check for rejections
        rejected_events = [e for e in lifecycle['events'] 
                          if e.get('event_type') == EventType.ORDER_REJECTED.value]
        if rejected_events:
            mistakes['has_mistakes'] = True
            for event in rejected_events:
                mistakes['mistakes'].append({
                    'type': MistakeType.REJECTION,
                    'description': f"Order rejected: {event.get('data', {}).get('reason', 'unknown')}",
                    'severity': 'high'
                })
        
        # 5. Check timing
        if lifecycle['summary'].get('duration_seconds'):
            duration = lifecycle['summary']['duration_seconds']
            
            # Check if too slow
            if duration > 600:  # More than 10 minutes
                mistakes['has_mistakes'] = True
                mistakes['mistakes'].append({
                    'type': MistakeType.TIMING_ERROR,
                    'description': f"Execution too slow: {duration:.1f} seconds",
                    'severity': 'low'
                })
        
        # 6. Check stage failures
        stages = plan.get('stages', [])
        for stage in stages:
            if stage.get('status') == 'FAILED':
                mistakes['has_mistakes'] = True
                mistakes['mistakes'].append({
                    'type': MistakeType.STAGE_FAILURE,
                    'description': f"Stage {stage.get('stage_id')} failed",
                    'severity': 'high'
                })
        
        # 7. Check validation
        if not plan.get('validated'):
            validation_errors = plan.get('validation_errors', [])
            if validation_errors:
                mistakes['has_mistakes'] = True
                for error in validation_errors:
                    mistakes['mistakes'].append({
                        'type': MistakeType.VALIDATION_FAILURE,
                        'description': error,
                        'severity': 'medium'
                    })
        
        # Set overall severity
        if mistakes['mistakes']:
            severities = [m['severity'] for m in mistakes['mistakes']]
            if 'high' in severities:
                mistakes['severity'] = 'high'
            elif 'medium' in severities:
                mistakes['severity'] = 'medium'
            else:
                mistakes['severity'] = 'low'
        
        return mistakes
    
    def find_patterns(self, analysis: Dict) -> List[str]:
        """Find common patterns in mistakes"""
        
        patterns = []
        
        # Most common mistake type
        if analysis['mistakes_by_type']:
            most_common = max(analysis['mistakes_by_type'].items(), key=lambda x: x[1])
            patterns.append(f"Most common mistake: {most_common[0]} ({most_common[1]} times)")
        
        # Problematic strategies
        if analysis['mistakes_by_strategy']:
            for strategy, count in analysis['mistakes_by_strategy'].items():
                if count > 5:
                    patterns.append(f"Strategy '{strategy}' has {count} failures")
        
        # Problematic symbols
        if analysis['mistakes_by_symbol']:
            for symbol, count in analysis['mistakes_by_symbol'].items():
                if count > 3:
                    patterns.append(f"Symbol '{symbol}' has {count} failures")
        
        # Time-based patterns
        # (Would need timestamp analysis for this)
        
        return patterns
    
    def analyze_batch(self, plan_ids: List[str]) -> Dict:
        """Analyze a batch of plans for the optimization loop"""
        analysis = {
            'total_plans': len(plan_ids),
            'failure_patterns': [],
            'recommendations': []
        }
        
        # Analyze each plan
        failed_plans = []
        for plan_id in plan_ids:
            try:
                plan = self.execution_plans_collection.find_one({'plan_id': plan_id})
                if plan and plan.get('filled_quantity', 0) == 0:
                    failed_plans.append(plan)
            except pymongo.errors.OperationFailure as e:
                logger.warning(f"MongoDB auth error for plan {plan_id}: {e}")
            except Exception as e:
                logger.warning(f"Could not fetch plan {plan_id}: {e}")
        
        # Find patterns
        if failed_plans:
            patterns = {}
            for plan in failed_plans:
                # Pattern by strategy
                strategy = plan.get('strategy', 'unknown')
                patterns[strategy] = patterns.get(strategy, 0) + 1
            
            for pattern, count in patterns.items():
                analysis['failure_patterns'].append({
                    'pattern': f"Strategy {pattern} failing",
                    'count': count
                })
        
        # Generate recommendations
        if len(failed_plans) > len(plan_ids) * 0.5:
            analysis['recommendations'].append("High failure rate - check market connection")
        
        return analysis
    
    def generate_recommendations(self, analysis: Dict = None) -> List[str]:
        """Generate actionable recommendations"""
        
        recommendations = []
        
        if not analysis:
            # Generate general recommendations
            recommendations.append("Ensure market data is accurate")
            recommendations.append("Verify order monitoring is working")
            recommendations.append("Check that fills are being detected")
            return recommendations
        
        # Based on mistake types
        mistake_types = analysis.get('mistakes_by_type', {})
        
        if mistake_types.get(MistakeType.PREDICTION_ERROR, 0) > 5:
            recommendations.append("Improve oracle predictions - consider more historical data")
        
        if mistake_types.get(MistakeType.REJECTION, 0) > 3:
            recommendations.append("Review risk limits - many orders being rejected")
        
        if mistake_types.get(MistakeType.TIMING_ERROR, 0) > 5:
            recommendations.append("Consider more aggressive strategies for faster execution")
        
        if mistake_types.get(MistakeType.INCOMPLETE, 0) > 3:
            recommendations.append("Check timeout conditions - plans not completing")
        
        if mistake_types.get(MistakeType.STAGE_FAILURE, 0) > 2:
            recommendations.append("Review stage transition logic")
        
        # Based on success rate
        if analysis['success_rate'] < 50:
            recommendations.append("CRITICAL: Success rate below 50% - stop and debug")
        elif analysis['success_rate'] < 80:
            recommendations.append("Success rate needs improvement - focus on common failures")
        elif analysis['success_rate'] < 99.9:
            recommendations.append("Good progress - fine-tune for 99.9% target")
        
        # Strategy-specific
        for strategy, count in analysis['mistakes_by_strategy'].items():
            if count > 5:
                recommendations.append(f"Fix issues with {strategy} strategy")
        
        return recommendations
    
    def print_analysis_summary(self, analysis: Dict):
        """Print a nice summary of the analysis"""
        
        print("\n" + "="*60)
        print("📊 MISTAKE ANALYSIS SUMMARY")
        print("="*60)
        
        print(f"\nPlans Analyzed: {analysis['total_plans']}")
        print(f"Successful: {analysis['successful']}")
        print(f"Failed: {analysis['failed']}")
        print(f"Success Rate: {analysis['success_rate']:.1f}%")
        
        if analysis['mistakes_by_type']:
            print("\n🔴 Mistakes by Type:")
            for mistake_type, count in sorted(analysis['mistakes_by_type'].items(), 
                                             key=lambda x: x[1], reverse=True):
                print(f"   {mistake_type}: {count}")
        
        if analysis['common_patterns']:
            print("\n🔍 Common Patterns:")
            for pattern in analysis['common_patterns']:
                print(f"   - {pattern}")
        
        if analysis['recommendations']:
            print("\n💡 Recommendations:")
            for rec in analysis['recommendations']:
                print(f"   ✓ {rec}")
        
        # Color-coded status
        if analysis['success_rate'] >= 99.9:
            print("\n✅✅✅ EXCELLENT! 99.9% target achieved!")
        elif analysis['success_rate'] >= 95:
            print("\n✅ Very Good - almost there!")
        elif analysis['success_rate'] >= 80:
            print("\n⚠️ Good progress but needs work")
        else:
            print("\n❌ CRITICAL - Major issues to fix")
    
    def get_improvement_metrics(self) -> Dict:
        """Track improvement over time"""
        
        # Get analysis reports over time
        reports = list(self.db['mistake_analysis_reports'].find().sort('timestamp', 1))
        
        if len(reports) < 2:
            return {'message': 'Need more data for trend analysis'}
        
        metrics = {
            'first_success_rate': reports[0]['analysis']['success_rate'],
            'latest_success_rate': reports[-1]['analysis']['success_rate'],
            'improvement': reports[-1]['analysis']['success_rate'] - reports[0]['analysis']['success_rate'],
            'trend': [],
            'target_distance': 99.9 - reports[-1]['analysis']['success_rate']
        }
        
        # Build trend
        for report in reports:
            metrics['trend'].append({
                'timestamp': report['timestamp'],
                'success_rate': report['analysis']['success_rate']
            })
        
        print(f"\n📈 IMPROVEMENT METRICS:")
        print(f"   Started at: {metrics['first_success_rate']:.1f}%")
        print(f"   Now at: {metrics['latest_success_rate']:.1f}%")
        print(f"   Improvement: {metrics['improvement']:+.1f}%")
        print(f"   Distance to 99.9%: {metrics['target_distance']:.1f}%")
        
        return metrics


def main():
    """Test the MistakeAnalyzer"""
    
    print("\n🧪 TESTING MISTAKE ANALYZER")
    print("="*60)
    
    analyzer = MistakeAnalyzer()
    
    # Analyze recent plans
    analysis = analyzer.analyze_all_plans(limit=50)
    
    # Get improvement metrics
    metrics = analyzer.get_improvement_metrics()
    
    print("\n✅ Mistake analysis complete")
    print("\nNext steps:")
    print("1. Fix the issues identified")
    print("2. Run more ExecutionPlans")
    print("3. Analyze again")
    print("4. Repeat until 99.9% success")
    
    print("\nCheck MongoDB:")
    print("  - orion.mistake_analysis_reports")


if __name__ == "__main__":
    main()