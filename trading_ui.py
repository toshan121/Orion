#!/usr/bin/env python3
"""
SIMPLE TRADING UI
Clean, fast, no BS interface for the trading server
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import requests
import json
import threading
import time
from datetime import datetime
import redis

class TradingUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Orion Trading System")
        self.root.geometry("900x700")
        
        # Redis for market data
        self.redis = redis.Redis(host='localhost', port=6380, decode_responses=True)
        
        # Server URL
        self.server_url = "http://localhost:8000"
        
        # Active orders list
        self.active_orders = []
        
        # Create UI
        self.create_widgets()
        
        # Start background threads
        self.running = True
        self.start_background_threads()
        
    def create_widgets(self):
        """Create all UI elements"""
        
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # ============ HEADER ============
        header_frame = ttk.Frame(main_frame)
        header_frame.grid(row=0, column=0, columnspan=3, pady=10)
        
        title = ttk.Label(header_frame, text="ORION TRADING", font=('Arial', 20, 'bold'))
        title.pack()
        
        self.status_label = ttk.Label(header_frame, text="Status: Connecting...", font=('Arial', 12))
        self.status_label.pack()
        
        # ============ ORDER PLACEMENT ============
        order_frame = ttk.LabelFrame(main_frame, text="Place Order", padding="10")
        order_frame.grid(row=1, column=0, padx=5, pady=5, sticky=(tk.W, tk.E, tk.N))
        
        # Symbol
        ttk.Label(order_frame, text="Symbol:").grid(row=0, column=0, sticky=tk.W)
        self.symbol_var = tk.StringVar(value="ETHUSD")
        symbol_combo = ttk.Combobox(order_frame, textvariable=self.symbol_var, width=15)
        symbol_combo['values'] = ('ETHUSD', 'BTCUSD', 'SOLUSD', 'AAPL', 'TSLA', 'GOOGL')
        symbol_combo.grid(row=0, column=1, padx=5)
        
        # Side
        ttk.Label(order_frame, text="Side:").grid(row=1, column=0, sticky=tk.W)
        self.side_var = tk.StringVar(value="BUY")
        side_frame = ttk.Frame(order_frame)
        side_frame.grid(row=1, column=1, sticky=tk.W)
        ttk.Radiobutton(side_frame, text="BUY", variable=self.side_var, value="BUY").pack(side=tk.LEFT)
        ttk.Radiobutton(side_frame, text="SELL", variable=self.side_var, value="SELL").pack(side=tk.LEFT)
        
        # Quantity
        ttk.Label(order_frame, text="Quantity:").grid(row=2, column=0, sticky=tk.W)
        self.quantity_var = tk.IntVar(value=1)
        ttk.Spinbox(order_frame, from_=1, to=100, textvariable=self.quantity_var, width=10).grid(row=2, column=1, sticky=tk.W, padx=5)
        
        # Max Price
        ttk.Label(order_frame, text="Max Price:").grid(row=3, column=0, sticky=tk.W)
        self.max_price_var = tk.DoubleVar(value=0)
        self.max_price_entry = ttk.Entry(order_frame, textvariable=self.max_price_var, width=15)
        self.max_price_entry.grid(row=3, column=1, padx=5)
        
        # Urgency
        ttk.Label(order_frame, text="Urgency:").grid(row=4, column=0, sticky=tk.W)
        self.urgency_var = tk.StringVar(value="normal")
        urgency_frame = ttk.Frame(order_frame)
        urgency_frame.grid(row=4, column=1, columnspan=2, sticky=tk.W)
        
        ttk.Radiobutton(urgency_frame, text="⚡ URGENT", variable=self.urgency_var, 
                       value="urgent").pack(side=tk.LEFT)
        ttk.Radiobutton(urgency_frame, text="⚖️ NORMAL", variable=self.urgency_var, 
                       value="normal").pack(side=tk.LEFT)
        ttk.Radiobutton(urgency_frame, text="🎣 PATIENT", variable=self.urgency_var, 
                       value="patient").pack(side=tk.LEFT)
        
        # Buttons
        button_frame = ttk.Frame(order_frame)
        button_frame.grid(row=5, column=0, columnspan=3, pady=10)
        
        ttk.Button(button_frame, text="📈 Get Market Price", 
                  command=self.get_market_price).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="📝 Place Order", 
                  command=self.place_order).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="🛑 KILL ALL", 
                  command=self.kill_all).pack(side=tk.LEFT, padx=5)
        
        # ============ MARKET DATA ============
        market_frame = ttk.LabelFrame(main_frame, text="Market Data", padding="10")
        market_frame.grid(row=1, column=1, padx=5, pady=5, sticky=(tk.W, tk.E, tk.N))
        
        self.market_text = tk.Text(market_frame, width=25, height=10, font=('Courier', 10))
        self.market_text.pack()
        
        # ============ ACTIVE ORDERS ============
        orders_frame = ttk.LabelFrame(main_frame, text="Active Orders", padding="10")
        orders_frame.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        # Create treeview
        columns = ('Order ID', 'Symbol', 'Side', 'Qty', 'Price', 'Status')
        self.orders_tree = ttk.Treeview(orders_frame, columns=columns, height=8, show='headings')
        
        for col in columns:
            self.orders_tree.heading(col, text=col)
            self.orders_tree.column(col, width=100)
            
        self.orders_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(orders_frame, orient=tk.VERTICAL, command=self.orders_tree.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.orders_tree.configure(yscroll=scrollbar.set)
        
        # ============ LOG ============
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log", padding="10")
        log_frame.grid(row=3, column=0, columnspan=2, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, width=100, height=10, font=('Courier', 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # ============ POSITIONS ============
        pos_frame = ttk.LabelFrame(main_frame, text="Positions", padding="10")
        pos_frame.grid(row=1, column=2, rowspan=2, padx=5, pady=5, sticky=(tk.W, tk.E, tk.N))
        
        self.positions_text = tk.Text(pos_frame, width=25, height=15, font=('Courier', 10))
        self.positions_text.pack()
        
    def log(self, message):
        """Add message to log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        
    def get_market_price(self):
        """Get current market price and set max price"""
        symbol = self.symbol_var.get()
        
        # Get from Redis
        stream_key = f'alpaca_quotes_{symbol}'
        messages = self.redis.xrevrange(stream_key, count=1)
        
        if messages:
            msg_id, data = messages[0]
            bid = float(data.get('bid_price', 0))
            ask = float(data.get('ask_price', 0))
            
            # Set max price based on side
            if self.side_var.get() == "BUY":
                # For BUY, set slightly above ASK
                self.max_price_var.set(round(ask * 1.005, 2))
                self.log(f"Market: {symbol} Ask=${ask:.2f}, Max set to ${self.max_price_var.get()}")
            else:
                # For SELL, set slightly below BID
                self.max_price_var.set(round(bid * 0.995, 2))
                self.log(f"Market: {symbol} Bid=${bid:.2f}, Min set to ${self.max_price_var.get()}")
        else:
            self.log(f"No market data for {symbol}")
            
    def place_order(self):
        """Place an order"""
        
        order = {
            "symbol": self.symbol_var.get(),
            "side": self.side_var.get(),
            "quantity": self.quantity_var.get(),
            "max_price": self.max_price_var.get(),
            "urgency": self.urgency_var.get(),
            "time_limit": 120
        }
        
        if order["max_price"] == 0:
            messagebox.showwarning("Warning", "Please set max price or click 'Get Market Price'")
            return
            
        self.log(f"Placing order: {order['symbol']} {order['side']} x{order['quantity']}")
        
        try:
            response = requests.post(f"{self.server_url}/api/order", json=order)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('status') == 'REJECTED':
                    self.log(f"❌ Order rejected: {data.get('reason', 'Unknown')}")
                    messagebox.showwarning("Order Rejected", data.get('reason', 'Unknown reason'))
                else:
                    self.log(f"✅ Order placed: {data.get('order_id', 'Unknown')}")
                    self.active_orders.append(data.get('order_id'))
                    messagebox.showinfo("Success", f"Order placed: {data.get('order_id')}")
            else:
                self.log(f"❌ Failed: {response.text}")
                
        except Exception as e:
            self.log(f"❌ Error: {e}")
            messagebox.showerror("Error", str(e))
            
    def kill_all(self):
        """Emergency kill switch"""
        
        if messagebox.askyesno("Confirm", "Cancel ALL active orders?"):
            try:
                response = requests.post(f"{self.server_url}/api/kill")
                if response.status_code == 200:
                    data = response.json()
                    cancelled = len(data.get('cancelled_orders', []))
                    self.log(f"🛑 Kill switch activated - cancelled {cancelled} orders")
                    messagebox.showinfo("Kill Switch", f"Cancelled {cancelled} orders")
                    self.active_orders.clear()
            except Exception as e:
                self.log(f"❌ Kill switch error: {e}")
                
    def update_market_data(self):
        """Update market data display"""
        
        symbols = ['ETHUSD', 'BTCUSD', 'SOLUSD']
        text = ""
        
        for symbol in symbols:
            stream_key = f'alpaca_quotes_{symbol}'
            messages = self.redis.xrevrange(stream_key, count=1)
            
            if messages:
                msg_id, data = messages[0]
                bid = float(data.get('bid_price', 0))
                ask = float(data.get('ask_price', 0))
                spread = ask - bid
                
                text += f"{symbol:8s}\n"
                text += f"  Bid: ${bid:,.2f}\n"
                text += f"  Ask: ${ask:,.2f}\n"
                text += f"  Spr: ${spread:.2f}\n\n"
                
        self.market_text.delete('1.0', tk.END)
        self.market_text.insert('1.0', text)
        
    def update_orders(self):
        """Update active orders display"""
        
        # Clear tree
        for item in self.orders_tree.get_children():
            self.orders_tree.delete(item)
            
        # Update each order
        for order_id in self.active_orders[:]:  # Copy list to avoid modification issues
            try:
                response = requests.get(f"{self.server_url}/api/order/{order_id}")
                if response.status_code == 200:
                    data = response.json()
                    
                    # Add to tree
                    self.orders_tree.insert('', 'end', values=(
                        order_id[-8:],  # Short ID
                        data.get('symbol', ''),
                        data.get('side', ''),
                        data.get('filled', 0) + data.get('remaining', 0),
                        f"${data.get('current_price', 0):.2f}",
                        data.get('status', 'UNKNOWN')
                    ))
                    
                    # Remove if filled or cancelled
                    if data.get('status') in ['FILLED', 'CANCELLED']:
                        if order_id in self.active_orders:
                            self.active_orders.remove(order_id)
                        
            except (requests.RequestException, KeyError, ValueError) as e:
                self.log(f"Error updating order {order_id}: {e}")
                
    def update_positions(self):
        """Update positions display"""
        
        try:
            response = requests.get(f"{self.server_url}/api/status")
            if response.status_code == 200:
                data = response.json()
                
                text = f"Buying Power:\n${data.get('buying_power', 0):,.2f}\n\n"
                text += f"Active Orders: {data.get('active_orders', 0)}\n\n"
                
                # Would add positions here if available
                text += "Positions:\n"
                text += "(Coming soon)"
                
                self.positions_text.delete('1.0', tk.END)
                self.positions_text.insert('1.0', text)
                
                # Update status
                if data.get('alpaca_connected'):
                    self.status_label.config(text="Status: ✅ Connected", foreground='green')
                else:
                    self.status_label.config(text="Status: ❌ Disconnected", foreground='red')
                    
        except requests.RequestException as e:
            self.status_label.config(text="Status: ⚠️ Server Error", foreground='orange')
            self.positions_text.delete('1.0', tk.END)
            self.positions_text.insert('1.0', f"Connection error: {e}")
            
    def background_updater(self):
        """Background thread to update displays"""
        
        while self.running:
            try:
                if self.root.winfo_exists():
                    self.root.after(0, self.update_market_data)
                    self.root.after(0, self.update_orders)
                    self.root.after(0, self.update_positions)
            except tk.TclError:
                # Window was destroyed, stop updating
                self.running = False
                break
                
            time.sleep(2)  # Update every 2 seconds
            
    def start_background_threads(self):
        """Start background threads"""
        
        thread = threading.Thread(target=self.background_updater, daemon=True)
        thread.start()
        
    def run(self):
        """Run the UI"""
        
        self.log("Orion Trading UI started")
        self.log("Connected to server at " + self.server_url)
        
        # Handle close
        def on_closing():
            self.running = False
            self.root.destroy()
            
        self.root.protocol("WM_DELETE_WINDOW", on_closing)
        
        # Start
        self.root.mainloop()

if __name__ == "__main__":
    print("""
    =====================================
    ORION TRADING UI
    =====================================
    Simple, clean, fast
    =====================================
    """)
    
    # Check server
    try:
        response = requests.get("http://localhost:8000/api/status", timeout=2)
        print("✅ Server is running")
    except requests.ConnectionError:
        print("❌ Server not running! Connection refused.")
        print("Start it with: python3 simple_trading_server.py")
        exit(1)
    except requests.Timeout:
        print("❌ Server not responding! Timeout after 2 seconds.")
        print("Check if server is healthy: python3 simple_trading_server.py")
        exit(1)
        
    # Run UI
    app = TradingUI()
    app.run()