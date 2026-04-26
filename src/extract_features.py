"""Step 3 - Feature extraction with a pre-trained ResNet50.

Why ResNet50?
  - Deep CNN trained on ImageNet (1.28M photos / 1000 classes), so its
    penultimate-layer activations are a strong general-purpose visual
    embedding for natural images like ours.
  - 2048-dim vectors hit a good sweet spot: rich enough to separate
    visually different scenes, small enough for K-Means / t-SNE.
  - Available in torchvision with pretrained weights, no fine-tuning
    needed -> fully reproducible and cheap on CPU.

Output
  data/features.npy      shape = (N, 2048), L2-normalised float32
  data/image_paths.json  list of N file paths in the same order
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torchvision import models, transforms
from tqdm import tqdm

from config import (
    FEATURES_PATH,
    IMAGE_SIZE,
    IMAGES_DIR,
    PATHS_PATH,
)


SUPPORTED = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _build_extractor() -> tuple[nn.Module, torch.device]:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    weights = models.ResNet50_Weights.IMAGENET1K_V2
    model = models.resnet50(weights=weights)
    model.fc = nn.Identity()  # drop the 1000-way classifier -> 2048-d embedding
    model.eval().to(device)
    return model, device


def _build_transform():
    return transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(IMAGE_SIZE),
        transforms.ToTensor(),
        transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225],
        ),
    ])


def extract(batch_size: int = 32) -> np.ndarray:
    paths = sorted(p for p in IMAGES_DIR.rglob("*") if p.suffix.lower() in SUPPORTED)
    if not paths:
        raise SystemExit("No images - run download_dataset.py first.")

    model, device = _build_extractor()
    tfm = _build_transform()

    feats: list[np.ndarray] = []
    keep_paths: list[str] = []
    with torch.inference_mode():
        for start in tqdm(range(0, len(paths), batch_size), desc="ResNet50"):
            batch_paths = paths[start:start + batch_size]
            tensors, ok_paths = [], []
            for p in batch_paths:
                try:
                    with Image.open(p) as im:
                        tensors.append(tfm(im.convert("RGB")))
                    ok_paths.append(str(p))
                except Exception as exc:
                    print(f"  skipping {p.name}: {exc}")
            if not tensors:
                continue
            x = torch.stack(tensors).to(device)
            emb = model(x).cpu().numpy()
            feats.append(emb)
            keep_paths.extend(ok_paths)

    feats = np.vstack(feats).astype(np.float32)
    norms = np.linalg.norm(feats, axis=1, keepdims=True) + 1e-12
    feats = feats / norms  # unit vectors -> cosine ~ Euclidean for K-Means

    FEATURES_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.save(FEATURES_PATH, feats)
    with open(PATHS_PATH, "w") as f:
        json.dump(keep_paths, f, indent=2)

    print(f"Saved features: {feats.shape} -> {FEATURES_PATH}")
    return feats


if __name__ == "__main__":
    extract()
