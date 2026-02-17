"""
Statistical Anomaly Detectors
Lightweight, edge-friendly detectors: EWMA, Z-score, MAD
"""

import numpy as np
from typing import Dict, Optional, Tuple
from collections import deque
from src.core.models import AnomalyDetection, AnomalyType, Severity
from src.core.config import config

class EWMADetector:
    """Exponentially Weighted Moving Average detector with adaptive thresholds"""
    
    def __init__(self, alpha: float = None, threshold_sigma: float = 3.0):
        self.alpha = alpha or config.detection.ewma_alpha
        self.threshold_sigma = threshold_sigma
        self.ewma: Dict[str, float] = {}
        self.variance: Dict[str, float] = {}
    
    def detect(self, device_id: str, value: float, feature_name: str) -> Tuple[bool, float, float]:
        """
        Detect anomaly using EWMA
        Returns: (is_anomaly, score, threshold)
        """
        key = f"{device_id}_{feature_name}"
        
        # Initialize
        if key not in self.ewma:
            self.ewma[key] = value
            self.variance[key] = 0.0
            return False, 0.0, 0.0
        
        # Update EWMA
        prev_ewma = self.ewma[key]
        self.ewma[key] = self.alpha * value + (1 - self.alpha) * prev_ewma
        
        # Update variance estimate
        deviation = abs(value - prev_ewma)
        self.variance[key] = self.alpha * (deviation ** 2) + (1 - self.alpha) * self.variance[key]
        
        # Calculate threshold
        std = np.sqrt(self.variance[key])
        threshold = self.threshold_sigma * std
        
        # Detect anomaly
        score = abs(value - self.ewma[key])
        is_anomaly = score > threshold if threshold > 0 else False
        
        return is_anomaly, score, threshold

class RobustZScoreDetector:
    """Z-score detector using Median Absolute Deviation (MAD) for robustness"""
    
    def __init__(self, window_size: int = 100, threshold: float = None):
        self.window_size = window_size
        self.threshold = threshold or config.detection.mad_threshold
        self.windows: Dict[str, deque] = {}
    
    def detect(self, device_id: str, value: float, feature_name: str) -> Tuple[bool, float, float]:
        """
        Detect anomaly using robust Z-score (MAD)
        Returns: (is_anomaly, score, threshold)
        """
        key = f"{device_id}_{feature_name}"
        
        # Initialize window
        if key not in self.windows:
            self.windows[key] = deque(maxlen=self.window_size)
        
        self.windows[key].append(value)
        
        # Need minimum samples
        if len(self.windows[key]) < 10:
            return False, 0.0, 0.0
        
        # Calculate median and MAD
        values = np.array(self.windows[key])
        median = np.median(values)
        mad = np.median(np.abs(values - median))
        
        # Avoid division by zero
        if mad < 1e-6:
            return False, 0.0, 0.0
        
        # Modified Z-score
        z_score = 0.6745 * (value - median) / mad
        
        is_anomaly = abs(z_score) > self.threshold
        
        return is_anomaly, abs(z_score), self.threshold

class AdaptiveThresholdDetector:
    """Adaptive threshold with seasonal decomposition awareness"""
    
    def __init__(self, window_size: int = 1000, percentile: float = 95.0):
        self.window_size = window_size
        self.percentile = percentile
        self.windows: Dict[str, deque] = {}
        self.hourly_baselines: Dict[str, Dict[int, float]] = {}
    
    def detect(self, device_id: str, value: float, feature_name: str, 
               hour_of_day: int) -> Tuple[bool, float, float]:
        """
        Detect anomaly with time-aware adaptive thresholds
        Returns: (is_anomaly, score, threshold)
        """
        key = f"{device_id}_{feature_name}"
        
        # Initialize
        if key not in self.windows:
            self.windows[key] = deque(maxlen=self.window_size)
            self.hourly_baselines[key] = {}
        
        self.windows[key].append((hour_of_day, value))
        
        # Build hourly baseline
        if hour_of_day not in self.hourly_baselines[key]:
            hourly_values = [v for h, v in self.windows[key] if h == hour_of_day]
            if len(hourly_values) >= 5:
                self.hourly_baselines[key][hour_of_day] = np.percentile(hourly_values, self.percentile)
            else:
                return False, 0.0, 0.0
        
        # Get threshold for current hour
        threshold = self.hourly_baselines[key].get(hour_of_day, float('inf'))
        
        # Calculate score
        score = value
        is_anomaly = value > threshold
        
        return is_anomaly, score, threshold

class StatisticalEnsemble:
    """Ensemble of statistical detectors with voting"""
    
    def __init__(self):
        self.ewma = EWMADetector()
        self.zscore = RobustZScoreDetector()
        self.adaptive = AdaptiveThresholdDetector()
    
    def detect(self, device_id: str, features: Dict[str, float], 
               hour_of_day: int = 0) -> Optional[AnomalyDetection]:
        """
        Run ensemble detection
        Returns anomaly if multiple detectors agree
        """
        votes = 0
        total_score = 0.0
        anomalous_features = {}
        
        for feature_name, value in features.items():
            # Skip categorical features
            if feature_name in ['is_weekend', 'protocol_tcp', 'protocol_udp']:
                continue
            
            # Run detectors
            ewma_anomaly, ewma_score, _ = self.ewma.detect(device_id, value, feature_name)
            zscore_anomaly, zscore_score, _ = self.zscore.detect(device_id, value, feature_name)
            adaptive_anomaly, adaptive_score, _ = self.adaptive.detect(
                device_id, value, feature_name, hour_of_day
            )
            
            # Count votes
            detector_votes = sum([ewma_anomaly, zscore_anomaly, adaptive_anomaly])
            
            if detector_votes >= 2:  # Majority voting
                votes += 1
                total_score += (ewma_score + zscore_score + adaptive_score) / 3
                anomalous_features[feature_name] = (ewma_score + zscore_score + adaptive_score) / 3
        
        # Require at least 2 anomalous features
        if votes >= 2:
            avg_score = total_score / votes
            
            # Determine severity based on score
            if avg_score > 10:
                severity = Severity.CRITICAL
            elif avg_score > 5:
                severity = Severity.HIGH
            elif avg_score > 3:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW
            
            return AnomalyDetection(
                anomaly_id=f"stat_{device_id}_{np.random.randint(1e9)}",
                timestamp=None,  # Set by caller
                device_id=device_id,
                anomaly_type=AnomalyType.POINT,
                severity=severity,
                confidence=min(votes / len(features), 1.0),
                detector_name="StatisticalEnsemble",
                anomaly_score=avg_score,
                feature_contributions=anomalous_features
            )
        
        return None
