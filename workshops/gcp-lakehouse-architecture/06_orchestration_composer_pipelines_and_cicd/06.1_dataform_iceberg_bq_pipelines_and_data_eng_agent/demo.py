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
"""Lesson 06.1 (LIVE-CORE): Dataform Core 3.0 Iceberg, BQ Studio Pipelines & Break-It #10."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

LESSON_DIR: Path = Path(__file__).resolve().parent
WORKSHOP_DIR: Path = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import dry_run_query, render_sql_template  # noqa: E402

EXEC_TAG = "LIVE-CORE"
DATAFORM_DIR: Path = LESSON_DIR / "dataform"
CONFIG_BLOCK_RE: re.Pattern[str] = re.compile(r"\bconfig\s*\{(.*?)\n\}", re.DOTALL)
REF_RE: re.Pattern[str] = re.compile(r'ref\(\s*"([^"]+)"\s*\)')
CREATE_TABLE_RE: re.Pattern[str] = re.compile(
    r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?([A-Za-z0-9_.:-]+)`?",
    re.IGNORECASE,
)


def load_workflow_settings(dataform_dir: Path = DATAFORM_DIR) -> dict[str, Any]:
    """Load and structurally validate Dataform Core 3.0 `workflow_settings.yaml`."""
    settings_path = dataform_dir / "workflow_settings.yaml"
    data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {settings_path}")
    required = {
        "dataformCoreVersion",
        "defaultProject",
        "defaultLocation",
        "defaultDataset",
        "defaultAssertionDataset",
        "defaultIcebergConfig",
    }
    missing = sorted(required - set(data.keys()))
    if missing:
        raise ValueError(f"workflow_settings.yaml missing keys: {missing}")
    iceberg = data["defaultIcebergConfig"]
    if not isinstance(iceberg, dict):
        raise ValueError("defaultIcebergConfig must be a YAML mapping")
    for key in ("bucketName", "tableFolderRoot", "tableFolderSubpath"):
        if not iceberg.get(key):
            raise ValueError(f"defaultIcebergConfig.{key} must be non-empty")
    return data


def inspect_sqlx_assertions(dataform_dir: Path = DATAFORM_DIR) -> dict[str, dict[str, Any]]:
    """Parse `.sqlx` config headers to verify blocking assertion dependencies."""
    defs_dir = dataform_dir / "definitions"
    summary: dict[str, dict[str, Any]] = {}
    for sqlx_path in sorted(defs_dir.glob("*.sqlx")):
        text = sqlx_path.read_text(encoding="utf-8")
        m_cfg = CONFIG_BLOCK_RE.search(text)
        cfg_body = m_cfg.group(1) if m_cfg else ""
        m_type = re.search(r'type\s*:\s*"([^"]+)"', cfg_body)
        m_name = re.search(r'name\s*:\s*"([^"]+)"', cfg_body)
        blocks_on_dep = bool(
            re.search(r"\bdependOnDependencyAssertions\s*:\s*true\b", cfg_body)
        )
        deps = re.findall(r'"([^"]+)"', _extract_array_field(cfg_body, "dependencies"))
        summary[sqlx_path.name] = {
            "type": m_type.group(1) if m_type else "unknown",
            "name": m_name.group(1) if m_name else sqlx_path.stem,
            "refs": sorted(set(REF_RE.findall(text))),
            "dependencies": deps,
            "depend_on_dependency_assertions": blocks_on_dep,
            "has_incremental_guard": "${when(" in text,
        }
    return summary


def _extract_array_field(cfg_body: str, field_name: str) -> str:
    match = re.search(rf"\b{re.escape(field_name)}\s*:\s*\[([^\]]*)\]", cfg_body, re.DOTALL)
    return match.group(1) if match else ""


def evaluate_break_it_10(
    *,
    assertion_failed_rows: int,
    depend_on_dependency_assertions: bool,
    explicit_assertion_dependency: bool,
) -> dict[str, Any]:
    """Evaluate Break-It #10: whether a failing Silver assertion blocks Gold writes."""
    if assertion_failed_rows <= 0:
        return {"gold_executed": True, "outcome": "PROMOTED_CLEAN"}
    if depend_on_dependency_assertions and explicit_assertion_dependency:
        return {"gold_executed": False, "outcome": "BLOCKED_FAIL_CLOSED"}
    return {
        "gold_executed": True,
        "outcome": "CORRUPT_GOLD_WRITTEN_NON_BLOCKING_ASSERTION",
    }


def split_sql_statements(sql_text: str) -> list[str]:
    """Split a GoogleSQL script on top-level semicolons outside comments and quoted literals."""
    stmts: list[str] = []
    buf: list[str] = []
    i, n = 0, len(sql_text)
    quote: str | None = None
    while i < n:
        ch = sql_text[i]
        nxt = sql_text[i + 1] if i + 1 < n else ""
        if quote is not None:
            buf.append(ch)
            if ch == "\\" and quote != "`" and i + 1 < n:
                buf.append(nxt)
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch == "-" and nxt == "-":
            end = sql_text.find("\n", i + 2)
            i = n if end == -1 else end + 1
            buf.append("\n")
            continue
        if ch == "/" and nxt == "*":
            end = sql_text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if ch in {"'", '"', "`"}:
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == ";":
            candidate = "".join(buf).strip()
            if candidate:
                stmts.append(candidate)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _created_table_aliases(rendered_stmt: str) -> set[str]:
    m = CREATE_TABLE_RE.match(rendered_stmt)
    if not m:
        return set()
    fqn = m.group(1).strip("`").lower()
    parts = [p for p in re.split(r"[.:]", fqn) if p]
    aliases = {fqn}
    if len(parts) == 3:
        p, d, t = parts
        aliases.update({f"{p}.{d}.{t}", f"{p}:{d}.{t}", f"{d}.{t}"})
    elif len(parts) == 4:
        p, c, ns, t = parts
        aliases.update({f"{p}.{c}.{ns}.{t}", f"{p}:{c}.{ns}.{t}", f"{c}.{ns}.{t}"})
    return aliases


def dry_run_sql_script(
    sql_text: str,
    cfg: LakehouseConfig,
    *,
    client: Any | None = None,
) -> dict[str, Any]:
    """Dry-run each statement in a multi-statement SQL script, skipping same-script 404 deps."""
    created_aliases: set[str] = set()
    validated = 0
    skipped_same_script = 0
    total_processed = 0
    total_billed = 0
    total_usd = 0.0

    for stmt in split_sql_statements(sql_text):
        rendered = render_sql_template(stmt, cfg)
        try:
            est = dry_run_query(rendered, cfg, client=client)
        except Exception as exc:
            msg = str(exc).lower()
            is_not_found = "not found" in msg or "404" in msg
            if is_not_found and any(alias in msg for alias in created_aliases):
                skipped_same_script += 1
                created_aliases.update(_created_table_aliases(rendered))
                continue
            raise
        validated += 1
        total_processed += est.total_bytes_processed
        total_billed += est.billed_bytes
        total_usd += est.estimated_usd
        created_aliases.update(_created_table_aliases(rendered))

    return {
        "location": cfg.bq_location,
        "validated": validated,
        "skipped_same_script": skipped_same_script,
        "total_bytes_processed": total_processed,
        "billed_bytes": total_billed,
        "estimated_usd": round(total_usd, 6),
    }


def run_live(cfg: LakehouseConfig) -> int:
    """Validate Dataform Core 3.0 assets locally and dry-run `demo.sql` statement by statement."""
    settings = load_workflow_settings()
    sqlx_map = inspect_sqlx_assertions()
    print(
        f"Dataform Core {settings['dataformCoreVersion']} | "
        f"location={settings['defaultLocation']} | "
        f"iceberg_root={settings['defaultIcebergConfig']['tableFolderRoot']}"
    )
    for fname, meta in sqlx_map.items():
        print(
            f"  - {fname}: type={meta['type']} refs={meta['refs']} "
            f"blocking={meta['depend_on_dependency_assertions']}"
        )
    broken = evaluate_break_it_10(
        assertion_failed_rows=3,
        depend_on_dependency_assertions=False,
        explicit_assertion_dependency=False,
    )
    fixed = evaluate_break_it_10(
        assertion_failed_rows=3,
        depend_on_dependency_assertions=True,
        explicit_assertion_dependency=True,
    )
    print(f"Break-It #10 (default non-blocking): {broken}")
    print(f"Break-It #10 (remediated blocking) : {fixed}")

    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    summary = dry_run_sql_script(sql_text, cfg)
    print(
        f"Live BQ dry-run OK | location={summary['location']} | "
        f"validated={summary['validated']} | skipped_same_script={summary['skipped_same_script']} | "
        f"processed={summary['total_bytes_processed']:,}B | billed={summary['billed_bytes']:,}B | "
        f"est=${summary['estimated_usd']:.6f}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and live dry-run."""
    steps = (
        (
            "Load Dataform Core 3.0 Config",
            "Parse dataform/workflow_settings.yaml and verify defaultIcebergConfig + us-central1",
        ),
        (
            "Inspect SQLX Medallion DAG",
            "Check bronze_events.sqlx -> silver_orders.sqlx -> assert_orders_valid.sqlx -> gold_daily_revenue.sqlx",
        ),
        (
            "Break-It #10 Gate Check",
            "Demonstrate default non-blocking assertion vs dependOnDependencyAssertions: true",
        ),
        (
            "BigQuery Studio Pipeline & DEA",
            "Compile SQLX into regional Managed Iceberg MERGE and Knowledge Catalog quality scorecards",
        ),
    )
    return run_lesson_cli(
        lesson_id="06.1",
        title="Dataform Core 3.0 Iceberg, BQ Studio Native Pipelines & Data Engineering Agent",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
