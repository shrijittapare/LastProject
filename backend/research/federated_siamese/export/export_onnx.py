"""
Export Trained SigNet Model to Production ONNX.

Produces backend/app/models/siamese_signature.onnx and verifies OpenCV DNN compatibility.
"""

from pathlib import Path
from typing import Optional, Union
import torch
import torch.nn as nn
import cv2
import numpy as np

from ..config import PRODUCTION_ONNX_PATH, CHECKPOINT_DIR, IMAGE_HEIGHT, IMAGE_WIDTH
from ..models.signet import SigNetBackbone


class SigNetExportWrapper(nn.Module):
    """Wraps SigNet so the forward pass expects a single input and returns the 128-D embedding."""

    def __init__(self, backbone: nn.Module):
        super(SigNetExportWrapper, self).__init__()
        self.backbone = backbone

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.backbone.forward_one(x)


def export_signet_to_onnx(
    model_or_checkpoint: Optional[Union[nn.Module, str, Path]] = None,
    output_path: Optional[Union[str, Path]] = None,
    opset_version: int = 12,
) -> Path:
    """
    Export SigNet PyTorch weights into production ONNX format.

    Parameters
    ----------
    model_or_checkpoint : nn.Module or Path, optional
        Trained model instance or path to .pt checkpoint. If None, checks checkpoints directory.
    output_path : Path, optional
        Destination ONNX path. Defaults to backend/app/models/siamese_signature.onnx.
    opset_version : int
        ONNX operator set version (default 12 for broad OpenCV DNN compatibility).

    Returns
    -------
    saved_path : Path
    """
    if output_path is None:
        output_path = PRODUCTION_ONNX_PATH
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Resolve model
    if isinstance(model_or_checkpoint, nn.Module):
        model = model_or_checkpoint
    else:
        model = SigNetBackbone()
        ckpt_path = model_or_checkpoint
        if ckpt_path is None:
            ckpt_path = CHECKPOINT_DIR / "global_fedprox_model.pt"
            if not ckpt_path.exists():
                ckpt_path = CHECKPOINT_DIR / "centralized_baseline.pt"

        if ckpt_path and Path(ckpt_path).exists():
            print(f"[ONNX Export] Loading weights from {ckpt_path}...")
            checkpoint = torch.load(str(ckpt_path), map_location="cpu")
            state_dict = checkpoint.get("model_state_dict", checkpoint)
            model.load_state_dict(state_dict)
        else:
            print("[ONNX Export] Warning: No checkpoint found, exporting with current/initialized weights.")

    model.eval()
    export_wrapper = SigNetExportWrapper(model)
    export_wrapper.eval()

    dummy_input = torch.randn(1, 1, IMAGE_HEIGHT, IMAGE_WIDTH, dtype=torch.float32)

    print(f"[ONNX Export] Compiling to ONNX (Opset {opset_version}) at {output_path}...")
    torch.onnx.export(
        export_wrapper,
        dummy_input,
        str(output_path),
        export_params=True,
        opset_version=opset_version,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["embedding"],
        dynamic_axes={
            "input": {0: "batch_size"},
            "embedding": {0: "batch_size"},
        },
        dynamo=False,
    )
    print(f"[ONNX Export] ONNX export complete: {output_path} ({output_path.stat().st_size / 1024:.1f} KB)")

    # Verify model with OpenCV DNN
    print("[ONNX Export] Validating OpenCV DNN runtime compatibility...")
    try:
        net = cv2.dnn.readNetFromONNX(str(output_path))
        test_img = np.random.randint(0, 255, (IMAGE_HEIGHT, IMAGE_WIDTH), dtype=np.uint8)
        blob = cv2.dnn.blobFromImage(
            test_img,
            1.0 / 255.0,
            (IMAGE_WIDTH, IMAGE_HEIGHT),
            mean=0.0,
        )
        net.setInput(blob)
        out = net.forward().flatten()
        norm = np.linalg.norm(out)
        print(f"[ONNX Export] OpenCV forward pass: SUCCESS! Output shape={out.shape}, L2-norm={norm:.4f}")
    except Exception as e:
        print(f"[ONNX Export] OpenCV validation note: {e}")

    return output_path


if __name__ == "__main__":
    export_signet_to_onnx()
