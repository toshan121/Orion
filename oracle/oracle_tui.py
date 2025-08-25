#!/usr/bin/env python3
"""
ORACLE TUI DASHBOARD
Real-time monitoring of alpha generation and signal creation
Shows what Oracle is thinking and doing
"""

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, Static, DataTable, Log, Label, ProgressBar
from textual.reactive import reactive
from textual.timer import Timer
from datetime import datetime
import redis
import json
import asyncio
from typing import Dict, List


class SignalPanel(Static):
    """Panel showing current/last signal details"""
    
    current_signal = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("📡 CURRENT SIGNAL", classes="panel-title")
        yield Static("", id="signal-content")
    
    def watch_current_signal(self, signal: Dict) -> None:
        """Update display when signal changes"""
        if not signal:
            content = "[dim]No signal generated yet[/dim]"
        else:
            content = f"""
[bold cyan]Signal ID:[/bold cyan] {signal.get('signal_id', 'N/A')}
[bold cyan]Symbol:[/bold cyan] {signal.get('symbol', 'N/A')}
[bold cyan]Side:[/bold cyan] {signal.get('side', 'N/A')}
[bold cyan]Quantity:[/bold cyan] {signal.get('quantity', 'N/A')}
[bold cyan]Algorithm:[/bold cyan] {signal.get('order_type_hint', 'N/A')}
[bold cyan]Strength:[/bold cyan] {signal.get('signal_strength', 0):.2f}
[bold cyan]Purpose:[/bold cyan] {signal.get('metadata', {}).get('test_purpose', 'N/A')}
[bold cyan]Critical:[/bold cyan] {'⚠️ YES' if signal.get('metadata', {}).get('critical_test') else 'NO'}
"""
        self.query_one("#signal-content").update(content)


class TestProgressPanel(Static):
    """Panel showing test progress"""
    
    progress_data = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("🧪 TEST PROGRESS", classes="panel-title")
        yield ProgressBar(id="test-progress", total=100)
        yield Static("", id="progress-details")
    
    def watch_progress_data(self, data: Dict) -> None:
        """Update progress display"""
        if data:
            progress_bar = self.query_one("#test-progress", ProgressBar)
            progress_bar.update(progress=data.get('completion_percentage', 0))
            
            details = f"""
[bold]Scenario:[/bold] {data.get('current_test', 'N/A')}
[bold]Progress:[/bold] {data.get('current_scenario', 0)}/{data.get('total_scenarios', 0)}
[bold]Completion:[/bold] {data.get('completion_percentage', 0):.1f}%
[bold]Last Signal:[/bold] {data.get('last_signal_time', 'Never')}
"""
            self.query_one("#progress-details").update(details)


class MarketDataPanel(Static):
    """Panel showing market data Oracle is using"""
    
    market_data = reactive({})
    
    def compose(self) -> ComposeResult:
        yield Label("📊 MARKET DATA", classes="panel-title")
        yield Static("", id="market-content")
    
    def watch_market_data(self, data: Dict) -> None:
        """Update market data display"""
        if not data:
            content = "[dim]No market data available[/dim]"
        else:
            content = ""
            for symbol, prices in data.items():
                content += f"""
[bold yellow]{symbol}:[/bold yellow]
  Bid: ${prices.get('bid', 0):.2f}
  Ask: ${prices.get('ask', 0):.2f}
  Last: ${prices.get('last', 0):.2f}
  Volume: {prices.get('volume', 0):,}
"""
        self.query_one("#market-content").update(content)


class SignalHistoryTable(Static):
    """Table showing signal history"""
    
    def compose(self) -> ComposeResult:
        yield Label("📜 SIGNAL HISTORY", classes="panel-title")
        yield DataTable(id="signal-table")
    
    def on_mount(self) -> None:
        table = self.query_one("#signal-table", DataTable)
        table.add_columns("Time", "Signal ID", "Symbol", "Side", "Qty", "Algo", "Status")


class SystemStatusPanel(Static):
    """Panel showing Oracle system status"""
    
    status = reactive("INITIALIZING")
    
    def compose(self) -> ComposeResult:
        yield Label("⚙️ ORACLE STATUS", classes="panel-title")
        yield Static("", id="status-content")
    
    def watch_status(self, status: str) -> None:
        """Update status display"""
        color = "green" if status == "RUNNING" else "yellow" if status == "INITIALIZING" else "red"
        content = f"""
[bold {color}]Status:[/bold {color}] {status}
[bold]Strategy:[/bold] Comprehensive Testing
[bold]Mode:[/bold] Continuous Testing
[bold]Interval:[/bold] 30 seconds
"""
        self.query_one("#status-content").update(content)


class OracleTUI(App):
    """Oracle monitoring dashboard"""
    
    CSS = """
    .panel-title {
        background: $boost;
        color: $text;
        padding: 1;
        text-align: center;
        text-style: bold;
    }
    
    SignalPanel {
        border: solid green;
        height: 15;
        margin: 1;
    }
    
    TestProgressPanel {
        border: solid blue;
        height: 10;
        margin: 1;
    }
    
    MarketDataPanel {
        border: solid yellow;
        height: 20;
        margin: 1;
    }
    
    SystemStatusPanel {
        border: solid cyan;
        height: 10;
        margin: 1;
    }
    
    SignalHistoryTable {
        border: solid magenta;
        margin: 1;
    }
    
    #signal-log {
        border: solid white;
        margin: 1;
    }
    """
    
    def __init__(self):
        super().__init__()
        self.redis_client = None
        self.signal_history = []
        
    def compose(self) -> ComposeResult:
        """Create dashboard layout"""
        yield Header(show_clock=True)
        
        with Container():
            with Horizontal():
                # Left column
                with Vertical():
                    yield SignalPanel()
                    yield TestProgressPanel()
                    yield SystemStatusPanel()
                
                # Right column
                with Vertical():
                    yield MarketDataPanel()
                    yield SignalHistoryTable()
            
            # Bottom - log output
            yield Log(id="signal-log", highlight=True, markup=True)
        
        yield Footer()
    
    def on_mount(self) -> None:
        """Start monitoring when app starts"""
        # Connect to Redis
        try:
            self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
            self.redis_client.ping()
            self.query_one(SystemStatusPanel).status = "CONNECTED"
            
            # Start monitoring
            self.set_interval(1, self.update_dashboard)
            self.set_interval(2, self.check_signals)
            
        except Exception as e:
            self.query_one(SystemStatusPanel).status = f"ERROR: {e}"
    
    def update_dashboard(self) -> None:
        """Update dashboard with latest data"""
        if not self.redis_client:
            return
        
        try:
            # Get Oracle status from Redis
            status = self.redis_client.get("oracle:status")
            if status:
                status_data = json.loads(status)
                self.query_one(TestProgressPanel).progress_data = status_data
                
                if status_data.get('running'):
                    self.query_one(SystemStatusPanel).status = "RUNNING"
            
            # Get market data
            market_data = {}
            for key in self.redis_client.keys("market:*"):
                symbol = key.split(":")[-1]
                data = self.redis_client.get(key)
                if data:
                    market_data[symbol] = json.loads(data)
            
            if market_data:
                self.query_one(MarketDataPanel).market_data = market_data
                
        except Exception as e:
            log = self.query_one("#signal-log", Log)
            log.write(f"[red]Error updating dashboard: {e}[/red]")
    
    def check_signals(self) -> None:
        """Check for new signals"""
        if not self.redis_client:
            return
        
        try:
            # Subscribe to signals channel
            pubsub = self.redis_client.pubsub()
            pubsub.subscribe('orion:signals')
            
            # Get one message with short timeout
            message = pubsub.get_message(timeout=0.1)
            if message and message['type'] == 'message':
                signal_data = json.loads(message['data'])
                
                if signal_data.get('type') == 'trade_signal':
                    signal = signal_data['data']
                    
                    # Update current signal display
                    self.query_one(SignalPanel).current_signal = signal
                    
                    # Add to history
                    self.add_to_history(signal)
                    
                    # Log
                    log = self.query_one("#signal-log", Log)
                    log.write(f"[green]✅ Signal generated:[/green] {signal['signal_id']}")
                    log.write(f"  Symbol: {signal['symbol']} | Side: {signal['side']} | Qty: {signal.get('quantity', 'N/A')}")
                    log.write(f"  Algorithm: {signal.get('order_type_hint', 'N/A')}")
                    
        except Exception as e:
            pass  # Silent fail for subscription checks
    
    def add_to_history(self, signal: Dict) -> None:
        """Add signal to history table"""
        table = self.query_one("#signal-table", DataTable)
        
        # Add row
        table.add_row(
            datetime.now().strftime("%H:%M:%S"),
            signal.get('signal_id', 'N/A')[:20],
            signal.get('symbol', 'N/A'),
            signal.get('side', 'N/A'),
            str(signal.get('quantity', 'N/A')),
            signal.get('order_type_hint', 'N/A'),
            "SENT"
        )
        
        # Keep only last 20 entries
        if len(table.rows) > 20:
            table.remove_row(table.rows[0])


if __name__ == "__main__":
    app = OracleTUI()
    app.run()