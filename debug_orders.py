#!/usr/bin/env python3
"""
DEBUG ORDERS - Find out why orders are getting ERROR status
"""

import subprocess
import time
import requests
import json
import sys

def start_server():
    """Start the trading server"""
    print("Starting server...")
    # Kill any existing server
    subprocess.run(["pkill", "-f", "complete_trading_server.py"], stderr=subprocess.DEVNULL)
    time.sleep(2)
    
    # Start server in background
    server_process = subprocess.Popen(
        ["python3", "complete_trading_server.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    # Wait for server to be ready
    for i in range(30):
        try:
            response = requests.get("http://localhost:8000/api/status", timeout=1)
            if response.status_code == 200:
                print("Server ready!")
                return server_process
        except:
            pass
        time.sleep(1)
    
    print("Server failed to start")
    return None

def test_order(symbol, side, urgency):
    """Test a single order and return detailed results"""
    
    print(f"\n{'='*60}")
    print(f"Testing: {symbol} {side} {urgency}")
    print('='*60)
    
    # Send signal
    signal_data = {
        'symbol': symbol,
        'side': side,
        'signal_strength': 0.8,
        'urgency': urgency,
        'strategy_id': 'debug_test',
        'reason': 'Debug testing'
    }
    
    response = requests.post("http://localhost:8000/api/signal", json=signal_data)
    
    print(f"Response Code: {response.status_code}")
    result = response.json()
    print(f"Result: {json.dumps(result, indent=2)}")
    
    # Wait a bit for processing
    time.sleep(2)
    
    # Get order status if we have an order_id
    if 'order_id' in result:
        order_id = result['order_id']
        status_response = requests.get(f"http://localhost:8000/api/order/{order_id}")
        if status_response.status_code == 200:
            status = status_response.json()
            print(f"\nOrder Status: {json.dumps(status, indent=2)}")
    
    return result

def main():
    """Run debug tests"""
    
    print("\n" + "="*60)
    print("ORDER DEBUG TEST")
    print("="*60)
    
    # Start server
    server = start_server()
    if not server:
        print("Failed to start server")
        return 1
    
    try:
        # Test different combinations
        test_cases = [
            # Stocks - should work fine
            ("SPY", "BUY", "urgent"),
            ("AAPL", "SELL", "normal"),
            
            # Crypto - will hit the x1000 scaling
            ("ETHUSD", "BUY", "urgent"),
            ("BTCUSD", "SELL", "patient"),
        ]
        
        results = []
        for symbol, side, urgency in test_cases:
            result = test_order(symbol, side, urgency)
            results.append({
                'test': f"{symbol} {side} {urgency}",
                'status': result.get('status', 'UNKNOWN'),
                'error': result.get('error', None)
            })
            time.sleep(1)
        
        # Summary
        print("\n" + "="*60)
        print("SUMMARY")
        print("="*60)
        
        for r in results:
            status_icon = "✅" if r['status'] == "WORKING" else "❌"
            print(f"{status_icon} {r['test']}: {r['status']}")
            if r['error']:
                print(f"   Error: {r['error']}")
        
        # Check server logs
        print("\n" + "="*60)
        print("SERVER LOGS (last 20 lines of stderr)")
        print("="*60)
        
        # Get server stderr
        server.terminate()
        _, stderr = server.communicate(timeout=5)
        
        # Print last 20 lines of stderr
        lines = stderr.strip().split('\n')
        for line in lines[-20:]:
            if 'ERROR' in line or 'WARNING' in line or 'Failed' in line:
                print(f"⚠️  {line}")
            elif 'INFO' in line and ('routing' in line or 'order' in line.lower()):
                print(f"📝 {line}")
        
    finally:
        # Stop server
        server.terminate()
        subprocess.run(["pkill", "-f", "complete_trading_server.py"], stderr=subprocess.DEVNULL)
        print("\nServer stopped")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())