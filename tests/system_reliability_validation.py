#!/usr/bin/env python3
"""
SYSTEM RELIABILITY VALIDATION - ITERATION #3
Starting with minimal memory tracking test
"""

import psutil

def test_memory_measurement():
    """Basic test: Can we measure memory usage?"""
    process = psutil.Process()
    memory_mb = process.memory_info().rss / 1024 / 1024
    print(f"Current memory usage: {memory_mb:.2f} MB")
    
    if memory_mb <= 0:
        raise AssertionError("Invalid memory measurement")
    
    return memory_mb

if __name__ == "__main__":
    print("⚡ Testing basic memory measurement...")
    try:
        memory = test_memory_measurement()
        print(f"✅ Memory measurement test PASSED: {memory:.2f} MB")
        exit(0)
    except Exception as e:
        print(f"❌ Memory measurement test FAILED: {e}")
        exit(1)