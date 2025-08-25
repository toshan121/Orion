#!/usr/bin/env python3
"""
HEDGE FUND-LEVEL COMPREHENSIVE MONITORING
OpenTelemetry + Prometheus metrics for production trading system
"""

import time
import psutil
import threading
import gc
import sys
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import logging

# Prometheus metrics
from prometheus_client import (
    Counter, Histogram, Gauge, Summary, Info, Enum,
    generate_latest, CONTENT_TYPE_LATEST
)

# OpenTelemetry setup
from opentelemetry import trace, metrics
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
# from opentelemetry.exporter.jaeger.thrift import JaegerExporter  # Optional - disabled
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.instrumentation.pymongo import PymongoInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

logger = logging.getLogger(__name__)

class HedgeFundMonitoring:
    """Comprehensive monitoring system for hedge fund-level trading operations"""
    
    def __init__(self):
        self.setup_opentelemetry()
        self.setup_prometheus_metrics()
        self.start_system_monitoring()
        
    def setup_opentelemetry(self):
        """Setup OpenTelemetry for distributed tracing and telemetry"""
        
        # Tracing setup
        trace.set_tracer_provider(TracerProvider())
        tracer_provider = trace.get_tracer_provider()
        
        # Jaeger exporter (optional - for distributed tracing)
        # jaeger_exporter = JaegerExporter(
        #     agent_host_name="localhost",
        #     agent_port=6831,
        # )
        # tracer_provider.add_span_processor(BatchSpanProcessor(jaeger_exporter))
        
        # Auto-instrument common libraries
        PymongoInstrumentor().instrument()
        RedisInstrumentor().instrument()
        
        self.tracer = trace.get_tracer(__name__)
        
        # Metrics setup
        metrics.set_meter_provider(MeterProvider())
        self.meter = metrics.get_meter(__name__)
        
    def setup_prometheus_metrics(self):
        """Setup comprehensive Prometheus metrics for hedge fund operations"""
        
        # ==================== TRADING METRICS ====================
        
        # Order Flow
        self.orders_total = Counter(
            'orion_orders_total', 
            'Total orders processed',
            ['symbol', 'side', 'urgency', 'status', 'strategy', 'algorithm']
        )
        
        self.order_latency = Histogram(
            'orion_order_latency_seconds',
            'Order processing latency (critical for alpha decay)',
            ['component', 'symbol'],
            buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
        )
        
        self.fill_rate = Gauge(
            'orion_fill_rate_percentage',
            'Order fill rate by algorithm (hedge fund KPI)',
            ['algorithm', 'symbol', 'urgency']
        )
        
        # P&L and Risk Metrics
        self.pnl_realtime = Gauge(
            'orion_pnl_usd_realtime',
            'Real-time P&L in USD',
            ['strategy', 'symbol', 'timeframe']
        )
        
        self.drawdown_current = Gauge(
            'orion_drawdown_percentage',
            'Current drawdown percentage',
            ['strategy', 'timeframe']
        )
        
        self.position_concentration = Gauge(
            'orion_position_concentration_percentage',
            'Position concentration risk',
            ['symbol']
        )
        
        self.var_estimate = Gauge(
            'orion_var_estimate_usd',
            'Value at Risk estimate',
            ['confidence_level', 'timeframe']
        )
        
        # Execution Quality
        self.slippage_bps = Histogram(
            'orion_slippage_basis_points',
            'Execution slippage in basis points',
            ['symbol', 'algorithm', 'urgency'],
            buckets=[0, 1, 2.5, 5, 10, 25, 50, 100, 250, 500]
        )
        
        self.implementation_shortfall = Gauge(
            'orion_implementation_shortfall_bps',
            'Implementation shortfall vs arrival price',
            ['symbol', 'algorithm']
        )
        
        # Market Data Quality
        self.market_data_staleness = Gauge(
            'orion_market_data_staleness_seconds',
            'Age of market data (critical for trading decisions)',
            ['symbol', 'feed']
        )
        
        self.market_data_gaps = Counter(
            'orion_market_data_gaps_total',
            'Market data gaps detected',
            ['symbol', 'feed', 'gap_type']
        )
        
        # ==================== SYSTEM HEALTH METRICS ====================
        
        # Application Performance
        self.memory_usage = Gauge(
            'orion_memory_usage_bytes',
            'Memory usage by component',
            ['component', 'memory_type']
        )
        
        self.cpu_usage = Gauge(
            'orion_cpu_usage_percentage',
            'CPU usage by thread/component',
            ['component']
        )
        
        self.garbage_collection = Counter(
            'orion_gc_collections_total',
            'Garbage collection events',
            ['generation']
        )
        
        self.thread_count = Gauge(
            'orion_thread_count',
            'Active thread count by component',
            ['component']
        )
        
        # Database Performance
        self.db_query_duration = Histogram(
            'orion_database_query_seconds',
            'Database query duration',
            ['collection', 'operation'],
            buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0]
        )
        
        self.db_connection_pool = Gauge(
            'orion_database_connections',
            'Database connection pool status',
            ['status']  # active, idle, total
        )
        
        self.redis_operations = Counter(
            'orion_redis_operations_total',
            'Redis operations',
            ['operation', 'status']
        )
        
        self.redis_latency = Histogram(
            'orion_redis_latency_seconds',
            'Redis operation latency',
            buckets=[0.0001, 0.0005, 0.001, 0.005, 0.01, 0.025, 0.05, 0.1]
        )
        
        # ==================== OPERATIONAL METRICS ====================
        
        # Component Health
        self.component_health = Gauge(
            'orion_component_health',
            'Component health status (1=healthy, 0=unhealthy)',
            ['component']
        )
        
        self.component_errors = Counter(
            'orion_component_errors_total',
            'Component error count',
            ['component', 'error_type', 'severity']
        )
        
        # API Performance
        self.api_requests = Counter(
            'orion_api_requests_total',
            'API request count',
            ['endpoint', 'method', 'status_code']
        )
        
        self.api_duration = Histogram(
            'orion_api_request_duration_seconds',
            'API request duration',
            ['endpoint'],
            buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
        )
        
        # Risk Management
        self.risk_violations = Counter(
            'orion_risk_violations_total',
            'Risk limit violations',
            ['violation_type', 'symbol', 'severity']
        )
        
        self.kill_switch_activations = Counter(
            'orion_kill_switch_activations_total',
            'Kill switch activation events',
            ['trigger_type', 'component']
        )
        
        # ==================== BUSINESS METRICS ====================
        
        # Trading Performance
        self.daily_volume = Gauge(
            'orion_daily_volume_usd',
            'Daily trading volume in USD',
            ['symbol']
        )
        
        self.trades_per_minute = Gauge(
            'orion_trades_per_minute',
            'Trading frequency',
            ['strategy']
        )
        
        self.algorithm_performance = Gauge(
            'orion_algorithm_performance_score',
            'Algorithm performance score',
            ['algorithm', 'metric']  # fill_rate, slippage, timing
        )
        
        # Portfolio Metrics
        self.portfolio_value = Gauge(
            'orion_portfolio_value_usd',
            'Total portfolio value',
            ['account']
        )
        
        self.cash_balance = Gauge(
            'orion_cash_balance_usd',
            'Available cash balance',
            ['currency']
        )
        
        self.buying_power_usage = Gauge(
            'orion_buying_power_usage_percentage',
            'Buying power utilization',
            ['account']
        )
        
        # ==================== SYSTEM METRICS ====================
        
        self.system_uptime = Gauge(
            'orion_system_uptime_seconds',
            'System uptime'
        )
        
        self.restart_count = Counter(
            'orion_system_restarts_total',
            'System restart count',
            ['reason']
        )
        
        self.disk_usage = Gauge(
            'orion_disk_usage_percentage',
            'Disk usage percentage',
            ['mount_point']
        )
        
        self.network_io = Counter(
            'orion_network_io_bytes_total',
            'Network I/O',
            ['direction']  # sent, received
        )
        
    def start_system_monitoring(self):
        """Start background system monitoring thread"""
        def monitor_loop():
            while True:
                try:
                    self.collect_system_metrics()
                    time.sleep(30)  # Update every 30 seconds
                except Exception as e:
                    logger.error(f"Error in monitoring loop: {e}")
                    time.sleep(60)  # Back off on error
        
        monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        monitor_thread.start()
        
    def collect_system_metrics(self):
        """Collect system-level metrics"""
        
        # Memory metrics
        memory = psutil.virtual_memory()
        self.memory_usage.labels(component="system", memory_type="total").set(memory.total)
        self.memory_usage.labels(component="system", memory_type="available").set(memory.available)
        self.memory_usage.labels(component="system", memory_type="used").set(memory.used)
        
        # Process memory
        process = psutil.Process()
        process_memory = process.memory_info()
        self.memory_usage.labels(component="orion_process", memory_type="rss").set(process_memory.rss)
        self.memory_usage.labels(component="orion_process", memory_type="vms").set(process_memory.vms)
        
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        self.cpu_usage.labels(component="system").set(cpu_percent)
        
        process_cpu = process.cpu_percent()
        self.cpu_usage.labels(component="orion_process").set(process_cpu)
        
        # Disk usage
        disk = psutil.disk_usage('/')
        self.disk_usage.labels(mount_point="/").set((disk.used / disk.total) * 100)
        
        # Network I/O
        net_io = psutil.net_io_counters()
        self.network_io.labels(direction="sent")._value._value = net_io.bytes_sent
        self.network_io.labels(direction="received")._value._value = net_io.bytes_recv
        
        # Garbage collection
        gc_stats = gc.get_stats()
        for i, stats in enumerate(gc_stats):
            self.garbage_collection.labels(generation=str(i))._value._value = stats.get('collections', 0)
        
        # Thread count
        self.thread_count.labels(component="total").set(threading.active_count())
        
    def record_order_metric(self, order_data: Dict[str, Any]):
        """Record order-related metrics"""
        with self.tracer.start_as_current_span("order_processing") as span:
            span.set_attribute("order.symbol", order_data.get("symbol", ""))
            span.set_attribute("order.side", order_data.get("side", ""))
            span.set_attribute("order.quantity", order_data.get("quantity", 0))
            
            # Update Prometheus metrics
            self.orders_total.labels(
                symbol=order_data.get("symbol", ""),
                side=order_data.get("side", ""),
                urgency=order_data.get("urgency", ""),
                status=order_data.get("status", ""),
                strategy=order_data.get("strategy_id", ""),
                algorithm=order_data.get("algorithm", "unknown")
            ).inc()
    
    def record_execution_metrics(self, execution_data: Dict[str, Any]):
        """Record execution quality metrics"""
        symbol = execution_data.get("symbol", "")
        algorithm = execution_data.get("algorithm", "")
        slippage = execution_data.get("slippage_bps", 0)
        
        self.slippage_bps.labels(
            symbol=symbol,
            algorithm=algorithm,
            urgency=execution_data.get("urgency", "")
        ).observe(slippage)
        
        if "implementation_shortfall" in execution_data:
            self.implementation_shortfall.labels(
                symbol=symbol,
                algorithm=algorithm
            ).set(execution_data["implementation_shortfall"])
    
    def record_risk_violation(self, violation_type: str, symbol: str, severity: str):
        """Record risk violation"""
        self.risk_violations.labels(
            violation_type=violation_type,
            symbol=symbol,
            severity=severity
        ).inc()
        
    def record_component_health(self, component: str, is_healthy: bool):
        """Record component health status"""
        self.component_health.labels(component=component).set(1 if is_healthy else 0)
    
    def record_api_request(self, endpoint: str, method: str, status_code: int, duration: float):
        """Record API request metrics"""
        self.api_requests.labels(
            endpoint=endpoint,
            method=method,
            status_code=str(status_code)
        ).inc()
        
        self.api_duration.labels(endpoint=endpoint).observe(duration)

# Global monitoring instance
monitoring = None

def get_monitoring() -> HedgeFundMonitoring:
    """Get global monitoring instance"""
    global monitoring
    if monitoring is None:
        monitoring = HedgeFundMonitoring()
    return monitoring

def setup_fastapi_monitoring(app):
    """Setup FastAPI monitoring"""
    FastAPIInstrumentor.instrument_app(app)
    
    @app.middleware("http")
    async def monitoring_middleware(request, call_next):
        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time
        
        # Record API metrics
        mon = get_monitoring()
        mon.record_api_request(
            endpoint=request.url.path,
            method=request.method,
            status_code=response.status_code,
            duration=duration
        )
        
        return response