"""
Centralized Configuration & Hyperparameters for Federated Siamese Signature Subsystem.
CTS-2010 Cheque Fraud Detection Research.
"""

from pathlib import Path
import os
import torch

# Base directories
RESEARCH_DIR = Path(__file__).parent.resolve()
BACKEND_DIR = RESEARCH_DIR.parent.parent.resolve()
APP_MODELS_DIR = BACKEND_DIR / "app" / "models"
PRODUCTION_ONNX_PATH = APP_MODELS_DIR / "siamese_signature.onnx"

DATA_DIR = RESEARCH_DIR / "data_storage"
CHECKPOINT_DIR = RESEARCH_DIR / "checkpoints"
REPORTS_DIR = RESEARCH_DIR / "reports"

for d in [DATA_DIR, CHECKPOINT_DIR, REPORTS_DIR, APP_MODELS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Image Dimensions matching SiameseService specification
IMAGE_HEIGHT = 128
IMAGE_WIDTH = 256
INPUT_CHANNELS = 1
EMBEDDING_DIM = 128

# Model Architecture Parameters
DROPOUT_RATE = 0.3
CONTRASTIVE_MARGIN = 1.0  # Euclidean distance margin m

# Federated Learning Hyperparameters
NUM_CLIENTS = 3
DEFAULT_ROUNDS = 15
DEFAULT_LOCAL_EPOCHS = 3
DEFAULT_BATCH_SIZE = 32
DEFAULT_LR = 1e-4
WEIGHT_DECAY = 1e-5
FEDPROX_MU = 0.01  # Proximal regularizer weight for non-IID bank silos

# Bank Silo Definitions (Multi-script simulation)
BANK_SILOS = {
    "bank_1": {
        "name": "Bank Node 1 (Latin/English - CEDAR)",
        "script": "Latin",
        "dataset_key": "cedar",
    },
    "bank_2": {
        "name": "Bank Node 2 (Devanagari/Hindi - BHSig260)",
        "script": "Devanagari",
        "dataset_key": "bhsig_hindi",
    },
    "bank_3": {
        "name": "Bank Node 3 (Bengali - BHSig260)",
        "script": "Bengali",
        "dataset_key": "bhsig_bengali",
    },
}

# Hardware Acceleration
def get_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")

SEED = 42
