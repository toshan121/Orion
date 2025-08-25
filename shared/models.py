"""
Shared data models for all Orion services.
These models define the schema for Kafka messages and database documents.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
from pydantic import BaseModel, Field, validator
import uuid
import time


class Side(str, Enum):
    """Order side"""
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(str, Enum):
    """Order status lifecycle"""
    NEW_PENDING_RISK_CHECK = "NEW_PENDING_RISK_CHECK"
    RISK_REJECTED = "RISK_REJECTED"
    RISK_APPROVED = "RISK_APPROVED"
    PENDING_EXECUTION = "PENDING_EXECUTION"
    SUBMITTED = "SUBMITTED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    ERROR = "ERROR"


class OrderType(str, Enum):
    """Order types"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"
    STOP_LIMIT = "STOP_LIMIT"
    ALGO = "ALGO"


class SecurityType(str, Enum):
    """Security types"""
    STK = "STK"  # Stock
    OPT = "OPT"  # Option
    FUT = "FUT"  # Future
    CASH = "CASH"  # Forex
    CRYPTO = "CRYPTO"  # Cryptocurrency


class EventType(str, Enum):
    """Broker event types"""
    ORDER_STATUS = "ORDER_STATUS"
    FILL = "FILL"
    ERROR = "ERROR"
    CONNECTION = "CONNECTION"
    POSITION_UPDATE = "POSITION_UPDATE"


# ============= Kafka Message Models =============

class TradeSignal(BaseModel):
    """Trade signal from Alpha Engine with timing"""
    signal_id: str = Field(default_factory=lambda: f"sig-{uuid.uuid4()}")
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    timestamp_ns: int = Field(default_factory=time.time_ns)  # Nanosecond precision
    strategy_id: str
    symbol: str
    side: Side
    signal_strength: float = Field(ge=0.0, le=1.0)
    price_hint: Optional[float] = None
    market_context: Optional[Dict[str, Any]] = None  # Bid/ask/last from alpha
    metadata: Optional[Dict[str, Any]] = None
    
    @validator('symbol')
    def validate_symbol(cls, v):
        if not v or len(v) > 10:
            raise ValueError(f"Invalid symbol: {v}")
        return v.upper()


class OrderIntent(BaseModel):
    """Order intent from OMS to Risk Manager with latency tracking"""
    parent_order_id: str = Field(default_factory=lambda: f"ord-{uuid.uuid4()}")
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    timestamp_ns: int = Field(default_factory=time.time_ns)
    strategy_id: str
    symbol: str
    side: Side
    total_quantity: int = Field(gt=0)
    order_type_hint: Optional[str] = None
    status: OrderStatus = OrderStatus.NEW_PENDING_RISK_CHECK
    
    # Tracking fields
    signal_id: Optional[str] = None
    signal_timestamp_ns: Optional[int] = None  # From original signal
    arrival_mid_price: Optional[float] = None  # Market mid when signal generated
    price_hint: Optional[float] = None
    market_context: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def get_signal_latency_ms(self) -> Optional[float]:
        """Calculate latency from signal generation"""
        if self.signal_timestamp_ns:
            return (self.timestamp_ns - self.signal_timestamp_ns) / 1_000_000
        return None


class RiskCheckedOrder(BaseModel):
    """Risk-checked order from Risk Manager to SOR"""
    parent_order_id: str
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    risk_check_status: str  # "APPROVED" or "REJECTED"
    rejection_reason: Optional[str] = None
    strategy_id: str
    symbol: str
    side: Side
    total_quantity: int
    order_type_hint: Optional[str] = None
    risk_metrics: Optional[Dict[str, Any]] = None


class ExecutionOrder(BaseModel):
    """Execution order from SOR to Broker Gateway"""
    parent_order_id: str
    child_order_id: str = Field(default_factory=lambda: f"child-{uuid.uuid4()}")
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    action: str  # "BUY" or "SELL"
    quantity: int = Field(gt=0)
    symbol: str
    sec_type: SecurityType = SecurityType.STK
    exchange: str = "SMART"
    currency: str = "USD"
    order_params: Dict[str, Any]
    
    @validator('order_params')
    def validate_order_params(cls, v):
        if 'type' not in v:
            raise ValueError("order_params must include 'type'")
        return v


class BrokerEvent(BaseModel):
    """Event from Broker Gateway"""
    event_id: str = Field(default_factory=lambda: f"evt-{uuid.uuid4()}")
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    parent_order_id: Optional[str] = None
    child_order_id: Optional[str] = None
    event_type: EventType
    data: Dict[str, Any]
    
    @validator('data')
    def validate_data(cls, v, values):
        event_type = values.get('event_type')
        if event_type == EventType.FILL:
            required = ['fill_quantity', 'fill_price']
            for field in required:
                if field not in v:
                    raise ValueError(f"Fill event must include {field}")
        return v


class PortfolioUpdate(BaseModel):
    """Portfolio update from Position Manager"""
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    account_id: str
    buying_power: float
    net_liquidation_value: float
    positions: Dict[str, Dict[str, Any]]
    daily_pnl: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    realized_pnl: Optional[float] = None


class MonitoringLog(BaseModel):
    """Monitoring log entry"""
    log_id: str = Field(default_factory=lambda: f"log-{uuid.uuid4()}")
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    service_name: str
    log_level: str
    message: str
    context: Optional[Dict[str, Any]] = None
    error_details: Optional[Dict[str, Any]] = None


# ============= Database Models =============

class OrderDocument(BaseModel):
    """MongoDB document for orders collection"""
    _id: str  # parent_order_id
    strategy_id: str
    created_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    symbol: str
    side: Side
    total_quantity: int
    order_type_hint: Optional[str] = None
    status: OrderStatus
    risk_rejection_reason: Optional[str] = None
    filled_quantity: int = 0
    average_fill_price: Optional[float] = None
    total_commission: float = 0.0
    children: List[str] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = None


class TradeDocument(BaseModel):
    """MongoDB document for trades collection"""
    _id: str  # execution_id
    parent_order_id: str
    child_order_id: str
    timestamp_utc: datetime
    symbol: str
    side: Side
    quantity: int
    price: float
    commission: float
    tca_metrics: Optional[Dict[str, Any]] = None


class SystemLogDocument(BaseModel):
    """MongoDB document for system_logs collection"""
    _id: str  # log_id
    timestamp_utc: datetime
    service_name: str
    log_level: str
    message: str
    context: Optional[Dict[str, Any]] = None
    error_details: Optional[Dict[str, Any]] = None


# ============= Utility Models =============

class KillSwitch(BaseModel):
    """Kill switch state"""
    active: bool = False
    activated_at: Optional[datetime] = None
    activated_by: Optional[str] = None
    reason: Optional[str] = None


class ServiceHealth(BaseModel):
    """Service health check response"""
    service_name: str
    status: str  # "healthy", "degraded", "unhealthy"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    uptime_seconds: Optional[int] = None
    last_heartbeat: Optional[datetime] = None
    metrics: Optional[Dict[str, Any]] = None