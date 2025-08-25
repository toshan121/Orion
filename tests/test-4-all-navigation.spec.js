const { test, expect } = require('@playwright/test');

test('Test 4: All Navigation Buttons Work', async ({ page }) => {
  await page.goto('http://localhost:8080');
  await page.waitForTimeout(2000);
  
  const buttons = [
    { name: 'Dashboard', selector: 'button:has-text("Dashboard")' },
    { name: 'Documentation', selector: 'button:has-text("📖 Documentation")' },
    { name: 'Algo Execution', selector: 'button:has-text("Algo Execution")' },
    { name: 'Approvals', selector: 'button:has-text("⚠️ Approvals")' },
    { name: 'Charts', selector: 'button:has-text("Charts")' },
    { name: 'Alerts', selector: 'button:has-text("Alerts")' },
    { name: 'Risk Settings', selector: 'button:has-text("🛡️ Risk Settings")' }
  ];
  
  for (const button of buttons) {
    console.log(`Testing ${button.name} navigation...`);
    
    const buttonElement = page.locator(button.selector);
    await expect(buttonElement).toBeVisible();
    await buttonElement.click();
    await page.waitForTimeout(2000);
    
    // Check that some content loaded
    const content = await page.locator('#content').textContent();
    const hasContent = content.trim().length > 0;
    
    console.log(`${button.name} - Content loaded: ${hasContent}, Content preview: ${content.substring(0, 50)}...`);
    expect(hasContent).toBe(true);
  }
  
  console.log('✅ Test 4 PASSED: All navigation buttons work and load content');
});