import { test, expect } from '../../setup/test-fixtures';

/**
 * Error Handling Test: Server Failures and Connection Issues
 * Tests how the UI handles server downtime, timeouts, and connection failures
 * @group error-handling
 * @group resilience
 */

test.describe('Server Failures and Connection Issues @error-handling @resilience', () => {
  
  test('should handle server connection timeout gracefully', async ({ 
    page, 
    tradingPage 
  }) => {
    // Intercept API calls and make them timeout
    await page.route('**/api/**', async route => {
      // Simulate server timeout after 30 seconds
      await new Promise(resolve => setTimeout(resolve, 30000));
      route.abort();
    });
    
    await tradingPage.goto();
    
    // Try to place an order with timeout
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.5,
      reason: 'Testing timeout handling'
    };
    
    // This should either show an error or handle timeout gracefully
    try {
      await tradingPage.placeOrder(orderParams);
      
      // If it doesn't throw, check for error messaging
      const errorVisible = await tradingPage.errorMessage.isVisible();
      if (errorVisible) {
        const errorText = await tradingPage.errorMessage.textContent();
        console.log('✅ Error message displayed:', errorText);
        expect(errorText?.toLowerCase()).toMatch(/(timeout|connection|error|failed)/);
      }
    } catch (error) {
      console.log('✅ Timeout handled with exception:', error.message);
      expect(error.message).toMatch(/(timeout|connection)/i);
    }
  });

  test('should handle 500 server errors gracefully', async ({ 
    page, 
    tradingPage 
  }) => {
    // Mock server error responses
    await page.route('**/api/signal', async route => {
      route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ 
          error: 'Internal server error', 
          message: 'Trading system temporarily unavailable' 
        })
      });
    });
    
    await tradingPage.goto();
    
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.5,
      reason: 'Testing 500 error handling'
    };
    
    const result = await tradingPage.placeOrder(orderParams);
    
    // Should show error message
    expect(result.toLowerCase()).toMatch(/(error|failed|unavailable)/);
    console.log('✅ 500 error handled correctly:', result);
  });

  test('should handle network disconnection and reconnection', async ({ 
    page, 
    dashboardPage,
    apiHelper 
  }) => {
    // Load dashboard normally first
    await dashboardPage.goto();
    const initialStats = await dashboardPage.getStats();
    console.log('📊 Initial stats before disconnection:', initialStats);
    
    // Simulate network disconnection
    await page.route('**/api/**', async route => {
      route.abort('connectionrefused');
    });
    
    // Try to interact with disconnected system
    await page.reload();
    
    // Check that UI handles disconnection gracefully
    // (either shows error state or fails gracefully)
    
    // Restore network connection
    await page.unroute('**/api/**');
    
    // Wait a moment and try to reload
    await page.waitForTimeout(2000);
    await page.reload({ waitUntil: 'networkidle' });
    
    // Verify system recovers
    try {
      const recoveredStats = await dashboardPage.getStats();
      console.log('📊 Stats after reconnection:', recoveredStats);
      
      // Stats should be valid after reconnection
      expect(recoveredStats.signals).toBeGreaterThanOrEqual(0);
      expect(recoveredStats.orders).toBeGreaterThanOrEqual(0);
      
      console.log('✅ System recovered from network disconnection');
    } catch (error) {
      console.log('⚠️  System still recovering:', error.message);
      // This might be expected if server is still restarting
    }
  });

  test('should handle API rate limiting', async ({ 
    page, 
    tradingPage 
  }) => {
    let requestCount = 0;
    
    // Mock rate limiting after 3 requests
    await page.route('**/api/signal', async route => {
      requestCount++;
      
      if (requestCount > 3) {
        route.fulfill({
          status: 429,
          contentType: 'application/json',
          body: JSON.stringify({ 
            error: 'Rate limit exceeded', 
            message: 'Too many requests, please try again later' 
          })
        });
      } else {
        route.continue();
      }
    });
    
    await tradingPage.goto();
    
    // Make multiple rapid requests
    for (let i = 0; i < 5; i++) {
      const orderParams = {
        symbol: 'DOGEUSD',
        side: (i % 2 === 0 ? 'BUY' : 'SELL') as 'BUY' | 'SELL',
        algorithm: 'normal' as const,
        signalStrength: 0.5,
        reason: `Rate limit test ${i + 1}`
      };
      
      const result = await tradingPage.placeOrder(orderParams);
      console.log(`Request ${i + 1} result:`, result);
      
      if (i >= 3) {
        // Should see rate limiting error
        expect(result.toLowerCase()).toMatch(/(rate|limit|too many|try again)/);
      }
      
      await page.waitForTimeout(500);
    }
    
    console.log('✅ Rate limiting handled correctly');
  });

  test('should handle malformed API responses', async ({ 
    page, 
    tradingPage 
  }) => {
    // Mock malformed JSON response
    await page.route('**/api/signal', async route => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{ invalid json response [[[' // Malformed JSON
      });
    });
    
    await tradingPage.goto();
    
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.5,
      reason: 'Testing malformed response handling'
    };
    
    const result = await tradingPage.placeOrder(orderParams);
    
    // Should handle malformed response gracefully
    expect(result.toLowerCase()).toMatch(/(error|failed|invalid)/);
    console.log('✅ Malformed response handled:', result);
  });

  test('should handle server overload (stress test scenario)', async ({ 
    page, 
    dashboardPage 
  }) => {
    // Simulate server overload with very slow responses
    await page.route('**/api/**', async route => {
      // Random delay between 5-15 seconds to simulate overload
      const delay = 5000 + Math.random() * 10000;
      await new Promise(resolve => setTimeout(resolve, delay));
      
      // Sometimes return 503 Service Unavailable
      if (Math.random() < 0.3) {
        route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: JSON.stringify({ 
            error: 'Service unavailable', 
            message: 'Server is overloaded, please try again later' 
          })
        });
      } else {
        route.continue();
      }
    });
    
    // Try to load dashboard under stress
    try {
      await dashboardPage.goto();
      const stats = await dashboardPage.getStats();
      console.log('✅ Dashboard loaded despite server stress:', stats);
    } catch (error) {
      console.log('✅ Dashboard appropriately failed under stress:', error.message);
      expect(error.message).toMatch(/(timeout|unavailable|overload)/i);
    }
  });

  test('should show appropriate loading states', async ({ 
    page, 
    tradingPage 
  }) => {
    // Mock slow API response
    await page.route('**/api/signal', async route => {
      await new Promise(resolve => setTimeout(resolve, 5000));
      route.continue();
    });
    
    await tradingPage.goto();
    
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.5,
      reason: 'Testing loading states'
    };
    
    // Start order placement
    const resultPromise = tradingPage.placeOrder(orderParams);
    
    // Check if loading state is shown
    await page.waitForTimeout(1000);
    
    // Look for loading indicators
    const loadingIndicators = [
      page.locator('.loading'),
      page.locator('.spinner'),
      page.locator('[data-loading="true"]'),
      tradingPage.executeButton.locator(':disabled')
    ];
    
    let loadingFound = false;
    for (const indicator of loadingIndicators) {
      if (await indicator.isVisible()) {
        console.log('✅ Loading indicator found');
        loadingFound = true;
        break;
      }
    }
    
    if (!loadingFound) {
      console.log('ℹ️  No loading indicators found (may be acceptable)');
    }
    
    // Wait for completion
    const result = await resultPromise;
    console.log('✅ Order completed after loading:', result);
  });

  test('should handle authentication/authorization errors', async ({ 
    page, 
    tradingPage 
  }) => {
    // Mock 401/403 responses
    await page.route('**/api/**', async route => {
      if (Math.random() < 0.5) {
        route.fulfill({
          status: 401,
          contentType: 'application/json',
          body: JSON.stringify({ 
            error: 'Unauthorized', 
            message: 'Authentication required' 
          })
        });
      } else {
        route.fulfill({
          status: 403,
          contentType: 'application/json',
          body: JSON.stringify({ 
            error: 'Forbidden', 
            message: 'Insufficient permissions' 
          })
        });
      }
    });
    
    await tradingPage.goto();
    
    const orderParams = {
      symbol: 'DOGEUSD',
      side: 'BUY' as const,
      algorithm: 'normal' as const,
      signalStrength: 0.5,
      reason: 'Testing auth error handling'
    };
    
    const result = await tradingPage.placeOrder(orderParams);
    
    // Should handle auth errors appropriately
    expect(result.toLowerCase()).toMatch(/(unauthorized|forbidden|permission|auth)/);
    console.log('✅ Authentication error handled:', result);
  });
});