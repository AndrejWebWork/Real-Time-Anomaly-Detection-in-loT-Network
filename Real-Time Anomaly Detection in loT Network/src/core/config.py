"""
SENTINEL-IoT Configuration
Global system configuration with security, performance, and detection parameters
"""

from dataclasses import dataclass, field
from typing import Dict, List
import os

@dataclass
class StreamingConfig:
    """Streaming infrastructure configuration"""
    kafka_bootstrap_servers: List[str] = field(default_factory=lambda: ["localhost:9092"])
    mqtt_broker: str = "localhost"
    mqtt_port: int = 1883
    consumer_group: str = "sentinel-detectors"
    topics: Dict[str, str] = field(default_factory=lambda: {
        "raw_telemetry": "iot.telemetry.raw",
        "network_flows": "iot.network.flows",
        "device_events": "iot.device.events",
        "anomalies": "iot.anomalies.detected"
    })

@dataclass
class DetectionConfig:
    """Anomaly detection parameters"""
    # Statistical thresholds
    zscore_threshold: float = 3.0
    ewma_alpha: float = 0.3
    mad_threshold: float = 3.5
    
    # ML model parameters
    isolation_forest_contamination: float = 0.1
    isolation_forest_n_estimators: int = 100
    
    # Deep learning
    autoencoder_latent_dim: int = 16
    lstm_hidden_size: int = 64
    sequence_length: int = 50
    
    # Ensemble
    min_detector_agreement: int = 2
    confidence_threshold: float = 0.7
    
    # Adaptive learning
    drift_detection_window: int = 1000
    adaptation_rate: float = 0.01
    cold_start_samples: int = 100

@dataclass
class PerformanceConfig:
    """Performance and resource limits"""
    max_latency_ms: int = 100
    batch_size: int = 32
    window_size_seconds: int = 60
    max_memory_mb: int = 2048
    num_workers: int = 4

@dataclass
class SecurityConfig:
    """Security and privacy settings"""
    enable_tls: bool = False
    data_retention_days: int = 30
    anonymize_device_ids: bool = True
    alert_rate_limit_per_minute: int = 100
    max_alert_burst: int = 20

@dataclass
class DatabaseConfig:
    """Database connection settings"""
    db_type: str = "postgresql"
    host: str = "localhost"
    port: int = 5432
    database: str = "sentinel_iot"
    user: str = "sentinel"
    password: str = os.getenv("DB_PASSWORD", "sentinel_secure_2024")

@dataclass
class SentinelConfig:
    """Master configuration"""
    streaming: StreamingConfig = field(default_factory=StreamingConfig)
    detection: DetectionConfig = field(default_factory=DetectionConfig)
    performance: PerformanceConfig = field(default_factory=PerformanceConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    
    # System metadata
    system_name: str = "SENTINEL-IoT"
    version: str = "1.0.0"
    log_level: str = "INFO"

# Global configuration instance
config = SentinelConfig()
