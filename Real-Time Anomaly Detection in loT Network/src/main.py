"""
SENTINEL-IoT Main System
Orchestrates all components for real-time anomaly detection
"""

import sys
import signal
from datetime import datetime
from loguru import logger
from src.core.config import config
from src.core.models import DeviceTelemetry, NetworkFlow, DeviceType
from src.core.features import FeatureExtractor, AdaptiveNormalizer
from src.detectors.ensemble import HierarchicalEnsemble
from src.streaming.pipeline import KafkaStreamConsumer, KafkaStreamProducer, MQTTStreamConsumer
from src.core.response import ResponseEngine

class SentinelIoT:
    """Main SENTINEL-IoT system orchestrator"""
    
    def __init__(self):
        logger.info(f"Initializing {config.system_name} v{config.version}")
        
        # Core components
        self.feature_extractor = FeatureExtractor(window_size=config.performance.window_size_seconds)
        self.normalizer = AdaptiveNormalizer(alpha=config.detection.adaptation_rate)
        self.ensemble = HierarchicalEnsemble(feature_dim=20)
        self.response_engine = ResponseEngine()
        
        # Streaming components
        self.kafka_consumer = None
        self.kafka_producer = None
        self.mqtt_consumer = None
        
        # System state
        self.running = False
        self.total_processed = 0
        self.total_anomalies = 0
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info("Shutdown signal received")
        self.stop()
        sys.exit(0)
    
    def initialize_streaming(self):
        """Initialize streaming infrastructure"""
        logger.info("Initializing streaming infrastructure...")
        
        try:
            # Kafka consumer for telemetry
            self.kafka_consumer = KafkaStreamConsumer(
                topics=[
                    config.streaming.topics['raw_telemetry'],
                    config.streaming.topics['network_flows']
                ]
            )
            self.kafka_consumer.set_handler(self._handle_telemetry_message)
            
            # Kafka producer for anomalies
            self.kafka_producer = KafkaStreamProducer()
            self.kafka_producer.connect()
            
            logger.info("Streaming infrastructure initialized")
        
        except Exception as e:
            logger.error(f"Failed to initialize streaming: {e}")
            logger.warning("Running in standalone mode without streaming")
    
    def _handle_telemetry_message(self, data: dict):
        """Handle incoming telemetry message"""
        try:
            # Parse message type
            msg_type = data.get('type', 'telemetry')
            
            if msg_type == 'telemetry':
                self._process_telemetry(data)
            elif msg_type == 'network_flow':
                self._process_network_flow(data)
            
            self.total_processed += 1
        
        except Exception as e:
            logger.error(f"Error handling message: {e}")
    
    def _process_telemetry(self, data: dict):
        """Process device telemetry"""
        try:
            # Create telemetry object
            telemetry = DeviceTelemetry(
                device_id=data['device_id'],
                timestamp=datetime.fromisoformat(data['timestamp']),
                device_type=DeviceType(data.get('device_type', 'unknown')),
                cpu_percent=data.get('cpu_percent', 0.0),
                memory_percent=data.get('memory_percent', 0.0),
                battery_percent=data.get('battery_percent'),
                temperature=data.get('temperature'),
                bytes_sent=data.get('bytes_sent', 0),
                bytes_received=data.get('bytes_received', 0),
                packets_sent=data.get('packets_sent', 0),
                packets_received=data.get('packets_received', 0)
            )
            
            # Extract features
            feature_vector = self.feature_extractor.extract_telemetry_features(telemetry)
            
            # Normalize features
            normalized_features = self.normalizer.normalize(feature_vector.features)
            
            # Run detection
            anomaly = self.ensemble.detect(
                device_id=telemetry.device_id,
                features=normalized_features,
                hour_of_day=feature_vector.hour_of_day
            )
            
            if anomaly:
                self.total_anomalies += 1
                logger.warning(f"Anomaly detected: {anomaly.anomaly_id}")
                
                # Handle response
                self.response_engine.handle_anomaly(anomaly)
                
                # Send to Kafka
                if self.kafka_producer:
                    self.kafka_producer.send_anomaly(anomaly)
        
        except Exception as e:
            logger.error(f"Error processing telemetry: {e}")
    
    def _process_network_flow(self, data: dict):
        """Process network flow"""
        try:
            flow = NetworkFlow(
                flow_id=data['flow_id'],
                timestamp=datetime.fromisoformat(data['timestamp']),
                src_device=data['src_device'],
                dst_device=data['dst_device'],
                src_ip=data['src_ip'],
                dst_ip=data['dst_ip'],
                src_port=data['src_port'],
                dst_port=data['dst_port'],
                protocol=data['protocol'],
                duration_ms=data['duration_ms'],
                bytes_transferred=data['bytes_transferred'],
                packet_count=data['packet_count'],
                inter_arrival_time_mean=data.get('inter_arrival_time_mean', 0.0),
                inter_arrival_time_std=data.get('inter_arrival_time_std', 0.0),
                packet_size_mean=data.get('packet_size_mean', 0.0),
                packet_size_std=data.get('packet_size_std', 0.0)
            )
            
            # Add to graph detector
            self.ensemble.graph_detector.add_flow(flow)
            
            # Periodically check for network-level anomalies
            if self.total_processed % 100 == 0:
                network_anomalies = self.ensemble.detect_network_level()
                for anomaly in network_anomalies:
                    self.total_anomalies += 1
                    self.response_engine.handle_anomaly(anomaly)
                    
                    if self.kafka_producer:
                        self.kafka_producer.send_anomaly(anomaly)
        
        except Exception as e:
            logger.error(f"Error processing network flow: {e}")
    
    def start(self):
        """Start the SENTINEL-IoT system"""
        logger.info("=" * 60)
        logger.info(f"Starting {config.system_name} v{config.version}")
        logger.info("=" * 60)
        
        self.running = True
        
        # Initialize streaming
        self.initialize_streaming()
        
        # Start processing
        if self.kafka_consumer:
            logger.info("Starting Kafka stream processing...")
            try:
                self.kafka_consumer.process_stream()
            except KeyboardInterrupt:
                logger.info("Interrupted by user")
        else:
            logger.warning("No streaming infrastructure available")
            logger.info("System ready for API-based processing")
            
            # Keep running for API mode
            try:
                while self.running:
                    import time
                    time.sleep(1)
            except KeyboardInterrupt:
                logger.info("Interrupted by user")
    
    def stop(self):
        """Stop the system"""
        logger.info("Stopping SENTINEL-IoT...")
        
        self.running = False
        
        if self.kafka_consumer:
            self.kafka_consumer.stop()
        
        if self.kafka_producer:
            self.kafka_producer.close()
        
        # Print statistics
        logger.info("=" * 60)
        logger.info("SENTINEL-IoT Statistics")
        logger.info("=" * 60)
        logger.info(f"Total messages processed: {self.total_processed}")
        logger.info(f"Total anomalies detected: {self.total_anomalies}")
        logger.info(f"Detection rate: {self.total_anomalies / max(self.total_processed, 1) * 100:.2f}%")
        
        stats = self.response_engine.get_statistics()
        logger.info(f"Quarantined devices: {len(stats['quarantined_devices'])}")
        logger.info(f"Containment actions: {stats['containment_actions']}")
        
        logger.info("=" * 60)
        logger.info("SENTINEL-IoT stopped successfully")

def main():
    """Main entry point"""
    # Configure logger
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level=config.log_level
    )
    logger.add(
        "logs/sentinel_{time}.log",
        rotation="100 MB",
        retention="30 days",
        level="INFO"
    )
    
    # Create and start system
    sentinel = SentinelIoT()
    sentinel.start()

if __name__ == "__main__":
    main()
