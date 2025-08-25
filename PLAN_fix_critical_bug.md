# PLAN: Fix Critical Price Validation Bug

## Current Problem
**System is completely broken**: 80% of orders fail with "Price $0.23 exceeds max $0.23" 
**User sees**: API success, appears to work
**Reality**: Orders silently fail, no actual trading happens

## Root Cause Analysis Plan

### Phase 1: Identify Exact Bug Location (15 min)
1. **Find OMS max price calculation** - where `max $0.23` is set
2. **Find SOR actual price calculation** - where `$0.23` price is calculated  
3. **Find price comparison logic** - where the "exceeds" check happens
4. **Compare the math** - identify floating point or rounding differences

### Phase 2: Create Failing Test (10 min)
1. **Create test that reproduces the exact bug**
2. **Show OMS max vs SOR actual price mismatch**
3. **Verify test fails with current code**

### Phase 3: Fix the Bug (20 min)
1. **Ensure consistent price calculations** between OMS and SOR
2. **Fix floating point precision issues** 
3. **Use same rounding logic** in both places
4. **Add tolerance for price comparisons** if needed

### Phase 4: Validate Fix (15 min)
1. **Run the failing test - should now pass**
2. **Run E2E test - should show orders executing**
3. **Check logs for successful routing**
4. **Verify no more "exceeds max price" errors**

### Phase 5: Build Confidence (10 min)
1. **Test different symbols and urgency levels**
2. **Verify consistent behavior**
3. **Check that actual trades execute in logs**

## Success Criteria
✅ **Orders execute successfully** (no more routing failures)
✅ **Logs show WORKING status** instead of REJECTED  
✅ **API responses match reality** (no more silent failures)
✅ **E2E test shows order fills** in the logs
✅ **System behavior matches user expectations**

## Promise
I will systematically find and fix this bug. The system will work reliably or I'll clearly document what's still broken. No more fake confidence - real functionality only.

Total Time: ~70 minutes of focused debugging and fixing.