"""
Unit tests for ONNX Export Parity and OpenCV DNN Compatibility.
"""

import unittest
from pathlib import Path
import numpy as np
import torch
import cv2

from ..models.signet import SigNetBackbone
from ..export.export_onnx import export_signet_to_onnx, SigNetExportWrapper
from ..config import IMAGE_HEIGHT, IMAGE_WIDTH, EMBEDDING_DIM


class TestONNXParity(unittest.TestCase):
    def test_pytorch_to_onnx_export_and_opencv_execution(self):
        """Export SigNet to temporary ONNX and confirm OpenCV DNN produces normalized output."""
        model = SigNetBackbone()
        model.eval()

        temp_onnx_path = Path(__file__).parent / "temp_test_signet.onnx"
        try:
            export_signet_to_onnx(model_or_checkpoint=model, output_path=temp_onnx_path)
            self.assertTrue(temp_onnx_path.exists())

            # Test OpenCV DNN execution
            net = cv2.dnn.readNetFromONNX(str(temp_onnx_path))
            dummy_img = np.random.randint(0, 255, (IMAGE_HEIGHT, IMAGE_WIDTH), dtype=np.uint8)

            blob = cv2.dnn.blobFromImage(
                dummy_img,
                1.0 / 255.0,
                (IMAGE_WIDTH, IMAGE_HEIGHT),
                mean=0.0,
            )
            net.setInput(blob)
            out = net.forward().flatten()

            self.assertEqual(len(out), EMBEDDING_DIM)
            norm = np.linalg.norm(out)
            self.assertAlmostEqual(norm, 1.0, places=3)

        finally:
            if temp_onnx_path.exists():
                temp_onnx_path.unlink()


if __name__ == "__main__":
    unittest.main()
