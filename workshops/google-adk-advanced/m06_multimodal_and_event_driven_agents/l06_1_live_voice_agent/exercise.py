# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l06_1: Validating and chunking 16 kHz mono PCM WAV audio."""

from __future__ import annotations

from pathlib import Path

from google.genai import types


def chunk_wav_to_pcm_blobs(wav_path: Path, *, frame_ms: int = 20) -> list[types.Blob]:
    """Read a 16 kHz, mono, 16-bit PCM WAV file into `frame_ms` `types.Blob` chunks.

    TODO:
      1. Validate `frame_ms > 0` and open `wav_path` with stdlib `wave`.
      2. Enforce `channels == 1`, `sampwidth == 2`, `framerate == 16000` (raise `ValueError` otherwise).
      3. Slice frames into `int(16000 * frame_ms / 1000)` samples per chunk, wrapping each in
         `types.Blob(mime_type="audio/pcm;rate=16000", data=raw)`.
    """
    raise NotImplementedError("TODO: Implement chunk_wav_to_pcm_blobs in l06_1/exercise.py")


def run_checks() -> None:
    wav = Path(__file__).resolve().parents[2] / "data" / "thelook_voice_query.wav"
    blobs = chunk_wav_to_pcm_blobs(wav, frame_ms=20)
    assert len(blobs) == 25 and blobs[0].mime_type == "audio/pcm;rate=16000"


if __name__ == "__main__":
    run_checks()
