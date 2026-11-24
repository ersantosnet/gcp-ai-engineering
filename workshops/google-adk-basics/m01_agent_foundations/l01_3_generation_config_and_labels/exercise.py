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
"""Learner exercise for Lesson l01_3: Generation Config, Thinking, Safety, and Labels."""

from __future__ import annotations

from google.genai import types


def build_analyst_generation_config(
    temperature: float,
    max_output_tokens: int,
    thinking_budget: int,
    labels: dict[str, str],
) -> types.GenerateContentConfig:
    """Validate sampling parameters and GCP billing labels, then build GenerateContentConfig.

    TODO:
      1. Validate `0.0 <= temperature <= 2.0`; raise `ValueError` otherwise.
      2. Validate `max_output_tokens >= 16` and `thinking_budget >= 0`; raise `ValueError` otherwise.
      3. Validate every key in `labels` matches `^[a-z][a-z0-9_-]{0,62}$` (lowercase GCP label rules);
         raise `ValueError` otherwise.
      4. Return `types.GenerateContentConfig(...)` including `thinking_config=types.ThinkingConfig(
         thinking_budget=thinking_budget)` and `labels=dict(labels)`.
    """
    raise NotImplementedError("TODO: implement build_analyst_generation_config() in l01_3/exercise.py")


def run_checks() -> None:
    cfg = build_analyst_generation_config(
        temperature=0.1,
        max_output_tokens=256,
        thinking_budget=0,
        labels={"workshop": "google-adk", "lesson": "l01_3"},
    )
    assert cfg.temperature == 0.1
    assert cfg.max_output_tokens == 256
    assert cfg.labels == {"workshop": "google-adk", "lesson": "l01_3"}
    print("[OK] Lesson l01_3 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
