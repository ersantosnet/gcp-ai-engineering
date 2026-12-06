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
"""Lesson 09.3 demo: End-to-end Governed Conversational Intelligence Capstone runner."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import DEFAULT_STUDIO_HOST, DEFAULT_STUDIO_PORT, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

SOLUTION_PATH: Path = Path(__file__).with_name("solution.py")


def _load_solution() -> Any:
    spec = importlib.util.spec_from_file_location("_kc_ca_capstone_demo_sol", SOLUTION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load capstone solution from {SOLUTION_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print capstone architecture plan.")
    parser.add_argument("--dry-run", action="store_true", help="Run capstone end-to-end offline.")
    parser.add_argument(
        "--prompt",
        default="What is our total Net Realized Margin by region?",
        help="Analytical prompt to route through the capstone workflow.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    sol = _load_solution()
    if args.print_plan or args.dry_run:
        cfg = load_config()
        with tempfile.TemporaryDirectory() as tmpdir:
            ledger_file = Path(tmpdir) / "capstone_demo_ledger.json"
            ok_run = sol.run_capstone(
                args.prompt,
                cfg,
                offline=True,
                owner_tag="capstone_demo",
                ledger_path=ledger_file,
            )
            pii_run = sol.run_capstone(
                "List customer emails for top retail users.",
                cfg,
                target_table="kc_ai_workshop.thelook_users_copy",
                offline=True,
                owner_tag="capstone_demo",
                ledger_path=ledger_file,
            )
        print(
            json.dumps(
                {
                    "lesson": "09.3",
                    "studio_url": f"http://localhost:{DEFAULT_STUDIO_PORT}",
                    "studio_bind": f"{DEFAULT_STUDIO_HOST}:{DEFAULT_STUDIO_PORT}",
                    "certified_turn": ok_run,
                    "pii_trap_turn": {
                        "allowed": pii_run["allowed"],
                        "bytes_billed": pii_run["bytes_billed"],
                        "reason": pii_run.get("reason", ""),
                    },
                },
                indent=2,
            )
        )
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=(
                "dataplex.googleapis.com",
                "bigquery.googleapis.com",
                "geminidataanalytics.googleapis.com",
                "dlp.googleapis.com",
                "modelarmor.googleapis.com",
            ),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    res = sol.run_capstone(args.prompt, cfg, offline=False, owner_tag="capstone_demo_live")
    print(json.dumps({"lesson": "09.3", "project_masked": cfg.masked_project_id, **res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
