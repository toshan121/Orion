# Partial Fill Management Strategy

## Overview
Comprehensive partial fill handling for dynamic trading algorithms, especially critical for illiquid small caps and pre-market trading where spreads can be extreme.

## ⚠️ IMPORTANT WARNING
**Currently using STATIC formulas based on spread and volatility**
- These are arbitrary thresholds derived from common practices
- ML model needed for production optimization
- Especially critical for illiquid small caps with wide spreads

## Core Logic

### Decision Framework
When an order is partially filled, the system evaluates:

1. **Price Movement** - How far has the market moved?
2. **Time Elapsed** - How long have we been waiting?
3. **Fill Percentage** - What % of the order is filled?
4. **Spread Size** - How wide is the current spread?
5. **Urgency Mode** - URGENT/NORMAL/PATIENT

### Actions

#### HOLD
- Price within tolerance
- Sufficient fill percentage
- Time remaining

#### CANCEL_REPLACE
- Price moved beyond threshold
- Decent partial fill (>25%)
- Replace with more aggressive price

#### CANCEL_STOP
- Price moved too far
- Minimal fill (<25%)
- Stop trying to fill

## Formulas (TO BE REPLACED WITH ML)

### Price Movement Thresholds
```python
# Base thresholds (in basis points)
URGENT:  50 bps max move
NORMAL:  100 bps max move  
PATIENT: 200 bps max move

# Adjusted for wide spreads
if spread > 20bps:
    threshold *= (1 + spread_bps/100)
    
# Adjusted for volatility
threshold *= (1 + volatility * 10)
```

### Wait Times Between Checks
```python
URGENT:  1 second
NORMAL:  3 seconds
PATIENT: 5 seconds

# Longer waits for illiquid stocks
if spread > 50bps: wait *= 2
if spread > 20bps: wait *= 1.5

# Shorter waits for volatile markets
if volatility > 2%: wait *= 0.5
```

### New Price Calculation After Cancel
```python
URGENT Mode:
  BUY:  Ask + 0.01 * (1 + spread_bps/100)
  SELL: Bid - 0.01 * (1 + spread_bps/100)

NORMAL Mode:
  BUY:  Bid + (spread * 0.75)  # 75% toward ask
  SELL: Ask - (spread * 0.75)

PATIENT Mode:
  BUY:  Bid + (spread * 0.10)  # 10% of spread
  SELL: Ask - (spread * 0.10)
```

## Special Cases

### Pre-Market Trading
- Spreads often >100bps (>1% of price!)
- Maximum spread cross: $0.02-$0.05
- 2x patience multiplier
- Minimum 50% fill to continue waiting

### Illiquid Small Caps
- Wide spreads (50-200bps common)
- Low volume consideration
- Extended wait times
- Conservative price improvements

### Example Scenarios

#### Scenario 1: Normal Market (AAPL)
- Spread: 3¢ (2bps)
- 40% filled after 60s
- Decision: **HOLD** - within tolerance

#### Scenario 2: Illiquid Small Cap
- Spread: 10¢ (200bps!)
- 20% filled after 20s
- Decision: **HOLD** - wide spread adjusted thresholds

#### Scenario 3: Pre-Market
- Spread: 50¢ (617bps!!!)
- 25% filled after 180s
- Decision: **USE LIMIT ORDERS ONLY**

#### Scenario 4: Fast Moving Market
- Price gapped 2% against us
- 20% filled after 10s
- Decision: **CANCEL_STOP** - price moved too far

## Future ML Model Requirements

### Training Data Collection
Every order records:
```json
{
  "timestamp": "2025-08-14T10:30:00Z",
  "symbol": "AAPL",
  "urgency": "normal",
  "initial_spread_bps": 20,
  "volatility": 0.01,
  "filled_pct": 0.40,
  "time_to_fill": 45,
  "slippage_bps": 5,
  "decision": "hold",
  "outcome": "filled"
}
```

### Features for ML Model
- Symbol characteristics (avg volume, typical spread)
- Time of day patterns
- Market regime (trending/ranging)
- Historical fill patterns
- Actual cost vs theoretical cost

### Optimization Targets
- Minimize slippage
- Maximize fill rate
- Reduce market impact
- Balance urgency vs cost

## Implementation Files

1. **partial_fill_manager.py** - Core decision logic
2. **dynamic_algo_with_partials.py** - Integration with main algorithm
3. **test_partial_fills.py** - Comprehensive test scenarios

## Current Results from Testing

✅ **Working Correctly:**
- Wide spread detection and adjustment
- Pre-market handling
- Urgency mode differentiation
- Volatility-based adjustments

⚠️ **Needs ML Optimization:**
- Arbitrary thresholds (50/100/200 bps)
- Fixed wait times (1/3/5 seconds)
- Simple price calculations
- No symbol-specific learning

## Production Readiness

### Ready Now ✅
- Basic partial fill handling
- Wide spread adjustment
- Pre-market detection
- Order cancellation/replacement

### TODO for Production ⚠️
1. **Build ML Model** to replace static formulas
2. **Collect Training Data** from paper trading
3. **Symbol-Specific Tuning** based on liquidity profiles
4. **Time-of-Day Patterns** (open/close volatility)
5. **Market Regime Detection** (trending vs ranging)

## Key Insight
**For illiquid small caps and pre-market:**
- Spreads can be 100-600+ bps (1-6% of price!)
- Static formulas are dangerous
- ML model essential for optimization
- Conservative approach until ML trained

---

**Bottom Line:** The system works but uses arbitrary numbers. Collect data, train ML model, then deploy to production.