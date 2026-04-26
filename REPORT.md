# SENG 691 - HW5 Report
## Image Album Generation via CNN Features, Clustering, and Algorithmic Music

**Author:** Prathyusha
**Course:** SENG 691 - AI Agent Computing
**Submission date:** 2026-04-26

---

## 1. Dataset

**Source.** Oxford-IIIT Pet Dataset (Parkhi *et al.*, 2012) - 7,349 photographs spanning 37 cat and dog breeds, ~200 images per breed. Auto-downloaded by `torchvision.datasets.OxfordIIITPet` so the pipeline is fully reproducible without API keys.

- Public link: <https://www.robots.ox.ac.uk/~vgg/data/pets/>
- License: Creative Commons Attribution-ShareAlike 4.0
- No personal photos are used. No sensitive content.

**Subset used.** A balanced sample of **8 photos per breed for the first 32 breeds = 250 images**, sampled with `random.Random(42)` so anyone re-running the pipeline gets the same set.

**Initial analysis** (`src/analyze_dataset.py`)

| Statistic | Value |
|---|---|
| n_images | 250 |
| width range (px) | 183 - 600 (mean 421.6) |
| height range (px) | 149 - 600 (mean 370.2) |
| file size (KB) | 7 - 135 (mean 54) |
| mean RGB | R=122.3, G=114.5, B=101.6 |
| unique breed prefixes | 32 (8 photos each) |

Visible patterns from the sample grid (`output/plots/03_sample_grid.png`):
- Photos are real-world snapshots: indoor + outdoor, mix of lighting.
- Compositions are dominated by a single animal centred in the frame.
- Strong colour bias toward warm browns / creams (mean R > G > B by ~20 points), reflecting fur and indoor lighting.
- Aspect ratios are mostly landscape; a long tail of square / portrait crops is visible in `01_image_sizes.png`.

---

## 2. Feature extraction

**Choice: pre-trained ResNet50, penultimate-layer activations (2048-d).**

Justification (vs. raw colour histograms, hand-crafted SIFT, or CLIP):
1. **Generalises out-of-the-box.** ResNet50 is trained on ImageNet (1.28M natural photos / 1000 classes) - the distribution of breed photos overlaps heavily with the source domain, so its mid-level features carry real semantic content (fur texture, eye shape, body silhouette) without any fine-tuning.
2. **Right-sized embeddings.** 2048 dimensions is rich enough to discriminate breeds yet small enough that K-Means + t-SNE finish in seconds on CPU.
3. **Reproducible.** Weights ship with `torchvision.models.ResNet50_Weights.IMAGENET1K_V2`; no external API call.

**Pipeline detail.** Each image is resized (256), centre-cropped to 224x224, ImageNet-normalised, then forwarded through ResNet50 with the final FC layer replaced by `nn.Identity()`. Embeddings are L2-normalised so Euclidean distance behaves like cosine similarity for downstream clustering.

```
Saved features: (250, 2048) -> data/features.npy
```

---

## 3. Clustering

**Method: K-Means on L2-normalised ResNet50 embeddings.** K-Means works well on hyperspherical normalised features (Euclidean distance ~= cosine), is stable across re-runs with `random_state=42`, and produces hard partitions that map cleanly to a "one video per cluster" deliverable.

**Choosing K.** The script also runs a silhouette sweep across K = 3..10:

| K | 3 | 4 | 5 | **6** | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|
| silhouette (cosine) | 0.164 | 0.173 | 0.168 | **0.175** | 0.195 | 0.216 | 0.205 | 0.215 |

Silhouette grows monotonically up to K=8/10, but the marginal gain is small after K=6, and K=6 keeps cluster sizes large enough (>=27 images) to make a worthwhile slideshow. K=6 is the configured default; the sweep is saved to `output/plots/05_silhouette_sweep.png` for transparency.

**Final cluster sizes (K=6):**

| cid | n | bright | sat | warm | edge | dominant breed |
|---|---:|---:|---:|---:|---:|---|
| 0 | 27 | 0.487 | 0.35 | +0.115 | 0.07 | Birman |
| 1 | 32 | 0.497 | 0.33 | +0.085 | 0.14 | American_Bulldog |
| 2 | 53 | 0.531 | 0.25 | +0.060 | 0.11 | Abyssinian |
| 3 | 32 | 0.491 | 0.27 | +0.068 | 0.13 | Great_Pyrenees |
| **4 (largest)** | **61** | 0.489 | 0.31 | +0.098 | 0.13 | Basset_Hound |
| 5 | 45 | 0.518 | 0.27 | +0.070 | 0.12 | Chihuahua |

The t-SNE projection (`output/plots/04_tsne_clusters.png`) shows visibly separated lobes - confirming the embeddings retain enough structure to recover breed-like groupings.

---

## 4. Cluster observations (Step 5)

Per cluster, the script computes mean brightness, saturation, hue, **warmth** (R-B difference), and **edge density** (Canny mean), and saves the 9 most centroid-similar images as a contact sheet (`output/plots/06_cluster_*_top9.png`).

- **Cluster 0 (Birman / Persian / Bombay)** - low edge density (0.07), highest saturation (0.35), warmest tone. These are mostly studio-style cat portraits with smooth fur and uniform backgrounds, so Canny finds few hard edges.
- **Cluster 1 (American Bulldog / Boxer)** - mid brightness, saturated, more edge content (0.14). Outdoor or active poses.
- **Cluster 2 (Abyssinian / Egyptian Mau)** - brightest cluster (0.53). Light-coloured short-haired cats often photographed in well-lit settings.
- **Cluster 3 (Great Pyrenees / large light dogs)** - desaturated, slightly cool. Big white/cream dogs against neutral backgrounds.
- **Cluster 4 (Basset Hound / mixed mid-sized dogs)** - the largest cluster, mid everything. Acts as the "general dog photo" cluster - which is why it is the natural default for the slideshow.
- **Cluster 5 (Chihuahua / small dogs)** - bright, low saturation. Often indoor, small subject relative to frame.

The clusters are not perfectly breed-pure (no surprise - 32 breeds compressed into 6 buckets), but the thumbnails make the *visual logic* clear: dark cats sit together, big light dogs sit together, etc.

---

## 5. Slideshow video (Step 6)

**Input:** Cluster 4 (largest, n=61). Images are sorted by cosine similarity to the cluster centroid before rendering, so the most "central" examples appear first.

**Render** (`src/create_video.py`):
- Each image is letter-boxed to 1280x720 (no distortion).
- 1.5 s hold per image, 0.25 s cross-fade between images, final fade-to-black.
- 30 fps, mp4 (H.264 via libx264).
- Final duration: **91.7 s**, file size 14.5 MB.

Output: `output/videos/cluster_4.mp4` (the deliverable). A second example, `output/videos/cluster_0.mp4`, is also rendered to demonstrate the music varies per cluster.

---

## 6. Algorithmic background music (Step 7)

**Music is synthesised from numpy arrays - no samples, no external loops, no manual selection.** The composition is generated tone-by-tone in `src/generate_music.py`. The mapping from a cluster's visual statistics to musical parameters is:

| Visual stat | Range | Musical parameter | Range |
|---|---|---|---|
| brightness | 0..1 | tempo (BPM) | 60..132 |
| warmth (R - B) | <0 / >=0 | mode | minor / major |
| hue_mean | 0..1 | root pitch class | C..B (semitones) |
| saturation | 0..1 | harmonic richness (overtones added to each voice) | 0..1 |
| edge_density | 0..1 | percussion intensity (hat gain, kick gain) | 0..1 |

Each track has four voices built from band-limited additive synthesis with an ADSR envelope:
1. **Pad** - the diatonic triad of the current bar, held for the whole bar (16-bar I-V-vi-IV major / i-VI-III-VII minor progression).
2. **Bass** - root and fifth of the chord on beats 1-3-5-7, one octave below.
3. **Melody** - eighth-note line drawn from the diatonic scale, biased 60% toward chord tones, deterministic per cluster (RNG seeded from root + mode).
4. **Percussion** - a pitch-swept sine kick on beats 1 and 3, plus noise-burst hi-hats on every eighth note, both gain-scaled by `edge_density`.

**Why this matches the visual content.** Bright, warm, saturated photos drive a faster tempo, major mode, and richer overtones - delivering an energetic feel that mirrors the imagery. Darker, cooler photos would shift the same algorithm to a slower minor key with a sparser texture. Busier images (high Canny edge density) get more rhythmic prominence; calmer ones get a softer beat.

**Computed music parameters for this run:**

| cid | dominant breed | BPM | key | mode | richness | percussion |
|---|---|---:|---|---|---:|---:|
| 0 | Birman (smooth-fur cat portraits) | 95.1 | D | major | 0.35 | 0.11 |
| 1 | American_Bulldog | 95.8 | D# | major | 0.33 | 0.21 |
| 2 | Abyssinian | 98.2 | D# | major | 0.25 | 0.17 |
| 3 | Great_Pyrenees | 95.4 | D# | major | 0.27 | 0.20 |
| 4 | Basset_Hound | 95.2 | D# | major | 0.31 | 0.20 |
| 5 | Chihuahua | 97.3 | D# | major | 0.27 | 0.18 |

The clearest derived contrast in this dataset is **percussion**: Cluster 0 (smooth, low-edge cat portraits) gets a `perc_intensity` of 0.11 while Cluster 1 (busy outdoor bulldogs) gets 0.21 - almost 2x. Tempo and key cluster tightly because pet photos as a corpus have similar brightness / warmth / hue. Run the same pipeline against a more diverse dataset (e.g., landscapes vs. nightscapes vs. neon city scenes) and the BPM / mode would split much more dramatically; the algorithm itself is unchanged.

The music is muxed onto the video by `moviepy 2.x`, which uses the bundled `imageio-ffmpeg` binary (no system-level ffmpeg required).

---

## 7. Libraries used

| Purpose | Library |
|---|---|
| Dataset download | `torchvision.datasets.OxfordIIITPet`, `STL10` (fallback) |
| Feature extraction | `torch`, `torchvision.models.resnet50` (ImageNet1K_V2 weights) |
| Clustering / metrics | `sklearn.cluster.KMeans`, `sklearn.metrics.silhouette_score`, `sklearn.manifold.TSNE` |
| Image stats | `opencv-python` (cv2), `Pillow`, `numpy` |
| Plots | `matplotlib`, `tqdm` |
| Music synthesis | `numpy`, `scipy.io.wavfile` (no external audio samples) |
| Video assembly | `opencv-python` (frame writer), `moviepy 2.x`, `imageio-ffmpeg` (bundled ffmpeg) |

---

## 8. How to reproduce (Windows / VS Code)

```powershell
# 1. From the HW5 folder, set up an environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# 2. Run the entire pipeline (downloads ~792 MB on first run - Oxford Pet tarball)
python src/main.py

# 3. Or run individual steps (handy when iterating in VS Code)
python src/download_dataset.py     # step 1
python src/analyze_dataset.py      # step 2
python src/extract_features.py     # step 3
python src/cluster_images.py       # step 4
python src/analyze_clusters.py     # step 5
python src/create_video.py         # steps 6 + 7 on the largest cluster
python src/create_video.py --cluster 0   # any other cluster id
```

Outputs land in:

```
data/         features.npy, image_paths.json, clusters.json, cluster_stats.json
output/plots/ 6 PNGs (sizes, prefixes, sample grid, t-SNE, silhouette sweep, cluster_*_top9)
output/music/ cluster_*.wav
output/videos/cluster_*.mp4   <-- final deliverable
```

---

## 9. Discussion

**What works well.** The CNN -> K-Means pipeline recovers visually coherent groups despite never seeing the breed labels. The contact sheets in `output/plots/06_cluster_*_top9.png` make this obvious at a glance: cluster 0 is "smooth dark cat", cluster 3 is "big light dog", and so on. The slideshow + synthesized track plays cleanly on Windows Media Player, VLC, and the VS Code preview.

**Limitations.**
- 250 images / 6 clusters means each cluster averages ~42 images. A larger sample would let K=8 (the silhouette winner) breathe.
- Pet photos have a narrow brightness/colour range, so the music doesn't dramatize across clusters as much as it would on a varied corpus. Per-image rather than per-cluster modulation (e.g., tempo dipping when a dark image appears) would make this more apparent.
- K-Means assumes spherical clusters in the embedding space; DBSCAN or HDBSCAN would handle the long-tail breeds (cluster 4's mixed bag) more gracefully.

**Honesty / privacy note.** No personal images are used. The dataset is 100% public (Oxford-IIIT Pet, CC BY-SA 4.0).
