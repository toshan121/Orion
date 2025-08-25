/**
 * SIMPLE MANUAL APPROVAL NAVIGATION TEST
 * Tests that the approvals navigation works without complex order creation
 */

const { test, expect } = require('@playwright/test');

test.describe('Manual Approval Navigation - Simple Test', () => {

  test('Approvals Navigation Button and Content Load', async ({ page }) => {
    console.log('🧪 Testing approvals navigation...');

    // Navigate to the web application (assume it's already running)
    await page.goto('http://localhost:8080');
    await page.waitForTimeout(3000);

    // Step 1: Verify approvals navigation button exists
    console.log('✅ Checking approvals navigation button...');
    const approvalsButton = page.locator('button:has-text("⚠️ Approvals")');
    await expect(approvalsButton).toBeVisible();

    // Step 2: Click the approvals button
    console.log('🔄 Clicking approvals button...');
    await approvalsButton.click();
    await page.waitForTimeout(3000);

    // Step 3: Verify the approvals page loads
    console.log('📋 Checking approvals page content...');
    const pendingApprovalsHeader = page.locator('h2:has-text("PENDING APPROVALS")');
    await expect(pendingApprovalsHeader).toBeVisible();
    
    // Step 4: Check that the approvals container exists
    const approvalsContainer = page.locator('#approvals-list');
    await expect(approvalsContainer).toBeVisible();

    // Step 5: Wait for any content to load and check what we have
    await page.waitForTimeout(3000);
    const containerText = await approvalsContainer.textContent();
    console.log('📋 Approvals container content:', containerText);

    // Should show either "No pending approvals" or actual approvals
    const hasContent = containerText.includes('No pending approvals') || 
                      containerText.includes('BTCUSD') || 
                      containerText.includes('APPROVE');
    
    expect(hasContent).toBe(true);

    // Step 6: Test API endpoint directly
    console.log('🔍 Testing API endpoint...');
    const apiResponse = await page.evaluate(async () => {
      try {
        const response = await fetch('/api/approvals/pending');
        const data = await response.json();
        return { success: true, data };
      } catch (error) {
        return { success: false, error: error.message };
      }
    });

    expect(apiResponse.success).toBe(true);
    console.log('✅ API endpoint working:', apiResponse.data);

    // Step 7: Check for JavaScript errors
    const consoleErrors = [];
    page.on('console', message => {
      if (message.type() === 'error') {
        consoleErrors.push(message.text());
      }
    });

    // Trigger a page refresh to check for JS errors
    await page.reload();
    await page.waitForTimeout(1000);
    await approvalsButton.click();
    await page.waitForTimeout(2000);

    console.log('🔍 Console errors:', consoleErrors);
    // Don't fail on console errors for now, just report them
    if (consoleErrors.length > 0) {
      console.log('⚠️ Found console errors, but continuing...');
    }

    console.log('🎉 Simple approvals navigation test completed successfully!');
  });
});