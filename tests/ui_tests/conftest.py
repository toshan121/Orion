#!/usr/bin/env python3
"""
Pytest configuration for UI tests
"""
import pytest
import asyncio
import httpx
from pathlib import Path

# Ensure pytest can run async tests
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
async def trading_server_url():
    """Trading server URL for tests"""
    return "http://localhost:8000"

@pytest.fixture 
async def webapp_url():
    """Web app URL for tests"""
    return "http://localhost:8080"

@pytest.fixture
async def http_client():
    """HTTP client for API tests"""
    async with httpx.AsyncClient() as client:
        yield client

@pytest.fixture(scope="session")
def test_timeout():
    """Extended timeout for comprehensive tests"""
    return 1800  # 30 minutes as requested by user