#!/usr/bin/env python3
"""
LIFECYCLE TRACKER SERVICE
Tracks order lifecycles by trace_id and provides callbacks when complete
Aggregates all MongoDB documents for a trace_id
Part of the real workflow - not separate validation
"""

import sys
import os
sys.path.append('/Users/toshan/PycharmProjects/Orion')

import time
import json
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
import pymongo
import redis
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

# Configuration
from shared.config import config

app = FastAPI(title="Lifecycle Tracker", version="1.0.0")

# Connections
mongo_client = None
db = None
redis_client = None

# Tracking
active_traces = {}  # trace_id -> lifecycle data
callbacks = {}  # trace_id -> callback function
monitor_thread = None


class TraceRequest(BaseModel):
    """Request to start tracking a trace_id"""
    trace_id: str
    callback_url: Optional[str] = None
    timeout_seconds: int = 300  # 5 min default


class LifecycleData(BaseModel):
    """Complete lifecycle data for a trace_id"""
    trace_id: str
    start_time: datetime
    end_time: Optional[datetime]
    duration_seconds: Optional[float]
    status: str  # ACTIVE, COMPLETED, FAILED, TIMEOUT
    documents: List[Dict]  # All MongoDB docs with this trace_id
    summary: Dict  # Aggregated summary


def monitor_lifecycles():
    """Background thread monitoring active traces"""
    while True:
        try:
            current_time = datetime.now()
            
            for trace_id, trace_data in list(active_traces.items()):
                # Check timeout
                elapsed = (current_time - trace_data['start_time']).total_seconds()
                
                if elapsed > trace_data['timeout_seconds']:
                    # Timeout reached
                    complete_lifecycle(trace_id, status='TIMEOUT')
                    continue
                
                # Check if order is complete
                if check_order_complete(trace_id):
                    # Get actual final status from order
                    order = db['orders'].find_one({'trace_id': trace_id})
                    final_status = order.get('status', 'COMPLETED') if order else 'COMPLETED'
                    complete_lifecycle(trace_id, status=final_status)
            
            time.sleep(2)  # Check every 2 seconds
            
        except Exception as e:
            print(f"Monitor error: {e}")
            time.sleep(5)


def check_order_complete(trace_id: str) -> bool:
    """Check if all orders for a trace_id are complete"""
    # Check in orders collection
    orders = db['orders'].find({'trace_id': trace_id})
    
    for order in orders:
        status = order.get('status', '')
        if status not in ['FILLED', 'SUCCESS', 'FAILED', 'CANCELLED', 'REJECTED', 'EXPIRED', 'ERROR']:
            return False  # Still active
    
    # Check in trade_lifecycles
    lifecycles = db['trade_lifecycles'].find({'trace_id': trace_id})
    
    for lifecycle in lifecycles:
        final_status = lifecycle.get('final_status', '')
        if not final_status or final_status == 'ACTIVE':
            return False  # Still active
    
    return True  # All complete


def complete_lifecycle(trace_id: str, status: str):
    """Complete a lifecycle and trigger callback"""
    if trace_id not in active_traces:
        return
    
    trace_data = active_traces[trace_id]
    
    # Gather all documents
    documents = gather_trace_documents(trace_id)
    
    # Create lifecycle data
    lifecycle = {
        'trace_id': trace_id,
        'start_time': trace_data['start_time'],
        'end_time': datetime.now(),
        'duration_seconds': (datetime.now() - trace_data['start_time']).total_seconds(),
        'status': status,
        'documents': documents,
        'summary': create_summary(documents)
    }
    
    # Store completed lifecycle
    db['completed_lifecycles'].insert_one(lifecycle)
    
    # Trigger callback
    if trace_data.get('callback_url'):
        trigger_callback(trace_data['callback_url'], lifecycle)
    
    # Clean up
    del active_traces[trace_id]
    
    print(f"✅ Lifecycle complete: {trace_id} - {status}")


def gather_trace_documents(trace_id: str) -> List[Dict]:
    """Gather all MongoDB documents for a trace_id"""
    documents = []
    
    # Collections to search
    collections = [
        'orders',
        'trade_lifecycles', 
        'risk_checks',
        'execution_plans',
        'broker_events',
        'fills',
        'oracle_predictions',
        'oracle_validations'
    ]
    
    for collection_name in collections:
        try:
            collection = db[collection_name]
            
            # Find by trace_id
            docs = list(collection.find({'trace_id': trace_id}))
            
            # Also try lifecycle_id and order_id
            if not docs:
                docs = list(collection.find({'lifecycle_id': trace_id}))
            if not docs:
                docs = list(collection.find({'order_id': trace_id}))
            
            for doc in docs:
                # Clean up for JSON serialization
                doc['_collection'] = collection_name
                if '_id' in doc and not isinstance(doc['_id'], str):
                    doc['_id'] = str(doc['_id'])
                
                # Convert datetime objects
                for key, value in doc.items():
                    if isinstance(value, datetime):
                        doc[key] = value.isoformat()
                
                documents.append(doc)
                
        except Exception as e:
            print(f"Error gathering from {collection_name}: {e}")
    
    return documents


def create_summary(documents: List[Dict]) -> Dict:
    """Create summary from all documents"""
    summary = {
        'total_documents': len(documents),
        'collections': {},
        'final_status': 'UNKNOWN',
        'fill_price': None,
        'filled_quantity': 0,
        'total_quantity': 0,
        'errors': [],
        'warnings': []
    }
    
    # Count by collection
    for doc in documents:
        collection = doc.get('_collection', 'unknown')
        summary['collections'][collection] = summary['collections'].get(collection, 0) + 1
    
    # Extract key info
    for doc in documents:
        # Get final status
        if 'final_status' in doc:
            summary['final_status'] = doc['final_status']
        
        # Get fill info
        if 'average_fill_price' in doc:
            summary['fill_price'] = doc['average_fill_price']
        if 'filled_quantity' in doc:
            summary['filled_quantity'] = doc['filled_quantity']
        if 'total_quantity' in doc:
            summary['total_quantity'] = doc['total_quantity']
        
        # Collect errors
        if 'error' in doc:
            summary['errors'].append(doc['error'])
        if 'rejection_reason' in doc:
            summary['errors'].append(f"Rejected: {doc['rejection_reason']}")
    
    return summary


def trigger_callback(callback_url: str, lifecycle: Dict):
    """Trigger HTTP callback with lifecycle data"""
    import requests
    
    try:
        response = requests.post(
            callback_url,
            json=lifecycle,
            timeout=10
        )
        print(f"📞 Callback sent to {callback_url}: {response.status_code}")
    except Exception as e:
        print(f"❌ Callback failed: {e}")


@app.on_event("startup")
async def startup():
    """Initialize connections on startup"""
    global mongo_client, db, redis_client, monitor_thread
    
    # MongoDB
    mongo_client = pymongo.MongoClient(config.mongo.connection_string)
    db = mongo_client[config.mongo.database]
    print("✅ Connected to MongoDB")
    
    # Redis
    redis_client = redis.Redis(
        host=config.redis.host,
        port=config.redis.port,
        decode_responses=True
    )
    print("✅ Connected to Redis")
    
    # Start monitor thread
    monitor_thread = threading.Thread(target=monitor_lifecycles, daemon=True)
    monitor_thread.start()
    print("✅ Monitor thread started")


@app.post("/api/v1/track")
async def start_tracking(request: TraceRequest):
    """Start tracking a trace_id"""
    
    # Add to active traces
    active_traces[request.trace_id] = {
        'start_time': datetime.now(),
        'timeout_seconds': request.timeout_seconds,
        'callback_url': request.callback_url
    }
    
    print(f"📍 Tracking started: {request.trace_id}")
    
    return {
        'success': True,
        'trace_id': request.trace_id,
        'timeout_seconds': request.timeout_seconds
    }


@app.get("/api/v1/status/{trace_id}")
async def get_trace_status(trace_id: str):
    """Get current status of a trace_id"""
    
    # Check active
    if trace_id in active_traces:
        trace_data = active_traces[trace_id]
        elapsed = (datetime.now() - trace_data['start_time']).total_seconds()
        
        return {
            'trace_id': trace_id,
            'status': 'ACTIVE',
            'elapsed_seconds': elapsed,
            'timeout_seconds': trace_data['timeout_seconds']
        }
    
    # Check completed
    completed = db['completed_lifecycles'].find_one({'trace_id': trace_id})
    if completed:
        return {
            'trace_id': trace_id,
            'status': completed['status'],
            'duration_seconds': completed['duration_seconds'],
            'summary': completed['summary']
        }
    
    # Check orders collection directly
    order = db['orders'].find_one({'trace_id': trace_id})
    if order:
        return {
            'trace_id': trace_id,
            'status': order.get('status', 'UNKNOWN')
        }
    
    return {
        'trace_id': trace_id,
        'status': 'NOT_FOUND'
    }


@app.get("/api/v1/lifecycle/{trace_id}")
async def get_lifecycle(trace_id: str):
    """Get complete lifecycle data for a trace_id"""
    
    # Gather documents
    documents = gather_trace_documents(trace_id)
    
    if not documents:
        raise HTTPException(status_code=404, detail="No documents found for trace_id")
    
    # Create lifecycle response
    lifecycle = {
        'trace_id': trace_id,
        'documents': documents,
        'summary': create_summary(documents)
    }
    
    return lifecycle


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        'service': 'Lifecycle Tracker',
        'status': 'healthy',
        'active_traces': len(active_traces),
        'timestamp': datetime.now().isoformat()
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8007)