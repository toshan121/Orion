#!/usr/bin/env python3
"""
MARKET HOURS VALIDATOR
Checks if market is open before allowing trades
Essential for preventing rejected orders
"""

import sys
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, Tuple, Optional
import holidays

sys.path.append('/Users/toshan/PycharmProjects/Orion')


class MarketHoursValidator:
    """Validates if market is open for trading"""
    
    def __init__(self):
        # Eastern Time Zone
        self.et_tz = ZoneInfo("America/New_York")
        
        # US market holidays
        self.us_holidays = holidays.US(years=range(2024, 2026))
        
        # Market hours (ET)
        self.regular_hours = {
            'premarket_start': time(4, 0),     # 4:00 AM ET
            'premarket_end': time(9, 30),      # 9:30 AM ET
            'regular_start': time(9, 30),      # 9:30 AM ET
            'regular_end': time(16, 0),        # 4:00 PM ET
            'afterhours_start': time(16, 0),   # 4:00 PM ET
            'afterhours_end': time(20, 0)      # 8:00 PM ET
        }
        
        # Early close days (1:00 PM ET close)
        self.early_close_dates = [
            datetime(2024, 11, 29).date(),  # Black Friday
            datetime(2024, 12, 24).date(),  # Christmas Eve
            datetime(2025, 11, 28).date(),  # Black Friday 2025
            datetime(2025, 12, 24).date(),  # Christmas Eve 2025
        ]
    
    def is_market_open(self, extended_hours: bool = False) -> Tuple[bool, str]:
        """
        Check if market is currently open
        
        Args:
            extended_hours: Include pre-market and after-hours
            
        Returns:
            (is_open, session_type) - session_type: 'CLOSED', 'PREMARKET', 'REGULAR', 'AFTERHOURS'
        """
        now = datetime.now(self.et_tz)
        current_date = now.date()
        current_time = now.time()
        
        # Check if holiday
        if current_date in self.us_holidays:
            return False, "CLOSED_HOLIDAY"
        
        # Check if weekend
        if now.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return False, "CLOSED_WEEKEND"
        
        # Check early close
        is_early_close = current_date in self.early_close_dates
        
        # Determine session
        if extended_hours:
            # Pre-market
            if self.regular_hours['premarket_start'] <= current_time < self.regular_hours['premarket_end']:
                return True, "PREMARKET"
            
            # Regular hours
            if is_early_close:
                if self.regular_hours['regular_start'] <= current_time < time(13, 0):
                    return True, "REGULAR"
            else:
                if self.regular_hours['regular_start'] <= current_time < self.regular_hours['regular_end']:
                    return True, "REGULAR"
            
            # After-hours (no after-hours on early close days)
            if not is_early_close:
                if self.regular_hours['afterhours_start'] <= current_time < self.regular_hours['afterhours_end']:
                    return True, "AFTERHOURS"
        else:
            # Regular hours only
            if is_early_close:
                if self.regular_hours['regular_start'] <= current_time < time(13, 0):
                    return True, "REGULAR"
            else:
                if self.regular_hours['regular_start'] <= current_time < self.regular_hours['regular_end']:
                    return True, "REGULAR"
        
        return False, "CLOSED"
    
    def get_next_open_time(self) -> Optional[datetime]:
        """Get the next market open time"""
        now = datetime.now(self.et_tz)
        
        # Start checking from next potential open
        check_date = now
        
        for _ in range(7):  # Check up to a week ahead
            # Next day
            if check_date.time() >= self.regular_hours['regular_start']:
                check_date = check_date.replace(hour=0, minute=0, second=0) + timedelta(days=1)
            
            # Skip weekends
            while check_date.weekday() >= 5:
                check_date += timedelta(days=1)
            
            # Skip holidays
            if check_date.date() in self.us_holidays:
                check_date += timedelta(days=1)
                continue
            
            # Found next open
            return check_date.replace(
                hour=self.regular_hours['regular_start'].hour,
                minute=self.regular_hours['regular_start'].minute,
                second=0,
                microsecond=0
            )
        
        return None
    
    def validate_order(self, order_data: Dict) -> Tuple[bool, Optional[str]]:
        """
        Validate if order can be placed based on market hours
        
        Returns:
            (is_valid, rejection_reason)
        """
        # Get current market status
        is_open, session = self.is_market_open(extended_hours=True)
        
        if not is_open:
            next_open = self.get_next_open_time()
            if next_open:
                hours_until = (next_open - datetime.now(self.et_tz)).total_seconds() / 3600
                return False, f"Market is {session}. Opens in {hours_until:.1f} hours"
            else:
                return False, f"Market is {session}"
        
        # Check if order type is appropriate for session
        order_type = order_data.get('order_type_hint', '')
        
        # Some strategies shouldn't run in extended hours
        if session in ['PREMARKET', 'AFTERHOURS']:
            restricted_strategies = ['VWAP', 'TWAP']  # These need regular hours volume
            if any(s in order_type for s in restricted_strategies):
                return False, f"{order_type} not allowed in {session}"
        
        return True, None
    
    def get_session_info(self) -> Dict:
        """Get detailed session information"""
        now = datetime.now(self.et_tz)
        is_open, session = self.is_market_open(extended_hours=True)
        
        info = {
            'current_time_et': now.strftime('%I:%M:%S %p ET'),
            'current_date': now.strftime('%Y-%m-%d'),
            'session': session,
            'is_open': is_open,
            'is_holiday': now.date() in self.us_holidays,
            'is_weekend': now.weekday() >= 5,
            'is_early_close': now.date() in self.early_close_dates
        }
        
        # Add time until next change
        if session == 'PREMARKET':
            info['session_ends'] = self.regular_hours['premarket_end'].strftime('%I:%M %p ET')
        elif session == 'REGULAR':
            if info['is_early_close']:
                info['session_ends'] = "01:00 PM ET"
            else:
                info['session_ends'] = self.regular_hours['regular_end'].strftime('%I:%M %p ET')
        elif session == 'AFTERHOURS':
            info['session_ends'] = self.regular_hours['afterhours_end'].strftime('%I:%M %p ET')
        else:
            next_open = self.get_next_open_time()
            if next_open:
                info['next_open'] = next_open.strftime('%Y-%m-%d %I:%M %p ET')
        
        return info


# Add to Risk Manager
def integrate_with_risk_manager():
    """Integration code for risk manager"""
    validator = MarketHoursValidator()
    
    def enhanced_validate_order(order_request: Dict) -> Tuple[bool, Optional[str]]:
        """Enhanced validation including market hours"""
        
        # First check market hours
        is_valid, reason = validator.validate_order(order_request)
        if not is_valid:
            return False, f"Market hours check failed: {reason}"
        
        # Then continue with other risk checks...
        # (existing risk validation code)
        
        return True, None
    
    return enhanced_validate_order


if __name__ == "__main__":
    # Test the validator
    from datetime import timedelta
    
    validator = MarketHoursValidator()
    
    print("🕐 Market Hours Validator Test")
    print("=" * 60)
    
    # Current status
    info = validator.get_session_info()
    print(f"\n📊 Current Market Status:")
    for key, value in info.items():
        print(f"   {key}: {value}")
    
    # Check if market is open
    is_open, session = validator.is_market_open()
    print(f"\n🏛️ Regular Hours Open: {is_open} ({session})")
    
    is_open, session = validator.is_market_open(extended_hours=True)
    print(f"🌙 Extended Hours Open: {is_open} ({session})")
    
    # Test order validation
    test_order = {
        'symbol': 'SPY',
        'side': 'BUY',
        'order_type_hint': 'MARKETABLE_LIMIT'
    }
    
    is_valid, reason = validator.validate_order(test_order)
    print(f"\n✅ Order Validation: {'PASS' if is_valid else 'FAIL'}")
    if reason:
        print(f"   Reason: {reason}")