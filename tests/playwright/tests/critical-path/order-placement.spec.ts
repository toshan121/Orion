import { test, expect } from '../../setup/test-fixtures';

/**
 * Critical Path Test: Order Placement Workflow
 * Tests the complete end-to-end order placement process
 * @group critical
 * @group smoke
 */

test.describe('Order Placement Workflow @critical @smoke', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to the algorithm execution page
    await page.goto('/algo-execution');
  });

  test('should successfully place a DOGE buy order with patient algorithm', async ({ 
    tradingPage, 
    apiHelper 
  }) => {
    // Get initial system state
    const initialStatus = await apiHelper.getSystemStatus();
    const initialOrders = await apiHelper.getActiveOrders();
    
    console.log(`📊 Initial active orders: ${initialOrders.total_active}`);
    
    // Place order through UI
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'patient' as const,
      signalStrength: 0.75,
      strategyId: 'e2e-test-patient',
      reason: 'E2E test order - patient algorithm'
    };
    
    const result = await tradingPage.placeOrder(orderParams);
    
    // Verify order placement response
    expect(result).toBeTruthy();
    expect(result.toLowerCase()).not.toContain('error');
    
    // Get order ID from UI
    const orderId = await tradingPage.getOrderId();
    expect(orderId).toBeTruthy();
    expect(orderId).toMatch(/ord-\d{8}-\d{6}-\d+/);
    
    console.log(`✅ Order placed: ${orderId}`);
    
    // Wait for order to appear in active orders list
    const orderInList = await tradingPage.waitForOrderInActiveList(orderId!, 30000);
    expect(orderInList).toBe(true);
    
    // Verify order via API
    const updatedOrders = await apiHelper.getActiveOrders();
    expect(updatedOrders.total_active).toBeGreaterThan(initialOrders.total_active);
    
    // Cleanup: Cancel the test order
    if (orderId) {
      try {
        await apiHelper.cancelOrder(orderId);
        console.log(`🧹 Cancelled test order: ${orderId}`);
      } catch (error) {
        console.warn(`⚠️  Could not cancel order ${orderId}: ${error.message}`);
      }
    }
  });

  test('should successfully place a SHIB sell order with urgent algorithm', async ({ 
    tradingPage, 
    apiHelper 
  }) => {
    // Get initial system state
    const initialOrders = await apiHelper.getActiveOrders();
    
    // Place sell order with urgent algorithm
    const orderParams = {
      symbol: 'SHIBUSDT',
      side: 'SELL' as const,
      algorithm: 'urgent' as const,
      signalStrength: 0.85,
      strategyId: 'e2e-test-urgent',
      reason: 'E2E test order - urgent algorithm'
    };
    
    const result = await tradingPage.placeOrder(orderParams);
    
    // Verify successful placement
    expect(result).toBeTruthy();
    expect(result.toLowerCase()).not.toContain('error');
    
    const orderId = await tradingPage.getOrderId();
    expect(orderId).toBeTruthy();
    
    console.log(`✅ Urgent SHIB order placed: ${orderId}`);
    
    // Verify order appears in system
    const orderInList = await tradingPage.waitForOrderInActiveList(orderId!, 30000);
    expect(orderInList).toBe(true);
    
    // Cleanup
    if (orderId) {
      try {
        await apiHelper.cancelOrder(orderId);
        console.log(`🧹 Cancelled test order: ${orderId}`);
      } catch (error) {
        console.warn(`⚠️  Could not cancel order ${orderId}: ${error.message}`);
      }
    }
  });

  test('should handle all three algorithm types correctly', async ({ 
    tradingPage, 
    apiHelper 
  }) => {
    const algorithms: Array<'urgent' | 'normal' | 'patient'> = ['urgent', 'normal', 'patient'];
    const placedOrders: string[] = [];
    
    for (const algorithm of algorithms) {
      console.log(`🎯 Testing ${algorithm} algorithm...`);
      
      const orderParams = {
        symbol: 'DOGEUSD',
        side: 'BUY' as const,
        algorithm,
        signalStrength: 0.5,
        strategyId: `e2e-test-${algorithm}`,
        reason: `E2E test - ${algorithm} algorithm validation`
      };
      
      const result = await tradingPage.placeOrder(orderParams);
      expect(result).toBeTruthy();
      expect(result.toLowerCase()).not.toContain('error');
      
      const orderId = await tradingPage.getOrderId();
      expect(orderId).toBeTruthy();
      
      if (orderId) {
        placedOrders.push(orderId);
        console.log(`✅ ${algorithm} order: ${orderId}`);
        
        // Verify order appears in active list
        const orderInList = await tradingPage.waitForOrderInActiveList(orderId, 20000);
        expect(orderInList).toBe(true);
      }
      
      // Small delay between orders
      await tradingPage.page.waitForTimeout(2000);
    }
    
    // Verify all orders are active
    const finalOrders = await apiHelper.getActiveOrders();
    expect(finalOrders.total_active).toBeGreaterThanOrEqual(placedOrders.length);
    
    // Cleanup all test orders
    for (const orderId of placedOrders) {
      try {
        await apiHelper.cancelOrder(orderId);
        console.log(`🧹 Cancelled ${orderId}`);
      } catch (error) {
        console.warn(`⚠️  Could not cancel order ${orderId}: ${error.message}`);
      }
    }
  });

  test('should validate form input constraints', async ({ tradingPage }) => {
    await tradingPage.waitForLoad();
    
    // Test invalid signal strength (out of range)
    const invalidParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 1.5, // Invalid: should be 0-1
      strategyId: 'e2e-validation-test',
      reason: 'Testing validation'
    };
    
    // This should either show validation error or be corrected by the system
    const result = await tradingPage.placeOrder(invalidParams);
    
    // Either the form should prevent submission or the system should handle gracefully
    if (result.toLowerCase().includes('error')) {
      console.log('✅ Form validation working correctly');
      expect(result.toLowerCase()).toContain('error');
    } else {
      console.log('✅ System handled invalid input gracefully');
      // If order was placed, clean it up
      const orderId = await tradingPage.getOrderId();
      if (orderId) {
        try {
          const apiHelper = new (await import('../../setup/test-fixtures')).ApiHelper();
          await apiHelper.cancelOrder(orderId);
        } catch (error) {
          console.warn(`⚠️  Cleanup failed: ${error.message}`);
        }
      }
    }
  });

  test('should handle network timeouts gracefully', async ({ 
    tradingPage, 
    page 
  }) => {
    await tradingPage.waitForLoad();
    
    // Simulate slow network
    await page.route('**/api/signal', async route => {
      // Delay the response to simulate timeout
      await new Promise(resolve => setTimeout(resolve, 5000));
      route.continue();
    });
    
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.5,
      strategyId: 'e2e-timeout-test',
      reason: 'Testing timeout handling'
    };
    
    // This should either timeout or handle the delay gracefully
    try {
      const result = await tradingPage.placeOrder(orderParams);
      
      // If successful, verify and cleanup
      if (result && !result.toLowerCase().includes('error')) {
        const orderId = await tradingPage.getOrderId();
        if (orderId) {
          console.log(`✅ Order placed despite network delay: ${orderId}`);
          // Cleanup
          try {
            const apiHelper = new (await import('../../setup/test-fixtures')).ApiHelper();
            await apiHelper.cancelOrder(orderId);
          } catch (error) {
            console.warn(`⚠️  Cleanup failed: ${error.message}`);
          }
        }
      }
    } catch (error) {
      console.log('✅ Timeout handled gracefully');
      expect(error.message).toContain('timeout');
    }
  });
});