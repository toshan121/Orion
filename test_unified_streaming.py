#!/usr/bin/env python3
"""
Test the unified streaming system with messages from all Orion components
Shows how lean-monitor-2 integration captures the entire trading ecosystem
"""
import asyncio
import time
from orion_streaming_client import (
    create_risk_streaming_client,
    create_oms_streaming_client, 
    create_sor_streaming_client,
    create_lean_streaming_client,
    create_position_streaming_client,
    create_tca_streaming_client,
    create_broker_streaming_client,
    create_monitor_streaming_client
)

async def test_unified_streaming():
    """Test streaming from all Orion system components"""
    print("🚀 TESTING ORION UNIFIED STREAMING SYSTEM")
    print("📡 Simulating messages from all trading components")
    print("=" * 70)
    
    # Create clients for all system components
    components = {
        'Risk Manager': create_risk_streaming_client(),
        'Order Management': create_oms_streaming_client(),
        'Smart Router': create_sor_streaming_client(),
        'LEAN Engine': create_lean_streaming_client(),
        'Position Manager': create_position_streaming_client(),
        'TCA Analyzer': create_tca_streaming_client(),
        'Broker Gateway': create_broker_streaming_client(),
        'System Monitor': create_monitor_streaming_client()
    }
    
    # Connect all clients
    for name, client in components.items():
        success = client.connect()
        status = "✅ Connected" if success else "❌ Failed"
        print(f"{name}: {status}")
    
    print("\n📨 Sending test messages from each component:")
    print("-" * 50)
    
    # Simulate a complete order lifecycle with messages from each component
    order_id = "ord-unified-test-001"
    symbol = "DOGEUSD"
    
    # 1. OMS: Signal received
    components['Order Management'].send_oms_message(
        f"📋 Signal received for {symbol} BUY - processing order sizing",
        order_id=order_id,
        symbol=symbol,
        oms_type="SignalReceived",
        metadata={'signal_strength': 0.85, 'strategy': 'MomentumBreakout'}
    )
    
    # 2. Risk Manager: Pre-trade checks
    components['Risk Manager'].send_risk_message(
        f"🛡️ Pre-trade risk check PASSED for {order_id}",
        order_id=order_id,
        symbol=symbol,
        risk_type="PreTradeCheck",
        metadata={'daily_trades': 3, 'position_limit_check': 'PASSED', 'buying_power_check': 'PASSED'}
    )
    
    # 3. Smart Order Router: Algorithm selection  
    components['Smart Router'].send_sor_message(
        f"🎯 Selected VWAP algorithm for {order_id} based on urgency:normal",
        order_id=order_id,
        symbol=symbol,
        sor_type="AlgorithmSelection",
        metadata={'selected_algo': 'VWAP', 'urgency': 'normal', 'market_impact_estimate': 'LOW'}
    )
    
    # 4. LEAN Engine: Algorithm execution
    components['LEAN Engine'].send_lean_message(
        f"🧠 LEAN VWAP execution started for {order_id} - 262 shares @ $0.235520",
        order_id=order_id,
        symbol=symbol,
        lean_type="ExecutionStart",
        metadata={'algorithm': 'VWAP', 'target_price': 0.235520, 'quantity': 262}
    )
    
    # 5. Broker Gateway: Order submission
    components['Broker Gateway'].send_broker_message(
        f"🏦 Order {order_id} submitted to Alpaca - OrderID: alp_123456",
        order_id=order_id,
        symbol=symbol,
        broker_type="OrderSubmitted",
        metadata={'broker': 'Alpaca', 'broker_order_id': 'alp_123456', 'order_type': 'ALGO'}
    )
    
    await asyncio.sleep(2)  # Simulate execution time
    
    # 6. Broker Gateway: Fill confirmation
    components['Broker Gateway'].send_broker_message(
        f"🎯 Order {order_id} FILLED @ $0.235648 - slippage: 0.54bps",
        order_id=order_id,
        symbol=symbol,
        broker_type="OrderFilled",
        metadata={'fill_price': 0.235648, 'quantity': 262, 'slippage_bps': 0.54}
    )
    
    # 7. Position Manager: Portfolio update
    components['Position Manager'].send_position_message(
        f"📈 Position updated: {symbol} +262 shares, P&L: +$1.23",
        order_id=order_id,
        symbol=symbol,
        position_type="PositionUpdate",
        metadata={'position_change': +262, 'realized_pnl': 1.23, 'unrealized_pnl': 0.45}
    )
    
    # 8. TCA Analyzer: Execution quality analysis
    components['TCA Analyzer'].send_tca_message(
        f"📊 TCA analysis complete for {order_id}: EXCELLENT execution quality",
        order_id=order_id,
        symbol=symbol,
        tca_type="ExecutionAnalysis",
        metadata={'quality_score': 'EXCELLENT', 'vs_vwap_bps': -0.2, 'market_impact': 'MINIMAL'}
    )
    
    # 9. System Monitor: Health check
    components['System Monitor'].send_monitor_message(
        f"👁️ System health check: All components operational, latency < 50ms",
        monitor_type="HealthCheck",
        metadata={'avg_latency_ms': 35, 'active_orders': 1, 'system_load': 'LOW'}
    )
    
    print("\n✅ All test messages sent to unified streaming collector!")
    print("📊 Messages are being stored in MongoDB for lean-monitor-2 visualization")
    print("🎯 Each message includes channel, type, component, order_id, symbol, and metadata")
    
    # Disconnect all clients
    for client in components.values():
        client.disconnect()
    
    print("\n🎉 Unified streaming test complete!")
    print("💡 lean-monitor-2 can now visualize our entire trading system!")

if __name__ == "__main__":
    asyncio.run(test_unified_streaming())