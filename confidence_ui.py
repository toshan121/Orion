#!/usr/bin/env python3
"""
Confidence-Based Trading UI
Minimizes anxiety, maximizes education
No tick-by-tick, no raw P&L, just confidence metrics
"""

import tkinter as tk
from tkinter import ttk, messagebox
import requests
import threading
import time
from datetime import datetime
import json

class ConfidenceUI:
    """
    Trading UI focused on confidence metrics, not P&L
    Updates slowly, shows zones not numbers, educational focus
    """
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Orion Trading - Confidence Monitor")
        self.root.geometry("1200x700")
        self.root.configure(bg='#f8f9fa')
        
        # API endpoint
        self.api_url = "http://localhost:8001"
        
        # Data storage
        self.dashboard_data = {}
        self.last_update = None
        
        # Colors
        self.colors = {
            'green': '#28a745',
            'yellow': '#ffc107',
            'red': '#dc3545',
            'neutral': '#6c757d',
            'bg': '#f8f9fa',
            'white': '#ffffff'
        }
        
        # Create UI
        self.create_widgets()
        
        # Start update thread (60 second intervals)
        self.running = True
        self.start_update_thread()
        
    def create_widgets(self):
        """Create all UI elements with focus on confidence, not cash"""
        
        # Main container
        main_frame = tk.Frame(self.root, bg=self.colors['bg'])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # ============ HEADER ============
        self.create_header(main_frame)
        
        # ============ MAIN DASHBOARD ============
        dashboard_frame = tk.Frame(main_frame, bg=self.colors['bg'])
        dashboard_frame.pack(fill=tk.BOTH, expand=True, pady=20)
        
        # Three columns
        self.create_confidence_column(dashboard_frame)
        self.create_education_column(dashboard_frame)
        self.create_status_column(dashboard_frame)
        
        # ============ BOTTOM SECTION ============
        self.create_bottom_section(main_frame)
        
    def create_header(self, parent):
        """Create header with ALPHA DECAY indicator - the ultimate metric"""
        header_frame = tk.Frame(parent, bg=self.colors['white'], relief=tk.RAISED, bd=1)
        header_frame.pack(fill=tk.X, pady=(0, 20))
        
        inner_frame = tk.Frame(header_frame, bg=self.colors['white'])
        inner_frame.pack(padx=20, pady=15)
        
        # ALPHA DECAY indicator (MOST IMPORTANT)
        alpha_frame = tk.Frame(inner_frame, bg=self.colors['white'])
        alpha_frame.pack(side=tk.LEFT, padx=(0, 30))
        
        tk.Label(alpha_frame, text="ALPHA STATUS:", 
                font=('Arial', 12, 'bold'), 
                bg=self.colors['white']).pack(side=tk.LEFT, padx=(0, 10))
        
        self.alpha_status_label = tk.Label(alpha_frame,
                                          text="CHECKING...",
                                          font=('Arial', 16, 'bold'),
                                          fg=self.colors['neutral'],
                                          bg=self.colors['white'])
        self.alpha_status_label.pack(side=tk.LEFT)
        
        # Alpha action
        self.alpha_action_label = tk.Label(inner_frame,
                                          text="",
                                          font=('Arial', 11),
                                          fg=self.colors['neutral'],
                                          bg=self.colors['white'])
        self.alpha_action_label.pack(side=tk.LEFT, padx=20)
        
        # Health indicator (colored circle)
        self.health_canvas = tk.Canvas(inner_frame, width=30, height=30, 
                                      bg=self.colors['white'], highlightthickness=0)
        self.health_canvas.pack(side=tk.LEFT, padx=(0, 15))
        self.health_indicator = self.health_canvas.create_oval(5, 5, 25, 25, 
                                                               fill=self.colors['neutral'])
        
        # Confidence score
        self.confidence_label = tk.Label(inner_frame, 
                                        text="Zone: Calculating...",
                                        font=('Arial', 14),
                                        bg=self.colors['white'])
        self.confidence_label.pack(side=tk.LEFT, padx=15)
        
        # Confidence message
        self.confidence_message = tk.Label(inner_frame,
                                          text="Initializing system...",
                                          font=('Arial', 12),
                                          fg=self.colors['neutral'],
                                          bg=self.colors['white'])
        self.confidence_message.pack(side=tk.LEFT, padx=15)
        
        # Last update
        self.update_label = tk.Label(inner_frame,
                                    text="Last Update: Never",
                                    font=('Arial', 10),
                                    fg=self.colors['neutral'],
                                    bg=self.colors['white'])
        self.update_label.pack(side=tk.RIGHT, padx=15)
        
    def create_confidence_column(self, parent):
        """Left column - Confidence Metrics"""
        column_frame = tk.Frame(parent, bg=self.colors['bg'])
        column_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        # Title
        title = tk.Label(column_frame, text="Confidence Metrics",
                        font=('Arial', 14, 'bold'),
                        bg=self.colors['bg'])
        title.pack(pady=(0, 15))
        
        # Performance Health
        perf_frame = self.create_metric_card(column_frame, "Performance Health")
        self.perf_bar = self.create_progress_bar(perf_frame)
        self.perf_text = tk.Label(perf_frame, text="Analyzing...",
                                 font=('Arial', 10),
                                 bg=self.colors['white'])
        self.perf_text.pack(pady=5)
        
        # Execution Quality
        exec_frame = self.create_metric_card(column_frame, "Execution Quality")
        self.exec_rating = tk.Label(exec_frame, text="—",
                                   font=('Arial', 16, 'bold'),
                                   bg=self.colors['white'])
        self.exec_rating.pack(pady=10)
        self.exec_details = tk.Label(exec_frame, text="",
                                    font=('Arial', 9),
                                    fg=self.colors['neutral'],
                                    bg=self.colors['white'])
        self.exec_details.pack()
        
        # Risk Compliance
        risk_frame = self.create_metric_card(column_frame, "Risk Compliance")
        self.risk_status = tk.Label(risk_frame, text="✓ All limits respected",
                                   font=('Arial', 11),
                                   fg=self.colors['green'],
                                   bg=self.colors['white'])
        self.risk_status.pack(pady=5)
        self.trade_count_label = tk.Label(risk_frame, text="Trades: 0 of 100",
                                         font=('Arial', 10),
                                         bg=self.colors['white'])
        self.trade_count_label.pack(pady=5)
        
    def create_education_column(self, parent):
        """Center column - Educational Insights"""
        column_frame = tk.Frame(parent, bg=self.colors['bg'])
        column_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        
        # Title
        title = tk.Label(column_frame, text="Educational Insights",
                        font=('Arial', 14, 'bold'),
                        bg=self.colors['bg'])
        title.pack(pady=(0, 15))
        
        # Market Learning
        learn_frame = self.create_metric_card(column_frame, "Market Learning")
        self.strategy_conf = tk.Label(learn_frame, text="Strategy Confidence: —",
                                     font=('Arial', 11),
                                     bg=self.colors['white'])
        self.strategy_conf.pack(pady=5)
        self.market_regime = tk.Label(learn_frame, text="Market Regime: —",
                                     font=('Arial', 11),
                                     bg=self.colors['white'])
        self.market_regime.pack(pady=5)
        self.adaptation = tk.Label(learn_frame, text="Adaptation: —",
                                  font=('Arial', 11),
                                  bg=self.colors['white'])
        self.adaptation.pack(pady=5)
        
        # Paper vs Live Alignment
        align_frame = self.create_metric_card(column_frame, "Paper vs Live")
        self.alignment_bar = self.create_progress_bar(align_frame)
        self.alignment_text = tk.Label(align_frame, text="Checking alignment...",
                                      font=('Arial', 10),
                                      bg=self.colors['white'])
        self.alignment_text.pack(pady=5)
        
        # Educational Messages
        msg_frame = self.create_metric_card(column_frame, "Recent Learning")
        self.edu_messages = tk.Text(msg_frame, height=4, width=40,
                                   font=('Arial', 10),
                                   bg=self.colors['white'],
                                   relief=tk.FLAT,
                                   wrap=tk.WORD)
        self.edu_messages.pack(padx=10, pady=10)
        self.edu_messages.config(state=tk.DISABLED)
        
    def create_status_column(self, parent):
        """Right column - System Status"""
        column_frame = tk.Frame(parent, bg=self.colors['bg'])
        column_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
        # Title
        title = tk.Label(column_frame, text="System Status",
                        font=('Arial', 14, 'bold'),
                        bg=self.colors['bg'])
        title.pack(pady=(0, 15))
        
        # Component Health
        comp_frame = self.create_metric_card(column_frame, "Components")
        
        self.component_labels = {}
        components = ['OMS', 'Risk', 'SOR', 'Monitor', 'TCA', 'Alerts']
        
        for comp in components:
            comp_row = tk.Frame(comp_frame, bg=self.colors['white'])
            comp_row.pack(fill=tk.X, padx=10, pady=3)
            
            # Status indicator
            indicator = tk.Label(comp_row, text="●", font=('Arial', 12),
                               fg=self.colors['neutral'], bg=self.colors['white'])
            indicator.pack(side=tk.LEFT, padx=(0, 10))
            
            # Component name
            name = tk.Label(comp_row, text=comp, font=('Arial', 11),
                          bg=self.colors['white'])
            name.pack(side=tk.LEFT)
            
            # Status text
            status = tk.Label(comp_row, text="Checking...", font=('Arial', 10),
                            fg=self.colors['neutral'], bg=self.colors['white'])
            status.pack(side=tk.RIGHT)
            
            self.component_labels[comp.lower()] = {
                'indicator': indicator,
                'status': status
            }
            
    def create_bottom_section(self, parent):
        """Create bottom section with kill switch"""
        bottom_frame = tk.Frame(parent, bg=self.colors['bg'])
        bottom_frame.pack(fill=tk.X, pady=20)
        
        # Kill Switch Button
        self.kill_button = tk.Button(bottom_frame,
                                    text="🛑 KILL SWITCH",
                                    font=('Arial', 16, 'bold'),
                                    bg=self.colors['red'],
                                    fg='white',
                                    activebackground='#a02020',
                                    activeforeground='white',
                                    command=self.execute_kill_switch,
                                    height=2,
                                    width=20)
        self.kill_button.pack()
        
        # Kill switch description
        desc = tk.Label(bottom_frame,
                       text="Emergency: Cancels all orders and closes all positions",
                       font=('Arial', 10),
                       fg=self.colors['neutral'],
                       bg=self.colors['bg'])
        desc.pack(pady=5)
        
    def create_metric_card(self, parent, title):
        """Create a metric card with title"""
        frame = tk.Frame(parent, bg=self.colors['white'], relief=tk.RAISED, bd=1)
        frame.pack(fill=tk.X, pady=10)
        
        title_label = tk.Label(frame, text=title,
                              font=('Arial', 11, 'bold'),
                              bg=self.colors['white'])
        title_label.pack(pady=(10, 5))
        
        return frame
        
    def create_progress_bar(self, parent):
        """Create a colored progress bar"""
        canvas = tk.Canvas(parent, height=20, bg=self.colors['white'], 
                          highlightthickness=0)
        canvas.pack(fill=tk.X, padx=20, pady=10)
        return canvas
        
    def update_progress_bar(self, canvas, value, zone='green'):
        """Update progress bar with value and color"""
        canvas.delete("all")
        width = canvas.winfo_width()
        if width <= 1:
            width = 300  # Default width
            
        # Background
        canvas.create_rectangle(0, 5, width, 15, fill='#e0e0e0', outline='')
        
        # Progress
        progress_width = int(width * value)
        color = self.colors.get(zone, self.colors['neutral'])
        canvas.create_rectangle(0, 5, progress_width, 15, fill=color, outline='')
        
    def execute_kill_switch(self):
        """Execute kill switch with confirmation"""
        result = messagebox.askyesno(
            "Kill Switch Confirmation",
            "This will immediately:\n\n"
            "• Cancel ALL open orders\n"
            "• Close ALL positions\n"
            "• Stop all trading\n\n"
            "Are you sure you want to proceed?",
            icon='warning'
        )
        
        if result:
            try:
                response = requests.post(f"{self.api_url}/api/ui/kill-switch")
                data = response.json()
                
                if data.get('success'):
                    messagebox.showinfo(
                        "Kill Switch Executed",
                        f"Successfully executed:\n"
                        f"• Cancelled {data.get('orders_cancelled', 0)} orders\n"
                        f"• Closed {data.get('positions_closed', 0)} positions"
                    )
                else:
                    messagebox.showerror(
                        "Kill Switch Error",
                        f"Error: {data.get('message', 'Unknown error')}"
                    )
            except Exception as e:
                messagebox.showerror("Connection Error", f"Could not execute: {str(e)}")
                
    def update_dashboard(self):
        """Update dashboard with latest data including ALPHA DECAY"""
        try:
            response = requests.get(f"{self.api_url}/api/ui/dashboard")
            self.dashboard_data = response.json()
            
            # Get alpha decay data - MOST IMPORTANT
            alpha_decay = self.dashboard_data.get('alpha_decay', {})
            
            # Update ALPHA STATUS
            alpha_status = alpha_decay.get('status', 'UNKNOWN')
            alpha_zone = alpha_decay.get('zone', 'neutral')
            alpha_action = alpha_decay.get('action', '')
            
            # Update alpha display
            status_colors = {
                'HEALTHY': self.colors['green'],
                'DECAYING': self.colors['yellow'],
                'DEAD': self.colors['red'],
                'ERROR': self.colors['red'],
                'UNKNOWN': self.colors['neutral']
            }
            
            self.alpha_status_label.config(
                text=alpha_status,
                fg=status_colors.get(alpha_status, self.colors['neutral'])
            )
            
            self.alpha_action_label.config(
                text=alpha_action[:50] + '...' if len(alpha_action) > 50 else alpha_action,
                fg=status_colors.get(alpha_status, self.colors['neutral'])
            )
            
            # If alpha is DEAD, make it VERY obvious
            if alpha_decay.get('kill_switch'):
                self.alpha_status_label.config(
                    text="⚠️ ALPHA DEAD - STOP TRADING! ⚠️",
                    fg=self.colors['red'],
                    font=('Arial', 18, 'bold')
                )
            
            # Update header
            zone = self.dashboard_data.get('confidence_zone', 'neutral')
            health_metrics = self.dashboard_data.get('health_metrics', {})
            
            # Update health indicator
            color = self.colors.get(zone, self.colors['neutral'])
            self.health_canvas.itemconfig(self.health_indicator, fill=color)
            
            # Update confidence label (no percentage, just zone)
            zone_text = {
                'green': 'Operating in GREEN zone',
                'yellow': 'Operating in YELLOW zone',
                'red': 'Operating in RED zone'
            }
            self.confidence_label.config(text=zone_text.get(zone, 'Checking...'), fg=color)
            self.confidence_message.config(
                text=self.dashboard_data.get('confidence_message', ''),
                fg=color
            )
            
            # Update last update time
            self.update_label.config(text=f"Last Update: {datetime.now().strftime('%H:%M:%S')}")
            
            # Update performance metrics
            perf = self.dashboard_data.get('performance_metrics', {})
            if perf.get('within_expected'):
                self.perf_text.config(text="Within expected range", fg=self.colors['green'])
                self.update_progress_bar(self.perf_bar, 0.85, 'green')
            else:
                deviation = perf.get('deviation_percent', 0)
                self.perf_text.config(text=f"Deviation: {deviation:.1f}%", fg=self.colors['yellow'])
                self.update_progress_bar(self.perf_bar, max(0, 1 - deviation/100), 'yellow')
                
            # Update execution quality
            exec_data = self.dashboard_data.get('execution_metrics', {})
            rating = exec_data.get('quality_rating', '—')
            self.exec_rating.config(text=rating)
            
            rating_colors = {
                'EXCELLENT': self.colors['green'],
                'GOOD': self.colors['green'],
                'ACCEPTABLE': self.colors['yellow'],
                'POOR': self.colors['red']
            }
            self.exec_rating.config(fg=rating_colors.get(rating, self.colors['neutral']))
            
            # Update risk compliance
            risk = self.dashboard_data.get('risk_metrics', {})
            if risk.get('all_limits_respected'):
                self.risk_status.config(text="✓ All limits respected", fg=self.colors['green'])
            else:
                self.risk_status.config(text="⚠ Review risk limits", fg=self.colors['yellow'])
                
            trade_count = risk.get('trade_count', 0)
            trade_limit = risk.get('trade_limit', 100)
            self.trade_count_label.config(text=f"Trades: {trade_count} of {trade_limit}")
            
            # Update educational insights
            edu = self.dashboard_data.get('educational_insights', {})
            conf = edu.get('strategy_confidence', 0)
            self.strategy_conf.config(text=f"Strategy Confidence: {conf:.0%}")
            self.market_regime.config(text=f"Market Regime: {edu.get('market_regime', '—').title()}")
            self.adaptation.config(text=f"Adaptation: {edu.get('adaptation_status', '—').title()}")
            
            # Update alignment
            alignment = self.dashboard_data.get('paper_live_alignment', 0)
            self.update_progress_bar(self.alignment_bar, alignment, 
                                    'green' if alignment > 0.85 else 'yellow')
            self.alignment_text.config(text=f"Alignment: {alignment:.0%}")
            
            # Update educational messages
            messages = self.dashboard_data.get('educational_messages', [])
            self.edu_messages.config(state=tk.NORMAL)
            self.edu_messages.delete(1.0, tk.END)
            for msg in messages:
                self.edu_messages.insert(tk.END, f"• {msg}\n")
            self.edu_messages.config(state=tk.DISABLED)
            
            # Update component status
            components = self.dashboard_data.get('components_health', {})
            comp_map = {'oms': 'oms', 'risk': 'risk_manager', 'sor': 'sor',
                       'monitor': 'monitor', 'tca': 'tca', 'alerts': 'alerts'}
            
            for display_name, api_name in comp_map.items():
                if display_name in self.component_labels:
                    is_healthy = components.get(api_name, False)
                    labels = self.component_labels[display_name]
                    
                    if is_healthy:
                        labels['indicator'].config(fg=self.colors['green'])
                        labels['status'].config(text="Active", fg=self.colors['green'])
                    else:
                        labels['indicator'].config(fg=self.colors['red'])
                        labels['status'].config(text="Error", fg=self.colors['red'])
                        
        except Exception as e:
            print(f"Update error: {e}")
            
    def update_loop(self):
        """Background thread for updates (60 second intervals)"""
        while self.running:
            self.root.after(0, self.update_dashboard)
            time.sleep(60)  # Update every 60 seconds (not tick-by-tick!)
            
    def start_update_thread(self):
        """Start the update thread"""
        thread = threading.Thread(target=self.update_loop, daemon=True)
        thread.start()
        
        # Initial update
        self.root.after(1000, self.update_dashboard)
        
    def run(self):
        """Run the UI"""
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
        
    def on_closing(self):
        """Handle window closing"""
        self.running = False
        self.root.destroy()

if __name__ == "__main__":
    ui = ConfidenceUI()
    ui.run()