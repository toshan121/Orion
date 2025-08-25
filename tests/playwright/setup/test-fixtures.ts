import { test as base, expect, Page, Locator } from '@playwright/test';
import axios from 'axios';

/**
 * Test fixtures and page objects for Orion Trading System
 * Provides reusable components and utilities for E2E tests
 */

// Extend base test with custom fixtures
export const test = base.extend<{
  dashboardPage: DashboardPage;
  tradingPage: TradingPage;
  apiHelper: ApiHelper;
}>({
  dashboardPage: async ({ page }, use) => {
    const dashboardPage = new DashboardPage(page);
    await use(dashboardPage);
  },
  
  tradingPage: async ({ page }, use) => {
    const tradingPage = new TradingPage(page);
    await use(tradingPage);
  },
  
  apiHelper: async ({}, use) => {
    const apiHelper = new ApiHelper();
    await use(apiHelper);
  }
});

/**
 * Dashboard Page Object
 * Handles all dashboard-related interactions and validations
 */
export class DashboardPage {
  readonly page: Page;
  readonly url: string = '/';
  
  // Dashboard elements
  readonly title: Locator;
  readonly statsContainer: Locator;
  readonly signalsToday: Locator;
  readonly ordersToday: Locator;
  readonly riskChecksToday: Locator;
  readonly alertsToday: Locator;
  readonly recentOrdersTable: Locator;
  readonly chartContainer: Locator;
  readonly statusIndicator: Locator;
  
  // Navigation elements
  readonly dashboardTab: Locator;
  readonly algoExecutionTab: Locator;
  readonly chartsTab: Locator;
  readonly alertsTab: Locator;

  constructor(page: Page) {
    this.page = page;
    
    // Dashboard elements
    this.title = page.getByText('ORION TRADING SYSTEM');
    this.statsContainer = page.locator('.stats-grid, .dashboard-stats');
    this.signalsToday = page.locator('[data-stat="signals_today"], .stat-signals');
    this.ordersToday = page.locator('[data-stat="orders_today"], .stat-orders');
    this.riskChecksToday = page.locator('[data-stat="risk_checks_today"], .stat-risk');
    this.alertsToday = page.locator('[data-stat="alerts_today"], .stat-alerts');
    this.recentOrdersTable = page.locator('.recent-orders, table');
    this.chartContainer = page.locator('.chart-container, #chart');
    this.statusIndicator = page.locator('.system-status, .status-indicator');
    
    // Navigation
    this.dashboardTab = page.getByRole('button', { name: /dashboard/i });
    this.algoExecutionTab = page.getByRole('button', { name: /algo/i });
    this.chartsTab = page.getByRole('button', { name: /charts/i });
    this.alertsTab = page.getByRole('button', { name: /alerts/i });
  }

  async goto() {
    await this.page.goto(this.url, { waitUntil: 'networkidle' });
    await this.waitForLoad();
  }

  async waitForLoad() {
    // Wait for title and basic stats to load
    await expect(this.title).toBeVisible({ timeout: 15000 });
    await expect(this.statsContainer).toBeVisible({ timeout: 10000 });
  }

  async getStats() {
    await this.waitForLoad();
    
    const stats = {
      signals: await this.getStatValue(this.signalsToday),
      orders: await this.getStatValue(this.ordersToday),
      riskChecks: await this.getStatValue(this.riskChecksToday),
      alerts: await this.getStatValue(this.alertsToday)
    };
    
    return stats;
  }

  private async getStatValue(locator: Locator): Promise<number> {
    try {
      const text = await locator.textContent({ timeout: 5000 });
      const matches = text?.match(/\d+/);
      return matches ? parseInt(matches[0]) : 0;
    } catch {
      return 0;
    }
  }

  async waitForStatsUpdate(originalStats: any, timeoutMs: number = 30000) {
    const startTime = Date.now();
    
    while (Date.now() - startTime < timeoutMs) {
      const currentStats = await this.getStats();
      
      if (currentStats.orders !== originalStats.orders || 
          currentStats.signals !== originalStats.signals) {
        return currentStats;
      }
      
      await this.page.waitForTimeout(1000);
    }
    
    throw new Error('Stats did not update within timeout period');
  }

  async navigateToAlgoExecution() {
    await this.algoExecutionTab.click();
    await this.page.waitForURL('**/algo-execution');
  }

  async navigateToCharts() {
    await this.chartsTab.click();
    // Wait for charts to load
    await this.page.waitForTimeout(2000);
  }
}

/**
 * Trading/Algorithm Execution Page Object
 * Handles order placement and algorithm selection
 */
export class TradingPage {
  readonly page: Page;
  readonly url: string = '/algo-execution';
  
  // Trading form elements
  readonly symbolSelect: Locator;
  readonly sideSelect: Locator;
  readonly algorithmSelect: Locator;
  readonly signalStrengthInput: Locator;
  readonly strategyIdInput: Locator;
  readonly reasonInput: Locator;
  readonly executeButton: Locator;
  
  // Results and feedback
  readonly resultMessage: Locator;
  readonly orderIdDisplay: Locator;
  readonly errorMessage: Locator;
  
  // Active orders section
  readonly activeOrdersTable: Locator;
  readonly orderStatusCells: Locator;

  constructor(page: Page) {
    this.page = page;
    
    // Form elements (flexible selectors for different implementations)
    this.symbolSelect = page.locator('select[name="symbol"], #symbol-select');
    this.sideSelect = page.locator('select[name="side"], #side-select');
    this.algorithmSelect = page.locator('select[name="urgency"], #algorithm-select');
    this.signalStrengthInput = page.locator('input[name="signal_strength"], #signal-strength');
    this.strategyIdInput = page.locator('input[name="strategy_id"], #strategy-id');
    this.reasonInput = page.locator('input[name="reason"], textarea[name="reason"], #reason');
    this.executeButton = page.getByRole('button', { name: /execute|submit|place/i });
    
    // Results
    this.resultMessage = page.locator('.result-message, .response, .status-message');
    this.orderIdDisplay = page.locator('.order-id, [data-order-id]');
    this.errorMessage = page.locator('.error, .error-message, .alert-danger');
    
    // Active orders
    this.activeOrdersTable = page.locator('.active-orders, .orders-table, table');
    this.orderStatusCells = page.locator('td[data-status], .order-status');
  }

  async goto() {
    await this.page.goto(this.url, { waitUntil: 'networkidle' });
    await this.waitForLoad();
  }

  async waitForLoad() {
    // Wait for form to be ready
    await expect(this.executeButton).toBeVisible({ timeout: 15000 });
  }

  async placeOrder(params: {
    symbol: string;
    side: 'BUY' | 'SELL';
    algorithm: 'urgent' | 'normal' | 'patient';
    signalStrength: number;
    strategyId?: string;
    reason?: string;
  }) {
    await this.waitForLoad();
    
    // Fill form
    if (await this.symbolSelect.isVisible()) {
      await this.symbolSelect.selectOption(params.symbol);
    }
    
    if (await this.sideSelect.isVisible()) {
      await this.sideSelect.selectOption(params.side);
    }
    
    if (await this.algorithmSelect.isVisible()) {
      await this.algorithmSelect.selectOption(params.algorithm);
    }
    
    if (await this.signalStrengthInput.isVisible()) {
      await this.signalStrengthInput.fill(params.signalStrength.toString());
    }
    
    if (params.strategyId && await this.strategyIdInput.isVisible()) {
      await this.strategyIdInput.fill(params.strategyId);
    }
    
    if (params.reason && await this.reasonInput.isVisible()) {
      await this.reasonInput.fill(params.reason);
    }
    
    // Submit order
    await this.executeButton.click();
    
    // Wait for response
    await expect(this.resultMessage).toBeVisible({ timeout: 15000 });
    
    const result = await this.resultMessage.textContent();
    return result;
  }

  async getOrderId(): Promise<string | null> {
    try {
      const orderIdText = await this.orderIdDisplay.textContent({ timeout: 5000 });
      const orderIdMatch = orderIdText?.match(/ord-[\w-]+/);
      return orderIdMatch ? orderIdMatch[0] : null;
    } catch {
      return null;
    }
  }

  async waitForOrderInActiveList(orderId: string, timeoutMs: number = 30000) {
    const startTime = Date.now();
    
    while (Date.now() - startTime < timeoutMs) {
      const tableContent = await this.activeOrdersTable.textContent();
      if (tableContent?.includes(orderId)) {
        return true;
      }
      await this.page.waitForTimeout(1000);
    }
    
    return false;
  }
}

/**
 * API Helper for backend validation and setup
 */
export class ApiHelper {
  readonly baseUrl: string;

  constructor() {
    this.baseUrl = process.env.TRADING_SERVER_URL || 'http://localhost:8000';
  }

  async getSystemStatus() {
    const response = await axios.get(`${this.baseUrl}/api/status`, { timeout: 10000 });
    return response.data;
  }

  async getActiveOrders() {
    const response = await axios.get(`${this.baseUrl}/api/oms/active-orders`, { timeout: 10000 });
    return response.data;
  }

  async getRiskExposure() {
    const response = await axios.get(`${this.baseUrl}/api/risk/daily-exposure`, { timeout: 10000 });
    return response.data;
  }

  async placeTestOrder(params: {
    symbol: string;
    side: string;
    signal_strength: number;
    urgency: string;
    strategy_id: string;
    reason: string;
  }) {
    const response = await axios.post(`${this.baseUrl}/api/signal`, params, { 
      timeout: 15000,
      headers: { 'Content-Type': 'application/json' }
    });
    return response.data;
  }

  async cancelOrder(orderId: string) {
    const response = await axios.post(`${this.baseUrl}/api/order/${orderId}/cancel`, {}, {
      timeout: 10000
    });
    return response.data;
  }

  async waitForConnection(timeoutMs: number = 30000): Promise<boolean> {
    const startTime = Date.now();
    
    while (Date.now() - startTime < timeoutMs) {
      try {
        await this.getSystemStatus();
        return true;
      } catch {
        await new Promise(resolve => setTimeout(resolve, 1000));
      }
    }
    
    return false;
  }
}

export { expect };