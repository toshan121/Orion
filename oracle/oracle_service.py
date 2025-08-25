#!/usr/bin/env python3
"""
ORACLE SERVICE - Standalone Alpha Generator
Looks 10 minutes into the future and generates trading signals
Designed to be completely independent and Docker-ready
"""

import os
import sys
import time
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import asyncio
from dataclasses import dataclass
import numpy as np

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.data_fetcher import DataFetcher
from strategies.lookahead_strategy import LookaheadStrategy
from strategies.scenario_strategy import ScenarioStrategy
from strategies.comprehensive_tester import ComprehensiveTestStrategy
from publisher.signal_publisher import SignalPublisher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('Oracle')

@dataclass
class OracleConfig:
    """Oracle configuration"""
    lookahead_minutes: int = 10
    symbols: List[str] = None
    update_interval: int = 60  # seconds
    data_source: str = "alpaca"  # or "ib"
    signal_endpoint: str = "http://localhost:8000/api/v1/signal"
    environment: str = "development"
    strategy_type: str = "comprehensive"  # "lookahead", "scenario", or "comprehensive"
    
    def __post_init__(self):
        if self.symbols is None:
            self.symbols = ["SPY", "QQQ", "AAPL", "TSLA", "NVDA"]
    
    @classmethod
    def from_env(cls):
        """Create config from environment variables"""
        return cls(
            lookahead_minutes=int(os.getenv('ORACLE_LOOKAHEAD_MINUTES', '10')),
            symbols=os.getenv('ORACLE_SYMBOLS', 'SPY,QQQ,AAPL').split(','),
            update_interval=int(os.getenv('ORACLE_UPDATE_INTERVAL', '60')),
            data_source=os.getenv('ORACLE_DATA_SOURCE', 'alpaca'),
            signal_endpoint=os.getenv('ORACLE_SIGNAL_ENDPOINT', 
                                     'http://localhost:8000/api/v1/signal'),
            environment=os.getenv('ORACLE_ENVIRONMENT', 'development'),
            strategy_type=os.getenv('ORACLE_STRATEGY', 'comprehensive')
        )

class OracleService:
    """
    Main Oracle service that coordinates data, strategy, and publishing
    """
    
    def __init__(self, config: OracleConfig = None):
        self.config = config or OracleConfig.from_env()
        self.data_fetcher = DataFetcher(self.config)
        
        # Select strategy based on config
        if self.config.strategy_type == "comprehensive":
            self.strategy = ComprehensiveTestStrategy()
            logger.info("🧪 Using COMPREHENSIVE TEST strategy - Testing ALL algorithms")
            logger.info("⚠️ NO SILENT FAILURES - All errors will be logged")
        elif self.config.strategy_type == "scenario":
            self.strategy = ScenarioStrategy()
            logger.info("🎭 Using SCENARIO strategy for comprehensive testing")
        else:
            self.strategy = LookaheadStrategy(self.config)
            logger.info("🔮 Using LOOKAHEAD strategy")
            
        self.publisher = SignalPublisher(self.config)
        self.running = False
        
        logger.info(f"Oracle initialized - Environment: {self.config.environment}")
        logger.info(f"Symbols: {self.config.symbols}")
        logger.info(f"Strategy: {self.config.strategy_type}")
    
    async def run(self):
        """Main Oracle loop"""
        self.running = True
        logger.info("🔮 Oracle service starting...")
        
        while self.running:
            try:
                # Get current time
                now = datetime.now()
                logger.info(f"\n{'='*60}")
                logger.info(f"🕐 Oracle cycle at {now.strftime('%H:%M:%S')}")
                
                # Generate signals based on strategy type
                if self.config.strategy_type == "comprehensive":
                    # Comprehensive test strategy generates one signal at a time
                    signal = self.strategy.generate_signal()
                    signals = [signal] if signal else []
                    
                    # Update Redis with test status for TUI
                    import redis
                    try:
                        r = redis.Redis(host='localhost', port=6379)
                        status = self.strategy.get_status()
                        status['running'] = True
                        r.set("oracle:status", json.dumps(status))
                    except redis.ConnectionError:
                        logger.debug("Redis not available for status update")
                    except Exception as e:
                        logger.warning(f"Could not update Redis status: {e}")
                        
                elif self.config.strategy_type == "scenario":
                    # Scenario strategy doesn't need market data
                    signals = self.strategy.generate_signals(self.config.symbols)
                else:
                    # Fetch data for lookahead strategy
                    market_data = await self.data_fetcher.fetch_all_symbols()
                    
                    if not market_data:
                        logger.error("❌ CRITICAL: No market data available - THIS SHOULD NOT HAPPEN")
                        logger.error("Check data connections immediately!")
                        await asyncio.sleep(self.config.update_interval)
                        continue
                    
                    signals = self.strategy.analyze(market_data)
                
                if signals:
                    logger.info(f"📊 Generated {len(signals)} signals")
                    
                    # Publish each signal
                    for signal in signals:
                        success = await self.publisher.publish(signal)
                        if success:
                            logger.info(f"✅ Published signal for {signal['symbol']}")
                        else:
                            logger.error(f"❌ Failed to publish signal for {signal['symbol']}")
                else:
                    logger.info("No signals generated this cycle")
                
                # Wait for next cycle
                await asyncio.sleep(self.config.update_interval)
                
            except KeyboardInterrupt:
                logger.info("Oracle stopped by user")
                self.running = False
            except Exception as e:
                logger.error(f"Oracle error: {e}")
                await asyncio.sleep(10)  # Brief pause on error
    
    def stop(self):
        """Stop the Oracle service"""
        logger.info("Stopping Oracle service...")
        self.running = False

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Oracle Trading System')
    parser.add_argument('--symbols', type=str, help='Comma-separated symbols')
    parser.add_argument('--lookahead', type=int, default=10, help='Lookahead minutes')
    parser.add_argument('--interval', type=int, default=60, help='Update interval seconds')
    parser.add_argument('--endpoint', type=str, help='Signal endpoint URL')
    parser.add_argument('--test', action='store_true', help='Run in test mode')
    parser.add_argument('--strategy', type=str, default='scenario', 
                       choices=['scenario', 'lookahead'], help='Strategy type')
    
    args = parser.parse_args()
    
    # Create config
    config = OracleConfig()
    
    if args.symbols:
        config.symbols = args.symbols.split(',')
    if args.lookahead:
        config.lookahead_minutes = args.lookahead
    if args.interval:
        config.update_interval = args.interval
    if args.endpoint:
        config.signal_endpoint = args.endpoint
    if args.test:
        config.environment = 'test'
    if args.strategy:
        config.strategy_type = args.strategy
    
    # Create and run Oracle
    oracle = OracleService(config)
    
    try:
        asyncio.run(oracle.run())
    except KeyboardInterrupt:
        logger.info("\n✋ Oracle shutdown requested")
    finally:
        oracle.stop()
        logger.info("👋 Oracle service stopped")

if __name__ == "__main__":
    main()