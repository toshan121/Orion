import { chromium, FullConfig } from '@playwright/test';
import axios from 'axios';

/**
 * Global setup for Orion Trading System E2E tests
 * Validates servers are healthy before starting tests
 */
async function globalSetup(config: FullConfig) {
  console.log('🚀 Starting Orion Trading System E2E Test Setup');
  
  const tradingServerUrl = 'http://localhost:8000';
  const webDashboardUrl = 'http://localhost:8080';
  
  // Health check function with retry mechanism
  async function healthCheck(url: string, name: string, maxRetries = 30): Promise<boolean> {
    console.log(`🔍 Checking ${name} health at ${url}`);
    
    for (let attempt = 1; attempt <= maxRetries; attempt++) {
      try {
        const response = await axios.get(`${url}/api/status`, { 
          timeout: 5000,
          validateStatus: (status) => status < 500 // Accept 4xx but not 5xx
        });
        
        if (response.status === 200) {
          console.log(`✅ ${name} is healthy (attempt ${attempt})`);
          return true;
        }
      } catch (error) {
        console.log(`⚠️  ${name} health check failed (attempt ${attempt}/${maxRetries}): ${error.message}`);
        
        if (attempt < maxRetries) {
          await new Promise(resolve => setTimeout(resolve, 2000)); // Wait 2s between retries
        }
      }
    }
    
    console.error(`❌ ${name} failed health check after ${maxRetries} attempts`);
    return false;
  }
  
  // Check trading server health
  const tradingServerHealthy = await healthCheck(tradingServerUrl, 'Trading Server');
  
  // Check web dashboard health  
  const webDashboardHealthy = await healthCheck(webDashboardUrl, 'Web Dashboard');
  
  if (!tradingServerHealthy || !webDashboardHealthy) {
    throw new Error('❌ System health check failed - servers not ready for testing');
  }
  
  // Validate critical endpoints
  console.log('🔧 Validating critical endpoints...');
  
  try {
    // Test key trading endpoints
    const endpoints = [
      '/api/status',
      '/api/oms/active-orders', 
      '/api/risk/limits',
      '/api/sor/strategies'
    ];
    
    for (const endpoint of endpoints) {
      const response = await axios.get(`${tradingServerUrl}${endpoint}`, { timeout: 10000 });
      console.log(`✅ ${endpoint} - Status: ${response.status}`);
    }
    
    // Test web dashboard key pages
    const browser = await chromium.launch();
    const page = await browser.newPage();
    
    await page.goto(webDashboardUrl, { waitUntil: 'networkidle' });
    const title = await page.title();
    console.log(`✅ Web Dashboard loaded - Title: ${title}`);
    
    await browser.close();
    
  } catch (error) {
    console.error(`❌ Endpoint validation failed: ${error.message}`);
    throw new Error('Critical endpoints not responding correctly');
  }
  
  // Set up test environment variables
  process.env.TRADING_SERVER_URL = tradingServerUrl;
  process.env.WEB_DASHBOARD_URL = webDashboardUrl;
  process.env.TEST_START_TIME = new Date().toISOString();
  
  console.log('🎉 Global setup completed successfully');
  console.log('📊 Test environment ready for Orion Trading System validation');
}

export default globalSetup;