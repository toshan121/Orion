#!/usr/bin/env python3
"""
Test the trade lifecycle metrics printing functionality
"""

import asyncio
import aiohttp
import requests
from datetime import datetime, timezone

async def test_trade_cycle_metrics_printing():
    """Test the comprehensive trade lifecycle metrics printing"""
    
    # Use the most recent order ID
    order_id = "ord-20250824-224810-3"
    
    print(f"\n" + "=" * 80)
    print(f"📊 TESTING TRADE LIFECYCLE METRICS - {order_id}")
    print(f"   Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)
    
    try:
        # Get current Prometheus metrics snapshot
        response = requests.get('http://localhost:8000/metrics', timeout=5)
        if response.status_code == 200:
            metrics_lines = response.text.split('\n')
            
            print(f"\n📊 PROMETHEUS METRICS SNAPSHOT:")
            
            # Filter for key trading metrics
            trading_metrics = [
                'orion_orders_total',
                'orion_order_latency_seconds', 
                'orion_fill_rate_percentage',
                'orion_slippage_basis_points',
                'orion_implementation_shortfall_bps',
                'orion_api_requests_total',
                'orion_component_health',
                'orion_memory_usage_bytes'
            ]
            
            for metric_name in trading_metrics:
                matching_lines = [line for line in metrics_lines if line.startswith(metric_name)]
                if matching_lines:
                    print(f"\n   {metric_name}:")
                    for line in matching_lines[-5:]:  # Show last 5 entries
                        if line.strip() and not line.startswith('#'):
                            print(f"      {line}")
            
            # System health snapshot
            print(f"\n🏥 SYSTEM HEALTH:")
            health_metrics = [line for line in metrics_lines if 'orion_component_health' in line and not line.startswith('#')]
            for line in health_metrics[-10:]:  # Last 10 health metrics
                if line.strip():
                    print(f"      {line}")
            
            # Memory usage
            print(f"\n💾 MEMORY USAGE:")
            memory_metrics = [line for line in metrics_lines if 'orion_memory_usage_bytes' in line and not line.startswith('#')]
            for line in memory_metrics[-5:]:  # Last 5 memory metrics
                if line.strip():
                    print(f"      {line}")
                    
        else:
            print(f"❌ Failed to fetch metrics: HTTP {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error fetching Prometheus metrics: {e}")
    
    print(f"\n" + "=" * 80)
    print(f"📊 END TRADE LIFECYCLE METRICS TEST - {order_id}")
    print("=" * 80 + "\n")

if __name__ == "__main__":
    asyncio.run(test_trade_cycle_metrics_printing())