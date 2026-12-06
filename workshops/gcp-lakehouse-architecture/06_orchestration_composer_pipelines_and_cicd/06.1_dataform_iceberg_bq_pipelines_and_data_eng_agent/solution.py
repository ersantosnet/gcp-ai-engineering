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
"""Lesson 06.1 Reference Solution (LIVE-CORE): Dataform Core 3.0 Quality-Gate Auditor."""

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
CONFIG_BLOCK_RE: re.Pattern[str] = re.compile(r"\bconfig\s*\{(.*?)\n\}", re.DOTALL)
CREATE_TABLE_RE: re.Pattern[str] = re.compile(
    r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?([A-Za-z0-9_.:-]+)`?",
    re.IGNORECASE,
)


def _extract_array_items(cfg_body: str, field_name: str) -> list[str]:
    match = re.search(rf"\b{re.escape(field_name)}\s*:\s*\[([^\]]*)\]", cfg_body, re.DOTALL)
    if not match:
        return []
    return re.findall(r'"([^"]+)"', match.group(1))


def audit_dataform_quality_gates(dataform_dir: Path) -> dict[str, Any]:
    """Verify Dataform Core 3.0 Iceberg configuration, incremental guards, and Break-It #10 fix."""
    errors: list[str] = []
    settings = yaml.safe_load((dataform_dir / "workflow_settings.yaml").read_text(encoding="utf-8"))
    if not isinstance(settings, dict):
        return {"ok": False, "errors": ["workflow_settings.yaml is not a valid mapping"]}

    core_ver = str(settings.get("dataformCoreVersion", ""))
    if not core_ver.startswith("3."):
        errors.append(f"Expected Dataform core 3.x, found {core_ver!r}")
    if settings.get("defaultLocation") != "us-central1":
        errors.append(f"Expected defaultLocation='us-central1', found {settings.get('defaultLocation')!r}")
    if settings.get("preserveGovernanceControls") is not True:
        errors.append("preserveGovernanceControls must be true to preserve Policy Tags and RLS")

    iceberg = settings.get("defaultIcebergConfig")
    if not isinstance(iceberg, dict):
        errors.append("Missing defaultIcebergConfig mapping")
    else:
        for req_key in ("bucketName", "tableFolderRoot", "tableFolderSubpath"):
            if not str(iceberg.get(req_key, "")).strip():
                errors.append(f"defaultIcebergConfig.{req_key} is missing or empty")

    defs_dir = dataform_dir / "definitions"
    silver_path = defs_dir / "silver_orders.sqlx"
    if not silver_path.is_file():
        errors.append("Missing definitions/silver_orders.sqlx")
    else:
        silver_text = silver_path.read_text(encoding="utf-8")
        for token in (
            'type: "incremental"',
            "uniqueKey:",
            "updatePartitionFilter:",
            "onSchemaChange:",
            "${when(",
            "incremental()",
        ):
            if token not in silver_text:
                errors.append(f"silver_orders.sqlx missing required token: {token}")

    gold_checked = 0
    for sqlx_path in sorted(defs_dir.glob("*.sqlx")):
        text = sqlx_path.read_text(encoding="utf-8")
        m_cfg = CONFIG_BLOCK_RE.search(text)
        cfg_body = m_cfg.group(1) if m_cfg else ""
        tags = _extract_array_items(cfg_body, "tags")
        if "gold" in tags:
            gold_checked += 1
            if not re.search(r"\bdependOnDependencyAssertions\s*:\s*true\b", cfg_body):
                errors.append(f"{sqlx_path.name} missing dependOnDependencyAssertions: true")
            deps = _extract_array_items(cfg_body, "dependencies")
            if "assert_orders_valid" not in deps:
                errors.append(f"{sqlx_path.name} missing 'assert_orders_valid' in dependencies")

    if gold_checked == 0:
        errors.append("Expected at least one Gold .sqlx model guarded by blocking assertions")

    return {
        "ok": len(errors) == 0,
        "core_version": core_ver,
        "gold_models_checked": gold_checked,
        "errors": errors,
    }


def compute_incremental_scan_savings(
    *,
    total_table_gb: float,
    history_days: int,
    lookback_days: int,
) -> dict[str, float]:
    """Compute scan-byte reduction ratio when using `updatePartitionFilter` vs full refresh."""
    if total_table_gb <= 0 or history_days <= 0 or lookback_days <= 0:
        raise ValueError("total_table_gb, history_days, and lookback_days must be positive")
    effective_days = min(lookback_days, history_days)
    incremental_gb = total_table_gb * (effective_days / history_days)
    reduction_pct = (1.0 - (incremental_gb / total_table_gb)) * 100.0
    return {
        "full_refresh_gb": round(total_table_gb, 3),
        "incremental_gb": round(incremental_gb, 3),
        "scan_reduction_pct": round(reduction_pct, 2),
    }


def _split_sql_statements(sql_text: str) -> list[str]:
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
    """Dry-run multi-statement GoogleSQL safely by skipping same-script 404 table deps."""
    created_aliases: set[str] = set()
    validated = 0
    skipped_same_script = 0
    total_processed = 0
    total_billed = 0
    total_usd = 0.0

    for stmt in _split_sql_statements(sql_text):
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
    """Execute full Dataform audit plus statement-by-statement BigQuery dry-run on `solution.sql`."""
    audit = audit_dataform_quality_gates(LESSON_DIR / "dataform")
    print(f"Dataform Quality-Gate Audit: {audit}")
    if not audit["ok"]:
        return 1
    savings = compute_incremental_scan_savings(
        total_table_gb=3650.0,
        history_days=365,
        lookback_days=3,
    )
    print(f"Incremental Partition-Filter Scan Savings: {savings}")
    summary = dry_run_sql_script((LESSON_DIR / "solution.sql").read_text(encoding="utf-8"), cfg)
    print(
        f"Live BQ dry-run OK | location={summary['location']} | "
        f"validated={summary['validated']} | skipped_same_script={summary['skipped_same_script']} | "
        f"processed={summary['total_bytes_processed']:,}B | billed={summary['billed_bytes']:,}B | "
        f"est=${summary['estimated_usd']:.6f}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Lesson 06.1 reference solution."""
    audit = audit_dataform_quality_gates(LESSON_DIR / "dataform")
    steps = (
        ("Audit workflow_settings.yaml", f"Core {audit.get('core_version', '?')} & defaultIcebergConfig ok={audit['ok']}"),
        ("Verify silver_orders.sqlx", "uniqueKey + updatePartitionFilter + onSchemaChange + config assertions"),
        ("Enforce Break-It #10 Gate", f"Checked {audit.get('gold_models_checked', 0)} Gold model(s) for dependOnDependencyAssertions: true"),
        ("Validate solution.sql", "Incremental Managed Iceberg MERGE + fail-closed ERROR() gate + P.C.N.T parity check"),
    )
    rc = run_lesson_cli(
        lesson_id="06.1-solution",
        title="Dataform Core 3.0 Iceberg & Blocking Assertions (Reference Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )
    return rc if audit["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
