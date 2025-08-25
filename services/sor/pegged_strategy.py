#!/usr/bin/env python3
"""
PEGGED ORDER STRATEGY
Critical for market making - pegs orders to NBBO/midpoint
Follows the market dynamically
"""

from typing import Dict, Optional
from datetime import datetime
from services.sor.ib_algo_strategies import AlgoStrategy
import time


class PeggedStrategy(AlgoStrategy):
    """
    Pegged order that follows the market
    Essential for market making and liquidity provision
    """
    
    def __init__(self, peg_type: str = "MID", offset: float = 0.0):
        """
        Initialize pegged strategy
        
        Args:
            peg_type: "MID", "BID", "ASK", "PRIMARY"
            offset: Offset from peg point (can be negative)
        """
        super().__init__(name=f"PEGGED_{peg_type}")
        self.peg_type = peg_type
        self.offset = offset
        self.order_id = None
        self.last_peg_price = None
        
    def execute(self, client, symbol: str, side: str, quantity: int, 
                market_context: Dict) -> Dict:
        """
        Execute pegged order that follows the market
        """
        try:
            # Calculate peg price based on market
            bid = market_context.get('bid', 0)
            ask = market_context.get('ask', 0)
            
            if bid <= 0 or ask <= 0:
                return {
                    "success": False,
                    "error": "Invalid market data for pegging"
                }
            
            # Calculate peg price
            if self.peg_type == "MID":
                peg_price = (bid + ask) / 2
            elif self.peg_type == "BID":
                peg_price = bid
            elif self.peg_type == "ASK":
                peg_price = ask
            elif self.peg_type == "PRIMARY":
                # Primary = aggressive side
                peg_price = ask if side == "BUY" else bid
            else:
                peg_price = (bid + ask) / 2
            
            # Apply offset
            peg_price += self.offset
            
            # For BUY orders, peg should not exceed ask (unless offset)
            # For SELL orders, peg should not go below bid (unless offset)
            if side == "BUY" and self.offset == 0:
                peg_price = min(peg_price, ask - 0.01)
            elif side == "SELL" and self.offset == 0:
                peg_price = max(peg_price, bid + 0.01)
            
            self.last_peg_price = peg_price
            
            # Create IB pegged order
            from ibapi.order import Order
            order = Order()
            order.action = side
            order.orderType = "PEG MID"  # IB native pegged order
            order.totalQuantity = quantity
            order.auxPrice = self.offset  # Offset from midpoint
            order.transmit = True
            
            # Create contract
            from ibapi.contract import Contract
            contract = Contract()
            contract.symbol = symbol
            contract.secType = "STK"
            contract.exchange = "SMART"
            contract.currency = "USD"
            
            # Place order
            self.order_id = client.place_order(contract, order)
            
            print(f"📍 PEGGED ORDER: {side} {quantity} {symbol}")
            print(f"   Peg Type: {self.peg_type}")
            print(f"   Current Peg: ${peg_price:.2f}")
            print(f"   Offset: ${self.offset:+.2f}")
            print(f"   Order ID: {self.order_id}")
            
            return {
                "success": True,
                "order_id": self.order_id,
                "strategy": "PEGGED",
                "peg_type": self.peg_type,
                "initial_peg": peg_price,
                "offset": self.offset
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Pegged order failed: {str(e)}"
            }
    
    def monitor_peg_adjustment(self, client, market_context: Dict) -> Dict:
        """
        Monitor if peg needs adjustment (IB handles this automatically)
        """
        if not self.order_id:
            return {"status": "No order to monitor"}
        
        # Calculate new peg price
        bid = market_context.get('bid', 0)
        ask = market_context.get('ask', 0)
        
        if self.peg_type == "MID":
            new_peg = (bid + ask) / 2 + self.offset
        elif self.peg_type == "BID":
            new_peg = bid + self.offset
        elif self.peg_type == "ASK":
            new_peg = ask + self.offset
        else:
            new_peg = (bid + ask) / 2 + self.offset
        
        # Check if peg moved significantly
        if self.last_peg_price:
            move = abs(new_peg - self.last_peg_price)
            move_bps = (move / self.last_peg_price) * 10000
            
            if move_bps > 1:  # Moved more than 1 bp
                print(f"📍 Peg adjusted: ${self.last_peg_price:.2f} → ${new_peg:.2f}")
                self.last_peg_price = new_peg
        
        return {
            "status": "monitoring",
            "current_peg": new_peg,
            "bid": bid,
            "ask": ask
        }


class IcebergStrategy(AlgoStrategy):
    """
    Iceberg order - only shows small portion of total size
    Essential for large institutional orders
    """
    
    def __init__(self, display_size: int = 100):
        """
        Args:
            display_size: Visible quantity (rest hidden)
        """
        super().__init__(name="ICEBERG")
        self.display_size = display_size
        self.total_filled = 0
        self.current_slice_id = None
        
    def execute(self, client, symbol: str, side: str, quantity: int,
                market_context: Dict) -> Dict:
        """
        Execute iceberg order showing only display_size
        """
        try:
            # Create IB Reserve order (Iceberg)
            from ibapi.order import Order
            order = Order()
            order.action = side
            order.orderType = "LMT"
            order.totalQuantity = quantity
            order.displaySize = self.display_size  # IB Reserve order
            
            # Set limit price at midpoint
            bid = market_context.get('bid', 100)
            ask = market_context.get('ask', 100)
            order.lmtPrice = round((bid + ask) / 2, 2)
            
            order.transmit = True
            
            # Create contract
            from ibapi.contract import Contract
            contract = Contract()
            contract.symbol = symbol
            contract.secType = "STK"
            contract.exchange = "SMART"
            contract.currency = "USD"
            
            # Place order
            order_id = client.place_order(contract, order)
            
            print(f"🧊 ICEBERG ORDER: {side} {quantity} {symbol}")
            print(f"   Display Size: {self.display_size}")
            print(f"   Hidden Size: {quantity - self.display_size}")
            print(f"   Limit Price: ${order.lmtPrice:.2f}")
            
            return {
                "success": True,
                "order_id": order_id,
                "strategy": "ICEBERG",
                "total_quantity": quantity,
                "display_size": self.display_size,
                "hidden_size": quantity - self.display_size
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Iceberg order failed: {str(e)}"
            }


class ArrivalPriceStrategy(AlgoStrategy):
    """
    Arrival Price algo - minimizes slippage from decision time
    Benchmark: price when order was decided
    """
    
    def __init__(self, urgency: str = "Normal"):
        super().__init__(name="ARRIVAL_PRICE")
        self.urgency = urgency
        self.arrival_price = None
        self.start_time = None
        
    def execute(self, client, symbol: str, side: str, quantity: int,
                market_context: Dict) -> Dict:
        """
        Execute to minimize slippage from arrival price
        """
        try:
            # Capture arrival price (decision price)
            bid = market_context.get('bid', 100)
            ask = market_context.get('ask', 100)
            self.arrival_price = (bid + ask) / 2
            self.start_time = datetime.now()
            
            # Use IB Arrival Price algo
            from ibapi.order import Order
            order = Order()
            order.action = side
            order.orderType = "LMT"
            order.totalQuantity = quantity
            order.lmtPrice = ask * 1.01 if side == "BUY" else bid * 0.99
            
            # IB Arrival Price algo parameters
            order.algoStrategy = "ArrivalPx"
            order.algoParams = []
            order.algoParams.append(("maxPctVol", "0.1"))  # Max 10% of volume
            order.algoParams.append(("riskAversion", self.urgency))
            order.algoParams.append(("startTime", ""))
            order.algoParams.append(("endTime", ""))
            order.algoParams.append(("allowPastEndTime", "1"))
            
            # Create contract
            from ibapi.contract import Contract
            contract = Contract()
            contract.symbol = symbol
            contract.secType = "STK"
            contract.exchange = "SMART"
            contract.currency = "USD"
            
            # Place order
            order_id = client.place_order(contract, order)
            
            print(f"🎯 ARRIVAL PRICE ORDER: {side} {quantity} {symbol}")
            print(f"   Arrival Price: ${self.arrival_price:.2f}")
            print(f"   Urgency: {self.urgency}")
            
            return {
                "success": True,
                "order_id": order_id,
                "strategy": "ARRIVAL_PRICE",
                "arrival_price": self.arrival_price,
                "urgency": self.urgency
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Arrival price order failed: {str(e)}"
            }
    
    def calculate_slippage(self, fill_price: float) -> float:
        """Calculate slippage from arrival price"""
        if not self.arrival_price:
            return 0
        
        slippage_bps = ((fill_price / self.arrival_price) - 1) * 10000
        return slippage_bps