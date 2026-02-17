"""
Deep Learning Anomaly Detectors
Variational Autoencoder and LSTM for sequence anomalies
"""

import torch
import torch.nn as nn
import numpy as np
from typing import Dict, Optional, List
from collections import deque
from src.core.models import AnomalyDetection, AnomalyType, Severity
from src.core.config import config

class VariationalAutoencoder(nn.Module):
    """VAE for reconstruction-based anomaly detection"""
    
    def __init__(self, input_dim: int, latent_dim: int = 16):
        super().__init__()
        hidden_dim = max(input_dim // 2, latent_dim * 2)
        
        # Encoder
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, latent_dim * 2)  # mean and log_var
        )
        
        # Decoder
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, input_dim)
        )
        
        self.latent_dim = latent_dim
    
    def encode(self, x):
        h = self.encoder(x)
        mean, log_var = torch.chunk(h, 2, dim=-1)
        return mean, log_var
    
    def reparameterize(self, mean, log_var):
        std = torch.exp(0.5 * log_var)
        eps = torch.randn_like(std)
        return mean + eps * std
    
    def decode(self, z):
        return self.decoder(z)
    
    def forward(self, x):
        mean, log_var = self.encode(x)
        z = self.reparameterize(mean, log_var)
        reconstruction = self.decode(z)
        return reconstruction, mean, log_var

class VAEDetector:
    """Anomaly detection using VAE reconstruction error"""
    
    def __init__(self, input_dim: int, latent_dim: int = None):
        self.input_dim = input_dim
        self.latent_dim = latent_dim or config.detection.autoencoder_latent_dim
        self.model = VariationalAutoencoder(input_dim, self.latent_dim)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=0.001)
        self.threshold = None
        self.reconstruction_errors = deque(maxlen=1000)
        self.training_mode = True
    
    def _compute_loss(self, x, reconstruction, mean, log_var):
        """VAE loss: reconstruction + KL divergence"""
        recon_loss = nn.functional.mse_loss(reconstruction, x, reduction='sum')
        kl_loss = -0.5 * torch.sum(1 + log_var - mean.pow(2) - log_var.exp())
        return recon_loss + 0.1 * kl_loss
    
    def learn_one(self, features: Dict[str, float]):
        """Incremental training"""
        x = torch.FloatTensor([list(features.values())])
        
        self.model.train()
        self.optimizer.zero_grad()
        
        reconstruction, mean, log_var = self.model(x)
        loss = self._compute_loss(x, reconstruction, mean, log_var)
        
        loss.backward()
        self.optimizer.step()
        
        # Track reconstruction error for threshold
        recon_error = nn.functional.mse_loss(reconstruction, x).item()
        self.reconstruction_errors.append(recon_error)
        
        # Update threshold (95th percentile)
        if len(self.reconstruction_errors) >= 100:
            self.threshold = np.percentile(list(self.reconstruction_errors), 95)
    
    def score_one(self, features: Dict[str, float]) -> float:
        """Calculate reconstruction error"""
        if self.threshold is None:
            return 0.0
        
        self.model.eval()
        with torch.no_grad():
            x = torch.FloatTensor([list(features.values())])
            reconstruction, _, _ = self.model(x)
            error = nn.functional.mse_loss(reconstruction, x).item()
        
        return error
    
    def detect(self, device_id: str, features: Dict[str, float]) -> Optional[AnomalyDetection]:
        """Detect anomaly using reconstruction error"""
        # Ensure feature count matches model input
        if len(features) != self.input_dim:
            # Pad or truncate features to match
            feature_list = list(features.values())[:self.input_dim]
            while len(feature_list) < self.input_dim:
                feature_list.append(0.0)
            features_adjusted = {f'f{i}': v for i, v in enumerate(feature_list)}
        else:
            features_adjusted = features
        
        score = self.score_one(features_adjusted)
        
        # Learn incrementally
        self.learn_one(features_adjusted)
        
        if self.threshold and score > self.threshold:
            # Calculate feature-level contributions
            self.model.eval()
            with torch.no_grad():
                x = torch.FloatTensor([list(features_adjusted.values())])
                reconstruction, _, _ = self.model(x)
                errors = torch.abs(reconstruction - x).squeeze().numpy()
            
            feature_contributions = {
                k: float(errors[i]) 
                for i, k in enumerate(features_adjusted.keys())
            }
            
            confidence = min(score / (self.threshold * 2), 1.0)
            severity = Severity.HIGH if score > self.threshold * 2 else Severity.MEDIUM
            
            return AnomalyDetection(
                anomaly_id=f"vae_{device_id}_{np.random.randint(1e9)}",
                timestamp=None,
                device_id=device_id,
                anomaly_type=AnomalyType.POINT,
                severity=severity,
                confidence=confidence,
                detector_name="VAE",
                anomaly_score=score,
                threshold=self.threshold,
                feature_contributions=feature_contributions
            )
        
        return None

class LSTMSequenceDetector(nn.Module):
    """LSTM for temporal sequence anomaly detection"""
    
    def __init__(self, input_dim: int, hidden_size: int = 64, num_layers: int = 2):
        super().__init__()
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        
        self.lstm = nn.LSTM(
            input_dim, 
            hidden_size, 
            num_layers, 
            batch_first=True,
            dropout=0.2 if num_layers > 1 else 0
        )
        self.fc = nn.Linear(hidden_size, input_dim)
    
    def forward(self, x):
        # x shape: (batch, seq_len, input_dim)
        lstm_out, _ = self.lstm(x)
        # Predict next step
        prediction = self.fc(lstm_out[:, -1, :])
        return prediction

class SequenceAnomalyDetector:
    """Detect temporal sequence anomalies using LSTM"""
    
    def __init__(self, input_dim: int, sequence_length: int = None):
        self.input_dim = input_dim
        self.sequence_length = sequence_length or config.detection.sequence_length
        self.model = LSTMSequenceDetector(input_dim, config.detection.lstm_hidden_size)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=0.001)
        self.sequences: Dict[str, deque] = {}
        self.threshold = None
        self.prediction_errors = deque(maxlen=1000)
    
    def _normalize_features(self, features: Dict[str, float]) -> list:
        """Normalize features to fixed dimension"""
        feature_list = list(features.values())[:self.input_dim]
        while len(feature_list) < self.input_dim:
            feature_list.append(0.0)
        return feature_list
    
    def learn_one(self, device_id: str, features: Dict[str, float]):
        """Learn from sequence"""
        if device_id not in self.sequences:
            self.sequences[device_id] = deque(maxlen=self.sequence_length)
        
        # Normalize features to fixed dimension
        feature_vector = self._normalize_features(features)
        self.sequences[device_id].append(feature_vector)
        
        if len(self.sequences[device_id]) < self.sequence_length:
            return
        
        # Train on sequence
        seq = torch.FloatTensor([list(self.sequences[device_id])[:-1]])
        target = torch.FloatTensor([list(self.sequences[device_id])[-1]])
        
        self.model.train()
        self.optimizer.zero_grad()
        
        prediction = self.model(seq)
        loss = nn.functional.mse_loss(prediction, target)
        
        loss.backward()
        self.optimizer.step()
        
        # Track error
        self.prediction_errors.append(loss.item())
        
        if len(self.prediction_errors) >= 100:
            self.threshold = np.percentile(list(self.prediction_errors), 95)
    
    def detect(self, device_id: str, features: Dict[str, float]) -> Optional[AnomalyDetection]:
        """Detect sequence anomaly"""
        if device_id not in self.sequences or len(self.sequences[device_id]) < self.sequence_length:
            self.learn_one(device_id, features)
            return None
        
        # Predict next value
        self.model.eval()
        with torch.no_grad():
            seq = torch.FloatTensor([list(self.sequences[device_id])])
            prediction = self.model(seq)
            actual = torch.FloatTensor([self._normalize_features(features)])
            error = nn.functional.mse_loss(prediction, actual).item()
        
        # Learn from this sample
        self.learn_one(device_id, features)
        
        if self.threshold and error > self.threshold:
            confidence = min(error / (self.threshold * 2), 1.0)
            severity = Severity.HIGH if error > self.threshold * 2 else Severity.MEDIUM
            
            return AnomalyDetection(
                anomaly_id=f"lstm_{device_id}_{np.random.randint(1e9)}",
                timestamp=None,
                device_id=device_id,
                anomaly_type=AnomalyType.COLLECTIVE,
                severity=severity,
                confidence=confidence,
                detector_name="LSTM",
                anomaly_score=error,
                threshold=self.threshold,
                temporal_context="Sequence prediction deviation"
            )
        
        return None
