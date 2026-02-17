"""
Anomaly Response & Mitigation Engine
Alert routing, rate limiting, containment, and automated response
"""

import time
from typing import List, Dict, Callable, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque
from loguru import logger
from src.core.models import AnomalyDetection, Severity
from src.core.config import config

class RateLimiter:
    """Token bucket rate limiter for alerts"""
    
    def __init__(self, rate_per_minute: int = None, burst: int = None):
        self.rate = rate_per_minute or config.security.alert_rate_limit_per_minute
        self.burst = burst or config.security.max_alert_burst
        self.tokens = self.burst
        self.last_update = time.time()
    
    def allow(self) -> bool:
        """Check if action is allowed"""
        now = time.time()
        elapsed = now - self.last_update
        
        # Refill tokens
        self.tokens = min(
            self.burst,
            self.tokens + (elapsed * self.rate / 60.0)
        )
        self.last_update = now
        
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        
        return False

class AlertRouter:
    """Route alerts to appropriate handlers based on severity"""
    
    def __init__(self):
        self.handlers: Dict[Severity, List[Callable]] = defaultdict(list)
        self.rate_limiters: Dict[str, RateLimiter] = {}
        self.alert_history = deque(maxlen=10000)
    
    def register_handler(self, severity: Severity, handler: Callable):
        """Register alert handler for severity level"""
        self.handlers[severity].append(handler)
        logger.info(f"Registered handler for {severity.name} alerts")
    
    def route_alert(self, anomaly: AnomalyDetection):
        """Route anomaly alert to handlers"""
        # Rate limiting per device
        device_id = anomaly.device_id or "unknown"
        
        if device_id not in self.rate_limiters:
            self.rate_limiters[device_id] = RateLimiter()
        
        if not self.rate_limiters[device_id].allow():
            logger.warning(f"Alert rate limit exceeded for device {device_id}")
            return
        
        # Store in history
        self.alert_history.append({
            'timestamp': anomaly.timestamp,
            'device_id': device_id,
            'severity': anomaly.severity.name,
            'anomaly_type': anomaly.anomaly_type.name
        })
        
        # Route to severity-specific handlers
        handlers = self.handlers.get(anomaly.severity, [])
        
        # Also route to catch-all handlers
        handlers.extend(self.handlers.get(None, []))
        
        for handler in handlers:
            try:
                handler(anomaly)
            except Exception as e:
                logger.error(f"Handler error: {e}")
    
    def get_alert_stats(self, time_window_minutes: int = 60) -> Dict:
        """Get alert statistics for time window"""
        cutoff = datetime.now() - timedelta(minutes=time_window_minutes)
        
        recent_alerts = [
            a for a in self.alert_history 
            if a['timestamp'] and a['timestamp'] > cutoff
        ]
        
        stats = {
            'total': len(recent_alerts),
            'by_severity': defaultdict(int),
            'by_device': defaultdict(int),
            'by_type': defaultdict(int)
        }
        
        for alert in recent_alerts:
            stats['by_severity'][alert['severity']] += 1
            stats['by_device'][alert['device_id']] += 1
            stats['by_type'][alert['anomaly_type']] += 1
        
        return stats

class ContainmentEngine:
    """Automated containment and mitigation suggestions"""
    
    def __init__(self):
        self.quarantined_devices = set()
        self.containment_actions = []
    
    def suggest_containment(self, anomaly: AnomalyDetection) -> List[str]:
        """Suggest containment actions based on anomaly"""
        suggestions = []
        
        if anomaly.severity == Severity.CRITICAL:
            suggestions.append(f"ISOLATE device {anomaly.device_id} from network")
            suggestions.append(f"Block all traffic from {anomaly.device_id}")
            suggestions.append("Initiate incident response protocol")
        
        elif anomaly.severity == Severity.HIGH:
            suggestions.append(f"Restrict {anomaly.device_id} to essential services only")
            suggestions.append("Enable enhanced monitoring")
            suggestions.append("Notify security team")
        
        elif anomaly.severity == Severity.MEDIUM:
            suggestions.append(f"Monitor {anomaly.device_id} closely")
            suggestions.append("Log all activity for forensics")
        
        # Type-specific suggestions
        if "network" in anomaly.anomaly_type.value.lower():
            suggestions.append("Analyze network flow patterns")
            suggestions.append("Check for lateral movement")
        
        if anomaly.impact_radius > 5:
            suggestions.append("Investigate coordinated attack possibility")
            suggestions.append("Check all affected devices")
        
        return suggestions
    
    def quarantine_device(self, device_id: str, reason: str):
        """Logically quarantine device (simulation)"""
        self.quarantined_devices.add(device_id)
        
        action = {
            'timestamp': datetime.now(),
            'action': 'QUARANTINE',
            'device_id': device_id,
            'reason': reason
        }
        
        self.containment_actions.append(action)
        logger.warning(f"Device {device_id} quarantined: {reason}")
    
    def release_device(self, device_id: str):
        """Release device from quarantine"""
        if device_id in self.quarantined_devices:
            self.quarantined_devices.remove(device_id)
            
            action = {
                'timestamp': datetime.now(),
                'action': 'RELEASE',
                'device_id': device_id
            }
            
            self.containment_actions.append(action)
            logger.info(f"Device {device_id} released from quarantine")
    
    def is_quarantined(self, device_id: str) -> bool:
        """Check if device is quarantined"""
        return device_id in self.quarantined_devices

class ResponseEngine:
    """Main response orchestration"""
    
    def __init__(self):
        self.router = AlertRouter()
        self.containment = ContainmentEngine()
        self.webhook_urls: List[str] = []
        
        # Register default handlers
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """Register default alert handlers"""
        
        def log_handler(anomaly: AnomalyDetection):
            """Log anomaly"""
            logger.warning(
                f"ANOMALY DETECTED | "
                f"Device: {anomaly.device_id} | "
                f"Type: {anomaly.anomaly_type.name} | "
                f"Severity: {anomaly.severity.name} | "
                f"Confidence: {anomaly.confidence:.2%} | "
                f"Score: {anomaly.anomaly_score:.2f}"
            )
        
        def critical_handler(anomaly: AnomalyDetection):
            """Handle critical anomalies"""
            logger.critical(f"CRITICAL ANOMALY: {anomaly.device_id}")
            
            # Auto-quarantine for critical anomalies
            if anomaly.confidence > 0.8:
                self.containment.quarantine_device(
                    anomaly.device_id,
                    f"Critical anomaly: {anomaly.detector_name}"
                )
        
        # Register handlers
        self.router.register_handler(None, log_handler)  # All severities
        self.router.register_handler(Severity.CRITICAL, critical_handler)
    
    def handle_anomaly(self, anomaly: AnomalyDetection):
        """Main anomaly handling entry point"""
        # Route alert
        self.router.route_alert(anomaly)
        
        # Get containment suggestions
        suggestions = self.containment.suggest_containment(anomaly)
        
        # Log suggestions
        if suggestions:
            logger.info(f"Containment suggestions for {anomaly.device_id}:")
            for suggestion in suggestions:
                logger.info(f"  - {suggestion}")
        
        # Send to webhooks
        self._send_webhooks(anomaly)
    
    def _send_webhooks(self, anomaly: AnomalyDetection):
        """Send anomaly to webhook endpoints"""
        # Implementation for webhook notifications
        # Would use requests library in production
        pass
    
    def add_webhook(self, url: str):
        """Add webhook URL for notifications"""
        self.webhook_urls.append(url)
        logger.info(f"Added webhook: {url}")
    
    def get_statistics(self) -> Dict:
        """Get response statistics"""
        return {
            'alert_stats': self.router.get_alert_stats(),
            'quarantined_devices': list(self.containment.quarantined_devices),
            'containment_actions': len(self.containment.containment_actions)
        }
