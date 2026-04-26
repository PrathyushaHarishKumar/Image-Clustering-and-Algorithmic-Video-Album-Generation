"""End-to-end driver. `python src/main.py` runs all 7 homework steps."""
from __future__ import annotations

import time
from pathlib import Path

import download_dataset
import analyze_dataset
import extract_features
import cluster_images
import analyze_clusters
import create_video


def banner(msg: str) -> None:
    print("\n" + "=" * 70)
    print(f"  {msg}")
    print("=" * 70)


def main() -> None:
    t0 = time.time()

    banner("Step 1 - Dataset collection")
    download_dataset.download()

    banner("Step 2 - Initial dataset analysis")
    analyze_dataset.analyze()

    banner("Step 3 - CNN feature extraction (ResNet50)")
    extract_features.extract()

    banner("Step 4 - K-Means clustering")
    cluster_images.cluster()

    banner("Step 5 - Cluster observations")
    analyze_clusters.analyze()

    banner("Step 6 + 7 - Slideshow video for largest cluster + algorithmic music")
    out = create_video.make_video_for_largest_cluster()

    print(f"\nDone in {time.time() - t0:.1f}s")
    print(f"Final video: {out}")


if __name__ == "__main__":
    main()
