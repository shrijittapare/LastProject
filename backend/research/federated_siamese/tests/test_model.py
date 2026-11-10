"""
Unit tests for SigNet Backbone and Contrastive Loss.
"""

import unittest
import torch
from ..models.signet import SigNetBackbone
from ..models.loss import ContrastiveLoss
from ..config import IMAGE_HEIGHT, IMAGE_WIDTH, EMBEDDING_DIM


class TestSigNetModel(unittest.TestCase):
    def setUp(self):
        self.model = SigNetBackbone(embedding_dim=EMBEDDING_DIM)
        self.criterion = ContrastiveLoss(margin=1.0)

    def test_single_forward_shape_and_l2_norm(self):
        """Verify output is (B, 128) and unit L2 normalized."""
        batch_size = 4
        dummy_x = torch.randn(batch_size, 1, IMAGE_HEIGHT, IMAGE_WIDTH)
        emb = self.model.forward_one(dummy_x)

        self.assertEqual(emb.shape, (batch_size, EMBEDDING_DIM))
        norms = torch.norm(emb, p=2, dim=1)
        for n in norms:
            self.assertAlmostEqual(n.item(), 1.0, places=5)

    def test_pairwise_forward(self):
        """Verify pairwise forward pass produces two normalized embedding vectors."""
        batch_size = 3
        x1 = torch.randn(batch_size, 1, IMAGE_HEIGHT, IMAGE_WIDTH)
        x2 = torch.randn(batch_size, 1, IMAGE_HEIGHT, IMAGE_WIDTH)

        emb1, emb2 = self.model(x1, x2)
        self.assertEqual(emb1.shape, (batch_size, EMBEDDING_DIM))
        self.assertEqual(emb2.shape, (batch_size, EMBEDDING_DIM))

    def test_contrastive_loss_gradients(self):
        """Verify contrastive loss is non-negative and backpropagates clean gradients."""
        batch_size = 4
        x1 = torch.randn(batch_size, 1, IMAGE_HEIGHT, IMAGE_WIDTH, requires_grad=False)
        x2 = torch.randn(batch_size, 1, IMAGE_HEIGHT, IMAGE_WIDTH, requires_grad=False)
        targets = torch.tensor([0.0, 1.0, 0.0, 1.0])

        emb1, emb2 = self.model(x1, x2)
        loss = self.criterion(emb1, emb2, targets)

        self.assertGreater(loss.item(), 0.0)
        loss.backward()

        # Check gradients exist on conv layers
        has_grad = False
        for p in self.model.parameters():
            if p.grad is not None and torch.sum(torch.abs(p.grad)) > 0:
                has_grad = True
                break
        self.assertTrue(has_grad, "Model parameters should have received non-zero gradients.")


if __name__ == "__main__":
    unittest.main()
