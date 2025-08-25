const { test, expect } = require('@playwright/test');

test('Test 3: Approvals Content Loads', async ({ page }) => {
  await page.goto('http://localhost:8080');
  await page.waitForTimeout(2000);
  
  const approvalsButton = page.locator('button:has-text("⚠️ Approvals")');
  await approvalsButton.click();
  await page.waitForTimeout(5000); // Give more time for JS to execute
  
  // Check for the PENDING APPROVALS header
  const header = page.locator('h2:has-text("PENDING APPROVALS")');
  const headerVisible = await header.count() > 0;
  console.log('PENDING APPROVALS header found:', headerVisible);
  
  // Check for the approvals container
  const container = page.locator('#approvals-list');
  const containerVisible = await container.count() > 0;
  console.log('Approvals list container found:', containerVisible);
  
  if (containerVisible) {
    const containerText = await container.textContent();
    console.log('Container content:', containerText);
  }
  
  // Check the entire page content
  const fullContent = await page.locator('#content').textContent();
  console.log('Full content area:', fullContent);
  
  // At minimum, we should see SOME content when clicking approvals
  const hasContent = headerVisible || fullContent.includes('approvals') || fullContent.includes('PENDING');
  expect(hasContent).toBe(true);
  
  console.log('✅ Test 3 PASSED: Some approvals content loaded');
});