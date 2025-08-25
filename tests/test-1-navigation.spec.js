const { test, expect } = require('@playwright/test');

test('Test 1: Approvals Button Exists', async ({ page }) => {
  await page.goto('http://localhost:8080');
  await page.waitForTimeout(2000);
  
  const approvalsButton = page.locator('button:has-text("⚠️ Approvals")');
  await expect(approvalsButton).toBeVisible();
  
  console.log('✅ Test 1 PASSED: Approvals button exists and is visible');
});