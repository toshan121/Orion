#!/usr/bin/env python3
"""
Test infrastructure connections (MongoDB, Redis, Kafka)
"""

import sys
import time
from datetime import datetime

sys.path.append('/Users/toshan/PycharmProjects/Orion')

from shared.config import config
import pymongo
import redis


def test_mongodb():
    """Test MongoDB connection"""
    print("\nTesting MongoDB Connection...")
    # Use the connection string with auth
    conn_str = "mongodb://admin:gapmining123@localhost:27017/"
    print(f"Connection String: mongodb://***:***@localhost:27017/")
    
    try:
        # Connect to MongoDB
        client = pymongo.MongoClient(conn_str)
        
        # Test connection
        client.admin.command('ping')
        print("✅ MongoDB connected successfully!")
        
        # Switch to orion database
        db = client[config.mongo.database]
        
        # List collections
        collections = db.list_collection_names()
        print(f"✅ Database: {config.mongo.database}")
        print(f"   Collections: {collections if collections else 'None yet'}")
        
        # Test write
        test_doc = {
            "test": "connection",
            "timestamp": datetime.utcnow(),
            "service": "test_infrastructure"
        }
        result = db.test_collection.insert_one(test_doc)
        print(f"✅ Test write successful: {result.inserted_id}")
        
        # Clean up test doc
        db.test_collection.delete_one({"_id": result.inserted_id})
        
        client.close()
        return True
        
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
        return False


def test_redis():
    """Test Redis connection"""
    print("\nTesting Redis Connection...")
    print(f"Host: {config.redis.host}:{config.redis.port}")
    print(f"Database: {config.redis.db}")
    
    try:
        # Connect to Redis
        r = redis.Redis(
            host=config.redis.host,
            port=config.redis.port,
            db=config.redis.db,
            decode_responses=True
        )
        
        # Test connection
        r.ping()
        print("✅ Redis connected successfully!")
        
        # Test write/read
        test_key = "orion:test:connection"
        test_value = f"test_{datetime.utcnow().isoformat()}"
        
        r.set(test_key, test_value, ex=10)  # Expires in 10 seconds
        retrieved = r.get(test_key)
        
        if retrieved == test_value:
            print(f"✅ Test write/read successful: {test_key}")
        else:
            print(f"❌ Write/read mismatch")
            return False
        
        # Check existing keys (limited to 10)
        keys = r.keys("orion:*")
        print(f"   Orion keys in Redis: {len(keys)}")
        
        # Clean up
        r.delete(test_key)
        
        return True
        
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        return False


def test_kafka():
    """Test Kafka connection (if running)"""
    print("\nTesting Kafka Connection...")
    print(f"Bootstrap Servers: {config.kafka.bootstrap_servers}")
    
    try:
        from confluent_kafka.admin import AdminClient
        
        admin = AdminClient({
            'bootstrap.servers': config.kafka.bootstrap_servers,
            'socket.timeout.ms': 5000,
            'api.version.request.timeout.ms': 5000
        })
        
        # Try to get metadata
        metadata = admin.list_topics(timeout=5)
        
        print("✅ Kafka connected successfully!")
        print(f"   Topics: {list(metadata.topics.keys())}")
        return True
        
    except ImportError:
        print("⚠️  Kafka client not installed (confluent-kafka)")
        return False
    except Exception as e:
        print(f"⚠️  Kafka not running or not accessible: {e}")
        print("   (This is OK - Kafka can be started later)")
        return False


def main():
    print("="*60)
    print("ORION - INFRASTRUCTURE TEST")
    print("="*60)
    
    # Test each component
    mongo_ok = test_mongodb()
    redis_ok = test_redis()
    kafka_ok = test_kafka()
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"MongoDB: {'✅ Ready' if mongo_ok else '❌ Failed'}")
    print(f"Redis:   {'✅ Ready' if redis_ok else '❌ Failed'}")
    print(f"Kafka:   {'✅ Ready' if kafka_ok else '⚠️  Not running (start when needed)'}")
    
    if mongo_ok and redis_ok:
        print("\n✅ Core infrastructure is ready!")
        print("   Kafka can be started when needed for full system")
    else:
        print("\n❌ Some infrastructure components need attention")
        sys.exit(1)


if __name__ == "__main__":
    main()