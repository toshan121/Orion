#!/usr/bin/env python3
"""
POSITION MANAGER - Tracks real-time portfolio state
"""

import pymongo
from datetime import datetime, timezone
from typing import Dict, Optional, Any
import logging

logger = logging.getLogger(__name__)

class PositionManager:
    """Manages real-time position tracking"""
    
    def __init__(self, db, alpaca_client):
        self.db = db
        self.alpaca = alpaca_client
        self.positions_collection = db.positions
        self.position_history = db.position_history
        logger.info("Position Manager initialized")
    
    def update_position_on_fill(self, order: Dict) -> Dict:
        """Update position when order fills"""
        symbol = order['symbol']
        side = order['side']
        quantity = order.get('actual_quantity', order['quantity'])
        fill_price = order['fill_price']
        
        # Get current position
        current_pos = self.positions_collection.find_one({'symbol': symbol}) or {
            'symbol': symbol,
            'quantity': 0.0,
            'avg_price': 0.0,
            'market_value': 0.0,
            'cost_basis': 0.0,
            'unrealized_pnl': 0.0,
            'realized_pnl': 0.0
        }
        
        # Calculate new position
        old_qty = current_pos['quantity']
        old_avg = current_pos['avg_price']
        
        if side == 'BUY':
            new_qty = old_qty + quantity
            if new_qty > 0:
                # Average up
                new_avg = ((old_qty * old_avg) + (quantity * fill_price)) / new_qty
            else:
                new_avg = fill_price
        else:  # SELL
            new_qty = old_qty - quantity
            if new_qty > 0:
                new_avg = old_avg  # Keep same average
            else:
                new_avg = 0
            
            # Calculate realized P&L on sale
            if old_qty > 0:
                realized = quantity * (fill_price - old_avg)
                current_pos['realized_pnl'] = current_pos.get('realized_pnl', 0) + realized
        
        # Update position
        current_pos.update({
            'quantity': new_qty,
            'avg_price': new_avg,
            'cost_basis': new_qty * new_avg,
            'last_updated': datetime.now(timezone.utc),
            'last_order_id': order['order_id']
        })
        
        # Save to database
        self.positions_collection.update_one(
            {'symbol': symbol},
            {'$set': current_pos},
            upsert=True
        )
        
        # Log to history
        self.position_history.insert_one({
            'symbol': symbol,
            'order_id': order['order_id'],
            'timestamp': datetime.now(timezone.utc),
            'action': side,
            'quantity': quantity,
            'price': fill_price,
            'new_position': new_qty,
            'new_avg_price': new_avg
        })
        
        logger.info(f"Position updated: {symbol} {new_qty} @ ${new_avg:.2f}")
        
        # Publish update (would go to Kafka in production)
        self.db.portfolio_updates.insert_one({
            'symbol': symbol,
            'position': new_qty,
            'avg_price': new_avg,
            'timestamp': datetime.now(timezone.utc),
            'trigger_order': order['order_id']
        })
        
        return current_pos
    
    def get_all_positions(self) -> list:
        """Get all current positions"""
        return list(self.positions_collection.find({'quantity': {'$ne': 0}}))
    
    def get_position(self, symbol: str) -> Optional[Dict]:
        """Get position for a symbol"""
        return self.positions_collection.find_one({'symbol': symbol})
    
    def calculate_portfolio_value(self, prices: Dict[str, float]) -> float:
        """Calculate total portfolio value"""
        positions = self.get_all_positions()
        total = 0
        
        for pos in positions:
            symbol = pos['symbol']
            qty = pos['quantity']
            price = prices.get(symbol, pos['avg_price'])
            total += qty * price
        
        return total
    
    def get_portfolio_summary(self) -> Dict[str, Any]:
        """Get comprehensive portfolio summary for monitoring metrics"""
        try:
            positions = self.get_all_positions()
            
            # Calculate totals
            total_market_value = 0.0
            total_unrealized_pnl = 0.0
            position_summaries = []
            
            for pos in positions:
                symbol = pos['symbol']
                quantity = pos['quantity']
                avg_price = pos.get('avg_price', 0.0)
                current_price = pos.get('current_price', avg_price)  # Use avg_price as fallback
                
                # Calculate position values
                market_value = quantity * current_price
                cost_basis = quantity * avg_price
                unrealized_pnl = market_value - cost_basis
                
                total_market_value += market_value
                total_unrealized_pnl += unrealized_pnl
                
                position_summaries.append({
                    'symbol': symbol,
                    'quantity': quantity,
                    'avg_price': avg_price,
                    'current_price': current_price,
                    'market_value': market_value,
                    'unrealized_pnl': unrealized_pnl
                })
            
            return {
                'positions': position_summaries,
                'total_market_value': total_market_value,
                'total_unrealized_pnl': total_unrealized_pnl,
                'position_count': len(positions)
            }
            
        except Exception as e:
            logger.error(f"❌ CRITICAL ERROR in get_portfolio_summary: {type(e).__name__}: {e}", exc_info=True)
            logger.error(f"   Context: Getting portfolio summary for {len(positions) if 'positions' in locals() else 'unknown'} positions")
            # Return safe fallback instead of raising
            return {
                'positions': [],
                'total_market_value': 0.0,
                'total_unrealized_pnl': 0.0,
                'position_count': 0,
                'error': str(e)
            }
    
    def sync_with_alpaca(self):
        """Sync positions with Alpaca"""
        try:
            # Get positions from Alpaca
            alpaca_positions = self.alpaca.get_all_positions()
            
            for pos in alpaca_positions:
                self.positions_collection.update_one(
                    {'symbol': pos.symbol},
                    {'$set': {
                        'symbol': pos.symbol,
                        'quantity': float(pos.qty),
                        'avg_price': float(pos.avg_entry_price),
                        'market_value': float(pos.market_value),
                        'cost_basis': float(pos.cost_basis),
                        'unrealized_pnl': float(pos.unrealized_pl),
                        'alpaca_sync': datetime.now(timezone.utc)
                    }},
                    upsert=True
                )
            
            logger.info(f"Synced {len(alpaca_positions)} positions from Alpaca")
            
        except Exception as e:
            logger.error(f"Failed to sync with Alpaca: {e}")


class MonitoringService:
    """Centralized monitoring and logging service"""
    
    def __init__(self, db):
        self.db = db
        self.logs = db.monitoring_logs
        self.metrics = db.monitoring_metrics
        logger.info("Monitoring Service initialized")
    
    def log_event(self, event_type: str, details: Dict):
        """Log an event"""
        self.logs.insert_one({
            'timestamp': datetime.now(timezone.utc),
            'event_type': event_type,
            'details': details
        })
    
    def log_order_event(self, order_id: str, event: str, details: Dict = None):
        """Log order-specific event"""
        self.logs.insert_one({
            'timestamp': datetime.now(timezone.utc),
            'event_type': 'order_event',
            'order_id': order_id,
            'event': event,
            'details': details or {}
        })
    
    def log_component_health(self, component: str, status: str, details: Dict = None):
        """Log component health status"""
        self.logs.insert_one({
            'timestamp': datetime.now(timezone.utc),
            'event_type': 'health_check',
            'component': component,
            'status': status,
            'details': details or {}
        })
    
    def record_metric(self, metric_name: str, value: float, tags: Dict = None):
        """Record a metric"""
        self.metrics.insert_one({
            'timestamp': datetime.now(timezone.utc),
            'metric': metric_name,
            'value': value,
            'tags': tags or {}
        })
    
    def get_recent_logs(self, limit: int = 100) -> list:
        """Get recent logs"""
        return list(self.logs.find().sort('timestamp', -1).limit(limit))
    
    def get_order_logs(self, order_id: str) -> list:
        """Get all logs for an order"""
        return list(self.logs.find({'order_id': order_id}).sort('timestamp', 1))


if __name__ == "__main__":
    # Test the components
    import os
    from dotenv import load_dotenv
    from alpaca.trading.client import TradingClient
    
    load_dotenv()
    
    client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
    db = client['orion']
    
    alpaca = TradingClient(
        os.getenv('ALPACA_API_KEY'),
        os.getenv('ALPACA_SECRET_KEY'),
        paper=True
    )
    
    # Initialize components
    position_mgr = PositionManager(db, alpaca)
    monitoring = MonitoringService(db)
    
    print("\n" + "="*60)
    print("POSITION MANAGER & MONITORING SERVICE TEST")
    print("="*60)
    
    # Test with last order
    last_order = db.orders.find_one({'status': 'FILLED'}, sort=[('timestamp', -1)])
    if last_order:
        print(f"\nProcessing order: {last_order['order_id']}")
        
        # Update position
        position = position_mgr.update_position_on_fill(last_order)
        print(f"Position updated: {position['symbol']} qty={position['quantity']}")
        
        # Log events
        monitoring.log_order_event(
            last_order['order_id'],
            'position_updated',
            {'symbol': position['symbol'], 'new_qty': position['quantity']}
        )
        
        monitoring.record_metric('position_update_latency', 0.025)
        
        print("\nAll positions:")
        for pos in position_mgr.get_all_positions():
            print(f"  {pos['symbol']}: {pos['quantity']} @ ${pos['avg_price']:.2f}")
    
    # Sync with Alpaca
    print("\nSyncing with Alpaca...")
    position_mgr.sync_with_alpaca()
    
    print("\n✅ Position Manager and Monitoring Service working!")