# Orion Trading System - E2E Test Suite

Comprehensive end-to-end testing for the Orion Trading System using Playwright.

## 🎯 Overview

This test suite provides robust validation of the Orion Trading System, including:

- **Critical Path Testing**: Order placement, dashboard functionality
- **Feature Validation**: Charts, portfolio tracking, alerts
- **Error Handling**: Server failures, network issues, timeouts
- **Performance Testing**: Load testing, memory leak detection
- **Cross-browser Compatibility**: Chrome, Firefox, Safari testing

## 🏗️ Architecture

```
tests/playwright/
├── setup/                    # Test infrastructure
│   ├── global-setup.ts      # System health checks
│   ├── global-teardown.ts   # Cleanup and reporting
│   └── test-fixtures.ts     # Page objects and utilities
├── tests/
│   ├── critical-path/       # Core trading workflows
│   ├── features/           # Individual feature tests
│   ├── error-handling/     # Failure scenarios
│   └── performance/        # Load and stress tests
├── config/                 # Configuration files
└── test-results/          # Reports and artifacts
```

## 🚀 Quick Start

### Prerequisites

- Node.js 18+
- Python 3.11+
- Docker (for MongoDB)
- Orion Trading System running

### Installation

```bash
cd tests/playwright
npm install
npx playwright install
```

### Running Tests

```bash
# Run all tests
npm test

# Run specific test categories
npm run test:critical    # Critical path tests only
npm run test:smoke      # Smoke tests only

# Run with UI mode (interactive)
npm run test:ui

# Run in headed mode (visible browser)
npm run test:headed

# Debug mode
npm run test:debug
```

## 📊 Test Categories

### Critical Path Tests (@critical @smoke)

**Essential trading system functionality:**

- ✅ Order placement workflow (DOGE/SHIB)
- ✅ Dashboard real-time updates
- ✅ Algorithm selection (URGENT/NORMAL/PATIENT)
- ✅ Risk management validation

### Feature Tests (@features)

**Individual component validation:**

- 📈 **Charts**: BTC/ETH/DOGE price data, visualization
- 💼 **Portfolio**: Balance tracking, position updates
- 🚨 **Alerts**: Notification system, risk alerts
- 📊 **Trade History**: Order visualization, filtering

### Error Handling Tests (@error-handling @resilience)

**System resilience validation:**

- 🔥 Server timeout scenarios
- 🌐 Network disconnection/reconnection
- ⚠️ API error responses (500, 429, 401/403)
- 🏃‍♂️ Rate limiting handling
- 📡 Malformed response handling

### Performance Tests (@performance @load)

**System performance validation:**

- 👥 Concurrent user simulation
- ⚡ Rapid order placement testing
- 📊 Sustained monitoring validation
- 🧠 Memory leak detection
- 🐌 Network throttling scenarios

## 🎪 Test Execution Examples

### Order Placement Test
```typescript
test('should place DOGE buy order with patient algorithm', async ({ 
  tradingPage, 
  apiHelper 
}) => {
  const orderParams = {
    symbol: 'DOGEUSD',
    side: 'BUY',
    algorithm: 'patient',
    signalStrength: 0.75
  };
  
  const result = await tradingPage.placeOrder(orderParams);
  const orderId = await tradingPage.getOrderId();
  
  expect(orderId).toBeTruthy();
  // Cleanup handled automatically
});
```

### Dashboard Monitoring Test
```typescript
test('should update stats after placing order', async ({ 
  dashboardPage, 
  apiHelper 
}) => {
  const initialStats = await dashboardPage.getStats();
  
  await apiHelper.placeTestOrder({...params});
  
  const updatedStats = await dashboardPage.waitForStatsUpdate(initialStats);
  expect(updatedStats.orders).toBeGreaterThan(initialStats.orders);
});
```

## 🔧 Configuration

### Environment Variables

```bash
# Trading system URLs
TRADING_SERVER_URL=http://localhost:8000
WEB_DASHBOARD_URL=http://localhost:8080

# Test configuration
CI=true                    # CI mode
BROWSER=chromium          # Browser selection
```

### Playwright Configuration

Key settings in `playwright.config.ts`:

- **Timeout**: 60 seconds per test
- **Retries**: 2 on CI, 1 locally
- **Workers**: 1 on CI, 2 locally
- **Trace**: Retained on failure
- **Screenshots**: On failure only

## 📈 Reporting

### HTML Reports

```bash
npm run test:report
```

Features:
- Interactive test results
- Screenshots and videos on failure
- Performance metrics
- Error details and stack traces

### CI/CD Integration

GitHub Actions workflow provides:
- Cross-browser testing (Chrome, Firefox)
- Performance benchmarking
- Artifact preservation
- Automated scheduling

## 🛡️ Error Handling

The test suite handles various failure scenarios:

### Server Issues
- Connection timeouts
- Server overload (503 errors)
- Database connection failures

### Network Problems
- Disconnection/reconnection
- Rate limiting
- Slow network conditions

### System Stress
- High concurrent load
- Memory pressure
- Rapid API calls

## 📝 Best Practices

### Test Organization
- Group related tests with `test.describe()`
- Use meaningful test names
- Tag tests with categories (@smoke, @critical)

### Data Management
- Always clean up test orders
- Use unique test identifiers
- Validate both UI and API states

### Performance
- Conservative concurrent user limits
- Reasonable timeout values
- Memory leak monitoring

## 🔍 Debugging

### Local Debugging
```bash
# Run specific test with debug
npx playwright test order-placement.spec.ts --debug

# Run with headed browser
npx playwright test --headed

# Generate and view trace
npx playwright test --trace on
npx playwright show-trace trace.zip
```

### CI Debugging
- Check GitHub Actions artifacts
- Review HTML reports
- Examine screenshots/videos

## 📊 Metrics and KPIs

### Performance Targets
- Dashboard load: < 10 seconds
- Order placement: < 15 seconds
- API response: < 5 seconds
- Memory usage: < 50MB increase

### Success Criteria
- Critical path: 100% pass rate
- Feature tests: 95% pass rate
- Error handling: All scenarios covered
- Performance: Within target thresholds

## 🚨 Alerting

### Test Failures
Tests automatically report to:
- GitHub Actions status checks
- Pull request comments
- Scheduled monitoring reports

### Performance Degradation
- Load time increases > 50%
- Memory leaks detected
- API timeouts increasing

## 🔮 Future Enhancements

### Planned Features
- Visual regression testing
- Mobile-specific test scenarios
- WebSocket connection testing
- Advanced performance profiling
- Integration with monitoring systems

### Test Data Management
- Synthetic market data generation
- Test environment isolation
- Data cleanup automation

---

## 📞 Support

For test-related issues:
1. Check test logs and screenshots
2. Review system health endpoints
3. Validate server configuration
4. Check network connectivity

The test suite is designed to be resilient and provide clear feedback on system health and functionality.