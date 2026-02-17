"""
Graph-Based Anomaly Detection
Detect network-wide and coordinated anomalies using graph analysis
"""

import networkx as nx
import numpy as np
from typing import Dict, List, Set, Optional
from collections import defaultdict
from src.core.models import AnomalyDetection, AnomalyType, Severity, NetworkFlow

class NetworkGraphDetector:
    """Detect anomalies in IoT network topology and communication patterns"""
    
    def __init__(self, window_size: int = 300):
        self.graph = nx.DiGraph()
        self.window_size = window_size
        self.flow_history: List[NetworkFlow] = []
        self.baseline_metrics: Dict[str, float] = {}
        self.device_communities: Dict[str, int] = {}
    
    def add_flow(self, flow: NetworkFlow):
        """Add network flow to graph"""
        self.flow_history.append(flow)
        
        # Maintain window
        if len(self.flow_history) > self.window_size:
            self.flow_history.pop(0)
        
        # Rebuild graph from recent flows
        self._rebuild_graph()
    
    def _rebuild_graph(self):
        """Rebuild graph from flow history"""
        self.graph.clear()
        
        for flow in self.flow_history:
            src = flow.src_device
            dst = flow.dst_device
            
            # Add edge with flow attributes
            if self.graph.has_edge(src, dst):
                # Update existing edge
                self.graph[src][dst]['weight'] += 1
                self.graph[src][dst]['bytes'] += flow.bytes_transferred
            else:
                # Create new edge
                self.graph.add_edge(
                    src, dst,
                    weight=1,
                    bytes=flow.bytes_transferred,
                    protocol=flow.protocol
                )
    
    def detect_structural_anomalies(self) -> List[AnomalyDetection]:
        """Detect structural anomalies in network graph"""
        anomalies = []
        
        if len(self.graph.nodes()) < 3:
            return anomalies
        
        # Calculate graph metrics
        try:
            # Degree centrality
            degree_centrality = nx.degree_centrality(self.graph)
            
            # Betweenness centrality (nodes acting as bridges)
            betweenness = nx.betweenness_centrality(self.graph)
            
            # PageRank (importance)
            pagerank = nx.pagerank(self.graph)
            
            # Detect anomalies
            for node in self.graph.nodes():
                # High degree centrality (hub anomaly)
                if degree_centrality[node] > 0.7:
                    anomalies.append(AnomalyDetection(
                        anomaly_id=f"graph_hub_{node}_{np.random.randint(1e9)}",
                        timestamp=None,
                        device_id=node,
                        anomaly_type=AnomalyType.NETWORK_WIDE,
                        severity=Severity.HIGH,
                        confidence=degree_centrality[node],
                        detector_name="GraphStructural",
                        anomaly_score=degree_centrality[node],
                        threshold=0.7,
                        temporal_context=f"Device acting as hub with {degree_centrality[node]:.2%} connectivity"
                    ))
                
                # High betweenness (potential man-in-the-middle)
                if betweenness[node] > 0.5:
                    anomalies.append(AnomalyDetection(
                        anomaly_id=f"graph_bridge_{node}_{np.random.randint(1e9)}",
                        timestamp=None,
                        device_id=node,
                        anomaly_type=AnomalyType.NETWORK_WIDE,
                        severity=Severity.CRITICAL,
                        confidence=betweenness[node],
                        detector_name="GraphStructural",
                        anomaly_score=betweenness[node],
                        threshold=0.5,
                        temporal_context="Device positioned as critical bridge in network"
                    ))
        
        except Exception as e:
            # Graph too sparse or disconnected
            pass
        
        return anomalies
    
    def detect_community_anomalies(self) -> List[AnomalyDetection]:
        """Detect devices communicating outside their community"""
        anomalies = []
        
        if len(self.graph.nodes()) < 5:
            return anomalies
        
        try:
            # Detect communities using Louvain method
            communities = nx.community.louvain_communities(self.graph.to_undirected())
            
            # Map devices to communities
            device_to_community = {}
            for idx, community in enumerate(communities):
                for device in community:
                    device_to_community[device] = idx
            
            # Check for cross-community communication anomalies
            for src, dst, data in self.graph.edges(data=True):
                src_comm = device_to_community.get(src)
                dst_comm = device_to_community.get(dst)
                
                if src_comm is not None and dst_comm is not None and src_comm != dst_comm:
                    # Cross-community communication
                    if data['weight'] > 10:  # Significant traffic
                        anomalies.append(AnomalyDetection(
                            anomaly_id=f"graph_cross_comm_{src}_{np.random.randint(1e9)}",
                            timestamp=None,
                            device_id=src,
                            affected_devices=[src, dst],
                            anomaly_type=AnomalyType.COLLECTIVE,
                            severity=Severity.MEDIUM,
                            confidence=0.7,
                            detector_name="GraphCommunity",
                            anomaly_score=data['weight'],
                            temporal_context=f"Unusual cross-community traffic: {src} -> {dst}"
                        ))
        
        except Exception:
            pass
        
        return anomalies
    
    def detect_coordinated_behavior(self) -> List[AnomalyDetection]:
        """Detect coordinated attack patterns (e.g., DDoS)"""
        anomalies = []
        
        # Find nodes with many outgoing connections to same target
        target_attackers = defaultdict(set)
        
        for src, dst in self.graph.edges():
            target_attackers[dst].add(src)
        
        # Detect potential DDoS
        for target, attackers in target_attackers.items():
            if len(attackers) >= 5:  # Multiple sources targeting one device
                anomalies.append(AnomalyDetection(
                    anomaly_id=f"graph_ddos_{target}_{np.random.randint(1e9)}",
                    timestamp=None,
                    device_id=target,
                    affected_devices=list(attackers),
                    anomaly_type=AnomalyType.COLLECTIVE,
                    severity=Severity.CRITICAL,
                    confidence=min(len(attackers) / 10, 1.0),
                    detector_name="GraphCoordinated",
                    anomaly_score=len(attackers),
                    threshold=5,
                    impact_radius=len(attackers),
                    temporal_context=f"Coordinated traffic from {len(attackers)} devices to {target}"
                ))
        
        return anomalies
    
    def detect(self) -> List[AnomalyDetection]:
        """Run all graph-based detections"""
        anomalies = []
        
        anomalies.extend(self.detect_structural_anomalies())
        anomalies.extend(self.detect_community_anomalies())
        anomalies.extend(self.detect_coordinated_behavior())
        
        return anomalies
