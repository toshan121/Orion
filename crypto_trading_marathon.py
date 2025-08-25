#!/usr/bin/env python3
"""
Crypto Trading Marathon - 2-3 Hour Sustainable Testing
Tests the trading system with real crypto orders while avoiding thread exhaustion
"""

import asyncio
import aiohttp
import time
import json
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'crypto_marathon_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class CryptoTradingMarathon:
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.webapp_url = "http://localhost:8080"
        self.test_start_time = datetime.now()
        
        # Test configuration - designed to avoid thread exhaustion
        self.symbols = ["DOGEUSD", "SHIBUSDT"]  # Low-priced cryptos as requested
        self.algorithms = ["urgent", "normal", "patient"]
        self.order_interval = 150  # 2.5 minutes between orders (conservative)
        self.max_orders_per_session = 50  # Limit to avoid thread exhaustion
        self.test_duration_hours = 2.5  # 2.5 hour test
        
        # Tracking
        self.orders_placed = []
        self.failed_orders = []
        self.system_health_checks = []
        
    async def check_system_health(self, session: aiohttp.ClientSession) -> Dict[str, Any]:
        """Check system health and thread pool status"""
        try:
            # Get trading server status
            async with session.get(f"{self.base_url}/api/status", timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    status_data = await response.json()
                else:
                    status_data = {"error": f"HTTP {response.status}"}
            
            # Get system health details
            async with session.get(f"{self.base_url}/api/system/health", timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    health_data = await response.json()
                else:
                    health_data = {"error": f"HTTP {response.status}"}
            
            # Get active orders count
            async with session.get(f"{self.base_url}/api/oms/active-orders", timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    orders_data = await response.json()
                else:
                    orders_data = {"error": f"HTTP {response.status}"}
            
            health_summary = {
                "timestamp": datetime.now(),
                "trading_server_status": status_data,
                "system_health": health_data,
                "active_orders": orders_data,
                "response_time_ms": None
            }
            
            self.system_health_checks.append(health_summary)
            return health_summary
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {"timestamp": datetime.now(), "error": str(e)}
    
    async def place_crypto_order(self, session: aiohttp.ClientSession, order_num: int) -> Dict[str, Any]:
        """Place a single crypto order with conservative parameters"""
        
        symbol = self.symbols[order_num % len(self.symbols)]
        algorithm = self.algorithms[order_num % len(self.algorithms)]
        side = "BUY" if order_num % 2 == 0 else "SELL"
        
        # Conservative signal strength for smaller positions
        signal_strength = round(random.uniform(0.3, 0.6), 2)
        
        order_data = {
            "symbol": symbol,
            "side": side,
            "signal_strength": signal_strength,
            "urgency": algorithm,
            "strategy_id": f"marathon_test_{order_num:03d}",
            "reason": f"Marathon test #{order_num} - {algorithm} {symbol} {side}"
        }
        
        order_start_time = time.time()
        
        try:
            logger.info(f"📤 Order #{order_num}: {symbol} {side} {algorithm} (strength: {signal_strength})")
            
            async with session.post(
                f"{self.base_url}/api/signal",
                json=order_data,
                timeout=aiohttp.ClientTimeout(total=30)  # Reasonable timeout
            ) as response:
                
                response_time = time.time() - order_start_time
                
                if response.status == 200:
                    result_data = await response.json()
                    order_id = result_data.get('order_id', 'Unknown')
                    logger.info(f"✅ Order #{order_num} SUCCESS: {order_id} ({response_time:.2f}s)")
                    
                    order_result = {
                        "order_num": order_num,
                        "success": True,
                        "order_id": order_id,
                        "response_time": response_time,
                        "data": result_data,
                        "timestamp": datetime.now(),
                        **order_data
                    }
                    self.orders_placed.append(order_result)
                    return order_result
                    
                else:
                    error_text = await response.text()
                    logger.warning(f"❌ Order #{order_num} HTTP {response.status}: {error_text[:200]}")
                    
                    error_result = {
                        "order_num": order_num,
                        "success": False,
                        "error": f"HTTP {response.status}: {error_text}",
                        "response_time": response_time,
                        "timestamp": datetime.now(),
                        **order_data
                    }
                    self.failed_orders.append(error_result)
                    return error_result
                    
        except asyncio.TimeoutError:
            response_time = time.time() - order_start_time
            logger.error(f"⏰ Order #{order_num} TIMEOUT after {response_time:.1f}s")
            
            error_result = {
                "order_num": order_num,
                "success": False,
                "error": "Timeout",
                "response_time": response_time,
                "timestamp": datetime.now(),
                **order_data
            }
            self.failed_orders.append(error_result)
            return error_result
            
        except Exception as e:
            response_time = time.time() - order_start_time
            logger.error(f"💥 Order #{order_num} EXCEPTION: {str(e)}")
            
            error_result = {
                "order_num": order_num,
                "success": False,
                "error": str(e),
                "response_time": response_time,
                "timestamp": datetime.now(),
                **order_data
            }
            self.failed_orders.append(error_result)
            return error_result
    
    def should_stop_test(self) -> tuple[bool, str]:
        """Check if we should stop the test early due to issues"""
        
        # Time-based stop
        elapsed = datetime.now() - self.test_start_time
        if elapsed.total_seconds() > self.test_duration_hours * 3600:
            return True, f"Completed {self.test_duration_hours} hour test duration"
        
        # Order limit
        total_attempts = len(self.orders_placed) + len(self.failed_orders)
        if total_attempts >= self.max_orders_per_session:
            return True, f"Reached order limit ({self.max_orders_per_session})"
        
        # Health-based stops
        if len(self.failed_orders) >= 10:
            recent_failures = sum(1 for f in self.failed_orders[-5:] if 'timeout' in f.get('error', '').lower())
            if recent_failures >= 3:
                return True, "Multiple recent timeouts detected - possible system issues"
        
        # Success rate check (after at least 10 orders)
        if total_attempts >= 10:
            success_rate = len(self.orders_placed) / total_attempts
            if success_rate < 0.5:
                return True, f"Low success rate ({success_rate:.1%}) - stopping test"
        
        return False, ""
    
    async def run_marathon_test(self):
        """Execute the full 2-3 hour crypto trading marathon"""
        
        logger.info("🚀 CRYPTO TRADING MARATHON STARTING")
        logger.info("=" * 80)
        logger.info(f"📊 Test Parameters:")
        logger.info(f"   Duration: {self.test_duration_hours} hours")
        logger.info(f"   Symbols: {', '.join(self.symbols)}")
        logger.info(f"   Algorithms: {', '.join(self.algorithms)}")
        logger.info(f"   Order interval: {self.order_interval}s ({self.order_interval/60:.1f} minutes)")
        logger.info(f"   Max orders: {self.max_orders_per_session}")
        logger.info(f"   Start time: {self.test_start_time}")
        logger.info("=" * 80)
        
        timeout = aiohttp.ClientTimeout(total=60, connect=10)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            
            # Initial health check
            logger.info("🔍 Initial system health check...")
            initial_health = await self.check_system_health(session)
            logger.info(f"📊 Initial health: {initial_health.get('trading_server_status', {}).get('components', {})}")
            
            order_num = 1
            last_health_check = time.time()
            
            while True:
                
                # Check if we should stop
                should_stop, reason = self.should_stop_test()
                if should_stop:
                    logger.info(f"🏁 Stopping test: {reason}")
                    break
                
                # Health check every 15 minutes
                if time.time() - last_health_check > 900:  # 15 minutes
                    logger.info("🔍 Periodic health check...")
                    health = await self.check_system_health(session)
                    
                    # Check for concerning patterns
                    system_health = health.get('system_health', {})
                    if 'resources' in system_health:
                        active_tasks = system_health['resources'].get('active_monitoring_tasks', 0)
                        thread_pool_active = system_health['resources'].get('thread_pool_active', 0)
                        
                        logger.info(f"📊 System resources: {active_tasks} monitoring tasks, {thread_pool_active} active threads")
                        
                        # Warning if thread pool getting full
                        if thread_pool_active > 40:
                            logger.warning(f"⚠️  Thread pool usage high: {thread_pool_active}/50 threads")
                        
                        if active_tasks > 45:
                            logger.warning(f"⚠️  High monitoring task count: {active_tasks}")
                    
                    last_health_check = time.time()
                
                # Place order
                logger.info(f"⏰ Order {order_num} | Elapsed: {(datetime.now() - self.test_start_time).total_seconds()/3600:.2f}h")
                await self.place_crypto_order(session, order_num)
                
                # Wait between orders (crucial to avoid thread exhaustion)
                if order_num < self.max_orders_per_session:
                    logger.info(f"⏸️  Waiting {self.order_interval}s before next order...")
                    await asyncio.sleep(self.order_interval)
                
                order_num += 1
            
            # Final health check
            logger.info("🔍 Final system health check...")
            final_health = await self.check_system_health(session)
        
        # Generate final report
        self.generate_final_report()
    
    def generate_final_report(self):
        """Generate comprehensive test report"""
        
        total_orders = len(self.orders_placed) + len(self.failed_orders)
        success_rate = len(self.orders_placed) / total_orders if total_orders > 0 else 0
        test_duration = datetime.now() - self.test_start_time
        
        logger.info("")
        logger.info("=" * 80)
        logger.info("📊 CRYPTO TRADING MARATHON - FINAL REPORT")
        logger.info("=" * 80)
        
        logger.info(f"⏰ Test Duration: {test_duration}")
        logger.info(f"📊 Total Orders Attempted: {total_orders}")
        logger.info(f"✅ Successful Orders: {len(self.orders_placed)}")
        logger.info(f"❌ Failed Orders: {len(self.failed_orders)}")
        logger.info(f"📈 Success Rate: {success_rate:.1%}")
        
        if self.orders_placed:
            avg_response_time = sum(o['response_time'] for o in self.orders_placed) / len(self.orders_placed)
            logger.info(f"⚡ Average Response Time: {avg_response_time:.2f}s")
        
        # Algorithm breakdown
        logger.info(f"\n📋 Algorithm Breakdown:")
        for algo in self.algorithms:
            algo_orders = [o for o in self.orders_placed if o.get('urgency') == algo]
            logger.info(f"   {algo.upper()}: {len(algo_orders)} orders")
        
        # Symbol breakdown
        logger.info(f"\n📋 Symbol Breakdown:")
        for symbol in self.symbols:
            symbol_orders = [o for o in self.orders_placed if o.get('symbol') == symbol]
            logger.info(f"   {symbol}: {len(symbol_orders)} orders")
        
        # Health check summary
        logger.info(f"\n🏥 Health Checks: {len(self.system_health_checks)} performed")
        
        # Save detailed report
        report_data = {
            "test_summary": {
                "start_time": self.test_start_time.isoformat(),
                "end_time": datetime.now().isoformat(),
                "duration_hours": test_duration.total_seconds() / 3600,
                "total_orders": total_orders,
                "successful_orders": len(self.orders_placed),
                "failed_orders": len(self.failed_orders),
                "success_rate": success_rate
            },
            "orders_placed": self.orders_placed,
            "failed_orders": self.failed_orders,
            "health_checks": self.system_health_checks
        }
        
        report_filename = f"crypto_marathon_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_filename, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        
        logger.info(f"💾 Detailed report saved: {report_filename}")
        
        # Final assessment
        if success_rate >= 0.9:
            logger.info("🎉 MARATHON TEST: ✅ EXCELLENT - System performed well under sustained load")
        elif success_rate >= 0.7:
            logger.info("👍 MARATHON TEST: ✅ GOOD - System mostly stable with some issues")
        elif success_rate >= 0.5:
            logger.info("⚠️  MARATHON TEST: ⚠️  CONCERNING - System had significant issues")
        else:
            logger.info("💥 MARATHON TEST: ❌ FAILED - System not suitable for production")
        
        logger.info("=" * 80)

async def main():
    """Run the crypto trading marathon"""
    marathon = CryptoTradingMarathon()
    try:
        await marathon.run_marathon_test()
    except KeyboardInterrupt:
        logger.info("\n⚠️  Marathon interrupted by user")
        marathon.generate_final_report()
    except Exception as e:
        logger.error(f"\n💥 Marathon failed with exception: {e}")
        marathon.generate_final_report()
        raise

if __name__ == "__main__":
    asyncio.run(main())