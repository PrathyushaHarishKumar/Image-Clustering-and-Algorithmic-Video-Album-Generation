"""Step 2 - Initial dataset analysis.

Walks the downloaded images, prints a quick summary (count, mean
size, mean RGB, file-size distribution, label-prefix histogram), and
saves a thumbnail grid + size scatter plot under output/plots.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from config import IMAGES_DIR, PLOT_DIR


SUPPORTED = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _list_images() -> list[Path]:
    return sorted(p for p in IMAGES_DIR.rglob("*") if p.suffix.lower() in SUPPORTED)


def analyze() -> dict:
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    paths = _list_images()
    if not paths:
        raise SystemExit("No images found - run download_dataset.py first.")

    widths, heights, mean_rgb, sizes_kb = [], [], [], []
    label_prefix = Counter()

    for p in paths:
        try:
            with Image.open(p) as im:
                im = im.convert("RGB")
                arr = np.asarray(im)
                widths.append(arr.shape[1])
                heights.append(arr.shape[0])
                mean_rgb.append(arr.reshape(-1, 3).mean(axis=0))
            sizes_kb.append(p.stat().st_size / 1024.0)
            # Use the part of the filename before the trailing _### as a label hint
            label_prefix[p.stem.rsplit("_", 1)[0]] += 1
        except Exception as exc:
            print(f"  unreadable {p.name}: {exc}")

    widths = np.array(widths)
    heights = np.array(heights)
    mean_rgb = np.array(mean_rgb)
    sizes_kb = np.array(sizes_kb)

    summary = {
        "n_images": int(len(paths)),
        "image_size": {
            "width_min": int(widths.min()),
            "width_max": int(widths.max()),
            "width_mean": float(widths.mean()),
            "height_min": int(heights.min()),
            "height_max": int(heights.max()),
            "height_mean": float(heights.mean()),
        },
        "file_size_kb": {
            "min": float(sizes_kb.min()),
            "max": float(sizes_kb.max()),
            "mean": float(sizes_kb.mean()),
        },
        "mean_rgb": [float(x) for x in mean_rgb.mean(axis=0)],
        "top_label_prefixes": label_prefix.most_common(10),
        "n_unique_label_prefixes": len(label_prefix),
    }

    print("=== Dataset summary ===")
    for k, v in summary.items():
        print(f"{k}: {v}")

    # Plot 1: image size scatter
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.scatter(widths, heights, s=10, alpha=0.5)
    ax.set_xlabel("width (px)")
    ax.set_ylabel("height (px)")
    ax.set_title(f"Image dimensions ({len(paths)} images)")
    fig.tight_layout()
    fig.savefig(PLOT_DIR / "01_image_sizes.png", dpi=130)
    plt.close(fig)

    # Plot 2: label prefix histogram (top 20)
    top = label_prefix.most_common(20)
    if top:
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh([t[0] for t in top][::-1], [t[1] for t in top][::-1])
        ax.set_xlabel("# images")
        ax.set_title("Most common filename prefixes (rough class hint)")
        fig.tight_layout()
        fig.savefig(PLOT_DIR / "02_label_prefixes.png", dpi=130)
        plt.close(fig)

    # Plot 3: thumbnail grid (first 36 images)
    grid_n = min(36, len(paths))
    cols = 6
    rows = (grid_n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 2, rows * 2))
    for i, ax in enumerate(np.array(axes).flatten()):
        ax.axis("off")
        if i < grid_n:
            with Image.open(paths[i]) as im:
                ax.imshow(im.convert("RGB"))
    fig.suptitle("Sample of dataset images", fontsize=12)
    fig.tight_layout()
    fig.savefig(PLOT_DIR / "03_sample_grid.png", dpi=120)
    plt.close(fig)

    with open(PLOT_DIR / "dataset_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    return summary


if __name__ == "__main__":
    analyze()
