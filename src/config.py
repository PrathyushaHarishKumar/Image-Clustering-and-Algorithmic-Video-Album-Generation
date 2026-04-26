"""Central configuration for the HW5 pipeline.

All paths are anchored to the project root so the pipeline runs the same
whether it is launched from the repo root or the src/ folder.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
IMAGES_DIR = DATA_DIR / "images"
FEATURES_PATH = DATA_DIR / "features.npy"
PATHS_PATH = DATA_DIR / "image_paths.json"
CLUSTERS_PATH = DATA_DIR / "clusters.json"
CLUSTER_STATS_PATH = DATA_DIR / "cluster_stats.json"

OUTPUT_DIR = PROJECT_ROOT / "output"
VIDEO_DIR = OUTPUT_DIR / "videos"
MUSIC_DIR = OUTPUT_DIR / "music"
PLOT_DIR = OUTPUT_DIR / "plots"

# Pipeline knobs
TARGET_IMAGE_COUNT = 250          # at least 200 per the rubric
NUM_CLUSTERS = 6                  # K for K-Means
RANDOM_SEED = 42
IMAGE_SIZE = 224                  # ResNet50 input size
SLIDE_DURATION_SEC = 1.5          # how long each image is shown
VIDEO_FPS = 30
VIDEO_RESOLUTION = (1280, 720)    # 720p slideshow
AUDIO_SAMPLE_RATE = 44100
