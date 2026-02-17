# 🚀 SENTINEL-IoT Quick Start Guide

## Prerequisites

- Python 3.8 or higher
- Docker and Docker Compose
- 4GB RAM minimum
- 10GB disk space

---

## Installation Steps

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

**Note**: This installs all free, open-source libraries. No API keys or paid services required.

---

### 2. Start Infrastructure

```bash
docker-compose up -d
```

This starts:
- **Redpanda** (Kafka-compatible broker) on port 9092
- **Mosquitto** (MQTT broker) on port 1883
- **PostgreSQL** (database) on port 5432
- **Prometheus** (metrics) on port 9090
- **Grafana** (dashboards) on port 3000

**Verify services are running:**

```bash
docker-compose ps
```

All services should show "Up" status.

---

### 3. Run SENTINEL-IoT System

```bash
python src/main.py
```

**Expected output:**
```
2024-01-15 10:00:00 | INFO     | Starting SENTINEL-IoT v1.0.0
2024-01-15 10:00:01 | INFO     | Initializing streaming infrastructure...
2024-01-15 10:00:02 | INFO     | Connected to Kafka: ['iot.telemetry.raw', 'iot.network.flows']
2024-01-15 10:00:03 | INFO     | Kafka producer connected
2024-01-15 10:00:04 | INFO     | Starting Kafka stream processing...
```

---

### 4. Run Data Simulator (Separate Terminal)

```bash
python src/utils/simulator.py --devices 50 --duration 3600 --rate 1.0
```

**Parameters:**
- `--devices`: Number of IoT devices to simulate (default: 50)
- `--duration`: Simulation duration in seconds (default: 3600)
- `--rate`: Messages per second per device (default: 1.0)

**Expected output:**
```
2024-01-15 10:00:05 | INFO     | Starting simulation with 50 devices
2024-01-15 10:00:05 | INFO     | Duration: 3600s, Rate: 1.0 msg/sec/device
2024-01-15 10:00:10 | INFO     | Generated 1000 messages (200.00 msg/sec)
```

---

### 5. Monitor System

#### View Logs

SENTINEL-IoT logs are displayed in the terminal and saved to `logs/` directory.

**Watch for anomaly detections:**
```
2024-01-15 10:05:23 | WARNING  | ANOMALY DETECTED | Device: device_0042 | Type: POINT | Severity: HIGH | Confidence: 87.50% | Score: 8.45
```

#### Grafana Dashboard

1. Open browser: http://localhost:3000
2. Login: `admin` / `admin`
3. Navigate to Dashboards → SENTINEL-IoT

**Metrics displayed:**
- Anomalies detected per minute
- Detection latency (p50, p95, p99)
- Throughput (messages/sec)
- Quarantined devices
- Alert statistics by severity

#### Prometheus Metrics

Open browser: http://localhost:9090

**Example queries:**
- `sentinel_anomalies_total`: Total anomalies detected
- `sentinel_latency_seconds`: Detection latency
- `sentinel_throughput`: Messages per second

---

## Testing

### Run Test Suite

```bash
pytest tests/test_system.py -v
```

**Expected output:**
```
tests/test_system.py::TestFeatureExtraction::test_telemetry_feature_extraction PASSED
tests/test_system.py::TestFeatureExtraction::test_adaptive_normalization PASSED
tests/test_system.py::TestStatisticalDetectors::test_ewma_detector PASSED
tests/test_system.py::TestStatisticalDetectors::test_zscore_detector PASSED
...
======================== 15 passed in 12.34s ========================
```

---

## Configuration

### Edit Configuration

Edit `src/core/config.py` to customize:

**Detection parameters:**
```python
zscore_threshold: float = 3.0  # Sensitivity (lower = more sensitive)
ewma_alpha: float = 0.3  # Smoothing factor
confidence_threshold: float = 0.7  # Minimum confidence to alert
```

**Performance:**
```python
max_latency_ms: int = 100  # Target latency
batch_size: int = 32  # Processing batch size
window_size_seconds: int = 60  # Feature window
```

**Security:**
```python
alert_rate_limit_per_minute: int = 100  # Max alerts per minute
data_retention_days: int = 30  # Data retention period
```

---

## Troubleshooting

### Issue: "Failed to connect to Kafka"

**Solution:**
```bash
# Check if Redpanda is running
docker-compose ps redpanda

# Restart Redpanda
docker-compose restart redpanda

# Check logs
docker-compose logs redpanda
```

### Issue: "No module named 'src'"

**Solution:**
```bash
# Ensure you're in the project root directory
cd "Real-Time Anomaly Detection in IoT Network"

# Add to PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"  # Linux/Mac
set PYTHONPATH=%PYTHONPATH%;%cd%  # Windows
```

### Issue: High memory usage

**Solution:**
```python
# Edit src/core/config.py
max_memory_mb: int = 1024  # Reduce from 2048
window_size_seconds: int = 30  # Reduce from 60
```

### Issue: Too many false positives

**Solution:**
```python
# Edit src/core/config.py
zscore_threshold: float = 4.0  # Increase from 3.0
confidence_threshold: float = 0.8  # Increase from 0.7
```

---

## Stopping the System

### Stop SENTINEL-IoT

Press `Ctrl+C` in the terminal running `src/main.py`

**Expected output:**
```
2024-01-15 11:00:00 | INFO     | Shutdown signal received
2024-01-15 11:00:01 | INFO     | Stopping SENTINEL-IoT...
============================================================
SENTINEL-IoT Statistics
============================================================
Total messages processed: 180000
Total anomalies detected: 4523
Detection rate: 2.51%
Quarantined devices: 3
Containment actions: 8
============================================================
```

### Stop Infrastructure

```bash
docker-compose down
```

**To remove all data:**
```bash
docker-compose down -v
```

---

## Next Steps

### 1. Customize Detection Models

Edit detector parameters in:
- `src/detectors/statistical.py`
- `src/detectors/ml_online.py`
- `src/detectors/deep_learning.py`

### 2. Add Custom Response Handlers

```python
# In src/main.py or custom script
from src.core.response import ResponseEngine

engine = ResponseEngine()

def custom_handler(anomaly):
    # Your custom logic
    print(f"Custom handling: {anomaly.device_id}")

engine.router.register_handler(Severity.CRITICAL, custom_handler)
```

### 3. Integrate with External Systems

```python
# Add webhook for Slack, PagerDuty, etc.
engine.add_webhook("https://hooks.slack.com/services/YOUR/WEBHOOK/URL")
```

### 4. Deploy to Production

See `docs/COMPLETE_DOCUMENTATION.md` for:
- Kubernetes deployment
- High availability setup
- Scaling strategies
- Security hardening

---

## Performance Tuning

### For High Throughput (>10K msg/sec)

```python
# src/core/config.py
batch_size: int = 64  # Increase batch size
num_workers: int = 8  # Increase workers

# docker-compose.yml (Redpanda)
--memory 2G  # Increase from 1G
```

### For Low Latency (<50ms)

```python
# src/core/config.py
batch_size: int = 16  # Decrease batch size
window_size_seconds: int = 30  # Smaller windows

# Use only statistical detectors for edge devices
```

### For Resource-Constrained Environments

```python
# Disable deep learning models
# In src/detectors/ensemble.py, comment out:
# self.vae = VAEDetector(feature_dim)
# self.lstm = SequenceAnomalyDetector(feature_dim)
```

---

## Support & Documentation

- **Full Documentation**: `docs/COMPLETE_DOCUMENTATION.md`
- **System Summary**: `SYSTEM_SUMMARY.md`
- **API Reference**: Coming soon
- **GitHub Issues**: Report bugs and request features

---

## Success Indicators

✅ System starts without errors
✅ Simulator generates messages
✅ Anomalies are detected and logged
✅ Grafana shows metrics
✅ Tests pass
✅ No memory leaks over 1 hour

**Congratulations! SENTINEL-IoT is now running! 🎉**
