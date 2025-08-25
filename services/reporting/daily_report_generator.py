#!/usr/bin/env python3
"""
DAILY REPORT GENERATOR
Analyzes all MongoDB data and generates comprehensive daily reports with LLM analysis
"""

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any
from pymongo import MongoClient
import pandas as pd
import numpy as np
import litellm
from dotenv import load_dotenv

load_dotenv()

# Configure litellm for Gemini
litellm.set_verbose = False

class DailyReportGenerator:
    """Generate comprehensive daily trading reports with production readiness assessment"""
    
    def __init__(self):
        # MongoDB connection with auth from .env
        mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        self.mongo_client = MongoClient(mongo_conn)
        self.db = self.mongo_client['orion']
        
        # Collections
        self.trades_collection = self.db['trades']
        self.system_logs_collection = self.db['system_logs']
        self.validation_collection = self.db['validation_results']
        self.daily_reports_collection = self.db['daily_reports']
        
        # Set Gemini API key
        os.environ['GEMINI_API_KEY'] = os.getenv('GEMINI_API_KEY', '')
    
    def generate_report(self, date: datetime = None) -> Dict:
        """Generate comprehensive daily report"""
        
        if not date:
            date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        
        next_date = date + timedelta(days=1)
        
        print(f"\n{'='*80}")
        print(f"📊 GENERATING DAILY REPORT FOR {date.strftime('%Y-%m-%d')}")
        print(f"{'='*80}\n")
        
        # Collect all data
        trades_data = self.analyze_trades(date, next_date)
        execution_metrics = self.calculate_execution_metrics(date, next_date)
        risk_metrics = self.analyze_risk_metrics(date, next_date)
        system_health = self.analyze_system_health(date, next_date)
        validation_results = self.analyze_validation_results(date, next_date)
        
        # Generate report structure
        report = {
            'report_date': date.isoformat(),
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'trading_summary': trades_data,
            'execution_metrics': execution_metrics,
            'risk_metrics': risk_metrics,
            'system_health': system_health,
            'validation_results': validation_results
        }
        
        # LLM Analysis
        llm_analysis = self.perform_llm_analysis(report)
        report['llm_analysis'] = llm_analysis
        
        # Production readiness score
        readiness_score = self.calculate_production_readiness(report)
        report['production_readiness'] = readiness_score
        
        # Save to MongoDB
        report['_id'] = f"daily_report_{date.strftime('%Y%m%d')}"
        self.daily_reports_collection.replace_one(
            {'_id': report['_id']},
            report,
            upsert=True
        )
        
        print(f"💾 Report saved to MongoDB: {report['_id']}")
        
        # Generate markdown report
        self.generate_markdown_report(report)
        
        return report
    
    def analyze_trades(self, start_date: datetime, end_date: datetime) -> Dict:
        """Analyze all trades for the period"""
        
        trades = list(self.trades_collection.find({
            'completed_at': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()}
        }))
        
        if not trades:
            return {
                'total_trades': 0,
                'message': 'No trades executed'
            }
        
        # Convert to DataFrame for easier analysis
        df = pd.DataFrame(trades)
        
        # Calculate metrics
        total_trades = len(df)
        successful_trades = len(df[df['status'] == 'FILLED'])
        partial_fills = len(df[df['status'] == 'PARTIAL'])
        failed_trades = len(df[df['status'] == 'FAILED']) if 'FAILED' in df['status'].values else 0
        
        # P&L calculation
        buy_trades = df[df['side'] == 'BUY']
        sell_trades = df[df['side'] == 'SELL']
        
        total_buy_value = (buy_trades['filled_quantity'] * buy_trades['avg_price']).sum()
        total_sell_value = (sell_trades['filled_quantity'] * sell_trades['avg_price']).sum()
        total_commission = df['commission'].sum()
        
        gross_pnl = total_sell_value - total_buy_value
        net_pnl = gross_pnl - total_commission
        
        # Symbol breakdown
        symbol_stats = df.groupby('symbol').agg({
            'filled_quantity': 'sum',
            'avg_price': 'mean',
            'commission': 'sum'
        }).to_dict('index')
        
        # Venue breakdown
        venue_stats = df['venue'].value_counts().to_dict() if 'venue' in df.columns else {}
        
        return {
            'total_trades': total_trades,
            'successful_trades': successful_trades,
            'partial_fills': partial_fills,
            'failed_trades': failed_trades,
            'fill_rate': (successful_trades / total_trades * 100) if total_trades > 0 else 0,
            'gross_pnl': round(gross_pnl, 2),
            'net_pnl': round(net_pnl, 2),
            'total_commission': round(total_commission, 2),
            'symbol_breakdown': symbol_stats,
            'venue_breakdown': venue_stats,
            'avg_execution_time': df['execution_time'].mean() if 'execution_time' in df.columns else 0
        }
    
    def calculate_execution_metrics(self, start_date: datetime, end_date: datetime) -> Dict:
        """Calculate detailed execution metrics"""
        
        trades = list(self.trades_collection.find({
            'completed_at': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()}
        }))
        
        if not trades:
            return {'message': 'No execution data available'}
        
        df = pd.DataFrame(trades)
        
        # Slippage analysis (need to compare with intended price)
        # For now, estimate based on price variance
        slippage_metrics = {}
        for symbol in df['symbol'].unique():
            symbol_trades = df[df['symbol'] == symbol]
            if len(symbol_trades) > 1:
                price_std = symbol_trades['avg_price'].std()
                price_mean = symbol_trades['avg_price'].mean()
                slippage_metrics[symbol] = {
                    'price_volatility': round(price_std, 4),
                    'avg_price': round(price_mean, 2),
                    'estimated_slippage_pct': round((price_std / price_mean * 100), 3) if price_mean > 0 else 0
                }
        
        # Time-based analysis
        if 'completed_at' in df.columns:
            df['hour'] = pd.to_datetime(df['completed_at']).dt.hour
            hourly_distribution = df['hour'].value_counts().to_dict()
        else:
            hourly_distribution = {}
        
        return {
            'avg_fill_time': df['execution_time'].mean() if 'execution_time' in df.columns else 0,
            'max_fill_time': df['execution_time'].max() if 'execution_time' in df.columns else 0,
            'min_fill_time': df['execution_time'].min() if 'execution_time' in df.columns else 0,
            'slippage_analysis': slippage_metrics,
            'hourly_distribution': hourly_distribution,
            'total_shares_traded': df['filled_quantity'].sum() if 'filled_quantity' in df.columns else 0
        }
    
    def analyze_risk_metrics(self, start_date: datetime, end_date: datetime) -> Dict:
        """Analyze risk metrics and violations"""
        
        # Check system logs for risk violations
        risk_logs = list(self.system_logs_collection.find({
            'timestamp': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()},
            '$or': [
                {'message': {'$regex': 'RISK'}},
                {'message': {'$regex': 'LIMIT'}},
                {'message': {'$regex': 'REJECT'}}
            ]
        }))
        
        # Count violations by type
        violations = {
            'position_limit': 0,
            'loss_limit': 0,
            'order_size': 0,
            'kill_switch': 0,
            'other': 0
        }
        
        for log in risk_logs:
            msg = log.get('message', '').upper()
            if 'POSITION' in msg:
                violations['position_limit'] += 1
            elif 'LOSS' in msg:
                violations['loss_limit'] += 1
            elif 'SIZE' in msg:
                violations['order_size'] += 1
            elif 'KILL' in msg:
                violations['kill_switch'] += 1
            else:
                violations['other'] += 1
        
        # Calculate risk score (0-100, higher is better)
        total_violations = sum(violations.values())
        trades = list(self.trades_collection.find({
            'completed_at': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()}
        }))
        
        total_trades = len(trades)
        if total_trades > 0:
            risk_score = max(0, 100 - (total_violations / total_trades * 100))
        else:
            risk_score = 100 if total_violations == 0 else 0
        
        return {
            'violations': violations,
            'total_violations': total_violations,
            'risk_score': round(risk_score, 2),
            'kill_switch_activated': violations['kill_switch'] > 0
        }
    
    def analyze_system_health(self, start_date: datetime, end_date: datetime) -> Dict:
        """Analyze system health and performance"""
        
        # Check for errors and warnings
        error_logs = list(self.system_logs_collection.find({
            'timestamp': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()},
            'level': 'ERROR'
        }))
        
        warning_logs = list(self.system_logs_collection.find({
            'timestamp': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()},
            'level': 'WARNING'
        }))
        
        # Service availability (check for disconnections)
        disconnection_events = list(self.system_logs_collection.find({
            'timestamp': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()},
            '$or': [
                {'message': {'$regex': 'disconnect'}},
                {'message': {'$regex': 'connection lost'}},
                {'message': {'$regex': 'zombie'}}
            ]
        }))
        
        # Calculate uptime (simplified - assume 100% minus disconnection events)
        uptime_percentage = max(0, 100 - len(disconnection_events) * 5)  # Each disconnect costs 5%
        
        return {
            'errors': len(error_logs),
            'warnings': len(warning_logs),
            'disconnections': len(disconnection_events),
            'uptime_percentage': uptime_percentage,
            'health_score': round((100 - len(error_logs) - len(warning_logs)/2), 2)
        }
    
    def analyze_validation_results(self, start_date: datetime, end_date: datetime) -> Dict:
        """Analyze validation test results"""
        
        validations = list(self.validation_collection.find({
            'timestamp': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()}
        }))
        
        if not validations:
            return {'message': 'No validation data available'}
        
        passed = sum(1 for v in validations if v.get('status') == 'PASSED')
        failed = sum(1 for v in validations if v.get('status') == 'FAILED')
        
        # Group by test type
        test_results = {}
        for v in validations:
            test_type = v.get('test_type', 'unknown')
            if test_type not in test_results:
                test_results[test_type] = {'passed': 0, 'failed': 0}
            
            if v.get('status') == 'PASSED':
                test_results[test_type]['passed'] += 1
            else:
                test_results[test_type]['failed'] += 1
        
        return {
            'total_tests': len(validations),
            'passed': passed,
            'failed': failed,
            'pass_rate': (passed / len(validations) * 100) if validations else 0,
            'test_breakdown': test_results
        }
    
    def perform_llm_analysis(self, report: Dict) -> Dict:
        """Use LLM to analyze report and find anomalies"""
        
        # Prepare prompt
        prompt = f"""
        Analyze the following daily trading report and provide insights:
        
        Trading Summary:
        - Total trades: {report['trading_summary'].get('total_trades', 0)}
        - Fill rate: {report['trading_summary'].get('fill_rate', 0):.2f}%
        - Net P&L: ${report['trading_summary'].get('net_pnl', 0):.2f}
        - Commission: ${report['trading_summary'].get('total_commission', 0):.2f}
        
        Risk Metrics:
        - Total violations: {report['risk_metrics'].get('total_violations', 0)}
        - Risk score: {report['risk_metrics'].get('risk_score', 0):.2f}/100
        
        System Health:
        - Errors: {report['system_health'].get('errors', 0)}
        - Warnings: {report['system_health'].get('warnings', 0)}
        - Uptime: {report['system_health'].get('uptime_percentage', 0):.2f}%
        
        Please provide:
        1. Key observations and anomalies
        2. Risk assessment
        3. Performance evaluation
        4. Recommendations for improvement
        5. Production readiness assessment (scale 1-10)
        
        Be concise and focus on actionable insights.
        """
        
        try:
            response = litellm.completion(
                model="gemini/gemini-1.5-flash",
                messages=[
                    {"role": "system", "content": "You are a quantitative trading analyst evaluating daily trading reports."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000
            )
            
            analysis_text = response.choices[0].message.content
            
            # Parse production readiness score from LLM response
            import re
            readiness_match = re.search(r'readiness.*?(\d+)/10', analysis_text.lower())
            llm_readiness_score = int(readiness_match.group(1)) if readiness_match else 5
            
            return {
                'analysis': analysis_text,
                'llm_readiness_score': llm_readiness_score,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            print(f"⚠️ LLM analysis failed: {e}")
            return {
                'analysis': 'LLM analysis unavailable',
                'llm_readiness_score': 5,
                'error': str(e)
            }
    
    def calculate_production_readiness(self, report: Dict) -> Dict:
        """Calculate comprehensive production readiness score"""
        
        scores = {}
        
        # 1. Fill Rate Score (0-20 points)
        fill_rate = report['trading_summary'].get('fill_rate', 0)
        scores['fill_rate'] = min(20, fill_rate / 5)  # 100% fill rate = 20 points
        
        # 2. Risk Score (0-20 points)
        risk_score = report['risk_metrics'].get('risk_score', 0)
        scores['risk'] = risk_score / 5  # 100 risk score = 20 points
        
        # 3. System Health (0-20 points)
        health_score = report['system_health'].get('health_score', 0)
        scores['system_health'] = health_score / 5  # 100 health = 20 points
        
        # 4. Profitability (0-20 points)
        net_pnl = report['trading_summary'].get('net_pnl', 0)
        if net_pnl > 0:
            scores['profitability'] = min(20, 10 + net_pnl / 100)  # Positive P&L gets points
        else:
            scores['profitability'] = max(0, 10 + net_pnl / 100)  # Negative P&L loses points
        
        # 5. Validation Tests (0-20 points)
        pass_rate = report['validation_results'].get('pass_rate', 0) if isinstance(report['validation_results'], dict) else 0
        scores['validation'] = pass_rate / 5  # 100% pass rate = 20 points
        
        # Calculate total score
        total_score = sum(scores.values())
        
        # Determine readiness level
        if total_score >= 90:
            readiness_level = "PRODUCTION_READY"
            recommendation = "System is ready for production with small positions"
        elif total_score >= 75:
            readiness_level = "NEARLY_READY"
            recommendation = "Continue monitoring for 2-3 more days before production"
        elif total_score >= 60:
            readiness_level = "NEEDS_IMPROVEMENT"
            recommendation = "Address risk violations and system errors before production"
        else:
            readiness_level = "NOT_READY"
            recommendation = "Significant issues need resolution before production consideration"
        
        # Include LLM score if available
        llm_score = report.get('llm_analysis', {}).get('llm_readiness_score', 5) * 10
        
        # Weight: 70% system metrics, 30% LLM assessment
        final_score = total_score * 0.7 + llm_score * 0.3
        
        return {
            'component_scores': scores,
            'system_score': round(total_score, 2),
            'llm_score': llm_score,
            'final_score': round(final_score, 2),
            'readiness_level': readiness_level,
            'recommendation': recommendation,
            'ready_for_production': final_score >= 75
        }
    
    def generate_markdown_report(self, report: Dict):
        """Generate markdown version of the report"""
        
        date_str = datetime.fromisoformat(report['report_date']).strftime('%Y-%m-%d')
        
        markdown = f"""# Daily Trading Report - {date_str}

## Executive Summary
- **Production Readiness Score**: {report['production_readiness']['final_score']:.2f}/100
- **Readiness Level**: {report['production_readiness']['readiness_level']}
- **Recommendation**: {report['production_readiness']['recommendation']}

## Trading Performance
- **Total Trades**: {report['trading_summary'].get('total_trades', 0)}
- **Fill Rate**: {report['trading_summary'].get('fill_rate', 0):.2f}%
- **Net P&L**: ${report['trading_summary'].get('net_pnl', 0):.2f}
- **Total Commission**: ${report['trading_summary'].get('total_commission', 0):.2f}

## Risk Metrics
- **Risk Score**: {report['risk_metrics'].get('risk_score', 0):.2f}/100
- **Total Violations**: {report['risk_metrics'].get('total_violations', 0)}
- **Kill Switch Activated**: {'Yes' if report['risk_metrics'].get('kill_switch_activated') else 'No'}

## System Health
- **Uptime**: {report['system_health'].get('uptime_percentage', 0):.2f}%
- **Errors**: {report['system_health'].get('errors', 0)}
- **Warnings**: {report['system_health'].get('warnings', 0)}

## LLM Analysis
{report.get('llm_analysis', {}).get('analysis', 'No analysis available')}

## Production Readiness Breakdown
"""
        
        for component, score in report['production_readiness']['component_scores'].items():
            markdown += f"- **{component.replace('_', ' ').title()}**: {score:.2f}/20\n"
        
        markdown += f"\n---\n*Generated at {report['generated_at']}*\n"
        
        # Save to file
        filename = f"/Users/toshan/PycharmProjects/Orion/reports/daily_report_{date_str}.md"
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        with open(filename, 'w') as f:
            f.write(markdown)
        
        print(f"📝 Markdown report saved to: {filename}")
        
        return markdown
    
    def get_weekly_summary(self) -> Dict:
        """Get summary of last 7 days for production decision"""
        
        end_date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = end_date - timedelta(days=7)
        
        reports = list(self.daily_reports_collection.find({
            'report_date': {'$gte': start_date.isoformat(), '$lt': end_date.isoformat()}
        }).sort('report_date', 1))
        
        if not reports:
            return {'message': 'No reports available for the past week'}
        
        # Calculate averages
        readiness_scores = [r['production_readiness']['final_score'] for r in reports]
        avg_readiness = np.mean(readiness_scores)
        trend = 'improving' if len(readiness_scores) > 1 and readiness_scores[-1] > readiness_scores[0] else 'stable'
        
        days_ready = sum(1 for r in reports if r['production_readiness']['ready_for_production'])
        
        return {
            'days_analyzed': len(reports),
            'average_readiness_score': round(avg_readiness, 2),
            'days_production_ready': days_ready,
            'readiness_trend': trend,
            'latest_score': readiness_scores[-1] if readiness_scores else 0,
            'recommendation': 'GO_LIVE' if days_ready >= 5 and avg_readiness >= 80 else 'CONTINUE_TESTING'
        }


def main():
    """Generate daily report"""
    
    generator = DailyReportGenerator()
    
    # Generate report for today
    report = generator.generate_report()
    
    # Print summary
    print("\n" + "="*80)
    print("📊 DAILY REPORT SUMMARY")
    print("="*80)
    print(f"Production Readiness: {report['production_readiness']['final_score']:.2f}/100")
    print(f"Status: {report['production_readiness']['readiness_level']}")
    print(f"Recommendation: {report['production_readiness']['recommendation']}")
    
    # Get weekly summary
    weekly = generator.get_weekly_summary()
    print("\n" + "="*80)
    print("📈 WEEKLY SUMMARY")
    print("="*80)
    print(f"Days Analyzed: {weekly.get('days_analyzed', 0)}")
    print(f"Average Readiness: {weekly.get('average_readiness_score', 0):.2f}/100")
    print(f"Days Production Ready: {weekly.get('days_production_ready', 0)}")
    print(f"Trend: {weekly.get('readiness_trend', 'unknown')}")
    print(f"Go-Live Decision: {weekly.get('recommendation', 'UNKNOWN')}")


if __name__ == "__main__":
    main()