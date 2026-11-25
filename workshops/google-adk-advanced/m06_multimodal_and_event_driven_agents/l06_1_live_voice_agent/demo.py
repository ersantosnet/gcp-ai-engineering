# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l06_1: Bidirectional Live API voice streaming from prerecorded WAV."""

from __future__ import annotations

import sys
import tempfile
import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents.live_request_queue import LiveRequestQueue
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import LIVE_MODEL_ID, root_agent
else:
    from agent import LIVE_MODEL_ID, root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
VOICE_WAV_PATH = WORKSHOP_DIR / "data" / "thelook_voice_query.wav"
OWNER_TAG = "l06_1_live_voice"
PROMPTS = (
    "Give me the spoken KPI update for Outerwear & Coats from our prerecorded voice query.",
)


def read_validated_pcm_chunks(wav_path: Path, *, frame_ms: int = 20) -> list[types.Blob]:
    """Read real 16 kHz mono 16-bit PCM frames from `wav_path` into ADK audio/pcm Blobs."""
    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        if channels != 1 or sampwidth != 2 or framerate != 16000:
            raise ValueError(
                f"Live API requires 16000 Hz mono 16-bit PCM WAV; got {framerate} Hz, {channels} ch, {sampwidth * 8}-bit."
            )
        frames_per_chunk = int(framerate * frame_ms / 1000)
        blobs: list[types.Blob] = []
        while True:
            raw = wf.readframes(frames_per_chunk)
            if not raw:
                break
            blobs.append(types.Blob(mime_type="audio/pcm;rate=16000", data=raw))
    if not blobs or all(all(b == 0 for b in blob.data or b"") for blob in blobs):
        raise ValueError("WAV fixture must contain non-silent PCM audio frames.")
    return blobs


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return a clean copy of the Live Voice agent."""
    return root_agent.model_copy(deep=True)


async def run_live_voice_session(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Stream prerecorded WAV chunks through LiveRequestQueue into runner.run_live()."""
    blobs = read_validated_pcm_chunks(VOICE_WAV_PATH, frame_ms=20)
    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}Loaded {len(blobs)} real 20ms PCM chunks ({sum(len(b.data or b'') for b in blobs)} bytes) from {VOICE_WAV_PATH.name}.")

    live_config = RunConfig(
        streaming_mode=StreamingMode.BIDI,
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
            )
        ),
        response_modalities=["TEXT"] if offline else ["AUDIO"],
        max_llm_calls=run_config.max_llm_calls,
    )
    runner = InMemoryRunner(agent=target, app_name="l06_1_live_voice_agent")
    user_id, session_id = "voice_ops_01", "live_session_01"
    await runner.session_service.create_session(app_name="l06_1_live_voice_agent", user_id=user_id, session_id=session_id)

    queue = LiveRequestQueue()
    queue.send_activity_start()
    for blob in blobs:
        queue.send_realtime(blob)
    queue.send_content(types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])]))
    queue.send_activity_end()
    queue.close()

    events: list[Any] = []
    async for ev in runner.run_live(
        user_id=user_id,
        session_id=session_id,
        live_request_queue=queue,
        run_config=live_config,
    ):
        events.append(ev)
        if getattr(ev, "turn_complete", False):
            break

    return {
        "events": events,
        "state": {
            "wav_chunks_streamed": len(blobs),
            "live_model": LIVE_MODEL_ID,
            "live_region": cfg.region,
        },
        "extra": {"wav_chunks_streamed": len(blobs)},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Validate Live API rejects invalid sample rate/stereo audio and enforces regional endpoint for gemini-3.8-live."""
    prefix = "[offline] " if offline else "[live] "
    resolved_loc = cfg.model_location("gemini-3.8-live")
    assert resolved_loc != "global", f"gemini-3.8-live must route regionally, got {resolved_loc!r}"
    with tempfile.TemporaryDirectory(prefix="adk_l06_1_wav_") as tmp_dir:
        bad_wav = Path(tmp_dir) / "bad_header.wav"
        with wave.open(str(bad_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(44100)
            wf.writeframes(b"\x01\x02" * 40)
        try:
            read_validated_pcm_chunks(bad_wav)
        except ValueError as exc:
            err_msg = str(exc)
        else:
            raise AssertionError("Expected ValueError for 44.1 kHz stereo WAV.")
    return (
        f"{prefix}Break-It PASS: rejected 44.1 kHz stereo WAV ({err_msg}); "
        f"verified gemini-3.8-live resolves to regional endpoint '{resolved_loc}' (never 'global')."
    )


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l06_1_live_voice_agent",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        runner_fn=run_live_voice_session,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
