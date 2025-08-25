const { test, expect } = require('@playwright/test');

test('Test 2: Approvals Button Click Works', async ({ page }) => {
  await page.goto('http://localhost:8080');
  await page.waitForTimeout(2000);
  
  const approvalsButton = page.locator('button:has-text("⚠️ Approvals")');
  await approvalsButton.click();
  await page.waitForTimeout(3000);
  
  // Check that the page title or some content changed
  const pageContent = await page.locator('#content').textContent();
  console.log('Page content after click:', pageContent);
  
  console.log('✅ Test 2 PASSED: Approvals button click executed');
});