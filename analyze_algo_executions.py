#!/usr/bin/env python3
"""
ALGORITHM EXECUTION ANALYSIS
Analyzes all executed trades from MongoDB to identify mistakes and patterns
Uses the 10-minute oracle advantage to validate execution behavior
"""

import sys
import pymongo
from pymongo import MongoClient
from datetime import datetime, timedelta
from typing import Dict, List
import json
from collections import defaultdict

# MongoDB connection
MONGO_URI = "mongodb://admin:gapmining123@localhost:27017/"


class AlgoExecutionAnalyzer:
    """Analyze algorithm execution performance and identify mistakes"""
    
    def __init__(self):
        self.mongo_client = MongoClient(MONGO_URI)
        self.db = self.mongo_client['orion']
        self.issues_found = []
        self.algo_stats = defaultdict(lambda: {
            "total": 0,
            "filled": 0,
            "cancelled": 0,
            "rejected": 0,
            "timeout": 0,
            "issues": [],
            "fill_times": [],
            "slippage": []
        })
    
    def analyze_all_trades(self):
        """Analyze all trades in the database"""
        print("\n" + "="*80)
        print("📊 ALGORITHM EXECUTION ANALYSIS")
        print("="*80)
        
        # Get all collections that might have trade data
        collections_to_check = [
            'trade_lifecycles',
            'test_orders',
            'direct_algo_tests',
            'validated_tests',
            'oracle_test',
            'test_lifecycles',
            'orders'
        ]
        
        all_trades = []
        
        for collection_name in collections_to_check:
            try:
                collection = self.db[collection_name]
                count = collection.count_documents({})
                if count > 0:
                    print(f"\n📁 Collection: {collection_name} ({count} documents)")
                    
                    # Get recent trades
                    recent = list(collection.find().sort([("_id", -1)]).limit(100))
                    
                    for trade in recent:
                        # Extract relevant fields based on collection structure
                        trade_info = self.extract_trade_info(trade, collection_name)
                        if trade_info:
                            all_trades.append(trade_info)
                            self.analyze_single_trade(trade_info)
            except Exception as e:
                print(f"  ⚠️ Error reading {collection_name}: {e}")
        
        # Generate report
        self.generate_report(all_trades)
    
    def extract_trade_info(self, trade: Dict, collection_name: str) -> Dict:
        """Extract standardized trade info from different collection formats"""
        trade_info = {
            "collection": collection_name,
            "id": str(trade.get("_id", "")),
            "timestamp": None,
            "symbol": None,
            "side": None,
            "quantity": None,
            "strategy": None,
            "status": None,
            "fill_price": None,
            "expected_price": None,
            "execution_time": None,
            "raw": trade
        }
        
        # Extract based on collection type
        if collection_name == 'trade_lifecycles':
            trade_info.update({
                "timestamp": trade.get("created_at", trade.get("order_sent_at")),
                "symbol": trade.get("symbol"),
                "side": trade.get("side"),
                "quantity": trade.get("quantity"),
                "strategy": trade.get("strategy_id", trade.get("order_type_hint")),
                "status": trade.get("final_status", trade.get("current_status")),
                "fill_price": trade.get("average_fill_price"),
                "execution_time": self.calculate_execution_time(trade)
            })
        
        elif collection_name == 'direct_algo_tests':
            trade_info.update({
                "timestamp": trade.get("timestamp"),
                "symbol": trade.get("symbol"),
                "side": trade.get("side"),
                "quantity": trade.get("quantity"),
                "strategy": trade.get("algo_name"),
                "status": "SUCCESS" if trade.get("order_result", {}).get("success") else "FAILED"
            })
            
            # Extract market data
            if "market_snapshot" in trade:
                market = trade["market_snapshot"]
                trade_info["expected_price"] = market.get("ask") if trade.get("side") == "BUY" else market.get("bid")
        
        elif collection_name == 'test_orders':
            trade_info.update({
                "timestamp": trade.get("created_at", trade.get("timestamp")),
                "symbol": trade.get("symbol"),
                "side": trade.get("side", trade.get("action")),
                "quantity": trade.get("quantity", trade.get("size")),
                "strategy": trade.get("strategy", trade.get("algo_type")),
                "status": trade.get("status"),
                "fill_price": trade.get("fill_price", trade.get("executed_price"))
            })
        
        return trade_info if trade_info["symbol"] else None
    
    def calculate_execution_time(self, trade: Dict) -> float:
        """Calculate execution time in seconds"""
        try:
            start = trade.get("order_sent_at", trade.get("created_at"))
            end = trade.get("last_fill_at", trade.get("updated_at"))
            
            if start and end:
                if isinstance(start, str):
                    start = datetime.fromisoformat(start.replace('Z', '+00:00'))
                if isinstance(end, str):
                    end = datetime.fromisoformat(end.replace('Z', '+00:00'))
                
                return (end - start).total_seconds()
        except:
            pass
        
        return None
    
    def analyze_single_trade(self, trade_info: Dict):
        """Analyze a single trade for issues"""
        strategy = trade_info.get("strategy", "UNKNOWN")
        status = trade_info.get("status", "UNKNOWN")
        
        # Update statistics
        self.algo_stats[strategy]["total"] += 1
        
        if status in ["FILLED", "Filled", "SUCCESS"]:
            self.algo_stats[strategy]["filled"] += 1
            
            # Check execution time
            exec_time = trade_info.get("execution_time")
            if exec_time:
                self.algo_stats[strategy]["fill_times"].append(exec_time)
                
                # Check if execution time is appropriate for strategy
                if self.check_execution_time_issue(strategy, exec_time):
                    issue = f"Execution time issue: {exec_time:.1f}s for {strategy}"
                    self.algo_stats[strategy]["issues"].append(issue)
                    self.issues_found.append({
                        "trade_id": trade_info["id"],
                        "issue": issue,
                        "strategy": strategy,
                        "execution_time": exec_time
                    })
            
            # Check slippage
            if trade_info.get("fill_price") and trade_info.get("expected_price"):
                slippage = self.calculate_slippage(
                    trade_info["fill_price"],
                    trade_info["expected_price"],
                    trade_info["side"]
                )
                self.algo_stats[strategy]["slippage"].append(slippage)
                
                if abs(slippage) > 0.005:  # More than 0.5% slippage
                    issue = f"High slippage: {slippage:.3%}"
                    self.algo_stats[strategy]["issues"].append(issue)
                    self.issues_found.append({
                        "trade_id": trade_info["id"],
                        "issue": issue,
                        "strategy": strategy,
                        "slippage": slippage
                    })
        
        elif status in ["CANCELLED", "Cancelled"]:
            self.algo_stats[strategy]["cancelled"] += 1
            self.algo_stats[strategy]["issues"].append("Order cancelled")
        
        elif status in ["REJECTED", "Rejected"]:
            self.algo_stats[strategy]["rejected"] += 1
            self.algo_stats[strategy]["issues"].append("Order rejected")
        
        elif status in ["TIMEOUT", "Inactive"]:
            self.algo_stats[strategy]["timeout"] += 1
            self.algo_stats[strategy]["issues"].append("Order timeout")
    
    def check_execution_time_issue(self, strategy: str, exec_time: float) -> bool:
        """Check if execution time is appropriate for strategy"""
        strategy_upper = strategy.upper()
        
        # Marketable and urgent should be fast
        if any(x in strategy_upper for x in ["MARKETABLE", "URGENT", "AGGRESSIVE"]):
            return exec_time > 10  # Should fill within 10 seconds
        
        # VWAP/TWAP should take time
        elif any(x in strategy_upper for x in ["VWAP", "TWAP", "PHASED"]):
            return exec_time < 30  # Should take at least 30 seconds
        
        # Patient strategies should take some time
        elif "PATIENT" in strategy_upper:
            return exec_time < 5  # Should take at least 5 seconds
        
        # Pegged orders depend on market
        elif "PEGGED" in strategy_upper:
            return False  # Hard to judge without market context
        
        return False
    
    def calculate_slippage(self, fill_price: float, expected_price: float, side: str) -> float:
        """Calculate slippage percentage"""
        if side == "BUY":
            # Positive slippage = paid more than expected
            return (fill_price - expected_price) / expected_price
        else:  # SELL
            # Positive slippage = received less than expected
            return (expected_price - fill_price) / expected_price
    
    def generate_report(self, all_trades: List[Dict]):
        """Generate comprehensive analysis report"""
        print("\n" + "="*80)
        print("📈 ANALYSIS RESULTS")
        print("="*80)
        
        # Overall statistics
        total_trades = len(all_trades)
        print(f"\n📊 OVERALL STATISTICS:")
        print(f"Total Trades Analyzed: {total_trades}")
        
        if total_trades == 0:
            print("⚠️ No trades found in database")
            return
        
        # Algorithm performance table
        print(f"\n📊 ALGORITHM PERFORMANCE:")
        print("-" * 100)
        print(f"{'Algorithm':<25} {'Total':<8} {'Filled':<8} {'Fill%':<8} {'Cancelled':<10} {'Rejected':<10} {'Timeout':<8} {'Avg Time':<10} {'Avg Slip':<10}")
        print("-" * 100)
        
        for algo, stats in sorted(self.algo_stats.items(), key=lambda x: (x[0] or "")):
            if stats["total"] > 0:
                fill_rate = (stats["filled"] / stats["total"]) * 100
                avg_time = sum(stats["fill_times"]) / len(stats["fill_times"]) if stats["fill_times"] else 0
                avg_slip = sum(stats["slippage"]) / len(stats["slippage"]) * 100 if stats["slippage"] else 0
                
                algo_name = str(algo) if algo else "UNKNOWN"
                print(f"{algo_name:<25} {stats['total']:<8} {stats['filled']:<8} {fill_rate:<7.1f}% "
                      f"{stats['cancelled']:<10} {stats['rejected']:<10} {stats['timeout']:<8} "
                      f"{avg_time:<9.1f}s {avg_slip:<9.3f}%")
        
        # Issues found
        print(f"\n⚠️ ISSUES IDENTIFIED: {len(self.issues_found)}")
        print("-" * 80)
        
        if self.issues_found:
            # Group issues by type
            issue_types = defaultdict(list)
            for issue in self.issues_found:
                issue_type = issue["issue"].split(":")[0]
                issue_types[issue_type].append(issue)
            
            for issue_type, issues in issue_types.items():
                print(f"\n{issue_type}: {len(issues)} occurrences")
                # Show first 3 examples
                for i, issue in enumerate(issues[:3]):
                    print(f"  - {issue['strategy']}: {issue['issue']}")
                if len(issues) > 3:
                    print(f"  ... and {len(issues) - 3} more")
        
        # Strategy-specific issues
        print(f"\n📋 STRATEGY-SPECIFIC ISSUES:")
        print("-" * 80)
        
        for algo, stats in sorted(self.algo_stats.items(), key=lambda x: (x[0] or "")):
            if stats["issues"]:
                issue_counts = defaultdict(int)
                for issue in stats["issues"]:
                    issue_counts[issue] += 1
                
                print(f"\n{algo}:")
                for issue, count in sorted(issue_counts.items(), key=lambda x: x[1], reverse=True):
                    print(f"  - {issue}: {count} times")
        
        # Key findings
        print(f"\n🔍 KEY FINDINGS:")
        print("-" * 80)
        
        # Find best and worst performing algorithms
        algo_performance = []
        for algo, stats in self.algo_stats.items():
            if stats["total"] >= 3:  # Only consider algos with at least 3 trades
                fill_rate = (stats["filled"] / stats["total"]) * 100
                algo_performance.append((algo, fill_rate, stats["total"]))
        
        if algo_performance:
            algo_performance.sort(key=lambda x: x[1], reverse=True)
            
            print("\n✅ Best Performing Algorithms:")
            for algo, fill_rate, total in algo_performance[:3]:
                print(f"  - {algo}: {fill_rate:.1f}% fill rate ({total} trades)")
            
            print("\n❌ Worst Performing Algorithms:")
            for algo, fill_rate, total in algo_performance[-3:]:
                if fill_rate < 80:  # Only show if below 80% fill rate
                    print(f"  - {algo}: {fill_rate:.1f}% fill rate ({total} trades)")
        
        # Common patterns
        print(f"\n📊 COMMON PATTERNS:")
        
        # Calculate overall fill rate
        total_filled = sum(stats["filled"] for stats in self.algo_stats.values())
        total_attempted = sum(stats["total"] for stats in self.algo_stats.values())
        overall_fill_rate = (total_filled / total_attempted * 100) if total_attempted > 0 else 0
        
        print(f"  - Overall Fill Rate: {overall_fill_rate:.1f}%")
        
        # Check for systematic issues
        total_cancelled = sum(stats["cancelled"] for stats in self.algo_stats.values())
        total_rejected = sum(stats["rejected"] for stats in self.algo_stats.values())
        total_timeout = sum(stats["timeout"] for stats in self.algo_stats.values())
        
        if total_cancelled > total_attempted * 0.1:
            print(f"  - ⚠️ High cancellation rate: {total_cancelled}/{total_attempted} ({total_cancelled/total_attempted*100:.1f}%)")
        
        if total_rejected > total_attempted * 0.05:
            print(f"  - ⚠️ High rejection rate: {total_rejected}/{total_attempted} ({total_rejected/total_attempted*100:.1f}%)")
        
        if total_timeout > total_attempted * 0.1:
            print(f"  - ⚠️ High timeout rate: {total_timeout}/{total_attempted} ({total_timeout/total_attempted*100:.1f}%)")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        print("-" * 80)
        
        recommendations = []
        
        # Check for specific issues
        for algo, stats in self.algo_stats.items():
            if stats["total"] > 0:
                fill_rate = (stats["filled"] / stats["total"]) * 100
                
                if algo and "MARKETABLE" in algo.upper() and fill_rate < 90:
                    recommendations.append(f"MARKETABLE_LIMIT strategy has low fill rate ({fill_rate:.1f}%) - check price caps")
                
                if algo and "PATIENT" in algo.upper() and stats["fill_times"]:
                    avg_time = sum(stats["fill_times"]) / len(stats["fill_times"])
                    if avg_time < 5:
                        recommendations.append(f"PATIENT strategy filling too quickly ({avg_time:.1f}s) - may need adjustment")
                
                if algo and ("VWAP" in algo.upper() or "TWAP" in algo.upper()):
                    if stats["fill_times"]:
                        avg_time = sum(stats["fill_times"]) / len(stats["fill_times"])
                        if avg_time < 30:
                            recommendations.append(f"{algo} executing too quickly ({avg_time:.1f}s) - should distribute over time")
        
        if overall_fill_rate < 70:
            recommendations.append("Overall fill rate is low - consider more aggressive pricing")
        
        if total_timeout > 0:
            recommendations.append("Orders timing out - consider adjusting timeout parameters or using more aggressive strategies")
        
        for i, rec in enumerate(recommendations[:5], 1):
            print(f"  {i}. {rec}")
        
        print("\n" + "="*80)
        print("Report completed")
        
        # Save report to MongoDB
        report = {
            "timestamp": datetime.now(),
            "total_trades": total_trades,
            "overall_fill_rate": overall_fill_rate,
            "algo_stats": dict(self.algo_stats),
            "issues_found": self.issues_found,
            "recommendations": recommendations
        }
        
        self.db['algo_analysis_reports'].insert_one(report)
        print(f"Report saved to MongoDB: algo_analysis_reports")


def main():
    """Run the analysis"""
    analyzer = AlgoExecutionAnalyzer()
    analyzer.analyze_all_trades()


if __name__ == "__main__":
    main()