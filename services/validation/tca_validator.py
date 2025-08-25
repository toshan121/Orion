#!/usr/bin/env python3
"""
TCA (Transaction Cost Analysis) Validator
Calculates slippage, market impact, and execution quality metrics
"""

import os
import redis
import json
import pymongo
from datetime import datetime, timezone
from typing import Dict, Optional
import structlog
from dotenv import load_dotenv

load_dotenv()

logger = structlog.get_logger()


class TCAValidator:
    """Validates trades and calculates TCA metrics"""
    
    def __init__(self):
        # Redis connection
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            decode_responses=True
        )
        
        # MongoDB connection
        self.mongo_client = pymongo.MongoClient(
            os.getenv('MONGO_CONNECTION_STRING', 'mongodb://admin:gapmining123@localhost:27017/')
        )
        self.db = self.mongo_client['orion']
        self.trades_collection = self.db['trades']
        self.orders_collection = self.db['orders']
        self.tca_collection = self.db['tca_metrics']
        
        print("✅ TCA Validator initialized")
        print("   Connected to MongoDB and Redis")
        
        # Track processed orders
        self.processed_orders = set()
    
    def get_market_price(self, symbol: str) -> Optional[float]:
        """Get current market price from broker gateway cache"""
        try:
            # Try to get from Redis cache
            price_data = self.redis_client.get(f'market_price:{symbol}')
            if price_data:
                return float(json.loads(price_data)['price'])
            
            # Fallback: use last trade price
            last_trade = self.trades_collection.find_one(
                {'symbol': symbol, 'status': 'FILLED'},
                sort=[('completed_at', -1)]
            )
            if last_trade:
                return last_trade['avg_price']
            
            return None
        except Exception as e:
            logger.error(f"Error getting market price: {e}")
            return None
    
    def calculate_slippage(self, trade: Dict) -> Dict:
        """Calculate slippage metrics for a trade"""
        
        symbol = trade['symbol']
        side = trade['side']
        filled_price = trade['avg_price']
        filled_quantity = trade['filled_quantity']
        
        # Get order details for requested price
        order = self.orders_collection.find_one({
            'parent_order_id': trade['parent_order_id']
        })
        
        if not order:
            logger.warning(f"Order not found for trade {trade['_id']}")
            requested_price = filled_price  # Fallback
            arrival_price = filled_price
        else:
            # Requested price (what the algo wanted)
            requested_price = order.get('price_hint', filled_price)
            
            # Arrival price (market price when order was created)
            arrival_price = order.get('arrival_price')
            if not arrival_price:
                # Try to get from market data
                arrival_price = self.get_market_price(symbol) or filled_price
        
        # Calculate slippage
        if side == 'BUY':
            # For buys: positive slippage means we paid more
            price_slippage = filled_price - requested_price
            arrival_slippage = filled_price - arrival_price
        else:
            # For sells: positive slippage means we received less
            price_slippage = requested_price - filled_price
            arrival_slippage = arrival_price - filled_price
        
        # Calculate basis points (1 bp = 0.01%)
        price_slippage_bps = (price_slippage / requested_price) * 10000 if requested_price > 0 else 0
        arrival_slippage_bps = (arrival_slippage / arrival_price) * 10000 if arrival_price > 0 else 0
        
        # Calculate costs
        slippage_cost = abs(price_slippage) * filled_quantity
        market_impact = abs(arrival_slippage) * filled_quantity
        
        # Get VWAP benchmark (simplified - use day's average)
        vwap = self.calculate_vwap(symbol)
        vwap_slippage = (filled_price - vwap) if vwap else 0
        vwap_slippage_bps = (vwap_slippage / vwap) * 10000 if vwap and vwap > 0 else 0
        
        return {
            'requested_price': requested_price,
            'arrival_price': arrival_price,
            'filled_price': filled_price,
            'vwap_benchmark': vwap,
            'price_slippage': round(price_slippage, 4),
            'price_slippage_bps': round(price_slippage_bps, 2),
            'arrival_slippage': round(arrival_slippage, 4),
            'arrival_slippage_bps': round(arrival_slippage_bps, 2),
            'vwap_slippage': round(vwap_slippage, 4) if vwap else None,
            'vwap_slippage_bps': round(vwap_slippage_bps, 2) if vwap else None,
            'slippage_cost': round(slippage_cost, 2),
            'market_impact': round(market_impact, 2),
            'execution_quality': self.rate_execution_quality(price_slippage_bps)
        }
    
    def calculate_vwap(self, symbol: str) -> Optional[float]:
        """Calculate VWAP for the symbol (simplified)"""
        try:
            # Get today's trades
            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            
            trades = list(self.trades_collection.find({
                'symbol': symbol,
                'status': 'FILLED',
                'completed_at': {'$gte': today}
            }))
            
            if not trades:
                return None
            
            total_value = sum(t['avg_price'] * t['filled_quantity'] for t in trades)
            total_volume = sum(t['filled_quantity'] for t in trades)
            
            return total_value / total_volume if total_volume > 0 else None
            
        except Exception as e:
            logger.error(f"Error calculating VWAP: {e}")
            return None
    
    def rate_execution_quality(self, slippage_bps: float) -> str:
        """Rate execution quality based on slippage"""
        abs_slippage = abs(slippage_bps)
        
        if abs_slippage < 1:
            return "EXCELLENT"
        elif abs_slippage < 5:
            return "GOOD"
        elif abs_slippage < 10:
            return "FAIR"
        elif abs_slippage < 20:
            return "POOR"
        else:
            return "UNACCEPTABLE"
    
    def send_alert(self, alert_type: str, severity: str, message: str, data: Dict):
        """Send alert to Redis for monitoring"""
        
        alert = {
            'type': alert_type,
            'severity': severity,  # INFO, WARNING, CRITICAL
            'message': message,
            'data': data,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        # Publish to alerts channel
        self.redis_client.publish('orion:alerts', json.dumps(alert))
        
        # Also save to alerts list for persistence
        self.redis_client.lpush('orion:alerts:history', json.dumps(alert))
        self.redis_client.ltrim('orion:alerts:history', 0, 999)  # Keep last 1000 alerts
        
        # Log based on severity
        if severity == 'CRITICAL':
            logger.error(f"🚨 CRITICAL ALERT: {message}")
        elif severity == 'WARNING':
            logger.warning(f"⚠️ WARNING: {message}")
        else:
            logger.info(f"ℹ️ INFO: {message}")
    
    def check_slippage_thresholds(self, metrics: Dict):
        """Check if slippage exceeds thresholds and send alerts"""
        
        symbol = metrics['symbol']
        side = metrics['side']
        slippage_bps = abs(metrics['price_slippage_bps'])
        
        # Define thresholds
        if slippage_bps > 20:
            self.send_alert(
                'EXCESSIVE_SLIPPAGE',
                'CRITICAL',
                f"Excessive slippage on {symbol} {side}: {slippage_bps:.2f} bps",
                metrics
            )
        elif slippage_bps > 10:
            self.send_alert(
                'HIGH_SLIPPAGE',
                'WARNING',
                f"High slippage on {symbol} {side}: {slippage_bps:.2f} bps",
                metrics
            )
        
        # Check execution quality
        if metrics['execution_quality'] in ['POOR', 'UNACCEPTABLE']:
            self.send_alert(
                'POOR_EXECUTION',
                'WARNING' if metrics['execution_quality'] == 'POOR' else 'CRITICAL',
                f"Poor execution quality on {symbol}: {metrics['execution_quality']}",
                metrics
            )
        
        # Check if trade took too long
        if 'execution_time' in metrics and metrics.get('execution_time', 0) > 10:
            self.send_alert(
                'SLOW_EXECUTION',
                'WARNING',
                f"Slow execution on {symbol}: {metrics['execution_time']} seconds",
                metrics
            )
    
    def validate_trade(self, trade_id: str) -> Dict:
        """Validate a trade and calculate all TCA metrics"""
        
        print(f"\n🔍 Validating trade: {trade_id}")
        
        # Get trade from MongoDB
        trade = self.trades_collection.find_one({'_id': trade_id})
        if not trade:
            trade = self.trades_collection.find_one({'parent_order_id': trade_id})
        
        if not trade:
            print(f"   ❌ Trade not found")
            return {'error': 'Trade not found'}
        
        print(f"   Symbol: {trade['symbol']}")
        print(f"   Side: {trade['side']}")
        print(f"   Filled: {trade['filled_quantity']} @ ${trade['avg_price']}")
        
        # Calculate slippage metrics
        metrics = self.calculate_slippage(trade)
        
        # Add timestamps
        now = datetime.now(timezone.utc)
        metrics['validated_at'] = now
        metrics['trade_id'] = trade['_id']
        metrics['parent_order_id'] = trade['parent_order_id']
        metrics['symbol'] = trade['symbol']
        metrics['side'] = trade['side']
        
        # Update trade with metrics
        result = self.trades_collection.update_one(
            {'_id': trade['_id']},
            {
                '$set': {
                    'requested_price': metrics['requested_price'],
                    'arrival_price': metrics['arrival_price'],
                    'vwap_benchmark': metrics['vwap_benchmark'],
                    'slippage': metrics['price_slippage'],
                    'slippage_bps': metrics['price_slippage_bps'],
                    'execution_quality': metrics['execution_quality'],
                    'updated_at': now
                }
            }
        )
        
        # Print MongoDB confirmation
        if result.modified_count > 0:
            print(f"\n✅ MongoDB Updated Successfully!")
            print(f"   Trade ID: {trade['_id']}")
            print(f"   Collection: trades")
            print(f"   Updated fields: slippage metrics, execution quality")
            
            # Get and print the updated record
            updated_trade = self.trades_collection.find_one({'_id': trade['_id']})
            print(f"\n📊 Final MongoDB Record:")
            print(f"   Symbol: {updated_trade['symbol']}")
            print(f"   Side: {updated_trade['side']}")
            print(f"   Quantity: {updated_trade['filled_quantity']}")
            print(f"   Avg Price: ${updated_trade['avg_price']:.2f}")
            print(f"   Requested Price: ${updated_trade.get('requested_price', 0):.2f}")
            print(f"   Arrival Price: ${updated_trade.get('arrival_price', 0):.2f}")
            print(f"   Slippage: {updated_trade.get('slippage_bps', 0):.2f} bps")
            print(f"   Execution Quality: {updated_trade.get('execution_quality', 'N/A')}")
            print(f"   Created: {updated_trade.get('created_at', 'N/A')}")
            print(f"   Updated: {updated_trade.get('updated_at', 'N/A')}")
            print(f"   MongoDB ID: {updated_trade['_id']}")
            
            # Send success alert
            self.send_alert(
                'TRADE_VALIDATED',
                'INFO',
                f"Trade {trade['_id']} validated and stored in MongoDB",
                {
                    'trade_id': str(trade['_id']),
                    'symbol': updated_trade['symbol'],
                    'slippage_bps': updated_trade.get('slippage_bps', 0),
                    'mongodb_status': 'STORED'
                }
            )
        else:
            print(f"⚠️ MongoDB update failed for trade {trade['_id']}")
        
        # Save to TCA collection
        self.tca_collection.insert_one(metrics)
        
        # Check thresholds and send alerts
        self.check_slippage_thresholds(metrics)
        
        # Send success alert if execution was excellent
        if metrics['execution_quality'] == 'EXCELLENT':
            self.send_alert(
                'EXCELLENT_EXECUTION',
                'INFO',
                f"Excellent execution on {symbol}: {abs(metrics['price_slippage_bps']):.2f} bps slippage",
                metrics
            )
        
        # Print results
        print(f"\n📊 TCA METRICS:")
        print(f"   Requested Price: ${metrics['requested_price']}")
        print(f"   Arrival Price: ${metrics['arrival_price']}")
        print(f"   Filled Price: ${trade['avg_price']}")
        if metrics['vwap_benchmark']:
            print(f"   VWAP Benchmark: ${metrics['vwap_benchmark']}")
        print(f"   Price Slippage: ${metrics['price_slippage']} ({metrics['price_slippage_bps']} bps)")
        print(f"   Arrival Slippage: ${metrics['arrival_slippage']} ({metrics['arrival_slippage_bps']} bps)")
        if metrics['vwap_slippage'] is not None:
            print(f"   VWAP Slippage: ${metrics['vwap_slippage']} ({metrics['vwap_slippage_bps']} bps)")
        print(f"   Slippage Cost: ${metrics['slippage_cost']}")
        print(f"   Market Impact: ${metrics['market_impact']}")
        print(f"   Execution Quality: {metrics['execution_quality']}")
        
        # Publish to Redis for monitoring
        self.redis_client.publish('orion:tca_metrics', json.dumps({
            'type': 'tca_validation',
            'timestamp': now.isoformat(),
            'data': {k: v for k, v in metrics.items() if k != 'validated_at'}
        }))
        
        return metrics
    
    def run(self):
        """Main loop - listen for completed trades"""
        print("\n" + "="*60)
        print("📈 TCA VALIDATOR RUNNING")
        print("="*60)
        
        # Subscribe to broker events
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe('orion:broker_events')
        print("📡 Subscribed to: orion:broker_events")
        
        # Process messages
        for message in pubsub.listen():
            if message['type'] == 'message':
                try:
                    # Parse message
                    data = json.loads(message['data'])
                    event_data = data.get('data', data)
                    
                    # Check if it's a filled trade
                    if event_data.get('status') == 'FILLED':
                        trade_id = event_data.get('parent_order_id')
                        if trade_id and trade_id not in self.processed_orders:
                            print(f"   🎯 LIFECYCLE COMPLETE - Starting validation")
                            self.processed_orders.add(trade_id)
                            # Validate the trade
                            self.validate_trade(trade_id)
                    
                except Exception as e:
                    print(f"❌ Error processing message: {e}")
                    import traceback
                    traceback.print_exc()


def main():
    """Run the TCA validator"""
    
    try:
        validator = TCAValidator()
        validator.run()
    except KeyboardInterrupt:
        print("\n⚠️ TCA Validator shutting down...")
    except Exception as e:
        print(f"🚨 CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()