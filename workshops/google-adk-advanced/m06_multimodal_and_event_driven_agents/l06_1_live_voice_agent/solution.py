# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l06_1: Validating and chunking 16 kHz mono PCM WAV audio."""

from __future__ import annotations

import argparse
import sys
import wave
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import activate_offline_mode, is_offline_mode
from google.genai import types


def chunk_wav_to_pcm_blobs(wav_path: Path, *, frame_ms: int = 20) -> list[types.Blob]:
    """Validate 16 kHz mono 16-bit PCM WAV headers and slice into `types.Blob` frames."""
    if frame_ms <= 0:
        raise ValueError(f"frame_ms must be > 0, got {frame_ms}.")
    with wave.open(str(wav_path), "rb") as wf:
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != 16000:
            raise ValueError("Expected 16000 Hz mono 16-bit PCM WAV input.")
        samples_per_chunk = max(1, int(16000 * frame_ms / 1000))
        blobs: list[types.Blob] = []
        while True:
            raw = wf.readframes(samples_per_chunk)
            if not raw:
                break
            blobs.append(types.Blob(mime_type="audio/pcm;rate=16000", data=raw))
    return blobs


def run_checks(offline: bool = True) -> None:
    wav = Path(__file__).resolve().parents[2] / "data" / "thelook_voice_query.wav"
    blobs = chunk_wav_to_pcm_blobs(wav, frame_ms=20)
    assert len(blobs) == 25
    assert blobs[0].mime_type == "audio/pcm;rate=16000"
    assert len(blobs[0].data or b"") == 640
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l06_1 solution checks passed: {len(blobs)} chunks of 640 B PCM from {wav.name}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
