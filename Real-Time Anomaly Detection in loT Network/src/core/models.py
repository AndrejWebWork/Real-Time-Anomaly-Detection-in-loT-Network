"""
IoT Data Models & Signal Definitions
Defines telemetry, network flows, and device event structures
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional, List
from enum import Enum

class DeviceType(Enum):
    """IoT device categories"""
    SENSOR = "sensor"
    ACTUATOR = "actuator"
    GATEWAY = "gateway"
    CAMERA = "camera"
    CONTROLLER = "controller"
    UNKNOWN = "unknown"

class AnomalyType(Enum):
    """Anomaly classification taxonomy"""
    POINT = "point"  # Single outlier
    CONTEXTUAL = "contextual"  # Time/location dependent
    COLLECTIVE = "collective"  # Coordinated pattern
    DRIFT = "drift"  # Behavioral change
    NETWORK_WIDE = "network_wide"  # Distributed threat

class Severity(Enum):
    """Anomaly severity levels"""
    INFO = 1
    LOW = 2
    MEDIUM = 3
    HIGH = 4
    CRITICAL = 5

@dataclass
class DeviceTelemetry:
    """Device telemetry signal"""
    device_id: str
    timestamp: datetime
    device_type: DeviceType
    
    # Resource metrics
    cpu_percent: float
    memory_percent: float
    battery_percent: Optional[float] = None
    temperature: Optional[float] = None
    
    # Sensor readings (flexible)
    sensor_values: Dict[str, float] = field(default_factory=dict)
    
    # Network activity
    bytes_sent: int = 0
    bytes_received: int = 0
    packets_sent: int = 0
    packets_received: int = 0
    
    # Metadata
    location: Optional[str] = None
    firmware_version: Optional[str] = None

@dataclass
class NetworkFlow:
    """Network flow metadata"""
    flow_id: str
    timestamp: datetime
    
    # Connection info
    src_device: str
    dst_device: str
    src_ip: str
    dst_ip: str
    src_port: int
    dst_port: int
    protocol: str  # TCP, UDP, MQTT, CoAP, HTTP
    
    # Flow statistics
    duration_ms: float
    bytes_transferred: int
    packet_count: int
    
    # Behavioral features
    inter_arrival_time_mean: float
    inter_arrival_time_std: float
    packet_size_mean: float
    packet_size_std: float
    
    # Flags
    is_encrypted: bool = False
    connection_state: str = "established"

@dataclass
class DeviceEvent:
    """Device lifecycle and behavioral events"""
    event_id: str
    device_id: str
    timestamp: datetime
    event_type: str  # boot, shutdown, config_change, error, etc.
    
    # Event details
    description: str
    severity: Severity
    metadata: Dict[str, any] = field(default_factory=dict)

@dataclass
class AnomalyDetection:
    """Detected anomaly with full context"""
    anomaly_id: str
    timestamp: datetime
    
    # Source information
    device_id: Optional[str] = None
    affected_devices: List[str] = field(default_factory=list)
    
    # Classification
    anomaly_type: AnomalyType = AnomalyType.POINT
    severity: Severity = Severity.MEDIUM
    confidence: float = 0.0  # 0-1
    
    # Detection details
    detector_name: str = ""
    anomaly_score: float = 0.0
    threshold: float = 0.0
    
    # Explainability
    feature_contributions: Dict[str, float] = field(default_factory=dict)
    temporal_context: str = ""
    
    # Impact assessment
    impact_radius: int = 1  # Number of affected devices/subnets
    estimated_risk: str = "unknown"
    
    # Raw data reference
    raw_data: Dict = field(default_factory=dict)

@dataclass
class FeatureVector:
    """Extracted features for detection"""
    device_id: str
    timestamp: datetime
    
    # Statistical features
    features: Dict[str, float] = field(default_factory=dict)
    
    # Temporal features
    hour_of_day: int = 0
    day_of_week: int = 0
    is_weekend: bool = False
    
    # Contextual
    device_type: DeviceType = DeviceType.UNKNOWN
    location: Optional[str] = None
