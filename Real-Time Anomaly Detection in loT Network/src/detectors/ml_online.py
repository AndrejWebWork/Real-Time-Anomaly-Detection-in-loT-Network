"""
Online Machine Learning Detectors
Incremental learning with River: Isolation Forest, One-Class SVM, LOF
"""

import numpy as np
from typing import Dict, Optional, List
from river import anomaly, preprocessing
from src.core.models import AnomalyDetection, AnomalyType, Severity
from src.core.config import config

class OnlineIsolationForest:
    """Incremental Isolation Forest using Half-Space Trees"""
    
    def __init__(self, n_trees: int = 25, height: int = 8, window_size: int = 250):
        self.model = anomaly.HalfSpaceTrees(
            n_trees=n_trees,
            height=height,
            window_size=window_size,
            seed=42
        )
        self.scaler = preprocessing.StandardScaler()
        self.sample_count = 0
        self.threshold = 0.6  # Anomaly score threshold
    
    def learn_one(self, features: Dict[str, float]):
        """Incremental learning from one sample"""
        self.scaler.learn_one(features)
        scaled = self.scaler.transform_one(features)
        self.model.learn_one(scaled)
        self.sample_count += 1
    
    def score_one(self, features: Dict[str, float]) -> float:
        """Score anomaly for one sample"""
        if self.sample_count < config.detection.cold_start_samples:
            return 0.0
        
        scaled = self.scaler.transform_one(features)
        score = self.model.score_one(scaled)
        return score
    
    def detect(self, device_id: str, features: Dict[str, float]) -> Optional[AnomalyDetection]:
        """Detect anomaly and learn incrementally"""
        score = self.score_one(features)
        
        # Learn from this sample
        self.learn_one(features)
        
        if score > self.threshold:
            # Normalize score to 0-1
            confidence = min(score / 1.0, 1.0)
            
            severity = Severity.HIGH if score > 0.8 else Severity.MEDIUM
            
            return AnomalyDetection(
                anomaly_id=f"iforest_{device_id}_{np.random.randint(1e9)}",
                timestamp=None,
                device_id=device_id,
                anomaly_type=AnomalyType.POINT,
                severity=severity,
                confidence=confidence,
                detector_name="OnlineIsolationForest",
                anomaly_score=score,
                threshold=self.threshold
            )
        
        return None

class OnlineLocalOutlierFactor:
    """Streaming Local Outlier Factor"""
    
    def __init__(self, n_neighbors: int = 20, window_size: int = 1000):
        # River doesn't have LOF, use custom implementation with sliding window
        self.n_neighbors = n_neighbors
        self.window_size = window_size
        self.samples: List[Dict[str, float]] = []
        self.scaler = preprocessing.StandardScaler()
        self.threshold = 1.5
    
    def learn_one(self, features: Dict[str, float]):
        """Add sample to window"""
        self.scaler.learn_one(features)
        scaled = self.scaler.transform_one(features)
        self.samples.append(scaled)
        
        # Maintain window size
        if len(self.samples) > self.window_size:
            self.samples.pop(0)
    
    def score_one(self, features: Dict[str, float]) -> float:
        """Calculate LOF score"""
        if len(self.samples) < self.n_neighbors:
            return 0.0
        
        scaled = self.scaler.transform_one(features)
        
        # Calculate k-nearest neighbors distances
        distances = []
        for sample in self.samples[-self.window_size:]:
            dist = self._euclidean_distance(scaled, sample)
            distances.append(dist)
        
        distances.sort()
        k_distances = distances[:self.n_neighbors]
        
        # Simplified LOF: ratio of local density
        local_density = 1.0 / (np.mean(k_distances) + 1e-6)
        
        # Compare with neighbors' densities
        neighbor_densities = []
        for i in range(min(self.n_neighbors, len(self.samples))):
            sample_distances = []
            for other_sample in self.samples:
                dist = self._euclidean_distance(self.samples[-(i+1)], other_sample)
                sample_distances.append(dist)
            sample_distances.sort()
            neighbor_densities.append(1.0 / (np.mean(sample_distances[:self.n_neighbors]) + 1e-6))
        
        avg_neighbor_density = np.mean(neighbor_densities) if neighbor_densities else 1.0
        lof_score = avg_neighbor_density / (local_density + 1e-6)
        
        return lof_score
    
    def _euclidean_distance(self, a: Dict[str, float], b: Dict[str, float]) -> float:
        """Calculate Euclidean distance between feature dicts"""
        keys = set(a.keys()) & set(b.keys())
        return np.sqrt(sum((a[k] - b[k]) ** 2 for k in keys))
    
    def detect(self, device_id: str, features: Dict[str, float]) -> Optional[AnomalyDetection]:
        """Detect anomaly using LOF"""
        score = self.score_one(features)
        
        # Learn from sample
        self.learn_one(features)
        
        if score > self.threshold:
            confidence = min((score - 1.0) / 2.0, 1.0)
            severity = Severity.HIGH if score > 2.5 else Severity.MEDIUM
            
            return AnomalyDetection(
                anomaly_id=f"lof_{device_id}_{np.random.randint(1e9)}",
                timestamp=None,
                device_id=device_id,
                anomaly_type=AnomalyType.CONTEXTUAL,
                severity=severity,
                confidence=confidence,
                detector_name="OnlineLOF",
                anomaly_score=score,
                threshold=self.threshold
            )
        
        return None

class MLEnsemble:
    """Ensemble of online ML detectors"""
    
    def __init__(self):
        self.iforest = OnlineIsolationForest()
        self.lof = OnlineLocalOutlierFactor()
    
    def detect(self, device_id: str, features: Dict[str, float]) -> Optional[AnomalyDetection]:
        """Run ML ensemble detection"""
        # Get detections from both models
        iforest_result = self.iforest.detect(device_id, features)
        lof_result = self.lof.detect(device_id, features)
        
        # If both detect anomaly, return higher severity
        if iforest_result and lof_result:
            if iforest_result.anomaly_score > lof_result.anomaly_score:
                iforest_result.confidence = 0.9  # High confidence from agreement
                return iforest_result
            else:
                lof_result.confidence = 0.9
                return lof_result
        
        # If only one detects, return with moderate confidence
        if iforest_result:
            iforest_result.confidence *= 0.7
            return iforest_result
        
        if lof_result:
            lof_result.confidence *= 0.7
            return lof_result
        
        return None
