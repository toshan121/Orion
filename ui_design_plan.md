# UI Design Plan - Anxiety-Minimizing Trading Dashboard

## Core Principles
1. **No tick-by-tick updates** - Updates every 60 seconds minimum
2. **No raw P&L display** - Show confidence metrics instead
3. **Focus on "are we within parameters?"** not "how much are we making?"
4. **Educational over emotional** - Teach, don't scare
5. **Smoothed data** - 5-minute rolling averages
6. **All logic in backend** - UI is purely display

## Layout Structure

### 1. Header Section
- **System Health Badge** (Green/Yellow/Red circle)
- **Confidence Score** (0-100% - "Operating within X% of backtest parameters")
- **Time Since Start** (Educational: shows patience)
- **Last Update** (Shows controlled update frequency)

### 2. Main Dashboard (3 Columns)

#### Left Column: "Confidence Metrics"
- **Performance Health** 
  - Visual: Progress bar (green/yellow/red zones)
  - Text: "Within expected range" / "Slightly degraded" / "Review needed"
  - No numbers shown unless hovering
  
- **Execution Quality**
  - Average slippage vs expected (as colored indicator)
  - Fill rate vs expected (as percentage bar)
  - Text: "Execution quality: EXCELLENT/GOOD/ACCEPTABLE/POOR"

- **Risk Compliance**
  - Position concentration (visual pie chart - no values)
  - Daily trade count (X of Y limit)
  - Text: "All risk limits respected" ✓

#### Center Column: "Educational Insights"
- **Market Learning**
  - "Strategy confidence: 85%" (not P&L)
  - "Market regime: Trending/Ranging/Volatile"
  - "Adaptation rate: Normal"
  
- **Comparison Metrics** (Paper vs Live)
  - Colored bars showing alignment
  - Text: "Live performance aligned with paper"
  - No absolute numbers
  
- **Statistical Health**
  - Win rate vs expected (as confidence interval)
  - Sharpe ratio zone (green/yellow/red dot)
  - Text interpretations only

#### Right Column: "System Status"
- **Component Health**
  - OMS: ● Active
  - Risk: ● Active  
  - SOR: ● Active
  - Monitor: ● Active
  - TCA: ● Active
  - Alerts: ● Active
  
- **Recent Education** (not recent trades!)
  - "Avoided 3 high-slippage scenarios"
  - "Risk limit prevented 2 oversized positions"
  - "Successfully adapted to volatility spike"

### 3. Bottom Section

#### Alert Zone (Collapsible)
- Only shows if action needed
- Clear, actionable messages
- No panic-inducing language

#### Kill Switch
- Large red button (always visible)
- Confirmation dialog
- Shows exactly what it will do

## Backend API Endpoints Needed

### GET /api/ui/dashboard
Returns aggregated, smoothed metrics:
```json
{
  "health_score": 85,
  "confidence_zone": "green",
  "performance_metrics": {
    "within_expected": true,
    "deviation_percent": 5
  },
  "execution_metrics": {
    "quality_rating": "EXCELLENT",
    "slippage_vs_expected": 0.8,
    "fill_rate_vs_expected": 1.02
  },
  "risk_metrics": {
    "all_limits_respected": true,
    "trade_count": 45,
    "trade_limit": 100
  },
  "educational_insights": {
    "strategy_confidence": 0.85,
    "market_regime": "trending",
    "adaptation_status": "normal"
  },
  "paper_live_alignment": 0.92,
  "components_health": {
    "oms": true,
    "risk_manager": true,
    "sor": true,
    "monitor": true,
    "tca": true,
    "alerts": true
  },
  "educational_messages": [
    "Avoided 3 high-slippage scenarios",
    "Risk limit prevented 2 oversized positions"
  ]
}
```

### POST /api/ui/kill-switch
Triggers complete liquidation with confirmation

### GET /api/ui/confidence-history
Returns historical confidence scores (for trend, not absolute values)

## Color Scheme
- **Green**: #28a745 (confidence, all good)
- **Yellow**: #ffc107 (caution, but ok)
- **Red**: #dc3545 (action needed)
- **Neutral Gray**: #6c757d (information)
- **Background**: #f8f9fa (light, calming)

## Update Logic
1. Frontend polls every 60 seconds
2. Backend calculates 5-minute rolling averages
3. Smoothing applied to prevent jumpy displays
4. Only significant changes trigger visual updates
5. Confidence score is weighted average of all metrics

## Psychological Features
1. **No Numbers First** - Colors and text interpretations shown first
2. **Details on Demand** - Hover or click for actual numbers
3. **Positive Framing** - "Within parameters" not "Loss of X"
4. **Educational Focus** - Learn from every session
5. **Slow Updates** - Prevents obsessive watching
6. **Confidence not Cash** - Focus on process not outcome

## Testing Requirements
1. Test color blind accessibility
2. Test with simulated out-of-bounds conditions
3. Test kill switch with paper account
4. Test update frequency (should not update too fast)
5. Test educational message generation
6. Test confidence score calculation