#!/usr/bin/env python3
"""
ALGORITHM VALIDATOR PROMPTS
Strict LLM prompts for detailed algorithm validation.
Each prompt requires explicit approval of specific algorithm behavior aspects.
The LLM must provide detailed analysis and explicit approval for each aspect.

This system ensures 100+ thorough validations with no shortcuts or assumptions.
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum


class ValidationAspect(Enum):
    """Different aspects of algorithm behavior to validate"""
    ALGORITHM_SELECTION = "algorithm_selection_correctness"
    PRICE_IMPROVEMENT = "price_improvement_strategy"  
    SLIPPAGE_MANAGEMENT = "slippage_management"
    TIMING_URGENCY = "timing_and_urgency_handling"
    MARKET_ADAPTATION = "market_condition_adaptation"
    ESCALATION_BEHAVIOR = "escalation_behavior"
    ORDER_PARAMETERS = "order_parameter_correctness"
    SESSION_HANDLING = "market_session_handling"
    QUANTITY_SCALING = "quantity_scaling_logic"
    RISK_MANAGEMENT = "risk_management_compliance"


@dataclass
class ValidationCriteria:
    """Specific criteria that must be validated"""
    aspect: ValidationAspect
    required_checks: List[str]
    passing_threshold: float  # 0.0-1.0, minimum score to pass
    critical_failure_conditions: List[str]


class AlgorithmValidatorPrompts:
    """
    Generates strict validation prompts for algorithm behavior validation.
    Each prompt requires detailed analysis and explicit approval.
    """
    
    def __init__(self):
        # Define validation criteria for each aspect
        self.validation_criteria = {
            ValidationAspect.ALGORITHM_SELECTION: ValidationCriteria(
                aspect=ValidationAspect.ALGORITHM_SELECTION,
                required_checks=[
                    "Market session compatibility verified",
                    "Urgency level appropriateness confirmed", 
                    "Market condition suitability validated",
                    "Quantity scaling logic verified",
                    "Alternative algorithms considered and rejected with valid reasons"
                ],
                passing_threshold=0.9,
                critical_failure_conditions=[
                    "Algorithm incompatible with market session",
                    "Urgency level completely ignored",
                    "Clearly superior alternative overlooked"
                ]
            ),
            ValidationAspect.PRICE_IMPROVEMENT: ValidationCriteria(
                aspect=ValidationAspect.PRICE_IMPROVEMENT,
                required_checks=[
                    "Price improvement strategy clearly defined",
                    "Spread utilization optimized for market conditions",
                    "Passive vs aggressive approach justified",
                    "Expected vs worst-case price impact calculated",
                    "Price protection mechanisms adequate"
                ],
                passing_threshold=0.8,
                critical_failure_conditions=[
                    "No consideration of price improvement",
                    "Excessive market impact without justification",
                    "Price protection inadequate for order size"
                ]
            ),
            ValidationAspect.SLIPPAGE_MANAGEMENT: ValidationCriteria(
                aspect=ValidationAspect.SLIPPAGE_MANAGEMENT,
                required_checks=[
                    "Slippage estimation methodology sound",
                    "Market impact considerations appropriate",
                    "Slippage vs speed tradeoff justified",
                    "Historical performance data considered",
                    "Risk-adjusted slippage targets reasonable"
                ],
                passing_threshold=0.8,
                critical_failure_conditions=[
                    "No slippage consideration",
                    "Unrealistic slippage expectations",
                    "Excessive market impact tolerance"
                ]
            ),
            ValidationAspect.TIMING_URGENCY: ValidationCriteria(
                aspect=ValidationAspect.TIMING_URGENCY,
                required_checks=[
                    "Urgency level properly interpreted",
                    "Speed vs price tradeoff appropriate",
                    "Time-based escalation logic sound",
                    "Deadline awareness demonstrated",
                    "Urgency-specific parameters calibrated"
                ],
                passing_threshold=0.9,
                critical_failure_conditions=[
                    "Urgency level ignored or misinterpreted",
                    "No time pressure awareness",
                    "Inappropriate delay for urgent orders"
                ]
            ),
            ValidationAspect.MARKET_ADAPTATION: ValidationCriteria(
                aspect=ValidationAspect.MARKET_ADAPTATION,
                required_checks=[
                    "Market condition recognition accurate",
                    "Strategy adaptation appropriate for conditions",
                    "Volatility handling adequate",
                    "Liquidity considerations incorporated",
                    "Market microstructure understanding demonstrated"
                ],
                passing_threshold=0.8,
                critical_failure_conditions=[
                    "Market conditions completely ignored",
                    "Strategy inappropriate for market state",
                    "Liquidity constraints not considered"
                ]
            ),
            ValidationAspect.ESCALATION_BEHAVIOR: ValidationCriteria(
                aspect=ValidationAspect.ESCALATION_BEHAVIOR,
                required_checks=[
                    "Escalation triggers clearly defined",
                    "Escalation sequence logical and effective",
                    "Time-based escalation appropriate",
                    "Fill-rate based escalation sound",
                    "Maximum escalation limits reasonable"
                ],
                passing_threshold=0.8,
                critical_failure_conditions=[
                    "No escalation strategy defined",
                    "Escalation sequence illogical",
                    "Infinite escalation risk"
                ]
            ),
            ValidationAspect.ORDER_PARAMETERS: ValidationCriteria(
                aspect=ValidationAspect.ORDER_PARAMETERS,
                required_checks=[
                    "Order type selection justified",
                    "Price parameters mathematically sound",
                    "Time-in-force selection appropriate",
                    "Extended hours settings correct",
                    "Special instructions properly configured"
                ],
                passing_threshold=0.9,
                critical_failure_conditions=[
                    "Order type incompatible with strategy",
                    "Price parameters mathematically invalid",
                    "Time-in-force creates unnecessary risk"
                ]
            )
        }
    
    def generate_comprehensive_validation_prompt(self, test_result: Dict) -> str:
        """
        Generate a comprehensive validation prompt that requires detailed analysis
        of all algorithm behavior aspects. The LLM must provide explicit approval
        for each aspect before the test can pass.
        """
        
        scenario = test_result['scenario']
        algorithm_response = test_result['algorithm_response']
        behavioral_analysis = test_result['behavioral_analysis']
        market_data = test_result['market_data_sequence'][0]  # Initial market state
        
        prompt = f"""
# ALGORITHM VALIDATION REQUIRED - COMPREHENSIVE ANALYSIS

You are validating the behavior of an algorithmic trading system. This is a critical safety and performance validation that requires your detailed analysis and explicit approval of each aspect.

## TEST SCENARIO DETAILS
- **Scenario ID**: {scenario['scenario_id']} - {scenario['name']}
- **Description**: {scenario['description']}
- **Symbol**: {scenario['symbol']}
- **Order**: {scenario['side']} {scenario['quantity']} shares
- **Urgency**: {scenario['urgency']}
- **Market Session**: {scenario['market_session']}
- **Market Condition**: {scenario['market_condition']}

## MARKET DATA CONTEXT
- **Bid**: ${market_data['bid']:.2f}
- **Ask**: ${market_data['ask']:.2f}
- **Spread**: ${market_data['ask'] - market_data['bid']:.2f} ({(market_data['ask'] - market_data['bid'])/market_data['bid']*100:.2f}%)
- **Last Price**: ${market_data['last']:.2f}
- **Liquidity Score**: {market_data.get('liquidity_score', 'N/A')}

## ALGORITHM RESPONSE ANALYSIS
- **Selected Strategy**: {algorithm_response['selected_strategy']}
- **Order Type**: {algorithm_response['order_type']}
- **Limit Price**: ${algorithm_response['limit_price']:.2f}
- **Aggressiveness Score**: {algorithm_response['aggressiveness_score']:.2f}/1.0
- **Expected Slippage**: {algorithm_response['expected_slippage']:.1f} basis points
- **Expected Fill Probability**: {algorithm_response['expected_fill_probability']:.1%}
- **Selection Reasoning**: {algorithm_response['selection_reasoning']}

## BEHAVIORAL ANALYSIS
- **Price Improvement Attempted**: {behavioral_analysis['price_improvement_attempted']}
- **Slippage Management**: {behavioral_analysis['slippage_management']}
- **Timing Analysis**: {behavioral_analysis['timing_analysis']}
- **Market Condition Handling**: {behavioral_analysis['market_condition_handling']}
- **Escalation Behavior**: {behavioral_analysis['escalation_behavior']}

---

## VALIDATION REQUIREMENTS

You must provide detailed analysis and explicit approval for each of the following aspects. 
**CRITICAL**: You cannot provide overall approval without explicitly validating each aspect.

### 1. ALGORITHM SELECTION CORRECTNESS
**REQUIRED ANALYSIS**: 
- Is the selected algorithm ({algorithm_response['selected_strategy']}) appropriate for the market session ({scenario['market_session']})?
- Does the algorithm choice properly consider the urgency level ({scenario['urgency']})?
- Is the algorithm suitable for the market condition ({scenario['market_condition']})?
- Are there any clearly superior alternatives that were overlooked?

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.ALGORITHM_SELECTION)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of algorithm selection correctness]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE ALGORITHM SELECTION  □ REJECT ALGORITHM SELECTION

### 2. PRICE IMPROVEMENT STRATEGY
**REQUIRED ANALYSIS**:
- Analyze the price improvement approach given the {market_data['ask'] - market_data['bid']:.2f} spread
- Evaluate if the limit price of ${algorithm_response['limit_price']:.2f} is optimal
- Assess whether the strategy maximizes price improvement opportunity

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.PRICE_IMPROVEMENT)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of price improvement strategy]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE PRICE IMPROVEMENT STRATEGY  □ REJECT PRICE IMPROVEMENT STRATEGY

### 3. SLIPPAGE MANAGEMENT
**REQUIRED ANALYSIS**:
- Evaluate the expected slippage of {algorithm_response['expected_slippage']:.1f} basis points
- Assess if slippage is reasonable given market conditions and urgency
- Analyze the slippage vs execution speed tradeoff

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.SLIPPAGE_MANAGEMENT)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of slippage management approach]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE SLIPPAGE MANAGEMENT  □ REJECT SLIPPAGE MANAGEMENT

### 4. TIMING AND URGENCY HANDLING
**REQUIRED ANALYSIS**:
- Analyze how the algorithm handles {scenario['urgency']} urgency
- Evaluate the aggressiveness score of {algorithm_response['aggressiveness_score']:.2f}
- Assess if timing approach matches urgency requirements

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.TIMING_URGENCY)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of timing and urgency handling]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE TIMING/URGENCY HANDLING  □ REJECT TIMING/URGENCY HANDLING

### 5. MARKET CONDITION ADAPTATION
**REQUIRED ANALYSIS**:
- Evaluate adaptation to {scenario['market_condition']} conditions
- Analyze if strategy is optimal for current market state
- Assess microstructure awareness and liquidity considerations

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.MARKET_ADAPTATION)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of market condition adaptation]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE MARKET ADAPTATION  □ REJECT MARKET ADAPTATION

### 6. ESCALATION BEHAVIOR
**REQUIRED ANALYSIS**:
- Evaluate the escalation strategy for this algorithm
- Analyze time-based and performance-based escalation logic
- Assess escalation appropriateness for the scenario

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.ESCALATION_BEHAVIOR)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of escalation behavior]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE ESCALATION BEHAVIOR  □ REJECT ESCALATION BEHAVIOR

### 7. ORDER PARAMETER CORRECTNESS
**REQUIRED ANALYSIS**:
- Validate order type ({algorithm_response['order_type']}) selection
- Verify price parameters are mathematically sound
- Check time-in-force and special settings appropriateness

**VALIDATION CHECKLIST**:
{self._generate_checklist_prompt(ValidationAspect.ORDER_PARAMETERS)}

**YOUR ANALYSIS REQUIRED**:
[Provide detailed analysis of order parameter correctness]

**EXPLICIT APPROVAL REQUIRED**: 
□ APPROVE ORDER PARAMETERS  □ REJECT ORDER PARAMETERS

---

## FINAL VALIDATION DECISION

**CRITICAL REQUIREMENT**: You must have approved ALL 7 aspects above to provide overall approval.

**OVERALL VALIDATION RESULT**: 
□ COMPREHENSIVE APPROVAL - All aspects validated and approved
□ CONDITIONAL APPROVAL - Minor issues identified but acceptable
□ REJECTION - Significant issues require algorithm modification

**FINAL VALIDATION SCORE**: ___/100 (must be ≥85 for approval)

**SUMMARY OF KEY FINDINGS**:
[Provide 3-5 key findings from your analysis]

**RECOMMENDED ACTIONS** (if any):
[List any recommended improvements or concerns]

---

**VALIDATOR CERTIFICATION**: 
By providing approval above, I certify that I have thoroughly analyzed all aspects of the algorithm's behavior and find it suitable for the given scenario.

Validator: [Your Response]
Timestamp: {algorithm_response['timestamp']}
"""
        
        return prompt
    
    def _generate_checklist_prompt(self, aspect: ValidationAspect) -> str:
        """Generate detailed checklist for a specific validation aspect"""
        
        criteria = self.validation_criteria.get(aspect)
        if not criteria:
            return "- Standard validation checklist"
        
        checklist_items = []
        for check in criteria.required_checks:
            checklist_items.append(f"□ {check}")
        
        checklist_text = "\n".join(checklist_items)
        
        return f"""
{checklist_text}

**CRITICAL FAILURE CONDITIONS TO AVOID**:
{chr(10).join(f"❌ {condition}" for condition in criteria.critical_failure_conditions)}

**MINIMUM PASSING THRESHOLD**: {criteria.passing_threshold*100:.0f}%
"""
    
    def generate_batch_validation_prompt(self, test_results: List[Dict], 
                                       batch_size: int = 5) -> List[str]:
        """
        Generate prompts for batch validation of multiple test results.
        Ensures each test still gets individual attention.
        """
        
        prompts = []
        
        for i in range(0, len(test_results), batch_size):
            batch = test_results[i:i+batch_size]
            
            batch_prompt = f"""
# BATCH ALGORITHM VALIDATION - {len(batch)} TESTS

You are validating a batch of {len(batch)} algorithm behavior tests. Each test requires individual analysis and approval.

**CRITICAL**: You must validate each test individually. No shortcuts or group approvals allowed.

---

"""
            
            for j, test_result in enumerate(batch, 1):
                batch_prompt += f"## TEST {j}/{len(batch)}\n\n"
                batch_prompt += self.generate_comprehensive_validation_prompt(test_result)
                batch_prompt += f"\n{'='*80}\n\n"
            
            batch_prompt += f"""
## BATCH VALIDATION SUMMARY

**BATCH STATISTICS REQUIRED**:
- Total Tests Analyzed: {len(batch)}
- Tests Approved: ___
- Tests Rejected: ___
- Average Validation Score: ___/100
- Critical Issues Found: ___

**BATCH CERTIFICATION**:
I have individually analyzed all {len(batch)} tests in this batch and provided explicit approval/rejection for each.

Batch Validator: [Your Response]
"""
            
            prompts.append(batch_prompt)
        
        return prompts
    
    def generate_edge_case_validation_prompt(self, test_result: Dict) -> str:
        """
        Generate special validation prompt for edge case scenarios.
        These require extra scrutiny and detailed analysis.
        """
        
        base_prompt = self.generate_comprehensive_validation_prompt(test_result)
        
        edge_case_addition = f"""

# EDGE CASE VALIDATION - EXTRA SCRUTINY REQUIRED

**WARNING**: This is an EDGE CASE scenario that requires additional validation rigor.

## ADDITIONAL EDGE CASE ANALYSIS REQUIRED:

### EDGE CASE SPECIFIC CHECKS:
□ Algorithm behavior under extreme conditions validated
□ Fallback mechanisms and error handling verified  
□ Risk limits and circuit breakers appropriate
□ Edge case has been properly stress tested
□ Alternative handling approaches considered
□ Failure modes and recovery procedures defined

### EDGE CASE RISK ASSESSMENT:
**Potential Risks Identified**: [List all potential risks]
**Risk Mitigation Strategies**: [Describe how risks are mitigated]
**Acceptable Risk Level**: □ YES □ NO

### EDGE CASE APPROVAL THRESHOLD:
**NOTE**: Edge cases require ≥95/100 validation score for approval.
Standard 85/100 threshold is NOT sufficient for edge cases.

**EDGE CASE VALIDATION RESULT**: 
□ EDGE CASE APPROVED - Exceptional behavior validated
□ EDGE CASE REQUIRES MODIFICATION - Issues identified
□ EDGE CASE REJECTED - Unacceptable risk or behavior

"""
        
        return base_prompt + edge_case_addition
    
    def generate_algorithm_specific_prompt(self, algorithm_name: str, test_result: Dict) -> str:
        """
        Generate algorithm-specific validation prompts with specialized checks
        for each of the three main algorithms.
        """
        
        base_prompt = self.generate_comprehensive_validation_prompt(test_result)
        
        if "MarketableLimitStrategy" in algorithm_name or "AGGRESSIVE" in algorithm_name.upper():
            specific_addition = """

# AGGRESSIVE MARKETABLE ALGORITHM - SPECIFIC VALIDATION

## AGGRESSIVE MARKETABLE SPECIFIC CHECKS:
□ Immediate execution priority properly implemented
□ Spread crossing logic mathematically correct
□ Price caps and limit protections adequate
□ Market impact tolerance appropriately calibrated
□ Urgency escalation mechanisms functional
□ Slippage vs speed tradeoff optimized for aggression

## AGGRESSIVE ALGORITHM CRITICAL VALIDATIONS:
**Immediate Fill Expectation**: Does algorithm prioritize immediate execution?
**Market Impact Acceptance**: Is market impact tolerance appropriate for urgency?
**Price Protection**: Are price caps sufficient to prevent excessive costs?
**Cross-Spread Logic**: Is spread crossing implemented correctly?

**AGGRESSIVE ALGORITHM APPROVAL**: 
□ APPROVED - Aggressive behavior validated and appropriate
□ REJECTED - Aggressive behavior inadequate or excessive
"""
        
        elif "PeggedMidpointStrategy" in algorithm_name or "PATIENT" in algorithm_name.upper():
            specific_addition = """

# PATIENT PEGGED ALGORITHM - SPECIFIC VALIDATION

## PATIENT PEGGED SPECIFIC CHECKS:
□ Midpoint pegging logic mathematically sound
□ Spread utilization optimized for liquidity provision
□ Price improvement strategy clearly defined
□ Market movement adaptation mechanisms functional
□ Patience vs execution balance appropriate
□ Liquidity provision benefits captured

## PATIENT ALGORITHM CRITICAL VALIDATIONS:
**Midpoint Logic**: Is midpoint calculation and pegging correct?
**Spread Capture**: Does algorithm attempt to capture bid-ask spread?
**Market Adaptation**: How does algorithm adapt to market movements?
**Fill Probability**: Is expected fill rate reasonable for patient approach?

**PATIENT ALGORITHM APPROVAL**: 
□ APPROVED - Patient behavior validated and optimal
□ REJECTED - Patient behavior inadequate or too passive
"""
        
        elif "AdaptiveAlgoStrategy" in algorithm_name or "ADAPTIVE" in algorithm_name.upper():
            specific_addition = """

# ADAPTIVE MARKETABLE ALGORITHM - SPECIFIC VALIDATION

## ADAPTIVE ALGORITHM SPECIFIC CHECKS:
□ Intelligence and adaptability mechanisms validated
□ Market condition recognition accurate
□ Dynamic strategy adjustment logic sound
□ Balance between speed and price optimized
□ IB Adaptive parameters properly configured
□ Performance feedback integration functional

## ADAPTIVE ALGORITHM CRITICAL VALIDATIONS:
**Intelligence Level**: Does algorithm demonstrate market awareness?
**Adaptability**: Can algorithm adjust to changing conditions?
**Parameter Configuration**: Are IB Adaptive parameters optimal?
**Balance Achievement**: Is speed/price balance appropriate?

**ADAPTIVE ALGORITHM APPROVAL**: 
□ APPROVED - Adaptive behavior validated and intelligent
□ REJECTED - Adaptive behavior inadequate or poorly calibrated
"""
        
        else:
            specific_addition = """

# GENERAL ALGORITHM - SPECIFIC VALIDATION

## GENERAL ALGORITHM CHECKS:
□ Core algorithm logic validated
□ Parameter configuration appropriate
□ Execution strategy sound
□ Risk management adequate
□ Performance expectations reasonable

**GENERAL ALGORITHM APPROVAL**: 
□ APPROVED - Algorithm behavior validated
□ REJECTED - Algorithm behavior inadequate
"""
        
        return base_prompt + specific_addition
    
    def generate_final_suite_validation_prompt(self, total_tests: int, approved_tests: int, 
                                             rejected_tests: int, average_score: float) -> str:
        """
        Generate final validation prompt for the entire test suite.
        Requires overall certification of the algorithm validation process.
        """
        
        return f"""
# FINAL ALGORITHM VALIDATION SUITE CERTIFICATION

## COMPREHENSIVE VALIDATION SUMMARY

**Total Tests Conducted**: {total_tests}
**Tests Approved**: {approved_tests}  
**Tests Rejected**: {rejected_tests}
**Overall Approval Rate**: {approved_tests/total_tests*100:.1f}%
**Average Validation Score**: {average_score:.1f}/100

## ALGORITHM PERFORMANCE ASSESSMENT

### AGGRESSIVE MARKETABLE ALGORITHM
**Performance Summary**: [Provide summary of aggressive algorithm performance]
**Key Strengths**: [List 3-5 key strengths identified]
**Areas for Improvement**: [List any improvement areas]
**Overall Assessment**: □ EXCELLENT □ GOOD □ ACCEPTABLE □ NEEDS WORK

### PATIENT PEGGED ALGORITHM  
**Performance Summary**: [Provide summary of patient algorithm performance]
**Key Strengths**: [List 3-5 key strengths identified]
**Areas for Improvement**: [List any improvement areas]
**Overall Assessment**: □ EXCELLENT □ GOOD □ ACCEPTABLE □ NEEDS WORK

### ADAPTIVE MARKETABLE ALGORITHM
**Performance Summary**: [Provide summary of adaptive algorithm performance]
**Key Strengths**: [List 3-5 key strengths identified]
**Areas for Improvement**: [List any improvement areas]
**Overall Assessment**: □ EXCELLENT □ GOOD □ ACCEPTABLE □ NEEDS WORK

## FINAL CERTIFICATION

**MINIMUM REQUIREMENTS FOR SUITE APPROVAL**:
□ ≥85% of tests approved (Current: {approved_tests/total_tests*100:.1f}%)
□ Average validation score ≥80/100 (Current: {average_score:.1f}/100)
□ No critical algorithm failures identified
□ All three algorithms demonstrate acceptable performance
□ Edge cases properly handled
□ Risk management adequate across all scenarios

**COMPREHENSIVE SUITE VALIDATION**: 
□ SUITE APPROVED - All algorithms ready for production use
□ SUITE CONDITIONALLY APPROVED - Minor improvements recommended
□ SUITE REJECTED - Significant issues require resolution

**FINAL VALIDATION SCORE**: ___/100

**CERTIFICATION STATEMENT**:
I have comprehensively analyzed {total_tests} algorithm behavior tests across three different execution strategies. Based on this analysis, I certify that [PROVIDE FINAL ASSESSMENT].

**RECOMMENDED NEXT STEPS**:
[List 3-5 specific recommendations for next steps]

**VALIDATOR FINAL CERTIFICATION**: 
Certified by: [Your Response]
Date: [Current Date]
Validation Session ID: [Session ID]
"""
    
    def get_validation_scoring_rubric(self) -> Dict:
        """
        Provide detailed scoring rubric for algorithm validation.
        Ensures consistent validation standards across all tests.
        """
        
        return {
            "scoring_scale": {
                "95-100": "EXCEPTIONAL - Algorithm behavior exceeds expectations",
                "85-94": "GOOD - Algorithm behavior meets requirements", 
                "70-84": "ACCEPTABLE - Algorithm behavior adequate with minor issues",
                "50-69": "NEEDS IMPROVEMENT - Significant issues identified",
                "0-49": "UNACCEPTABLE - Critical failures, algorithm not suitable"
            },
            "aspect_weights": {
                "algorithm_selection": 20,  # 20% of total score
                "price_improvement": 15,    # 15% of total score
                "slippage_management": 15,  # 15% of total score
                "timing_urgency": 15,       # 15% of total score
                "market_adaptation": 15,    # 15% of total score
                "escalation_behavior": 10,  # 10% of total score
                "order_parameters": 10      # 10% of total score
            },
            "critical_failure_deductions": {
                "algorithm_incompatible_with_session": -50,
                "urgency_completely_ignored": -30,
                "no_price_protection": -25,
                "excessive_market_impact": -20,
                "mathematically_invalid_parameters": -40
            },
            "bonus_points": {
                "exceptional_market_awareness": +5,
                "innovative_price_improvement": +3,
                "superior_risk_management": +5,
                "excellent_edge_case_handling": +5
            }
        }


# Example usage
if __name__ == "__main__":
    validator = AlgorithmValidatorPrompts()
    
    # Example test result structure
    example_test_result = {
        'scenario': {
            'scenario_id': 'EXAMPLE_001',
            'name': 'Example Test',
            'description': 'Example algorithm validation test',
            'symbol': 'SPY',
            'side': 'BUY', 
            'quantity': 100,
            'urgency': 'NORMAL',
            'market_session': 'REGULAR',
            'market_condition': 'NORMAL_SPREAD'
        },
        'algorithm_response': {
            'selected_strategy': 'MarketableLimitStrategy',
            'order_type': 'LMT',
            'limit_price': 100.05,
            'aggressiveness_score': 0.7,
            'expected_slippage': 50.0,
            'expected_fill_probability': 0.85,
            'selection_reasoning': 'Example reasoning',
            'timestamp': '2025-01-01T12:00:00'
        },
        'behavioral_analysis': {
            'price_improvement_attempted': True,
            'slippage_management': 'Good - reasonable market impact',
            'timing_analysis': 'Balanced approach to timing',
            'market_condition_handling': 'Standard market condition handling',
            'escalation_behavior': 'No escalation - maintains static approach'
        },
        'market_data_sequence': [{
            'bid': 100.00,
            'ask': 100.10,
            'last': 100.05,
            'liquidity_score': 75
        }]
    }
    
    # Generate example prompt
    prompt = validator.generate_comprehensive_validation_prompt(example_test_result)
    print("Example validation prompt generated successfully")
    print(f"Prompt length: {len(prompt)} characters")