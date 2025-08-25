import { FullConfig } from '@playwright/test';
import axios from 'axios';

/**
 * Global teardown for Orion Trading System E2E tests
 * Performs cleanup and generates final test report
 */
async function globalTeardown(config: FullConfig) {
  console.log('🧹 Starting Orion Trading System E2E Test Teardown');
  
  const tradingServerUrl = process.env.TRADING_SERVER_URL || 'http://localhost:8000';
  const testStartTime = process.env.TEST_START_TIME;
  
  try {
    // Get final system status
    console.log('📊 Collecting final system metrics...');
    
    const systemStatus = await axios.get(`${tradingServerUrl}/api/status`, { 
      timeout: 5000 
    }).catch(() => ({ data: { status: 'unavailable' } }));
    
    const activeOrders = await axios.get(`${tradingServerUrl}/api/oms/active-orders`, { 
      timeout: 5000 
    }).catch(() => ({ data: { total_active: 'unknown' } }));
    
    const riskExposure = await axios.get(`${tradingServerUrl}/api/risk/daily-exposure`, { 
      timeout: 5000 
    }).catch(() => ({ data: { daily_metrics: { trade_count: 'unknown' } } }));
    
    // Generate test session summary
    const testEndTime = new Date().toISOString();
    const testDuration = testStartTime 
      ? Math.round((new Date(testEndTime).getTime() - new Date(testStartTime).getTime()) / 1000)
      : 'unknown';
    
    console.log('\n' + '='.repeat(80));
    console.log('📊 ORION TRADING SYSTEM E2E TEST SESSION SUMMARY');
    console.log('='.repeat(80));
    console.log(`🕐 Test Duration: ${testDuration} seconds`);
    console.log(`🔧 System Status: ${systemStatus.data.status || 'unknown'}`);
    console.log(`📋 Active Orders: ${activeOrders.data.total_active || 'unknown'}`);
    console.log(`📈 Daily Trades: ${riskExposure.data.daily_metrics?.trade_count || 'unknown'}`);
    console.log(`🎯 Trading Server: ${tradingServerUrl}`);
    console.log(`🌐 Web Dashboard: ${process.env.WEB_DASHBOARD_URL || 'http://localhost:8080'}`);
    console.log('='.repeat(80));
    
    // Optional: Cancel any remaining test orders (if we have a cleanup endpoint)
    try {
      // Look for test orders that might need cleanup
      if (activeOrders.data.total_active && activeOrders.data.total_active > 0) {
        console.log('⚠️  Test orders may still be active - consider manual cleanup');
      }
    } catch (error) {
      console.log('ℹ️  Could not check for test order cleanup');
    }
    
  } catch (error) {
    console.error(`⚠️  Error during teardown: ${error.message}`);
  }
  
  console.log('✅ Global teardown completed');
}

export default globalTeardown;