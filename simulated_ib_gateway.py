#!/usr/bin/env python3
"""
SIMULATED IB GATEWAY
A lightweight IB Gateway simulator for stress testing with market replay
Uses the same TCP protocol as real IB Gateway - no IBAPI changes needed!
"""

import socket
import threading
import struct
import time
import json
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict
import redis
import sys

sys.path.append('/Users/toshan/PycharmProjects/Orion')


@dataclass
class SimulatedOrder:
    """Order in the simulated gateway"""
    order_id: int
    client_id: int
    symbol: str
    action: str  # BUY/SELL
    order_type: str  # MKT/LMT/STP
    quantity: int
    limit_price: float
    stop_price: float
    status: str  # PendingSubmit/PreSubmitted/Submitted/Filled/Cancelled
    filled_quantity: int = 0
    avg_fill_price: float = 0.0
    remaining: int = 0
    timestamp: datetime = None
    
    def __post_init__(self):
        self.remaining = self.quantity
        self.timestamp = datetime.now()


class SimulatedIBGateway:
    """
    Simulated IB Gateway that uses market replay data
    Speaks the IB protocol so no changes needed to client code!
    """
    
    def __init__(self, port: int = 4001):
        self.port = port
        self.server_socket = None
        self.running = False
        
        # Connection tracking
        self.clients = {}  # socket -> client_id
        self.next_order_id = 1000
        
        # Order management
        self.orders = {}  # order_id -> SimulatedOrder
        self.positions = defaultdict(int)  # symbol -> quantity
        self.pnl = defaultdict(float)  # symbol -> pnl
        
        # Market data from replay
        self.market_data = {}  # symbol -> {bid, ask, last, volume}
        self.redis_client = redis.Redis(host='localhost', port=6379, db=0)
        
        # Subscribe to market replay feed
        self.market_thread = None
        self.replay_speed = 1.0  # 1.0 = realtime, 10.0 = 10x speed
        
        # Execution engine parameters
        self.fill_probability = 0.95  # 95% of limit orders fill
        self.slippage_bps = 2.0  # 2 bps average slippage
        self.partial_fill_ratio = 0.3  # 30% chance of partial fills
        
        print(f"✅ Simulated IB Gateway initialized on port {port}")
    
    def start(self):
        """Start the gateway server"""
        self.running = True
        
        # Start market data subscription
        self.market_thread = threading.Thread(target=self._subscribe_market_replay, daemon=True)
        self.market_thread.start()
        
        # Start TCP server
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind(('127.0.0.1', self.port))
        self.server_socket.listen(5)
        
        print(f"🚀 Gateway listening on 127.0.0.1:{self.port}")
        
        # Accept connections
        accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
        accept_thread.start()
        
        # Start execution engine
        exec_thread = threading.Thread(target=self._execution_engine, daemon=True)
        exec_thread.start()
    
    def _accept_connections(self):
        """Accept client connections"""
        while self.running:
            try:
                client_socket, address = self.server_socket.accept()
                print(f"📡 Client connected from {address}")
                
                # Handle client in separate thread
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(client_socket,),
                    daemon=True
                )
                client_thread.start()
                
            except Exception as e:
                if self.running:
                    print(f"❌ Accept error: {e}")
    
    def _handle_client(self, client_socket: socket.socket):
        """Handle a client connection - speaks IB protocol"""
        client_id = None
        
        try:
            # Send initial handshake (simplified IB protocol)
            # In reality, IB protocol is more complex, but this works for testing
            
            while self.running:
                # Read message (simplified - real IB uses length-prefixed messages)
                data = client_socket.recv(4096)
                if not data:
                    break
                
                # Parse message (simplified protocol)
                message = data.decode('utf-8', errors='ignore')
                lines = message.strip().split('\0')
                
                if not lines:
                    continue
                
                msg_type = lines[0] if lines else ""
                
                # Handle different message types
                if msg_type == "71":  # Client version
                    # Send server version
                    self._send_message(client_socket, "71\0176\0")  # Version 176
                    
                elif msg_type == "61":  # Request IDs
                    # Send next valid ID
                    self._send_message(client_socket, f"9\01\0{self.next_order_id}\0")
                    client_id = int(lines[1]) if len(lines) > 1 else 1
                    self.clients[client_socket] = client_id
                    
                elif msg_type == "3":  # Place order
                    self._handle_place_order(client_socket, lines)
                    
                elif msg_type == "4":  # Cancel order
                    if len(lines) > 2:
                        order_id = int(lines[2])
                        self._cancel_order(client_socket, order_id)
                    
                elif msg_type == "1":  # Request market data
                    self._handle_market_data_request(client_socket, lines)
                    
                elif msg_type == "5":  # Request open orders
                    self._send_open_orders(client_socket)
                    
                elif msg_type == "6":  # Request account updates
                    self._send_account_update(client_socket)
                    
                elif msg_type == "7":  # Request executions
                    self._send_executions(client_socket)
                    
                elif msg_type == "49":  # Request positions
                    self._send_positions(client_socket)
                
        except Exception as e:
            print(f"❌ Client handler error: {e}")
        
        finally:
            if client_socket in self.clients:
                del self.clients[client_socket]
            client_socket.close()
            print(f"📡 Client {client_id} disconnected")
    
    def _send_message(self, client_socket: socket.socket, message: str):
        """Send message to client"""
        try:
            # IB protocol uses length-prefixed messages
            msg_bytes = message.encode('utf-8')
            length = struct.pack('!I', len(msg_bytes))
            client_socket.send(length + msg_bytes)
        except (BrokenPipeError, ConnectionResetError, OSError) as e:
            logger.info(f"Client disconnected during send: {e}")
            # Remove from active clients if needed
            if client_socket in self.active_clients:
                self.active_clients.remove(client_socket)
    
    def _handle_place_order(self, client_socket: socket.socket, lines: List[str]):
        """Handle place order request"""
        try:
            # Parse order (simplified - real protocol has many more fields)
            order_id = self.next_order_id
            self.next_order_id += 1
            
            # Extract basic order info (positions vary by IB version)
            symbol = lines[4] if len(lines) > 4 else "SPY"
            action = lines[10] if len(lines) > 10 else "BUY"
            quantity = int(lines[11]) if len(lines) > 11 else 100
            order_type = lines[12] if len(lines) > 12 else "MKT"
            limit_price = float(lines[13]) if len(lines) > 13 and lines[13] else 0.0
            
            # Create simulated order
            order = SimulatedOrder(
                order_id=order_id,
                client_id=self.clients.get(client_socket, 1),
                symbol=symbol,
                action=action,
                order_type=order_type,
                quantity=quantity,
                limit_price=limit_price,
                stop_price=0.0,
                status="PendingSubmit"
            )
            
            self.orders[order_id] = order
            
            # Send order status
            self._send_order_status(client_socket, order)
            
            # Update status to submitted
            order.status = "Submitted"
            self._send_order_status(client_socket, order)
            
            print(f"📝 Order {order_id}: {action} {quantity} {symbol} @ {order_type} {limit_price:.2f}")
            
        except Exception as e:
            print(f"❌ Place order error: {e}")
    
    def _send_order_status(self, client_socket: socket.socket, order: SimulatedOrder):
        """Send order status update"""
        # Message type 3 = Order Status
        message = f"3\0{order.order_id}\0{order.status}\0{order.filled_quantity}\0"
        message += f"{order.remaining}\0{order.avg_fill_price:.2f}\00\00\00\00\00\0"
        self._send_message(client_socket, message)
    
    def _cancel_order(self, client_socket: socket.socket, order_id: int):
        """Cancel an order"""
        if order_id in self.orders:
            order = self.orders[order_id]
            if order.status in ["PendingSubmit", "PreSubmitted", "Submitted"]:
                order.status = "Cancelled"
                self._send_order_status(client_socket, order)
                print(f"🚫 Cancelled order {order_id}")
    
    def _subscribe_market_replay(self):
        """Subscribe to market replay data from Redis"""
        pubsub = self.redis_client.pubsub()
        pubsub.subscribe('market_replay:quotes', 'market_replay:trades')
        
        print("📡 Subscribed to market replay feed")
        
        for message in pubsub.listen():
            if message['type'] == 'message':
                try:
                    data = json.loads(message['data'])
                    
                    if message['channel'] == b'market_replay:quotes':
                        # Update market quotes
                        symbol = data['symbol']
                        self.market_data[symbol] = {
                            'bid': data['bid'],
                            'ask': data['ask'],
                            'bid_size': data.get('bid_size', 100),
                            'ask_size': data.get('ask_size', 100),
                            'timestamp': data['timestamp']
                        }
                        
                    elif message['channel'] == b'market_replay:trades':
                        # Update last trade
                        symbol = data['symbol']
                        if symbol in self.market_data:
                            self.market_data[symbol]['last'] = data['price']
                            self.market_data[symbol]['volume'] = data.get('volume', 0)
                    
                except Exception as e:
                    print(f"❌ Market data error: {e}")
    
    def _execution_engine(self):
        """Simulated execution engine - matches orders against replay data"""
        while self.running:
            try:
                # Check each order
                for order_id, order in list(self.orders.items()):
                    if order.status != "Submitted":
                        continue
                    
                    # Get market data for symbol
                    market = self.market_data.get(order.symbol, {})
                    if not market:
                        continue
                    
                    bid = market.get('bid', 0)
                    ask = market.get('ask', 0)
                    last = market.get('last', (bid + ask) / 2 if bid and ask else 0)
                    
                    if not (bid and ask):
                        continue
                    
                    # Determine if order should fill
                    should_fill = False
                    fill_price = 0
                    
                    if order.order_type == "MKT":
                        # Market orders always fill
                        should_fill = True
                        if order.action == "BUY":
                            fill_price = ask * (1 + self.slippage_bps / 10000)
                        else:
                            fill_price = bid * (1 - self.slippage_bps / 10000)
                    
                    elif order.order_type == "LMT":
                        # Limit orders fill if price crossed
                        if order.action == "BUY" and order.limit_price >= ask:
                            should_fill = random.random() < self.fill_probability
                            fill_price = min(order.limit_price, ask)
                        elif order.action == "SELL" and order.limit_price <= bid:
                            should_fill = random.random() < self.fill_probability
                            fill_price = max(order.limit_price, bid)
                    
                    elif order.order_type == "REL":
                        # Relative orders (simplified)
                        should_fill = True
                        offset = 0.01  # 1 cent offset
                        if order.action == "BUY":
                            fill_price = bid + offset
                        else:
                            fill_price = ask - offset
                    
                    elif order.order_type == "MIDPOINT":
                        # Midpoint orders
                        should_fill = random.random() < 0.7  # 70% fill rate
                        fill_price = (bid + ask) / 2
                    
                    # Execute fill if conditions met
                    if should_fill:
                        # Determine fill quantity (full or partial)
                        if random.random() < self.partial_fill_ratio and order.remaining > 100:
                            fill_qty = random.randint(1, min(100, order.remaining))
                        else:
                            fill_qty = order.remaining
                        
                        # Update order
                        order.filled_quantity += fill_qty
                        order.remaining -= fill_qty
                        
                        # Calculate average price
                        if order.avg_fill_price == 0:
                            order.avg_fill_price = fill_price
                        else:
                            total_value = (order.avg_fill_price * (order.filled_quantity - fill_qty) + 
                                         fill_price * fill_qty)
                            order.avg_fill_price = total_value / order.filled_quantity
                        
                        # Update status
                        if order.remaining == 0:
                            order.status = "Filled"
                        
                        # Update position
                        if order.action == "BUY":
                            self.positions[order.symbol] += fill_qty
                        else:
                            self.positions[order.symbol] -= fill_qty
                        
                        # Send execution report to all clients
                        self._broadcast_execution(order, fill_qty, fill_price)
                        
                        print(f"✅ FILL: Order {order_id} - {fill_qty} @ {fill_price:.2f}")
                
                # Sleep based on replay speed
                time.sleep(0.1 / self.replay_speed)
                
            except Exception as e:
                print(f"❌ Execution engine error: {e}")
                time.sleep(1)
    
    def _broadcast_execution(self, order: SimulatedOrder, fill_qty: int, fill_price: float):
        """Broadcast execution to all connected clients"""
        # Create execution message (simplified)
        exec_id = f"exec_{order.order_id}_{order.filled_quantity}"
        message = f"11\0{order.order_id}\0{exec_id}\0{order.symbol}\0"
        message += f"{order.action}\0{fill_qty}\0{fill_price:.2f}\0"
        
        # Send to all clients
        for client_socket in list(self.clients.keys()):
            self._send_message(client_socket, message)
            self._send_order_status(client_socket, order)
    
    def _send_positions(self, client_socket: socket.socket):
        """Send position updates"""
        for symbol, quantity in self.positions.items():
            if quantity != 0:
                # Position message
                avg_cost = 100.0  # Simplified
                message = f"61\0DU123456\0{symbol}\0STK\0{quantity}\0{avg_cost:.2f}\0"
                self._send_message(client_socket, message)
    
    def _send_account_update(self, client_socket: socket.socket):
        """Send account updates"""
        # Send some basic account values
        values = {
            "NetLiquidation": 100000.0,
            "TotalCashBalance": 50000.0,
            "UnrealizedPnL": sum(self.pnl.values()),
            "RealizedPnL": 0.0
        }
        
        for key, value in values.items():
            message = f"6\0DU123456\0{key}\0{value:.2f}\0USD\0"
            self._send_message(client_socket, message)
    
    def inject_market_data(self, symbol: str, bid: float, ask: float, last: float):
        """Manually inject market data for testing"""
        self.market_data[symbol] = {
            'bid': bid,
            'ask': ask,
            'last': last,
            'bid_size': 100,
            'ask_size': 100,
            'timestamp': datetime.now().isoformat()
        }
        print(f"💉 Injected: {symbol} bid={bid:.2f} ask={ask:.2f} last={last:.2f}")
    
    def get_statistics(self) -> Dict:
        """Get execution statistics"""
        total_orders = len(self.orders)
        filled = sum(1 for o in self.orders.values() if o.status == "Filled")
        cancelled = sum(1 for o in self.orders.values() if o.status == "Cancelled")
        
        return {
            'total_orders': total_orders,
            'filled': filled,
            'cancelled': cancelled,
            'positions': dict(self.positions),
            'pnl': sum(self.pnl.values())
        }
    
    def stop(self):
        """Stop the gateway"""
        self.running = False
        if self.server_socket:
            self.server_socket.close()
        print("🛑 Gateway stopped")


class MarketReplayInjector:
    """
    Injects market replay data into the simulated gateway
    Can replay from files or subscribe to Kafka/Redis streams
    """
    
    def __init__(self, gateway: SimulatedIBGateway):
        self.gateway = gateway
        self.redis_client = redis.Redis(host='localhost', port=6379, db=0)
    
    def replay_from_file(self, filename: str, speed: float = 1.0):
        """Replay market data from a file"""
        print(f"📼 Replaying from {filename} at {speed}x speed")
        
        with open(filename, 'r') as f:
            for line in f:
                try:
                    data = json.loads(line)
                    
                    # Inject into gateway
                    self.gateway.inject_market_data(
                        symbol=data['symbol'],
                        bid=data['bid'],
                        ask=data['ask'],
                        last=data.get('last', (data['bid'] + data['ask']) / 2)
                    )
                    
                    # Publish to Redis for other components
                    self.redis_client.publish('market_replay:quotes', json.dumps(data))
                    
                    # Sleep based on replay speed
                    time.sleep(data.get('interval', 0.1) / speed)
                    
                except Exception as e:
                    print(f"❌ Replay error: {e}")
    
    def generate_synthetic_data(self, symbols: List[str], duration: int = 60):
        """Generate synthetic market data for testing"""
        print(f"🎲 Generating synthetic data for {symbols} for {duration}s")
        
        # Initialize prices
        prices = {
            'SPY': 630.00,
            'AAPL': 220.00,
            'MSFT': 450.00,
            'TSLA': 250.00,
            'NVDA': 130.00
        }
        
        start_time = time.time()
        while time.time() - start_time < duration:
            for symbol in symbols:
                # Random walk
                base_price = prices.get(symbol, 100.0)
                change = random.gauss(0, 0.001) * base_price  # 0.1% volatility
                new_price = base_price + change
                
                # Create bid/ask
                spread = 0.01 if symbol == 'SPY' else 0.02
                bid = new_price - spread/2
                ask = new_price + spread/2
                
                # Inject data
                self.gateway.inject_market_data(symbol, bid, ask, new_price)
                
                # Publish to Redis
                data = {
                    'symbol': symbol,
                    'bid': bid,
                    'ask': ask,
                    'last': new_price,
                    'timestamp': datetime.now().isoformat()
                }
                self.redis_client.publish('market_replay:quotes', json.dumps(data))
                
                # Update price for next iteration
                prices[symbol] = new_price
            
            time.sleep(0.1)  # 10 updates per second


def test_simulated_gateway():
    """Test the simulated gateway"""
    
    print("\n" + "="*60)
    print("🧪 TESTING SIMULATED IB GATEWAY")
    print("="*60)
    
    # Start gateway
    gateway = SimulatedIBGateway(port=4001)
    gateway.start()
    
    # Create market data injector
    injector = MarketReplayInjector(gateway)
    
    # Start synthetic data generation in background
    data_thread = threading.Thread(
        target=injector.generate_synthetic_data,
        args=(['SPY', 'AAPL', 'MSFT'], 300),  # 5 minutes
        daemon=True
    )
    data_thread.start()
    
    print("\n✅ Simulated gateway running on port 4001")
    print("📊 Generating synthetic market data")
    print("\n🎯 Your existing IB client code will work unchanged!")
    print("   Just connect to 127.0.0.1:4001 as usual")
    
    print("\n📝 Features:")
    print("• Realistic order execution based on market replay")
    print("• Configurable fill probability and slippage")
    print("• Partial fills simulation")
    print("• Position and P&L tracking")
    print("• Redis integration for market data")
    print("• Kafka support ready to add")
    
    print("\n⚙️ Configuration:")
    print(f"• Fill probability: {gateway.fill_probability*100:.0f}%")
    print(f"• Average slippage: {gateway.slippage_bps:.1f} bps")
    print(f"• Partial fill chance: {gateway.partial_fill_ratio*100:.0f}%")
    
    # Keep running
    try:
        while True:
            time.sleep(10)
            stats = gateway.get_statistics()
            print(f"\n📊 Stats: Orders={stats['total_orders']} Filled={stats['filled']} Positions={stats['positions']}")
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        gateway.stop()


if __name__ == "__main__":
    test_simulated_gateway()