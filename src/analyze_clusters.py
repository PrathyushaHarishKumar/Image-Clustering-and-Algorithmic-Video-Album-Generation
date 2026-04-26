"""Step 5 - Describe each cluster.

For every cluster:
 * compute the mean RGB / brightness / saturation / edge density,
 * grab the top-9 thumbnails closest to the centroid for a contact sheet,
 * derive the dominant filename-prefix (a stand-in for "what is this cluster?"),
 * dump a JSON of stats that the music synthesizer reads later.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from sklearn.cluster import KMeans

from config import (
    CLUSTERS_PATH,
    CLUSTER_STATS_PATH,
    FEATURES_PATH,
    NUM_CLUSTERS,
    PLOT_DIR,
    RANDOM_SEED,
)


def _visual_stats(path: str) -> dict:
    """Cheap visual descriptors used both for the report and music mapping."""
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:  # PIL fallback
        with Image.open(path) as im:
            bgr = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 160)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).reshape(-1, 3).mean(axis=0)
    return {
        "brightness": float(hsv[..., 2].mean() / 255.0),  # 0..1
        "saturation": float(hsv[..., 1].mean() / 255.0),
        "hue_mean": float(hsv[..., 0].mean() / 179.0),
        "warmth": float((rgb[0] - rgb[2]) / 255.0),       # red minus blue
        "edge_density": float(edges.mean() / 255.0),
        "mean_rgb": [float(x) for x in rgb],
    }


def _aggregate(stats_list: list[dict]) -> dict:
    keys = ["brightness", "saturation", "hue_mean", "warmth", "edge_density"]
    out = {k: float(np.mean([s[k] for s in stats_list])) for k in keys}
    rgb = np.mean([s["mean_rgb"] for s in stats_list], axis=0)
    out["mean_rgb"] = [float(x) for x in rgb]
    return out


def analyze() -> dict:
    with open(CLUSTERS_PATH) as f:
        cluster_payload = json.load(f)
    paths = cluster_payload["paths"]
    labels = np.array(cluster_payload["labels"], dtype=int)
    features = np.load(FEATURES_PATH)

    # Re-fit centroids on the same K so we can rank "closest to centroid"
    km = KMeans(n_clusters=NUM_CLUSTERS, n_init=20, random_state=RANDOM_SEED)
    km.fit(features)
    centroids = km.cluster_centers_

    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    cluster_info: dict[int, dict] = {}
    for c in range(NUM_CLUSTERS):
        idx = np.where(labels == c)[0]
        if idx.size == 0:
            continue
        members = [paths[i] for i in idx]
        prefix_counts = Counter(Path(p).stem.rsplit("_", 1)[0] for p in members)
        per_image = [_visual_stats(p) for p in members]
        agg = _aggregate(per_image)

        # rank members by similarity to centroid (cosine since features L2-normed)
        sims = features[idx] @ centroids[c]
        order = np.argsort(-sims)
        ranked = [members[i] for i in order]

        cluster_info[c] = {
            "size": int(len(members)),
            "dominant_prefixes": prefix_counts.most_common(5),
            "visual": agg,
            "ranked_paths": ranked,            # most central first
            "centroid_sim_top": float(sims[order[0]]),
            "centroid_sim_mean": float(sims.mean()),
        }

        # contact sheet (top 9 closest to centroid)
        top = ranked[:9]
        cols = 3
        rows = (len(top) + cols - 1) // cols
        fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.4, rows * 2.4))
        for ax, p in zip(np.array(axes).flatten(), top):
            with Image.open(p) as im:
                ax.imshow(im.convert("RGB"))
            ax.set_title(Path(p).name, fontsize=7)
            ax.axis("off")
        for ax in np.array(axes).flatten()[len(top):]:
            ax.axis("off")
        warmth_sign = "warm" if agg["warmth"] > 0 else "cool"
        fig.suptitle(
            f"Cluster {c}  n={len(members)}  "
            f"bright={agg['brightness']:.2f}  sat={agg['saturation']:.2f}  "
            f"{warmth_sign}({agg['warmth']:+.2f})",
            fontsize=10,
        )
        fig.tight_layout()
        fig.savefig(PLOT_DIR / f"06_cluster_{c}_top9.png", dpi=130)
        plt.close(fig)

    with open(CLUSTER_STATS_PATH, "w") as f:
        json.dump(cluster_info, f, indent=2)
    print(f"Saved cluster stats -> {CLUSTER_STATS_PATH}")

    print("\n=== Cluster observations ===")
    for c, info in cluster_info.items():
        print(
            f"Cluster {c}: n={info['size']:3d}  "
            f"bright={info['visual']['brightness']:.2f}  "
            f"sat={info['visual']['saturation']:.2f}  "
            f"warm={info['visual']['warmth']:+.2f}  "
            f"edge={info['visual']['edge_density']:.2f}  "
            f"top_prefix={info['dominant_prefixes'][0] if info['dominant_prefixes'] else '?'}"
        )
    return cluster_info


if __name__ == "__main__":
    analyze()
