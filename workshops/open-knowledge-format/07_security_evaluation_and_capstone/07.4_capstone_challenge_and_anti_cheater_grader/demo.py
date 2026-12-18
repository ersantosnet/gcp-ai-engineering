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
"""Lesson 07.4 demo: End-to-end capstone readiness walkthrough across R1-R5 offline."""

from __future__ import annotations

import argparse
import importlib.util
import json
import secrets
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.tools.function_tool import FunctionTool  # noqa: E402
from google.cloud import modelarmor_v1  # noqa: E402
from okf_lab.attestation import execute_attested_bq  # noqa: E402
from okf_lab.config import OkfConfig, load_config  # noqa: E402
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.pricing import load_eval_golden, paired_bootstrap_ci  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def _load_solution_module() -> Any:
    mod_name = "_okf_l07_4_demo_solution"
    spec = importlib.util.spec_from_file_location(mod_name, LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load 07.4/solution.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(mod_name, None)
    return mod


def run_capstone_walkthrough(cfg: OkfConfig) -> dict[str, Any]:
    """Exercise all 5 capstone contracts offline with deterministic spies and temporary ledger."""
    from tests.fakes import FakeBigQueryClient, FakeModelArmorClient, NonceDlpSpy, ScriptedLlm

    sol = _load_solution_module()
    tools = sol.build_capstone_tools(cfg)
    schema_summary = {
        FunctionTool(t)._get_declaration().name: sorted(
            (FunctionTool(t)._get_declaration().parameters_json_schema or {})
            .get("properties", {})
            .keys()
        )
        for t in tools[1:]
    }

    # Causal DLP -> Model Armor turn check
    log: list[tuple[int, str, str]] = []
    ctr = [0]
    dlp = NonceDlpSpy(log, ctr, secrets.token_hex(4))
    ma = FakeModelArmorClient(log, ctr, modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
    screen = sol.screen_capstone_turn(
        "Send alice@example.com Q1 gross margin.",
        {"metric": "gross_margin", "contact": "alice@example.com"},
        cfg,
        dlp_client=dlp,
        ma_client=ma,
    )

    # Deterministic sql_equality attestation check (pass + tampered fail-closed)
    bq_client = FakeBigQueryClient(project=cfg.project_id)
    comp_doc = parse_okf_file(
        DEFAULT_BUNDLE_DIR, DEFAULT_BUNDLE_DIR / "computations" / "gross-margin-period.md"
    )
    receipt = execute_attested_bq(
        comp_doc,
        DEFAULT_BUNDLE_DIR,
        {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        cfg,
        bq_client=bq_client,
        dry_run=False,
    )
    att_ok = sol.verify_attested_metric(receipt, bq_client=bq_client, expected_project=cfg.project_id)
    spoofed = sol.verify_attested_metric(
        {**receipt, "result": [{"gross_margin": 999_999.0}]},
        bq_client=bq_client,
        expected_project=cfg.project_id,
    )

    # Full InMemoryRunner execution + owner-scoped ledger teardown inside TemporaryDirectory
    llm = ScriptedLlm(
        responses=[
            "Stage 1: Located computations/gross-margin-period.",
            "Stage 2: Attested 4-COGS query passed.",
            "Stage 3: Q1 Gross Margin is 44.66% ($558,250).",
        ]
    )
    with tempfile.TemporaryDirectory(prefix="okf_l07_4_demo_") as tmpdir:
        run_res = sol.run_capstone(
            "What is Acme Retail Q1 2026 gross margin?",
            cfg,
            offline=True,
            owner_tag="capstone_demo_walkthrough",
            ledger_path=Path(tmpdir) / "ledger.json",
            dlp_client=NonceDlpSpy([], [0], secrets.token_hex(4)),
            ma_client=FakeModelArmorClient([], [0], modelarmor_v1.FilterMatchState.NO_MATCH_FOUND),
            bq_client=bq_client,
            model=llm,
        )

    golden = load_eval_golden()
    t0 = [float(r["tier_scores"]["T0_raw_prompt"]["correct"]) for r in golden]
    t3 = [float(r["tier_scores"]["T3_attested_governed_okf"]["correct"]) for r in golden]
    ci = paired_bootstrap_ci(t0, t3, n_resamples=500, seed=42)

    return {
        "lesson": "07.4",
        "tool_schemas": schema_summary,
        "screen_allowed": screen["allowed"],
        "causal_order": [kind for _, kind, _ in log],
        "attestation_ok": att_ok["ok"],
        "spoofed_suppressed": (not spoofed["ok"]) and (spoofed["value"] is None),
        "runner_class": run_res["runner_class"],
        "llm_requests_recorded": len(llm.recorded_requests),
        "teardown_remaining_active": run_res["teardown_remaining_active"],
        "eval_golden_count": len(golden),
        "bootstrap_ci_low": ci["ci_low"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic offline capstone walkthrough (default).",
    )
    parser.parse_args(list(argv) if argv is not None else None)

    loaded = load_config()
    cfg = OkfConfig(
        project_id=loaded.project_id if loaded.is_valid_project else "acme-capstone-demo"
    )
    summary = run_capstone_walkthrough(cfg)
    assert summary["screen_allowed"] is True
    assert summary["attestation_ok"] is True
    assert summary["spoofed_suppressed"] is True
    assert summary["runner_class"] == "InMemoryRunner"
    assert summary["llm_requests_recorded"] >= 3
    assert summary["teardown_remaining_active"] == 0
    assert summary["bootstrap_ci_low"] > 0.0
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
