#!/bin/bash

# TWS Docker Service Starter for Orion Trading System
# This starts the IB Gateway in Docker with paper trading enabled

set -e

echo "============================================================"
echo "🚀 STARTING TWS DOCKER CONTAINER FOR ORION"
echo "============================================================"

# Configuration
USERNAME="toshan237"
PASSWORD="Yahoocomm12!"
CONTAINER_NAME="orion-ibgateway"
COMPOSE_FILE="/Users/toshan/PycharmProjects/Orion/docker-compose-tws.yml"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to check if Docker is running
check_docker() {
    if ! docker info > /dev/null 2>&1; then
        echo -e "${RED}❌ Docker is not running. Please start Docker Desktop first.${NC}"
        exit 1
    fi
    echo -e "${GREEN}✅ Docker is running${NC}"
}

# Function to stop existing container
stop_existing() {
    if docker ps -a | grep -q "$CONTAINER_NAME"; then
        echo -e "${YELLOW}⚠️ Stopping existing container: $CONTAINER_NAME${NC}"
        docker stop "$CONTAINER_NAME" 2>/dev/null || true
        docker rm "$CONTAINER_NAME" 2>/dev/null || true
    fi
}

# Function to check port availability
check_ports() {
    local ports=("7497" "6080" "8888")
    local all_clear=true
    
    for port in "${ports[@]}"; do
        if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1; then
            echo -e "${RED}❌ Port $port is already in use${NC}"
            all_clear=false
        fi
    done
    
    if [ "$all_clear" = false ]; then
        echo -e "${YELLOW}Please free up the ports or stop the conflicting services${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✅ All required ports are available${NC}"
}

# Function to build the Docker image
build_image() {
    echo -e "${YELLOW}📦 Building IB Gateway Docker image...${NC}"
    
    cd /Users/toshan/PycharmProjects/Orion
    
    # Use docker-compose to build
    docker-compose -f "$COMPOSE_FILE" build --no-cache
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Docker image built successfully${NC}"
    else
        echo -e "${RED}❌ Failed to build Docker image${NC}"
        exit 1
    fi
}

# Function to start the container
start_container() {
    echo -e "${YELLOW}🚀 Starting IB Gateway container...${NC}"
    
    cd /Users/toshan/PycharmProjects/Orion
    
    # Export credentials as environment variables
    export USERNAME="$USERNAME"
    export PASSWORD="$PASSWORD"
    
    # Start with docker-compose
    docker-compose -f "$COMPOSE_FILE" up -d
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Container started successfully${NC}"
    else
        echo -e "${RED}❌ Failed to start container${NC}"
        exit 1
    fi
}

# Function to wait for IB Gateway to be ready
wait_for_gateway() {
    echo -e "${YELLOW}⏳ Waiting for IB Gateway to be ready...${NC}"
    
    local max_attempts=30
    local attempt=0
    
    while [ $attempt -lt $max_attempts ]; do
        if nc -z localhost 7497 2>/dev/null; then
            echo -e "${GREEN}✅ IB Gateway is ready on port 7497${NC}"
            return 0
        fi
        
        attempt=$((attempt + 1))
        echo -n "."
        sleep 2
    done
    
    echo -e "${RED}❌ IB Gateway failed to start within 60 seconds${NC}"
    return 1
}

# Function to show container logs
show_logs() {
    echo -e "${YELLOW}📋 Container logs:${NC}"
    docker logs --tail 50 "$CONTAINER_NAME"
}

# Function to show connection info
show_info() {
    echo ""
    echo "============================================================"
    echo "📊 IB GATEWAY CONNECTION INFO"
    echo "============================================================"
    echo "Paper Trading Port: 7497"
    echo "VNC Web Interface: http://localhost:6080"
    echo "Container Name: $CONTAINER_NAME"
    echo ""
    echo "To view logs: docker logs -f $CONTAINER_NAME"
    echo "To stop: docker stop $CONTAINER_NAME"
    echo "============================================================"
}

# Main execution
main() {
    echo "Starting TWS Docker setup..."
    
    # Step 1: Check Docker
    check_docker
    
    # Step 2: Check ports
    check_ports
    
    # Step 3: Stop existing container
    stop_existing
    
    # Step 4: Build image (skip if already exists)
    if ! docker images | grep -q "orion-docker-compose-tws-ibgateway"; then
        build_image
    else
        echo -e "${GREEN}✅ Docker image already exists${NC}"
    fi
    
    # Step 5: Start container
    start_container
    
    # Step 6: Wait for gateway
    wait_for_gateway
    
    # Step 7: Show logs
    show_logs
    
    # Step 8: Show connection info
    show_info
    
    echo -e "${GREEN}✅ TWS Docker setup complete!${NC}"
}

# Run main function
main "$@"