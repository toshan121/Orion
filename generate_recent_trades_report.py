#!/usr/bin/env python3
"""
GENERATE REPORT FOR RECENT TRADES ONLY
Analyzes only the most recent trades from the last hour or specified number
"""

import os
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import load_dotenv
import json

load_dotenv()

def generate_recent_trades_report(last_n_trades=20, hours_back=1):
    """Generate report for recent trades only"""
    
    # Connect to MongoDB with auth
    mongo_conn = os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
    client = MongoClient(mongo_conn)
    db = client['orion']
    
    print("="*80)
    print("📊 RECENT TRADES REPORT")
    print("="*80)
    
    # Get recent trades (last hour or last N trades)
    time_cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    
    # Get trades from the last hour
    recent_trades = list(db.trades.find({
        'completed_at': {'$gte': time_cutoff.isoformat()}
    }).sort('completed_at', -1).limit(last_n_trades))
    
    if not recent_trades:
        print("No recent trades found")
        return
    
    print(f"\n📈 Found {len(recent_trades)} trades from the last {hours_back} hour(s)")
    print(f"Time range: {time_cutoff.strftime('%H:%M')} - {datetime.now(timezone.utc).strftime('%H:%M UTC')}")
    
    # Calculate metrics
    total_trades = len(recent_trades)
    successful = sum(1 for t in recent_trades if t.get('status') == 'FILLED')
    total_commission = sum(t.get('commission', 0) for t in recent_trades)
    
    # P&L calculation
    buy_value = sum(t.get('avg_price', 0) * t.get('filled_quantity', 0) 
                   for t in recent_trades if t.get('side') == 'BUY')
    sell_value = sum(t.get('avg_price', 0) * t.get('filled_quantity', 0) 
                    for t in recent_trades if t.get('side') == 'SELL')
    gross_pnl = sell_value - buy_value
    net_pnl = gross_pnl - total_commission
    
    # Algorithm performance
    algo_stats = {}
    for trade in recent_trades:
        venue = trade.get('venue', 'UNKNOWN')
        if venue not in algo_stats:
            algo_stats[venue] = {'total': 0, 'successful': 0, 'buy': 0, 'sell': 0}
        algo_stats[venue]['total'] += 1
        if trade.get('status') == 'FILLED':
            algo_stats[venue]['successful'] += 1
        if trade.get('side') == 'BUY':
            algo_stats[venue]['buy'] += 1
        else:
            algo_stats[venue]['sell'] += 1
    
    # Symbol breakdown
    symbol_stats = {}
    for trade in recent_trades:
        symbol = trade.get('symbol', 'UNKNOWN')
        if symbol not in symbol_stats:
            symbol_stats[symbol] = {'total': 0, 'buy': 0, 'sell': 0, 'avg_price': 0}
        symbol_stats[symbol]['total'] += 1
        if trade.get('side') == 'BUY':
            symbol_stats[symbol]['buy'] += 1
        else:
            symbol_stats[symbol]['sell'] += 1
        symbol_stats[symbol]['avg_price'] = trade.get('avg_price', 0)
    
    # Print summary
    print("\n" + "="*60)
    print("📊 TRADING SUMMARY")
    print("="*60)
    print(f"Total Trades: {total_trades}")
    print(f"Successful: {successful}")
    print(f"Failed: {total_trades - successful}")
    print(f"Fill Rate: {(successful/total_trades*100):.1f}%")
    print(f"Total Commission: ${total_commission:.2f}")
    print(f"Gross P&L: ${gross_pnl:.2f}")
    print(f"Net P&L: ${net_pnl:.2f}")
    
    # Algorithm breakdown
    print("\n" + "="*60)
    print("🤖 ALGORITHM PERFORMANCE")
    print("="*60)
    for algo, stats in algo_stats.items():
        success_rate = (stats['successful']/stats['total']*100) if stats['total'] > 0 else 0
        print(f"{algo}:")
        print(f"  Total: {stats['total']} trades ({stats['buy']} BUY, {stats['sell']} SELL)")
        print(f"  Success Rate: {success_rate:.0f}%")
    
    # Symbol breakdown
    print("\n" + "="*60)
    print("📈 SYMBOL BREAKDOWN")
    print("="*60)
    for symbol, stats in symbol_stats.items():
        print(f"{symbol}:")
        print(f"  Trades: {stats['total']} ({stats['buy']} BUY, {stats['sell']} SELL)")
        print(f"  Last Price: ${stats['avg_price']:.2f}")
    
    # Detailed trade list
    print("\n" + "="*60)
    print("📝 RECENT TRADE DETAILS")
    print("="*60)
    for i, trade in enumerate(recent_trades[:10], 1):  # Show last 10
        time_str = trade.get('completed_at', '')[:19].replace('T', ' ')
        symbol = trade.get('symbol', '')
        side = trade.get('side', '')
        qty = trade.get('filled_quantity', 0)
        price = trade.get('avg_price', 0)
        venue = trade.get('venue', '')
        commission = trade.get('commission', 0)
        
        print(f"{i:2}. {time_str} - {side:4} {qty} {symbol:4} @ ${price:.2f} [{venue}] (comm: ${commission:.2f})")
    
    # Production readiness for this session
    print("\n" + "="*60)
    print("🎯 SESSION ASSESSMENT")
    print("="*60)
    
    if successful == total_trades:
        print("✅ PERFECT EXECUTION - 100% fill rate")
    else:
        print(f"⚠️ {total_trades - successful} trades failed")
    
    if len(algo_stats) >= 5:
        print("✅ ALL ALGORITHMS TESTED")
    else:
        print(f"⚠️ Only {len(algo_stats)} algorithms tested")
    
    # Calculate session score
    fill_score = (successful/total_trades) * 40 if total_trades > 0 else 0
    algo_score = min(len(algo_stats) * 8, 40)  # 8 points per algo, max 40
    system_score = 20  # Assume system is working if we got here
    
    total_score = fill_score + algo_score + system_score
    
    print(f"\nSession Score: {total_score:.1f}/100")
    
    if total_score >= 90:
        print("Status: EXCELLENT - All systems working perfectly")
    elif total_score >= 75:
        print("Status: GOOD - Minor issues to address")
    elif total_score >= 60:
        print("Status: ACCEPTABLE - Some improvements needed")
    else:
        print("Status: NEEDS WORK - Significant issues present")
    
    # Save summary to JSON
    summary = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'trades_analyzed': total_trades,
        'successful_trades': successful,
        'fill_rate': round(successful/total_trades*100, 2) if total_trades > 0 else 0,
        'net_pnl': round(net_pnl, 2),
        'commission': round(total_commission, 2),
        'algorithms_tested': list(algo_stats.keys()),
        'session_score': round(total_score, 1)
    }
    
    filename = f"reports/recent_trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    os.makedirs('reports', exist_ok=True)
    with open(filename, 'w') as f:
        json.dump(summary, f, indent=2)
    
    print(f"\n📁 Report saved to: {filename}")
    
    return summary

if __name__ == "__main__":
    # Generate report for last 20 trades or last hour
    report = generate_recent_trades_report(last_n_trades=20, hours_back=1)