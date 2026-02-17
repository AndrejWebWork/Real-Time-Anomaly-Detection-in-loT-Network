"""
Feature Engineering for IoT Signals
Extracts statistical, temporal, and behavioral features from raw telemetry
"""

import numpy as np
from typing import Dict, List
from datetime import datetime
from collections import deque
from src.core.models import DeviceTelemetry, NetworkFlow, FeatureVector

class FeatureExtractor:
    """Real-time feature extraction with windowed statistics"""
    
    def __init__(self, window_size: int = 60):
        self.window_size = window_size
        self.device_windows: Dict[str, deque] = {}
    
    def extract_telemetry_features(self, telemetry: DeviceTelemetry) -> FeatureVector:
        """Extract features from device telemetry"""
        device_id = telemetry.device_id
        
        # Initialize window for new devices
        if device_id not in self.device_windows:
            self.device_windows[device_id] = deque(maxlen=self.window_size)
        
        self.device_windows[device_id].append(telemetry)
        window = list(self.device_windows[device_id])
        
        features = {}
        
        # Current state features
        features['cpu_percent'] = telemetry.cpu_percent
        features['memory_percent'] = telemetry.memory_percent
        features['battery_percent'] = telemetry.battery_percent or 100.0
        features['temperature'] = telemetry.temperature or 25.0
        
        # Network activity features
        features['bytes_sent'] = telemetry.bytes_sent
        features['bytes_received'] = telemetry.bytes_received
        features['packets_sent'] = telemetry.packets_sent
        features['packets_received'] = telemetry.packets_received
        features['network_ratio'] = (
            telemetry.bytes_sent / max(telemetry.bytes_received, 1)
        )
        
        # Windowed statistical features (if enough history)
        if len(window) >= 5:
            cpu_values = [t.cpu_percent for t in window]
            mem_values = [t.memory_percent for t in window]
            
            features['cpu_mean'] = np.mean(cpu_values)
            features['cpu_std'] = np.std(cpu_values)
            features['cpu_max'] = np.max(cpu_values)
            features['cpu_rate_of_change'] = cpu_values[-1] - cpu_values[-2]
            
            features['memory_mean'] = np.mean(mem_values)
            features['memory_std'] = np.std(mem_values)
            features['memory_trend'] = self._calculate_trend(mem_values)
            
            # Network activity patterns
            bytes_sent_series = [t.bytes_sent for t in window]
            features['network_burst_score'] = self._detect_burst(bytes_sent_series)
        
        # Temporal features
        ts = telemetry.timestamp
        features['hour_of_day'] = ts.hour
        features['day_of_week'] = ts.weekday()
        features['is_weekend'] = 1.0 if ts.weekday() >= 5 else 0.0
        features['minute_of_hour'] = ts.minute
        
        return FeatureVector(
            device_id=device_id,
            timestamp=telemetry.timestamp,
            features=features,
            hour_of_day=ts.hour,
            day_of_week=ts.weekday(),
            is_weekend=ts.weekday() >= 5,
            device_type=telemetry.device_type,
            location=telemetry.location
        )
    
    def extract_network_features(self, flow: NetworkFlow) -> Dict[str, float]:
        """Extract features from network flow"""
        features = {
            'duration_ms': flow.duration_ms,
            'bytes_transferred': flow.bytes_transferred,
            'packet_count': flow.packet_count,
            'bytes_per_packet': flow.bytes_transferred / max(flow.packet_count, 1),
            'packets_per_second': flow.packet_count / max(flow.duration_ms / 1000, 0.001),
            'inter_arrival_mean': flow.inter_arrival_time_mean,
            'inter_arrival_std': flow.inter_arrival_time_std,
            'packet_size_mean': flow.packet_size_mean,
            'packet_size_std': flow.packet_size_std,
            'is_encrypted': 1.0 if flow.is_encrypted else 0.0,
            'protocol_tcp': 1.0 if flow.protocol == 'TCP' else 0.0,
            'protocol_udp': 1.0 if flow.protocol == 'UDP' else 0.0,
            'protocol_mqtt': 1.0 if flow.protocol == 'MQTT' else 0.0,
        }
        
        # Port-based features (common IoT ports)
        features['is_mqtt_port'] = 1.0 if flow.dst_port == 1883 else 0.0
        features['is_coap_port'] = 1.0 if flow.dst_port == 5683 else 0.0
        features['is_http_port'] = 1.0 if flow.dst_port in [80, 8080] else 0.0
        features['is_https_port'] = 1.0 if flow.dst_port == 443 else 0.0
        
        return features
    
    def _calculate_trend(self, values: List[float]) -> float:
        """Calculate linear trend coefficient"""
        if len(values) < 2:
            return 0.0
        x = np.arange(len(values))
        coeffs = np.polyfit(x, values, 1)
        return coeffs[0]
    
    def _detect_burst(self, values: List[float]) -> float:
        """Detect burst activity (sudden spike)"""
        if len(values) < 3:
            return 0.0
        mean = np.mean(values[:-1])
        std = np.std(values[:-1])
        if std == 0:
            return 0.0
        z_score = (values[-1] - mean) / std
        return max(0.0, z_score)

class AdaptiveNormalizer:
    """Adaptive feature normalization with concept drift handling"""
    
    def __init__(self, alpha: float = 0.01):
        self.alpha = alpha  # Exponential moving average weight
        self.means: Dict[str, float] = {}
        self.stds: Dict[str, float] = {}
        self.initialized = False
    
    def normalize(self, features: Dict[str, float]) -> Dict[str, float]:
        """Normalize features with adaptive statistics"""
        normalized = {}
        
        for key, value in features.items():
            if key not in self.means:
                self.means[key] = value
                self.stds[key] = 1.0
                normalized[key] = 0.0
            else:
                # Update statistics
                self.means[key] = (1 - self.alpha) * self.means[key] + self.alpha * value
                deviation = abs(value - self.means[key])
                self.stds[key] = (1 - self.alpha) * self.stds[key] + self.alpha * deviation
                
                # Normalize
                if self.stds[key] > 0:
                    normalized[key] = (value - self.means[key]) / self.stds[key]
                else:
                    normalized[key] = 0.0
        
        return normalized
