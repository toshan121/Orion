#!/usr/bin/env python3
"""BUG HUNTER #7: Position Manager Component - Find position tracking bugs"""

import requests
import time
from dotenv import load_dotenv

load_dotenv()
BASE_URL = "http://localhost:8000"

def test_position_consistency():
    """Test if position data is consistent across endpoints"""
    bugs = []
    
    # Get positions from different endpoints
    pos1 = requests.get(f"{BASE_URL}/api/positions", timeout=10)
    pos2 = requests.get(f"{BASE_URL}/api/portfolio/summary", timeout=10)
    
    if pos1.status_code == 200 and pos2.status_code == 200:
        data1 = pos1.json()
        data2 = pos2.json()
        
        if 'positions' in data1 and 'position_count' in data2:
            actual = len(data1['positions'])
            reported = data2['position_count']
            if actual != reported:
                bugs.append(f"Position count mismatch: {actual} vs {reported}")
    
    return bugs

def test_portfolio_summary():
    """Test portfolio summary calculations"""
    bugs = []
    
    response = requests.get(f"{BASE_URL}/api/portfolio/summary", timeout=10)
    if response.status_code == 200:
        data = response.json()
        
        # Check for required fields
        required = ['total_market_value', 'total_unrealized_pnl', 'position_count']
        for field in required:
            if field not in data:
                bugs.append(f"Missing portfolio field: {field}")
        
        # Check for reasonable values
        if 'total_market_value' in data and data['total_market_value'] < 0:
            bugs.append("Negative total market value")
    
    return bugs

if __name__ == "__main__":
    print("🔍 Position Manager Bug Hunter")
    all_bugs = []
    all_bugs.extend(test_position_consistency())
    all_bugs.extend(test_portfolio_summary())
    
    for bug in all_bugs:
        print(f"🐛 {bug}")
    
    print(f"Bugs found: {len(all_bugs)}")
    exit(0 if len(all_bugs) == 0 else 1)