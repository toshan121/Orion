#!/usr/bin/env python3
"""
RUN 1000 TRADES NOW - PRODUCTION TEST
Uses lifecycle testing framework for complete tracking
"""

import sys
import os
import time
from datetime import datetime

sys.path.append('/Users/toshan/PycharmProjects/Orion')

os.environ['APCA_API_KEY_ID'] = 'PKM16GRC47UFPGPN08S4'
os.environ['APCA_API_SECRET_KEY'] = 'EuMPLk95piKD9k8xnEnGY6cBXoDQEeiq5wijT8Kr'

import pymongo
import redis
from lifecycle_testing_framework import LifecycleTestingFramework

def main():
    print("\n" + "🚀"*30)
    print("1000 TRADE PRODUCTION TEST")
    print("🚀"*30)
    
    current_time = datetime.now()
    print(f"\n⏰ Start time: {current_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("📊 Target: 1000 trades with 99.9% success rate")
    print("-"*60)
    
    # Quick market check
    print("\n🔔 PRE-FLIGHT CHECKS:")
    
    # Check MongoDB
    try:
        mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        db = mongo_client['orion']
        print("✅ MongoDB connected")
    except Exception as e:
        print(f"❌ MongoDB not available: {e}")
        return
    
    # Check Redis
    try:
        redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        redis_client.ping()
        print("✅ Redis connected")
    except Exception as e:
        print(f"❌ Redis not available: {e}")
        return
    
    # Initialize framework
    print("\n🏗️ Initializing lifecycle testing framework...")
    framework = LifecycleTestingFramework()
    
    print("\n📈 TEST CONFIGURATION:")
    print("   Mode: Continuous lifecycle testing")
    print("   Trades per cycle: 10")
    print("   Cycle duration: 10 minutes")
    print("   Total cycles needed: 100")
    print("   Success threshold: 99.9%")
    
    print("\n💡 MONITOR PROGRESS:")
    print("   redis-cli hgetall orion:lifecycle:stats")
    print("   mongo orion --eval 'db.trade_lifecycles.count()'")
    
    print("\n" + "="*60)
    print("🎯 STARTING 1000-TRADE TEST NOW!")
    print("="*60)
    
    try:
        # Run continuous testing
        framework.run_continuous_testing(
            target_trades=1000,
            cycles_per_hour=6,  # 10-minute cycles
            max_hours=8  # Full trading day
        )
        
    except KeyboardInterrupt:
        print("\n\n🛑 Test interrupted by user")
        
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        
    finally:
        # Always generate report
        print("\n" + "="*60)
        print("📊 FINAL REPORT")
        print("="*60)
        
        # Get final stats from Redis
        stats = redis_client.hgetall('orion:lifecycle:stats')
        
        if stats:
            print(f"\nTrades completed: {stats.get('trades_completed', 0)}")
            print(f"Trades failed: {stats.get('trades_failed', 0)}")
            print(f"Success rate: {stats.get('success_rate', 0)}%")
            
            success_rate = float(stats.get('success_rate', 0))
            
            if success_rate >= 99.9:
                print("\n✅✅✅ SUCCESS! Ready for production! ✅✅✅")
                print("System achieved 99.9% success rate")
            elif success_rate >= 95:
                print("\n⚠️ Good progress but needs improvement")
                print(f"Current: {success_rate:.1f}%, Need: 99.9%")
            else:
                print("\n❌ System needs investigation")
                print(f"Current: {success_rate:.1f}%, Need: 99.9%")
        
        # Show MongoDB summary
        print("\n📊 MongoDB Summary:")
        total = db['trade_lifecycles'].count_documents({})
        filled = db['trade_lifecycles'].count_documents({'final_status': 'FILLED'})
        cancelled = db['trade_lifecycles'].count_documents({'final_status': 'CANCELLED'})
        failed = db['trade_lifecycles'].count_documents({'final_status': 'FAILED'})
        
        print(f"   Total: {total}")
        print(f"   Filled: {filled}")
        print(f"   Cancelled: {cancelled}")
        print(f"   Failed: {failed}")
        
        if total > 0:
            print(f"   Fill rate: {(filled/total)*100:.1f}%")
        
        # Save final report
        report = {
            'timestamp': datetime.now(),
            'trades_total': total,
            'trades_filled': filled,
            'trades_cancelled': cancelled,
            'trades_failed': failed,
            'success_rate': (filled/max(1,total))*100,
            'ready_for_production': success_rate >= 99.9
        }
        
        db['final_reports'].insert_one(report)
        print("\n💾 Report saved to MongoDB: orion.final_reports")
        
        end_time = datetime.now()
        duration = (end_time - current_time).total_seconds() / 3600
        print(f"\n⏱️ Test duration: {duration:.1f} hours")
        
        print("\n" + "="*60)
        print("TEST COMPLETE")
        print("="*60)

if __name__ == "__main__":
    main()