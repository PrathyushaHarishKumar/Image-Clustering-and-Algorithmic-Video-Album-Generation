"""Step 1 - Dataset collection.

Downloads ~250 real photographs via torchvision so the pipeline is fully
reproducible without a Kaggle API key.

Primary source : Oxford-IIIT Pet (37 cat & dog breeds, ~7.4k photos)
Fallback       : STL-10 (10 everyday classes, 96x96)

We intentionally pull a balanced subset across the dataset's labels so
clustering has visually distinct groups to discover.
"""
from __future__ import annotations

import random
import shutil
from pathlib import Path

from PIL import Image

from config import IMAGES_DIR, RANDOM_SEED, TARGET_IMAGE_COUNT


def _ensure_clean_images_dir() -> None:
    if IMAGES_DIR.exists():
        shutil.rmtree(IMAGES_DIR)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)


def _try_oxford_pet(per_class: int = 8) -> int:
    """Download Oxford-IIIT Pet via torchvision and copy a balanced subset."""
    from torchvision.datasets import OxfordIIITPet

    raw_root = IMAGES_DIR.parent / "raw_oxford_pet"
    raw_root.mkdir(parents=True, exist_ok=True)
    ds = OxfordIIITPet(root=str(raw_root), split="trainval", download=True)

    by_label: dict[int, list[int]] = {}
    for idx in range(len(ds)):
        label = int(ds._labels[idx])
        by_label.setdefault(label, []).append(idx)

    rng = random.Random(RANDOM_SEED)
    saved = 0
    for label, indices in by_label.items():
        rng.shuffle(indices)
        breed = ds.classes[label].replace(" ", "_")
        for i, idx in enumerate(indices[:per_class]):
            src_path = Path(ds._images[idx])
            try:
                with Image.open(src_path) as im:
                    im = im.convert("RGB")
                    out_path = IMAGES_DIR / f"{breed}_{i:03d}.jpg"
                    im.save(out_path, format="JPEG", quality=92)
                saved += 1
            except Exception as exc:  # corrupt file - skip
                print(f"  skipped {src_path.name}: {exc}")
            if saved >= TARGET_IMAGE_COUNT:
                return saved
    return saved


def _try_stl10(per_class: int = 30) -> int:
    """Fallback: STL-10 (10 classes of everyday objects)."""
    from torchvision.datasets import STL10

    raw_root = IMAGES_DIR.parent / "raw_stl10"
    raw_root.mkdir(parents=True, exist_ok=True)
    ds = STL10(root=str(raw_root), split="train", download=True)

    by_label: dict[int, list[int]] = {}
    for idx in range(len(ds)):
        label = int(ds.labels[idx])
        by_label.setdefault(label, []).append(idx)

    rng = random.Random(RANDOM_SEED)
    saved = 0
    for label, indices in by_label.items():
        rng.shuffle(indices)
        cls_name = ds.classes[label].replace(" ", "_")
        for i, idx in enumerate(indices[:per_class]):
            img, _ = ds[idx]
            img = img.convert("RGB")
            out_path = IMAGES_DIR / f"{cls_name}_{i:03d}.jpg"
            img.save(out_path, format="JPEG", quality=92)
            saved += 1
            if saved >= TARGET_IMAGE_COUNT:
                return saved
    return saved


def download() -> int:
    _ensure_clean_images_dir()
    print(f"Target: at least {TARGET_IMAGE_COUNT} images -> {IMAGES_DIR}")

    try:
        print("Trying Oxford-IIIT Pet (primary source)...")
        n = _try_oxford_pet()
        if n >= TARGET_IMAGE_COUNT:
            print(f"OK - saved {n} pet images")
            return n
        print(f"Only {n} obtained from pets, falling back to STL-10")
    except Exception as exc:
        print(f"Oxford pet download failed: {exc}")

    n = _try_stl10()
    print(f"Saved {n} STL-10 images")
    return n


if __name__ == "__main__":
    download()
