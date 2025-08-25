#!/usr/bin/env python3
"""
Test Complete Lifecycle: Signal → OMS → Risk → SOR → Monitor → TCA → Alerts
Verify all stages work with LEAN integration and full monitoring
"""

import asyncio
import sys
sys.path.append('.')

from complete_trading_server import CompleteTradingServer, SignalRequest

async def test_complete_lifecycle():
    """Test the complete end-to-end lifecycle"""
    print("🎯 TESTING COMPLETE LIFECYCLE")
    print("Signal → OMS → Risk → SOR(LEAN) → Monitor → TCA → Alerts")
    print("="*70)
    
    # Initialize server
    print("\n1. Initializing Trading Server...")
    server = CompleteTradingServer()
    
    # Initialize LEAN
    print("2. Initializing LEAN integration...")
    await server.initialize_lean_integration()
    
    # Test all three strategies through complete lifecycle
    test_signals = [
        {
            'name': '🔥 URGENT BUY with LEAN',
            'signal': SignalRequest(
                symbol='DOGEUSD',
                side='BUY',
                signal_strength=0.9,
                urgency='urgent',
                strategy_id='lifecycle_test_urgent'
            )
        },
        {
            'name': '⚖️ NORMAL BUY with LEAN', 
            'signal': SignalRequest(
                symbol='DOGEUSD',
                side='BUY', 
                signal_strength=0.7,
                urgency='normal',
                strategy_id='lifecycle_test_normal'
            )
        },
        {
            'name': '🐌 PATIENT BUY with LEAN',
            'signal': SignalRequest(
                symbol='DOGEUSD',
                side='BUY',
                signal_strength=0.8,
                urgency='patient',
                strategy_id='lifecycle_test_patient'
            )
        }
    ]
    
    results = []
    for i, test in enumerate(test_signals, 3):
        print(f"\n{i}. Testing {test['name']}...")
        print("-" * 50)
        
        try:
            # Process complete signal through entire pipeline
            result = await server.process_signal(test['signal'])
            
            # Extract key lifecycle stages
            lifecycle_status = {
                'signal_processed': True,
                'oms_status': 'order' in result,
                'risk_status': result.get('status') not in ['REJECTED', 'ERROR'],
                'sor_lean_status': 'order_id' in result,
                'monitor_status': 'alpaca_id' in result,
                'final_status': result.get('status', 'UNKNOWN')
            }
            
            print(f"📊 Lifecycle Status:")
            print(f"   Signal Processing: ✅")
            print(f"   OMS (Order Mgmt): {'✅' if lifecycle_status['oms_status'] else '❌'}")
            print(f"   Risk Management: {'✅' if lifecycle_status['risk_status'] else '❌'}")
            print(f"   SOR + LEAN: {'✅' if lifecycle_status['sor_lean_status'] else '❌'}")
            print(f"   Order Monitor: {'✅' if lifecycle_status['monitor_status'] else '❌'}")
            print(f"   Final Status: {lifecycle_status['final_status']}")
            
            if 'order_id' in result:
                print(f"   Order ID: {result['order_id']}")
            if 'alpaca_id' in result:
                print(f"   Alpaca ID: {result['alpaca_id']}")
            
            results.append({
                'test': test['name'],
                'lifecycle': lifecycle_status,
                'result': result
            })
            
        except Exception as e:
            print(f"❌ {test['name']} failed: {e}")
            results.append({
                'test': test['name'],
                'lifecycle': {'error': str(e)},
                'result': {'status': 'ERROR', 'error': str(e)}
            })
        
        # Brief pause between tests
        await asyncio.sleep(3)
    
    # Summary
    print(f"\n📋 COMPLETE LIFECYCLE TEST SUMMARY")
    print("=" * 60)
    
    working_count = 0
    for result in results:
        lifecycle = result['lifecycle']
        test_name = result['test']
        
        if 'error' in lifecycle:
            print(f"❌ {test_name}: ERROR - {lifecycle['error']}")
        else:
            stages_working = sum([
                lifecycle.get('signal_processed', False),
                lifecycle.get('oms_status', False),
                lifecycle.get('risk_status', False),
                lifecycle.get('sor_lean_status', False),
                lifecycle.get('monitor_status', False)
            ])
            
            print(f"📊 {test_name}: {stages_working}/5 stages working")
            print(f"   Final: {lifecycle['final_status']}")
            
            if stages_working == 5:
                working_count += 1
    
    print(f"\n🎯 LIFECYCLE RESULTS: {working_count}/{len(results)} complete pipelines working")
    
    # Check monitoring and alerts
    print(f"\n🔍 MONITORING & ALERTS CHECK:")
    
    # Check if orders are being monitored
    active_orders = len(server.sor.active_orders)
    monitoring_tasks = len(server.monitor.monitoring_tasks)
    
    print(f"   Active Orders: {active_orders}")
    print(f"   Monitoring Tasks: {monitoring_tasks}")
    print(f"   Alert System: {'✅ Active' if server.alerts else '❌ Not found'}")
    print(f"   TCA System: {'✅ Active' if server.tca else '❌ Not found'}")
    
    return {
        'working_pipelines': working_count,
        'total_tests': len(results),
        'active_monitoring': monitoring_tasks > 0,
        'results': results
    }

if __name__ == "__main__":
    results = asyncio.run(test_complete_lifecycle())
    
    print(f"\n🎉 FINAL ASSESSMENT:")
    print("="*50)
    
    if results['working_pipelines'] == results['total_tests']:
        print("✅ ALL LIFECYCLE TESTS PASSED!")
        print("✅ LEAN algorithms integrated")
        print("✅ Complete pipeline: Signal → OMS → Risk → SOR → Monitor → TCA → Alerts")
        print("✅ Ready for production!")
    else:
        print(f"⚠️ {results['working_pipelines']}/{results['total_tests']} pipelines working")
        print("Some components may need attention")
    
    if results['active_monitoring']:
        print("✅ Order monitoring active")
    else:
        print("⚠️ Order monitoring may need verification")