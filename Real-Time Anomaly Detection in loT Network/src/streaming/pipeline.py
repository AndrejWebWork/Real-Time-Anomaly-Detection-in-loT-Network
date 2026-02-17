"""
Real-Time Streaming Pipeline
Kafka consumer/producer with windowed processing
"""

import json
import time
from typing import Callable, Dict, Optional
from datetime import datetime
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError
import paho.mqtt.client as mqtt
from loguru import logger
from src.core.config import config
from src.core.models import DeviceTelemetry, NetworkFlow, AnomalyDetection, DeviceType

class StreamProcessor:
    """Base class for stream processing"""
    
    def __init__(self):
        self.running = False
        self.message_count = 0
        self.start_time = None
    
    def start(self):
        """Start processing"""
        self.running = True
        self.start_time = time.time()
        logger.info(f"{self.__class__.__name__} started")
    
    def stop(self):
        """Stop processing"""
        self.running = False
        elapsed = time.time() - self.start_time if self.start_time else 0
        throughput = self.message_count / elapsed if elapsed > 0 else 0
        logger.info(f"{self.__class__.__name__} stopped. Processed {self.message_count} messages. Throughput: {throughput:.2f} msg/sec")

class KafkaStreamConsumer(StreamProcessor):
    """Kafka consumer for IoT telemetry streams"""
    
    def __init__(self, topics: list, group_id: str = None):
        super().__init__()
        self.topics = topics
        self.group_id = group_id or config.streaming.consumer_group
        self.consumer = None
        self.message_handler = None
    
    def connect(self):
        """Connect to Kafka"""
        try:
            self.consumer = KafkaConsumer(
                *self.topics,
                bootstrap_servers=config.streaming.kafka_bootstrap_servers,
                group_id=self.group_id,
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                auto_offset_reset='latest',
                enable_auto_commit=True,
                max_poll_records=100,
                session_timeout_ms=30000
            )
            logger.info(f"Connected to Kafka: {self.topics}")
        except KafkaError as e:
            logger.error(f"Failed to connect to Kafka: {e}")
            raise
    
    def set_handler(self, handler: Callable[[Dict], None]):
        """Set message handler function"""
        self.message_handler = handler
    
    def process_stream(self):
        """Process incoming stream"""
        if not self.consumer:
            self.connect()
        
        self.start()
        
        try:
            for message in self.consumer:
                if not self.running:
                    break
                
                try:
                    data = message.value
                    
                    if self.message_handler:
                        self.message_handler(data)
                    
                    self.message_count += 1
                    
                    # Log throughput periodically
                    if self.message_count % 1000 == 0:
                        elapsed = time.time() - self.start_time
                        throughput = self.message_count / elapsed
                        logger.info(f"Processed {self.message_count} messages. Throughput: {throughput:.2f} msg/sec")
                
                except Exception as e:
                    logger.error(f"Error processing message: {e}")
        
        finally:
            self.stop()
            if self.consumer:
                self.consumer.close()

class KafkaStreamProducer(StreamProcessor):
    """Kafka producer for anomaly alerts"""
    
    def __init__(self):
        super().__init__()
        self.producer = None
    
    def connect(self):
        """Connect to Kafka"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=config.streaming.kafka_bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                compression_type='gzip',
                linger_ms=10,
                batch_size=16384
            )
            logger.info("Kafka producer connected")
        except KafkaError as e:
            logger.error(f"Failed to connect Kafka producer: {e}")
            raise
    
    def send_anomaly(self, anomaly: AnomalyDetection):
        """Send anomaly to Kafka topic"""
        if not self.producer:
            self.connect()
        
        try:
            # Convert to dict
            anomaly_dict = {
                'anomaly_id': anomaly.anomaly_id,
                'timestamp': anomaly.timestamp.isoformat() if anomaly.timestamp else None,
                'device_id': anomaly.device_id,
                'affected_devices': anomaly.affected_devices,
                'anomaly_type': anomaly.anomaly_type.value,
                'severity': anomaly.severity.value,
                'confidence': anomaly.confidence,
                'detector_name': anomaly.detector_name,
                'anomaly_score': anomaly.anomaly_score,
                'threshold': anomaly.threshold,
                'feature_contributions': anomaly.feature_contributions,
                'temporal_context': anomaly.temporal_context,
                'impact_radius': anomaly.impact_radius
            }
            
            # Send to anomalies topic
            future = self.producer.send(
                config.streaming.topics['anomalies'],
                value=anomaly_dict
            )
            
            # Wait for confirmation (with timeout)
            future.get(timeout=1)
            
            self.message_count += 1
            
        except Exception as e:
            logger.error(f"Failed to send anomaly: {e}")
    
    def close(self):
        """Close producer"""
        if self.producer:
            self.producer.flush()
            self.producer.close()
            logger.info("Kafka producer closed")

class MQTTStreamConsumer(StreamProcessor):
    """MQTT consumer for lightweight IoT devices"""
    
    def __init__(self, topics: list):
        super().__init__()
        self.topics = topics
        self.client = None
        self.message_handler = None
    
    def on_connect(self, client, userdata, flags, rc):
        """Callback on connection"""
        if rc == 0:
            logger.info("Connected to MQTT broker")
            for topic in self.topics:
                client.subscribe(topic)
                logger.info(f"Subscribed to {topic}")
        else:
            logger.error(f"Failed to connect to MQTT broker: {rc}")
    
    def on_message(self, client, userdata, msg):
        """Callback on message"""
        try:
            data = json.loads(msg.payload.decode('utf-8'))
            
            if self.message_handler:
                self.message_handler(data)
            
            self.message_count += 1
        
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")
    
    def connect(self):
        """Connect to MQTT broker"""
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        
        try:
            self.client.connect(
                config.streaming.mqtt_broker,
                config.streaming.mqtt_port,
                60
            )
            logger.info(f"Connecting to MQTT broker: {config.streaming.mqtt_broker}:{config.streaming.mqtt_port}")
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            raise
    
    def set_handler(self, handler: Callable[[Dict], None]):
        """Set message handler"""
        self.message_handler = handler
    
    def process_stream(self):
        """Process MQTT stream"""
        if not self.client:
            self.connect()
        
        self.start()
        self.client.loop_forever()
    
    def stop(self):
        """Stop MQTT client"""
        super().stop()
        if self.client:
            self.client.disconnect()

class WindowedProcessor:
    """Windowed stream processing for aggregations"""
    
    def __init__(self, window_size_seconds: int = 60):
        self.window_size = window_size_seconds
        self.windows: Dict[str, list] = {}
        self.window_start_times: Dict[str, float] = {}
    
    def add_to_window(self, key: str, data: any):
        """Add data to window"""
        current_time = time.time()
        
        if key not in self.windows:
            self.windows[key] = []
            self.window_start_times[key] = current_time
        
        # Check if window expired
        if current_time - self.window_start_times[key] >= self.window_size:
            # Process window
            self._process_window(key)
            # Reset window
            self.windows[key] = []
            self.window_start_times[key] = current_time
        
        self.windows[key].append(data)
    
    def _process_window(self, key: str):
        """Process completed window"""
        window_data = self.windows[key]
        logger.info(f"Window completed for {key}: {len(window_data)} items")
        # Override in subclass for custom processing
    
    def get_window(self, key: str) -> list:
        """Get current window data"""
        return self.windows.get(key, [])
