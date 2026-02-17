"""
IoT Data Simulator
Generates realistic IoT telemetry and network flows with anomalies
"""

import json
import time
import random
from datetime import datetime
from typing import List
from kafka import KafkaProducer
from loguru import logger
from src.core.config import config

class IoTDataSimulator:
    """Simulate IoT device telemetry and network traffic"""
    
    def __init__(self, num_devices: int = 50):
        self.num_devices = num_devices
        self.devices = self._generate_devices()
        self.producer = None
        self.anomaly_probability = 0.05  # 5% anomaly rate
    
    def _generate_devices(self) -> List[dict]:
        """Generate device profiles"""
        device_types = ['sensor', 'actuator', 'gateway', 'camera', 'controller']
        devices = []
        
        for i in range(self.num_devices):
            device = {
                'device_id': f'device_{i:04d}',
                'device_type': random.choice(device_types),
                'location': f'zone_{random.randint(1, 10)}',
                'baseline_cpu': random.uniform(10, 40),
                'baseline_memory': random.uniform(20, 60),
                'baseline_network': random.randint(100, 1000)
            }
            devices.append(device)
        
        return devices
    
    def connect_kafka(self):
        """Connect to Kafka"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=config.streaming.kafka_bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8')
            )
            logger.info("Simulator connected to Kafka")
        except Exception as e:
            logger.error(f"Failed to connect to Kafka: {e}")
    
    def generate_telemetry(self, device: dict, inject_anomaly: bool = False) -> dict:
        """Generate device telemetry"""
        if inject_anomaly:
            # Inject various anomaly types
            anomaly_type = random.choice(['cpu_spike', 'memory_leak', 'network_flood', 'temperature'])
            
            if anomaly_type == 'cpu_spike':
                cpu = random.uniform(85, 100)
                memory = device['baseline_memory'] + random.uniform(-5, 10)
            elif anomaly_type == 'memory_leak':
                cpu = device['baseline_cpu'] + random.uniform(-5, 10)
                memory = random.uniform(85, 100)
            elif anomaly_type == 'network_flood':
                cpu = device['baseline_cpu'] + random.uniform(10, 30)
                memory = device['baseline_memory'] + random.uniform(-5, 10)
                bytes_sent = device['baseline_network'] * random.randint(50, 100)
            else:  # temperature
                cpu = device['baseline_cpu'] + random.uniform(-5, 10)
                memory = device['baseline_memory'] + random.uniform(-5, 10)
        else:
            # Normal behavior with small variations
            cpu = device['baseline_cpu'] + random.uniform(-5, 5)
            memory = device['baseline_memory'] + random.uniform(-5, 5)
            bytes_sent = device['baseline_network'] + random.randint(-100, 100)
        
        telemetry = {
            'type': 'telemetry',
            'device_id': device['device_id'],
            'timestamp': datetime.now().isoformat(),
            'device_type': device['device_type'],
            'cpu_percent': max(0, min(100, cpu)),
            'memory_percent': max(0, min(100, memory if not inject_anomaly or anomaly_type != 'network_flood' else memory)),
            'battery_percent': random.uniform(20, 100) if device['device_type'] == 'sensor' else None,
            'temperature': random.uniform(20, 30) if not inject_anomaly else random.uniform(45, 80),
            'bytes_sent': max(0, bytes_sent if inject_anomaly and anomaly_type == 'network_flood' else device['baseline_network'] + random.randint(-100, 100)),
            'bytes_received': random.randint(50, 500),
            'packets_sent': random.randint(10, 100),
            'packets_received': random.randint(10, 100),
            'location': device['location']
        }
        
        return telemetry
    
    def generate_network_flow(self) -> dict:
        """Generate network flow"""
        src_device = random.choice(self.devices)
        dst_device = random.choice(self.devices)
        
        # Ensure different devices
        while dst_device['device_id'] == src_device['device_id']:
            dst_device = random.choice(self.devices)
        
        protocols = ['TCP', 'UDP', 'MQTT', 'CoAP', 'HTTP']
        protocol = random.choice(protocols)
        
        # Inject DDoS pattern occasionally
        inject_ddos = random.random() < 0.01
        
        flow = {
            'type': 'network_flow',
            'flow_id': f'flow_{random.randint(1e6, 9e6)}',
            'timestamp': datetime.now().isoformat(),
            'src_device': src_device['device_id'],
            'dst_device': dst_device['device_id'],
            'src_ip': f'10.0.{random.randint(1, 255)}.{random.randint(1, 255)}',
            'dst_ip': f'10.0.{random.randint(1, 255)}.{random.randint(1, 255)}',
            'src_port': random.randint(1024, 65535),
            'dst_port': random.choice([80, 443, 1883, 5683, 8080]),
            'protocol': protocol,
            'duration_ms': random.uniform(10, 1000) if not inject_ddos else random.uniform(1, 10),
            'bytes_transferred': random.randint(100, 10000) if not inject_ddos else random.randint(10, 100),
            'packet_count': random.randint(5, 100) if not inject_ddos else random.randint(100, 1000),
            'inter_arrival_time_mean': random.uniform(1, 50),
            'inter_arrival_time_std': random.uniform(0.5, 10),
            'packet_size_mean': random.uniform(64, 1500),
            'packet_size_std': random.uniform(10, 200)
        }
        
        return flow
    
    def run(self, duration_seconds: int = 3600, telemetry_rate: float = 1.0):
        """
        Run simulation
        Args:
            duration_seconds: How long to run
            telemetry_rate: Messages per second per device
        """
        if not self.producer:
            self.connect_kafka()
        
        logger.info(f"Starting simulation with {self.num_devices} devices")
        logger.info(f"Duration: {duration_seconds}s, Rate: {telemetry_rate} msg/sec/device")
        
        start_time = time.time()
        message_count = 0
        
        try:
            while time.time() - start_time < duration_seconds:
                # Generate telemetry for each device
                for device in self.devices:
                    inject_anomaly = random.random() < self.anomaly_probability
                    
                    telemetry = self.generate_telemetry(device, inject_anomaly)
                    
                    self.producer.send(
                        config.streaming.topics['raw_telemetry'],
                        value=telemetry
                    )
                    
                    message_count += 1
                
                # Generate network flows
                for _ in range(self.num_devices // 5):
                    flow = self.generate_network_flow()
                    
                    self.producer.send(
                        config.streaming.topics['network_flows'],
                        value=flow
                    )
                    
                    message_count += 1
                
                # Log progress
                if message_count % 1000 == 0:
                    elapsed = time.time() - start_time
                    rate = message_count / elapsed
                    logger.info(f"Generated {message_count} messages ({rate:.2f} msg/sec)")
                
                # Sleep to maintain rate
                time.sleep(1.0 / telemetry_rate)
        
        except KeyboardInterrupt:
            logger.info("Simulation interrupted")
        
        finally:
            elapsed = time.time() - start_time
            logger.info(f"Simulation completed: {message_count} messages in {elapsed:.2f}s")
            if self.producer:
                self.producer.close()

def main():
    """Run simulator"""
    import argparse
    
    parser = argparse.ArgumentParser(description='IoT Data Simulator')
    parser.add_argument('--devices', type=int, default=50, help='Number of devices')
    parser.add_argument('--duration', type=int, default=3600, help='Duration in seconds')
    parser.add_argument('--rate', type=float, default=1.0, help='Messages per second per device')
    
    args = parser.parse_args()
    
    simulator = IoTDataSimulator(num_devices=args.devices)
    simulator.run(duration_seconds=args.duration, telemetry_rate=args.rate)

if __name__ == '__main__':
    main()
