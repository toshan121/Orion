#!/usr/bin/env python3
"""
Test ezib-async connection to IB Gateway
"""

import asyncio
from ezib_async import ezIBAsync
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_connection():
    """Test basic connection and order placement"""
    
    ezib = ezIBAsync()
    
    try:
        logger.info("Connecting to IB Gateway at 192.168.0.15:4002...")
        
        # Connect with a different client ID to avoid conflicts
        await ezib.connectAsync(
            ibhost="192.168.0.15",
            ibport=4002,
            ibclient=999  # Use a different client ID for testing
        )
        
        logger.info("✅ Connected successfully!")
        
        # Test creating a stock contract
        logger.info("Creating AAPL contract...")
        contract = await ezib.createStockContract("AAPL")
        logger.info(f"✅ Contract created: {contract}")
        
        # Test creating an order (but don't place it)
        logger.info("Creating test order...")
        order = await ezib.createOrder(quantity=1, price=150.00)
        logger.info(f"✅ Order created: {order}")
        
        # Get account info
        logger.info("Getting account summary...")
        account = await ezib.getAccountSummaryAsync()
        logger.info(f"Account info: {account}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Connection failed: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        logger.info("Disconnecting...")
        ezib.disconnect()

async def main():
    success = await test_connection()
    if success:
        print("\n✅ ezib-async connection test PASSED")
    else:
        print("\n❌ ezib-async connection test FAILED")

if __name__ == "__main__":
    asyncio.run(main())