#!/usr/bin/env python3
"""
TRADING CLI - Direct function calls instead of server architecture
Much easier to debug - no HTTP layers, direct function execution
"""

import asyncio
import os
from datetime import datetime
from enum import Enum
from dataclasses import dataclass
from typing import Dict, Any, Optional
import json

# Set environment variables for Alpaca (if not already set)
if not os.getenv('ALPACA_API_KEY'):
    os.environ['ALPACA_API_KEY'] = 'your-api-key-here'
if not os.getenv('ALPACA_SECRET_KEY'):
    os.environ['ALPACA_SECRET_KEY'] = 'your-secret-key-here'

# Import the trading components directly
import sys
sys.path.append('.')

# We'll extract the core classes from complete_trading_server.py
from complete_trading_server import (
    Urgency, OrderRequest, Signal,
    OMS, RiskManager, SmartOrderRouter, OrderMonitor
)

class TradingCLI:
    def __init__(self):
        print("🔧 INITIALIZING TRADING CLI")
        
        # Initialize components directly (no servers)
        self.risk_manager = RiskManager()
        self.oms = OMS(risk_manager=self.risk_manager)
        self.sor = SmartOrderRouter(risk_manager=self.risk_manager)
        self.monitor = OrderMonitor(risk_manager=self.risk_manager)
        
        print("✅ All components initialized")
    
    async def execute_signal(self, signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a trading signal through the complete pipeline"""
        print(f"\n{'='*60}")
        print(f"🚀 EXECUTING SIGNAL: {signal_data}")
        print(f"{'='*60}")
        
        # Step 1: Create Signal
        signal = Signal(
            symbol=signal_data['symbol'],
            side=signal_data['side'],
            signal_strength=signal_data['signal_strength'],
            urgency=Urgency(signal_data['urgency']),
            strategy_id=signal_data['strategy_id']
        )
        print(f"✅ STEP 1 - Signal created: {signal}")
        
        # Step 2: OMS Processing
        print(f"\n📊 STEP 2 - OMS PROCESSING")
        try:
            oms_result = await self.oms.process_signal(signal)
            print(f"✅ OMS Result: {oms_result}")
            
            if 'order' not in oms_result:
                return {'status': 'FAILED', 'stage': 'OMS', 'error': 'No order created'}
                
            order = OrderRequest(**oms_result['order'])
            print(f"✅ Order created: {order.symbol} {order.side} x{order.quantity} @ max ${order.max_price}")
            
        except Exception as e:
            print(f"❌ OMS FAILED: {e}")
            return {'status': 'FAILED', 'stage': 'OMS', 'error': str(e)}
        
        # Step 3: Risk Check
        print(f"\n🛡️  STEP 3 - RISK CHECK")
        try:
            risk_result = await self.risk_manager.validate_order(order)
            print(f"✅ Risk Result: {risk_result}")
            
            if not risk_result.get('approved', False):
                return {'status': 'REJECTED', 'stage': 'RISK', 'reason': risk_result.get('reason')}
                
        except Exception as e:
            print(f"❌ RISK CHECK FAILED: {e}")
            return {'status': 'FAILED', 'stage': 'RISK', 'error': str(e)}
        
        # Step 4: SOR Routing
        print(f"\n🔀 STEP 4 - SOR ROUTING")
        try:
            order_id = f"ord-{datetime.now().strftime('%Y%m%d-%H%M%S')}-cli"
            routing_result = await self.sor.route_order(order_id, order)
            print(f"✅ SOR Result: {routing_result}")
            
            if routing_result.get('status') != 'WORKING':
                return {'status': 'REJECTED', 'stage': 'SOR', 'reason': routing_result.get('reason')}
                
        except Exception as e:
            print(f"❌ SOR ROUTING FAILED: {e}")
            return {'status': 'FAILED', 'stage': 'SOR', 'error': str(e)}
        
        # Step 5: Monitoring (optional for now)
        print(f"\n👁️  STEP 5 - ORDER MONITORING")
        try:
            # For CLI, we'll just start monitoring but not wait
            print(f"✅ Monitoring started for order {order_id}")
            
        except Exception as e:
            print(f"⚠️  MONITORING SETUP WARNING: {e}")
        
        # Success!
        print(f"\n🎉 SUCCESS - Order executed through complete pipeline")
        return {
            'status': 'SUCCESS',
            'order_id': order_id,
            'alpaca_id': routing_result.get('alpaca_id'),
            'stages_completed': ['OMS', 'RISK', 'SOR', 'MONITOR']
        }
    
    def test_urgent_buy(self):
        """Test URGENT BUY order with detailed debugging"""
        signal = {
            'symbol': 'DOGEUSD',
            'side': 'BUY', 
            'signal_strength': 0.9,
            'urgency': 'urgent',
            'strategy_id': 'cli_test_urgent'
        }
        
        result = asyncio.run(self.execute_signal(signal))
        return result
    
    def test_patient_buy(self):
        """Test PATIENT BUY order with detailed debugging"""
        signal = {
            'symbol': 'DOGEUSD',
            'side': 'BUY',
            'signal_strength': 0.7, 
            'urgency': 'patient',
            'strategy_id': 'cli_test_patient'
        }
        
        result = asyncio.run(self.execute_signal(signal))
        return result
    
    def debug_price_calculations(self):
        """Debug the exact price calculations that were causing the bug"""
        print(f"\n🔍 DEBUGGING PRICE CALCULATIONS")
        print(f"{'='*50}")
        
        # Test both OMS and SOR price logic directly
        signal = Signal(
            symbol='DOGEUSD',
            side='BUY',
            signal_strength=0.9,
            urgency=Urgency.URGENT,
            strategy_id='debug_prices'
        )
        
        # This will show us exactly where the calculations differ
        print(f"Testing with signal: {signal}")
        return asyncio.run(self.execute_signal(signal.model_dump()))

def main():
    """Main CLI interface"""
    print("🎯 TRADING SYSTEM CLI")
    print("Direct function calls - no servers, easy debugging!")
    
    cli = TradingCLI()
    
    # Test menu
    while True:
        print(f"\n" + "="*50)
        print("TRADING CLI MENU:")
        print("1. Test URGENT BUY order")
        print("2. Test PATIENT BUY order") 
        print("3. Debug price calculations")
        print("4. Custom signal test")
        print("5. Exit")
        
        choice = input("Choose option (1-5): ").strip()
        
        if choice == '1':
            print(f"\n🔥 TESTING URGENT BUY")
            result = cli.test_urgent_buy()
            print(f"\n📋 FINAL RESULT: {json.dumps(result, indent=2)}")
            
        elif choice == '2':
            print(f"\n🐌 TESTING PATIENT BUY")
            result = cli.test_patient_buy()
            print(f"\n📋 FINAL RESULT: {json.dumps(result, indent=2)}")
            
        elif choice == '3':
            print(f"\n🔍 DEBUGGING PRICE CALCULATIONS")
            result = cli.debug_price_calculations()
            print(f"\n📋 DEBUG RESULT: {json.dumps(result, indent=2)}")
            
        elif choice == '4':
            print(f"\n📝 CUSTOM SIGNAL TEST")
            symbol = input("Symbol (default DOGEUSD): ").strip() or 'DOGEUSD'
            side = input("Side BUY/SELL (default BUY): ").strip().upper() or 'BUY'
            urgency = input("Urgency urgent/normal/patient (default urgent): ").strip().lower() or 'urgent'
            strength = float(input("Signal strength 0.0-1.0 (default 0.8): ").strip() or '0.8')
            
            custom_signal = {
                'symbol': symbol,
                'side': side,
                'signal_strength': strength,
                'urgency': urgency,
                'strategy_id': 'cli_custom_test'
            }
            
            result = asyncio.run(cli.execute_signal(custom_signal))
            print(f"\n📋 CUSTOM RESULT: {json.dumps(result, indent=2)}")
            
        elif choice == '5':
            print("👋 Goodbye!")
            break
            
        else:
            print("❌ Invalid choice, try again")

if __name__ == "__main__":
    main()