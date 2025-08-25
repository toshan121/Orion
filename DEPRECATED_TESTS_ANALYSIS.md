# DEPRECATED TESTS ANALYSIS

## CATEGORIES OF DEPRECATED TESTS

### 1. FAKE DATA ELIMINATION TESTS (DEPRECATED - Fake data eliminated)
- test_fake_price_adjustments.py
- test_fake_monitor_spreads.py  
- test_more_fakes_and_fragility.py
- test_fake_urgent_pricing.py
- test_fake_1pct_threshold_fails.py
- test_fake_01pct_threshold_fails.py
- test_remaining_fake_patterns.py
- test_expose_all_fake_data.py
- test_fake_sor_pricing.py
- test_fake_hardcoded_prices.py
- test_monitor_fallback_fake_data.py
- test_real_vs_fake_data.py

### 2. DEBUG/DEVELOPMENT TESTS (DEPRECATED - Development phase over)
- test_detailed_crypto_debug.py
- tests/test_ui_urgent_debug.py
- tests/test_ui_risk_settings_debug.py
- tests/test_ui_algo_execution_debug.py
- tests/test_ui_charts_debug.py

### 3. SIMPLE/BASIC TESTS (POTENTIALLY DEPRECATED - Superseded by comprehensive tests)
- test_simple_stress.py
- test_simple_concurrent.py
- tests/simple_ui_test.py
- tests/test_ui_basic.py
- simple_test_cli.py
- simple_bid_ask_test.py
- simple_algo_test.py
- test_normal_quick.py

### 4. BUG-SPECIFIC TESTS (REVIEW - May be obsolete if bugs fixed)
- test_immediate_bugs.py
- test_rapid_fire_bugs.py
- test_database_consistency_bug.py
- test_api_security_bug.py
- test_failed_orders_bug.py
- test_order_status_bug.py
- test_tca_analysis_bug.py
- test_security_fix.py

### 5. ONE-OFF INVESTIGATION TESTS (LIKELY DEPRECATED)
- test_fill_rate_investigation.py
- honest_test.py
- truth_detector.py
- post_success_fake_hunter.py
- aggressive_bug_hunter.py

## KEEP - CURRENT PRODUCTION TESTS
- test_e2e_ultimate_functionality.py (E2E testing)
- test_real_functionality.py (Core functionality)
- test_lean_monitor_data_direct.py (Infrastructure)
- tests/ directory structure tests (Unit tests)

## TOTAL ESTIMATED FOR REMOVAL/REWRITE: ~150+ deprecated test files