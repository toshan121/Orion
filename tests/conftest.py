"""
Pytest configuration and fixtures
"""
import pytest
import requests
import time
import os
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient
import redis
import pymongo

load_dotenv()

BASE_URL = "http://localhost:8000"

@pytest.fixture(scope="session")
def alpaca_client():
    """Real Alpaca client - no mocks"""
    return TradingClient(
        os.getenv('ALPACA_API_KEY'),
        os.getenv('ALPACA_SECRET_KEY'),
        paper=True
    )

@pytest.fixture(scope="session")
def redis_client():
    """Real Redis client"""
    return redis.Redis(
        host='localhost', 
        port=6380, 
        decode_responses=True
    )

@pytest.fixture(scope="session")
def mongo_client():
    """Real MongoDB client"""
    client = pymongo.MongoClient(os.getenv('MONGO_CONNECTION_STRING'))
    return client['orion']

@pytest.fixture(scope="function")
def cleanup_orders(alpaca_client):
    """Clean up test orders after each test"""
    yield
    # Cancel all open orders after test - don't hide errors
    from alpaca.trading.requests import GetOrdersRequest
    from alpaca.trading.enums import QueryOrderStatus
    
    request = GetOrdersRequest(status=QueryOrderStatus.OPEN)
    orders = alpaca_client.get_orders(filter=request)
    
    for order in orders:
        if str(order.status) in ['OrderStatus.NEW', 'OrderStatus.PARTIALLY_FILLED', 
                                  'OrderStatus.ACCEPTED', 'OrderStatus.PENDING_NEW']:
            alpaca_client.cancel_order_by_id(order.id)

def wait_for_server():
    """Wait for server to be ready"""
    for _ in range(10):
        try:
            response = requests.get(f"{BASE_URL}/api/status", timeout=1)
            if response.status_code == 200:
                return True
        except requests.RequestException as e:
            print(f"Server check failed: {e}")
        time.sleep(1)
    return False

@pytest.fixture(scope="session", autouse=True)
def ensure_server_running():
    """Ensure server is running before tests"""
    if not wait_for_server():
        pytest.exit("Server not running! Start server at port 8000")