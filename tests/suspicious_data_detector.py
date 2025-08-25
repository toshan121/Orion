#!/usr/bin/env python3
"""
SUSPICIOUS DATA DETECTOR - Zero Tolerance for Fake Data
Automatically fails tests when suspicious/simulated data is detected
"""

import json
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Any, Union
import pymongo


class SuspiciousDataException(Exception):
    """Raised when suspicious/fake data is detected"""
    pass


class SuspiciousDataDetector:
    """
    Centralized detector for suspicious, simulated, or fake data patterns.
    Implements ZERO TOLERANCE policy - fails immediately when issues found.
    """
    
    def __init__(self, mongo_uri: str = "mongodb://admin:gapmining123@localhost:27017/"):
        self.mongo_client = pymongo.MongoClient(mongo_uri)
        self.db = self.mongo_client['orion']
        
        # Hardcoded values that indicate fake data (context-sensitive)
        self.SUSPICIOUS_VALUES = [
            123.45, 999.99,  # Obviously fake test values  
            333.33, 555.55, 777.77,  # Repeating patterns
        ]
        
        # Values that are acceptable in certain contexts
        self.ACCEPTABLE_CONTEXTS = {
            1.0: ['quantity', 'shares', 'amount', 'size'],  # 1 share is normal
            10.0: ['quantity', 'shares', 'amount', 'size'], # 10 shares is normal  
            0.0: ['filled_qty', 'filled_quantity', 'pnl', 'profit'],  # Zero fills/PnL is normal
            100.0: ['percentage', 'percent', 'rate'],  # 100% is normal
        }
        
        # Values that are only suspicious in specific contexts
        self.CONTEXT_SUSPICIOUS = {
            42.0: ['test', 'mock', 'fake'],  # 42 is only suspicious in test contexts
        }
        
        # Text indicators of simulation/fake data
        self.SIMULATION_INDICATORS = [
            "simulated", "simulation", "mock", "fake", 
            "demo", "sandbox", "dev", "debug", "auto_filled",
            "auto-filled", "placeholder", "dummy"
        ]
        
        # Acceptable simulation indicators (paper trading and test strategy names are OK)
        self.ACCEPTABLE_INDICATORS = ["paper", "test"]
        
        # Critical simulation indicators that are NEVER acceptable
        self.CRITICAL_INDICATORS = [
            "simulated", "auto_filled", "auto-filled", "mock", "fake"
        ]
        
        # TCA execution quality indicators that are fake
        self.FAKE_EXECUTION_QUALITIES = [
            "SIMULATED", "AUTO_FILLED", "SIMULATED_FALLBACK", 
            "MOCK", "TEST", "DEMO"
        ]
    
    def assert_no_suspicious_data(self, data: Any, context: str = ""):
        """
        Main assertion function - fails immediately if suspicious data found.
        
        Args:
            data: Any data structure to analyze
            context: Description of what's being tested for error messages
            
        Raises:
            SuspiciousDataException: If ANY suspicious patterns detected
        """
        findings = self._analyze_data_structure(data, context)
        
        if findings:
            error_msg = f"\n🚨 SUSPICIOUS DATA DETECTED IN {context}:\n"
            for i, finding in enumerate(findings, 1):
                error_msg += f"  {i}. {finding}\n"
            error_msg += f"\n❌ TEST FAILED: Zero tolerance for fake/simulated data"
            raise SuspiciousDataException(error_msg)
    
    def validate_order_response(self, order_response: Dict, order_id: str = ""):
        """Validate order response contains no suspicious data"""
        context = f"Order Response {order_id}"
        
        # Check for simulation flags
        if order_response.get('simulated') is True:
            raise SuspiciousDataException(
                f"❌ Order {order_id} marked as simulated: {order_response}"
            )
        
        # Check for suspicious prices
        price = order_response.get('initial_price', 0)
        if price in self.SUSPICIOUS_VALUES:
            raise SuspiciousDataException(
                f"❌ Order {order_id} has suspicious price {price}: likely hardcoded"
            )
        
        # Check for fake fill reasons
        fill_reason = str(order_response.get('fill_reason', '')).lower()
        for indicator in self.SIMULATION_INDICATORS:
            if indicator in fill_reason and indicator not in self.ACCEPTABLE_INDICATORS:
                raise SuspiciousDataException(
                    f"❌ Order {order_id} has simulation fill reason: {fill_reason}"
                )
        
        self.assert_no_suspicious_data(order_response, context)
    
    def validate_tca_authenticity(self, tca_data: Union[Dict, List[Dict]]):
        """Validate TCA data is real market analysis, not simulated"""
        
        if isinstance(tca_data, dict):
            tca_records = [tca_data]
        else:
            tca_records = tca_data if isinstance(tca_data, list) else []
        
        for tca in tca_records:
            order_id = tca.get('order_id', 'unknown')
            
            # Check for simulation flag
            if tca.get('simulated') is True:
                raise SuspiciousDataException(
                    f"❌ TCA for {order_id} is simulated: {tca}"
                )
            
            # Check for fake execution quality
            exec_quality = tca.get('execution_quality', '')
            if exec_quality in self.FAKE_EXECUTION_QUALITIES:
                raise SuspiciousDataException(
                    f"❌ TCA for {order_id} has fake execution quality '{exec_quality}'"
                )
            
            # Check for hardcoded slippage (especially 10.0 bps)
            slippage = tca.get('slippage_bps', 0)
            if slippage == 10.0:
                raise SuspiciousDataException(
                    f"❌ TCA for {order_id} has hardcoded slippage 10.0 bps (auto-filler pattern)"
                )
            
            # Validate TCA has real market context
            required_fields = ['arrival_price', 'fill_price', 'timestamp']
            missing_fields = [f for f in required_fields if f not in tca]
            if missing_fields:
                raise SuspiciousDataException(
                    f"❌ TCA for {order_id} missing real market fields: {missing_fields}"
                )
    
    def validate_no_simulation_artifacts(self, order_id: str):
        """Check MongoDB for any simulation artifacts for this order"""
        
        # Check orders collection
        order = self.db.orders.find_one({'order_id': order_id})
        if order and order.get('simulated') is True:
            raise SuspiciousDataException(
                f"❌ Order {order_id} in MongoDB marked as simulated"
            )
        
        # Check TCA collection
        tca_records = list(self.db.tca_analysis.find({'order_id': order_id}))
        if tca_records:
            self.validate_tca_authenticity(tca_records)
        
        # Check alerts for simulation messages
        alerts = list(self.db.alerts.find({'order_id': order_id}))
        for alert in alerts:
            message = str(alert.get('message', '')).lower()
            if 'simulated' in message or 'auto-filled' in message:
                raise SuspiciousDataException(
                    f"❌ Order {order_id} has simulation alert: {alert['message']}"
                )
    
    def validate_system_integrity(self, system_data: Dict):
        """Comprehensive validation of entire system data"""
        
        # Check each data source
        for data_source, data in system_data.items():
            try:
                self.assert_no_suspicious_data(data, f"System Data: {data_source}")
            except SuspiciousDataException as e:
                # Re-raise with system context
                raise SuspiciousDataException(f"System integrity violation in {data_source}: {str(e)}")
        
        # Additional system-level checks
        self._validate_system_fill_rates()
        self._validate_system_tca_authenticity()
    
    def validate_price_realism(self, symbol: str, price: float, expected_range: tuple = None):
        """Validate price is realistic for the given symbol"""
        
        # Check for obviously fake prices
        if price in self.SUSPICIOUS_VALUES:
            raise SuspiciousDataException(
                f"❌ {symbol} price {price} matches known fake value pattern"
            )
        
        # Check against expected range if provided
        if expected_range:
            min_price, max_price = expected_range
            # Allow 3x multiplier for volatility, but not 10x
            if price < min_price * 0.1 or price > max_price * 3:
                raise SuspiciousDataException(
                    f"❌ {symbol} price ${price} outside realistic range ${min_price}-${max_price}"
                )
        
        # Check decimal precision makes sense (different rules for crypto vs stocks)
        price_str = str(price)
        if '.' in price_str:
            decimal_places = len(price_str.split('.')[1])
            
            # Crypto symbols (ending in USD) can have more decimal places
            if symbol.endswith('USD'):
                # Crypto can have up to 8 decimal places
                if decimal_places > 8:
                    raise SuspiciousDataException(
                        f"❌ {symbol} crypto price ${price} has too many decimals (max 8 for crypto)"
                    )
            else:
                # Regular stocks follow exchange rules
                if price >= 1.0 and decimal_places > 2:
                    raise SuspiciousDataException(
                        f"❌ {symbol} stock price ${price} has too many decimals for exchange rules"
                    )
                elif price < 1.0 and decimal_places > 4:
                    raise SuspiciousDataException(
                        f"❌ {symbol} stock price ${price} has too many decimals for sub-penny rules"
                    )
    
    def assert_production_ready(self):
        """Final assertion that entire system is production-ready"""
        
        print("🔍 Running production-readiness check...")
        
        try:
            # Check for any simulated data in MongoDB
            simulated_orders = self.db.orders.count_documents({'simulated': True})
            if simulated_orders > 0:
                raise SuspiciousDataException(
                    f"❌ Found {simulated_orders} simulated orders in production database"
                )
            
            simulated_tca = self.db.tca_analysis.count_documents({'simulated': True})
            if simulated_tca > 0:
                raise SuspiciousDataException(
                    f"❌ Found {simulated_tca} simulated TCA records in production database"
                )
            
            # Check for hardcoded slippage patterns
            hardcoded_slippage = self.db.tca_analysis.count_documents({'slippage_bps': 10.0})
            if hardcoded_slippage > 0:
                raise SuspiciousDataException(
                    f"❌ Found {hardcoded_slippage} TCA records with hardcoded 10.0 bps slippage"
                )
            
            print("✅ Production readiness check passed")
            
        except Exception as e:
            if isinstance(e, SuspiciousDataException):
                raise
            else:
                raise SuspiciousDataException(f"❌ Production readiness check failed: {e}")
    
    def _analyze_data_structure(self, data: Any, context: str, path: str = "") -> List[str]:
        """Recursively analyze data structure for suspicious patterns"""
        findings = []
        
        if isinstance(data, dict):
            for key, value in data.items():
                current_path = f"{path}.{key}" if path else key
                
                # Check for simulation indicators in keys
                key_lower = key.lower()
                for indicator in self.SIMULATION_INDICATORS:
                    if indicator in key_lower and indicator not in self.ACCEPTABLE_INDICATORS:
                        if value is True or (isinstance(value, str) and indicator in value.lower()):
                            findings.append(f"Simulation indicator in {current_path}: {key}={value}")
                
                # Recursively check values
                findings.extend(self._analyze_data_structure(value, context, current_path))
        
        elif isinstance(data, list):
            for i, item in enumerate(data):
                current_path = f"{path}[{i}]"
                findings.extend(self._analyze_data_structure(item, context, current_path))
        
        elif isinstance(data, (int, float)) and not isinstance(data, bool):
            if data in self.SUSPICIOUS_VALUES:
                findings.append(f"Suspicious numeric value at {path}: {data}")
            elif data in self.CONTEXT_SUSPICIOUS:
                # Check if this value is suspicious in this context
                suspicious_contexts = self.CONTEXT_SUSPICIOUS[data]
                path_lower = path.lower()
                if any(ctx in path_lower for ctx in suspicious_contexts):
                    findings.append(f"Context-suspicious value at {path}: {data}")
            elif data in self.ACCEPTABLE_CONTEXTS:
                # Check if this value is acceptable in this context
                acceptable_contexts = self.ACCEPTABLE_CONTEXTS[data]
                path_lower = path.lower()
                if not any(ctx in path_lower for ctx in acceptable_contexts):
                    # Value found outside acceptable context - might be suspicious
                    # But only flag if it's a commonly faked value (like exactly 10.0 for slippage)
                    if data == 10.0 and ('slippage' in path_lower or 'bps' in path_lower):
                        findings.append(f"Suspicious hardcoded value at {path}: {data} (likely fake slippage)")
        
        elif isinstance(data, str):
            data_lower = data.lower()
            # Check for critical indicators first (never acceptable)
            for indicator in self.CRITICAL_INDICATORS:
                if indicator in data_lower:
                    findings.append(f"CRITICAL simulation indicator at {path}: '{data}'")
            
            # Check for other simulation indicators (some may be acceptable in context)
            for indicator in self.SIMULATION_INDICATORS:
                if indicator in data_lower and indicator not in self.ACCEPTABLE_INDICATORS:
                    # Additional context check - allow "test" in strategy names and IDs
                    if indicator == "test" and ("strategy" in path.lower() or "signal_id" in path.lower()):
                        continue  # This is acceptable
                    findings.append(f"Simulation text at {path}: '{data}'")
        
        return findings
    
    def _validate_system_fill_rates(self):
        """Ensure system has real fills, not just simulated"""
        
        total_orders = self.db.orders.count_documents({'status': 'FILLED'})
        real_orders = self.db.orders.count_documents({
            'status': 'FILLED', 
            'simulated': {'$ne': True}
        })
        
        if total_orders > 0:
            real_fill_rate = (real_orders / total_orders) * 100
            if real_fill_rate < 10:  # Less than 10% real fills is suspicious
                raise SuspiciousDataException(
                    f"❌ System has {real_fill_rate:.1f}% real fills ({real_orders}/{total_orders}) - too much simulation"
                )
    
    def _validate_system_tca_authenticity(self):
        """Ensure TCA system uses real market data"""
        
        fake_tca_count = self.db.tca_analysis.count_documents({
            'execution_quality': {'$in': self.FAKE_EXECUTION_QUALITIES}
        })
        
        if fake_tca_count > 0:
            raise SuspiciousDataException(
                f"❌ Found {fake_tca_count} TCA records with fake execution quality"
            )


# Convenience functions for quick assertions
def assert_no_simulated_data(data: Any, context: str = ""):
    """Quick assertion that data contains no simulated artifacts"""
    detector = SuspiciousDataDetector()
    detector.assert_no_suspicious_data(data, context)


def assert_order_is_real(order_response: Dict, order_id: str = ""):
    """Quick assertion that order response is real, not simulated"""
    detector = SuspiciousDataDetector()
    detector.validate_order_response(order_response, order_id)


def assert_tca_is_real(tca_data: Union[Dict, List[Dict]]):
    """Quick assertion that TCA data is real market analysis"""
    detector = SuspiciousDataDetector()
    detector.validate_tca_authenticity(tca_data)


def assert_production_ready():
    """Quick assertion that entire system is production-ready"""
    detector = SuspiciousDataDetector()
    detector.assert_production_ready()


if __name__ == "__main__":
    # Test the detector itself
    print("🧪 Testing SuspiciousDataDetector...")
    
    detector = SuspiciousDataDetector()
    
    # Test 1: Should pass clean data
    try:
        clean_data = {
            "order_id": "ord-123",
            "price": 175.43,
            "status": "FILLED"
        }
        detector.assert_no_suspicious_data(clean_data, "Clean Data Test")
        print("✅ Clean data test passed")
    except SuspiciousDataException:
        print("❌ Clean data test failed unexpectedly")
    
    # Test 2: Should fail on simulated data
    try:
        suspicious_data = {
            "order_id": "ord-456", 
            "simulated": True,
            "slippage_bps": 10.0
        }
        detector.assert_no_suspicious_data(suspicious_data, "Suspicious Data Test")
        print("❌ Suspicious data test failed - should have detected simulation")
    except SuspiciousDataException as e:
        print(f"✅ Suspicious data test passed - correctly detected: {str(e)[:100]}...")
    
    print("🧪 SuspiciousDataDetector tests completed")