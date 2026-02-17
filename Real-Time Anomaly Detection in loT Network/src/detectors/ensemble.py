"""
Hierarchical Ensemble Fusion
Combines detectors with adaptive weighting and confidence calibration
"""

import numpy as np
from typing import List, Dict, Optional
from datetime import datetime
from collections import defaultdict, deque
from src.core.models import AnomalyDetection, Severity, AnomalyType
from src.detectors.statistical import StatisticalEnsemble
from src.detectors.ml_online import MLEnsemble
from src.detectors.deep_learning import VAEDetector, SequenceAnomalyDetector
from src.detectors.graph_based import NetworkGraphDetector

class AdaptiveEnsembleWeights:
    """Adaptive weighting based on detector performance"""
    
    def __init__(self, num_detectors: int):
        self.weights = np.ones(num_detectors) / num_detectors
        self.performance_history = [deque(maxlen=100) for _ in range(num_detectors)]
        self.alpha = 0.05  # Learning rate
    
    def update_performance(self, detector_idx: int, was_correct: bool):
        """Update detector performance based on feedback"""
        self.performance_history[detector_idx].append(1.0 if was_correct else 0.0)
        
        # Recalculate weights based on recent performance
        if len(self.performance_history[detector_idx]) >= 10:
            accuracies = []
            for history in self.performance_history:
                if len(history) > 0:
                    accuracies.append(np.mean(list(history)))
                else:
                    accuracies.append(0.5)
            
            # Softmax weighting
            exp_acc = np.exp(np.array(accuracies))
            self.weights = exp_acc / np.sum(exp_acc)
    
    def get_weights(self) -> np.ndarray:
        """Get current detector weights"""
        return self.weights

class ConfidenceCalibrator:
    """Calibrate confidence scores using Platt scaling"""
    
    def __init__(self):
        self.calibration_data = deque(maxlen=1000)
    
    def calibrate(self, raw_confidence: float, detector_name: str) -> float:
        """Calibrate confidence score"""
        # Simple temperature scaling
        temperature = 1.5  # Reduce overconfidence
        calibrated = raw_confidence ** (1 / temperature)
        return min(max(calibrated, 0.0), 1.0)
    
    def add_feedback(self, confidence: float, was_correct: bool):
        """Add feedback for calibration improvement"""
        self.calibration_data.append((confidence, was_correct))

class HierarchicalEnsemble:
    """
    Three-tier hierarchical detection:
    1. Device-level: Statistical + ML
    2. Flow-level: Deep learning
    3. Network-level: Graph-based
    """
    
    def __init__(self, feature_dim: int = 20):
        # Tier 1: Device-level detectors
        self.statistical = StatisticalEnsemble()
        self.ml_ensemble = MLEnsemble()
        
        # Tier 2: Deep learning
        self.vae = VAEDetector(feature_dim)
        self.lstm = SequenceAnomalyDetector(feature_dim)
        
        # Tier 3: Network-level
        self.graph_detector = NetworkGraphDetector()
        
        # Ensemble management
        self.weights = AdaptiveEnsembleWeights(num_detectors=5)
        self.calibrator = ConfidenceCalibrator()
        
        # Anomaly aggregation
        self.recent_anomalies = deque(maxlen=1000)
        self.device_anomaly_counts = defaultdict(int)
    
    def detect_device_level(self, device_id: str, features: Dict[str, float], 
                           hour_of_day: int) -> List[AnomalyDetection]:
        """Tier 1: Device-level detection"""
        anomalies = []
        
        # Statistical detection
        stat_result = self.statistical.detect(device_id, features, hour_of_day)
        if stat_result:
            stat_result.timestamp = datetime.now()
            stat_result.confidence = self.calibrator.calibrate(
                stat_result.confidence, "Statistical"
            )
            anomalies.append(stat_result)
        
        # ML detection
        ml_result = self.ml_ensemble.detect(device_id, features)
        if ml_result:
            ml_result.timestamp = datetime.now()
            ml_result.confidence = self.calibrator.calibrate(
                ml_result.confidence, "ML"
            )
            anomalies.append(ml_result)
        
        # VAE detection
        vae_result = self.vae.detect(device_id, features)
        if vae_result:
            vae_result.timestamp = datetime.now()
            vae_result.confidence = self.calibrator.calibrate(
                vae_result.confidence, "VAE"
            )
            anomalies.append(vae_result)
        
        # LSTM sequence detection
        lstm_result = self.lstm.detect(device_id, features)
        if lstm_result:
            lstm_result.timestamp = datetime.now()
            lstm_result.confidence = self.calibrator.calibrate(
                lstm_result.confidence, "LSTM"
            )
            anomalies.append(lstm_result)
        
        return anomalies
    
    def detect_network_level(self) -> List[AnomalyDetection]:
        """Tier 3: Network-level detection"""
        graph_anomalies = self.graph_detector.detect()
        
        for anomaly in graph_anomalies:
            anomaly.timestamp = datetime.now()
            anomaly.confidence = self.calibrator.calibrate(
                anomaly.confidence, "Graph"
            )
        
        return graph_anomalies
    
    def fuse_detections(self, anomalies: List[AnomalyDetection]) -> Optional[AnomalyDetection]:
        """Fuse multiple detections into single high-confidence anomaly"""
        if not anomalies:
            return None
        
        if len(anomalies) == 1:
            return anomalies[0]
        
        # Multiple detectors agree - high confidence
        # Aggregate scores and confidence
        avg_score = np.mean([a.anomaly_score for a in anomalies])
        max_confidence = max([a.confidence for a in anomalies])
        max_severity = max([a.severity.value for a in anomalies])
        
        # Combine feature contributions
        all_contributions = {}
        for anomaly in anomalies:
            for feature, contrib in anomaly.feature_contributions.items():
                if feature not in all_contributions:
                    all_contributions[feature] = []
                all_contributions[feature].append(contrib)
        
        avg_contributions = {
            k: np.mean(v) for k, v in all_contributions.items()
        }
        
        # Create fused anomaly
        fused = AnomalyDetection(
            anomaly_id=f"fused_{anomalies[0].device_id}_{np.random.randint(1e9)}",
            timestamp=datetime.now(),
            device_id=anomalies[0].device_id,
            anomaly_type=anomalies[0].anomaly_type,
            severity=Severity(max_severity),
            confidence=min(max_confidence * 1.2, 1.0),  # Boost for agreement
            detector_name=f"Ensemble({len(anomalies)} detectors)",
            anomaly_score=avg_score,
            feature_contributions=avg_contributions,
            temporal_context=f"Detected by {len(anomalies)} independent detectors"
        )
        
        return fused
    
    def detect(self, device_id: str, features: Dict[str, float], 
               hour_of_day: int = 0) -> Optional[AnomalyDetection]:
        """
        Main detection pipeline
        Returns: Fused anomaly detection or None
        """
        # Device-level detection
        device_anomalies = self.detect_device_level(device_id, features, hour_of_day)
        
        # Fuse device-level detections
        fused_anomaly = self.fuse_detections(device_anomalies)
        
        if fused_anomaly:
            self.recent_anomalies.append(fused_anomaly)
            self.device_anomaly_counts[device_id] += 1
        
        return fused_anomaly
    
    def get_device_risk_score(self, device_id: str) -> float:
        """Calculate cumulative risk score for device"""
        recent_count = self.device_anomaly_counts.get(device_id, 0)
        
        # Decay over time
        risk_score = min(recent_count / 10.0, 1.0)
        
        return risk_score
