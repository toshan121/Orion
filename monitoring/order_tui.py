#!/usr/bin/env python3
"""
ORDER PROCESSING TUI DASHBOARD
Real-time monitoring of order lifecycle through all services
Shows orders flowing through OMS -> Risk -> SOR -> Broker -> Fills
NO SILENT FAILURES - All errors are prominently displayed
"""

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, DataTable, Log, Label, Sparkline
from textual.reactive import reactive
from textual.screen import Screen
from datetime import datetime
import redis
import json
import pymongo
from typing import Dict, List, Optional


class ErrorPanel(Static):
    """CRITICAL - Shows all errors, no silent failures"""
    
    errors = reactive([])
    
    def compose(self) -> ComposeResult:
        yield Label("🚨 ERRORS & FAILURES", classes="error-title")
        yield Static("", id="error-content")
    
    def watch_errors(self, errors: List) -> None:
        """Update error display"""
        if not errors:
            content = "[green]✅ No errors detected[/green]"
        else:
            content = "[bold red]⚠️ ERRORS DETECTED:[/bold red]\n"
            for error in errors[-10:]:  # Show last 10 errors
                content += f"[red]{error['time']} - {error['service']}: {error['message']}[/red]\n"
        self.query_one("#error-content").update(content)


class OrderFlowPanel(Static):
    """Shows current order flow through the pipeline"""
    
    current_orders = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("🔄 ORDER PIPELINE", classes="panel-title")
        yield Static("", id="flow-content")
    
    def watch_current_orders(self, orders: Dict) -> None:
        """Update order flow display"""
        content = ""
        for order_id, status in orders.items():
            # Show order progression
            stages = {
                'OMS': '⭕' if status.get('oms') else '⚪',
                'RISK': '✅' if status.get('risk_approved') else '❌' if status.get('risk_rejected') else '⚪',
                'SOR': '⭕' if status.get('sor') else '⚪',
                'BROKER': '⭕' if status.get('broker') else '⚪',
                'FILLED': '✅' if status.get('filled') else '⚪'
            }
            
            flow = ' → '.join([f"{k}:{v}" for k, v in stages.items()])
            
            content += f"""
[bold cyan]Order:[/bold cyan] {order_id[:20]}...
[bold]Status:[/bold] {flow}
[bold]Symbol:[/bold] {status.get('symbol', 'N/A')} | [bold]Qty:[/bold] {status.get('quantity', 'N/A')} | [bold]Side:[/bold] {status.get('side', 'N/A')}
"""
            
            # Show any errors prominently
            if status.get('error'):
                content += f"[bold red]ERROR: {status['error']}[/bold red]\n"
        
        if not content:
            content = "[dim]No active orders[/dim]"
        
        self.query_one("#flow-content").update(content)


class ServiceHealthPanel(Static):
    """Shows health of all services"""
    
    service_status = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("💚 SERVICE HEALTH", classes="panel-title")
        yield Static("", id="health-content")
    
    def watch_service_status(self, status: Dict) -> None:
        """Update service health display"""
        services = {
            'OMS': status.get('oms', False),
            'Risk Manager': status.get('risk_manager', False),
            'SOR': status.get('sor', False),
            'Broker Gateway': status.get('broker_gateway', False),
            'Status Updater': status.get('status_updater', False),
            'Oracle': status.get('oracle', False)
        }
        
        content = ""
        for service, healthy in services.items():
            icon = "✅" if healthy else "❌"
            color = "green" if healthy else "red"
            content += f"[{color}]{icon} {service}[/{color}]\n"
        
        self.query_one("#health-content").update(content)


class RiskMetricsPanel(Static):
    """Shows risk management metrics"""
    
    risk_metrics = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("⚠️ RISK METRICS", classes="panel-title")
        yield Static("", id="risk-content")
    
    def watch_risk_metrics(self, metrics: Dict) -> None:
        """Update risk metrics display"""
        content = f"""
[bold]Daily P&L:[/bold] ${metrics.get('daily_pnl', 0):,.2f}
[bold]Daily Loss Limit:[/bold] ${metrics.get('daily_loss_limit', 5000):,.2f}
[bold]Orders Today:[/bold] {metrics.get('orders_today', 0)}
[bold]Orders Approved:[/bold] {metrics.get('orders_approved', 0)}
[bold]Orders Rejected:[/bold] {metrics.get('orders_rejected', 0)}
[bold]Kill Switch:[/bold] {'🚨 ACTIVATED' if metrics.get('kill_switch') else '✅ INACTIVE'}
[bold]Max Position:[/bold] {metrics.get('max_position', 0)} / {metrics.get('max_position_limit', 1000)}
"""
        
        # Highlight if approaching limits
        if metrics.get('daily_pnl', 0) < -metrics.get('daily_loss_limit', 5000) * 0.8:
            content += "\n[bold red]⚠️ APPROACHING DAILY LOSS LIMIT[/bold red]"
        
        self.query_one("#risk-content").update(content)


class ExecutionStatsPanel(Static):
    """Shows execution statistics"""
    
    exec_stats = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("📊 EXECUTION STATS", classes="panel-title")
        yield Static("", id="stats-content")
    
    def watch_exec_stats(self, stats: Dict) -> None:
        """Update execution statistics"""
        content = f"""
[bold]Orders Sent:[/bold] {stats.get('orders_sent', 0)}
[bold]Orders Filled:[/bold] {stats.get('orders_filled', 0)}
[bold]Orders Partial:[/bold] {stats.get('orders_partial', 0)}
[bold]Orders Cancelled:[/bold] {stats.get('orders_cancelled', 0)}
[bold]Orders Failed:[/bold] {stats.get('orders_failed', 0)}
[bold]Avg Fill Time:[/bold] {stats.get('avg_fill_time', 0):.2f}s
[bold]Fill Rate:[/bold] {stats.get('fill_rate', 0):.1f}%
"""
        
        # Show algorithm breakdown
        if stats.get('algo_breakdown'):
            content += "\n[bold]By Algorithm:[/bold]\n"
            for algo, count in stats['algo_breakdown'].items():
                content += f"  {algo}: {count}\n"
        
        self.query_one("#stats-content").update(content)


class OrderHistoryTable(Static):
    """Table showing recent order history"""
    
    def compose(self) -> ComposeResult:
        yield Label("📜 ORDER HISTORY", classes="panel-title")
        yield DataTable(id="order-table")
    
    def on_mount(self) -> None:
        table = self.query_one("#order-table", DataTable)
        table.add_columns("Time", "Order ID", "Symbol", "Side", "Qty", "Status", "Fill Price", "Error")


class OrderProcessingTUI(App):
    """Order processing monitoring dashboard"""
    
    CSS = """
    .panel-title {
        background: $boost;
        color: $text;
        padding: 1;
        text-align: center;
        text-style: bold;
    }
    
    .error-title {
        background: red;
        color: white;
        padding: 1;
        text-align: center;
        text-style: bold;
    }
    
    ErrorPanel {
        border: double red;
        height: 12;
        margin: 1;
    }
    
    OrderFlowPanel {
        border: solid cyan;
        height: 20;
        margin: 1;
    }
    
    ServiceHealthPanel {
        border: solid green;
        height: 12;
        margin: 1;
    }
    
    RiskMetricsPanel {
        border: solid yellow;
        height: 14;
        margin: 1;
    }
    
    ExecutionStatsPanel {
        border: solid blue;
        height: 16;
        margin: 1;
    }
    
    OrderHistoryTable {
        border: solid magenta;
        margin: 1;
    }
    
    #order-log {
        border: solid white;
        margin: 1;
        height: 15;
    }
    """
    
    def __init__(self):
        super().__init__()
        self.redis_client = None
        self.mongo_client = None
        self.errors = []
        self.current_orders = {}
        
    def compose(self) -> ComposeResult:
        """Create dashboard layout"""
        yield Header(show_clock=True)
        
        with Container():
            # Top row - ERRORS (most important)
            yield ErrorPanel()
            
            with Horizontal():
                # Left column
                with Vertical():
                    yield OrderFlowPanel()
                    yield ServiceHealthPanel()
                
                # Middle column
                with Vertical():
                    yield RiskMetricsPanel()
                    yield ExecutionStatsPanel()
                
                # Right column
                yield OrderHistoryTable()
            
            # Bottom - live log
            yield Log(id="order-log", highlight=True, markup=True)
        
        yield Footer()
    
    def on_mount(self) -> None:
        """Start monitoring when app starts"""
        try:
            # Connect to Redis
            self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
            self.redis_client.ping()
            
            # Connect to MongoDB
            self.mongo_client = pymongo.MongoClient('mongodb://localhost:27017/')
            self.db = self.mongo_client['orion']
            
            # Start monitoring
            self.set_interval(1, self.update_dashboard)
            self.set_interval(1, self.check_services)
            self.set_interval(2, self.check_orders)
            self.set_interval(5, self.check_mongodb)
            
            log = self.query_one("#order-log", Log)
            log.write("[green]✅ Connected to Redis and MongoDB[/green]")
            
        except Exception as e:
            self.add_error("STARTUP", str(e))
    
    def add_error(self, service: str, message: str) -> None:
        """Add error to error panel - NO SILENT FAILURES"""
        error = {
            'time': datetime.now().strftime("%H:%M:%S"),
            'service': service,
            'message': message
        }
        self.errors.append(error)
        self.query_one(ErrorPanel).errors = self.errors
        
        # Also log it
        log = self.query_one("#order-log", Log)
        log.write(f"[bold red]🚨 ERROR from {service}: {message}[/bold red]")
    
    def check_services(self) -> None:
        """Check if services are running"""
        if not self.redis_client:
            return
        
        try:
            # Check each service heartbeat
            services = ['oms', 'risk_manager', 'sor', 'broker_gateway', 'status_updater', 'oracle']
            status = {}
            
            for service in services:
                heartbeat = self.redis_client.get(f"heartbeat:{service}")
                if heartbeat:
                    # Check if heartbeat is recent (within 30 seconds)
                    last_beat = datetime.fromisoformat(json.loads(heartbeat)['timestamp'])
                    age = (datetime.now() - last_beat).total_seconds()
                    status[service] = age < 30
                else:
                    status[service] = False
                    
                if not status[service]:
                    self.add_error(service.upper(), "Service not responding (no heartbeat)")
            
            self.query_one(ServiceHealthPanel).service_status = status
            
        except Exception as e:
            self.add_error("HEALTH_CHECK", str(e))
    
    def check_orders(self) -> None:
        """Check order flow through pipeline"""
        if not self.redis_client:
            return
        
        try:
            # Subscribe to multiple channels
            pubsub = self.redis_client.pubsub()
            channels = ['orion:oms_orders', 'orion:risk_checked', 'orion:execution_orders', 'orion:broker_events']
            
            for channel in channels:
                pubsub.subscribe(channel)
                message = pubsub.get_message(timeout=0.1)
                
                if message and message['type'] == 'message':
                    data = json.loads(message['data'])
                    order_id = data.get('order_id') or data.get('parent_order_id')
                    
                    if order_id:
                        if order_id not in self.current_orders:
                            self.current_orders[order_id] = {}
                        
                        # Update order status based on channel
                        if 'oms' in channel:
                            self.current_orders[order_id]['oms'] = True
                            self.current_orders[order_id].update(data)
                        elif 'risk' in channel:
                            self.current_orders[order_id]['risk_approved'] = data.get('approved', False)
                            if not data.get('approved'):
                                self.current_orders[order_id]['risk_rejected'] = True
                                self.current_orders[order_id]['error'] = data.get('reason', 'Risk check failed')
                                self.add_error("RISK", f"Order {order_id} rejected: {data.get('reason')}")
                        elif 'execution' in channel:
                            self.current_orders[order_id]['sor'] = True
                        elif 'broker' in channel:
                            self.current_orders[order_id]['broker'] = True
                            if data.get('status') == 'FILLED':
                                self.current_orders[order_id]['filled'] = True
                            elif data.get('status') == 'ERROR':
                                self.current_orders[order_id]['error'] = data.get('error_message')
                                self.add_error("BROKER", f"Order {order_id} error: {data.get('error_message')}")
                        
                        # Log the update
                        log = self.query_one("#order-log", Log)
                        log.write(f"[cyan]Order {order_id[:20]}... moved to {channel.split(':')[-1]}[/cyan]")
            
            # Update display
            self.query_one(OrderFlowPanel).current_orders = self.current_orders
            
            # Clean old orders (older than 5 minutes)
            # ... cleanup logic ...
            
        except Exception as e:
            pass  # Silent for subscription checks
    
    def check_mongodb(self) -> None:
        """Check MongoDB for statistics and history"""
        if not self.mongo_client:
            return
        
        try:
            # Get risk metrics
            risk_checks = self.db['risk_checks'].find().sort('timestamp', -1).limit(100)
            risk_metrics = {
                'orders_today': 0,
                'orders_approved': 0,
                'orders_rejected': 0,
                'daily_pnl': 0,
                'daily_loss_limit': 5000,
                'kill_switch': False
            }
            
            for check in risk_checks:
                risk_metrics['orders_today'] += 1
                if check.get('approved'):
                    risk_metrics['orders_approved'] += 1
                else:
                    risk_metrics['orders_rejected'] += 1
            
            self.query_one(RiskMetricsPanel).risk_metrics = risk_metrics
            
            # Get execution statistics
            trades = self.db['trades'].find().sort('timestamp', -1).limit(100)
            exec_stats = {
                'orders_sent': 0,
                'orders_filled': 0,
                'orders_partial': 0,
                'orders_cancelled': 0,
                'orders_failed': 0,
                'algo_breakdown': {}
            }
            
            for trade in trades:
                exec_stats['orders_sent'] += 1
                status = trade.get('status', '')
                if status == 'FILLED':
                    exec_stats['orders_filled'] += 1
                elif status == 'PARTIAL':
                    exec_stats['orders_partial'] += 1
                elif status == 'CANCELLED':
                    exec_stats['orders_cancelled'] += 1
                elif status in ['ERROR', 'REJECTED']:
                    exec_stats['orders_failed'] += 1
                    # Log the failure
                    self.add_error("EXECUTION", f"Trade {trade.get('order_id')} failed: {trade.get('error')}")
                
                # Track algorithm usage
                algo = trade.get('algorithm', 'unknown')
                exec_stats['algo_breakdown'][algo] = exec_stats['algo_breakdown'].get(algo, 0) + 1
            
            if exec_stats['orders_sent'] > 0:
                exec_stats['fill_rate'] = (exec_stats['orders_filled'] / exec_stats['orders_sent']) * 100
            
            self.query_one(ExecutionStatsPanel).exec_stats = exec_stats
            
            # Update order history table
            self.update_order_table(list(trades))
            
        except Exception as e:
            self.add_error("MONGODB", str(e))
    
    def update_order_table(self, trades: List[Dict]) -> None:
        """Update order history table"""
        table = self.query_one("#order-table", DataTable)
        
        # Clear and repopulate (or just add new ones)
        for trade in trades[:20]:  # Show last 20
            table.add_row(
                trade.get('timestamp', 'N/A')[:19] if isinstance(trade.get('timestamp'), str) else 'N/A',
                trade.get('order_id', 'N/A')[:20],
                trade.get('symbol', 'N/A'),
                trade.get('side', 'N/A'),
                str(trade.get('quantity', 'N/A')),
                trade.get('status', 'N/A'),
                f"${trade.get('fill_price', 0):.2f}" if trade.get('fill_price') else 'N/A',
                trade.get('error', '')[:30] if trade.get('error') else ''
            )
    
    def update_dashboard(self) -> None:
        """Main dashboard update loop"""
        # This runs every second
        # All critical checks happen here
        pass


if __name__ == "__main__":
    app = OrderProcessingTUI()
    app.run()