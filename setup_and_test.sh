#!/bin/bash

echo "======================================"
echo "ORION TRADING SYSTEM - SETUP & TEST"
echo "======================================"
echo ""

# Check if .env exists
if [ -f .env ]; then
    echo "✅ Found .env file"
    source .env
else
    echo "📋 No .env file found"
    echo ""
    echo "Please enter your Alpaca Paper Trading credentials:"
    echo "(Get them from https://app.alpaca.markets/paper/dashboard/overview)"
    echo ""
    
    read -p "Alpaca API Key: " ALPACA_API_KEY
    read -sp "Alpaca Secret Key: " ALPACA_SECRET
    echo ""
    
    # Save to .env
    echo "ALPACA_API_KEY=$ALPACA_API_KEY" > .env
    echo "ALPACA_SECRET=$ALPACA_SECRET" >> .env
    echo "ALPACA_PAPER=true" >> .env
    echo "REDIS_HOST=localhost" >> .env
    echo "REDIS_PORT=6380" >> .env
    
    echo "✅ Saved to .env file"
fi

# Export for current session
export ALPACA_API_KEY
export ALPACA_SECRET

echo ""
echo "Testing connection..."
echo "======================================"

# Run the test
python3 test_alpaca_now.py