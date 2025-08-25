#!/usr/bin/env python3
"""
Timezone Handler for Market Data
- Crypto: Keep in UTC (24/7 markets)
- Stocks: Convert to ET for market hours checking
"""

from datetime import datetime, timezone, timedelta
import pytz
from typing import Tuple, Optional

class MarketTimezone:
    """Handle timezone conversions for different asset types"""
    
    # Define timezones
    UTC = pytz.UTC
    ET = pytz.timezone('America/New_York')
    
    @staticmethod
    def parse_timestamp(timestamp_str: str, asset_type: str = 'stock') -> datetime:
        """
        Parse timestamp from Redis data
        Crypto stays in UTC, stocks convert to ET
        """
        
        # Handle ISO format with timezone
        if '+00:00' in timestamp_str or 'Z' in timestamp_str:
            # It's UTC
            dt_utc = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        else:
            # Assume UTC if no timezone
            dt_utc = datetime.fromisoformat(timestamp_str).replace(tzinfo=timezone.utc)
            
        if asset_type == 'crypto':
            # Keep crypto in UTC
            return dt_utc
        else:
            # Convert stocks to ET
            return dt_utc.astimezone(MarketTimezone.ET)
            
    @staticmethod
    def get_current_time(asset_type: str = 'stock') -> datetime:
        """Get current time in appropriate timezone"""
        
        now_utc = datetime.now(timezone.utc)
        
        if asset_type == 'crypto':
            return now_utc
        else:
            return now_utc.astimezone(MarketTimezone.ET)
            
    @staticmethod
    def is_market_open(asset_type: str = 'stock', dt: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Check if market is open
        Returns (is_open, session_type)
        """
        
        if asset_type == 'crypto':
            # Crypto is always open
            return True, 'REGULAR'
            
        # For stocks, check ET market hours
        if dt is None:
            dt = MarketTimezone.get_current_time('stock')
        elif dt.tzinfo is None:
            dt = MarketTimezone.ET.localize(dt)
        else:
            dt = dt.astimezone(MarketTimezone.ET)
            
        # Check if weekend
        if dt.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return False, 'WEEKEND'
            
        # Get time components
        current_time = dt.time()
        
        # Define market sessions (ET)
        pre_market_start = datetime.strptime('04:00', '%H:%M').time()
        market_open = datetime.strptime('09:30', '%H:%M').time()
        market_close = datetime.strptime('16:00', '%H:%M').time()
        after_hours_end = datetime.strptime('20:00', '%H:%M').time()
        
        # Check sessions
        if pre_market_start <= current_time < market_open:
            return True, 'PRE_MARKET'
        elif market_open <= current_time < market_close:
            return True, 'REGULAR'
        elif market_close <= current_time <= after_hours_end:
            return True, 'AFTER_HOURS'
        else:
            return False, 'CLOSED'
            
    @staticmethod
    def format_display_time(dt: datetime, asset_type: str = 'stock') -> str:
        """Format time for display"""
        
        if asset_type == 'crypto':
            # Show UTC for crypto
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.strftime('%Y-%m-%d %H:%M:%S UTC')
        else:
            # Show ET for stocks
            if dt.tzinfo is None:
                dt = MarketTimezone.ET.localize(dt)
            else:
                dt = dt.astimezone(MarketTimezone.ET)
            return dt.strftime('%Y-%m-%d %H:%M:%S ET')
            
    @staticmethod
    def get_data_age(timestamp_str: str, asset_type: str = 'stock') -> Tuple[float, str]:
        """
        Get age of data in seconds and human-readable format
        """
        
        data_time = MarketTimezone.parse_timestamp(timestamp_str, asset_type)
        current_time = MarketTimezone.get_current_time(asset_type)
        
        age_seconds = (current_time - data_time).total_seconds()
        
        # Format age
        if age_seconds < 60:
            age_str = f"{age_seconds:.0f}s"
        elif age_seconds < 3600:
            age_str = f"{age_seconds/60:.0f}m"
        elif age_seconds < 86400:
            age_str = f"{age_seconds/3600:.1f}h"
        else:
            age_str = f"{age_seconds/86400:.1f}d"
            
        return age_seconds, age_str
        
    @staticmethod
    def get_session_info(asset_type: str = 'stock') -> dict:
        """Get detailed session information"""
        
        current_time = MarketTimezone.get_current_time(asset_type)
        is_open, session = MarketTimezone.is_market_open(asset_type, current_time)
        
        info = {
            'asset_type': asset_type,
            'current_time': MarketTimezone.format_display_time(current_time, asset_type),
            'is_open': is_open,
            'session': session,
            'timezone': 'UTC' if asset_type == 'crypto' else 'ET'
        }
        
        if asset_type == 'stock' and not is_open:
            # Calculate time until next open
            et_now = current_time
            
            # Find next market open
            if et_now.hour < 4:  # Before pre-market
                next_open = et_now.replace(hour=4, minute=0, second=0)
            elif et_now.hour >= 20:  # After after-hours
                next_open = (et_now + timedelta(days=1)).replace(hour=4, minute=0, second=0)
            else:  # Weekend or holiday
                days_ahead = 1
                next_open = et_now + timedelta(days=days_ahead)
                while next_open.weekday() >= 5:  # Skip to Monday
                    days_ahead += 1
                    next_open = et_now + timedelta(days=days_ahead)
                next_open = next_open.replace(hour=4, minute=0, second=0)
                
            time_until = (next_open - et_now).total_seconds()
            hours_until = time_until / 3600
            
            info['next_open'] = MarketTimezone.format_display_time(next_open, 'stock')
            info['hours_until_open'] = round(hours_until, 1)
            
        return info

# Example usage and testing
def test_timezone_handler():
    """Test timezone handling"""
    
    print("=" * 60)
    print("TIMEZONE HANDLER TEST")
    print("=" * 60)
    
    # Test crypto timestamp (should stay UTC)
    crypto_timestamp = "2025-08-15T00:39:26.300791+00:00"
    crypto_dt = MarketTimezone.parse_timestamp(crypto_timestamp, 'crypto')
    print(f"\nCrypto timestamp: {crypto_timestamp}")
    print(f"Parsed (UTC): {MarketTimezone.format_display_time(crypto_dt, 'crypto')}")
    
    age_sec, age_str = MarketTimezone.get_data_age(crypto_timestamp, 'crypto')
    print(f"Data age: {age_str}")
    
    # Test stock timestamp (should convert to ET)
    stock_timestamp = "2025-08-15T14:30:00+00:00"  # 2:30 PM UTC = 10:30 AM ET
    stock_dt = MarketTimezone.parse_timestamp(stock_timestamp, 'stock')
    print(f"\nStock timestamp: {stock_timestamp}")
    print(f"Parsed (ET): {MarketTimezone.format_display_time(stock_dt, 'stock')}")
    
    # Check market sessions
    print("\n" + "-" * 40)
    print("Market Sessions:")
    print("-" * 40)
    
    # Crypto session
    crypto_info = MarketTimezone.get_session_info('crypto')
    print(f"\nCrypto Market:")
    for key, value in crypto_info.items():
        print(f"  {key}: {value}")
        
    # Stock session
    stock_info = MarketTimezone.get_session_info('stock')
    print(f"\nStock Market:")
    for key, value in stock_info.items():
        print(f"  {key}: {value}")
        
    # Test different times for stocks
    print("\n" + "-" * 40)
    print("Stock Market Hours Test (ET):")
    print("-" * 40)
    
    test_times = [
        ("03:00", "Before pre-market"),
        ("05:00", "Pre-market"),
        ("09:45", "Regular hours"),
        ("15:45", "Regular hours"),
        ("16:30", "After hours"),
        ("20:30", "Closed"),
    ]
    
    for time_str, description in test_times:
        # Create ET time for today
        et_now = datetime.now(MarketTimezone.ET)
        hour, minute = map(int, time_str.split(':'))
        test_dt = et_now.replace(hour=hour, minute=minute, second=0)
        
        is_open, session = MarketTimezone.is_market_open('stock', test_dt)
        status = "OPEN" if is_open else "CLOSED"
        print(f"  {time_str} ET ({description}): {status} - {session}")

if __name__ == "__main__":
    test_timezone_handler()