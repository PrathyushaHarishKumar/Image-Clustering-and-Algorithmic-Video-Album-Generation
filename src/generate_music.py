"""Step 7 - Algorithmic background music.

The choice of music is **derived from the cluster's visual statistics** -
not random and not hand-picked.

Mapping from visual stats to musical parameters
-----------------------------------------------
brightness  (0..1)   -> tempo  (60..132 BPM)        bright photos = faster
warmth      (-1..1)  -> mode   (major if warm, minor if cool)
hue_mean    (0..1)   -> root note (C..B)             different hue -> different key
saturation  (0..1)   -> waveform harmonic richness   vivid -> more overtones
edge_density(0..1)   -> percussion intensity         busy frames -> more beat

We synthesise a 16-bar progression in the chosen key with bass + chord +
melody voices, mix in noise-burst percussion, apply per-note ADSR, then
write a 16-bit PCM .wav. No samples or external loops are used; the
audio is built tone-by-tone from numpy arrays.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import numpy as np
from scipy.io import wavfile

from config import AUDIO_SAMPLE_RATE, CLUSTER_STATS_PATH, MUSIC_DIR


# ---------------------------------------------------------------------------
# Music theory helpers
# ---------------------------------------------------------------------------

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# scale degrees in semitones from the root
MAJOR_SCALE = [0, 2, 4, 5, 7, 9, 11]
MINOR_SCALE = [0, 2, 3, 5, 7, 8, 10]
# I - V - vi - IV (major) / i - VI - III - VII (minor) - cliché but pleasant
MAJOR_PROGRESSION = [0, 4, 5, 3]
MINOR_PROGRESSION = [0, 5, 2, 6]


def midi_to_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def chord_notes(root_midi: int, scale: List[int], degree: int) -> List[int]:
    """Triad on the given scale degree using the diatonic scale."""
    s = scale + [n + 12 for n in scale]  # extend so degree+4 doesn't fall off
    return [root_midi + s[degree], root_midi + s[degree + 2], root_midi + s[degree + 4]]


# ---------------------------------------------------------------------------
# Synthesis primitives
# ---------------------------------------------------------------------------

def _adsr(n: int, attack=0.02, decay=0.05, sustain=0.7, release=0.10) -> np.ndarray:
    """Linear ADSR envelope of length n samples, total duration n/SR seconds."""
    a = max(1, int(n * attack))
    d = max(1, int(n * decay))
    r = max(1, int(n * release))
    s = max(1, n - (a + d + r))
    env = np.concatenate([
        np.linspace(0, 1, a, endpoint=False),
        np.linspace(1, sustain, d, endpoint=False),
        np.full(s, sustain),
        np.linspace(sustain, 0, r, endpoint=True),
    ])
    if env.size < n:
        env = np.pad(env, (0, n - env.size))
    return env[:n]


def _voice(freq: float, dur_s: float, sr: int, harmonic_richness: float) -> np.ndarray:
    """Sine + a few odd harmonics weighted by `harmonic_richness` (0..1)."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    wave = np.sin(2 * np.pi * freq * t)
    if harmonic_richness > 0:
        wave += 0.35 * harmonic_richness * np.sin(2 * np.pi * 2 * freq * t)
        wave += 0.18 * harmonic_richness * np.sin(2 * np.pi * 3 * freq * t)
        wave += 0.08 * harmonic_richness * np.sin(2 * np.pi * 5 * freq * t)
    wave *= _adsr(n)
    peak = np.abs(wave).max()
    if peak > 0:
        wave = wave / peak
    return wave.astype(np.float32)


def _kick(dur_s: float, sr: int) -> np.ndarray:
    """A simple kick drum: pitch-swept sine + noise click."""
    n = int(dur_s * sr)
    t = np.arange(n) / sr
    pitch = 110.0 * np.exp(-t * 25.0) + 50.0
    body = np.sin(2 * np.pi * pitch * t) * np.exp(-t * 8.0)
    click_len = max(1, int(0.005 * sr))
    click = np.random.randn(click_len) * np.exp(-np.linspace(0, 8, click_len))
    body[:click_len] += click * 0.4
    body /= max(1.0, np.abs(body).max())
    return body.astype(np.float32)


def _hat(dur_s: float, sr: int) -> np.ndarray:
    """A hi-hat-ish noise burst."""
    n = int(dur_s * sr)
    noise = np.random.randn(n)
    env = np.exp(-np.linspace(0, 30, n))
    out = noise * env
    out /= max(1.0, np.abs(out).max())
    return out.astype(np.float32) * 0.6


# ---------------------------------------------------------------------------
# Cluster -> music params
# ---------------------------------------------------------------------------

def cluster_to_params(visual: Dict[str, float]) -> Dict:
    brightness = float(visual["brightness"])
    saturation = float(visual["saturation"])
    hue_mean = float(visual["hue_mean"])
    warmth = float(visual["warmth"])
    edges = float(visual["edge_density"])

    tempo = 60.0 + brightness * 72.0           # 60..132 BPM
    mode = "major" if warmth >= 0 else "minor"
    root_pitch_class = int(round(hue_mean * 11))  # 0..11
    root_midi = 48 + root_pitch_class          # around C3..B3
    harmonic_richness = float(np.clip(saturation, 0, 1))
    perc_intensity = float(np.clip(edges * 1.5, 0, 1))

    return {
        "tempo_bpm": float(tempo),
        "mode": mode,
        "root_midi": int(root_midi),
        "root_name": NOTE_NAMES[root_pitch_class],
        "harmonic_richness": harmonic_richness,
        "percussion_intensity": perc_intensity,
        "source_visual": visual,
    }


# ---------------------------------------------------------------------------
# Composer
# ---------------------------------------------------------------------------

def synthesize_track(params: Dict, total_duration_s: float, out_path: Path) -> Dict:
    sr = AUDIO_SAMPLE_RATE
    bpm = params["tempo_bpm"]
    beat_s = 60.0 / bpm
    bar_s = beat_s * 4
    mode = params["mode"]
    scale = MAJOR_SCALE if mode == "major" else MINOR_SCALE
    progression = MAJOR_PROGRESSION if mode == "major" else MINOR_PROGRESSION
    root = params["root_midi"]
    rich = params["harmonic_richness"]
    perc = params["percussion_intensity"]

    n_total = int(total_duration_s * sr)
    track = np.zeros(n_total, dtype=np.float32)

    def _add(buf: np.ndarray, start_s: float, gain: float = 1.0) -> None:
        i = int(start_s * sr)
        j = min(i + buf.size, n_total)
        if j <= i:
            return
        track[i:j] += buf[: j - i] * gain

    bars_needed = int(np.ceil(total_duration_s / bar_s)) + 1
    rng = np.random.default_rng(int(root * 7 + (1 if mode == "major" else 2)))

    for bar_idx in range(bars_needed):
        bar_start = bar_idx * bar_s
        if bar_start >= total_duration_s:
            break
        degree = progression[bar_idx % len(progression)]
        chord = chord_notes(root, scale, degree)

        # Pad chord (held for the bar, lower octave for body)
        for note in chord:
            f = midi_to_freq(note + 12)  # raise an octave for clarity
            _add(_voice(f, bar_s * 0.95, sr, rich * 0.6), bar_start, gain=0.18)

        # Walking bass: root on 1, fifth on 3
        bass_root = midi_to_freq(root + chord[0] - root - 12)  # one octave below
        # safer: use raw degree note minus 12
        bass_low = midi_to_freq(chord[0] - 12)
        bass_fifth = midi_to_freq(chord[2] - 12)
        _add(_voice(bass_low, beat_s * 0.95, sr, rich * 0.4), bar_start + 0 * beat_s, gain=0.32)
        _add(_voice(bass_low, beat_s * 0.95, sr, rich * 0.4), bar_start + 1 * beat_s, gain=0.28)
        _add(_voice(bass_fifth, beat_s * 0.95, sr, rich * 0.4), bar_start + 2 * beat_s, gain=0.32)
        _add(_voice(bass_low, beat_s * 0.95, sr, rich * 0.4), bar_start + 3 * beat_s, gain=0.28)

        # Melody: 8 eighth-notes drawn from the diatonic scale, biased toward chord tones
        scale_pool = [root + s + 24 for s in scale]  # two octaves up
        chord_pool = [c + 12 for c in chord]
        for k in range(8):
            t = bar_start + k * (beat_s / 2)
            if rng.random() < 0.6:
                note = rng.choice(chord_pool)
            else:
                note = rng.choice(scale_pool)
            _add(_voice(midi_to_freq(int(note)), beat_s * 0.45, sr, rich), t, gain=0.20)

        # Percussion - kick on 1 & 3 (always), hat on every eighth scaled by perc
        _add(_kick(0.18, sr), bar_start + 0 * beat_s, gain=0.55 * (0.4 + 0.6 * perc))
        _add(_kick(0.18, sr), bar_start + 2 * beat_s, gain=0.55 * (0.4 + 0.6 * perc))
        for k in range(8):
            _add(_hat(0.06, sr), bar_start + k * (beat_s / 2), gain=0.18 * perc)

    # 50ms fade-in / 250ms fade-out, normalise, save 16-bit PCM
    fi = min(int(0.05 * sr), n_total)
    fo = min(int(0.25 * sr), n_total)
    track[:fi] *= np.linspace(0, 1, fi)
    track[-fo:] *= np.linspace(1, 0, fo)
    peak = float(np.abs(track).max())
    if peak > 0:
        track = track / peak * 0.9
    pcm = (track * 32767.0).astype(np.int16)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(out_path), sr, pcm)

    return {
        "tempo_bpm": params["tempo_bpm"],
        "mode": params["mode"],
        "root_name": params["root_name"],
        "harmonic_richness": params["harmonic_richness"],
        "percussion_intensity": params["percussion_intensity"],
        "duration_s": float(total_duration_s),
        "wav_path": str(out_path),
    }


def synthesize_for_cluster(cluster_id: int, duration_s: float) -> Dict:
    with open(CLUSTER_STATS_PATH) as f:
        stats = json.load(f)
    info = stats[str(cluster_id)]
    params = cluster_to_params(info["visual"])
    out = MUSIC_DIR / f"cluster_{cluster_id}.wav"
    meta = synthesize_track(params, duration_s, out)
    print(
        f"Cluster {cluster_id}: {meta['tempo_bpm']:.0f} BPM, "
        f"{meta['root_name']} {meta['mode']}, "
        f"richness={params['harmonic_richness']:.2f}, "
        f"perc={params['percussion_intensity']:.2f} -> {out.name}"
    )
    return meta


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--cluster", type=int, default=0)
    ap.add_argument("--duration", type=float, default=20.0)
    a = ap.parse_args()
    synthesize_for_cluster(a.cluster, a.duration)
