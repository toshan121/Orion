# Orion Trading System - Test Suite

## Overview

This directory contains comprehensive tests for the Orion Trading System, organized for production deployment validation.

## Test Structure

```
tests/
├── ui_tests/                    # UI/Frontend tests with Playwright
│   ├── drill_down_diagnostics.py    # Order detail overlay tests
│   ├── test_essential_ui_features.py # Core UI functionality
│   └── final_ui_validation.py       # Production readiness validation
├── test_*.py                    # Backend/API tests
├── conftest.py                  # Global test configuration
└── pytest.ini                  # Pytest configuration
```

## Running Tests

### Quick UI Tests (30-minute timeout each)
```bash
# Run all UI tests with extended timeouts
python3 run_ui_tests.py

# Or run specific UI test modules
python3 -m pytest tests/ui_tests/ -v --timeout=1800
```

### Individual Test Files
```bash
# Run specific test files
python3 -m pytest tests/ui_tests/final_ui_validation.py -v -s
python3 -m pytest tests/test_api_endpoints.py -v
```

### All Tests
```bash
# Run entire test suite
python3 -m pytest tests/ -v

# Run all tests except UI (faster)
python3 -m pytest tests/ -v --ignore=tests/ui_tests/
```

## Test Categories

### UI Tests (`ui_tests/`)
- **Drill-down Diagnostics**: Deep investigation of order detail overlays
- **Essential UI Features**: Order management, cancellation, algorithm execution
- **Final UI Validation**: Complete production readiness check

### Backend Tests (Root level)
- **API Endpoints**: All REST API functionality
- **Core System**: Trading algorithms, risk management, order lifecycle
- **Integration**: End-to-end trading flows
- **Data Persistence**: Database and Redis functionality

## Configuration

### Extended Timeouts
UI tests use 30-minute timeouts per test as requested for thorough validation:
- Individual test timeout: 1800 seconds (30 minutes)
- Total suite timeout: 7200 seconds (2 hours)

### Environment Requirements
- Trading server running on localhost:8000
- Web app running on localhost:8080
- All dependencies installed (see requirements.txt)

## Production Readiness Validation

To validate system is production ready:

```bash
# Critical path - must pass 100%
python3 run_ui_tests.py

# Full system validation
python3 -m pytest tests/ -v --timeout=1800
```

**Success Criteria:**
- All UI tests pass (no silent failures)
- API response times < 2 seconds
- Data quality validation passes
- No zombie processes or deadlocks

## Test Output

Tests provide detailed output showing:
- ✅ Passed tests with timing
- ❌ Failed tests with diagnostic info
- 📊 Summary statistics
- 🎯 Production readiness assessment

## Emergency Stop

If tests detect critical issues:
- Kill switch activation logs
- Server zombie detection
- Silent failure identification
- Resource exhaustion warnings