# SENG 691 HW5 - Image Albums via CNN + Clustering + Algorithmic Music

End-to-end pipeline that ingests >=200 photographs, clusters them by visual similarity using ResNet50 features, then renders a slideshow video for the largest cluster with **algorithmically-composed** background music whose tempo, key and percussion are derived from the cluster's visual statistics.

## Pipeline

| Step | Script | What it does |
|---|---|---|
| 1 | `src/download_dataset.py` | Downloads ~250 photos from Oxford-IIIT Pet (torchvision, public). |
| 2 | `src/analyze_dataset.py` | Image counts, size stats, sample grid, label-prefix histogram. |
| 3 | `src/extract_features.py` | Pretrained ResNet50 -> 2048-d L2-normed embeddings. |
| 4 | `src/cluster_images.py` | K-Means + silhouette sweep + t-SNE plot. |
| 5 | `src/analyze_clusters.py` | Per-cluster brightness / saturation / warmth / edge density + top-9 contact sheets. |
| 6 | `src/create_video.py` | 1280x720 cross-faded slideshow for the chosen cluster. |
| 7 | `src/generate_music.py` | Pure-numpy synth: cluster stats -> tempo / key / mode / percussion. |

`python src/main.py` runs all of them end-to-end.

## Quick-start (Windows / VS Code)

```powershell
# from the HW5 folder
py -3.11 -m venv .venv          # python 3.11 is the safest target for torch+moviepy
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# run everything
python src/main.py
```

If you prefer running steps individually (handy when iterating in VS Code):

```powershell
python src/download_dataset.py
python src/analyze_dataset.py
python src/extract_features.py
python src/cluster_images.py
python src/analyze_clusters.py
python src/create_video.py            # picks the largest cluster
python src/create_video.py --cluster 2  # or pick a specific cluster id
```

## Outputs

```
data/
  images/                # the 250-image dataset
  features.npy           # ResNet50 embeddings
  image_paths.json
  clusters.json          # K-Means labels + silhouette sweep
  cluster_stats.json     # per-cluster visual stats
output/
  plots/                 # 6 PNGs: sizes, prefixes, sample grid,
                         # t-SNE, silhouette sweep, cluster_*_top9
  music/cluster_*.wav    # algorithmically synthesized background tracks
  videos/cluster_*.mp4   # final slideshow + music
```

## Dataset reference

- **Oxford-IIIT Pet** -- 7,349 photos, 37 cat & dog breeds. Auto-downloaded via `torchvision.datasets.OxfordIIITPet`. Public: <https://www.robots.ox.ac.uk/~vgg/data/pets/>
- Fallback: **STL-10** (`torchvision.datasets.STL10`, public).

## Report

See `REPORT.md` for the written report covering each rubric item.
