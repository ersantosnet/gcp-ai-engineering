#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Reference solution for Lesson l01_3: Generation Config, Thinking, Safety, and Labels."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
GCP_LABEL_KEY_RE = re.compile(r"^[a-z][a-z0-9_-]{0,62}$")
GCP_LABEL_VAL_RE = re.compile(r"^[a-z0-9_-]{0,63}$")


def build_analyst_generation_config(
    temperature: float,
    max_output_tokens: int,
    thinking_budget: int,
    labels: dict[str, str],
) -> types.GenerateContentConfig:
    """Validate sampling parameters and GCP billing labels, then build GenerateContentConfig."""
    if not 0.0 <= temperature <= 2.0:
        raise ValueError(f"temperature must be between 0.0 and 2.0, got {temperature}.")
    if max_output_tokens < 16:
        raise ValueError(f"max_output_tokens must be >= 16, got {max_output_tokens}.")
    if thinking_budget < 0:
        raise ValueError(f"thinking_budget must be >= 0, got {thinking_budget}.")
    for key, val in labels.items():
        if not GCP_LABEL_KEY_RE.match(key):
            raise ValueError(f"Invalid GCP label key {key!r}: expected lowercase pattern {GCP_LABEL_KEY_RE.pattern}.")
        if not GCP_LABEL_VAL_RE.match(val):
            raise ValueError(f"Invalid GCP label value {val!r} for key {key!r}.")

    return types.GenerateContentConfig(
        temperature=temperature,
        top_p=0.9,
        max_output_tokens=max_output_tokens,
        thinking_config=types.ThinkingConfig(thinking_budget=thinking_budget),
        safety_settings=[
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            ),
        ],
        labels=dict(labels),
    )


async def _run_offline_smoke(gen_cfg: types.GenerateContentConfig) -> str:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        agent = LlmAgent(
            name="thelook_analyst",
            model="gemini-3.8-flash",
            instruction="Give concise, deterministic TheLook executive answers.",
            generate_content_config=gen_cfg,
        )
        patch_agent_models(agent, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=agent, app_name="l01_3_solution")
        await runner.session_service.create_session(
            app_name="l01_3_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text="Why do low temperature and billing labels matter?")],
        )
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=4),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return final_text


def run_checks() -> None:
    cfg = build_analyst_generation_config(
        temperature=0.1,
        max_output_tokens=256,
        thinking_budget=0,
        labels={"workshop": "google-adk", "module": "m01", "lesson": "l01_3"},
    )
    assert cfg.temperature == 0.1
    assert cfg.max_output_tokens == 256
    assert cfg.thinking_config is not None and cfg.thinking_config.thinking_budget == 0
    assert cfg.labels == {"workshop": "google-adk", "module": "m01", "lesson": "l01_3"}

    try:
        build_analyst_generation_config(0.1, 256, 0, {"CostCenter": "retail"})
        raise AssertionError("Expected ValueError for uppercase GCP label key.")
    except ValueError:
        pass

    try:
        build_analyst_generation_config(3.0, 256, 0, {"workshop": "google-adk"})
        raise AssertionError("Expected ValueError for temperature > 2.0.")
    except ValueError:
        pass

    reply = asyncio.run(_run_offline_smoke(cfg))
    assert "temperature=0.1" in reply and "billing labels" in reply
    print("[offline] [OK] Lesson l01_3 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l01_3 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
