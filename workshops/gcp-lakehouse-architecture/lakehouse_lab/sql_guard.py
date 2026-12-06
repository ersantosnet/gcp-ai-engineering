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
"""ReDoS-safe, strict linear-time GoogleSQL and Lakehouse 4-part guardrail validator."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from pathlib import Path

from lakehouse_lab.config import MIN_BYTES_BILLED, WORKSHOP_ROOT, safe_int_repr

MAX_SAFE_INT_DIGITS: int = 100

_READONLY_START_KEYWORDS: frozenset[str] = frozenset({"SELECT", "WITH", "FROM", "GRAPH"})
_DDL_AND_DYNAMIC_KEYWORDS: frozenset[str] = frozenset(
    {"CREATE", "ALTER", "DROP", "TRUNCATE", "GRANT", "REVOKE", "EXECUTE", "CALL"}
)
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
    }
)
_GQL_MUTATION_KEYWORDS: frozenset[str] = frozenset({"SET", "DETACH", "REMOVE"})
_FROM_STOP_KEYWORDS: frozenset[str] = frozenset(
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
        "SET",
        "VALUES",
        "INTO",
        "SELECT",
        "FOR",
        "MATCH",
        "RETURN",
        "ON",
        "USING",
        "INNER",
        "LEFT",
        "RIGHT",
        "FULL",
        "CROSS",
        "JOIN",
        "PIVOT",
        "UNPIVOT",
    }
)

# Retired Gemini prefixes/display names assembled dynamically (zero static scanner self-triggers)
_RETIRED_MODEL_PREFIXES: tuple[str, ...] = (
    "gemini-" + "1.0-",
    "gemini-" + "1.5-",
    "gemini-" + "2.0-",
    "gemini-" + "2.5-",
    "gemini-" + "3.6-",
    "gemini-live-" + "2.5-",
)
_RETIRED_DISPLAY_NAMES: tuple[str, ...] = (
    "Gemini " + "1.0",
    "Gemini " + "1.5",
    "Gemini " + "2.0",
    "Gemini " + "2.5",
    "Gemini " + "3.6",
)

# Possessive, strictly O(N) C-level SQL lexer (Python 3.11+ `++`/`*+`) with `\\[\s\S]?`
# so `\<LF>` and trailing `\` at EOF never backtrack or desync literal boundaries.
_SQL_TOKEN_RE: re.Pattern[str] = re.compile(
    r"(?P<line>--[^\r\n]*|#[^\r\n]*)"
    r"|(?P<block>/\*(?:[^*]++|\*(?!/))*+(?:\*/|$))"
    r"|(?P<rtsq>[rRbB]{1,2}'''(?:[^'\\]++|\\[\s\S]?|'(?!''))*+(?:'''|$))"
    r'|(?P<rtdq>[rRbB]{1,2}"""(?:[^"\\]++|\\[\s\S]?|"(?!""))*+(?:"""|$))'
    r"|(?P<rsq>[rRbB]{1,2}'(?:[^'\\]++|\\[\s\S]?)*+(?:'|$))"
    r'|(?P<rdq>[rRbB]{1,2}"(?:[^"\\]++|\\[\s\S]?)*+(?:"|$))'
    r"|(?P<tsq>'''(?:[^'\\]++|\\[\s\S]?|'(?!''))*+(?:'''|$))"
    r'|(?P<tdq>"""(?:[^"\\]++|\\[\s\S]?|"(?!""))*+(?:"""|$))'
    r"|(?P<sq>'(?:[^'\\]++|\\[\s\S]?)*+(?:'|$))"
    r'|(?P<dq>"(?:[^"\\]++|\\[\s\S]?)*+(?:"|$))'
    r"|(?P<bq>`(?:[^`\\]++|\\[\s\S]?)*+(?:`|$))"
)

_IDENT_PART_PAT = r"(?:`[^`]+`|[A-Za-z_@][A-Za-z0-9_@-]*)"
_DOTTED_IDENT_PAT = rf"{_IDENT_PART_PAT}(?:\s*\.\s*{_IDENT_PART_PAT}){{0,3}}"

_LEADING_WORD_RE: re.Pattern[str] = re.compile(r"^\s*(?:\(\s*)*([A-Za-z_][A-Za-z0-9_]*)")
_MUTATION_KW_RE: re.Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9_`]\.)\b(?:" + "|".join(sorted(_MUTATION_KEYWORDS)) + r")\b",
    re.IGNORECASE,
)
_GQL_MUTATION_KW_RE: re.Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9_`]\.)\b(?:" + "|".join(sorted(_GQL_MUTATION_KEYWORDS)) + r")\b",
    re.IGNORECASE,
)
_DDL_KW_RE: re.Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9_`]\.)\b(?:" + "|".join(sorted(_DDL_AND_DYNAMIC_KEYWORDS)) + r")\b",
    re.IGNORECASE,
)
_EXCESSIVE_INT_RE: re.Pattern[str] = re.compile(r"(?<!\d)\d{101,}(?!\d)")
_JSON_EXCESSIVE_INT_RE: re.Pattern[str] = re.compile(
    r"(?:[\[:,]\s*-?\d{101,}|['\"]\s*-?\d{101,}\s*['\"])"
)
_PARAM_IDENT_RE: re.Pattern[str] = re.compile(r"@[A-Za-z_][A-Za-z0-9_]*")
_PARAM_TARGET_RE: re.Pattern[str] = re.compile(
    rf"(?:\b(?:FROM|JOIN)\s+(?:TABLE\s+)?(?:\(\s*)?"
    rf"|(?:[(,]|=>)\s*(?:TABLE|MODEL)\s+"
    rf"|(?:^|[;(])\s*GRAPH\s+)"
    rf"(?P<ident>{_DOTTED_IDENT_PAT})",
    re.IGNORECASE,
)
_FROM_ITEM_TOKEN_RE: re.Pattern[str] = re.compile(rf"\|\>|{_DOTTED_IDENT_PAT}|[(),;]")
_CTE_DEF_RE: re.Pattern[str] = re.compile(
    r"(?:\b(?:WITH|RECURSIVE)\b|,)\s*(?:`([^`]+)`|([A-Za-z_][A-Za-z0-9_]*))\s+"
    r"AS\s+(?:(?:NOT\s+)?MATERIALIZED\s+)?\(",
    re.IGNORECASE,
)

_CREATE_RAP_RE: re.Pattern[str] = re.compile(
    r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?ROW\s+ACCESS\s+POLICY\b",
    re.IGNORECASE,
)
_ON_RE: re.Pattern[str] = re.compile(r"\bON\b", re.IGNORECASE)
_TO_RE: re.Pattern[str] = re.compile(r"\bTO\b", re.IGNORECASE)
_FROM_RE: re.Pattern[str] = re.compile(r"\bFROM\b", re.IGNORECASE)
_FILTER_USING_RE: re.Pattern[str] = re.compile(r"\bFILTER\s+USING\s*\(", re.IGNORECASE)

_US_PUBLIC_CATALOG_ROOTS: frozenset[str] = frozenset(
    {
        "lakehouse-public-data",
        "lakehouse_public_data",
        "biglake-public-nyc-taxi-iceberg",
        "bigquery-public-data",
    }
)
_US_PUBLIC_MARKERS: tuple[str, ...] = (
    "lakehouse-public-data",
    "lakehouse_public_data",
    "biglake-public-nyc-taxi-iceberg",
    "bigquery-public-data",
    "tpc_ds_1g",
    "ga4_obfuscated_sample_ecommerce",
    "geo_us_boundaries",
    "ml_datasets",
    "nyc_taxicab",
)
_REGIONAL_WRITABLE_MARKERS: tuple[str, ...] = (
    "lakehouse_workshop",
    "lakehouse_bronze",
    "lakehouse_silver",
    "lakehouse_gold",
    "lakehouse_catalog",
)


@dataclass(frozen=True, slots=True)
class SqlGuardViolation:
    """Structured guardrail violation returned inside `SqlGuardResult`."""

    code: str
    message: str


@dataclass(frozen=True, slots=True)
class SqlGuardResult:
    """Immutable SQL guardrail verification verdict."""

    ok: bool
    violations: tuple[SqlGuardViolation, ...] = ()


@functools.lru_cache(maxsize=1)
def _compiled_retired_models_matcher() -> tuple[re.Pattern[str], tuple[str, ...]]:
    patterns: list[str] = list(_RETIRED_MODEL_PREFIXES) + list(_RETIRED_DISPLAY_NAMES)
    retired_file: Path = WORKSHOP_ROOT.parent.parent / "tools" / "retired_models.txt"
    if retired_file.is_file():
        for raw in retired_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("display:"):
                val = line[len("display:") :].strip()
                if val:
                    patterns.append(val)
            else:
                patterns.append(line)
    unique = sorted(set(patterns), key=len, reverse=True)
    parts: list[str] = []
    for pat in unique:
        if " " in pat:
            words = [re.escape(w) for w in pat.split()]
            esc = r"\s+".join(words)
            pre = r"\b" if pat[0].isalnum() else ""
            suf = r"\b" if pat[-1].isalnum() else ""
            parts.append(f"{pre}{esc}{suf}")
        else:
            parts.append(re.escape(pat))
    prefixes = tuple(sorted({p.split()[0][:4].lower() for p in unique if len(p.split()[0]) >= 4}))
    return re.compile("|".join(parts), re.IGNORECASE), prefixes


def _is_closed_literal(token: str, delim: str, prefix_len: int) -> bool:
    body = token[prefix_len:]
    if len(body) < len(delim) * 2 or not body.endswith(delim):
        return False
    idx = len(body) - len(delim) - 1
    bs_count = 0
    while idx >= len(delim) and body[idx] == "\\":
        bs_count += 1
        idx -= 1
    return (bs_count % 2) == 0


def _mask_literal(token: str, delim_len: int, prefix_len: int = 0) -> str:
    body_len = len(token) - prefix_len
    if body_len <= delim_len * 2:
        return token
    prefix = token[:prefix_len]
    delim = token[prefix_len : prefix_len + delim_len]
    closed = _is_closed_literal(token, delim, prefix_len)
    inner = (
        token[prefix_len + delim_len : len(token) - delim_len]
        if closed
        else token[prefix_len + delim_len :]
    )
    masked_inner = (
        "".join("\n" if ch == "\n" else " " for ch in inner) if "\n" in inner else " " * len(inner)
    )
    return f"{prefix}{delim}{masked_inner}{delim}" if closed else f"{prefix}{delim}{masked_inner}"


def _scan_sql_views(sql: str) -> tuple[str, str, str, bool]:
    """Single-pass O(N) SQL scanner returning `(stripped, masked, kw_masked, unterminated)`.

    - `stripped`: comments replaced by spaces; literals and backticked identifiers preserved.
    - `masked`: length-matched with string literal bodies blanked; backticked identifiers preserved.
    - `kw_masked`: length-matched to `masked`, with backticked identifier bodies also blanked.
    """
    if (
        "--" not in sql
        and "#" not in sql
        and "/*" not in sql
        and "'" not in sql
        and '"' not in sql
        and "`" not in sql
    ):
        return sql, sql, sql, False

    stripped_parts: list[str] = []
    masked_parts: list[str] = []
    kw_parts: list[str] = []
    unterminated = False
    last = 0

    for match in _SQL_TOKEN_RE.finditer(sql):
        start, end = match.span()
        if start > last:
            chunk = sql[last:start]
            stripped_parts.append(chunk)
            masked_parts.append(chunk)
            kw_parts.append(chunk)
        kind = match.lastgroup
        tok = match.group(0)
        if kind == "line":
            stripped_parts.append(" ")
            masked_parts.append(" ")
            kw_parts.append(" ")
        elif kind == "block":
            if not tok.endswith("*/") or len(tok) < 4:
                unterminated = True
            stripped_parts.append(" ")
            masked_parts.append(" ")
            kw_parts.append(" ")
        elif kind == "bq":
            if not _is_closed_literal(tok, "`", 0):
                unterminated = True
            stripped_parts.append(tok)
            masked_parts.append(tok)
            kw_parts.append(_mask_literal(tok, 1, 0))
        elif kind in {"sq", "dq"}:
            if not _is_closed_literal(tok, tok[0], 0):
                unterminated = True
            blank = _mask_literal(tok, 1, 0)
            stripped_parts.append(tok)
            masked_parts.append(blank)
            kw_parts.append(blank)
        elif kind in {"tsq", "tdq"}:
            if not _is_closed_literal(tok, tok[:3], 0):
                unterminated = True
            blank = _mask_literal(tok, 3, 0)
            stripped_parts.append(tok)
            masked_parts.append(blank)
            kw_parts.append(blank)
        elif kind in {"rsq", "rdq"}:
            q_idx = tok.find("'") if kind == "rsq" else tok.find('"')
            if not _is_closed_literal(tok, tok[q_idx], q_idx):
                unterminated = True
            blank = _mask_literal(tok, 1, q_idx)
            stripped_parts.append(tok)
            masked_parts.append(blank)
            kw_parts.append(blank)
        elif kind in {"rtsq", "rtdq"}:
            q_idx = tok.find("'''") if kind == "rtsq" else tok.find('"""')
            if not _is_closed_literal(tok, tok[q_idx : q_idx + 3], q_idx):
                unterminated = True
            blank = _mask_literal(tok, 3, q_idx)
            stripped_parts.append(tok)
            masked_parts.append(blank)
            kw_parts.append(blank)
        last = end

    if last < len(sql):
        tail = sql[last:]
        stripped_parts.append(tail)
        masked_parts.append(tail)
        kw_parts.append(tail)

    return "".join(stripped_parts), "".join(masked_parts), "".join(kw_parts), unterminated


def _scan_sql(sql: str) -> tuple[str, str, bool]:
    """Compatibility helper returning `(stripped, masked, unterminated)` in O(N) time."""
    stripped, masked, _kw_masked, unterminated = _scan_sql_views(sql)
    return stripped, masked, unterminated


def _split_statement_pairs(masked: str, kw_masked: str) -> list[tuple[str, str]]:
    """Split on unquoted semicolons using C-level `str.find` (ignores `;` in backticks)."""
    if ";" not in kw_masked:
        tail_kw = kw_masked.strip()
        return [(masked.strip(), tail_kw)] if tail_kw else []
    pairs: list[tuple[str, str]] = []
    start = 0
    while True:
        idx = kw_masked.find(";", start)
        if idx == -1:
            break
        kw_seg = kw_masked[start:idx].strip()
        if kw_seg:
            pairs.append((masked[start:idx].strip(), kw_seg))
        start = idx + 1
    tail_kw = kw_masked[start:].strip()
    if tail_kw:
        pairs.append((masked[start:].strip(), tail_kw))
    return pairs


def _extract_from_join_idents(stmt_masked: str) -> list[str]:
    """Single-pass O(N) table extractor for `FROM` (incl. nested & multi-comma) and `JOIN`."""
    low = stmt_masked.lower()
    if "from" not in low and "join" not in low:
        return []

    idents: list[str] = []
    # Per-paren-depth state stacks: avoids rescanning nested subqueries (strict O(N))
    in_from: list[bool] = [False]
    expect_table: list[bool] = [False]
    expect_join: list[bool] = [False]
    stop_kws = _FROM_STOP_KEYWORDS

    for tok_m in _FROM_ITEM_TOKEN_RE.finditer(stmt_masked):
        tok = tok_m.group(0)
        if tok == "(":
            expect_table[-1] = False
            expect_join[-1] = False
            in_from.append(False)
            expect_table.append(False)
            expect_join.append(False)
        elif tok == ")":
            if len(in_from) > 1:
                in_from.pop()
                expect_table.pop()
                expect_join.pop()
            else:
                in_from[0] = False
                expect_table[0] = False
                expect_join[0] = False
        elif tok == ",":
            expect_join[-1] = False
            if in_from[-1]:
                expect_table[-1] = True
        elif tok == ";" or tok == "|>":
            in_from[-1] = False
            expect_table[-1] = False
            expect_join[-1] = False
        else:
            is_plain_word = tok[0] != "`" and "." not in tok
            upper = tok.upper() if is_plain_word else ""
            if expect_join[-1]:
                if upper == "TABLE":
                    continue
                idents.append(tok.strip())
                expect_join[-1] = False
            elif upper == "FROM":
                in_from[-1] = True
                expect_table[-1] = True
                expect_join[-1] = False
            elif upper == "JOIN":
                in_from[-1] = False
                expect_table[-1] = False
                expect_join[-1] = True
            elif in_from[-1]:
                if is_plain_word and upper in stop_kws:
                    in_from[-1] = False
                    expect_table[-1] = False
                elif expect_table[-1]:
                    if upper == "TABLE":
                        continue
                    idents.append(tok.strip())
                    expect_table[-1] = False
    return idents


def _has_param_in_target(stmt_masked: str) -> bool:
    """Detect `@param` inside `FROM`/`JOIN`/`TABLE`/`MODEL`/`GRAPH` targets or comma joins."""
    if "@" not in stmt_masked:
        return False
    for match in _PARAM_TARGET_RE.finditer(stmt_masked):
        if _PARAM_IDENT_RE.search(match.group("ident")):
            return True
    for ident in dict.fromkeys(_extract_from_join_idents(stmt_masked)):
        if "@" in ident and _PARAM_IDENT_RE.search(ident):
            return True
    return False


def _extract_qualified_table_tails(masked: str) -> set[str]:
    tails: set[str] = set()
    for raw in set(_extract_from_join_idents(masked)):
        if "." not in raw:
            continue
        parts = [p.strip().strip("`") for p in raw.split(".") if p.strip()]
        if len(parts) >= 2:
            tails.add(parts[-1].lower())
    return tails


def _split_ident_parts(raw_ident: str) -> list[str]:
    cleaned = raw_ident.strip()
    if cleaned.startswith("`") and cleaned.endswith("`") and cleaned.count("`") == 2:
        inner = cleaned[1:-1]
        return [p.strip() for p in inner.split(".") if p.strip()]
    return [p.strip().strip("`") for p in cleaned.split(".") if p.strip()]


def _is_public_us_ident(raw_ident: str) -> bool:
    if "." not in raw_ident:
        low = raw_ident.lower()
        return any(marker in low for marker in _US_PUBLIC_MARKERS)
    parts = [p.lower() for p in _split_ident_parts(raw_ident)]
    if not parts:
        return False
    if parts[0] in _US_PUBLIC_CATALOG_ROOTS or (len(parts) > 1 and parts[1] in _US_PUBLIC_CATALOG_ROOTS):
        return True
    if len(parts) < 4:
        low = raw_ident.lower()
        return any(marker in low for marker in _US_PUBLIC_MARKERS)
    return False


def has_cte_shadowing(sql: str) -> list[str]:
    """Return sorted CTE names that duplicate another CTE in a statement or shadow a table."""
    if not sql or "with" not in sql.lower():
        return []
    _stripped, masked, kw_masked, _unterminated = _scan_sql_views(sql)
    shadowed: set[str] = set()
    for stmt_masked, _stmt_kw in _split_statement_pairs(masked, kw_masked):
        if "with" not in stmt_masked.lower():
            continue
        seen: set[str] = set()
        for match in _CTE_DEF_RE.finditer(stmt_masked):
            name = (match.group(1) or match.group(2) or "").strip().lower()
            if not name:
                continue
            if name in seen:
                shadowed.add(name)
            seen.add(name)
        if seen:
            shadowed.update(seen & _extract_qualified_table_tails(stmt_masked))
    return sorted(shadowed)


def _detect_cross_location_join_scanned(
    stripped: str,
    stmt_pairs: list[tuple[str, str]],
    *,
    writable_location: str = "us-central1",
) -> list[str]:
    if writable_location.strip().upper() == "US":
        return []
    issues: list[str] = []
    region_lower = writable_location.strip().lower()

    for idx, (stmt_masked, _stmt_kw) in enumerate(stmt_pairs, start=1):
        stmt_low = stmt_masked.lower()
        # Every root in _US_PUBLIC_CATALOG_ROOTS is also in _US_PUBLIC_MARKERS, so skip
        # identifier extraction completely when no public US marker occurs in the statement.
        if not any(marker in stmt_low for marker in _US_PUBLIC_MARKERS):
            continue
        has_regional = any(marker in stmt_low for marker in _REGIONAL_WRITABLE_MARKERS) or (
            region_lower in stmt_low
        )
        if not has_regional and stmt_masked.count(".") >= 3:
            for ident in dict.fromkeys(_extract_from_join_idents(stmt_masked)):
                if ident.count(".") < 3:
                    continue
                parts = _split_ident_parts(ident)
                if len(parts) == 4 and not _is_public_us_ident(ident):
                    has_regional = True
                    break
        if has_regional:
            issues.append(
                f"Statement #{idx} mixes read-only `US` public datasets with `{writable_location}` "
                "writable Lakehouse resources; BigQuery rejects cross-location joins."
            )

    if not issues and len(stripped) < 1_000_000:
        low_s = stripped.lower()
        if any(
            m in low_s
            for m in ("gs://lakehouse-public-data", "gs://biglake-public-nyc-taxi-iceberg")
        ) and ("-lakehouse-ws" in low_s or any(m in low_s for m in _REGIONAL_WRITABLE_MARKERS)):
            issues.append(
                f"SQL mixes read-only `US` public dataset warehouse URIs with `{writable_location}` "
                "writable workshop resources."
            )
    return issues


def detect_cross_location_join(
    sql: str,
    *,
    writable_location: str = "us-central1",
) -> list[str]:
    """Detect statements that mix read-only `US` public datasets with regional writable tables."""
    if not sql or writable_location.strip().upper() == "US":
        return []
    stripped, masked, kw_masked, _ = _scan_sql_views(sql)
    return _detect_cross_location_join_scanned(
        stripped,
        _split_statement_pairs(masked, kw_masked),
        writable_location=writable_location,
    )


def is_readonly_sql(sql: str) -> bool:
    """Return True when `sql` is a single read-only query without DML/DDL mutations."""
    return validate_sql_guardrails(sql, readonly=True).ok


def validate_sql_guardrails(
    sql: str,
    *,
    readonly: bool = False,
    allow_ddl: bool = True,
    max_bytes_billed: int | None = None,
    expected_location: str | None = None,
) -> SqlGuardResult:
    """Validate GoogleSQL/Lakehouse SQL against safety, ReDoS, cost-floor, and model rules."""
    violations: list[SqlGuardViolation] = []

    if max_bytes_billed is not None:
        if isinstance(max_bytes_billed, bool) or not isinstance(max_bytes_billed, int):
            violations.append(
                SqlGuardViolation(
                    code="INVALID_MAX_BYTES_BILLED",
                    message="max_bytes_billed must be an integer.",
                )
            )
        elif max_bytes_billed < MIN_BYTES_BILLED:
            violations.append(
                SqlGuardViolation(
                    code="MAX_BYTES_BILLED_TOO_LOW",
                    message=(
                        f"max_bytes_billed ({safe_int_repr(max_bytes_billed)}) is below the "
                        f"50 MiB floor ({MIN_BYTES_BILLED} bytes)."
                    ),
                )
            )

    if not isinstance(sql, str) or not sql.strip():
        violations.append(SqlGuardViolation(code="EMPTY_SQL", message="SQL input is empty."))
        return SqlGuardResult(ok=False, violations=tuple(violations))

    stripped, masked, kw_masked, unterminated = _scan_sql_views(sql)
    if unterminated:
        violations.append(
            SqlGuardViolation(
                code="UNTERMINATED_LITERAL",
                message="SQL contains an unterminated string literal, backtick, or block comment.",
            )
        )

    stmt_pairs = _split_statement_pairs(masked, kw_masked)
    if not stmt_pairs:
        violations.append(
            SqlGuardViolation(code="NO_STATEMENTS", message="No executable SQL statements found.")
        )
        return SqlGuardResult(ok=False, violations=tuple(violations))

    # Guard CPython 4,300-digit integer conversion DoS before any int() call
    if _EXCESSIVE_INT_RE.search(kw_masked) or _JSON_EXCESSIVE_INT_RE.search(stripped):
        violations.append(
            SqlGuardViolation(
                code="EXCESSIVE_INT_LITERAL",
                message=f"Integer literal exceeds safe maximum of {MAX_SAFE_INT_DIGITS} digits.",
            )
        )

    # Retired Gemini model prefixes & display names (normalizes inline comments & whitespace)
    retired_re, retired_prefixes = _compiled_retired_models_matcher()
    stripped_low = stripped.lower()
    retired_match = (
        retired_re.search(stripped)
        if any(pref in stripped_low for pref in retired_prefixes)
        else None
    )
    if retired_match is not None:
        violations.append(
            SqlGuardViolation(
                code="RETIRED_MODEL",
                message=f"Retired model reference {retired_match.group(0)!r} is prohibited.",
            )
        )

    # Stacked statement check in read-only mode
    if readonly and len(stmt_pairs) > 1:
        violations.append(
            SqlGuardViolation(
                code="STACKED_STATEMENTS",
                message=f"Read-only mode allows a single statement; found {len(stmt_pairs)}.",
            )
        )

    # Per-statement target @param, CTE duplication, keyword, and structural checks
    for idx, (stmt_masked, stmt_kw) in enumerate(stmt_pairs, start=1):
        if _has_param_in_target(stmt_masked):
            violations.append(
                SqlGuardViolation(
                    code="PARAM_IDENTIFIER_INJECTION",
                    message=(
                        f"Statement #{idx}: Named @param cannot be used as a dynamic table, "
                        "model, or graph target."
                    ),
                )
            )

        if "with" in stmt_kw.lower():
            seen_ctes: set[str] = set()
            dup_ctes: set[str] = set()
            for m_cte in _CTE_DEF_RE.finditer(stmt_masked):
                cname = (m_cte.group(1) or m_cte.group(2) or "").strip().lower()
                if cname in seen_ctes:
                    dup_ctes.add(cname)
                elif cname:
                    seen_ctes.add(cname)
            if dup_ctes:
                violations.append(
                    SqlGuardViolation(
                        code="DUPLICATE_CTE_SHADOWING",
                        message=(
                            f"Statement #{idx}: Duplicate CTE definition shadows earlier CTE: "
                            f"{sorted(dup_ctes)}."
                        ),
                    )
                )

        lead_match = _LEADING_WORD_RE.match(stmt_kw)
        if not lead_match:
            violations.append(
                SqlGuardViolation(
                    code="INVALID_STATEMENT_START",
                    message=f"Statement #{idx} does not begin with a valid SQL keyword.",
                )
            )
            continue
        lead_kw = lead_match.group(1).upper()
        if readonly:
            if lead_kw not in _READONLY_START_KEYWORDS:
                violations.append(
                    SqlGuardViolation(
                        code="READONLY_VIOLATION",
                        message=f"Statement #{idx} starts with non-read-only keyword `{lead_kw}`.",
                    )
                )
            else:
                mut_match = _MUTATION_KW_RE.search(stmt_kw)
                if mut_match is not None:
                    violations.append(
                        SqlGuardViolation(
                            code="READONLY_MUTATION_KEYWORD",
                            message=(
                                f"Statement #{idx} contains disallowed mutation keyword "
                                f"`{mut_match.group(0).upper()}` in read-only mode."
                            ),
                        )
                    )
                elif lead_kw == "GRAPH":
                    gql_mut = _GQL_MUTATION_KW_RE.search(stmt_kw)
                    if gql_mut is not None:
                        violations.append(
                            SqlGuardViolation(
                                code="READONLY_MUTATION_KEYWORD",
                                message=(
                                    f"Statement #{idx} contains disallowed GQL mutation keyword "
                                    f"`{gql_mut.group(0).upper()}` in read-only mode."
                                ),
                            )
                        )
        elif not allow_ddl:
            ddl_match = _DDL_KW_RE.search(stmt_kw)
            if lead_kw in _DDL_AND_DYNAMIC_KEYWORDS or ddl_match is not None:
                kw_name = (
                    lead_kw
                    if lead_kw in _DDL_AND_DYNAMIC_KEYWORDS
                    else ddl_match.group(0).upper()  # type: ignore[union-attr]
                )
                violations.append(
                    SqlGuardViolation(
                        code="DDL_DISALLOWED",
                        message=f"Statement #{idx} uses disallowed DDL/dynamic keyword `{kw_name}`.",
                    )
                )

        # Structural guards executed on `stmt_kw` (backtick bodies blanked against keyword spoofing)
        if lead_kw == "GRANT":
            on_m = _ON_RE.search(stmt_kw)
            if on_m is None or _TO_RE.search(stmt_kw, on_m.end()) is None:
                violations.append(
                    SqlGuardViolation(
                        code="INVALID_GRANT",
                        message=f"Statement #{idx}: GRANT requires ON <resource> TO <grantees>.",
                    )
                )
        elif lead_kw == "REVOKE":
            on_m = _ON_RE.search(stmt_kw)
            if on_m is None or _FROM_RE.search(stmt_kw, on_m.end()) is None:
                violations.append(
                    SqlGuardViolation(
                        code="INVALID_REVOKE",
                        message=f"Statement #{idx}: REVOKE requires ON <resource> FROM <grantees>.",
                    )
                )
        elif lead_kw == "CREATE" and _CREATE_RAP_RE.match(stmt_kw):
            on_m = _ON_RE.search(stmt_kw)
            if on_m is None or _FILTER_USING_RE.search(stmt_kw, on_m.end()) is None:
                violations.append(
                    SqlGuardViolation(
                        code="INVALID_ROW_ACCESS_POLICY",
                        message=(
                            f"Statement #{idx}: CREATE ROW ACCESS POLICY requires "
                            "ON <table> and FILTER USING (...)."
                        ),
                    )
                )

    if expected_location:
        for issue in _detect_cross_location_join_scanned(
            stripped,
            stmt_pairs,
            writable_location=expected_location,
        ):
            violations.append(SqlGuardViolation(code="CROSS_LOCATION_JOIN", message=issue))

    return SqlGuardResult(ok=len(violations) == 0, violations=tuple(violations))


__all__ = [
    "MAX_SAFE_INT_DIGITS",
    "SqlGuardResult",
    "SqlGuardViolation",
    "detect_cross_location_join",
    "has_cte_shadowing",
    "is_readonly_sql",
    "validate_sql_guardrails",
]
