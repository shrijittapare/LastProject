"""
SigNet Backbone Neural Network.

Implements a deep convolutional feature extractor for offline signature verification.
Maps a preprocessed 1x128x256 grayscale signature into an L2-normalized 128-D embedding.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Tuple


class SigNetBackbone(nn.Module):
    """
    SigNet convolutional feature extractor.
    Designed for 128x256 grayscale inputs, producing 128-dimensional unit embeddings.
    """

    def __init__(self, embedding_dim: int = 128, dropout_rate: float = 0.3):
        super(SigNetBackbone, self).__init__()
        self.embedding_dim = embedding_dim

        self.features = nn.Sequential(
            # Block 1: 128 x 256 -> 64 x 128
            nn.Conv2d(1, 32, kernel_size=5, stride=1, padding=2, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),

            # Block 2: 64 x 128 -> 32 x 64
            nn.Conv2d(32, 64, kernel_size=3, stride=1, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),

            # Block 3: 32 x 64 -> 16 x 32
            nn.Conv2d(64, 128, kernel_size=3, stride=1, padding=1, bias=False),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),

            # Block 4: 16 x 32 -> 4 x 8 adaptive pooling
            nn.Conv2d(128, 256, kernel_size=3, stride=1, padding=1, bias=False),
            nn.BatchNorm2d(256),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d((4, 8))
        )

        self.fc = nn.Sequential(
            nn.Linear(256 * 4 * 8, 512),
            nn.BatchNorm1d(512),
            nn.ReLU(inplace=True),
            nn.Dropout(p=dropout_rate),
            nn.Linear(512, embedding_dim)
        )

    def forward_one(self, x: torch.Tensor) -> torch.Tensor:
        """
        Extract L2-normalized embedding for a single signature crop.

        Parameters
        ----------
        x : torch.Tensor of shape (B, 1, 128, 256)

        Returns
        -------
        embedding : torch.Tensor of shape (B, 128) where ||embedding||_2 == 1.0
        """
        feat = self.features(x)
        feat = feat.view(feat.size(0), -1)
        emb = self.fc(feat)
        # L2 Normalization onto the unit hypersphere
        return F.normalize(emb, p=2, dim=1)

    def forward(self, x1: torch.Tensor, x2: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Extract embeddings for a pair of signatures.

        Parameters
        ----------
        x1, x2 : torch.Tensor of shape (B, 1, 128, 256)

        Returns
        -------
        emb1, emb2 : Tuple of (B, 128) L2-normalized embeddings
        """
        return self.forward_one(x1), self.forward_one(x2)
