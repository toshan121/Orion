"""
Base Kafka service class for all Orion microservices.
Handles Kafka consumer/producer lifecycle and common patterns.
"""

import json
import signal
import sys
import time
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime
import structlog
from confluent_kafka import Consumer, Producer, KafkaError, KafkaException
from confluent_kafka.admin import AdminClient, NewTopic

from shared.config import config
from shared.models import MonitoringLog


class KafkaService(ABC):
    """Base class for all Kafka-based services"""
    
    def __init__(self, service_name: str, consumer_topics: Optional[List[str]] = None):
        self.service_name = service_name
        self.consumer_topics = consumer_topics or []
        self.running = False
        self.logger = structlog.get_logger(service_name)
        
        # Kafka clients
        self.producer = None
        self.consumer = None
        self.admin = None
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        # Initialize Kafka clients
        self._init_kafka()
        
        # Service start time for health metrics
        self.start_time = datetime.utcnow()
    
    def _signal_handler(self, sig, frame):
        """Handle shutdown signals gracefully"""
        self.logger.info(f"Received signal {sig}, shutting down gracefully...")
        self.stop()
        sys.exit(0)
    
    def _init_kafka(self):
        """Initialize Kafka producer and consumer"""
        # Producer config
        producer_config = {
            'bootstrap.servers': config.kafka.bootstrap_servers,
            'client.id': f"{self.service_name}-producer",
            'acks': 'all',  # Wait for all replicas
            'enable.idempotence': True,  # Prevent duplicates
            'compression.type': 'snappy',
            'batch.size': 16384,
            'linger.ms': 10,
            'retries': 10,
            'retry.backoff.ms': 100,
        }
        
        # Consumer config
        consumer_config = {
            'bootstrap.servers': config.kafka.bootstrap_servers,
            'group.id': f"{config.kafka.group_id_prefix}-{self.service_name}",
            'client.id': f"{self.service_name}-consumer",
            'auto.offset.reset': config.kafka.auto_offset_reset,
            'enable.auto.commit': False,  # Manual commit for reliability
            'session.timeout.ms': 30000,
            'heartbeat.interval.ms': 10000,
            'max.poll.interval.ms': 300000,
        }
        
        # Admin config
        admin_config = {
            'bootstrap.servers': config.kafka.bootstrap_servers,
            'client.id': f"{self.service_name}-admin"
        }
        
        try:
            self.producer = Producer(producer_config)
            if self.consumer_topics:
                self.consumer = Consumer(consumer_config)
            self.admin = AdminClient(admin_config)
            
            self.logger.info("Kafka clients initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize Kafka clients: {e}")
            raise
    
    def create_topics(self, topics: List[str], num_partitions: int = 3, replication_factor: int = 1):
        """Create Kafka topics if they don't exist"""
        try:
            # Check existing topics
            metadata = self.admin.list_topics(timeout=10)
            existing_topics = set(metadata.topics.keys())
            
            # Create missing topics
            new_topics = []
            for topic in topics:
                if topic not in existing_topics:
                    new_topics.append(NewTopic(
                        topic,
                        num_partitions=num_partitions,
                        replication_factor=replication_factor
                    ))
            
            if new_topics:
                fs = self.admin.create_topics(new_topics)
                for topic, future in fs.items():
                    try:
                        future.result()  # Block until created
                        self.logger.info(f"Created topic: {topic}")
                    except Exception as e:
                        self.logger.warning(f"Topic {topic} creation failed: {e}")
        except Exception as e:
            self.logger.error(f"Failed to create topics: {e}")
            raise
    
    def publish(self, topic: str, message: Any, key: Optional[str] = None):
        """Publish message to Kafka topic"""
        try:
            # Serialize message
            if hasattr(message, 'json'):
                value = message.json()
            elif isinstance(message, dict):
                value = json.dumps(message)
            else:
                value = str(message)
            
            # Produce message
            self.producer.produce(
                topic=topic,
                key=key.encode('utf-8') if key else None,
                value=value.encode('utf-8'),
                callback=self._delivery_callback
            )
            
            # Trigger send (non-blocking)
            self.producer.poll(0)
            
        except Exception as e:
            self.logger.error(f"Failed to publish to {topic}: {e}")
            self.log_error(f"Kafka publish failed", {"topic": topic, "error": str(e)})
            raise
    
    def _delivery_callback(self, err, msg):
        """Callback for message delivery confirmation"""
        if err:
            self.logger.error(f"Message delivery failed: {err}")
        else:
            self.logger.debug(f"Message delivered to {msg.topic()} [{msg.partition()}]")
    
    def consume_messages(self):
        """Main consumer loop"""
        if not self.consumer or not self.consumer_topics:
            return
        
        try:
            self.consumer.subscribe(self.consumer_topics)
            self.logger.info(f"Subscribed to topics: {self.consumer_topics}")
            
            while self.running:
                msg = self.consumer.poll(1.0)
                
                if msg is None:
                    continue
                
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        self.logger.debug(f"Reached end of partition {msg.partition()}")
                    else:
                        self.logger.error(f"Consumer error: {msg.error()}")
                    continue
                
                # Process message
                try:
                    value = json.loads(msg.value().decode('utf-8'))
                    topic = msg.topic()
                    
                    # Route to appropriate handler
                    self.handle_message(topic, value)
                    
                    # Commit offset after successful processing
                    self.consumer.commit(message=msg)
                    
                except json.JSONDecodeError as e:
                    self.logger.error(f"Failed to decode message: {e}")
                except Exception as e:
                    self.logger.error(f"Failed to process message: {e}")
                    self.log_error(f"Message processing failed", {
                        "topic": msg.topic(),
                        "error": str(e)
                    })
                    # Don't commit on error - message will be reprocessed
        
        except Exception as e:
            self.logger.error(f"Consumer loop error: {e}")
            raise
        finally:
            if self.consumer:
                self.consumer.close()
    
    @abstractmethod
    def handle_message(self, topic: str, message: Dict[str, Any]):
        """Handle incoming Kafka message - must be implemented by subclass"""
        pass
    
    def log_monitoring(self, message: str, context: Optional[Dict[str, Any]] = None):
        """Send log to monitoring service"""
        log_entry = MonitoringLog(
            service_name=self.service_name,
            log_level="INFO",
            message=message,
            context=context
        )
        self.publish("monitoring-logs", log_entry)
    
    def log_error(self, message: str, error_details: Optional[Dict[str, Any]] = None):
        """Send error log to monitoring service"""
        log_entry = MonitoringLog(
            service_name=self.service_name,
            log_level="ERROR",
            message=message,
            error_details=error_details
        )
        self.publish("monitoring-logs", log_entry)
    
    def get_health(self) -> Dict[str, Any]:
        """Get service health status"""
        uptime = (datetime.utcnow() - self.start_time).total_seconds()
        return {
            "service_name": self.service_name,
            "status": "healthy" if self.running else "stopped",
            "timestamp": datetime.utcnow().isoformat(),
            "uptime_seconds": int(uptime),
            "consumer_topics": self.consumer_topics,
        }
    
    def start(self):
        """Start the service"""
        self.logger.info(f"Starting {self.service_name}...")
        self.running = True
        
        # Log startup
        self.log_monitoring(f"{self.service_name} started", {
            "environment": config.system.environment,
            "consumer_topics": self.consumer_topics
        })
        
        # Run main consumer loop
        self.consume_messages()
    
    def stop(self):
        """Stop the service gracefully"""
        self.logger.info(f"Stopping {self.service_name}...")
        self.running = False
        
        # Flush producer
        if self.producer:
            self.producer.flush(timeout=5)
        
        # Log shutdown
        self.log_monitoring(f"{self.service_name} stopped")
        
        self.logger.info(f"{self.service_name} stopped successfully")