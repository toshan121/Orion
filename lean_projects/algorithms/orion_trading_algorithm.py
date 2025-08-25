
import clr
clr.AddReference("System")
clr.AddReference("QuantConnect.Algorithm")
clr.AddReference("QuantConnect.Common")

from System import *
from QuantConnect import *
from QuantConnect.Algorithm import *
from QuantConnect.Data import *
from QuantConnect.Orders import *
from QuantConnect.Algorithm.Framework.Execution import *

class OrionTradingAlgorithm(QCAlgorithm):
    """
    Orion Trading Algorithm with LEAN execution models
    Tests URGENT/NORMAL/PATIENT execution strategies
    """
    
    def Initialize(self):
        self.SetStartDate(2024, 1, 1)
        self.SetEndDate(2024, 12, 31)  
        self.SetCash(100000)
        
        # Add crypto asset
        self.crypto = self.AddCrypto("BTCUSD", Resolution.Minute)
        self.symbol = self.crypto.Symbol
        
        # Test different execution models
        self.urgent_model = ImmediateExecutionModel()
        self.normal_model = VolumeWeightedAveragePriceExecutionModel()
        self.patient_model = StandardDeviationExecutionModel()
        
        # Track execution performance
        self.executions = []
        self.current_strategy = "urgent"  # Start with urgent
        
        # Set execution model
        self.SetExecution(self.urgent_model)
        
        # Schedule strategy switches to test all models
        self.Schedule.On(
            self.DateRules.MonthStart("BTCUSD"), 
            self.TimeRules.At(9, 30),
            self.SwitchStrategy
        )
    
    def OnData(self, data):
        """Execute trades using current strategy"""
        if not data.ContainsKey(self.symbol):
            return
            
        price = data[self.symbol].Close
        
        # Simple momentum strategy for testing
        if not self.Portfolio.Invested:
            # Buy signal
            order_ticket = self.MarketOrder(self.symbol, 0.1)
            
            self.executions.append({
                'timestamp': self.Time,
                'strategy': self.current_strategy,
                'action': 'BUY',
                'price': price,
                'order_id': order_ticket.OrderId
            })
            
            self.Log(f"BUY order placed using {self.current_strategy} strategy @ ${price}")
            
        elif self.Time.day % 5 == 0:  # Sell every 5 days
            order_ticket = self.MarketOrder(self.symbol, -0.1)
            
            self.executions.append({
                'timestamp': self.Time,
                'strategy': self.current_strategy, 
                'action': 'SELL',
                'price': price,
                'order_id': order_ticket.OrderId
            })
            
            self.Log(f"SELL order placed using {self.current_strategy} strategy @ ${price}")
    
    def SwitchStrategy(self):
        """Switch between execution strategies to test all"""
        if self.current_strategy == "urgent":
            self.current_strategy = "normal"
            self.SetExecution(self.normal_model)
            self.Log("Switched to NORMAL (VWAP) execution model")
        elif self.current_strategy == "normal":
            self.current_strategy = "patient"
            self.SetExecution(self.patient_model)
            self.Log("Switched to PATIENT (Standard Deviation) execution model")
        else:
            self.current_strategy = "urgent"
            self.SetExecution(self.urgent_model)
            self.Log("Switched to URGENT (Immediate) execution model")
    
    def OnOrderEvent(self, orderEvent):
        """Track order execution quality"""
        if orderEvent.Status == OrderStatus.Filled:
            execution_info = {
                'order_id': orderEvent.OrderId,
                'fill_price': orderEvent.FillPrice,
                'fill_quantity': orderEvent.FillQuantity,
                'strategy': self.current_strategy,
                'timestamp': self.Time
            }
            
            self.Log(f"Order {orderEvent.OrderId} filled @ ${orderEvent.FillPrice} using {self.current_strategy} strategy")
    
    def OnEndOfAlgorithm(self):
        """Log final performance metrics"""
        self.Log(f"Backtest completed with {len(self.executions)} executions")
        self.Log(f"Final portfolio value: ${self.Portfolio.TotalPortfolioValue}")
        
        # Calculate strategy performance
        for strategy in ["urgent", "normal", "patient"]:
            strategy_executions = [e for e in self.executions if e['strategy'] == strategy]
            self.Log(f"{strategy.upper()} strategy: {len(strategy_executions)} executions")
