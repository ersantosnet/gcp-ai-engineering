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
"""Lesson 10.4 Capstone Demo [LIVE-CORE]: Governed Borderless Lakehouse Platform overview."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import compare_medallion_patterns  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent


def _load_sibling_solution() -> Any:
    mod_name = "_lakehouse_capstone_10_4_solution_preview"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 10.4 solution.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute the governed capstone platform live against `us-central1` + `global` Gemini."""
    sol = _load_sibling_solution()
    result = sol.run_capstone(
        cfg,
        "Summarize completed Gold Iceberg revenue by region for analyst.demo@acme.example.com",
    )
    print(
        json.dumps(
            {
                "project": cfg.masked_project,
                "allowed": result.allowed,
                "stage": result.stage,
                "remaining_active": result.remaining_active,
                "studio_url": result.studio_url,
                "events_count": len(result.agent_events),
                "medallion_patterns": [r["pattern"] for r in compare_medallion_patterns(bronze_tb=10.0)],
            },
            indent=2,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        ("R1 — ADK 2.15 Graph Workflow", "Compile START -> InputGate -> EvidenceTools -> LlmAgent -> OutputGate"),
        ("R2 — 4-Part P.C.N.T Guarded SQL", "Enforce sql_guard(readonly=True), cross-location ban, >= 50 MiB cap, & Medallion TCO"),
        ("R3 — Knowledge Catalog FQN Guard", "Block INFORMATION_SCHEMA & traversal fail-closed before get_entry()"),
        ("R4 — DLP Before Model Armor", "Screen prompts & non-dict Pydantic outputs via DLP v2 -> Regional Model Armor + @functools.wraps"),
        ("R5 — InMemoryRunner & Teardown", "Run live/offline Workflow, emit agent_events, link Studio :8092, teardown remaining_active == 0"),
    )
    return run_lesson_cli(
        lesson_id="10.4",
        title="Capstone: Governed Borderless Lakehouse Platform",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
