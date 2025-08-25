#!/usr/bin/env python3
"""
EVENT COORDINATOR
Centralized event system using Redis pub/sub
Single source of truth for all order events, status updates, and callbacks
Prevents the async mess of multiple systems checking orders
"""

import sys
import os
import json
import time
import threading
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from enum import Enum

sys.path.append('/Users/toshan/PycharmProjects/Orion')

import pymongo
import redis


class EventType(Enum):
    """All possible events in the system"""
    # Order events
    ORDER_PLACED = "order_placed"
    ORDER_FILLED = "order_filled"
    ORDER_PARTIAL_FILL = "order_partial_fill"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_REJECTED = "order_rejected"
    ORDER_STATUS_UPDATE = "order_status_update"
    
    # ExecutionPlan events
    PLAN_CREATED = "plan_created"
    PLAN_STARTED = "plan_started"
    PLAN_STAGE_STARTED = "plan_stage_started"
    PLAN_STAGE_COMPLETED = "plan_stage_completed"
    PLAN_COMPLETED = "plan_completed"
    PLAN_FAILED = "plan_failed"
    PLAN_VALIDATED = "plan_validated"
    
    # Market events
    MARKET_DATA_UPDATE = "market_data_update"
    SPREAD_WIDENED = "spread_widened"
    MOMENTUM_DETECTED = "momentum_detected"
    BREAKOUT_DETECTED = "breakout_detected"
    
    # Risk events
    RISK_CHECK_PASSED = "risk_check_passed"
    RISK_CHECK_FAILED = "risk_check_failed"
    POSITION_LIMIT_WARNING = "position_limit_warning"
    
    # System events
    CONNECTION_ESTABLISHED = "connection_established"
    CONNECTION_LOST = "connection_lost"
    ERROR_OCCURRED = "error_occurred"


@dataclass
class Event:
    """Standard event structure"""
    event_id: str
    event_type: EventType
    timestamp: datetime
    source: str  # Which component generated this
    
    # Related entities
    plan_id: Optional[str] = None
    order_id: Optional[str] = None
    symbol: Optional[str] = None
    
    # Event data
    data: Dict[str, Any] = None
    
    # For tracking
    processed: bool = False
    callbacks_triggered: List[str] = None


class EventCoordinator:
    """
    SINGLE COORDINATOR FOR ALL EVENTS
    - Publishes to Redis channels
    - Saves to MongoDB
    - Triggers callbacks
    - Maintains event history
    - Prevents duplicate processing
    """
    
    def __init__(self):
        print("\n📡 EVENT COORDINATOR INITIALIZED")
        print("="*60)
        
        # MongoDB for persistence
        self.mongo_client = pymongo.MongoClient('mongodb://admin:gapmining123@localhost:27017/')
        self.db = self.mongo_client['orion']
        
        # Collections for different event types
        self.events_collection = self.db['events']
        self.plan_events_collection = self.db['plan_events']
        self.order_events_collection = self.db['order_events']
        
        # Redis for pub/sub
        self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        self.redis_pubsub = self.redis_client.pubsub()
        
        # Callback registry
        self.callbacks: Dict[EventType, List[Callable]] = {}
        
        # Event tracking
        self.event_count = 0
        self.events_by_plan: Dict[str, List[Event]] = {}
        self.events_by_order: Dict[str, List[Event]] = {}
        
        # Start event listener thread
        self.listener_thread = threading.Thread(target=self._listen_for_events, daemon=True)
        self.listener_thread.start()
        
        print("✅ Coordinator ready")
        print("   - MongoDB tracking enabled")
        print("   - Redis pub/sub active")
        print("   - Event listener running")
    
    def publish_event(self, event: Event) -> None:
        """
        Publish an event - this is the MAIN entry point
        Everything goes through here
        """
        
        # Set event ID if not set
        if not event.event_id:
            event.event_id = str(uuid.uuid4())
        
        # Set timestamp if not set
        if not event.timestamp:
            event.timestamp = datetime.now()
        
        self.event_count += 1
        
        # 1. Save to MongoDB immediately
        self._save_to_mongodb(event)
        
        # 2. Update tracking dictionaries
        if event.plan_id:
            if event.plan_id not in self.events_by_plan:
                self.events_by_plan[event.plan_id] = []
            self.events_by_plan[event.plan_id].append(event)
        
        if event.order_id:
            if event.order_id not in self.events_by_order:
                self.events_by_order[event.order_id] = []
            self.events_by_order[event.order_id].append(event)
        
        # 3. Publish to Redis channel
        channel = f"orion:events:{event.event_type.value}"
        event_json = self._serialize_event(event)
        self.redis_client.publish(channel, event_json)
        
        # Also publish to general channel
        self.redis_client.publish("orion:events:all", event_json)
        
        # 4. Trigger callbacks
        self._trigger_callbacks(event)
        
        # 5. Update stats
        self._update_stats(event)
        
        # Log important events
        if event.event_type in [EventType.ORDER_FILLED, EventType.PLAN_COMPLETED, 
                                EventType.PLAN_FAILED, EventType.ERROR_OCCURRED]:
            print(f"📢 {event.event_type.value}: {event.symbol or event.plan_id or event.order_id}")
    
    def _save_to_mongodb(self, event: Event) -> None:
        """Save event to appropriate MongoDB collections"""
        
        event_dict = asdict(event)
        event_dict['event_type'] = event.event_type.value
        
        # Save to main events collection
        self.events_collection.insert_one(event_dict.copy())
        
        # Also save to specialized collections
        if event.plan_id:
            self.plan_events_collection.insert_one(event_dict.copy())
        
        if event.order_id:
            self.order_events_collection.insert_one(event_dict.copy())
    
    def _serialize_event(self, event: Event) -> str:
        """Convert event to JSON for Redis"""
        event_dict = asdict(event)
        event_dict['event_type'] = event.event_type.value
        event_dict['timestamp'] = event.timestamp.isoformat()
        return json.dumps(event_dict)
    
    def _trigger_callbacks(self, event: Event) -> None:
        """Trigger registered callbacks for this event type"""
        
        if event.event_type in self.callbacks:
            event.callbacks_triggered = []
            
            for callback in self.callbacks[event.event_type]:
                try:
                    callback(event)
                    event.callbacks_triggered.append(callback.__name__)
                except Exception as e:
                    print(f"❌ Callback error: {e}")
    
    def _update_stats(self, event: Event) -> None:
        """Update Redis statistics"""
        
        # Update event counts
        self.redis_client.hincrby('orion:stats:events', 'total', 1)
        self.redis_client.hincrby('orion:stats:events', event.event_type.value, 1)
        
        # Update per-plan stats
        if event.plan_id:
            self.redis_client.hincrby(f'orion:plan:{event.plan_id}:stats', 'event_count', 1)
            
            if event.event_type == EventType.ORDER_FILLED:
                self.redis_client.hincrby(f'orion:plan:{event.plan_id}:stats', 'fills', 1)
            elif event.event_type == EventType.PLAN_COMPLETED:
                self.redis_client.hset(f'orion:plan:{event.plan_id}:stats', 'completed', 'true')
    
    def register_callback(self, event_type: EventType, callback: Callable) -> None:
        """Register a callback for an event type"""
        
        if event_type not in self.callbacks:
            self.callbacks[event_type] = []
        
        self.callbacks[event_type].append(callback)
        print(f"✅ Registered callback '{callback.__name__}' for {event_type.value}")
    
    def get_plan_lifecycle(self, plan_id: str) -> Dict:
        """
        GET COMPLETE LIFECYCLE FOR A PLAN
        This is what you asked for - pull ALL data for a UUID
        """
        
        print(f"\n📊 Getting complete lifecycle for plan {plan_id[:8]}...")
        
        lifecycle = {
            'plan_id': plan_id,
            'events': [],
            'orders': [],
            'fills': [],
            'stages': [],
            'timeline': [],
            'summary': {}
        }
        
        # 1. Get all events for this plan
        events = list(self.plan_events_collection.find({'plan_id': plan_id}).sort('timestamp', 1))
        lifecycle['events'] = events
        
        # 2. Extract orders
        order_events = [e for e in events if e.get('order_id')]
        unique_orders = list(set([e['order_id'] for e in order_events]))
        lifecycle['orders'] = unique_orders
        
        # 3. Extract fills
        fill_events = [e for e in events if e['event_type'] == EventType.ORDER_FILLED.value]
        lifecycle['fills'] = fill_events
        
        # 4. Extract stage progression
        stage_events = [e for e in events if 'stage' in e['event_type']]
        lifecycle['stages'] = stage_events
        
        # 5. Build timeline
        for event in events:
            lifecycle['timeline'].append({
                'time': event['timestamp'],
                'type': event['event_type'],
                'description': self._describe_event(event)
            })
        
        # 6. Calculate summary
        lifecycle['summary'] = {
            'total_events': len(events),
            'total_orders': len(unique_orders),
            'total_fills': len(fill_events),
            'started_at': events[0]['timestamp'] if events else None,
            'completed_at': events[-1]['timestamp'] if events else None,
            'duration_seconds': None
        }
        
        if lifecycle['summary']['started_at'] and lifecycle['summary']['completed_at']:
            duration = lifecycle['summary']['completed_at'] - lifecycle['summary']['started_at']
            lifecycle['summary']['duration_seconds'] = duration.total_seconds()
        
        # Check if plan completed
        completed_event = next((e for e in events if e['event_type'] == EventType.PLAN_COMPLETED.value), None)
        lifecycle['summary']['completed'] = completed_event is not None
        
        # Check if validated
        validated_event = next((e for e in events if e['event_type'] == EventType.PLAN_VALIDATED.value), None)
        lifecycle['summary']['validated'] = validated_event is not None
        
        print(f"✅ Found {len(events)} events for plan {plan_id[:8]}")
        
        return lifecycle
    
    def _describe_event(self, event: Dict) -> str:
        """Generate human-readable description of event"""
        
        event_type = event['event_type']
        
        if event_type == EventType.ORDER_PLACED.value:
            order_id = str(event.get('order_id', 'unknown'))
            return f"Placed order {order_id[:8] if len(order_id) > 8 else order_id}"
        elif event_type == EventType.ORDER_FILLED.value:
            data = event.get('data', {})
            return f"Filled {data.get('quantity', '?')} @ ${data.get('price', 0):.2f}"
        elif event_type == EventType.PLAN_STAGE_STARTED.value:
            data = event.get('data', {})
            return f"Started stage {data.get('stage_id', '?')}: {data.get('stage_type', '?')}"
        else:
            return event_type.replace('_', ' ').title()
    
    def analyze_mistakes(self, plan_id: str) -> Dict:
        """
        ANALYZE MISTAKES - Where things went wrong
        This is critical for improvement
        """
        
        print(f"\n🔍 ANALYZING MISTAKES for plan {plan_id[:8]}...")
        
        lifecycle = self.get_plan_lifecycle(plan_id)
        
        mistakes = {
            'plan_id': plan_id,
            'issues_found': [],
            'rejected_orders': [],
            'failed_stages': [],
            'validation_errors': [],
            'unexpected_events': [],
            'recommendations': []
        }
        
        # 1. Check for rejected orders
        rejected = [e for e in lifecycle['events'] if e['event_type'] == EventType.ORDER_REJECTED.value]
        if rejected:
            mistakes['rejected_orders'] = rejected
            mistakes['issues_found'].append(f"{len(rejected)} orders rejected")
            mistakes['recommendations'].append("Check risk limits and market conditions")
        
        # 2. Check for failed stages
        failed_stages = [e for e in lifecycle['events'] 
                        if 'failed' in e['event_type'].lower() or 'error' in e['event_type'].lower()]
        if failed_stages:
            mistakes['failed_stages'] = failed_stages
            mistakes['issues_found'].append(f"{len(failed_stages)} stages failed")
            mistakes['recommendations'].append("Review stage conditions and error handling")
        
        # 3. Check validation
        if not lifecycle['summary']['validated']:
            mistakes['issues_found'].append("Plan not validated successfully")
            
            # Find validation errors
            for event in lifecycle['events']:
                if event['event_type'] == EventType.PLAN_VALIDATED.value:
                    data = event.get('data', {})
                    if 'errors' in data:
                        mistakes['validation_errors'] = data['errors']
                        mistakes['recommendations'].append("Fix validation errors")
        
        # 4. Check for unexpected patterns
        event_sequence = [e['event_type'] for e in lifecycle['events']]
        
        # Check if plan started but didn't complete
        if EventType.PLAN_STARTED.value in event_sequence and EventType.PLAN_COMPLETED.value not in event_sequence:
            mistakes['issues_found'].append("Plan started but didn't complete")
            mistakes['recommendations'].append("Check timeout conditions")
        
        # Check for multiple cancellations
        cancellations = event_sequence.count(EventType.ORDER_CANCELLED.value)
        if cancellations > 2:
            mistakes['issues_found'].append(f"Excessive cancellations ({cancellations})")
            mistakes['recommendations'].append("Review order placement logic")
        
        # 5. Check timing issues
        if lifecycle['summary']['duration_seconds']:
            if lifecycle['summary']['duration_seconds'] > 600:  # More than 10 minutes
                mistakes['issues_found'].append("Execution took too long")
                mistakes['recommendations'].append("Consider more aggressive strategies")
        
        # 6. Save analysis
        self.db['mistake_analysis'].insert_one(mistakes)
        
        # Print summary
        print(f"\n📋 MISTAKE ANALYSIS SUMMARY:")
        print(f"   Issues found: {len(mistakes['issues_found'])}")
        
        if mistakes['issues_found']:
            print("\n   Issues:")
            for issue in mistakes['issues_found']:
                print(f"   - {issue}")
            
            print("\n   Recommendations:")
            for rec in mistakes['recommendations']:
                print(f"   - {rec}")
        else:
            print("   ✅ No issues found!")
        
        return mistakes
    
    def _listen_for_events(self):
        """Background thread listening for Redis events"""
        
        # Subscribe to all event channels
        self.redis_pubsub.subscribe('orion:events:all')
        
        print("👂 Event listener started")
        
        for message in self.redis_pubsub.listen():
            if message['type'] == 'message':
                try:
                    # Process incoming event
                    # This is where we could trigger additional async processing
                    pass
                except Exception as e:
                    print(f"Error processing event: {e}")
    
    def get_stats(self) -> Dict:
        """Get current statistics"""
        
        stats = {
            'total_events': self.event_count,
            'plans_tracked': len(self.events_by_plan),
            'orders_tracked': len(self.events_by_order),
            'event_types': {}
        }
        
        # Get event type counts from Redis
        event_counts = self.redis_client.hgetall('orion:stats:events')
        stats['event_types'] = event_counts
        
        return stats


# Singleton instance
_coordinator = None

def get_coordinator() -> EventCoordinator:
    """Get the singleton EventCoordinator instance"""
    global _coordinator
    if _coordinator is None:
        _coordinator = EventCoordinator()
    return _coordinator


def main():
    """Test the EventCoordinator"""
    
    print("\n🧪 TESTING EVENT COORDINATOR")
    print("="*60)
    
    coordinator = get_coordinator()
    
    # Test publishing events
    test_plan_id = str(uuid.uuid4())
    test_order_id = str(uuid.uuid4())
    
    # Simulate a complete ExecutionPlan lifecycle
    events = [
        Event(
            event_id=str(uuid.uuid4()),
            event_type=EventType.PLAN_CREATED,
            timestamp=datetime.now(),
            source="ExecutionEngine",
            plan_id=test_plan_id,
            symbol="AAPL",
            data={'strategy': 'PATIENT_WITH_ESCALATION', 'quantity': 100}
        ),
        Event(
            event_id=str(uuid.uuid4()),
            event_type=EventType.PLAN_STARTED,
            timestamp=datetime.now(),
            source="ExecutionEngine",
            plan_id=test_plan_id,
            symbol="AAPL"
        ),
        Event(
            event_id=str(uuid.uuid4()),
            event_type=EventType.ORDER_PLACED,
            timestamp=datetime.now(),
            source="SOR",
            plan_id=test_plan_id,
            order_id=test_order_id,
            symbol="AAPL",
            data={'type': 'LIMIT', 'quantity': 100, 'price': 217.50}
        ),
        Event(
            event_id=str(uuid.uuid4()),
            event_type=EventType.ORDER_FILLED,
            timestamp=datetime.now(),
            source="IB",
            plan_id=test_plan_id,
            order_id=test_order_id,
            symbol="AAPL",
            data={'quantity': 100, 'price': 217.45}
        ),
        Event(
            event_id=str(uuid.uuid4()),
            event_type=EventType.PLAN_COMPLETED,
            timestamp=datetime.now(),
            source="ExecutionEngine",
            plan_id=test_plan_id,
            symbol="AAPL",
            data={'filled': 100, 'avg_price': 217.45}
        ),
        Event(
            event_id=str(uuid.uuid4()),
            event_type=EventType.PLAN_VALIDATED,
            timestamp=datetime.now(),
            source="ExecutionEngine",
            plan_id=test_plan_id,
            symbol="AAPL",
            data={'validated': True, 'errors': []}
        )
    ]
    
    # Publish all events
    print("\n📤 Publishing test events...")
    for event in events:
        coordinator.publish_event(event)
        time.sleep(0.1)
    
    # Get complete lifecycle
    print("\n📊 Getting complete lifecycle...")
    lifecycle = coordinator.get_plan_lifecycle(test_plan_id)
    
    print(f"\n✅ Lifecycle retrieved:")
    print(f"   Events: {lifecycle['summary']['total_events']}")
    print(f"   Orders: {lifecycle['summary']['total_orders']}")
    print(f"   Fills: {lifecycle['summary']['total_fills']}")
    print(f"   Completed: {lifecycle['summary']['completed']}")
    print(f"   Validated: {lifecycle['summary']['validated']}")
    
    # Analyze mistakes
    print("\n🔍 Analyzing for mistakes...")
    mistakes = coordinator.analyze_mistakes(test_plan_id)
    
    # Get stats
    stats = coordinator.get_stats()
    print(f"\n📊 Coordinator Stats:")
    print(f"   Total events: {stats['total_events']}")
    print(f"   Plans tracked: {stats['plans_tracked']}")
    print(f"   Orders tracked: {stats['orders_tracked']}")
    
    print("\n✅ EventCoordinator test complete")
    print("\nCheck MongoDB:")
    print("  - orion.events (all events)")
    print("  - orion.plan_events (per plan)")
    print("  - orion.order_events (per order)")
    print("  - orion.mistake_analysis (analysis)")


if __name__ == "__main__":
    main()