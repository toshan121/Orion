#!/usr/bin/env node

/**
 * COMPREHENSIVE MANUAL APPROVAL SYSTEM TEST
 * Uses npx playwright to test the complete approval workflow
 * Tests the REAL production system with NO mocks or fakes
 */

const { chromium } = require('playwright');

async function runComprehensiveApprovalsTest() {
    console.log('🔍 STARTING COMPREHENSIVE APPROVAL SYSTEM TEST');
    console.log('=' + '='.repeat(59));
    
    const browser = await chromium.launch({ 
        headless: true,  // Headless mode for stability
        slowMo: 500      // Moderate slowdown
    });
    
    const page = await browser.newPage();
    
    // Enable console logging
    page.on('console', msg => console.log('BROWSER LOG:', msg.text()));
    page.on('pageerror', error => console.log('BROWSER ERROR:', error));
    
    try {
        console.log('📱 Step 1: Navigate to webapp and verify servers are running');
        await page.goto('http://localhost:8080');
        await page.waitForTimeout(2000);
        
        // Check server status
        const serverStatus = await page.textContent('#server-status');
        console.log('Server Status:', serverStatus);
        
        if (!serverStatus.includes('ONLINE')) {
            throw new Error('❌ Server is not online!');
        }
        
        console.log('✅ Webapp is running and connected to trading server');
        
        console.log('📱 Step 2: Test approvals button navigation');
        const approvalsButton = page.locator('button:has-text("⚠️ Approvals")');
        await approvalsButton.waitFor({ state: 'visible' });
        
        console.log('✅ Approvals button is visible');
        
        // Click the button
        await approvalsButton.click();
        await page.waitForTimeout(2000);
        
        console.log('📱 Step 3: Verify approvals content loads');
        const contentDiv = page.locator('#content');
        const contentText = await contentDiv.textContent();
        
        console.log('Content after clicking approvals:', contentText.substring(0, 200) + '...');
        
        // Check if we have the expected approval content
        const hasPendingApprovals = contentText.includes('PENDING APPROVALS');
        const hasApprovalsContainer = contentText.includes('approvals-container');
        
        console.log('Has "PENDING APPROVALS":', hasPendingApprovals);
        console.log('Has approvals container:', hasApprovalsContainer);
        
        if (!hasPendingApprovals && !hasApprovalsContainer) {
            console.log('❌ ISSUE FOUND: Approvals content not loading properly');
            
            // Debug: Check if loadApprovals function exists
            const loadApprovalsFunctionExists = await page.evaluate(() => {
                return typeof window.loadApprovals === 'function';
            });
            
            console.log('loadApprovals function exists:', loadApprovalsFunctionExists);
            
            // Debug: Check what showPage does
            const showPageFunctionExists = await page.evaluate(() => {
                return typeof window.showPage === 'function';
            });
            
            console.log('showPage function exists:', showPageFunctionExists);
            
            // Manual call to loadApprovals
            if (loadApprovalsFunctionExists) {
                console.log('📱 Manually calling loadApprovals()');
                const manualResult = await page.evaluate(async () => {
                    try {
                        const result = await window.loadApprovals();
                        document.getElementById('content').innerHTML = result;
                        return 'SUCCESS: ' + result.substring(0, 100);
                    } catch (error) {
                        return 'ERROR: ' + error.message;
                    }
                });
                
                console.log('Manual loadApprovals result:', manualResult);
                
                // Check content again
                await page.waitForTimeout(1000);
                const newContentText = await contentDiv.textContent();
                console.log('Content after manual load:', newContentText.substring(0, 200) + '...');
                
                if (newContentText.includes('PENDING APPROVALS')) {
                    console.log('✅ Manual loading worked - there\'s a bug in the navigation logic');
                } else {
                    console.log('❌ Even manual loading failed - deeper issue in loadApprovals()');
                }
            }
        }
        
        console.log('📱 Step 4: Create a test order that requires approval');
        // First, let's send a signal that should trigger approval
        const testSignal = {
            symbol: 'BTCUSD',
            side: 'BUY', 
            signal_strength: 0.8,
            urgency: 'normal',
            strategy_id: 'test_approval_workflow',
            reason: 'Testing manual approval system'
        };
        
        console.log('Sending test signal:', testSignal);
        
        const signalResponse = await page.evaluate(async (signal) => {
            try {
                const response = await fetch('/api/execute-algo', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(signal)
                });
                return await response.json();
            } catch (error) {
                return { error: error.message };
            }
        }, testSignal);
        
        console.log('Signal response:', signalResponse);
        
        console.log('📱 Step 5: Check if approval was created');
        await page.waitForTimeout(3000); // Give system time to process
        
        // Refresh approvals content
        if (await page.evaluate(() => typeof window.loadApprovals === 'function')) {
            await page.evaluate(async () => {
                const approvalsHtml = await window.loadApprovals();
                document.getElementById('content').innerHTML = approvalsHtml;
            });
            
            // Wait for the JavaScript to execute
            await page.waitForTimeout(2000);
        }
        
        // Check for pending approvals now
        const updatedContentText = await contentDiv.textContent();
        console.log('Updated content after signal:', updatedContentText.substring(0, 400));
        
        const approvalsList = page.locator('#approvals-list');
        const approvalsListText = await approvalsList.textContent().catch(() => 'NOT FOUND');
        console.log('Approvals list content:', approvalsListText);
        
        console.log('📱 Step 6: Test API endpoints directly');
        
        // Test pending approvals API
        const pendingApprovals = await page.evaluate(async () => {
            const response = await fetch('/api/approvals/pending');
            return await response.json();
        });
        
        console.log('Pending approvals from API:', pendingApprovals);
        
        if (pendingApprovals.approvals && pendingApprovals.approvals.length > 0) {
            console.log('✅ Found pending approvals! Testing approve/disapprove');
            
            const approvalId = pendingApprovals.approvals[0]._id;
            
            // Test approve functionality
            const approveResult = await page.evaluate(async (id) => {
                const response = await fetch(`/api/approvals/${id}/approve`, {
                    method: 'POST'
                });
                return await response.json();
            }, approvalId);
            
            console.log('Approve result:', approveResult);
            
            if (approveResult.success) {
                console.log('✅ Approval functionality working!');
            } else {
                console.log('❌ Approval failed:', approveResult);
            }
        } else {
            console.log('⚠️ No pending approvals found - check if MANUAL_APPROVE is enabled');
        }
        
        console.log('📱 Step 7: Comprehensive bug report');
        
        // Final diagnosis
        console.log('\n🐛 BUG ANALYSIS SUMMARY:');
        console.log('=' + '='.repeat(29));
        
        const finalContentText = await contentDiv.textContent();
        const hasFinalPendingApprovals = finalContentText.includes('PENDING APPROVALS');
        
        if (!hasFinalPendingApprovals) {
            console.log('❌ BUG CONFIRMED: Approvals navigation fails content assertion');
            console.log('Root cause: loadApprovals() function not properly executing in showPage()');
            
            // Check the actual showPage implementation
            const showPageCode = await page.evaluate(() => {
                return window.showPage.toString();
            });
            
            console.log('showPage function code:', showPageCode);
            
            const loadPageContentCode = await page.evaluate(() => {
                return window.loadPageContent ? window.loadPageContent.toString() : 'NOT FOUND';
            });
            
            console.log('loadPageContent function code:', loadPageContentCode.substring(0, 500));
        } else {
            console.log('✅ Approvals content is loading correctly');
        }
        
        console.log('\n🔧 FIXES NEEDED:');
        console.log('1. Fix navigation logic in showPage() or loadPageContent()');
        console.log('2. Ensure loadApprovals() executes properly when button is clicked');
        console.log('3. Verify fetchPendingApprovals() JavaScript executes in loaded content');
        console.log('4. Test approve/disapprove button functionality');
        
        console.log('\n✅ TEST COMPLETED - See analysis above');
        
    } catch (error) {
        console.error('❌ TEST FAILED:', error.message);
        console.error(error.stack);
    } finally {
        await browser.close();
    }
}

// Run the test
if (require.main === module) {
    runComprehensiveApprovalsTest()
        .then(() => {
            console.log('🎯 Test execution completed');
            process.exit(0);
        })
        .catch(error => {
            console.error('💥 Test failed:', error);
            process.exit(1);
        });
}

module.exports = { runComprehensiveApprovalsTest };