#!/usr/bin/env node

/**
 * Orion Trading System - Playwright Setup Validation
 * Quick validation script to ensure test environment is ready
 */

const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

console.log('🔍 Validating Orion Trading System E2E Test Setup');
console.log('='.repeat(50));

let validationsPassed = 0;
let validationsFailed = 0;

function validate(description, testFunction) {
    process.stdout.write(`${description}... `);
    
    try {
        testFunction();
        console.log('✅');
        validationsPassed++;
    } catch (error) {
        console.log(`❌ ${error.message}`);
        validationsFailed++;
    }
}

// Check Node.js version
validate('Node.js version >= 18', () => {
    const version = process.version;
    const majorVersion = parseInt(version.slice(1).split('.')[0]);
    if (majorVersion < 18) {
        throw new Error(`Node.js 18+ required, found ${version}`);
    }
});

// Check package.json exists
validate('package.json exists', () => {
    if (!fs.existsSync('package.json')) {
        throw new Error('package.json not found');
    }
});

// Check node_modules installed
validate('node_modules installed', () => {
    if (!fs.existsSync('node_modules')) {
        throw new Error('node_modules not found - run npm install');
    }
});

// Check Playwright is installed
validate('Playwright installed', () => {
    try {
        execSync('npx playwright --version', { stdio: 'pipe' });
    } catch (error) {
        throw new Error('Playwright not installed');
    }
});

// Check TypeScript configuration
validate('TypeScript configuration', () => {
    if (!fs.existsSync('tsconfig.json')) {
        throw new Error('tsconfig.json not found');
    }
});

// Check test directories exist
validate('Test directories exist', () => {
    const requiredDirs = [
        'tests/critical-path',
        'tests/features', 
        'tests/error-handling',
        'tests/performance',
        'setup'
    ];
    
    for (const dir of requiredDirs) {
        if (!fs.existsSync(dir)) {
            throw new Error(`Directory ${dir} not found`);
        }
    }
});

// Check test files exist
validate('Test files exist', () => {
    const requiredFiles = [
        'tests/critical-path/order-placement.spec.ts',
        'tests/critical-path/dashboard-updates.spec.ts',
        'tests/features/charts.spec.ts',
        'tests/error-handling/server-failures.spec.ts',
        'tests/performance/load-testing.spec.ts'
    ];
    
    for (const file of requiredFiles) {
        if (!fs.existsSync(file)) {
            throw new Error(`Test file ${file} not found`);
        }
    }
});

// Check fixture files
validate('Fixture files exist', () => {
    const requiredFixtures = [
        'setup/global-setup.ts',
        'setup/global-teardown.ts',
        'setup/test-fixtures.ts'
    ];
    
    for (const fixture of requiredFixtures) {
        if (!fs.existsSync(fixture)) {
            throw new Error(`Fixture ${fixture} not found`);
        }
    }
});

// Test TypeScript compilation
validate('TypeScript compilation', () => {
    try {
        execSync('npx tsc --noEmit', { stdio: 'pipe' });
    } catch (error) {
        throw new Error('TypeScript compilation failed');
    }
});

// Check Playwright configuration
validate('Playwright configuration', () => {
    if (!fs.existsSync('playwright.config.ts')) {
        throw new Error('playwright.config.ts not found');
    }
    
    try {
        execSync('npx playwright test --list', { stdio: 'pipe' });
    } catch (error) {
        throw new Error('Playwright configuration invalid');
    }
});

// Test system connectivity (optional)
validate('System connectivity check', () => {
    try {
        execSync('curl -s --connect-timeout 2 http://localhost:8080/api/status', { stdio: 'pipe' });
    } catch (error) {
        // This is optional - system might not be running
        console.log('ℹ️  (System not running - this is optional)');
        return;
    }
});

console.log('\n' + '='.repeat(50));
console.log(`📊 Validation Summary: ${validationsPassed} passed, ${validationsFailed} failed`);

if (validationsFailed === 0) {
    console.log('🎉 All validations passed! Test environment is ready.');
    console.log('\nNext steps:');
    console.log('1. Start the trading system (complete_trading_server.py)');
    console.log('2. Start the web dashboard (trading_webapp.py)');
    console.log('3. Run tests: npm test');
    console.log('4. Or use setup script: ./setup.sh');
    process.exit(0);
} else {
    console.log('❌ Some validations failed. Please fix the issues above.');
    console.log('\nCommon fixes:');
    console.log('- Run: npm install');
    console.log('- Run: npx playwright install');
    console.log('- Check Node.js version: node --version');
    process.exit(1);
}