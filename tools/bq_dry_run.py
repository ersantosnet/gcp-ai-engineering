#!/usr/bin/env python3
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
"""GoogleSQL, BQML, BigQuery AI & ISO GQL Validator + Optional Live BigQuery Dry-Run Runner.

Provides:
1. Deterministic offline statement parsing (including triple-quoted Python UDF strings,
   `\\r` line endings, `#` / `--` / `/* ... */` comments, compound `BEGIN ... END` blocks,
   and GoogleSQL pipe syntax `|>`), balanced-delimiter/quote checking, dynamic retired-model
   enforcement (`tools/retired_models.txt`), and BigQuery AI / GQL syntax & signature
   guardrail validation (`validate_sql_text`, `validate_sql_file`).
2. Optional live BigQuery dry-run (`QueryJobConfig(dry_run=True, use_query_cache=False)`)
   when `--project` is passed, with template placeholder rendering (`render_sql_placeholders`)
   and script-scoped DDL dependency tracking (`dry_run_sql_statements`).
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"
DEFAULT_RETIRED_MODELS_FILE = REPO_ROOT / "tools" / "retired_models.txt"

VALID_START_KEYWORDS = {
    "SELECT",
    "WITH",
    "CREATE",
    "ALTER",
    "DROP",
    "INSERT",
    "UPDATE",
    "DELETE",
    "MERGE",
    "TRUNCATE",
    "DECLARE",
    "SET",
    "CALL",
    "EXECUTE",
    "EXPORT",
    "LOAD",
    "ASSERT",
    "BEGIN",
    "END",
    "IF",
    "ELSE",
    "ELSEIF",
    "WHILE",
    "LOOP",
    "FOR",
    "REPEAT",
    "RETURN",
    "RAISE",
    "EXCEPTION",
    "COMMIT",
    "ROLLBACK",
    "GRAPH",
    "FROM",
    "TABLE",
    "MATCH",
    "GRANT",
    "REVOKE",
}

_DDL_CREATE_RE = re.compile(
    r"^\s*CREATE\s+"
    r"(?:OR\s+REPLACE\s+)?"
    r"(?P<modifiers>(?:(?:TEMP|TEMPORARY|EXTERNAL|MATERIALIZED|SNAPSHOT|PUBLIC|PRIVATE)\s+)*)"
    r"(?P<kind>ROW\s+ACCESS\s+POLICY|TABLE\s+FUNCTION|AGGREGATE\s+FUNCTION|VECTOR\s+INDEX|AI\s+INDEX|SEARCH\s+INDEX|PROPERTY\s+GRAPH|TABLE|VIEW|MODEL|FUNCTION|PROCEDURE|SCHEMA)\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?P<name>(?:`[^`]+`|[A-Za-z_][A-Za-z0-9_]*)(?:\s*\.\s*(?:`[^`]+`|[A-Za-z_][A-Za-z0-9_]*)){0,3})"
    r"(?!\s*\.\s*(?:`|[A-Za-z0-9_])|[A-Za-z0-9_-])",
    flags=re.IGNORECASE,
)

_CREATE_ROW_ACCESS_POLICY_RE = re.compile(
    r"^(?:\s*\()*\s*CREATE\s+(?:OR\s+REPLACE\s+)?ROW\s+ACCESS\s+POLICY\b",
    flags=re.IGNORECASE,
)
_SQL_ON_RE = re.compile(r"\bON\b", flags=re.IGNORECASE)
_SQL_TO_RE = re.compile(r"\bTO\b", flags=re.IGNORECASE)
_SQL_FROM_RE = re.compile(r"\bFROM\b", flags=re.IGNORECASE)
_SQL_FILTER_USING_RE = re.compile(r"\bFILTER\s+USING\s*\(", flags=re.IGNORECASE)

_DEFAULT_CONN_RE = re.compile(
    r"\bconnection_id\s*=>\s*(?:[rR])?(?:'''\s*DEFAULT\s*'''|\"\"\"\s*DEFAULT\s*\"\"\"|'\s*DEFAULT\s*'|\"\s*DEFAULT\s*\")",
    flags=re.IGNORECASE,
)
_GQL_WHERE_EXISTS_RE = re.compile(r"\bWHERE\s+EXISTS\s*\{", flags=re.IGNORECASE)
_NAMED_ARG_PREFIX_RE = re.compile(r"\s*[A-Za-z_][A-Za-z0-9_]*\s*=>")
_LEADING_SQL_KEYWORD_RE = re.compile(r"^(?:\s*\()*\s*([A-Za-z_]+)")
_BQ_404_RESOURCE_RE = re.compile(
    r"\b(?:row\s+access\s+policy|table|view|model|routine|function|procedure|dataset|schema|catalog|namespace|index|graph)"
    r"(?:\s+not\s+found\s*:\s*|:?\s+)"
    r"(?P<raw>(?:`[^`]+`|'[^']+'|\"[^\"]+\"|[A-Za-z0-9_-]+)"
    r"(?:(?:\s*\.\s*|:)(?:`[^`]+`|'[^']+'|\"[^\"]+\"|[A-Za-z0-9_-]+))*)",
    flags=re.IGNORECASE,
)
_BQ_400_FUNCTION_NOT_FOUND_RE = re.compile(
    r"\b(?:table[- ]valued\s+)?(?:function|table\s+function|procedure|routine)\s+not\s+found\s*:\s*"
    r"(?P<raw>(?:`[^`]+`|'[^']+'|\"[^\"]+\"|[A-Za-z0-9_-]+)"
    r"(?:(?:\s*\.\s*|:)(?:`[^`]+`|'[^']+'|\"[^\"]+\"|[A-Za-z0-9_-]+))*)",
    flags=re.IGNORECASE,
)
_ROUTINE_DDL_KINDS = frozenset({"FUNCTION", "TABLE FUNCTION", "AGGREGATE FUNCTION", "PROCEDURE"})


class _FallbackQueryJobConfig:
    """Minimal QueryJobConfig stand-in when a mock client is injected without google-cloud-bigquery."""

    __slots__ = ("dry_run", "use_query_cache")

    def __init__(self, dry_run: bool = True, use_query_cache: bool = False) -> None:
        self.dry_run = dry_run
        self.use_query_cache = use_query_cache

    def __repr__(self) -> str:
        return (
            f"_FallbackQueryJobConfig(dry_run={self.dry_run!r}, "
            f"use_query_cache={self.use_query_cache!r})"
        )


def _load_retired_sql_models(
    patterns_file: Path = DEFAULT_RETIRED_MODELS_FILE,
) -> tuple[str, ...]:
    """Load retired model ID prefixes from `tools/retired_models.txt` (excluding `display:` lines)."""
    models: list[str] = []
    seen: set[str] = set()
    for raw in patterns_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.lower().startswith("display:"):
            continue
        if line not in seen:
            seen.add(line)
            models.append(line)
    return tuple(models)


RETIRED_SQL_MODELS: tuple[str, ...] = _load_retired_sql_models()


def strip_sql_comments(sql: str) -> str:
    """Remove `--`, `#`, and `/* ... */` comments outside single/double/triple-quoted and backtick literals.

    Preserves `\\n` and `\\r` line terminators after single-line comments and emits a space for
    block comments so adjacent tokens never merge.
    """
    out: list[str] = []
    i = 0
    n = len(sql)
    quote_mode: str | None = None

    while i < n:
        ch = sql[i]
        if quote_mode is not None:
            if ch == "\\":
                out.append(ch)
                if i + 1 < n:
                    out.append(sql[i + 1])
                i += 2
                continue
            if len(quote_mode) == 3:
                if sql.startswith(quote_mode, i):
                    out.append(quote_mode)
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                out.append(ch)
                quote_mode = None
                i += 1
                continue
            out.append(ch)
            i += 1
            continue

        nxt = sql[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            while i < n and sql[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "#":
            while i < n and sql[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i = i + 2 if i + 1 < n else n
            out.append(" ")
            continue
        if sql.startswith("'''", i):
            out.append("'''")
            quote_mode = "'''"
            i += 3
            continue
        if sql.startswith('"""', i):
            out.append('"""')
            quote_mode = '"""'
            i += 3
            continue
        if ch in ("'", '"', "`"):
            out.append(ch)
            quote_mode = ch
            i += 1
            continue
        out.append(ch)
        i += 1

    return "".join(out)


def _peek_next_word(text: str, pos: int) -> str:
    """Return the next ASCII identifier word after whitespace starting at `pos`, or empty string."""
    n = len(text)
    k = pos
    while k < n and text[k].isspace():
        k += 1
    if k >= n or not (text[k].isalpha() or text[k] == "_"):
        return ""
    start = k
    while k < n and (text[k].isalnum() or text[k] == "_"):
        k += 1
    return text[start:k].upper()


def split_sql_statements(sql: str) -> list[str]:
    """Split stripped SQL into semicolon-delimited statements outside strings, backticks, and `BEGIN ... END` blocks."""
    cleaned = strip_sql_comments(sql)
    stmts: list[str] = []
    buf: list[str] = []
    quote_mode: str | None = None
    block_stack: list[str] = []
    prev_word_upper = ""
    i = 0
    n = len(cleaned)

    while i < n:
        ch = cleaned[i]
        if quote_mode is not None:
            if ch == "\\":
                buf.append(ch)
                if i + 1 < n:
                    buf.append(cleaned[i + 1])
                i += 2
                continue
            if len(quote_mode) == 3:
                if cleaned.startswith(quote_mode, i):
                    buf.append(quote_mode)
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                buf.append(ch)
                quote_mode = None
                i += 1
                continue
            buf.append(ch)
            i += 1
            continue

        if cleaned.startswith("'''", i):
            buf.append("'''")
            quote_mode = "'''"
            prev_word_upper = ""
            i += 3
            continue
        if cleaned.startswith('"""', i):
            buf.append('"""')
            quote_mode = '"""'
            prev_word_upper = ""
            i += 3
            continue
        if ch in ("'", '"', "`"):
            buf.append(ch)
            quote_mode = ch
            prev_word_upper = ""
            i += 1
            continue

        if ch == ";" and not block_stack:
            stmt = "".join(buf).strip()
            if stmt:
                stmts.append(stmt)
            buf = []
            prev_word_upper = ""
            i += 1
            continue

        if ch.isalpha() or ch == "_":
            prev_char = cleaned[i - 1] if i > 0 else ""
            j = i + 1
            while j < n and (cleaned[j].isalnum() or cleaned[j] == "_"):
                j += 1
            word = cleaned[i:j]
            word_upper = word.upper()
            is_member_access = prev_char == "."
            if not is_member_access:
                if word_upper == "BEGIN":
                    if _peek_next_word(cleaned, j) != "TRANSACTION":
                        block_stack.append("BEGIN")
                elif word_upper == "CASE" and block_stack and prev_word_upper != "END":
                    block_stack.append("CASE")
                elif word_upper == "END":
                    next_word = _peek_next_word(cleaned, j)
                    if next_word in ("IF", "LOOP", "WHILE", "FOR", "REPEAT"):
                        pass
                    elif next_word == "CASE":
                        if block_stack and block_stack[-1] == "CASE":
                            block_stack.pop()
                    elif block_stack:
                        block_stack.pop()
            buf.append(word)
            prev_word_upper = word_upper
            i = j
            continue

        if not ch.isspace():
            prev_word_upper = ""
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def check_balanced_delimiters(stmt: str, label: str) -> list[str]:
    """Verify balanced parentheses and closed single/double/triple/backtick quotes in a statement."""
    errors: list[str] = []
    depth = 0
    quote_mode: str | None = None
    i = 0
    n = len(stmt)

    while i < n:
        ch = stmt[i]
        if quote_mode is not None:
            if ch == "\\":
                i += 2
                continue
            if len(quote_mode) == 3:
                if stmt.startswith(quote_mode, i):
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                quote_mode = None
                i += 1
                continue
            i += 1
            continue

        if stmt.startswith("'''", i):
            quote_mode = "'''"
            i += 3
            continue
        if stmt.startswith('"""', i):
            quote_mode = '"""'
            i += 3
            continue
        if ch in ("'", '"', "`"):
            quote_mode = ch
            i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                errors.append(f"{label}: Unmatched closing ')' in statement: {stmt[:80]}...")
                break
        i += 1

    if quote_mode is not None:
        errors.append(f"{label}: Unclosed string or identifier quote in statement: {stmt[:80]}...")
    if depth != 0:
        errors.append(f"{label}: Unbalanced parentheses (net depth={depth}) in statement: {stmt[:80]}...")
    return errors


def _has_invalid_two_arg_ai_call(cleaned_sql: str) -> bool:
    """Return True iff `cleaned_sql` contains an `AI.IF(...)` or `AI.SCORE(...)` call with a positional 2nd+ arg.

    Runs in single-pass O(N) time outside string/backtick literals while tracking nested `()`, `[]`,
    and `{}` delimiters so array literals like `embeddings => [0.1, 0.2]`, triple-quoted prompts,
    backtick identifiers, and function expressions like `TRIM(col)` are handled cleanly.
    """
    quote_mode: str | None = None
    delim_stack: list[tuple[str, bool]] = []
    closing_to_opener = {")": "(", "]": "[", "}": "{"}
    t0 = t1 = t2 = ""
    i = 0
    n = len(cleaned_sql)

    while i < n:
        ch = cleaned_sql[i]
        if quote_mode is not None:
            if ch == "\\":
                i += 2
                continue
            if len(quote_mode) == 3:
                if cleaned_sql.startswith(quote_mode, i):
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                quote_mode = None
                i += 1
                continue
            i += 1
            continue

        if cleaned_sql.startswith("'''", i):
            quote_mode = "'''"
            t0 = t1 = t2 = ""
            i += 3
            continue
        if cleaned_sql.startswith('"""', i):
            quote_mode = '"""'
            t0 = t1 = t2 = ""
            i += 3
            continue
        if ch in ("'", '"', "`"):
            quote_mode = ch
            t0 = t1 = t2 = ""
            i += 1
            continue

        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (cleaned_sql[j].isalnum() or cleaned_sql[j] == "_"):
                j += 1
            word = cleaned_sql[i:j].upper()
            tok = f".{word}" if t2 == "." and word == "AI" else word
            t0, t1, t2 = t1, t2, tok
            i = j
            continue

        if ch == ".":
            t0, t1, t2 = t1, t2, "."
            i += 1
            continue

        if ch == "(":
            is_ai_call = t0 == "AI" and t1 == "." and t2 in ("IF", "SCORE")
            delim_stack.append(("(", is_ai_call))
            t0 = t1 = t2 = ""
            i += 1
            continue

        if ch in ("[", "{"):
            delim_stack.append((ch, False))
            t0 = t1 = t2 = ""
            i += 1
            continue

        if ch == ",":
            t0 = t1 = t2 = ""
            if delim_stack and delim_stack[-1] == ("(", True):
                if not _NAMED_ARG_PREFIX_RE.match(cleaned_sql, i + 1):
                    return True
            i += 1
            continue

        if ch in closing_to_opener:
            t0 = t1 = t2 = ""
            expected_opener = closing_to_opener[ch]
            if delim_stack and delim_stack[-1][0] == expected_opener:
                delim_stack.pop()
            i += 1
            continue

        if not ch.isspace():
            t0 = t1 = t2 = ""
        i += 1

    return False


def _mask_sql_literals(cleaned_stmt: str) -> str:
    """Replace single/double/triple-quoted literals and backtick identifiers with spaces in O(N) time."""
    out: list[str] = []
    quote_mode: str | None = None
    i = 0
    n = len(cleaned_stmt)
    while i < n:
        ch = cleaned_stmt[i]
        if quote_mode is not None:
            if ch == "\\":
                i += 2
                continue
            if len(quote_mode) == 3:
                if cleaned_stmt.startswith(quote_mode, i):
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                quote_mode = None
                i += 1
                continue
            i += 1
            continue
        if cleaned_stmt.startswith("'''", i):
            quote_mode = "'''"
            out.append(" ")
            i += 3
            continue
        if cleaned_stmt.startswith('"""', i):
            quote_mode = '"""'
            out.append(" ")
            i += 3
            continue
        if ch in ("'", '"', "`"):
            quote_mode = ch
            out.append(" ")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def validate_sql_text(sql_text: str, label: str = "<sql>") -> list[str]:
    """Validate GoogleSQL / BQML / GQL statements and return a list of error strings (empty if valid)."""
    errors: list[str] = []
    cleaned = strip_sql_comments(sql_text)
    stmts = split_sql_statements(sql_text)
    if not stmts:
        errors.append(f"{label}: No executable SQL/GQL statements found.")
        return errors

    if _DEFAULT_CONN_RE.search(cleaned):
        errors.append(
            f"{label}: Prohibited `connection_id => 'DEFAULT'` found; omit connection_id for default connection."
        )

    sql_lower = sql_text.lower()
    for retired in RETIRED_SQL_MODELS:
        if retired.lower() in sql_lower:
            errors.append(f"{label}: Retired model `{retired}` found in SQL.")

    if _has_invalid_two_arg_ai_call(cleaned):
        errors.append(
            f"{label}: Invalid 2-argument AI.IF/AI.SCORE call; wrap prompt parts in a single STRUCT `((...))`."
        )

    if _GQL_WHERE_EXISTS_RE.search(cleaned):
        errors.append(f"{label}: Prohibited `WHERE EXISTS {{` in GQL; use `FILTER EXISTS`.")

    for idx, stmt in enumerate(stmts, start=1):
        stmt_label = f"{label}[stmt #{idx}]"
        errors.extend(check_balanced_delimiters(stmt, stmt_label))
        first_token_match = _LEADING_SQL_KEYWORD_RE.match(stmt)
        if not first_token_match:
            errors.append(f"{stmt_label}: Statement does not begin with a SQL/GQL keyword: {stmt[:60]!r}")
        else:
            kw = first_token_match.group(1).upper()
            if kw not in VALID_START_KEYWORDS:
                errors.append(f"{stmt_label}: Unexpected leading keyword `{kw}` in: {stmt[:60]!r}")
            elif kw == "GRANT":
                masked = _mask_sql_literals(stmt)
                on_match = _SQL_ON_RE.search(masked)
                if on_match is None or _SQL_TO_RE.search(masked, on_match.end()) is None:
                    errors.append(
                        f"{stmt_label}: Invalid GRANT statement: expected ON <resource> TO <grantees>"
                    )
            elif kw == "REVOKE":
                masked = _mask_sql_literals(stmt)
                on_match = _SQL_ON_RE.search(masked)
                if on_match is None or _SQL_FROM_RE.search(masked, on_match.end()) is None:
                    errors.append(
                        f"{stmt_label}: Invalid REVOKE statement: expected ON <resource> FROM <grantees>"
                    )
            elif kw == "CREATE" and _CREATE_ROW_ACCESS_POLICY_RE.match(stmt):
                masked = _mask_sql_literals(stmt)
                on_match = _SQL_ON_RE.search(masked)
                if on_match is None or _SQL_FILTER_USING_RE.search(masked, on_match.end()) is None:
                    errors.append(
                        f"{stmt_label}: Invalid CREATE ROW ACCESS POLICY statement: expected ON <table> and FILTER USING (...)"
                    )

    return errors


def validate_sql_file(sql_path: Path) -> tuple[int, list[str]]:
    """Validate a `.sql` file and return `(statement_count, errors)`."""
    if not sql_path.exists():
        return 0, [f"{sql_path}: File does not exist"]
    text = sql_path.read_text(encoding="utf-8")
    stmts = split_sql_statements(text)
    errors = validate_sql_text(text, str(sql_path))
    return len(stmts), errors


def render_sql_placeholders(
    sql: str,
    *,
    project: str,
    location: str = "US",
    dataset: str = "bq_ai_workshop",
    connection: str = "bq_ai_conn",
    bucket: str | None = None,
    catalog: str = "lakehouse_catalog",
    region: str | None = None,
    iceberg_namespace: str = "medallion",
) -> str:
    """Substitute workshop SQL template placeholders prior to live BigQuery dry-run."""
    resolved_bucket = bucket if bucket else f"{project}-bq-ai-workshop"
    resolved_region = region if region else location
    replacements = (
        ("${PROJECT_ID}", project),
        ("<PROJECT_ID>", project),
        ("${BQ_LOCATION}", location),
        ("<BQ_LOCATION>", location),
        ("${BQ_REGION}", resolved_region),
        ("<BQ_REGION>", resolved_region),
        ("${BQ_DATASET}", dataset),
        ("<BQ_DATASET>", dataset),
        ("${BQ_CONNECTION}", connection),
        ("<BQ_CONNECTION>", connection),
        ("${LAKEHOUSE_CATALOG}", catalog),
        ("<LAKEHOUSE_CATALOG>", catalog),
        ("${ICEBERG_NAMESPACE}", iceberg_namespace),
        ("<ICEBERG_NAMESPACE>", iceberg_namespace),
        ("${GCS_BUCKET}", resolved_bucket),
        ("<GCS_BUCKET>", resolved_bucket),
    )
    rendered = sql
    for token, value in replacements:
        rendered = rendered.replace(token, value)
    return rendered


def _extract_created_object_kind_and_identifiers(
    stmt: str,
    *,
    project: str,
    dataset: str,
) -> tuple[str | None, set[str]]:
    """Extract normalized DDL kind and object identifiers declared by a `CREATE ...` statement."""
    cleaned_stmt = strip_sql_comments(stmt)
    match = _DDL_CREATE_RE.match(cleaned_stmt)
    if not match:
        return None, set()

    modifiers = " ".join(match.group("modifiers").upper().split())
    kind = " ".join(match.group("kind").upper().split())
    raw_name = match.group("name").replace("`", "")
    parts = [part.strip().lower() for part in raw_name.split(".")]
    if not parts or any(not part for part in parts):
        return None, set()
    if any(":" in part for part in parts):
        if raw_name.count(":") != 1 or ":" not in parts[0]:
            return None, set()
        proj_part, second_part = (seg.strip() for seg in parts[0].split(":", 1))
        if not proj_part or not second_part:
            return None, set()
        parts = [proj_part, second_part, *parts[1:]]
    if len(parts) > 4:
        return None, set()

    proj_lower = project.lower()
    ds_lower = dataset.lower()
    identifiers: set[str] = set()

    if len(parts) == 4:
        p, c, n, t = parts
        identifiers.update({f"{p}.{c}.{n}.{t}", f"{p}:{c}.{n}.{t}"})
        if p == proj_lower:
            identifiers.add(f"{c}.{n}.{t}")
    elif len(parts) == 3:
        p, d, o = parts
        identifiers.update({f"{p}.{d}.{o}", f"{p}:{d}.{o}"})
        if p == proj_lower:
            identifiers.add(f"{d}.{o}")
    elif len(parts) == 2:
        d, o = parts
        identifiers.update({f"{proj_lower}.{d}.{o}", f"{proj_lower}:{d}.{o}", f"{d}.{o}"})
    elif len(parts) == 1:
        o = parts[0]
        if kind == "SCHEMA":
            identifiers.update({o, f"{proj_lower}.{o}", f"{proj_lower}:{o}"})
        elif kind == "ROW ACCESS POLICY":
            identifiers.add(o)
        elif "TEMP" in modifiers or "TEMPORARY" in modifiers or "INDEX" in kind:
            identifiers.add(o)
        else:
            identifiers.update({o, f"{ds_lower}.{o}", f"{proj_lower}.{ds_lower}.{o}", f"{proj_lower}:{ds_lower}.{o}"})

    return kind, identifiers


def _extract_created_object_identifiers(
    stmt: str,
    *,
    project: str,
    dataset: str,
) -> set[str]:
    """Extract normalized identifiers declared by a `CREATE ...` DDL statement."""
    _, identifiers = _extract_created_object_kind_and_identifiers(
        stmt,
        project=project,
        dataset=dataset,
    )
    return identifiers


def _classify_bq_error(exc: BaseException) -> int | None:
    """Return HTTP status code (e.g., 400, 403, 404) for a BigQuery client exception when detectable."""
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val

    cls_names = {cls.__name__.lower() for cls in type(exc).__mro__}
    if "notfound" in cls_names:
        return 404
    if "badrequest" in cls_names:
        return 400
    if "forbidden" in cls_names or "permissiondenied" in cls_names:
        return 403

    msg = str(exc)
    code_match = re.match(r"^\s*(400|403|404)\b", msg)
    if code_match:
        return int(code_match.group(1))
    return None


def _normalize_404_resource(raw: str) -> str:
    """Normalize a resource identifier extracted from a BigQuery 404 error message."""
    normalized = re.sub(r"\s*\.\s*", ".", raw.strip())
    return normalized.replace("`", "").replace("'", "").replace('"', "").lower()


def _matches_created_object(error_message: str, created_objects: set[str]) -> bool:
    """Return True iff `error_message` strictly references an object declared earlier in the script."""
    if not created_objects:
        return False

    resource_match = _BQ_404_RESOURCE_RE.search(error_message)
    if resource_match is not None:
        missing_obj = _normalize_404_resource(resource_match.group("raw"))
        return missing_obj in created_objects

    # Fallback for non-standard 404 messages lacking a resource-type keyword:
    # normalize split/mixed backticks (`p`.`d.t`, p.`d.t`, `p`.d.t, p:`d.t`) and match ONLY qualified names.
    msg_norm = re.sub(r"`\s*\.\s*`?|\s*\.\s*`", ".", error_message.lower())
    msg_norm = re.sub(r"`:`?|:`", ":", msg_norm)
    for ident in created_objects:
        if "." not in ident and ":" not in ident:
            continue
        pattern = rf"(?<![a-z0-9_.:-]){re.escape(ident)}(?![a-z0-9_-]|\.[a-z0-9_])"
        if re.search(pattern, msg_norm):
            return True
    return False


def _matches_created_function(error_message: str, created_functions: set[str]) -> bool:
    """Return True iff a BigQuery HTTP 400 `Function not found:` error strictly references a same-script routine."""
    if not created_functions:
        return False
    match = _BQ_400_FUNCTION_NOT_FOUND_RE.search(error_message)
    if match is None:
        return False
    missing_fn = _normalize_404_resource(match.group("raw"))
    return missing_fn in created_functions


def dry_run_sql_statements(
    stmts: Sequence[str],
    project: str,
    location: str = "US",
    *,
    dataset: str = "bq_ai_workshop",
    connection: str = "bq_ai_conn",
    bucket: str | None = None,
    catalog: str = "lakehouse_catalog",
    region: str | None = None,
    iceberg_namespace: str = "medallion",
    client: Any | None = None,
    label: str = "<sql>",
) -> list[str]:
    """Run live BigQuery API dry-run (`dry_run=True, use_query_cache=False`) on rendered statements.

    Tracks objects created by earlier `CREATE ...` statements within `stmts`. A `404 NotFound`
    strictly referencing an object declared earlier in the same script — or a `400 BadRequest`
    `Function not found:` strictly referencing a routine declared by an earlier `CREATE ... FUNCTION`
    or `CREATE ... PROCEDURE` in the same script — logs a clean skip; all other `400 BadRequest`,
    `403 Forbidden`, and genuine missing external objects fail hard.
    """
    try:
        from google.cloud import bigquery as _bigquery
    except ImportError:
        _bigquery = None

    if client is None:
        if _bigquery is None:
            raise ImportError(
                "google-cloud-bigquery is required for live BigQuery dry-run (--project). "
                "Install google-cloud-bigquery or run with a workshop virtual environment."
            )
        bq_client = _bigquery.Client(project=project)
    else:
        bq_client = client

    if _bigquery is not None:
        job_config: Any = _bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    else:
        job_config = _FallbackQueryJobConfig(dry_run=True, use_query_cache=False)

    errors: list[str] = []
    created_objects: set[str] = set()
    created_functions: set[str] = set()

    def _record_created(rendered_stmt: str) -> None:
        kind, ids = _extract_created_object_kind_and_identifiers(
            rendered_stmt,
            project=project,
            dataset=dataset,
        )
        if ids:
            created_objects.update(ids)
            if kind in _ROUTINE_DDL_KINDS:
                created_functions.update(ids)

    for idx, stmt in enumerate(stmts, start=1):
        stmt_label = f"{label}[stmt #{idx}]"
        rendered = render_sql_placeholders(
            stmt,
            project=project,
            location=location,
            dataset=dataset,
            connection=connection,
            bucket=bucket,
            catalog=catalog,
            region=region,
            iceberg_namespace=iceberg_namespace,
        )
        try:
            bq_client.query(rendered, job_config=job_config, location=location)
        except Exception as exc:
            status = _classify_bq_error(exc)
            msg = str(exc)
            if (status == 404 and _matches_created_object(msg, created_objects)) or (
                status == 400 and _matches_created_function(msg, created_functions)
            ):
                print(f"SKIP (DDL dependency): {stmt_label}: {exc}")
                _record_created(rendered)
                continue
            code_prefix = f"HTTP {status} " if status is not None else ""
            errors.append(f"{stmt_label}: BigQuery dry-run failed ({code_prefix}{type(exc).__name__}): {exc}")
            continue

        _record_created(rendered)

    return errors


def _discover_sql_files(workshop: str | None, explicit_files: Sequence[str]) -> list[Path]:
    """Resolve SQL files from explicit CLI paths or `git ls-files`."""
    if explicit_files:
        resolved: list[Path] = []
        for item in explicit_files:
            p = Path(item)
            resolved.append(p if p.is_absolute() else REPO_ROOT / p)
        return resolved

    cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", "*.sql"]
    if workshop:
        wpath = workshop if workshop.startswith("workshops/") else f"workshops/{workshop}"
        cmd = [
            GIT_BIN,
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            f"{wpath}/*.sql",
            f"{wpath}/**/*.sql",
        ]

    files = subprocess.check_output(cmd, cwd=REPO_ROOT, text=True).splitlines()  # noqa: S603
    return [
        REPO_ROOT / f
        for f in files
        if f.endswith(".sql") and not f.startswith(("tests/fixtures/", ".agents/")) and (REPO_ROOT / f).exists()
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate workshop SQL/GQL files offline or via live BigQuery dry-run.")
    parser.add_argument("files", nargs="*", help="Optional explicit `.sql` file paths to validate")
    parser.add_argument("--workshop", type=str, default=None, help="Workshop directory name or path (optional)")
    parser.add_argument("--project", type=str, default=None, help="Optional GCP project ID for live BigQuery API dry-run")
    parser.add_argument("--location", type=str, default="US", help="BigQuery location for live dry-run (default: US)")
    parser.add_argument(
        "--dataset",
        type=str,
        default="bq_ai_workshop",
        help="Default dataset name substituted for ${BQ_DATASET} (default: bq_ai_workshop)",
    )
    parser.add_argument(
        "--connection",
        type=str,
        default="bq_ai_conn",
        help="Default Cloud Resource connection substituted for ${BQ_CONNECTION} (default: bq_ai_conn)",
    )
    parser.add_argument(
        "--bucket",
        type=str,
        default=None,
        help="Optional GCS bucket substituted for ${GCS_BUCKET} (default: <project>-bq-ai-workshop)",
    )
    parser.add_argument(
        "--catalog",
        type=str,
        default="lakehouse_catalog",
        help="Default Lakehouse catalog substituted for ${LAKEHOUSE_CATALOG} (default: lakehouse_catalog)",
    )
    parser.add_argument(
        "--region",
        type=str,
        default=None,
        help="Optional BigQuery regional location substituted for ${BQ_REGION} (default: --location)",
    )
    parser.add_argument(
        "--iceberg-namespace",
        type=str,
        default="medallion",
        help="Default Iceberg namespace substituted for ${ICEBERG_NAMESPACE} (default: medallion)",
    )
    args = parser.parse_args(argv)

    sql_files = _discover_sql_files(args.workshop, args.files)

    total_stmts = 0
    all_errors: list[str] = []
    parsed_files: list[tuple[Path, list[str]]] = []
    for fpath in sql_files:
        count, errs = validate_sql_file(fpath)
        total_stmts += count
        all_errors.extend(errs)
        if not errs and fpath.exists():
            parsed_files.append((fpath, split_sql_statements(fpath.read_text(encoding="utf-8"))))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} SQL validation error(s) across {len(sql_files)} files.", file=sys.stderr)
        return 1

    if args.project and parsed_files:
        try:
            from google.cloud import bigquery
        except ImportError as exc:
            print(
                f"ERROR: google-cloud-bigquery is required for live --project dry-run: {exc}",
                file=sys.stderr,
            )
            return 1

        bq_client = bigquery.Client(project=args.project)
        for fpath, stmts in parsed_files:
            dry_errs = dry_run_sql_statements(
                stmts,
                project=args.project,
                location=args.location,
                dataset=args.dataset,
                connection=args.connection,
                bucket=args.bucket,
                catalog=args.catalog,
                region=args.region,
                iceberg_namespace=args.iceberg_namespace,
                client=bq_client,
                label=str(fpath),
            )
            all_errors.extend(dry_errs)

        if all_errors:
            for err in all_errors:
                print(f"ERROR: {err}", file=sys.stderr)
            print(
                f"\nFAILED: {len(all_errors)} BigQuery dry-run error(s) across {len(sql_files)} files.",
                file=sys.stderr,
            )
            return 1

        print(
            f"OK: Validated and live dry-ran {total_stmts} SQL/GQL statements across {len(sql_files)} SQL files "
            f"(project={args.project}, location={args.location})."
        )
        return 0

    print(f"OK: Validated {total_stmts} SQL/GQL statements across {len(sql_files)} SQL files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
