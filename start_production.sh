#!/bin/bash

echo "============================================================"
echo "🚀 STARTING ORION PRODUCTION SYSTEM"
echo "============================================================"

# Activate venv
source venv/bin/activate

# Start OMS
echo "Starting OMS..."
python services/oms/oms_service.py > logs/oms.log 2>&1 &
OMS_PID=$!
sleep 2

# Start Risk Manager
echo "Starting Risk Manager..."
python services/risk_manager/risk_manager_redis.py > logs/risk_redis.log 2>&1 &
RISK_PID=$!
sleep 2

# Start Simple SOR
echo "Starting SOR..."
python services/sor/simple_sor.py > logs/simple_sor.log 2>&1 &
SOR_PID=$!
sleep 2

# Start Broker Gateway
echo "Starting Broker Gateway..."
python services/broker_gateway/broker_gateway_redis.py > logs/broker_gateway.log 2>&1 &
BROKER_PID=$!
sleep 3

# Start TCA Validator
echo "Starting TCA Validator..."
python services/validation/tca_validator.py > logs/tca.log 2>&1 &
TCA_PID=$!
sleep 1

# Check services
echo ""
echo "============================================================"
echo "📊 SERVICE STATUS:"
echo "============================================================"

if ps -p $OMS_PID > /dev/null; then
    echo "✅ OMS running (PID: $OMS_PID)"
else
    echo "❌ OMS failed to start"
fi

if ps -p $RISK_PID > /dev/null; then
    echo "✅ Risk Manager running (PID: $RISK_PID)"
else
    echo "❌ Risk Manager failed to start"
fi

if ps -p $SOR_PID > /dev/null; then
    echo "✅ SOR running (PID: $SOR_PID)"
else
    echo "❌ SOR failed to start"
fi

if ps -p $BROKER_PID > /dev/null; then
    echo "✅ Broker Gateway running (PID: $BROKER_PID)"
    tail -5 logs/broker_gateway.log | grep -q "Connected to IB" && echo "   → IB Connected" || echo "   ⚠️ Check IB connection"
else
    echo "❌ Broker Gateway failed to start"
fi

if ps -p $TCA_PID > /dev/null; then
    echo "✅ TCA Validator running (PID: $TCA_PID)"
else
    echo "❌ TCA Validator failed to start"
fi

echo ""
echo "============================================================"
echo "📝 TO TEST:"
echo "   python run_premarket_test.py"
echo ""
echo "📋 TO MONITOR:"
echo "   tail -f logs/*.log"
echo ""
echo "🛑 TO STOP:"
echo "   pkill -f 'python.*service|python.*manager'"
echo "============================================================"