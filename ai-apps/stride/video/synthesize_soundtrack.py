# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Deterministic Calm Daylight 30-second upbeat 112 BPM procedural soundtrack generator.

Synthesizes an exact 30.0-second (44,100 Hz, 16-bit stereo PCM) C-major / Mixolydian
groove at -11.5 dBFS layering a soft sine kick on beats 1 and 3, biquad band-passed
Xorshift32 eighth-note shaker, warm plucked bass, syncopated electric piano, bright
marimba arpeggios, and tactile UI chimes synchronized to Stride's 6-scene explainer
storyboard using only the Python 3.12 standard library.
"""

from __future__ import annotations

import argparse
import array
import math
import struct
import wave
from pathlib import Path

SAMPLE_RATE: int = 44_100
MIX_DECIMATION: int = 2
MIX_SAMPLE_RATE: int = SAMPLE_RATE // MIX_DECIMATION
BED_DECIMATION: int = 4
BED_SAMPLE_RATE: int = SAMPLE_RATE // BED_DECIMATION
DURATION_SECONDS: float = 30.0
NUM_CHANNELS: int = 2
SAMPLE_WIDTH_BYTES: int = 2
TOTAL_FRAMES: int = 1_323_000
MIX_FRAMES: int = TOTAL_FRAMES // MIX_DECIMATION
BED_FRAMES: int = TOTAL_FRAMES // BED_DECIMATION
INT16_FULL_SCALE: int = 32_767
TARGET_PEAK_DBFS: float = -11.5
BPM: float = 112.0
BEAT_SECONDS: float = 60.0 / BPM
EIGHTH_SECONDS: float = 30.0 / BPM
BUS_SATURATION_DRIVE: float = 1.03
FADE_IN_SECONDS: float = 0.4
FADE_OUT_START_SECONDS: float = 28.8

STORYBOARD_CUE_SECONDS: tuple[float, ...] = (
    0.0,
    4.5,
    5.8,
    7.2,
    9.5,
    16.0,
    21.5,
    26.0,
)

DEFAULT_OUTPUT_PATH: Path = (
    Path(__file__).resolve().parent / "stride_overview_30s.wav"
)

# Equal-temperament pitch frequencies (Hz, A4 = 440.0 Hz) in C major / Mixolydian.
# Aligns with Stride's celebration chime (celebrate.js: C5 = 523.25, G5 = 783.99).
NOTE_HZ: dict[str, float] = {
    "C2": 65.41,
    "D2": 73.42,
    "E2": 82.41,
    "F2": 87.31,
    "G2": 98.00,
    "A2": 110.00,
    "Bb2": 116.54,
    "B2": 123.47,
    "C3": 130.81,
    "D3": 146.83,
    "E3": 164.81,
    "F3": 174.61,
    "G3": 196.00,
    "A3": 220.00,
    "Bb3": 233.08,
    "B3": 246.94,
    "C4": 261.63,
    "D4": 293.66,
    "E4": 329.63,
    "F4": 349.23,
    "G4": 392.00,
    "A4": 440.00,
    "Bb4": 466.16,
    "B4": 493.88,
    "C5": 523.25,
    "D5": 587.33,
    "E5": 659.26,
    "F5": 698.46,
    "G5": 783.99,
    "A5": 880.00,
    "B5": 987.77,
    "C6": 1046.50,
    "D6": 1174.66,
    "E6": 1318.51,
}

PartialsSpec = tuple[tuple[float, float, float], ...]

# Timbral recipes: (partials[(freq_mult, rel_amp, decay_tau_s)], attack_s, max_dur_s).
# Max harmonic partial frequency is 3 * E6 = 3,955.5 Hz (<< 11,025 Hz Nyquist).
INSTRUMENT_SPECS: dict[str, tuple[PartialsSpec, float, float]] = {
    "bass": (
        ((1.0, 1.00, 2.40), (2.0, 0.32, 1.15), (3.0, 0.09, 0.45)),
        0.012,
        3.60,
    ),
    "ep": (
        ((1.0, 1.00, 2.20), (2.0, 0.22, 0.95), (3.0, 0.055, 0.34)),
        0.014,
        3.80,
    ),
    "marimba": (
        ((1.0, 1.00, 0.36), (4.0, 0.15, 0.070)),
        0.005,
        0.70,
    ),
    "chime": (
        ((1.0, 1.00, 0.52), (2.0, 0.20, 0.22), (3.0, 0.05, 0.10)),
        0.004,
        1.60,
    ),
    "tick": (
        ((1.0, 1.00, 0.075), (3.2, 0.16, 0.025)),
        0.003,
        0.22,
    ),
}

# Upbeat 112 BPM C-major / Mixolydian chord bars across Scenes 1-6 (0.0s -> 30.0s).
# Format: (start_s, end_s, root_bass, fifth_bass, chord_voicing_notes, feel)
CHORD_BARS: tuple[tuple[float, float, str, str, tuple[str, ...], str], ...] = (
    # Scene 1 (0.0s - 4.5s): Hook, Master Plan & Cue/Stack (Cmaj9 -> Fmaj9)
    (0.00, 2.25, "C2", "G2", ("E3", "G3", "B3", "D4", "G4"), "groovy"),
    (2.25, 4.50, "F2", "C3", ("A3", "C4", "E4", "G4"), "groovy"),
    # Scene 2 (4.5s - 9.5s): Two-Tap Logging, Votes & Confetti (Am9 -> Bbmaj9 -> G13)
    (4.50, 7.00, "A2", "E2", ("G3", "B3", "C4", "E4", "G4"), "upbeat"),
    (7.00, 8.30, "Bb2", "F2", ("D3", "F3", "A3", "C4", "D4"), "upbeat"),
    (8.30, 9.50, "G2", "D3", ("F3", "A3", "B3", "E4"), "upbeat"),
    # Scene 3 (9.5s - 16.0s): 10-Min Focus Timer, NMT & Goldilocks (Fmaj9 -> Dm9 -> Gsus)
    (9.50, 12.75, "F2", "C3", ("A3", "C4", "E4", "G4"), "focus"),
    (12.75, 14.40, "D2", "A2", ("F3", "A3", "C4", "E4"), "focus"),
    (14.40, 16.00, "G2", "D3", ("F3", "A3", "C4", "E4"), "focus"),
    # Scene 4 (16.0s - 21.5s): Identity Votes & Compounding 47% (Em7 -> Fmaj9 -> G13)
    (16.00, 18.75, "E2", "B2", ("G3", "B3", "D4", "F4", "G4"), "upbeat"),
    (18.75, 20.20, "F2", "C3", ("A3", "C4", "E4", "G4"), "upbeat"),
    (20.20, 21.50, "G2", "D3", ("F3", "A3", "B3", "E4"), "upbeat"),
    # Scene 5 (21.5s - 26.0s): Family Capacity, Privacy & Cheers (Dm9 -> Bbmaj7 -> G13)
    (21.50, 23.75, "D2", "A2", ("F3", "A3", "C4", "E4"), "upbeat"),
    (23.75, 25.00, "Bb2", "F2", ("D3", "F3", "A3", "C4"), "upbeat"),
    (25.00, 26.00, "G2", "D3", ("F3", "A3", "B3", "E4"), "upbeat"),
    # Scene 6 (26.0s - 30.0s, Hold & CTA): Warm Home Resolution (Cmaj9(add6), kick dropped)
    (26.00, 30.00, "C2", "G2", ("E3", "G3", "A3", "B3", "D4", "G4"), "hold"),
)

# Bright rosewood marimba arpeggio rings locked to the 112 BPM grid.
# Format: (start_s, end_s, note_ring, step_eighths, velocity_scale)
MARIMBA_ARPEGGIO_RINGS: tuple[
    tuple[float, float, tuple[str, ...], float, float], ...
] = (
    (0.54, 4.30, ("C4", "G4", "B4", "D5", "E5", "D5", "B4", "G4"), 1.0, 0.85),
    (4.54, 9.30, ("A4", "C5", "E5", "G5", "D5", "C5", "B4", "G4"), 1.0, 1.00),
    (9.80, 15.60, ("C4", "G4", "A4", "E5", "F4", "A4", "C5", "D5"), 2.0, 0.72),
    (16.05, 21.30, ("E4", "G4", "B4", "D5", "F4", "A4", "C5", "E5"), 1.0, 1.00),
    (21.55, 25.80, ("F4", "A4", "C5", "D5", "G4", "B4", "D5", "E5"), 1.0, 0.96),
    (26.55, 28.50, ("G4", "B4", "D5", "E5"), 2.0, 0.72),
)

# Tactile UI chimes synchronized to all 6 storyboard scene cues + Scene 2 taps.
# Format: (start_s, duration_s, instrument, note_name, rel_gain, stereo_pan)
STORYBOARD_CHIME_EVENTS: tuple[tuple[float, float, str, str, float, float], ...] = (
    # Cue 1 — 0.0s Scene 1 Reveal: sunrise bloom emerging across 0.0s-0.4s fade-in
    (0.02, 0.90, "chime", "G5", 0.28, -0.14),
    (0.16, 0.95, "chime", "B5", 0.30, 0.14),
    (0.32, 1.05, "chime", "D6", 0.32, 0.04),
    # Cue 2 — 4.5s Scene 2 Transition: crisp Calm Daylight card-flip chime
    (4.50, 0.75, "chime", "E5", 0.30, -0.16),
    (4.61, 0.85, "chime", "A5", 0.34, 0.16),
    # Cue 2b — 5.8s Two-Tap Quick Log: tactile double-tap ([+15 min] & [Kept])
    (5.80, 0.36, "marimba", "E5", 0.36, -0.18),
    (5.96, 0.44, "chime", "A5", 0.35, 0.18),
    # Cue 2c — 7.2s Streak 12d -> 13d Confetti Sparkle: quotes celebrate.js (C5 -> G5)
    (7.20, 0.55, "chime", "C5", 0.35, -0.20),
    (7.31, 0.68, "chime", "G5", 0.38, 0.16),
    (7.43, 0.75, "chime", "B5", 0.32, -0.12),
    (7.55, 0.85, "chime", "E6", 0.30, 0.20),
    # Cue 3 — 9.5s Scene 3 10:00 Courage Timer Chime + 2 subtle focus ticks
    (9.50, 0.80, "chime", "F5", 0.32, -0.12),
    (9.63, 0.95, "chime", "C6", 0.35, 0.12),
    (10.50, 0.18, "tick", "C5", 0.20, -0.06),
    (11.00, 0.18, "tick", "G5", 0.18, 0.06),
    # Cue 4 — 16.0s Scene 4 Outcome Trend Chime (74.0 -> 71.2 -> 68.0 kg, 47%)
    (16.00, 0.70, "chime", "G5", 0.30, -0.18),
    (16.12, 0.78, "chime", "B5", 0.32, 0.00),
    (16.24, 0.92, "chime", "D6", 0.35, 0.18),
    # Cue 5 — 21.5s Scene 5 Family Slot & Cheer Chime
    (21.50, 0.72, "chime", "F5", 0.30, -0.16),
    (21.50, 0.72, "chime", "A5", 0.26, 0.10),
    (21.64, 0.88, "chime", "C6", 0.34, 0.16),
    # Cue 6 — 26.0s Scene 6 Warm Resolve Chord Shimmer (Stride emblem & Score 92/100)
    (26.00, 1.30, "chime", "C5", 0.28, -0.22),
    (26.09, 1.35, "chime", "E5", 0.28, 0.18),
    (26.18, 1.40, "chime", "G5", 0.30, -0.14),
    (26.27, 1.50, "chime", "B5", 0.29, 0.16),
    (26.36, 1.65, "chime", "D6", 0.30, 0.00),
)

StemCacheKey = tuple[str, float, int]
RelSliceCacheKey = tuple[str, str, float, int, int]
CacheKey = StemCacheKey | RelSliceCacheKey


def _get_pitch_stem(
    cache: dict[CacheKey, list[float]],
    instrument: str,
    freq_hz: float,
    rate_hz: int,
) -> list[float]:
    """Synthesize once per (instrument, pitch, rate) via fused 2nd-order resonators."""
    key: StemCacheKey = (instrument, round(freq_hz, 2), rate_hz)
    cached = cache.get(key)
    if cached is not None:
        return cached

    partials, attack_s, max_dur_s = INSTRUMENT_SPECS[instrument]
    num_samples = round(max_dur_s * rate_hz)
    two_pi_over_sr = (2.0 * math.pi) / rate_hz

    osc_params: list[tuple[float, float, float]] = []
    for mult, p_amp, tau_s in partials:
        partial_hz = freq_hz * mult
        if partial_hz >= rate_hz * 0.45:
            continue
        omega = two_pi_over_sr * partial_hz
        radius = math.exp(-1.0 / (tau_s * rate_hz))
        osc_params.append(
            (
                2.0 * radius * math.cos(omega),
                radius * radius,
                p_amp * radius * math.sin(omega),
            )
        )

    buf = [0.0] * num_samples
    if len(osc_params) == 2:
        (a0, b0, y1_0), (a1, b1, y1_1) = osc_params
        y0_0, y0_1 = 0.0, 0.0
        for k in range(num_samples):
            buf[k] = y0_0 + y0_1
            y0_0, y1_0 = y1_0, a0 * y1_0 - b0 * y0_0
            y0_1, y1_1 = y1_1, a1 * y1_1 - b1 * y0_1
    elif len(osc_params) == 3:
        (a0, b0, y1_0), (a1, b1, y1_1), (a2, b2, y1_2) = osc_params
        y0_0, y0_1, y0_2 = 0.0, 0.0, 0.0
        for k in range(num_samples):
            buf[k] = y0_0 + y0_1 + y0_2
            y0_0, y1_0 = y1_0, a0 * y1_0 - b0 * y0_0
            y0_1, y1_1 = y1_1, a1 * y1_1 - b1 * y0_1
            y0_2, y1_2 = y1_2, a2 * y1_2 - b2 * y0_2
    else:
        for a_c, b_c, y1_init in osc_params:
            y0_c, y1_c = 0.0, y1_init
            for k in range(num_samples):
                buf[k] += y0_c
                y0_c, y1_c = y1_c, a_c * y1_c - b_c * y0_c

    atk_window = min(num_samples, max(1, round(6.0 * attack_s * rate_hz)))
    r_atk = math.exp(-1.0 / max(1.0, attack_s * rate_hz))
    atk_state = 1.0
    for k in range(atk_window):
        atk_state *= r_atk
        buf[k] *= 1.0 - atk_state

    cache[key] = buf
    return buf


def _mix_event(
    left: list[float],
    right: list[float],
    cache: dict[CacheKey, list[float]],
    *,
    rate_hz: int,
    max_frames: int,
    start_s: float,
    duration_s: float,
    instrument: str,
    freq_hz: float,
    gain: float,
    pan: float,
) -> None:
    """Slice a cached pitch stem, apply smooth release, and mix into stereo buffers."""
    i0 = max(0, round(start_s * rate_hz))
    req_samples = round(duration_s * rate_hz)
    if i0 >= max_frames or req_samples <= 0:
        return

    stem = _get_pitch_stem(cache, instrument, freq_hz, rate_hz)
    seg_len = min(req_samples, len(stem), max_frames - i0)
    if seg_len <= 0:
        return

    rel_key: RelSliceCacheKey = (
        "__rel__",
        instrument,
        round(freq_hz, 2),
        rate_hz,
        seg_len,
    )
    note_buf = cache.get(rel_key)
    if note_buf is None:
        note_buf = stem[:seg_len]
        rel_len = min(round(0.085 * rate_hz), seg_len // 4)
        if rel_len > 1:
            rel_start = seg_len - rel_len
            inv_rel = 1.0 / rel_len
            for k in range(rel_len):
                note_buf[rel_start + k] *= (rel_len - k) * inv_rel
        cache[rel_key] = note_buf

    clamped_pan = max(-1.0, min(1.0, pan))
    pan_angle = (clamped_pan + 1.0) * (math.pi * 0.25)
    gain_l = gain * math.cos(pan_angle)
    gain_r = gain * math.sin(pan_angle)

    left[i0 : i0 + seg_len] = [
        x + gain_l * y
        for x, y in zip(left[i0 : i0 + seg_len], note_buf, strict=True)
    ]
    right[i0 : i0 + seg_len] = [
        x + gain_r * y
        for x, y in zip(right[i0 : i0 + seg_len], note_buf, strict=True)
    ]


def _mix_raw_stem(
    left: list[float],
    right: list[float],
    stem: list[float],
    *,
    rate_hz: int,
    max_frames: int,
    start_s: float,
    gain: float,
    pan: float,
) -> None:
    """Mix a precomputed single-hit percussion buffer into stereo buffers."""
    i0 = max(0, round(start_s * rate_hz))
    if i0 >= max_frames or gain <= 0.0:
        return
    seg_len = min(len(stem), max_frames - i0)
    if seg_len <= 0:
        return
    seg = stem if seg_len == len(stem) else stem[:seg_len]

    clamped_pan = max(-1.0, min(1.0, pan))
    pan_angle = (clamped_pan + 1.0) * (math.pi * 0.25)
    gain_l = gain * math.cos(pan_angle)
    gain_r = gain * math.sin(pan_angle)

    left[i0 : i0 + seg_len] = [
        x + gain_l * y
        for x, y in zip(left[i0 : i0 + seg_len], seg, strict=True)
    ]
    right[i0 : i0 + seg_len] = [
        x + gain_r * y
        for x, y in zip(right[i0 : i0 + seg_len], seg, strict=True)
    ]


def _build_kick_stem(rate_hz: int) -> list[float]:
    """Precompute a 0.28s soft sine kick sweeping 110 -> 52 Hz with zero-crossing tail."""
    num_samples = round(0.28 * rate_hz)
    inv_sr = 1.0 / rate_hz
    two_pi_over_sr = (2.0 * math.pi) / rate_hz
    buf = [0.0] * num_samples
    phase = 0.0
    for k in range(num_samples):
        t = k * inv_sr
        freq_hz = 52.0 + 58.0 * math.exp(-t / 0.030)
        phase += two_pi_over_sr * freq_hz
        env = (1.0 - math.exp(-t / 0.003)) * math.exp(-t / 0.120)
        body = math.sin(phase) + 0.16 * math.sin(2.0 * phase) * math.exp(-t / 0.050)
        buf[k] = env * body

    tail_len = min(num_samples, max(1, round(0.020 * rate_hz)))
    tail_start = num_samples - tail_len
    pi_over_tail = math.pi / max(1, tail_len)
    for m in range(tail_len):
        buf[tail_start + m] *= 0.5 * (1.0 + math.cos((m + 1) * pi_over_tail))
    return buf


def _apply_rbj_biquad(
    samples: list[float],
    *,
    rate_hz: int,
    cutoff_hz: float,
    highpass: bool,
    q_factor: float = 0.7071,
) -> list[float]:
    """Apply a 2nd-order RBJ Butterworth low-pass or high-pass biquad filter."""
    omega0 = (2.0 * math.pi * cutoff_hz) / rate_hz
    cos_w = math.cos(omega0)
    alpha = math.sin(omega0) / (2.0 * q_factor)
    a0 = 1.0 + alpha
    a1 = (-2.0 * cos_w) / a0
    a2 = (1.0 - alpha) / a0
    if highpass:
        b0 = (1.0 + cos_w) / (2.0 * a0)
        b1 = -(1.0 + cos_w) / a0
    else:
        b0 = (1.0 - cos_w) / (2.0 * a0)
        b1 = (1.0 - cos_w) / a0
    b2 = b0

    out = [0.0] * len(samples)
    x1 = x2 = y1 = y2 = 0.0
    for i, x0 in enumerate(samples):
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out[i] = y0
        x2, x1 = x1, x0
        y2, y1 = y1, y0
    return out


def _build_shaker_stem(rate_hz: int, seed: int, decay_tau_s: float) -> list[float]:
    """Precompute a 0.135s 1.8-6.8 kHz band-passed deterministic Xorshift32 shaker."""
    num_samples = round(0.135 * rate_hz)
    noise = [0.0] * num_samples
    state = seed & 0xFFFFFFFF
    for i in range(num_samples):
        state ^= (state << 13) & 0xFFFFFFFF
        state ^= (state >> 17) & 0xFFFFFFFF
        state ^= (state << 5) & 0xFFFFFFFF
        noise[i] = (state / 2_147_483_648.0) - 1.0

    hp = _apply_rbj_biquad(noise, rate_hz=rate_hz, cutoff_hz=1800.0, highpass=True)
    band = _apply_rbj_biquad(hp, rate_hz=rate_hz, cutoff_hz=6800.0, highpass=False)

    inv_sr = 1.0 / rate_hz
    for i in range(num_samples):
        t = i * inv_sr
        band[i] *= (1.0 - math.exp(-t / 0.0035)) * math.exp(-t / decay_tau_s)

    tail_len = min(num_samples, max(1, round(0.015 * rate_hz)))
    tail_start = num_samples - tail_len
    pi_over_tail = math.pi / max(1, tail_len)
    for m in range(tail_len):
        band[tail_start + m] *= 0.5 * (1.0 + math.cos((m + 1) * pi_over_tail))
    return band


def _upsample_2x_float(src: list[float]) -> list[float]:
    """Upsample 2x piecewise-linearly (11,025 Hz -> 22,050 Hz)."""
    nxt = src[1:]
    nxt.append(src[-1])
    out = [0.0] * (len(src) * 2)
    out[0::2] = src
    out[1::2] = [(a + b) * 0.5 for a, b in zip(src, nxt, strict=True)]
    return out


def _quantize_and_upsample_2x_int16(
    mix_channel: list[float],
    scale: float,
) -> array.array[int]:
    """Quantize 22,050 Hz band-limited mix and upsample 2x to 44,100 Hz int16."""
    quantized = [int(x * scale) for x in mix_channel]
    quantized[0] = 0
    quantized[-1] = 0
    nxt = quantized[1:]
    nxt.append(0)
    full = array.array("h", [0]) * TOTAL_FRAMES
    full[0::2] = array.array("h", quantized)
    full[1::2] = array.array(
        "h",
        [(a + b) >> 1 for a, b in zip(quantized, nxt, strict=True)],
    )
    return full


def synthesize_pcm_frames() -> array.array[int]:
    """Synthesize deterministic 30.0s interleaved 16-bit stereo PCM at -11.5 dBFS."""
    bed_left = [0.0] * BED_FRAMES
    bed_right = [0.0] * BED_FRAMES
    cache: dict[CacheKey, list[float]] = {}

    drive = BUS_SATURATION_DRIVE
    bass_g = 0.50 * drive
    ep_g = 0.34 * drive
    kick_g = 0.40 * drive
    shaker_g = 0.16 * drive
    marimba_g = 0.28 * drive
    chime_scale = 0.62 * drive

    # 1. Plucked bass + syncopated electric-piano harmonic groove (11,025 Hz).
    bar_len = 4.0 * BEAT_SECONDS
    for s0, s1, root_n, fifth_n, chord_notes, feel in CHORD_BARS:
        seg_dur = s1 - s0
        n_voices = len(chord_notes)
        if feel in ("groovy", "upbeat"):
            bar_cursor = s0
            while bar_cursor < s1 - 0.08:
                for off_s, b_note, b_vel, b_dur in (
                    (0.0, root_n, 1.00, 0.80),
                    (1.5 * BEAT_SECONDS, fifth_n, 0.82, 0.52),
                    (2.0 * BEAT_SECONDS, root_n, 0.92, 0.68),
                    (3.5 * BEAT_SECONDS, fifth_n, 0.78, 0.48),
                ):
                    bt = bar_cursor + off_s
                    if bt >= s1 - 0.06:
                        continue
                    _mix_event(
                        bed_left,
                        bed_right,
                        cache,
                        rate_hz=BED_SAMPLE_RATE,
                        max_frames=BED_FRAMES,
                        start_s=bt,
                        duration_s=min(b_dur, s1 - bt + 0.08),
                        instrument="bass",
                        freq_hz=NOTE_HZ[b_note],
                        gain=bass_g * b_vel,
                        pan=0.0,
                    )
                for off_s, ep_vel, ep_dur in (
                    (0.0, 0.96, 1.45),
                    (1.5 * BEAT_SECONDS, 0.82, 1.25),
                    (3.0 * BEAT_SECONDS, 0.78, 1.05),
                ):
                    et = bar_cursor + off_s
                    if et >= s1 - 0.08:
                        continue
                    for v_idx, note_name in enumerate(chord_notes):
                        strum = v_idx * 0.016
                        v_pan = -0.28 + (0.56 * v_idx / max(1, n_voices - 1))
                        _mix_event(
                            bed_left,
                            bed_right,
                            cache,
                            rate_hz=BED_SAMPLE_RATE,
                            max_frames=BED_FRAMES,
                            start_s=et + strum,
                            duration_s=max(
                                0.20, min(ep_dur, s1 - et + 0.12) - strum
                            ),
                            instrument="ep",
                            freq_hz=NOTE_HZ[note_name],
                            gain=ep_g * ep_vel,
                            pan=v_pan,
                        )
                bar_cursor += bar_len
        elif feel == "focus":
            _mix_event(
                bed_left,
                bed_right,
                cache,
                rate_hz=BED_SAMPLE_RATE,
                max_frames=BED_FRAMES,
                start_s=s0,
                duration_s=min(2.2, seg_dur),
                instrument="bass",
                freq_hz=NOTE_HZ[root_n],
                gain=bass_g * 0.92,
                pan=0.0,
            )
            if seg_dur > 1.9:
                _mix_event(
                    bed_left,
                    bed_right,
                    cache,
                    rate_hz=BED_SAMPLE_RATE,
                    max_frames=BED_FRAMES,
                    start_s=s0 + 2.0 * BEAT_SECONDS,
                    duration_s=max(0.45, seg_dur - 2.0 * BEAT_SECONDS),
                    instrument="bass",
                    freq_hz=NOTE_HZ[fifth_n],
                    gain=bass_g * 0.78,
                    pan=0.0,
                )
            for v_idx, note_name in enumerate(chord_notes):
                strum = v_idx * 0.024
                v_pan = -0.28 + (0.56 * v_idx / max(1, n_voices - 1))
                _mix_event(
                    bed_left,
                    bed_right,
                    cache,
                    rate_hz=BED_SAMPLE_RATE,
                    max_frames=BED_FRAMES,
                    start_s=s0 + strum,
                    duration_s=max(0.25, seg_dur - strum + 0.15),
                    instrument="ep",
                    freq_hz=NOTE_HZ[note_name],
                    gain=ep_g * 0.92,
                    pan=v_pan,
                )
        else:
            _mix_event(
                bed_left,
                bed_right,
                cache,
                rate_hz=BED_SAMPLE_RATE,
                max_frames=BED_FRAMES,
                start_s=s0,
                duration_s=seg_dur,
                instrument="bass",
                freq_hz=NOTE_HZ[root_n],
                gain=bass_g * 1.05,
                pan=0.0,
            )
            for v_idx, note_name in enumerate(chord_notes):
                strum = v_idx * 0.028
                v_pan = -0.28 + (0.56 * v_idx / max(1, n_voices - 1))
                _mix_event(
                    bed_left,
                    bed_right,
                    cache,
                    rate_hz=BED_SAMPLE_RATE,
                    max_frames=BED_FRAMES,
                    start_s=s0 + strum,
                    duration_s=max(0.25, seg_dur - strum),
                    instrument="ep",
                    freq_hz=NOTE_HZ[note_name],
                    gain=ep_g * 1.05,
                    pan=v_pan,
                )

    left = _upsample_2x_float(bed_left)
    right = _upsample_2x_float(bed_right)

    # 2. Precomputed 112 BPM kick (beats 1 & 3, dipped 9.5-16.0s, dropped 26.0-30.0s)
    #    and 1.8-6.8 kHz RBJ biquad-filtered Xorshift32 8th-note shaker (22,050 Hz).
    kick_stem = _build_kick_stem(MIX_SAMPLE_RATE)
    shaker_acc = _build_shaker_stem(MIX_SAMPLE_RATE, 0x53545244, 0.032)
    shaker_gho = _build_shaker_stem(MIX_SAMPLE_RATE, 0x43414C4D, 0.022)

    beat_idx = 0
    while True:
        kt = beat_idx * BEAT_SECONDS
        if kt >= 25.98:
            break
        if beat_idx % 2 == 0:
            if kt < 4.5:
                k_scale = 0.85
            elif 9.5 <= kt < 16.0:
                k_scale = 0.38
            else:
                k_scale = 1.00
            _mix_raw_stem(
                left,
                right,
                kick_stem,
                rate_hz=MIX_SAMPLE_RATE,
                max_frames=MIX_FRAMES,
                start_s=kt,
                gain=kick_g * k_scale,
                pan=0.0,
            )
        beat_idx += 1

    eighth_idx = 0
    while True:
        st = eighth_idx * EIGHTH_SECONDS
        if st >= 25.98:
            break
        if st < 4.5:
            s_scale = 0.80
        elif 9.5 <= st < 16.0:
            s_scale = 0.48
        else:
            s_scale = 1.00
        if eighth_idx % 2 == 1:
            _mix_raw_stem(
                left,
                right,
                shaker_acc,
                rate_hz=MIX_SAMPLE_RATE,
                max_frames=MIX_FRAMES,
                start_s=st,
                gain=shaker_g * s_scale,
                pan=0.14,
            )
        else:
            _mix_raw_stem(
                left,
                right,
                shaker_gho,
                rate_hz=MIX_SAMPLE_RATE,
                max_frames=MIX_FRAMES,
                start_s=st,
                gain=shaker_g * 0.60 * s_scale,
                pan=-0.12,
            )
        eighth_idx += 1

    # 3. Rosewood marimba arpeggios locked to the 112 BPM eighth/quarter grid.
    for r_start, r_end, ring_notes, step_eighths, ring_vel in MARIMBA_ARPEGGIO_RINGS:
        step_s = step_eighths * EIGHTH_SECONDS
        mt = r_start
        m_idx = 0
        while mt < r_end:
            note_name = ring_notes[m_idx % len(ring_notes)]
            m_pan = -0.18 if (m_idx % 2 == 0) else 0.18
            m_vel = ring_vel * (1.0 if (m_idx % 2 == 0) else 0.86)
            _mix_event(
                left,
                right,
                cache,
                rate_hz=MIX_SAMPLE_RATE,
                max_frames=MIX_FRAMES,
                start_s=mt,
                duration_s=0.58,
                instrument="marimba",
                freq_hz=NOTE_HZ[note_name],
                gain=marimba_g * m_vel,
                pan=m_pan,
            )
            mt += step_s
            m_idx += 1

    # 4. Tactile UI chimes for all 6 storyboard cues (<= 3.96 kHz, 22,050 Hz).
    for start_s, dur_s, inst, note_name, rel_gain, pan in STORYBOARD_CHIME_EVENTS:
        _mix_event(
            left,
            right,
            cache,
            rate_hz=MIX_SAMPLE_RATE,
            max_frames=MIX_FRAMES,
            start_s=start_s,
            duration_s=dur_s,
            instrument=inst,
            freq_hz=NOTE_HZ[note_name],
            gain=rel_gain * chime_scale,
            pan=pan,
        )

    # 5. Soft-knee master bus saturation (C-speed math.tanh) for balanced crest factor.
    left = list(map(math.tanh, left))
    right = list(map(math.tanh, right))

    # 6. Raised-cosine master fade-in (0.0s - 0.4s) and fade-out (28.8s - 30.0s).
    fade_in_frames = round(FADE_IN_SECONDS * MIX_SAMPLE_RATE)
    pi_over_in = math.pi / max(1, fade_in_frames)
    for i in range(fade_in_frames):
        env = 0.5 * (1.0 - math.cos(i * pi_over_in))
        left[i] *= env
        right[i] *= env

    fade_out_start = round(FADE_OUT_START_SECONDS * MIX_SAMPLE_RATE)
    fade_out_frames = MIX_FRAMES - fade_out_start
    pi_over_out = math.pi / max(1, fade_out_frames)
    for k in range(fade_out_frames):
        idx = fade_out_start + k
        env = 0.5 * (1.0 + math.cos((k + 1) * pi_over_out))
        left[idx] *= env
        right[idx] *= env

    # 7. C-speed peak scan, -11.5 dBFS normalization (~8716/32767), 44.1 kHz output.
    peak_raw = max(max(left), -min(left), max(right), -min(right), 1e-9)
    target_peak_int16 = round(INT16_FULL_SCALE * (10.0 ** (TARGET_PEAK_DBFS / 20.0)))
    scale = (target_peak_int16 + 0.49) / peak_raw

    left_pcm = _quantize_and_upsample_2x_int16(left, scale)
    right_pcm = _quantize_and_upsample_2x_int16(right, scale)

    stereo_pcm = array.array("h", [0]) * (TOTAL_FRAMES * NUM_CHANNELS)
    stereo_pcm[0::2] = left_pcm
    stereo_pcm[1::2] = right_pcm
    if struct.pack("<h", 1) != array.array("h", [1]).tobytes():
        stereo_pcm.byteswap()
    return stereo_pcm


def synthesize_soundtrack(output_path: str | Path = DEFAULT_OUTPUT_PATH) -> Path:
    """Render and write the 30.0s Calm Daylight WAV soundtrack to output_path."""
    if not str(output_path).strip():
        raise ValueError("Output WAV path must not be empty.")
    expanded = Path(output_path).expanduser()
    if expanded.exists() and expanded.is_dir():
        raise ValueError(f"Output path is a directory: {expanded}")
    resolved_output = expanded.resolve()
    if resolved_output.exists() and resolved_output.is_dir():
        raise ValueError(f"Output path is a directory: {resolved_output}")
    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    stereo_pcm = synthesize_pcm_frames()

    with wave.open(str(resolved_output), "wb") as wav_file:
        wav_file.setnchannels(NUM_CHANNELS)
        wav_file.setsampwidth(SAMPLE_WIDTH_BYTES)
        wav_file.setframerate(SAMPLE_RATE)
        wav_file.writeframes(stereo_pcm.tobytes())

    return resolved_output


def parse_args(argv: list[str] | None = None) -> Path:
    """Parse CLI args supporting --output <path> and optional positional <path>."""
    parser = argparse.ArgumentParser(
        description="Synthesize Stride's 30.0s Calm Daylight WAV soundtrack."
    )
    parser.add_argument(
        "positional_output",
        nargs="?",
        default=None,
        help="Optional positional output WAV file path.",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="output",
        default=None,
        help="Destination WAV path (overrides positional path if both are passed).",
    )
    ns = parser.parse_args(argv)
    chosen = ns.output if ns.output is not None else ns.positional_output
    if chosen is not None and not str(chosen).strip():
        parser.error("Output WAV path must not be empty.")
    out_path = Path(chosen) if chosen is not None else DEFAULT_OUTPUT_PATH
    expanded = out_path.expanduser()
    if expanded.exists() and expanded.is_dir():
        parser.error(f"Output WAV path points to a directory: {out_path}")
    return out_path


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for deterministic WAV soundtrack generation."""
    out_path = parse_args(argv)
    synthesize_soundtrack(out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
