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

_SQL_STRIP_RE = re.compile(
    r"`[^`\r\n]*`|/\*[\s\S]*?(?:\*/|$)|--[^\r\n]*|#[^\r\n]*"
    r"|(?i:\b(?:rb|br|r))(?:"
    r"'''(?:(?!''')[\s\S])*(?:(''')|$)|"
    r'"""(?:(?!""")[\s\S])*(?:(""")|$)|'
    r"'(?!'')[^'\r\n]*(?:(')|[\r\n]|$)|"
    r'"(?!"")[^"\r\n]*(?:(")|[\r\n]|$)'
    r")|"
    r"'''(?:\\[\s\S]|'(?!'')|[^'\\])*(?:(''')|\\|$)|"
    r'"""(?:\\[\s\S]|"(?!"")|[^"\\])*(?:(""")|\\|$)|'
    r"'(?!'')(?:\\[^\r\n]|[^'\\\r\n])*(?:(')|\\|[\r\n]|$)|"
    r'"(?!"")(?:\\[^\r\n]|[^"\\\r\n])*(?:(")|\\|[\r\n]|$)|\x08'
)
_FORBIDDEN_RE = re.compile(
    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create|export|load|call|execute|grant|revoke|begin|declare|set)\b",
    re.IGNORECASE,
)
_TABLE_REF_RE = re.compile(
    r"\b(?:from|join)(?:[\s\x08(]+(?![\s\x08(])|(?=`))(?!select\b|with\b)"
    r"((?:`[^`]*`|[^\s\x08,;().`]+)(?:[\s\x08]*\.[\s\x08]*(?:`[^`]*`|[^\s\x08,;().`]+))*(?:[\s\x08]*\()?)",
    re.IGNORECASE,
)
_FROM_CLAUSE_RE = re.compile(
    r"\bfrom\b([\s\S]*?)(?=\b(?:where|group\s+by|having|qualify|window|order\s+by|limit|union|intersect|except)\b|$)",
    re.IGNORECASE,
)
_CTE_NAME_RE = re.compile(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", re.IGNORECASE)
_TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")


def _strip_sql_literals_and_comments(sql: str) -> str:
    """Single-pass O(N) strip preserving clean backtick identifiers while failing closed on unclosed/escaped delimiters."""
    return _SQL_STRIP_RE.sub(
        lambda m: (
            ";;"
            if (m.group(0)[0] == "`" and "\\" in m.group(0))
            or (m.group(0).startswith("/*") and not (m.group(0).endswith("*/") and len(m.group(0)) >= 4))
            or (
                m.group(0)[0] not in ("`", "/", "-", "#", "\x08")
                and (not any(m.groups()) or (m.group(0)[0] in "rRbB" and ("\\'" in m.group(0) or '\\"' in m.group(0))))
            )
            else (m.group(0) if m.group(0)[0] == "`" else " ")
        ),
        str(sql),
    ).strip()


def _has_from_comma(cleaned: str) -> bool:
    """Return True when any FROM clause contains a top-level comma join or unbalanced delimiters."""
    cur, parts, depth = (
        re.sub(
            r"(?<![A-Za-z0-9_.])\d+\.(?!\d)|(?:[.<@]\s*|\bas\s+)[a-zA-Z_][a-zA-Z0-9_]*",
            " _ ",
            re.sub(r"`[^`]*`", " _ ", cleaned),
            flags=re.IGNORECASE,
        ),
        [],
        0,
    )
    while ("(" in cur or "[" in cur) and depth < 64 and (
        nxt := re.sub(
            r"(\b(?:from|join)[\s(]*)?\(([^()\[\]]*)\)|\[([^\[\]()]*)\]",
            lambda m: (
                f"{m.group(1)} {m.group(2)} "
                if m.group(2) is not None
                and m.group(1)
                and not re.search(r"^\s*(?:select|with)\b|\b(?:union|intersect|except)\b", m.group(2), re.IGNORECASE)
                else (parts.append(m.group(2) if m.group(2) is not None else m.group(3)), f"{m.group(1) or ''} _ ")[1]
            ),
            cur,
            flags=re.IGNORECASE,
        )
    ) != cur:
        cur, depth = nxt, depth + 1
    return any(ch in cur for ch in ("`", "(", ")", "[", "]")) or any(
        "," in m.group(1) for p in (*parts, cur) for m in _FROM_CLAUSE_RE.finditer(p)
    )


def validate_readonly_sql(sql: str, allowed_datasets: Sequence[str]) -> tuple[bool, str]:
    """Return `(True, 'ok')` only if `sql` is read-only and stays in `allowed_datasets`."""
    cleaned = _strip_sql_literals_and_comments(sql)
    cleaned = cleaned[:-1].rstrip() if cleaned.endswith(";") else cleaned
    if not cleaned:
        return False, "empty_sql"
    if _FORBIDDEN_RE.search(cleaned):
        return False, "mutating_sql_verb"
    if any(tok in cleaned for tok in (";", "/*", "*/", "'", '"')):
        return False, "malformed_or_multistatement_sql"
    if not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE):
        return False, "non_select_sql"
    if _has_from_comma(cleaned):
        return False, "comma_join_sql"
    ctes = {c.lower() for c in _CTE_NAME_RE.findall(cleaned)}
    refs = [
        ref
        for raw in _TABLE_REF_RE.findall(cleaned)
        if (ref := re.sub(r"^`([^`]+)`$", r"\1", raw)).lower() not in ctes
    ]
    if not refs:
        return False, "missing_table_ref"
    for ref in refs:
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
