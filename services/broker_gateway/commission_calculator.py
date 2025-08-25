#!/usr/bin/env python3
"""
COMMISSION CALCULATOR
Calculates trading commissions for different brokers
Currently supports Interactive Brokers Fixed and Tiered pricing
"""

from typing import Dict, Tuple
from enum import Enum


class Broker(Enum):
    IB = "Interactive Brokers"
    ALPACA = "Alpaca"
    SCHWAB = "Charles Schwab"


class CommissionStructure(Enum):
    IB_FIXED = "IB Fixed Pricing"
    IB_TIERED = "IB Tiered Pricing"
    ALPACA_ZERO = "Alpaca Zero Commission"
    SCHWAB_ZERO = "Schwab Zero Commission"


class CommissionCalculator:
    """Calculate trading commissions based on broker and pricing structure"""
    
    def __init__(self, broker: Broker = Broker.IB, 
                 structure: CommissionStructure = CommissionStructure.IB_FIXED):
        self.broker = broker
        self.structure = structure
        
        # IB Fixed Pricing Parameters (most common for retail)
        self.ib_fixed = {
            'rate_per_share': 0.005,  # $0.005 per share
            'minimum': 1.00,           # $1.00 minimum per order
            'maximum_pct': 0.01,       # 1% of trade value maximum
            'includes_fees': True       # Exchange and regulatory fees included
        }
        
        # IB Tiered Pricing Parameters (for high volume)
        self.ib_tiered = {
            'tiers': [
                (300000, 0.0035),      # First 300k shares: $0.0035/share
                (3000000, 0.0020),     # Next 2.7M shares: $0.0020/share
                (20000000, 0.0015),    # Next 17M shares: $0.0015/share
                (100000000, 0.0010),   # Next 80M shares: $0.0010/share
                (float('inf'), 0.0005) # Over 100M: $0.0005/share
            ],
            'minimum': 0.35,           # $0.35 minimum per order
            'maximum_pct': 0.01,       # 1% of trade value maximum
            'includes_fees': False,    # Exchange fees extra
            'exchange_fee': 0.0030,    # Typical exchange fee
            'regulatory_fee': 0.0000278 # SEC fee rate
        }
        
        # Track monthly volume for tiered pricing
        self.monthly_volume = 0
    
    def calculate_commission(self, quantity: int, price: float, 
                           side: str = "BUY") -> Tuple[float, Dict]:
        """
        Calculate commission for a trade
        
        Args:
            quantity: Number of shares
            price: Price per share
            side: BUY or SELL
            
        Returns:
            (total_commission, breakdown_dict)
        """
        
        trade_value = quantity * price
        
        if self.structure == CommissionStructure.IB_FIXED:
            return self._calculate_ib_fixed(quantity, trade_value)
        elif self.structure == CommissionStructure.IB_TIERED:
            return self._calculate_ib_tiered(quantity, trade_value, side)
        elif self.structure == CommissionStructure.ALPACA_ZERO:
            return 0.0, {'commission': 0.0, 'structure': 'Alpaca Zero Commission'}
        elif self.structure == CommissionStructure.SCHWAB_ZERO:
            return 0.0, {'commission': 0.0, 'structure': 'Schwab Zero Commission'}
        else:
            raise ValueError(f"Unsupported commission structure: {self.structure}")
    
    def _calculate_ib_fixed(self, quantity: int, trade_value: float) -> Tuple[float, Dict]:
        """Calculate IB Fixed pricing commission"""
        
        # Base commission: $0.005 per share
        base_commission = quantity * self.ib_fixed['rate_per_share']
        
        # Apply minimum of $1.00
        commission = max(base_commission, self.ib_fixed['minimum'])
        
        # Apply maximum of 1% of trade value
        max_commission = trade_value * self.ib_fixed['maximum_pct']
        commission = min(commission, max_commission)
        
        breakdown = {
            'structure': 'IB Fixed',
            'rate_per_share': self.ib_fixed['rate_per_share'],
            'base_commission': base_commission,
            'minimum_applied': base_commission < self.ib_fixed['minimum'],
            'maximum_applied': commission == max_commission,
            'commission': round(commission, 2),
            'includes_fees': True,
            'additional_fees': 0.0,
            'total': round(commission, 2)
        }
        
        return round(commission, 2), breakdown
    
    def _calculate_ib_tiered(self, quantity: int, trade_value: float, 
                            side: str) -> Tuple[float, Dict]:
        """Calculate IB Tiered pricing commission"""
        
        # Calculate base commission based on monthly volume
        remaining_shares = quantity
        base_commission = 0.0
        current_volume = self.monthly_volume
        
        for tier_limit, rate in self.ib_tiered['tiers']:
            if current_volume >= tier_limit:
                continue
                
            shares_in_tier = min(remaining_shares, tier_limit - current_volume)
            base_commission += shares_in_tier * rate
            current_volume += shares_in_tier
            remaining_shares -= shares_in_tier
            
            if remaining_shares == 0:
                break
        
        # Apply minimum of $0.35
        commission = max(base_commission, self.ib_tiered['minimum'])
        
        # Apply maximum of 1% of trade value
        max_commission = trade_value * self.ib_tiered['maximum_pct']
        commission = min(commission, max_commission)
        
        # Add exchange and regulatory fees
        exchange_fee = quantity * self.ib_tiered['exchange_fee']
        
        # SEC fee only on sells
        sec_fee = 0.0
        if side == "SELL":
            sec_fee = trade_value * self.ib_tiered['regulatory_fee']
        
        total_fees = exchange_fee + sec_fee
        total = commission + total_fees
        
        # Update monthly volume
        self.monthly_volume += quantity
        
        breakdown = {
            'structure': 'IB Tiered',
            'monthly_volume': self.monthly_volume,
            'base_commission': base_commission,
            'minimum_applied': base_commission < self.ib_tiered['minimum'],
            'maximum_applied': commission == max_commission,
            'commission': round(commission, 2),
            'exchange_fee': round(exchange_fee, 2),
            'sec_fee': round(sec_fee, 4),
            'total_fees': round(total_fees, 2),
            'total': round(total, 2)
        }
        
        return round(total, 2), breakdown
    
    def estimate_slippage(self, quantity: int, avg_volume: float, 
                         spread: float) -> float:
        """
        Estimate slippage based on order size and market conditions
        
        Args:
            quantity: Number of shares
            avg_volume: Average daily volume
            spread: Bid-ask spread
            
        Returns:
            Estimated slippage in dollars per share
        """
        
        # Market impact: larger orders relative to volume = more slippage
        participation_rate = quantity / avg_volume if avg_volume > 0 else 0.01
        
        # Base slippage is half the spread (crossing it)
        base_slippage = spread / 2
        
        # Add market impact
        if participation_rate < 0.01:  # Less than 1% of volume
            impact_multiplier = 1.0
        elif participation_rate < 0.05:  # 1-5% of volume
            impact_multiplier = 1.5
        elif participation_rate < 0.10:  # 5-10% of volume
            impact_multiplier = 2.5
        else:  # More than 10% of volume
            impact_multiplier = 4.0
        
        estimated_slippage = base_slippage * impact_multiplier
        
        return round(estimated_slippage, 4)
    
    def calculate_total_cost(self, quantity: int, price: float, side: str,
                            spread: float = 0.01, avg_volume: float = 1000000) -> Dict:
        """
        Calculate total cost including commission and estimated slippage
        
        Returns complete cost breakdown
        """
        
        # Calculate commission
        commission, commission_breakdown = self.calculate_commission(quantity, price, side)
        
        # Estimate slippage
        slippage_per_share = self.estimate_slippage(quantity, avg_volume, spread)
        total_slippage = slippage_per_share * quantity
        
        # Total cost
        trade_value = quantity * price
        
        if side == "BUY":
            # For buys: pay commission and slippage
            total_cost = trade_value + commission + total_slippage
            net_proceeds = 0
        else:
            # For sells: receive less due to commission and slippage
            total_cost = 0
            net_proceeds = trade_value - commission - total_slippage
        
        return {
            'side': side,
            'quantity': quantity,
            'price': price,
            'trade_value': round(trade_value, 2),
            'commission': commission,
            'commission_breakdown': commission_breakdown,
            'slippage_per_share': slippage_per_share,
            'total_slippage': round(total_slippage, 2),
            'total_cost': round(total_cost, 2) if side == "BUY" else None,
            'net_proceeds': round(net_proceeds, 2) if side == "SELL" else None,
            'all_in_cost_per_share': round(
                (total_cost / quantity) if side == "BUY" else 
                (trade_value - net_proceeds) / quantity, 4
            )
        }


def test_commission_calculator():
    """Test commission calculations"""
    
    print("="*60)
    print("COMMISSION CALCULATOR TEST")
    print("="*60)
    
    # Test IB Fixed Pricing
    calc = CommissionCalculator(Broker.IB, CommissionStructure.IB_FIXED)
    
    test_cases = [
        (100, 50.00, "BUY"),   # Small order
        (1000, 50.00, "SELL"), # Medium order
        (10000, 50.00, "BUY"), # Large order
        (50, 100.00, "SELL"),  # Small expensive stock
        (1, 500.00, "BUY"),    # Single share
    ]
    
    print("\n📊 IB Fixed Pricing Tests:")
    print("-"*60)
    
    for quantity, price, side in test_cases:
        commission, breakdown = calc.calculate_commission(quantity, price, side)
        trade_value = quantity * price
        
        print(f"\n{side} {quantity} shares @ ${price:.2f} = ${trade_value:,.2f}")
        print(f"Commission: ${commission:.2f}")
        
        if breakdown['minimum_applied']:
            print(f"  (Minimum $1.00 applied)")
        elif breakdown['maximum_applied']:
            print(f"  (Maximum 1% cap applied)")
        else:
            print(f"  ({quantity} × ${breakdown['rate_per_share']:.3f})")
    
    # Test Tiered Pricing
    print("\n📊 IB Tiered Pricing Tests:")
    print("-"*60)
    
    calc_tiered = CommissionCalculator(Broker.IB, CommissionStructure.IB_TIERED)
    
    for quantity, price, side in test_cases:
        commission, breakdown = calc_tiered.calculate_commission(quantity, price, side)
        trade_value = quantity * price
        
        print(f"\n{side} {quantity} shares @ ${price:.2f} = ${trade_value:,.2f}")
        print(f"Commission: ${breakdown['commission']:.2f}")
        print(f"Exchange fees: ${breakdown['exchange_fee']:.2f}")
        if side == "SELL":
            print(f"SEC fee: ${breakdown['sec_fee']:.4f}")
        print(f"Total: ${commission:.2f}")
    
    # Test total cost calculation
    print("\n📊 Total Cost Analysis:")
    print("-"*60)
    
    calc_fixed = CommissionCalculator(Broker.IB, CommissionStructure.IB_FIXED)
    
    result = calc_fixed.calculate_total_cost(
        quantity=1000, 
        price=50.00, 
        side="BUY",
        spread=0.02,
        avg_volume=1000000
    )
    
    print(f"\nBUY 1000 shares @ $50.00")
    print(f"Trade value: ${result['trade_value']:,.2f}")
    print(f"Commission: ${result['commission']:.2f}")
    print(f"Slippage: ${result['total_slippage']:.2f}")
    print(f"Total cost: ${result['total_cost']:,.2f}")
    print(f"All-in cost per share: ${result['all_in_cost_per_share']:.4f}")


if __name__ == "__main__":
    test_commission_calculator()