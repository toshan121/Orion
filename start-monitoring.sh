#!/bin/bash

echo "🚀 Starting Orion Trading Monitoring Stack"
echo "=========================================="

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Create necessary directories if they don't exist
mkdir -p monitoring/{prometheus,grafana/{provisioning/{datasources,dashboards},dashboards},alertmanager}

# Start the monitoring stack
echo "📊 Starting Prometheus, Grafana, and Alertmanager..."
docker-compose -f docker-compose.monitoring.yml up -d

echo ""
echo "✅ Monitoring stack started!"
echo ""
echo "🔗 Available Services:"
echo "   • Trading Server: http://localhost:8000"
echo "   • Grafana:       http://localhost:3000 (admin/orion123)"
echo "   • Prometheus:    http://localhost:9090"
echo "   • Alertmanager:  http://localhost:9093"
echo ""
echo "📊 Pre-configured Dashboards:"
echo "   • Orion Trading Overview"
echo "   • Orion Execution Analysis"
echo ""
echo "🔧 To stop the stack: docker-compose -f docker-compose.monitoring.yml down"
echo "📋 To view logs: docker-compose -f docker-compose.monitoring.yml logs -f [service-name]"