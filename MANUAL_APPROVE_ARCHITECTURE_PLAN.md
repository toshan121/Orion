# MANUAL APPROVE FEATURE - ARCHITECTURAL PLAN

## Overview
Add a manual approval layer as the **final defense** before orders reach the broker. This is configurable via `MANUAL_APPROVE` environment variable and requires physical UI approval when enabled.

## Current Architecture Flow
```
Signal → OMS → Risk Manager → SOR → Broker Gateway → Alpaca/IB
```

## New Architecture Flow (Manual Mode)
```
Signal → OMS → Risk Manager → SOR → **MANUAL APPROVAL** → Broker Gateway → Alpaca/IB
```

## Design Principles
1. **Non-disruptive**: Existing flow remains unchanged when `MANUAL_APPROVE=false`
2. **Broker-agnostic**: Works with current Alpaca and future IB integration
3. **Timeout-aware**: Handle existing order timeouts (≥30sec = no new timeout system needed)
4. **Lifecycle tracking**: New states for manual approve/disapprove/timeout

---

## Implementation Plan

### 1. Environment Configuration
**File**: `.env`
```bash
# Manual approval mode (default: false for production safety)
MANUAL_APPROVE=true

# Manual approval timeout (only used if < 30sec, otherwise use existing)
MANUAL_APPROVE_TIMEOUT_SEC=60
```

### 2. Manual Approval Service Component
**Location**: Insert between SOR and Broker Gateway

**Responsibilities**:
- Intercept orders from SOR before broker execution
- Queue orders awaiting manual approval
- Handle approve/disapprove/timeout decisions  
- Forward approved orders to broker gateway
- Track approval lifecycle in MongoDB

**Key Features**:
- Redis queue: `orion:manual_approval_queue`
- MongoDB collection: `manual_approvals`
- WebSocket notifications to UI for new approvals needed
- Configurable bypass when `MANUAL_APPROVE=false`

### 3. Database Schema Extensions

**New MongoDB Collection**: `manual_approvals`
```json
{
  "order_id": "ord-uuid-123",
  "created_at": "2025-08-20T01:55:00Z",
  "order_details": {
    "symbol": "AAPL",
    "side": "BUY", 
    "quantity": 100,
    "strategy": "Adaptive",
    "estimated_value": 18500
  },
  "approval_status": "pending|approved|disapproved|timeout",
  "approved_at": "2025-08-20T01:55:30Z",
  "approved_by": "UI_USER",
  "timeout_at": "2025-08-20T01:56:00Z",
  "timeout_seconds": 60,
  "disapproval_reason": null
}
```

**Extended Order Lifecycle** in `trade_lifecycles`:
```json
{
  "order_id": "ord-uuid-123",
  "status_history": [
    // ... existing stages ...
    {
      "stage": "manual_approval_pending",
      "time": "2025-08-20T01:55:00Z",
      "details": {"awaiting_user_decision": true}
    },
    {
      "stage": "manual_approved", 
      "time": "2025-08-20T01:55:30Z",
      "details": {"approved_by": "UI_USER", "decision_time_sec": 30}
    }
    // OR disapproved/timeout...
  ]
}
```

### 4. New Lifecycle States

**Added States**:
- `manual_approval_pending` - Order waiting for user decision
- `manual_approved` - User clicked APPROVE, forwarding to broker  
- `manual_disapproved` - User clicked DISAPPROVE, order cancelled
- `manual_timeout` - No decision within timeout, order cancelled

**State Transitions**:
```
SOR_COMPLETE → manual_approval_pending → {
  APPROVE → manual_approved → BROKER_SENT
  DISAPPROVE → manual_disapproved → ORDER_CANCELLED  
  TIMEOUT → manual_timeout → ORDER_CANCELLED
}
```

### 5. UI Integration

**New UI Components**:

**Manual Approval Dashboard Section**:
```html
<div class="panel" id="manual-approvals" style="display: none;">
  <h3 style="color: #ff0;">⚠️ ORDERS AWAITING MANUAL APPROVAL</h3>
  <div id="approval-queue">
    <!-- Dynamic content populated via WebSocket -->
  </div>
</div>
```

**Approval Decision Interface**:
```html
<div class="approval-item">
  <h4>Order: AAPL BUY 100 shares (~$18,500)</h4>
  <p>Strategy: Adaptive | Signal Strength: 0.85</p>
  <p>Timeout: 45 seconds remaining</p>
  <button onclick="approveOrder('ord-123')" class="approve-btn">✅ APPROVE</button>
  <button onclick="disapproveOrder('ord-123')" class="disapprove-btn">❌ DISAPPROVE</button>
</div>
```

### 6. Timeout Handling Strategy

**Logic**:
```python
def get_approval_timeout(base_timeout_sec):
    """Determine if we need custom timeout handling"""
    if base_timeout_sec >= 30:
        # User has sufficient time to read - use existing system
        return base_timeout_sec
    else:
        # Short timeout - use manual approval timeout
        return int(os.getenv('MANUAL_APPROVE_TIMEOUT_SEC', 60))
```

**No New Timeout System Needed**: 
- If order timeout ≥30sec → Use existing timeout
- If order timeout <30sec → Use MANUAL_APPROVE_TIMEOUT_SEC (default 60sec)
- Leverages existing order monitoring infrastructure

### 7. API Endpoints

**New REST Endpoints**:
```python
# Get pending approvals
GET /api/manual-approvals/pending

# Approve specific order  
POST /api/manual-approvals/{order_id}/approve
{
  "approved_by": "UI_USER",
  "notes": "Risk acceptable for this trade"
}

# Disapprove specific order
POST /api/manual-approvals/{order_id}/disapprove  
{
  "disapproved_by": "UI_USER",
  "reason": "Position size too large for current market conditions"
}

# Get approval history
GET /api/manual-approvals/history?limit=50
```

### 8. Integration Points

**Modified Components**:

**SOR (Smart Order Router)**:
- **Before**: Publishes to `orion:execution_orders` → Broker Gateway
- **After**: Publishes to `orion:manual_approval_queue` → Manual Approval Service
- **Bypass**: When `MANUAL_APPROVE=false`, maintains original behavior

**Manual Approval Service** (NEW):
- Subscribes to: `orion:manual_approval_queue`
- Publishes to: `orion:execution_orders` (approved orders)
- Publishes to: `orion:order_cancellations` (disapproved/timeout)

**Broker Gateway**:
- **No changes required** - still receives from `orion:execution_orders`
- Remains broker-agnostic (Alpaca/IB compatible)

**UI Dashboard**:
- WebSocket subscription for real-time approval notifications
- New approval queue section (hidden when not in manual mode)

### 9. Configuration Matrix

| MANUAL_APPROVE | Behavior | UI Shows Approvals | Timeout Handling |
|---|---|---|---|
| `false` | Direct SOR → Broker | Hidden | Existing system |
| `true` | SOR → Manual → Broker | Visible & Active | Enhanced for <30sec orders |

### 10. Testing Strategy

**Unit Tests**:
- Manual approval service logic
- Timeout calculations
- State transitions
- API endpoints

**Integration Tests**:
- End-to-end with manual approval enabled/disabled
- Timeout scenarios (approve, disapprove, timeout)
- WebSocket notifications
- Cross-broker compatibility

**User Acceptance Tests**:
- Real-time approval workflow via UI
- Performance under load (multiple pending approvals)
- Failover scenarios (manual service down)

---

## Security & Safety Considerations

1. **Default Safe**: `MANUAL_APPROVE=false` by default
2. **Audit Trail**: All decisions logged with timestamps
3. **Timeout Safety**: Orders automatically cancelled if no decision
4. **UI Authentication**: Manual approvals require authenticated UI session
5. **Race Condition Protection**: Order state validation before approval
6. **Kill Switch Integration**: Manual approval queue respects global kill switch

## Performance Impact

**Latency Addition**: 
- `MANUAL_APPROVE=false`: 0ms (no impact)
- `MANUAL_APPROVE=true`: Human decision time (15-60 seconds typical)

**System Load**:
- Minimal - single Redis queue and MongoDB collection
- WebSocket notifications only when approvals pending
- No CPU-intensive processing

## Rollout Plan

**Phase 1**: Core infrastructure (Manual Approval Service)
**Phase 2**: UI integration and WebSocket notifications  
**Phase 3**: Enhanced timeout handling for <30sec orders
**Phase 4**: Production testing with paper trading
**Phase 5**: Live trading deployment with careful monitoring

## Risk Mitigation

**What if Manual Approval Service fails?**
- Orders timeout and get cancelled (safe default)
- Kill switch still operational
- Fallback: Set `MANUAL_APPROVE=false` to bypass

**What if UI is unresponsive?**  
- Orders timeout automatically
- API endpoints allow approval via direct HTTP calls
- Monitor alerts for pending approvals

This architecture maintains system integrity while adding the final human verification layer as requested.