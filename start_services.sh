#!/bin/bash
# Start all Orion services

echo "Starting Orion Trading System Services..."

# Load environment variables
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Activate virtual environment
source venv/bin/activate

# Check dependencies
echo "Checking required services..."

# Check MongoDB (could be in Docker or native)
if docker ps 2>/dev/null | grep -q mongo; then
    echo "✅ MongoDB is running in Docker"
elif pgrep -x "mongod" > /dev/null; then
    echo "✅ MongoDB is running natively"
else
    echo "⚠️  MongoDB is not running. Please start MongoDB manually or via Docker"
fi

# Check Redis (could be in Docker or native)
if docker ps 2>/dev/null | grep -q redis; then
    echo "✅ Redis is running in Docker"
elif pgrep -x "redis-server" > /dev/null; then
    echo "✅ Redis is running natively"
else
    echo "⚠️  Redis is not running. Starting it..."
    redis-server --daemonize yes 2>/dev/null || echo "Redis may need manual start"
fi

# Kill any existing services
echo "Killing existing services..."
pkill -f "python.*oms_service" 2>/dev/null
pkill -f "python.*risk_service" 2>/dev/null
pkill -f "python.*risk_manager_redis" 2>/dev/null
pkill -f "python.*sor_service" 2>/dev/null
pkill -f "python.*sor_redis" 2>/dev/null
pkill -f "python.*broker_gateway_redis" 2>/dev/null
pkill -f "python.*position_manager" 2>/dev/null
pkill -f "python.*tca_service" 2>/dev/null
pkill -f "python.*active_monitor" 2>/dev/null
pkill -f "python.*redis_monitor" 2>/dev/null
pkill -f "python.*execution_persistence" 2>/dev/null
sleep 2

# Create logs directory if it doesn't exist
mkdir -p logs

# Start core services
echo "Starting Risk Manager..."
python3 services/risk_manager/risk_service.py > logs/risk.log 2>&1 &
echo "Risk Manager PID: $!"

echo "Starting Risk Manager Redis..."
python3 services/risk_manager/risk_manager_redis.py > logs/risk_redis.log 2>&1 &
echo "Risk Manager Redis PID: $!"

# Wait for risk manager to be ready
sleep 2

echo "Starting OMS..."
python3 services/oms/oms_service.py > logs/oms.log 2>&1 &
echo "OMS PID: $!"

echo "Starting SOR..."
python3 services/sor/sor_service.py > logs/sor.log 2>&1 &
echo "SOR PID: $!"

echo "Starting SOR Redis..."
python3 services/sor/sor_redis.py > logs/sor_redis.log 2>&1 &
echo "SOR Redis PID: $!"

echo "Starting Broker Gateway Redis..."
python3 services/broker_gateway/broker_gateway_redis.py > logs/broker_redis.log 2>&1 &
echo "Broker Gateway Redis PID: $!"

echo "Starting Position Manager..."
python3 services/position_manager/position_manager.py > logs/position_manager.log 2>&1 &
echo "Position Manager PID: $!"

echo "Starting TCA Service..."
python3 services/tca/tca_service.py > logs/tca.log 2>&1 &
echo "TCA Service PID: $!"

# Start Monitoring Services
echo "Starting Active Monitor..."
python3 services/monitoring/active_monitor.py > logs/active_monitor.log 2>&1 &
echo "Active Monitor PID: $!"

echo "Starting Redis Monitor..."
python3 services/monitoring/redis_monitor.py > logs/redis_monitor.log 2>&1 &
echo "Redis Monitor PID: $!"

echo "Starting Execution Persistence..."
python3 services/monitoring/execution_persistence.py > logs/execution_persistence.log 2>&1 &
echo "Execution Persistence PID: $!"

echo "Starting Lifecycle Tracker..."
python3 services/monitoring/lifecycle_tracker.py > logs/lifecycle_tracker.log 2>&1 &
echo "Lifecycle Tracker PID: $!"

echo "Starting Order Timeout Manager..."
python3 services/broker_gateway/order_timeout_manager.py > logs/timeout_manager.log 2>&1 &
echo "Timeout Manager PID: $!"

echo "Starting Order Status Updater..."
python3 services/monitoring/order_status_updater.py > logs/status_updater.log 2>&1 &
echo "Status Updater PID: $!"

# Wait for services to start
sleep 5

# Check health
echo -e "\nChecking service health..."
echo "OMS Health:"
curl -s http://localhost:8000/health 2>/dev/null || echo "  OMS not responding yet"
echo -e "\nRisk Manager Health:"
curl -s http://localhost:8005/health 2>/dev/null || echo "  Risk Manager not responding yet"

# Check running services
echo -e "\n✅ Running services:"
ps aux | grep -E "python.*service|python.*manager|python.*monitor" | grep -v grep | awk '{print "  - " $NF}'

echo -e "\n📁 Services started. Check logs/ directory for output."
echo "To stop all services: pkill -f 'python.*(service|manager|monitor)'"
echo "To view logs: tail -f logs/*.log"