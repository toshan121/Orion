#!/bin/bash

# Orion Trading System - Playwright E2E Test Setup
# This script sets up and runs the comprehensive test suite

set -e

echo "🚀 Setting up Orion Trading System E2E Tests"
echo "============================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
print_status "Checking prerequisites..."

# Check Node.js
if ! command -v node &> /dev/null; then
    print_error "Node.js is not installed. Please install Node.js 18+"
    exit 1
fi

NODE_VERSION=$(node --version | cut -d'v' -f2 | cut -d'.' -f1)
if [ "$NODE_VERSION" -lt 18 ]; then
    print_error "Node.js version 18+ required. Current version: $(node --version)"
    exit 1
fi
print_success "Node.js $(node --version) detected"

# Check Python
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed. Please install Python 3.11+"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
print_success "Python $(python3 --version) detected"

# Check Docker
if ! command -v docker &> /dev/null; then
    print_warning "Docker not found. MongoDB may need to be started manually"
else
    print_success "Docker detected"
fi

# Install Node.js dependencies
print_status "Installing Node.js dependencies..."
if [ ! -f package.json ]; then
    print_error "package.json not found. Are you in the tests/playwright directory?"
    exit 1
fi

npm ci
print_success "Node.js dependencies installed"

# Install Playwright browsers
print_status "Installing Playwright browsers..."
npx playwright install
npx playwright install-deps
print_success "Playwright browsers installed"

# Check if trading system is running
print_status "Checking trading system health..."

check_endpoint() {
    local url=$1
    local name=$2
    local max_attempts=10
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        if curl -s --connect-timeout 5 "$url" > /dev/null 2>&1; then
            print_success "$name is running"
            return 0
        fi
        
        print_warning "$name not responding (attempt $attempt/$max_attempts)"
        sleep 2
        ((attempt++))
    done
    
    return 1
}

TRADING_SERVER_RUNNING=false
WEB_DASHBOARD_RUNNING=false

if check_endpoint "http://localhost:8000/api/status" "Trading Server"; then
    TRADING_SERVER_RUNNING=true
fi

if check_endpoint "http://localhost:8080/api/status" "Web Dashboard"; then
    WEB_DASHBOARD_RUNNING=true
fi

# Start MongoDB if Docker is available and not running
if command -v docker &> /dev/null; then
    if ! docker ps | grep -q "mongo\|mongodb"; then
        print_status "Starting MongoDB container..."
        docker run -d --name orion-test-mongo -p 27017:27017 mongo:latest > /dev/null 2>&1 || true
        print_success "MongoDB container started"
        sleep 5
    else
        print_success "MongoDB container already running"
    fi
fi

# Show system status
echo ""
echo "📊 SYSTEM STATUS"
echo "================"
echo "Trading Server (8000): $([ "$TRADING_SERVER_RUNNING" = true ] && echo "✅ Running" || echo "❌ Not running")"
echo "Web Dashboard (8080):  $([ "$WEB_DASHBOARD_RUNNING" = true ] && echo "✅ Running" || echo "❌ Not running")"
echo "MongoDB (27017):       $(docker ps | grep -q "mongo" && echo "✅ Running" || echo "❌ Not running")"
echo ""

# Test execution options
echo "🎯 TEST EXECUTION OPTIONS"
echo "========================="
echo "1. Smoke tests (critical functionality)"
echo "2. Full test suite (all tests)"
echo "3. Critical path only (order placement, dashboard)"
echo "4. Feature tests (charts, portfolio, alerts)"
echo "5. Error handling tests (resilience)"
echo "6. Performance tests (load testing)"
echo "7. Custom test selection"
echo "8. Exit without running tests"
echo ""

read -p "Select option (1-8): " choice

case $choice in
    1)
        print_status "Running smoke tests..."
        npx playwright test --grep "@smoke"
        ;;
    2)
        print_status "Running full test suite..."
        npx playwright test
        ;;
    3)
        print_status "Running critical path tests..."
        npx playwright test --grep "@critical"
        ;;
    4)
        print_status "Running feature tests..."
        npx playwright test --grep "@features"
        ;;
    5)
        print_status "Running error handling tests..."
        npx playwright test --grep "@error-handling"
        ;;
    6)
        print_status "Running performance tests..."
        npx playwright test --grep "@performance"
        ;;
    7)
        echo ""
        echo "Available test patterns:"
        echo "- @smoke: Essential functionality"
        echo "- @critical: Core trading workflows"
        echo "- @features: Individual components"
        echo "- @error-handling: Failure scenarios"
        echo "- @performance: Load testing"
        echo "- @resilience: System stress"
        echo ""
        read -p "Enter test pattern (e.g., '@smoke' or 'order-placement'): " pattern
        print_status "Running tests matching: $pattern"
        npx playwright test --grep "$pattern"
        ;;
    8)
        print_status "Setup completed. Tests ready to run manually."
        echo ""
        echo "Manual test commands:"
        echo "  npm test              # Run all tests"
        echo "  npm run test:smoke    # Smoke tests"
        echo "  npm run test:ui       # Interactive mode"
        echo "  npm run test:headed   # Visible browser"
        echo "  npm run test:debug    # Debug mode"
        exit 0
        ;;
    *)
        print_error "Invalid option. Exiting."
        exit 1
        ;;
esac

# Generate test report
print_status "Generating test report..."
npx playwright show-report > /dev/null 2>&1 &
REPORT_PID=$!

echo ""
echo "📊 TEST EXECUTION COMPLETED"
echo "============================"
echo ""
echo "📁 Test artifacts saved to: test-results/"
echo "📊 HTML report: test-results/html-report/index.html"
echo "📝 JSON results: test-results/results.json"
echo "🖼️  Screenshots: test-results/artifacts/"
echo ""

if [ "$TRADING_SERVER_RUNNING" = false ] || [ "$WEB_DASHBOARD_RUNNING" = false ]; then
    print_warning "Some services were not running during tests."
    print_warning "For complete validation, ensure both trading server and web dashboard are running."
fi

print_success "E2E test setup and execution completed!"

# Open report if requested
read -p "Open HTML test report in browser? (y/n): " open_report
if [[ $open_report =~ ^[Yy]$ ]]; then
    if command -v open &> /dev/null; then
        open test-results/html-report/index.html
    elif command -v xdg-open &> /dev/null; then
        xdg-open test-results/html-report/index.html
    else
        print_info "Please open test-results/html-report/index.html in your browser"
    fi
fi

# Kill background report server
kill $REPORT_PID > /dev/null 2>&1 || true

echo ""
echo "🎉 Happy testing with Orion Trading System!"