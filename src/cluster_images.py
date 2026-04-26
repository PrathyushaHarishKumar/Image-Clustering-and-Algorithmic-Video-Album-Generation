"""Step 4 - Cluster the ResNet50 embeddings with K-Means.

We pick K via two passes: the configured NUM_CLUSTERS as the default,
plus an automatic silhouette sweep (K=3..10) so the report can comment
on the best K. The chosen labels are saved alongside a t-SNE plot.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from sklearn.cluster import KMeans
from sklearn.manifold import TSNE
from sklearn.metrics import silhouette_score

from config import (
    CLUSTERS_PATH,
    FEATURES_PATH,
    NUM_CLUSTERS,
    PATHS_PATH,
    PLOT_DIR,
    RANDOM_SEED,
)


def _silhouette_sweep(features: np.ndarray, ks=range(3, 11)) -> dict:
    scores = {}
    for k in ks:
        km = KMeans(n_clusters=k, n_init=10, random_state=RANDOM_SEED)
        labels = km.fit_predict(features)
        scores[k] = float(silhouette_score(features, labels, metric="cosine"))
    return scores


def cluster() -> dict:
    if not FEATURES_PATH.exists():
        raise SystemExit("features.npy not found - run extract_features.py first.")

    features = np.load(FEATURES_PATH)
    with open(PATHS_PATH) as f:
        paths = json.load(f)

    print(f"Clustering {features.shape[0]} vectors of dim {features.shape[1]}")

    # Sweep K to find the most defensible value, but keep config K as the chosen one
    sweep = _silhouette_sweep(features)
    best_k = max(sweep, key=sweep.get)
    print(f"Silhouette sweep (cosine): {sweep}")
    print(f"  best K by silhouette = {best_k} (score {sweep[best_k]:.3f})")
    print(f"  using configured K = {NUM_CLUSTERS}")

    km = KMeans(n_clusters=NUM_CLUSTERS, n_init=20, random_state=RANDOM_SEED)
    labels = km.fit_predict(features).astype(int)
    sil = float(silhouette_score(features, labels, metric="cosine"))

    cluster_to_paths: dict[int, list[str]] = {c: [] for c in range(NUM_CLUSTERS)}
    for p, c in zip(paths, labels):
        cluster_to_paths[int(c)].append(p)

    payload = {
        "labels": labels.tolist(),
        "paths": paths,
        "cluster_sizes": {int(k): len(v) for k, v in cluster_to_paths.items()},
        "silhouette_chosen_k": sil,
        "silhouette_sweep": sweep,
        "best_k_by_silhouette": int(best_k),
        "k_used": NUM_CLUSTERS,
        "centroids_shape": list(km.cluster_centers_.shape),
    }
    with open(CLUSTERS_PATH, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"Saved cluster assignments -> {CLUSTERS_PATH}")
    print(f"Cluster sizes: {payload['cluster_sizes']}")

    # t-SNE projection plot
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    tsne = TSNE(n_components=2, perplexity=30, init="pca",
                random_state=RANDOM_SEED)
    proj = tsne.fit_transform(features)
    fig, ax = plt.subplots(figsize=(7, 6))
    sc = ax.scatter(proj[:, 0], proj[:, 1], c=labels, cmap="tab10", s=14)
    ax.set_title(f"t-SNE of ResNet50 features  (K={NUM_CLUSTERS}, sil={sil:.2f})")
    fig.colorbar(sc, ax=ax, label="cluster id")
    fig.tight_layout()
    fig.savefig(PLOT_DIR / "04_tsne_clusters.png", dpi=130)
    plt.close(fig)

    # silhouette sweep bar chart
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(list(sweep.keys()), list(sweep.values()))
    ax.set_xlabel("K")
    ax.set_ylabel("silhouette score (cosine)")
    ax.set_title("Choosing K by silhouette")
    fig.tight_layout()
    fig.savefig(PLOT_DIR / "05_silhouette_sweep.png", dpi=130)
    plt.close(fig)

    return payload


if __name__ == "__main__":
    cluster()
