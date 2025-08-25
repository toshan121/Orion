import { test, expect } from '../../setup/test-fixtures';

/**
 * Performance Test: Load Testing and Concurrency
 * Tests system performance under various load conditions
 * @group performance
 * @group load
 */

test.describe('Load Testing and Performance @performance @load', () => {
  
  test('should handle concurrent dashboard loads', async ({ browser }) => {
    console.log('🚀 Testing concurrent dashboard loads...');
    
    const concurrentUsers = 3; // Conservative for trading system
    const pages: any[] = [];
    const contexts: any[] = [];
    
    try {
      // Create multiple browser contexts (simulating different users)
      for (let i = 0; i < concurrentUsers; i++) {
        const context = await browser.newContext();
        const page = await context.newPage();
        contexts.push(context);
        pages.push(page);
      }
      
      // Load dashboard simultaneously
      const startTime = Date.now();
      
      const loadPromises = pages.map(async (page, index) => {
        const pageStartTime = Date.now();
        await page.goto('http://localhost:8080/');
        await page.waitForSelector('h1, .title', { timeout: 30000 });
        const pageLoadTime = Date.now() - pageStartTime;
        
        console.log(`✅ User ${index + 1} dashboard loaded in ${pageLoadTime}ms`);
        return pageLoadTime;
      });
      
      const loadTimes = await Promise.all(loadPromises);
      const totalTime = Date.now() - startTime;
      
      console.log(`📊 All ${concurrentUsers} users loaded in ${totalTime}ms`);
      console.log(`📊 Average load time: ${Math.round(loadTimes.reduce((a, b) => a + b) / loadTimes.length)}ms`);
      
      // Performance expectations
      expect(totalTime).toBeLessThan(45000); // 45 seconds for all users
      expect(Math.max(...loadTimes)).toBeLessThan(30000); // 30 seconds max per user
      
    } finally {
      // Cleanup
      for (const context of contexts) {
        await context.close();
      }
    }
  });

  test('should handle rapid order placement attempts', async ({ 
    tradingPage, 
    apiHelper 
  }) => {
    console.log('⚡ Testing rapid order placement...');
    
    await tradingPage.goto();
    
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.4,
      strategyId: 'performance-test',
      reason: 'Load testing rapid orders'
    };
    
    const orderCount = 5; // Conservative number
    const orderPromises: Promise<any>[] = [];
    const placedOrders: string[] = [];
    
    try {
      const startTime = Date.now();
      
      // Place multiple orders rapidly
      for (let i = 0; i < orderCount; i++) {
        const promise = apiHelper.placeTestOrder({
          ...orderParams,
          reason: `Load test order ${i + 1}`
        }).then(response => {
          if (response.order_id) {
            placedOrders.push(response.order_id);
          }
          return response;
        }).catch(error => {
          console.log(`⚠️  Order ${i + 1} failed: ${error.message}`);
          return { error: error.message };
        });
        
        orderPromises.push(promise);
        
        // Small delay to avoid overwhelming the system
        await new Promise(resolve => setTimeout(resolve, 200));
      }
      
      const results = await Promise.all(orderPromises);
      const totalTime = Date.now() - startTime;
      
      console.log(`📊 ${orderCount} orders processed in ${totalTime}ms`);
      
      const successfulOrders = results.filter(r => r.order_id).length;
      const failedOrders = results.filter(r => r.error).length;
      
      console.log(`✅ Successful orders: ${successfulOrders}`);
      console.log(`❌ Failed orders: ${failedOrders}`);
      
      // At least some orders should succeed
      expect(successfulOrders).toBeGreaterThan(0);
      
      // Performance expectation
      expect(totalTime).toBeLessThan(30000); // 30 seconds for all orders
      
    } finally {
      // Cleanup all placed orders
      for (const orderId of placedOrders) {
        try {
          await apiHelper.cancelOrder(orderId);
          console.log(`🧹 Cancelled ${orderId}`);
        } catch (error) {
          console.warn(`⚠️  Could not cancel ${orderId}: ${error.message}`);
        }
      }
    }
  });

  test('should handle sustained dashboard monitoring', async ({ 
    dashboardPage 
  }) => {
    console.log('📊 Testing sustained dashboard monitoring...');
    
    await dashboardPage.goto();
    
    const monitoringDuration = 2 * 60 * 1000; // 2 minutes
    const checkInterval = 10 * 1000; // 10 seconds
    const startTime = Date.now();
    
    const measurements: Array<{
      timestamp: number;
      loadTime: number;
      stats: any;
    }> = [];
    
    while (Date.now() - startTime < monitoringDuration) {
      const checkStartTime = Date.now();
      
      try {
        const stats = await dashboardPage.getStats();
        const loadTime = Date.now() - checkStartTime;
        
        measurements.push({
          timestamp: Date.now(),
          loadTime,
          stats
        });
        
        console.log(`📊 Check ${measurements.length}: ${loadTime}ms - Orders: ${stats.orders}`);
        
        // Performance check
        expect(loadTime).toBeLessThan(10000); // 10 seconds max per check
        
      } catch (error) {
        console.warn(`⚠️  Dashboard check failed: ${error.message}`);
      }
      
      await new Promise(resolve => setTimeout(resolve, checkInterval));
    }
    
    console.log(`📊 Completed ${measurements.length} dashboard checks`);
    
    // Analyze performance trends
    const loadTimes = measurements.map(m => m.loadTime);
    const avgLoadTime = loadTimes.reduce((a, b) => a + b) / loadTimes.length;
    const maxLoadTime = Math.max(...loadTimes);
    
    console.log(`📊 Average load time: ${Math.round(avgLoadTime)}ms`);
    console.log(`📊 Maximum load time: ${maxLoadTime}ms`);
    
    // Performance expectations
    expect(avgLoadTime).toBeLessThan(5000); // 5 seconds average
    expect(maxLoadTime).toBeLessThan(15000); // 15 seconds maximum
  });

  test('should handle API endpoint stress testing', async ({ 
    page 
  }) => {
    console.log('🔥 Testing API endpoint stress...');
    
    const endpoints = [
      '/api/status',
      '/api/oms/active-orders',
      '/api/risk/daily-exposure',
      '/api/sor/strategies'
    ];
    
    const requestsPerEndpoint = 10;
    const baseUrl = 'http://localhost:8000';
    
    for (const endpoint of endpoints) {
      console.log(`🔍 Stress testing ${endpoint}...`);
      
      const promises: Promise<any>[] = [];
      const startTime = Date.now();
      
      // Make concurrent requests to the same endpoint
      for (let i = 0; i < requestsPerEndpoint; i++) {
        const promise = page.request.get(`${baseUrl}${endpoint}`, {
          timeout: 10000
        }).then(response => ({
          status: response.status(),
          ok: response.ok(),
          timing: Date.now()
        })).catch(error => ({
          error: error.message,
          timing: Date.now()
        }));
        
        promises.push(promise);
      }
      
      const results = await Promise.all(promises);
      const totalTime = Date.now() - startTime;
      
      const successful = results.filter(r => r.ok).length;
      const failed = results.filter(r => r.error).length;
      
      console.log(`📊 ${endpoint}: ${successful}/${requestsPerEndpoint} successful in ${totalTime}ms`);
      
      // Most requests should succeed
      expect(successful).toBeGreaterThan(requestsPerEndpoint * 0.5); // At least 50% success rate
      
      // Performance expectation
      expect(totalTime).toBeLessThan(20000); // 20 seconds for all requests
      
      // Brief pause between endpoint tests
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
  });

  test('should detect memory leaks in long-running sessions', async ({ 
    page, 
    dashboardPage 
  }) => {
    console.log('🧠 Testing for memory leaks...');
    
    await dashboardPage.goto();
    
    // Get initial memory usage
    const initialMemory = await page.evaluate(() => {
      if ('memory' in performance) {
        return (performance as any).memory;
      }
      return null;
    });
    
    if (initialMemory) {
      console.log(`📊 Initial memory: ${Math.round(initialMemory.usedJSHeapSize / 1024 / 1024)}MB`);
    }
    
    // Perform repetitive actions that might cause leaks
    const iterations = 20;
    
    for (let i = 0; i < iterations; i++) {
      // Navigate between pages
      await dashboardPage.navigateToAlgoExecution();
      await page.waitForTimeout(1000);
      
      await dashboardPage.dashboardTab.click();
      await page.waitForTimeout(1000);
      
      // Refresh stats
      await dashboardPage.getStats();
      
      console.log(`🔄 Iteration ${i + 1}/${iterations} completed`);
    }
    
    // Get final memory usage
    const finalMemory = await page.evaluate(() => {
      if ('memory' in performance) {
        return (performance as any).memory;
      }
      return null;
    });
    
    if (finalMemory && initialMemory) {
      const memoryIncrease = finalMemory.usedJSHeapSize - initialMemory.usedJSHeapSize;
      const memoryIncreaseMB = memoryIncrease / 1024 / 1024;
      
      console.log(`📊 Final memory: ${Math.round(finalMemory.usedJSHeapSize / 1024 / 1024)}MB`);
      console.log(`📊 Memory increase: ${Math.round(memoryIncreaseMB)}MB`);
      
      // Memory increase should be reasonable (less than 50MB for this test)
      expect(memoryIncreaseMB).toBeLessThan(50);
    } else {
      console.log('ℹ️  Memory information not available in this browser');
    }
  });

  test('should handle network throttling gracefully', async ({ 
    page, 
    dashboardPage 
  }) => {
    console.log('🐌 Testing with throttled network...');
    
    // Simulate slow 3G network
    const client = await page.context().newCDPSession(page);
    await client.send('Network.emulateNetworkConditions', {
      offline: false,
      downloadThroughput: 500 * 1024, // 500 KB/s
      uploadThroughput: 500 * 1024,   // 500 KB/s
      latency: 300 // 300ms latency
    });
    
    const startTime = Date.now();
    
    try {
      await dashboardPage.goto();
      const stats = await dashboardPage.getStats();
      
      const loadTime = Date.now() - startTime;
      console.log(`📊 Dashboard loaded on slow network in ${loadTime}ms`);
      console.log(`📊 Stats loaded: ${JSON.stringify(stats)}`);
      
      // Should still work, just slower
      expect(loadTime).toBeLessThan(60000); // 60 seconds max on slow network
      expect(stats.signals).toBeGreaterThanOrEqual(0);
      
    } finally {
      // Restore normal network
      await client.send('Network.emulateNetworkConditions', {
        offline: false,
        downloadThroughput: -1,
        uploadThroughput: -1,
        latency: 0
      });
      
      await client.detach();
    }
  });

  test('should maintain performance with large datasets', async ({ 
    page, 
    apiHelper 
  }) => {
    console.log('📈 Testing performance with large datasets...');
    
    // Get current system state
    const activeOrders = await apiHelper.getActiveOrders();
    const riskExposure = await apiHelper.getRiskExposure();
    
    console.log(`📊 Current active orders: ${activeOrders.total_active}`);
    console.log(`📊 Daily trades: ${riskExposure.daily_metrics?.trade_count || 0}`);
    
    // Test dashboard performance with current dataset size
    const startTime = Date.now();
    
    const response = await page.request.get('http://localhost:8080/api/dashboard-data');
    const dashboardLoadTime = Date.now() - startTime;
    
    if (response.ok()) {
      const data = await response.json();
      console.log(`📊 Dashboard data loaded in ${dashboardLoadTime}ms`);
      console.log(`📊 Recent orders: ${data.recent_orders?.length || 0}`);
      
      // Performance should be acceptable regardless of dataset size
      expect(dashboardLoadTime).toBeLessThan(10000); // 10 seconds max
      
      // Data structure should be valid
      expect(data.stats).toBeDefined();
      expect(data.recent_orders).toBeDefined();
    } else {
      throw new Error(`Dashboard data API failed: ${response.status()}`);
    }
  });
});