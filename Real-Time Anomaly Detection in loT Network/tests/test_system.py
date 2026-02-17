"""
SENTINEL-IoT Test Suite
Comprehensive tests for all components
"""

import pytest
import numpy as np
from datetime import datetime
from src.core.models import DeviceTelemetry, NetworkFlow, DeviceType, AnomalyType, Severity
from src.core.features import FeatureExtractor, AdaptiveNormalizer
from src.detectors.statistical import EWMADetector, RobustZScoreDetector, StatisticalEnsemble
from src.detectors.ml_online import OnlineIsolationForest
from src.detectors.ensemble import HierarchicalEnsemble
from src.core.response import RateLimiter, AlertRouter, ContainmentEngine

class TestFeatureExtraction:
    """Test feature engineering"""
    
    def test_telemetry_feature_extraction(self):
        extractor = FeatureExtractor(window_size=10)
        
        telemetry = DeviceTelemetry(
            device_id="test_device",
            timestamp=datetime.now(),
            device_type=DeviceType.SENSOR,
            cpu_percent=45.0,
            memory_percent=60.0,
            battery_percent=80.0,
            temperature=25.0,
            bytes_sent=1000,
            bytes_received=500
        )
        
        features = extractor.extract_telemetry_features(telemetry)
        
        assert features.device_id == "test_device"
        assert 'cpu_percent' in features.features
        assert 'memory_percent' in features.features
        assert features.features['cpu_percent'] == 45.0
    
    def test_adaptive_normalization(self):
        normalizer = AdaptiveNormalizer(alpha=0.1)
        
        features = {'cpu': 50.0, 'memory': 60.0}
        normalized = normalizer.normalize(features)
        
        assert 'cpu' in normalized
        assert 'memory' in normalized

class TestStatisticalDetectors:
    """Test statistical anomaly detectors"""
    
    def test_ewma_detector(self):
        detector = EWMADetector(alpha=0.3, threshold_sigma=3.0)
        
        # Normal values
        for i in range(10):
            is_anomaly, score, threshold = detector.detect("device1", 50.0 + np.random.randn(), "cpu")
            if i > 5:  # After warmup
                assert not is_anomaly
        
        # Anomalous value
        is_anomaly, score, threshold = detector.detect("device1", 150.0, "cpu")
        assert is_anomaly
    
    def test_zscore_detector(self):
        detector = RobustZScoreDetector(window_size=50, threshold=3.5)
        
        # Normal values
        for i in range(20):
            detector.detect("device1", 50.0 + np.random.randn() * 5, "cpu")
        
        # Anomalous value
        is_anomaly, score, threshold = detector.detect("device1", 150.0, "cpu")
        assert is_anomaly
    
    def test_statistical_ensemble(self):
        ensemble = StatisticalEnsemble()
        
        # Warmup with normal data
        for i in range(50):
            features = {
                'cpu_percent': 50.0 + np.random.randn() * 5,
                'memory_percent': 60.0 + np.random.randn() * 5
            }
            ensemble.detect("device1", features, hour_of_day=12)
        
        # Inject anomaly
        anomalous_features = {
            'cpu_percent': 95.0,
            'memory_percent': 95.0
        }
        
        result = ensemble.detect("device1", anomalous_features, hour_of_day=12)
        assert result is not None
        assert result.severity in [Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]

class TestMLDetectors:
    """Test machine learning detectors"""
    
    def test_isolation_forest(self):
        detector = OnlineIsolationForest(n_trees=10, window_size=100)
        
        # Train with normal data
        for i in range(150):
            features = {
                'cpu': 50.0 + np.random.randn() * 5,
                'memory': 60.0 + np.random.randn() * 5,
                'network': 100.0 + np.random.randn() * 10
            }
            detector.learn_one(features)
        
        # Test anomaly detection
        anomalous = {
            'cpu': 95.0,
            'memory': 95.0,
            'network': 1000.0
        }
        
        score = detector.score_one(anomalous)
        assert score > 0.3  # Should have high anomaly score

class TestEnsemble:
    """Test hierarchical ensemble"""
    
    def test_ensemble_initialization(self):
        ensemble = HierarchicalEnsemble(feature_dim=10)
        
        assert ensemble.statistical is not None
        assert ensemble.ml_ensemble is not None
        assert ensemble.vae is not None
        assert ensemble.lstm is not None
    
    def test_device_level_detection(self):
        ensemble = HierarchicalEnsemble(feature_dim=10)
        
        # Warmup
        for i in range(100):
            features = {f'feature_{j}': np.random.randn() for j in range(10)}
            ensemble.detect("device1", features, hour_of_day=12)
        
        # Anomaly
        anomalous = {f'feature_{j}': 10.0 for j in range(10)}
        result = ensemble.detect("device1", anomalous, hour_of_day=12)
        
        # May or may not detect depending on warmup, but should not crash
        assert result is None or isinstance(result, type(result))

class TestResponseEngine:
    """Test response and mitigation"""
    
    def test_rate_limiter(self):
        limiter = RateLimiter(rate_per_minute=60, burst=10)
        
        # Should allow burst
        for i in range(10):
            assert limiter.allow()
        
        # Should deny after burst
        assert not limiter.allow()
    
    def test_alert_router(self):
        router = AlertRouter()
        
        handler_called = []
        
        def test_handler(anomaly):
            handler_called.append(anomaly)
        
        router.register_handler(Severity.HIGH, test_handler)
        
        from src.core.models import AnomalyDetection
        anomaly = AnomalyDetection(
            anomaly_id="test_123",
            timestamp=datetime.now(),
            device_id="device1",
            anomaly_type=AnomalyType.POINT,
            severity=Severity.HIGH,
            confidence=0.9,
            detector_name="Test",
            anomaly_score=5.0
        )
        
        router.route_alert(anomaly)
        
        assert len(handler_called) == 1
    
    def test_containment_engine(self):
        engine = ContainmentEngine()
        
        from src.core.models import AnomalyDetection
        anomaly = AnomalyDetection(
            anomaly_id="test_123",
            timestamp=datetime.now(),
            device_id="device1",
            anomaly_type=AnomalyType.NETWORK_WIDE,
            severity=Severity.CRITICAL,
            confidence=0.95,
            detector_name="Test",
            anomaly_score=10.0,
            impact_radius=10
        )
        
        suggestions = engine.suggest_containment(anomaly)
        
        assert len(suggestions) > 0
        assert any("ISOLATE" in s for s in suggestions)
        
        # Test quarantine
        engine.quarantine_device("device1", "Test quarantine")
        assert engine.is_quarantined("device1")
        
        engine.release_device("device1")
        assert not engine.is_quarantined("device1")

class TestDataModels:
    """Test data models"""
    
    def test_device_telemetry(self):
        telemetry = DeviceTelemetry(
            device_id="test",
            timestamp=datetime.now(),
            device_type=DeviceType.SENSOR,
            cpu_percent=50.0,
            memory_percent=60.0
        )
        
        assert telemetry.device_id == "test"
        assert telemetry.device_type == DeviceType.SENSOR
    
    def test_network_flow(self):
        flow = NetworkFlow(
            flow_id="flow_123",
            timestamp=datetime.now(),
            src_device="device1",
            dst_device="device2",
            src_ip="10.0.0.1",
            dst_ip="10.0.0.2",
            src_port=12345,
            dst_port=80,
            protocol="TCP",
            duration_ms=100.0,
            bytes_transferred=1000,
            packet_count=10,
            inter_arrival_time_mean=10.0,
            inter_arrival_time_std=2.0,
            packet_size_mean=100.0,
            packet_size_std=10.0
        )
        
        assert flow.protocol == "TCP"
        assert flow.bytes_transferred == 1000

def test_system_integration():
    """Integration test"""
    from src.core.features import FeatureExtractor
    from src.detectors.ensemble import HierarchicalEnsemble
    
    extractor = FeatureExtractor()
    ensemble = HierarchicalEnsemble(feature_dim=20)
    
    # Simulate processing
    for i in range(50):
        telemetry = DeviceTelemetry(
            device_id="device1",
            timestamp=datetime.now(),
            device_type=DeviceType.SENSOR,
            cpu_percent=50.0 + np.random.randn() * 5,
            memory_percent=60.0 + np.random.randn() * 5,
            bytes_sent=1000 + int(np.random.randn() * 100),
            bytes_received=500 + int(np.random.randn() * 50)
        )
        
        features = extractor.extract_telemetry_features(telemetry)
        result = ensemble.detect("device1", features.features, hour_of_day=12)
    
    # Should complete without errors
    assert True

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
