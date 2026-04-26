"""Step 6 - Slideshow video for a given cluster, plus audio mux.

Pipeline
  1. Order the cluster's images by similarity to the centroid (most-central first).
  2. Letterbox each into 1280x720, write a fade-in/out frame sequence to mp4 with cv2.
  3. Synthesize a track for the cluster (generate_music.py) sized to the slideshow.
  4. Mux the silent video + wav into a final mp4 using moviepy (which falls back
     to imageio-ffmpeg's bundled binary, so we don't need a system ffmpeg).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import cv2
import numpy as np

from config import (
    CLUSTER_STATS_PATH,
    SLIDE_DURATION_SEC,
    VIDEO_DIR,
    VIDEO_FPS,
    VIDEO_RESOLUTION,
)
from generate_music import synthesize_for_cluster


def _letterbox(bgr: np.ndarray, target_wh: tuple[int, int]) -> np.ndarray:
    tw, th = target_wh
    h, w = bgr.shape[:2]
    scale = min(tw / w, th / h)
    new_w, new_h = int(w * scale), int(h * scale)
    resized = cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((th, tw, 3), dtype=np.uint8)
    x0, y0 = (tw - new_w) // 2, (th - new_h) // 2
    canvas[y0:y0 + new_h, x0:x0 + new_w] = resized
    return canvas


def _write_silent_video(image_paths: List[str], out_path: Path) -> float:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, VIDEO_FPS, VIDEO_RESOLUTION)
    if not writer.isOpened():
        raise RuntimeError(f"Could not open VideoWriter for {out_path}")

    frames_per_slide = int(SLIDE_DURATION_SEC * VIDEO_FPS)
    fade_n = max(1, int(0.25 * VIDEO_FPS))  # 0.25s cross-fade

    prev_canvas = None
    for p in image_paths:
        bgr = cv2.imread(p, cv2.IMREAD_COLOR)
        if bgr is None:
            continue
        canvas = _letterbox(bgr, VIDEO_RESOLUTION)

        # cross-fade from previous slide to current
        if prev_canvas is not None:
            for k in range(fade_n):
                a = (k + 1) / fade_n
                blended = cv2.addWeighted(prev_canvas, 1 - a, canvas, a, 0)
                writer.write(blended)
            hold_n = max(0, frames_per_slide - fade_n)
        else:
            hold_n = frames_per_slide
        for _ in range(hold_n):
            writer.write(canvas)
        prev_canvas = canvas

    # final fade to black
    if prev_canvas is not None:
        black = np.zeros_like(prev_canvas)
        for k in range(fade_n):
            a = (k + 1) / fade_n
            writer.write(cv2.addWeighted(prev_canvas, 1 - a, black, a, 0))
    writer.release()

    duration = (
        len(image_paths) * SLIDE_DURATION_SEC + fade_n / VIDEO_FPS
    )
    return duration


def _mux(silent_video: Path, wav: Path, out_path: Path) -> Path:
    """Combine video + wav into an mp4. Uses moviepy with the bundled ffmpeg."""
    # moviepy 2.x API
    from moviepy import AudioFileClip, VideoFileClip

    v = VideoFileClip(str(silent_video))
    a = AudioFileClip(str(wav)).subclipped(0, v.duration)
    final = v.with_audio(a)
    final.write_videofile(
        str(out_path),
        codec="libx264",
        audio_codec="aac",
        fps=VIDEO_FPS,
        threads=2,
        logger=None,
    )
    v.close()
    a.close()
    final.close()
    return out_path


def make_video_for_cluster(cluster_id: int) -> Path:
    with open(CLUSTER_STATS_PATH) as f:
        stats = json.load(f)
    if str(cluster_id) not in stats:
        raise SystemExit(f"Cluster {cluster_id} not found in {CLUSTER_STATS_PATH}")
    info = stats[str(cluster_id)]
    paths = info["ranked_paths"]   # already centroid-sorted by analyze_clusters
    print(f"Cluster {cluster_id}: writing slideshow with {len(paths)} images")

    silent = VIDEO_DIR / f"cluster_{cluster_id}_silent.mp4"
    duration = _write_silent_video(paths, silent)
    wav_meta = synthesize_for_cluster(cluster_id, duration)
    out = VIDEO_DIR / f"cluster_{cluster_id}.mp4"
    _mux(silent, Path(wav_meta["wav_path"]), out)
    silent.unlink(missing_ok=True)   # tidy up the temp silent file
    print(f"Wrote {out}")
    return out


def make_video_for_largest_cluster() -> Path:
    with open(CLUSTER_STATS_PATH) as f:
        stats = json.load(f)
    largest = max(stats.items(), key=lambda kv: kv[1]["size"])
    cid = int(largest[0])
    print(f"Largest cluster is {cid} (n={largest[1]['size']})")
    return make_video_for_cluster(cid)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--cluster", type=int, default=None,
                    help="Cluster id; default = largest cluster")
    a = ap.parse_args()
    if a.cluster is None:
        make_video_for_largest_cluster()
    else:
        make_video_for_cluster(a.cluster)
