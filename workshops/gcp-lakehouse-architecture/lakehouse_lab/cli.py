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
"""Shared lesson CLI entrypoint (`--print-plan`, `--dry-run`, `--sql-dry-run`, and live run)."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal

from lakehouse_lab.config import PUBLIC_LAKEHOUSE_LOCATION, LakehouseConfig
from lakehouse_lab.preflight import LakehousePreflightError, verify_gcp_preflight
from lakehouse_lab.sql_guard import validate_sql_guardrails
from lakehouse_lab.sql_runner import dry_run_query, render_sql_template

ExecTag = Literal["LIVE-CORE", "LIVE-OPT-IN", "LIVE-EXTERNAL"]


def _build_parser(lesson_id: str, title: str, exec_tag: ExecTag) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=f"lesson_{lesson_id}",
        description=f"[{exec_tag}] {lesson_id}: {title}",
    )
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Render the offline execution plan and static guardrail checks without GCP calls.",
    )
    parser.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run a free live BigQuery SQL dry-run estimate when a companion SQL file exists.",
    )
    return parser


def run_lesson_cli(
    *,
    lesson_id: str,
    title: str,
    exec_tag: ExecTag,
    steps: Sequence[tuple[str, str]],
    argv: Sequence[str] | None = None,
    prerequisite_note: str = "",
    live_runner: Callable[[LakehouseConfig], int] | None = None,
    sql_path: Path | None = None,
) -> int:
    """Standard CLI runner shared across all 40 workshop lesson scripts."""
    args = _build_parser(lesson_id, title, exec_tag).parse_args(argv)
    cfg = LakehouseConfig.from_env()

    if args.print_plan:
        print(f"=== [{exec_tag}] Lesson {lesson_id}: {title} ===")
        print(
            f"Project: {cfg.masked_project} | Writable: {cfg.bq_location} | "
            f"Public Read-Only: {PUBLIC_LAKEHOUSE_LOCATION} | "
            f"Cap: {cfg.max_bytes_billed:,} bytes"
        )
        print(f"Iceberg REST Endpoint: {cfg.regional_rest_endpoint}")
        for idx, (step_name, detail) in enumerate(steps, start=1):
            print(f"  {idx}. {step_name}: {detail}")
        if sql_path is not None and Path(sql_path).is_file():
            raw_sql = Path(sql_path).read_text(encoding="utf-8")
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, readonly=False, allow_ddl=True)
            status = "PASS" if guard.ok else f"FAIL ({len(guard.violations)} findings)"
            print(f"SQL Guardrail Check ({Path(sql_path).name}): {status}")
            if not guard.ok:
                for v in guard.violations:
                    print(f"  - [{v.code}] {v.message}")
                return 1
        if prerequisite_note:
            print(f"Prerequisites: {prerequisite_note}")
        return 0

    if args.sql_dry_run:
        if sql_path is None or not Path(sql_path).is_file():
            print(f"[{exec_tag}] Lesson {lesson_id}: no companion SQL file for --sql-dry-run.")
            return 0
        try:
            live_cfg = verify_gcp_preflight(check_live_apis=False)
        except LakehousePreflightError as exc:
            print(f"[PREFLIGHT ERROR] {exc}")
            if exc.hint:
                print(exc.hint)
            return exc.exit_code
        sql_text = Path(sql_path).read_text(encoding="utf-8")
        est = dry_run_query(sql_text, live_cfg)
        print(
            f"[SQL DRY-RUN] {Path(sql_path).name} | location={est.location} | "
            f"processed={est.total_bytes_processed:,}B | billed={est.billed_bytes:,}B | "
            f"est=${est.estimated_usd:.6f}"
        )
        return 0

    if exec_tag in {"LIVE-OPT-IN", "LIVE-EXTERNAL"}:
        print(f"=== [{exec_tag}] Lesson {lesson_id}: {title} ===")
        if prerequisite_note:
            print(f"[PREREQUISITE NOTICE] {prerequisite_note}")
        else:
            print(
                f"[PREREQUISITE NOTICE] {exec_tag} cloud mutations require opt-in Terraform or "
                "external platform credentials; running local contract validation only."
            )
        if live_runner is not None:
            return int(live_runner(cfg))
        return 0

    try:
        live_cfg = verify_gcp_preflight(check_live_apis=True)
    except LakehousePreflightError as exc:
        print(f"[PREFLIGHT ERROR] {exc}")
        if exc.hint:
            print(exc.hint)
        return exc.exit_code

    if live_runner is None:
        print(f"[{exec_tag}] Lesson {lesson_id}: preflight succeeded for {live_cfg.masked_project}.")
        return 0
    return int(live_runner(live_cfg))


__all__ = ["ExecTag", "run_lesson_cli"]
