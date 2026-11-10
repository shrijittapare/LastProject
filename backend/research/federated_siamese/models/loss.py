"""
Contrastive Loss Function for Siamese Verification.

Optimizes embedding space such that genuine signature pairs have near-zero Euclidean distance,
while forged or dissimilar signature pairs are separated by at least margin 'm'.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F


class ContrastiveLoss(nn.Module):
    """
    Contrastive Loss with Euclidean distance margin.

    Formula:
      L = (1 - y) * 0.5 * (D_W)^2 + y * 0.5 * (max(0, m - D_W))^2

    Where:
      y = 0 for Genuine-Genuine pair (positive)
      y = 1 for Genuine-Forged pair (negative)
      D_W = ||z1 - z2||_2 (Euclidean distance)
      m = contrastive margin (default 1.0)
    """

    def __init__(self, margin: float = 1.0, eps: float = 1e-7):
        super(ContrastiveLoss, self).__init__()
        self.margin = margin
        self.eps = eps

    def forward(
        self,
        z1: torch.Tensor,
        z2: torch.Tensor,
        target: torch.Tensor
    ) -> torch.Tensor:
        """
        Compute mean contrastive loss over a batch.

        Parameters
        ----------
        z1, z2 : torch.Tensor of shape (B, D)
            L2-normalized embeddings.
        target : torch.Tensor of shape (B,) or (B, 1)
            Ground truth labels: 0 for genuine, 1 for forged.

        Returns
        -------
        loss : torch.Tensor (scalar)
        """
        target = target.view(-1).float()
        
        # Euclidean distance with epsilon for stable backward gradients
        euclidean_dist = torch.sqrt(torch.sum(torch.pow(z1 - z2, 2), dim=1) + self.eps)

        # Loss for genuine pairs (y = 0): minimize distance
        loss_genuine = (1.0 - target) * 0.5 * torch.pow(euclidean_dist, 2)

        # Loss for forged pairs (y = 1): distance must exceed margin m
        loss_forged = target * 0.5 * torch.pow(torch.clamp(self.margin - euclidean_dist, min=0.0), 2)

        loss = torch.mean(loss_genuine + loss_forged)
        return loss

    @staticmethod
    def compute_distance(z1: torch.Tensor, z2: torch.Tensor) -> torch.Tensor:
        """Helper to compute Euclidean distance between batches of embeddings."""
        return torch.sqrt(torch.sum(torch.pow(z1 - z2, 2), dim=1) + 1e-7)
