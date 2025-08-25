#!/usr/bin/env python3
"""
ORION MASTER ORCHESTRATOR
Starts and manages all Redis-based services
"""

import sys
import time
import subprocess
import threading
import signal
from typing import List, Dict

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from redis_communication import RedisCommunicator


class OrionMaster:
    """
    Master controller for the Orion trading system
    Manages all services and provides centralized control
    """
    
    def __init__(self):
        self.redis_comm = RedisCommunicator()
        self.services = []
        self.running = True
        
    def start_service(self, name: str, command: List[str]) -> subprocess.Popen:
        """Start a service as a subprocess"""
        print(f"🚀 Starting {name}...")
        
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Give it a moment to start
        time.sleep(1)
        
        if process.poll() is None:
            print(f"   ✅ {name} started (PID: {process.pid})")
            return process
        else:
            print(f"   ❌ {name} failed to start")
            return None
    
    def start_all_services(self):
        """Start all Orion services"""
        print("\n" + "="*60)
        print("🌟 STARTING ORION TRADING SYSTEM")
        print("="*60)
        
        # Clear any kill switch
        self.redis_comm.deactivate_kill_switch()
        print("✅ Kill switch cleared")
        
        # Service definitions
        services_to_start = [
            # OMS - receives signals, creates orders
            {
                'name': 'OMS',
                'command': ['python3', 'services/oms/oms_service.py']
            },
            # Risk Manager - validates orders
            {
                'name': 'Risk Manager',
                'command': ['python3', 'services/risk_manager/risk_manager_redis.py']
            },
            # SOR - routes orders
            {
                'name': 'Smart Order Router',
                'command': ['python3', 'services/sor/sor_redis.py']
            },
            # Broker Gateway - executes orders
            {
                'name': 'Broker Gateway',
                'command': ['python3', 'services/broker_gateway/broker_gateway_redis.py']
            }
        ]
        
        # Start each service
        for service_def in services_to_start:
            process = self.start_service(
                service_def['name'],
                service_def['command']
            )
            
            if process:
                self.services.append({
                    'name': service_def['name'],
                    'process': process
                })
        
        print(f"\n✅ Started {len(self.services)} services")
        
        # Update system status
        self.redis_comm.update_component_status('MASTER', 'ACTIVE', {
            'services_running': len(self.services)
        })
    
    def monitor_services(self):
        """Monitor service health"""
        while self.running:
            time.sleep(5)
            
            # Check each service
            for service in self.services:
                if service['process'].poll() is not None:
                    print(f"⚠️ {service['name']} has stopped!")
                    
            # Check system status
            status = self.redis_comm.get_system_status()
            
            # Update master status
            self.redis_comm.update_component_status('MASTER', 'ACTIVE', {
                'services_running': len(self.services),
                'kill_switch': status['kill_switch']
            })
    
    def send_test_signal(self):
        """Send a test signal through the system"""
        print("\n📮 Sending test signal...")
        
        test_signal = {
            'signal_id': f'test-{time.time()}',
            'strategy_id': 'TEST_STRATEGY',
            'symbol': 'SPY',
            'side': 'BUY',
            'signal_strength': 0.75,
            'order_type_hint': 'LIMIT'
        }
        
        self.redis_comm.publish_event(
            RedisCommunicator.RedisChannels.SIGNALS,
            test_signal
        )
        
        print(f"   ✅ Signal published: {test_signal['signal_id']}")
    
    def activate_kill_switch(self):
        """Activate the emergency kill switch"""
        print("\n🚨 ACTIVATING KILL SWITCH!")
        self.redis_comm.activate_kill_switch("MANUAL_ACTIVATION", "MASTER")
    
    def deactivate_kill_switch(self):
        """Deactivate the kill switch"""
        print("\n✅ Deactivating kill switch")
        self.redis_comm.deactivate_kill_switch()
    
    def get_system_status(self):
        """Get overall system status"""
        status = self.redis_comm.get_system_status()
        
        print("\n" + "="*60)
        print("📊 SYSTEM STATUS")
        print("="*60)
        
        print(f"\n🔴 Kill Switch: {'ACTIVE' if status['kill_switch'] else 'INACTIVE'}")
        
        print("\n📡 Component Status:")
        for component, data in status['components'].items():
            print(f"   • {component}: {data['status']}")
            
        print("\n🏃 Running Services:")
        for service in self.services:
            is_running = service['process'].poll() is None
            status_icon = "✅" if is_running else "❌"
            print(f"   {status_icon} {service['name']} (PID: {service['process'].pid})")
        
        # Get active orders
        active_orders = self.redis_comm.get_active_orders()
        print(f"\n📋 Active Orders: {len(active_orders)}")
        
        # Get daily P&L
        daily_pnl = self.redis_comm.get_daily_pnl()
        print(f"💰 Daily P&L: ${daily_pnl:,.2f}")
    
    def stop_all_services(self):
        """Stop all services gracefully"""
        print("\n🛑 Stopping all services...")
        
        for service in self.services:
            print(f"   Stopping {service['name']}...")
            service['process'].terminate()
            
            # Give it time to shut down gracefully
            try:
                service['process'].wait(timeout=5)
                print(f"   ✅ {service['name']} stopped")
            except subprocess.TimeoutExpired:
                # Force kill if needed
                service['process'].kill()
                print(f"   ⚠️ {service['name']} force killed")
        
        self.running = False
    
    def run_interactive(self):
        """Run in interactive mode"""
        print("\n" + "="*60)
        print("🎮 ORION INTERACTIVE CONTROL")
        print("="*60)
        print("\nCommands:")
        print("  start    - Start all services")
        print("  stop     - Stop all services")
        print("  status   - Show system status")
        print("  test     - Send test signal")
        print("  kill     - Activate kill switch")
        print("  unkill   - Deactivate kill switch")
        print("  quit     - Exit")
        print()
        
        while self.running:
            try:
                command = input("orion> ").strip().lower()
                
                if command == 'start':
                    self.start_all_services()
                elif command == 'stop':
                    self.stop_all_services()
                elif command == 'status':
                    self.get_system_status()
                elif command == 'test':
                    self.send_test_signal()
                elif command == 'kill':
                    self.activate_kill_switch()
                elif command == 'unkill':
                    self.deactivate_kill_switch()
                elif command == 'quit':
                    print("Goodbye!")
                    break
                else:
                    print(f"Unknown command: {command}")
                    
            except KeyboardInterrupt:
                print("\n\nShutting down...")
                break
        
        # Clean shutdown
        self.stop_all_services()


def main():
    """Main entry point"""
    
    # Create master controller
    master = OrionMaster()
    
    # Handle signals
    def signal_handler(sig, frame):
        print("\n\n⚠️ Interrupt received, shutting down...")
        master.stop_all_services()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    # Run interactive mode
    master.run_interactive()


if __name__ == "__main__":
    main()