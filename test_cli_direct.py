#!/usr/bin/env python3
"""
Test the CLI functions directly without interactive menu
"""
import asyncio
import sys
sys.path.append('.')

# Import the TradingCLI directly
from complete_trading_server import TradingCLI

async def test_cli_functions():
    """Test CLI functions directly"""
    print("🧪 TESTING CLI FUNCTIONS DIRECTLY")
    print("="*50)
    
    try:
        # Initialize CLI
        print("\n1. Initializing CLI...")
        cli = TradingCLI()
        print("✅ CLI initialized successfully")
        
        # Test URGENT BUY
        print("\n2. Testing URGENT BUY...")
        result = await cli.test_urgent_buy()
        print(f"📋 URGENT BUY Result: {result['status']}")
        
        if result['status'] == 'SUCCESS':
            print("✅ URGENT BUY test passed!")
        else:
            print(f"❌ URGENT BUY test failed: {result}")
        
        return result
        
    except Exception as e:
        print(f"❌ CLI test failed: {e}")
        import traceback
        print(traceback.format_exc())
        return {'status': 'ERROR', 'error': str(e)}

if __name__ == "__main__":
    result = asyncio.run(test_cli_functions())
    
    if result['status'] == 'SUCCESS':
        print("\n🎉 CLI TESTING SUCCESSFUL!")
        sys.exit(0)
    else:
        print(f"\n❌ CLI TESTING FAILED: {result}")
        sys.exit(1)