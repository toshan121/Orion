# Verify Task Status

Perform comprehensive verification of task completion and system status. Cross-check reported status against actual implementation and test results.

## Instructions

### 1. **Current Status Assessment**
- Run `git status` to check for uncommitted changes
- Run `git log --oneline -5` to see recent commits
- Check if there are any pending pull requests or branches
- Verify the current branch is in expected state

### 2. **Build and Test Verification**
- Run the project build command (check CLAUDE.md for specific commands)
- Execute all test suites: unit tests, integration tests, and e2e tests
- Check test coverage reports
- Verify linting and code quality checks pass
- Run type checking if applicable

### 3. **Functional Verification**
- Check that all main features are working as expected
- Verify API endpoints are responding correctly (if applicable)
- Test critical user workflows
- Check database migrations are applied (if applicable)
- Verify environment configurations are correct

### 4. **Dependency and Security Check**
- Run security audit on dependencies
- Check for outdated packages
- Verify all required environment variables are set
- Check for any security vulnerabilities

### 5. **Deployment Readiness**
- Verify production build works
- Check deployment configuration files
- Ensure documentation is up to date
- Verify changelog is updated with recent changes

### 6. **Cross-Reference with Claims**
If arguments are provided (e.g., `/verify-status "feature X is complete"`), specifically verify:
- The claimed feature exists and works
- All related tests pass
- Documentation reflects the changes
- No breaking changes were introduced

## Output Format

Provide a structured report with:
- ✅ **VERIFIED**: Items that are confirmed working
- ❌ **FAILED**: Items that don't work or are missing  
- ⚠️ **WARNING**: Items that need attention
- 📋 **SUMMARY**: Overall status and next steps

Include specific evidence for each claim (command outputs, test results, etc.)

## Notes
- Use the `!` prefix to execute bash commands and include output in context
- Cross-check against project's CLAUDE.md for specific verification steps
- Be thorough but efficient - focus on critical paths first
- If issues are found, provide actionable recommendations
