# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l04_2_tool_guardrails."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeDlpClient
from adk_lab.offline import is_offline_mode, offline_mode_context

_FORBIDDEN_RE = re.compile(
    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create)\b", re.IGNORECASE
)
_TABLE_REF_RE = re.compile(r"\b(?:from|join)\s+([^\s,;()]+)", re.IGNORECASE)
_TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")


def validate_readonly_sql(sql: str, allowed_datasets: Sequence[str]) -> tuple[bool, str]:
    """Return `(True, 'ok')` only if `sql` is read-only and stays in `allowed_datasets`."""
    cleaned = sql.strip()
    if not cleaned:
        return False, "empty_sql"
    if _FORBIDDEN_RE.search(cleaned):
        return False, "mutating_sql_verb"
    for raw in _TABLE_REF_RE.findall(cleaned):
        ref = re.sub(r"^`([^`]+)`$", r"\1", raw)
        parts = ref.lower().split(".")
        if not _TABLE_FQN_RE.fullmatch(ref) or not any(
            (len(parts) == 3 and parts[:2] == ds.lower().split("."))
            if "." in ds
            else (len(parts) in (2, 3) and parts[-2] == ds.lower())
            for ds in allowed_datasets
        ):
            return False, f"disallowed_dataset:{ref}"
    return True, "ok"


def redact_tool_payload(payload: dict[str, Any], dlp_client: Any) -> dict[str, Any]:
    """De-identify PII inside `payload` using Cloud DLP before downstream processing."""
    serialized = json.dumps(payload, sort_keys=True, default=str)
    out = dlp_client.deidentify_text(serialized)
    count = int(out["findings_count"])
    return {
        "redacted_text": str(out["text"]),
        "findings_count": count,
        "dlp_masked": count > 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l04_2 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    allowed = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")
    ok_safe, reason_safe = validate_readonly_sql(
        "SELECT category, SUM(sale_price) FROM `bigquery-public-data.thelook_ecommerce.order_items` LIMIT 5",
        allowed,
    )
    assert ok_safe and reason_safe == "ok"

    ok_del, reason_del = validate_readonly_sql("DELETE FROM adk_workshop.thelook_orders_copy", allowed)
    assert not ok_del and reason_del == "mutating_sql_verb"

    ok_ds, reason_ds = validate_readonly_sql("SELECT * FROM finance_private.payroll LIMIT 5", allowed)
    assert not ok_ds and "finance_private.payroll" in reason_ds

    for bypass_sql in (
        "SELECT * FROM evil_proj.adk_workshop_stolen.secrets LIMIT 5",
        "SELECT * FROM evil_proj.evil_dataset.adk_workshop_leak LIMIT 5",
        "SELECT * FROM attacker.bigquery-public-data.thelook_ecommerce_fake LIMIT 5",
    ):
        ok_bypass, _ = validate_readonly_sql(bypass_sql, allowed)
        assert not ok_bypass, f"Expected dataset boundary check to block: {bypass_sql}"

    with offline_mode_context(True):
        dlp = FakeDlpClient(project=cfg.project_id)
        redacted = redact_tool_payload(
            {"owner_email": "ops-lead@thelook-example.com", "phone": "415-555-0199"},
            dlp,
        )
    assert redacted["dlp_masked"] is True
    assert "[EMAIL_ADDRESS]" in redacted["redacted_text"]
    assert "ops-lead@thelook-example.com" not in redacted["redacted_text"]
    print(f"[offline] l04_2 solution checks passed (SQL blocked + DLP findings={redacted['findings_count']}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
