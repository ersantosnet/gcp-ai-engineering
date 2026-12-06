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
"""ReDoS-safe, linear-time GoogleSQL read-only and FQN guardrail validator."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

from kc_ai_lab.config import MIN_BYTES_BILLED

MAX_SAFE_INT_DIGITS: int = 100
MAX_SQL_BYTES: int = 250_000

_READONLY_START_KEYWORDS: frozenset[str] = frozenset({"SELECT", "WITH", "FROM"})
_MUTATION_KEYWORDS: frozenset[str] = frozenset(
    {
        "DELETE",
        "DROP",
        "UPDATE",
        "INSERT",
        "MERGE",
        "TRUNCATE",
        "CREATE",
        "ALTER",
        "EXPORT",
        "CALL",
        "EXECUTE",
        "LOAD",
        "GRANT",
        "REVOKE",
        "ASSERT",
        "BEGIN",
        "COMMIT",
        "ROLLBACK",
        "DECLARE",
        "SET",
    }
)
_FROM_CLAUSE_END_KEYWORDS: frozenset[str] = frozenset(
    {
        "WHERE",
        "GROUP",
        "HAVING",
        "ORDER",
        "LIMIT",
        "OFFSET",
        "QUALIFY",
        "WINDOW",
        "UNION",
        "INTERSECT",
        "EXCEPT",
        "INTO",
        "SELECT",
        "FOR",
        "ON",
        "USING",
        "INNER",
        "LEFT",
        "RIGHT",
        "FULL",
        "CROSS",
        "OUTER",
        "JOIN",
        "PIVOT",
        "UNPIVOT",
        "TABLESAMPLE",
        "WITH",
        "SET",
        "VALUES",
    }
)
_TVF_NAMES: frozenset[str] = frozenset(
    {"unnest", "external_query", "vector_search", "ml", "ai", "obj", "gap_fill", "ml_predict"}
)

# Disjoint, zero-backtracking lexer handling \r-terminated comments and escaped backticks.
_SQL_TOKEN_RE = re.compile(
    r"(?P<line>--[^\r\n]*|#[^\r\n]*)"
    r"|(?P<block>/\*[^*]*(?:\*(?!/)[^*]*)*(?:\*/|$))"
    r"|(?P<tsq>'''(?:[^'\\]|\\.|'(?!''))*(?:'''|$))"
    r'|(?P<tdq>"""(?:[^"\\]|\\.|"(?!""))*(?:"""|$))'
    r"|(?P<sq>'(?:[^'\\]|\\.)*(?:'|$))"
    r'|(?P<dq>"(?:[^"\\]|\\.)*(?:"|$))'
    r"|(?P<bq>`(?:[^`\\]|\\.)*(?:`|$))"
)
_EXCESSIVE_INT_RE = re.compile(r"\b\d{101,}\b")
_IDENT_PART_PAT = r"(?:`(?:[^`\\]|\\.)+`|[A-Za-z_@][A-Za-z0-9_@\-]*)"
_DOTTED_IDENT_PAT = rf"{_IDENT_PART_PAT}(?:\s*\.\s*{_IDENT_PART_PAT})*"
_LEX_UNIT_RE = re.compile(rf"{_DOTTED_IDENT_PAT}|[(),;]")
_MUTATION_KW_RE = re.compile(
    r"(?<!\.)\b(?:" + "|".join(sorted(_MUTATION_KEYWORDS)) + r")\b",
    re.IGNORECASE,
)
_INFO_SCHEMA_RE = re.compile(r"\binformation_schema\b", re.IGNORECASE)
_CTE_DEF_RE = re.compile(
    r"(?:\b(?:WITH|RECURSIVE)\b|,)\s*(?:`([^`]+)`|([A-Za-z_][A-Za-z0-9_]*))\s+AS\s*\(",
    re.IGNORECASE,
)
_FIRST_WORD_RE = re.compile(r"^\s*\(*\s*([A-Za-z_][A-Za-z0-9_]*)")


@dataclass(frozen=True, slots=True)
class SqlGuardViolation:
    """Structured guardrail violation (never an Exception subclass)."""

    code: str
    message: str
    severity: Literal["error", "warning"] = "error"


@dataclass(frozen=True, slots=True)
class SqlGuardResult:
    """Result returned by `validate_sql_guardrails`."""

    ok: bool
    errors: list[str]
    warnings: list[str]
    violations: list[SqlGuardViolation]


def _mask_sql(sql: str) -> str:
    """Strip comments and mask quoted string bodies while keeping backtick identifiers intact."""

    def _replace(match: re.Match[str]) -> str:
        kind = match.lastgroup
        token = match.group(0)
        if kind in {"line", "block"}:
            return " "
        if kind == "bq":
            return token
        return "''"

    return _SQL_TOKEN_RE.sub(_replace, sql)


def _split_identifier_parts(ident: str) -> list[str]:
    """Split a possibly backtick-quoted dotted BigQuery table reference into raw segments."""
    parts: list[str] = []
    for raw_piece in re.findall(r"`(?:[^`\\]|\\.)+`|[A-Za-z_@][A-Za-z0-9_@\-]*", ident):
        if raw_piece.startswith("`") and raw_piece.endswith("`"):
            inner = raw_piece[1:-1].replace("\\`", "`")
            parts.extend(seg.strip() for seg in inner.split(".") if seg.strip())
        else:
            parts.append(raw_piece.strip())
    return parts


def _extract_cte_names(masked_sql: str) -> set[str]:
    names: set[str] = set()
    for match in _CTE_DEF_RE.finditer(masked_sql):
        raw = match.group(1) or match.group(2)
        if raw:
            names.add(raw.lower())
    return names


def extract_referenced_tables(sql: str) -> list[list[str]]:
    """Extract normalized table identifier segment lists from FROM, JOIN, and comma-joins."""
    masked = _mask_sql(sql)
    tokens = _LEX_UNIT_RE.findall(masked)
    tables: list[list[str]] = []
    n = len(tokens)
    i = 0
    in_from_list = False
    paren_depth = 0
    from_depth = -1

    while i < n:
        tok = tokens[i]
        upper = tok.upper()
        if tok == "(":
            paren_depth += 1
            i += 1
            continue
        if tok == ")":
            paren_depth = max(0, paren_depth - 1)
            if in_from_list and paren_depth < from_depth:
                in_from_list = False
            i += 1
            continue
        if tok == ";":
            in_from_list = False
            i += 1
            continue

        if upper in {"FROM", "JOIN"}:
            in_from_list = True
            from_depth = paren_depth
            i += 1
            if i < n and tokens[i].upper() == "TABLE":
                i += 1
            if i < n and tokens[i] not in {"(", ")", ",", ";"}:
                next_is_call = (i + 1 < n) and tokens[i + 1] == "("
                parts = _split_identifier_parts(tokens[i])
                if parts and not (next_is_call and parts[0].lower() in _TVF_NAMES):
                    tables.append(parts)
                i += 1
            continue

        if in_from_list and paren_depth == from_depth:
            if tok == ",":
                i += 1
                if i < n and tokens[i] not in {"(", ")", ",", ";"}:
                    next_is_call = (i + 1 < n) and tokens[i + 1] == "("
                    parts = _split_identifier_parts(tokens[i])
                    if parts and not (next_is_call and parts[0].lower() in _TVF_NAMES):
                        tables.append(parts)
                    i += 1
                continue
            if upper in _FROM_CLAUSE_END_KEYWORDS:
                in_from_list = False
        i += 1
    return tables


def is_readonly_sql(sql: str) -> bool:
    """Return True only when `sql` is a single read-only query without DDL/DML statements."""
    return validate_sql_guardrails(sql, readonly_only=True).ok


def validate_sql_guardrails(
    sql: str,
    *,
    readonly_only: bool = True,
    allowed_projects: Collection[str] | None = None,
    max_bytes_billed: int | None = None,
    blocked_tables: Collection[str] | None = None,
) -> SqlGuardResult:
    """Validate SQL in linear time against mutation, INFORMATION_SCHEMA, FQN, and int-size rules."""
    violations: list[SqlGuardViolation] = []

    if not isinstance(sql, str) or not sql.strip():
        violations.append(SqlGuardViolation("EMPTY_SQL", "SQL query must be non-empty."))
        return _pack_result(violations)

    if len(sql.encode("utf-8", errors="ignore")) > MAX_SQL_BYTES:
        violations.append(
            SqlGuardViolation(
                "SQL_TOO_LARGE",
                f"SQL exceeds maximum allowed size of {MAX_SQL_BYTES} bytes.",
            )
        )
        return _pack_result(violations)

    if max_bytes_billed is not None and max_bytes_billed < MIN_BYTES_BILLED:
        violations.append(
            SqlGuardViolation(
                "BYTES_BILLED_BELOW_FLOOR",
                f"max_bytes_billed ({max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB).",
            )
        )

    masked = _mask_sql(sql)
    stripped = masked.strip()

    if not stripped:
        violations.append(SqlGuardViolation("EMPTY_SQL", "SQL contains only comments/whitespace."))
        return _pack_result(violations)

    # Guard against CPython >4,300-digit int conversion DoS without calling int() on huge literals.
    if _EXCESSIVE_INT_RE.search(masked):
        violations.append(
            SqlGuardViolation(
                "EXCESSIVE_INTEGER_LITERAL",
                f"Integer literal exceeds safe {MAX_SAFE_INT_DIGITS}-digit maximum.",
            )
        )

    # Disallow multi-statement queries (permit a single trailing semicolon only).
    non_empty_stmts = [seg.strip() for seg in stripped.split(";") if seg.strip()]
    if len(non_empty_stmts) > 1:
        violations.append(
            SqlGuardViolation(
                "MULTI_STATEMENT",
                "Multiple semicolon-separated SQL statements are disallowed.",
            )
        )

    if readonly_only:
        first_match = _FIRST_WORD_RE.match(stripped)
        first_kw = first_match.group(1).upper() if first_match else ""
        if first_kw not in _READONLY_START_KEYWORDS:
            violations.append(
                SqlGuardViolation(
                    "NON_READONLY_START",
                    f"Read-only SQL must start with SELECT/WITH/FROM, got {first_kw or '<none>'!r}.",
                )
            )
        mut_match = _MUTATION_KW_RE.search(masked)
        if mut_match:
            violations.append(
                SqlGuardViolation(
                    "MUTATION_KEYWORD",
                    f"Disallowed mutation or scripting keyword: {mut_match.group(0).upper()}.",
                )
            )

    # Block INFORMATION_SCHEMA probing including obfuscated comment splits (`ds./*x*/INFORMATION_SCHEMA`).
    if _INFO_SCHEMA_RE.search(masked):
        violations.append(
            SqlGuardViolation(
                "INFORMATION_SCHEMA_BLOCKED",
                "Direct INFORMATION_SCHEMA queries are blocked by the metadata-first gate.",
            )
        )

    cte_names = _extract_cte_names(masked)
    refs = extract_referenced_tables(sql)
    allowed_set = {p.strip().lower() for p in allowed_projects} if allowed_projects is not None else None
    blocked_set = {t.strip().lower() for t in blocked_tables} if blocked_tables else set()

    for parts in refs:
        lower_parts = [p.lower() for p in parts]
        if any(seg == "information_schema" for seg in lower_parts):
            violations.append(
                SqlGuardViolation(
                    "INFORMATION_SCHEMA_BLOCKED",
                    f"INFORMATION_SCHEMA reference blocked: {'.'.join(parts)}.",
                )
            )
            continue
        if len(parts) == 1 and lower_parts[0] in cte_names:
            continue
        joined_lower = ".".join(lower_parts)
        if blocked_set and (joined_lower in blocked_set or lower_parts[-1] in blocked_set):
            violations.append(
                SqlGuardViolation(
                    "BLOCKED_TABLE",
                    f"Table {'.'.join(parts)!r} is blocked by catalog sensitivity or trust policy.",
                )
            )
        if allowed_set is not None and len(parts) >= 3:
            proj = lower_parts[0]
            if proj not in allowed_set:
                violations.append(
                    SqlGuardViolation(
                        "CROSS_PROJECT_FQN_BLOCKED",
                        f"Cross-project table reference {'.'.join(parts)!r} is outside allowed projects.",
                    )
                )

    return _pack_result(violations)


def _pack_result(violations: list[SqlGuardViolation]) -> SqlGuardResult:
    deduped: list[SqlGuardViolation] = []
    seen: set[tuple[str, str]] = set()
    for v in violations:
        key = (v.code, v.message)
        if key not in seen:
            seen.add(key)
            deduped.append(v)
    errors = [v.message for v in deduped if v.severity == "error"]
    warnings = [v.message for v in deduped if v.severity == "warning"]
    return SqlGuardResult(ok=not errors, errors=errors, warnings=warnings, violations=deduped)
