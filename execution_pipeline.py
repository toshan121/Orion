#!/usr/bin/env python3
"""
EXECUTION PIPELINE
Integrates all components in the proper order:
Alpha -> OMS -> Risk Manager -> SOR -> Broker Gateway

This is the glue that connects our modular components
"""

import sys
import json
from datetime import datetime
from typing import Dict, Optional
from enum import Enum

sys.path.append('/Users/toshan/PycharmProjects/Orion')

# Import existing services
from services.risk_manager.enhanced_risk_manager import EnhancedRiskManager
from services.broker_gateway.ib_client import IBClient
from lifecycle_monitor import LifecycleMonitor
from execution_strategies import SessionAwareRouter, MarketSession
from smart_executor import SmartExecutor
from premarket_executor import PremarketExecutor


class ExecutionStatus(Enum):
    """Execution pipeline status"""
    PENDING = "PENDING"
    RISK_CHECKING = "RISK_CHECKING"
    RISK_REJECTED = "RISK_REJECTED"
    ROUTING = "ROUTING"
    EXECUTING = "EXECUTING"
    FILLED = "FILLED"
    PARTIAL = "PARTIAL"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class ExecutionPipeline:
    """
    Main execution pipeline that coordinates all components
    This is version 1 - focused on AVOIDING DISASTERS
    """
    
    def __init__(self, ib_client: IBClient):
        self.client = ib_client
        
        # Initialize components
        self.risk_manager = EnhancedRiskManager()
        self.session_router = SessionAwareRouter()
        self.lifecycle_monitor = LifecycleMonitor("execution_lifecycle.json")
        
        # Initialize executors
        self.smart_executor = SmartExecutor(ib_client)
        self.premarket_executor = PremarketExecutor(ib_client)
        
        print("✅ Execution Pipeline initialized")
        print("   Components:")
        print("   • Risk Manager (disaster prevention)")
        print("   • Session Router (strategy selection)")
        print("   • Lifecycle Monitor (crash recovery)")
        print("   • Smart Executor (pegged orders)")
        print("   • Premarket Executor (split orders)")
    
    def execute_signal(self, signal: Dict) -> Dict:
        """
        Main entry point - processes a trading signal through the pipeline
        
        Signal format (from Alpha):
        {
            'signal_id': 'sig-123',
            'symbol': 'AAPL',
            'side': 'BUY',
            'signal_strength': 0.85,
            'strategy_id': 'ML_Momentum_v2',
            'urgency': 'NORMAL'
        }
        """
        
        print(f"\n{'='*60}")
        print(f"📨 NEW SIGNAL: {signal.get('signal_id', 'unknown')}")
        print(f"{'='*60}")
        
        # Step 1: Create execution plan from signal
        execution_plan = self._create_execution_plan(signal)
        plan_id = execution_plan['plan_id']
        
        # Register with lifecycle monitor
        self.lifecycle_monitor.register_plan(plan_id, execution_plan)
        
        # Step 2: RISK CHECK - Prevent disasters!
        print(f"\n🛡️ STEP 1: RISK VALIDATION")
        risk_result = self._check_risk(execution_plan)
        
        if not risk_result['approved']:
            print(f"   ❌ REJECTED: {risk_result['reason']}")
            return {
                'plan_id': plan_id,
                'status': ExecutionStatus.RISK_REJECTED.value,
                'reason': risk_result['reason']
            }
        
        print(f"   ✅ APPROVED")
        
        # Step 3: SESSION CHECK & ROUTING
        print(f"\n🗺️ STEP 2: SESSION ROUTING")
        session = self.session_router.get_current_session()
        print(f"   Session: {session.value}")
        
        if session == MarketSession.CLOSED:
            print(f"   ❌ Market closed - cannot execute")
            return {
                'plan_id': plan_id,
                'status': ExecutionStatus.FAILED.value,
                'reason': 'MARKET_CLOSED'
            }
        
        # Step 4: EXECUTE based on session and strategy
        print(f"\n🚀 STEP 3: EXECUTION")
        
        try:
            # Choose executor based on session and characteristics
            if session in [MarketSession.PREMARKET, MarketSession.AFTERHOURS]:
                # Extended hours - use appropriate executor
                if execution_plan['quantity'] > 100:
                    # Large order - use splitting
                    print(f"   Strategy: SPLIT ORDER (extended hours)")
                    result = self._execute_with_splits(execution_plan)
                else:
                    # Small order - use smart executor
                    print(f"   Strategy: SMART PEGGED (extended hours)")
                    result = self._execute_smart(execution_plan)
            else:
                # Regular hours - more options available
                print(f"   Strategy: REGULAR HOURS EXECUTION")
                result = self._execute_regular(execution_plan)
            
            # Step 5: UPDATE LIFECYCLE
            if result.get('filled', 0) > 0:
                if result['filled'] >= execution_plan['quantity']:
                    status = ExecutionStatus.FILLED
                else:
                    status = ExecutionStatus.PARTIAL
            else:
                status = ExecutionStatus.FAILED
            
            print(f"\n📊 RESULT: {status.value}")
            print(f"   Filled: {result.get('filled', 0)}/{execution_plan['quantity']}")
            if result.get('avg_price', 0) > 0:
                print(f"   Avg Price: ${result['avg_price']:.2f}")
            
            final_result = {
                'plan_id': plan_id,
                'status': status.value,
                'filled': result.get('filled', 0),
                'avg_price': result.get('avg_price', 0),
                'execution_time': result.get('execution_time', 0)
            }
            
            # Complete the plan and print MongoDB document
            self.lifecycle_monitor.complete_plan(plan_id, final_result)
            
            return final_result
            
        except Exception as e:
            print(f"   ❌ Execution error: {e}")
            return {
                'plan_id': plan_id,
                'status': ExecutionStatus.FAILED.value,
                'error': str(e)
            }
    
    def _create_execution_plan(self, signal: Dict) -> Dict:
        """Convert signal to execution plan with position sizing"""
        
        # Simple position sizing for v1
        # TODO: Replace with proper position sizing from OMS
        signal_strength = signal.get('signal_strength', 0.5)
        
        if signal_strength > 0.8:
            quantity = 100
        elif signal_strength > 0.6:
            quantity = 50
        else:
            quantity = 10
        
        # Get reasonable price range
        # TODO: Get from market data service
        default_price = 100.0
        price_range = [default_price * 0.98, default_price * 1.02]
        
        return {
            'plan_id': f"plan-{datetime.now().timestamp()}",
            'signal_id': signal.get('signal_id'),
            'symbol': signal['symbol'],
            'side': signal['side'],
            'quantity': quantity,
            'price_range': price_range,
            'urgency': signal.get('urgency', 'NORMAL'),
            'strategy_id': signal.get('strategy_id'),
            'max_duration': 300  # 5 minutes default
        }
    
    def _check_risk(self, plan: Dict) -> Dict:
        """Run risk checks - PREVENT DISASTERS"""
        
        # Basic risk checks for v1
        checks = []
        
        # Check 1: Position size limit
        if plan['quantity'] > 1000:
            return {'approved': False, 'reason': 'POSITION_TOO_LARGE'}
        
        # Check 2: Symbol validation
        blocked_symbols = ['UVXY', 'TVIX', 'VXX']  # Dangerous volatility products
        if plan['symbol'] in blocked_symbols:
            return {'approved': False, 'reason': 'BLOCKED_SYMBOL'}
        
        # Check 3: Daily loss limit
        # TODO: Check against position manager for daily P&L
        
        # Check 4: Concentration limit
        # TODO: Check current positions for concentration
        
        # All checks passed
        return {'approved': True, 'checks_passed': checks}
    
    def _execute_smart(self, plan: Dict) -> Dict:
        """Execute using smart executor (pegged orders)"""
        
        return self.smart_executor.buy_smart(
            symbol=plan['symbol'],
            quantity=plan['quantity'],
            urgency=plan['urgency'],
            max_seconds=plan.get('max_duration', 60)
        ) if plan['side'] == 'BUY' else self.smart_executor.sell_smart(
            symbol=plan['symbol'],
            quantity=plan['quantity'],
            urgency=plan['urgency'],
            max_seconds=plan.get('max_duration', 60)
        )
    
    def _execute_with_splits(self, plan: Dict) -> Dict:
        """Execute using split orders"""
        
        # Add split strategy to plan
        plan['split_strategy'] = 'DYNAMIC'
        plan['allow_partial'] = True
        
        return self.premarket_executor.execute_extended_hours(plan)
    
    def _execute_regular(self, plan: Dict) -> Dict:
        """Execute during regular hours"""
        
        # For now, use smart executor
        # TODO: Add adaptive algo support
        return self._execute_smart(plan)
    
    def emergency_stop(self) -> Dict:
        """
        KILL SWITCH - Cancel all active orders
        This is the emergency brake!
        """
        
        print(f"\n{'='*60}")
        print("🚨 EMERGENCY STOP ACTIVATED!")
        print(f"{'='*60}")
        
        # Get all active orders from lifecycle monitor
        orphans = self.lifecycle_monitor.check_orphans(self.client)
        
        # Cancel everything
        if orphans:
            cleanup = self.lifecycle_monitor.cleanup_orphans(self.client, orphans)
            print(f"   Cancelled {len(cleanup['cancelled'])} orders")
        
        # Also use premarket executor's kill switch
        if hasattr(self.premarket_executor, 'kill_all_hanging_orders'):
            self.premarket_executor.kill_all_hanging_orders()
        
        return {
            'status': 'EMERGENCY_STOP_COMPLETE',
            'orders_cancelled': len(orphans)
        }


def test_pipeline():
    """Test the execution pipeline"""
    
    print("\n" + "="*60)
    print("🧪 TESTING EXECUTION PIPELINE")
    print("="*60)
    
    # Connect to IB
    print("\n🔌 Connecting to IB Gateway...")
    client = IBClient()
    
    try:
        client.connect_and_run("127.0.0.1", 4001, 1)
    except:
        print("❌ Connection failed")
        return
    
    if not client.connected:
        print("❌ Not connected")
        return
    
    print(f"✅ Connected")
    
    # Initialize pipeline
    pipeline = ExecutionPipeline(client)
    
    # Test signal
    test_signal = {
        'signal_id': 'test-001',
        'symbol': 'SPY',
        'side': 'BUY',
        'signal_strength': 0.75,
        'strategy_id': 'TEST_STRATEGY',
        'urgency': 'NORMAL'
    }
    
    print(f"\n📋 Test Signal:")
    print(f"   Symbol: {test_signal['symbol']}")
    print(f"   Side: {test_signal['side']}")
    print(f"   Strength: {test_signal['signal_strength']}")
    
    # Execute through pipeline
    result = pipeline.execute_signal(test_signal)
    
    print(f"\n📊 Pipeline Result:")
    print(f"   Status: {result['status']}")
    print(f"   Plan ID: {result.get('plan_id')}")
    
    # Test emergency stop
    print(f"\n🧪 Testing Emergency Stop...")
    stop_result = pipeline.emergency_stop()
    print(f"   Result: {stop_result}")
    
    # Disconnect
    client.disconnect_client()
    print("\n✅ Test complete!")


if __name__ == "__main__":
    test_pipeline()