#!/usr/bin/env python3
"""
REALISM VALIDATOR
Validates paper trades against real market data to ensure realistic execution.
Pulls tick and quote data around trade time to verify fills are legitimate.
"""

import os
import sys
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

sys.path.append('/Users/toshan/PycharmProjects/Orion')
load_dotenv()

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockTradesRequest, StockQuotesRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame


class RealismValidator:
    """
    Validates trade executions against real market data.
    Accounts for paper trading delay (10-15min behind real market).
    """
    
    def __init__(self):
        # Initialize Alpaca client for market data
        self.alpaca_client = StockHistoricalDataClient(
            api_key=os.getenv('ALPACA_API_KEY'),
            secret_key=os.getenv('ALPACA_SECRET_KEY')
        )
        
        # Paper trading delay (TWS paper is 10-15min delayed)
        # NOTE: IB already provides delayed timestamps, so we don't subtract again
        self.PAPER_DELAY_MINUTES = 0  # IB timestamps are already delayed
        
        # Timezone for market data (US Eastern)
        self.market_tz = ZoneInfo("America/New_York")
        
        # MongoDB for storing validation results
        from pymongo import MongoClient
        mongo_uri = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
        self.db = MongoClient(mongo_uri)['orion']
        self.validations = self.db['trade_validations']
        
        print("✅ RealismValidator initialized")
    
    def validate_execution(self, execution_data: Dict) -> Dict:
        """
        Validate a trade execution against real market data.
        
        Args:
            execution_data: {
                'symbol': 'SPY',
                'side': 'BUY',
                'quantity': 100,
                'fill_price': 631.50,
                'fill_time': datetime,
                'order_id': 123,
                'plan_id': 'abc-123'
            }
        
        Returns:
            Validation result with realism metrics
        """
        
        symbol = execution_data['symbol']
        fill_price = execution_data['fill_price']
        fill_time = execution_data['fill_time']
        side = execution_data['side']
        
        # Ensure fill_time has timezone info (should be ET from IB)
        if not fill_time.tzinfo:
            # If no timezone, assume Eastern Time
            fill_time = fill_time.replace(tzinfo=self.market_tz)
        elif fill_time.tzinfo != self.market_tz:
            # Convert to Eastern if different timezone
            fill_time = fill_time.astimezone(self.market_tz)
        
        print(f"\n🔍 VALIDATING EXECUTION: {symbol} {side} @ ${fill_price:.2f}")
        print(f"   Fill time (ET): {fill_time.strftime('%I:%M:%S %p')} (IB paper - already delayed)")
        
        # Check if we're after market hours
        market_close = fill_time.replace(hour=16, minute=0, second=0, microsecond=0)
        market_open = fill_time.replace(hour=9, minute=30, second=0, microsecond=0)
        
        is_after_hours = fill_time > market_close or fill_time < market_open
        
        if is_after_hours:
            print(f"   ⚠️ After-hours execution detected")
            # For after-hours, we should pull ACTUAL afterhours data!
            # IB paper trading is delayed, so the timestamp is already delayed
            # We can directly use it to get historical afterhours data
            real_market_time = fill_time
            print(f"   Using actual afterhours time: {real_market_time.strftime('%I:%M:%S %p ET')}")
            print(f"   Note: Alpaca provides afterhours data with premium API")
        else:
            # During market hours - IB already provides delayed timestamps
            # The fill_time from IB paper trading is already 10-15 minutes delayed
            # So we use it directly to match real market data
            real_market_time = fill_time
            print(f"   Using IB fill time directly (already delayed): {real_market_time}")
        
        # Get market data window (±2 minutes around execution)
        # For premium API, we can get more granular data
        window_start = real_market_time - timedelta(minutes=2)
        window_end = real_market_time + timedelta(minutes=2)
        
        print(f"   Window: {window_start.strftime('%H:%M:%S')} to {window_end.strftime('%H:%M:%S')} ET")
        
        # Fetch real market data
        quotes_data = self._fetch_quotes(symbol, window_start, window_end)
        trades_data = self._fetch_trades(symbol, window_start, window_end)
        
        # Analyze realism
        validation_result = self._analyze_realism(
            execution_data,
            quotes_data,
            trades_data,
            real_market_time
        )
        
        # Save validation data
        validation_doc = {
            'order_id': execution_data.get('order_id'),
            'plan_id': execution_data.get('plan_id'),
            'symbol': symbol,
            'side': side,
            'quantity': execution_data['quantity'],
            'fill_price': fill_price,
            'fill_time': fill_time.isoformat(),
            'real_market_time': real_market_time.isoformat(),
            'validation': validation_result,
            'market_data': {
                'quotes': quotes_data,
                'trades': trades_data
            },
            'timestamp': datetime.now().isoformat()
        }
        
        self.validations.insert_one(validation_doc)
        
        # Print summary
        self._print_validation_summary(validation_result)
        
        return validation_result
    
    def _fetch_quotes(self, symbol: str, start: datetime, end: datetime) -> Dict:
        """Fetch quote data from Alpaca"""
        
        quotes_list = []
        
        # First try historical quotes with proper UTC conversion
        try:
            # CRITICAL: Convert to UTC for Alpaca API
            # Paper trading is 10 minutes delayed, so we already adjusted the time
            start_utc = start.astimezone(ZoneInfo("UTC")) if start.tzinfo else start.replace(tzinfo=self.market_tz).astimezone(ZoneInfo("UTC"))
            end_utc = end.astimezone(ZoneInfo("UTC")) if end.tzinfo else end.replace(tzinfo=self.market_tz).astimezone(ZoneInfo("UTC"))
            
            print(f"      Fetching quotes: {start_utc.strftime('%H:%M:%S')} to {end_utc.strftime('%H:%M:%S')} UTC")
            
            req = StockQuotesRequest(
                symbol_or_symbols=[symbol],
                start=start_utc,
                end=end_utc,
                limit=10000,  # Get more quotes with premium
                feed='sip',  # Use SIP feed with premium
                asof=None  # Get all data including afterhours
            )
            
            quotes_response = self.alpaca_client.get_stock_quotes(req)
            
            # Handle the response properly based on alpaca-py documentation
            if quotes_response and quotes_response.data:
                # Access the data dictionary
                if symbol in quotes_response.data:
                    quote_data = quotes_response.data[symbol]
                    for quote in quote_data:
                        quotes_list.append({
                            'time': quote.timestamp.isoformat(),
                            'bid': float(quote.bid_price),
                            'ask': float(quote.ask_price),
                            'bid_size': int(quote.bid_size),
                            'ask_size': int(quote.ask_size)
                        })
                
                if quotes_list:
                    print(f"      ✅ Got {len(quotes_list)} historical quotes from SIP feed")
            
        except Exception as e:
            print(f"      ⚠️ Historical quotes failed: {str(e)[:100]}")
        
        # If no historical data, try latest quote as fallback
        if not quotes_list:
            try:
                from alpaca.data.requests import StockLatestQuoteRequest
                req = StockLatestQuoteRequest(symbol_or_symbols=[symbol])
                latest = self.alpaca_client.get_stock_latest_quote(req)
                
                if latest and latest.data and symbol in latest.data:
                    quote = latest.data[symbol]
                    quotes_list.append({
                        'time': quote.timestamp.isoformat(),
                        'bid': float(quote.bid_price),
                        'ask': float(quote.ask_price),
                        'bid_size': int(quote.bid_size),
                        'ask_size': int(quote.ask_size)
                    })
                    print(f"      ✅ Using latest quote: ${quote.bid_price:.2f} x ${quote.ask_price:.2f}")
            except Exception as e:
                print(f"      ❌ Latest quote also failed: {str(e)[:100]}")
        
        return {
            'count': len(quotes_list),
            'data': quotes_list,
            'summary': self._summarize_quotes(quotes_list) if quotes_list else {}
        }
    
    def _fetch_trades(self, symbol: str, start: datetime, end: datetime) -> Dict:
        """Fetch trade data from Alpaca"""
        
        trades_list = []
        
        # First try historical trades with proper UTC conversion
        try:
            # CRITICAL: Convert to UTC for Alpaca API
            start_utc = start.astimezone(ZoneInfo("UTC")) if start.tzinfo else start.replace(tzinfo=self.market_tz).astimezone(ZoneInfo("UTC"))
            end_utc = end.astimezone(ZoneInfo("UTC")) if end.tzinfo else end.replace(tzinfo=self.market_tz).astimezone(ZoneInfo("UTC"))
            
            print(f"      Fetching trades: {start_utc.strftime('%H:%M:%S')} to {end_utc.strftime('%H:%M:%S')} UTC")
            
            req = StockTradesRequest(
                symbol_or_symbols=[symbol],
                start=start_utc,
                end=end_utc,
                limit=10000,  # Get more trades with premium
                feed='sip',  # Use SIP feed with premium
                asof=None  # Get all data including afterhours
            )
            
            trades_response = self.alpaca_client.get_stock_trades(req)
            
            # Handle the response properly based on alpaca-py documentation  
            if trades_response and trades_response.data:
                # Access the data dictionary
                if symbol in trades_response.data:
                    trade_data = trades_response.data[symbol]
                    for trade in trade_data:
                        trades_list.append({
                            'time': trade.timestamp.isoformat(),
                            'price': float(trade.price),
                            'size': int(trade.size),
                            'exchange': trade.exchange if hasattr(trade, 'exchange') else 'UNK'
                        })
                
                if trades_list:
                    print(f"      ✅ Got {len(trades_list)} historical trades from SIP feed")
            
        except Exception as e:
            print(f"      ⚠️ Historical trades failed: {str(e)[:100]}")
        
        # If no historical data, try latest trade as fallback
        if not trades_list:
            try:
                from alpaca.data.requests import StockLatestTradeRequest
                req = StockLatestTradeRequest(symbol_or_symbols=[symbol])
                latest = self.alpaca_client.get_stock_latest_trade(req)
                
                if latest and latest.data and symbol in latest.data:
                    trade = latest.data[symbol]
                    trades_list.append({
                        'time': trade.timestamp.isoformat(),
                        'price': float(trade.price),
                        'size': int(trade.size),
                        'exchange': trade.exchange if hasattr(trade, 'exchange') else 'UNK'
                    })
                    print(f"      ✅ Using latest trade: ${trade.price:.2f} x {trade.size}")
            except Exception as e:
                print(f"      ❌ Latest trade also failed: {str(e)[:100]}")
        
        return {
            'count': len(trades_list),
            'data': trades_list,
            'summary': self._summarize_trades(trades_list) if trades_list else {}
        }
    
    def _summarize_quotes(self, quotes: List[Dict]) -> Dict:
        """Summarize quote data"""
        
        if not quotes:
            return {}
        
        bids = [q['bid'] for q in quotes]
        asks = [q['ask'] for q in quotes]
        spreads = [q['ask'] - q['bid'] for q in quotes]
        
        return {
            'bid_range': [min(bids), max(bids)],
            'ask_range': [min(asks), max(asks)],
            'avg_bid': sum(bids) / len(bids),
            'avg_ask': sum(asks) / len(asks),
            'avg_spread': sum(spreads) / len(spreads),
            'min_spread': min(spreads),
            'max_spread': max(spreads)
        }
    
    def _summarize_trades(self, trades: List[Dict]) -> Dict:
        """Summarize trade data"""
        
        if not trades:
            return {}
        
        prices = [t['price'] for t in trades]
        sizes = [t['size'] for t in trades]
        
        return {
            'price_range': [min(prices), max(prices)],
            'avg_price': sum(prices) / len(prices),
            'total_volume': sum(sizes),
            'avg_size': sum(sizes) / len(sizes),
            'num_trades': len(trades)
        }
    
    def _analyze_realism(self, execution: Dict, quotes: Dict, trades: Dict, 
                        real_time: datetime) -> Dict:
        """
        Analyze if the execution was realistic based on market data.
        """
        
        fill_price = execution['fill_price']
        side = execution['side']
        
        result = {
            'is_realistic': False,
            'confidence': 0.0,
            'reasons': [],
            'metrics': {}
        }
        
        # Check against quotes
        if quotes['summary']:
            avg_bid = quotes['summary']['avg_bid']
            avg_ask = quotes['summary']['avg_ask']
            avg_spread = quotes['summary']['avg_spread']
            
            # Calculate position in spread
            if side == 'BUY':
                # Buy fills should be near ask
                expected_price = avg_ask
                slippage = fill_price - expected_price
                spread_position = (fill_price - avg_bid) / (avg_ask - avg_bid) if avg_ask > avg_bid else 0.5
            else:
                # Sell fills should be near bid
                expected_price = avg_bid
                slippage = expected_price - fill_price
                spread_position = (avg_ask - fill_price) / (avg_ask - avg_bid) if avg_ask > avg_bid else 0.5
            
            result['metrics']['expected_price'] = expected_price
            result['metrics']['slippage'] = slippage
            result['metrics']['spread_position'] = spread_position
            result['metrics']['avg_spread'] = avg_spread
            
            # Check if price is within reasonable bounds
            bid_range = quotes['summary']['bid_range']
            ask_range = quotes['summary']['ask_range']
            
            if side == 'BUY':
                # Buy should be between bid and slightly above ask
                if bid_range[0] <= fill_price <= ask_range[1] * 1.01:
                    result['reasons'].append(f"Price within quote range [{bid_range[0]:.2f}, {ask_range[1]:.2f}]")
                    result['confidence'] += 0.4
                else:
                    result['reasons'].append(f"Price OUTSIDE quote range")
            else:
                # Sell should be between slightly below bid and ask
                if bid_range[0] * 0.99 <= fill_price <= ask_range[1]:
                    result['reasons'].append(f"Price within quote range [{bid_range[0]:.2f}, {ask_range[1]:.2f}]")
                    result['confidence'] += 0.4
                else:
                    result['reasons'].append(f"Price OUTSIDE quote range")
        
        # Check against trades
        if trades['summary']:
            trade_range = trades['summary']['price_range']
            avg_trade = trades['summary']['avg_price']
            
            result['metrics']['avg_trade_price'] = avg_trade
            result['metrics']['trade_range'] = trade_range
            result['metrics']['total_volume'] = trades['summary']['total_volume']
            
            # Check if fill is within trade range
            if trade_range[0] * 0.999 <= fill_price <= trade_range[1] * 1.001:
                result['reasons'].append(f"Price within trade range [{trade_range[0]:.2f}, {trade_range[1]:.2f}]")
                result['confidence'] += 0.3
                
                # Check proximity to average trade
                deviation = abs(fill_price - avg_trade) / avg_trade
                if deviation < 0.002:  # Within 0.2%
                    result['reasons'].append(f"Close to avg trade price (dev: {deviation:.2%})")
                    result['confidence'] += 0.2
                elif deviation < 0.005:  # Within 0.5%
                    result['reasons'].append(f"Reasonable deviation from avg (dev: {deviation:.2%})")
                    result['confidence'] += 0.1
            else:
                result['reasons'].append(f"Price OUTSIDE trade range")
        
        # Data quality check - with premium we should get more data
        if quotes['count'] < 100:
            result['reasons'].append(f"Limited quote data ({quotes['count']} quotes)")
            result['confidence'] *= 0.9
        else:
            result['reasons'].append(f"Rich quote data ({quotes['count']} quotes)")
            result['confidence'] += 0.1
        
        if trades['count'] < 50:
            result['reasons'].append(f"Limited trade data ({trades['count']} trades)")
            result['confidence'] *= 0.9
        else:
            result['reasons'].append(f"Rich trade data ({trades['count']} trades)")
            result['confidence'] += 0.1
        
        # Final determination
        result['is_realistic'] = result['confidence'] >= 0.5
        
        # Add paper trading note
        result['notes'] = "IB paper trading timestamps are already delayed 10-15min"
        
        return result
    
    def _print_validation_summary(self, result: Dict):
        """Print validation summary"""
        
        print(f"\n📊 VALIDATION RESULT:")
        
        if result['is_realistic']:
            print(f"   ✅ REALISTIC (confidence: {result['confidence']:.1%})")
        else:
            print(f"   ❌ UNREALISTIC (confidence: {result['confidence']:.1%})")
        
        if 'metrics' in result:
            m = result['metrics']
            if 'slippage' in m:
                print(f"   Slippage: ${m['slippage']:.4f}")
            if 'spread_position' in m:
                print(f"   Spread position: {m['spread_position']:.1%}")
            if 'total_volume' in m:
                print(f"   Market volume: {m['total_volume']:,}")
        
        print(f"\n   Reasons:")
        for reason in result.get('reasons', []):
            print(f"   • {reason}")
    
    def batch_validate(self, plan_id: str) -> Dict:
        """
        Validate all executions for a plan.
        """
        
        from order_manager import OrderManager
        order_manager = OrderManager()
        
        orders = order_manager.get_plan_orders(plan_id)
        
        if not orders:
            print(f"❌ No orders found for plan {plan_id}")
            return {}
        
        print(f"\n🔍 BATCH VALIDATION for plan {plan_id[:8]}...")
        print(f"   Found {len(orders)} orders")
        
        validations = []
        
        for order in orders:
            if order.get('status') == 'FILLED' and order.get('fill_time'):
                execution_data = {
                    'symbol': order['symbol'],
                    'side': order['side'],
                    'quantity': order.get('filled_quantity', order['quantity']),
                    'fill_price': order['avg_fill_price'],
                    'fill_time': datetime.fromisoformat(order['fill_time']),
                    'order_id': order['order_id'],
                    'plan_id': plan_id
                }
                
                validation = self.validate_execution(execution_data)
                validations.append(validation)
        
        # Summary
        realistic_count = sum(1 for v in validations if v['is_realistic'])
        avg_confidence = sum(v['confidence'] for v in validations) / len(validations) if validations else 0
        
        summary = {
            'plan_id': plan_id,
            'total_orders': len(orders),
            'validated': len(validations),
            'realistic': realistic_count,
            'unrealistic': len(validations) - realistic_count,
            'avg_confidence': avg_confidence,
            'validations': validations
        }
        
        print(f"\n📊 BATCH VALIDATION SUMMARY:")
        print(f"   Realistic: {realistic_count}/{len(validations)}")
        print(f"   Avg confidence: {avg_confidence:.1%}")
        
        return summary


def test_validator():
    """Test the realism validator with a sample execution"""
    
    validator = RealismValidator()
    
    # Sample execution (you would get this from actual order data)
    sample_execution = {
        'symbol': 'SPY',
        'side': 'BUY',
        'quantity': 100,
        'fill_price': 631.50,
        'fill_time': datetime.now(ZoneInfo("America/New_York")),
        'order_id': 'test_123',
        'plan_id': 'test_plan_456'
    }
    
    print("\n" + "="*60)
    print("🧪 TESTING REALISM VALIDATOR")
    print("="*60)
    
    result = validator.validate_execution(sample_execution)
    
    print("\n✅ Validation complete")
    print(f"   Result saved to MongoDB")
    
    return result


if __name__ == "__main__":
    test_validator()