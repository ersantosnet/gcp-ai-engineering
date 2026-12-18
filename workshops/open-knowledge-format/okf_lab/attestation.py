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
"""Linear-time GoogleSQL tokenizer, parameterized BigQuery executor, deterministic attester, and Ossie hash check."""

from __future__ import annotations

import datetime
import hashlib
import hmac
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from okf_lab.config import DEFAULT_MAX_BYTES_BILLED, MIN_BYTES_BILLED, OkfConfig
from okf_lab.parser import MAX_FILE_BYTES, OkfDocument
from okf_lab.paths import PathSecurityError, resolve_okf_link
from okf_lab.trust import is_stale

MAX_SQL_BYTES: int = 65_536  # 64 KB
BQ_IDENTIFIER_RE: re.Pattern[str] = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
BQ_PROJECT_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")

ALLOWED_START_TOKENS: frozenset[str] = frozenset({"SELECT", "WITH"})
FORBIDDEN_SQL_KEYWORDS: frozenset[str] = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "TRUNCATE",
        "MERGE",
        "CREATE",
        "ALTER",
        "GRANT",
        "REVOKE",
        "CALL",
        "EXECUTE",
        "EXPORT",
        "LOAD",
        "EXTERNAL_QUERY",
    }
)
EXECUTION_PERMITTED_RUNTIMES: frozenset[str] = frozenset({"bigquery"})
INSPECT_ONLY_RUNTIMES: frozenset[str] = frozenset({"python", "postgres", "dbt", "looker"})

_PARAM_TYPE_MAP: dict[str, str] = {
    "string": "STRING",
    "str": "STRING",
    "date": "DATE",
    "timestamp": "TIMESTAMP",
    "datetime": "DATETIME",
    "int": "INT64",
    "int64": "INT64",
    "integer": "INT64",
    "float": "FLOAT64",
    "float64": "FLOAT64",
    "number": "FLOAT64",
    "numeric": "NUMERIC",
    "bignumeric": "BIGNUMERIC",
    "bool": "BOOL",
    "boolean": "BOOL",
}

_COMP_SECTION_RE: re.Pattern[str] = re.compile(r"(?im)^##\s+Computation\b")
_FENCED_BLOCK_RE: re.Pattern[str] = re.compile(r"```([^\n`]*)\n([\s\S]*?)```", re.MULTILINE)
_LABEL_SANITIZE_RE: re.Pattern[str] = re.compile(r"[^a-z0-9_-]+")


class SqlGuardError(ValueError):
    """Raised when GoogleSQL fails tokenization, read-only guards, or FQN/identifier validation."""


class AttestationError(ValueError):
    """Raised when an Attested Computation contract cannot be safely executed or validated."""


@dataclass(frozen=True)
class SqlToken:
    """Single token emitted by the O(n) finite-state GoogleSQL scanner."""

    kind: Literal["word", "param", "number", "string", "ident", "punct", "op"]
    value: str


@dataclass(frozen=True)
class AttestationVerdict:
    """Result returned by the deterministic `attest_sql_equality` verifier."""

    ok: bool
    reason: str
    concept_id: str
    job_id: str
    stale_warning: str | None = None
    receipt_summary: dict[str, Any] = field(default_factory=dict)


def _is_word_start(ch: str) -> bool:
    return ch.isalpha() or ch == "_"


def _is_word_part(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def tokenize_googlesql(sql: str) -> list[SqlToken]:
    """Strictly O(n) finite-state GoogleSQL scanner with zero backtracking regexes."""
    if not isinstance(sql, str):
        raise SqlGuardError(f"SQL input must be a string, got {type(sql).__name__}.")
    raw_bytes = sql.encode("utf-8")
    if len(raw_bytes) > MAX_SQL_BYTES:
        raise SqlGuardError(
            f"SQL input ({len(raw_bytes)} bytes) exceeds MAX_SQL_BYTES ({MAX_SQL_BYTES})."
        )

    tokens: list[SqlToken] = []
    n = len(sql)
    i = 0

    while i < n:
        ch = sql[i]

        # 1. Whitespace (including CR and LF)
        if ch in " \t\n\r\f\v":
            i += 1
            continue

        # 2. Hash line comment (`# ...` until \n or \r)
        if ch == "#":
            i += 1
            while i < n and sql[i] not in ("\n", "\r"):
                i += 1
            continue

        # 3. Dash line comment (`-- ...` until \n or \r)
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] not in ("\n", "\r"):
                i += 1
            continue

        # 4. Block comment (`/* ... */`)
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            closed = False
            while i + 1 < n:
                if sql[i] == "*" and sql[i + 1] == "/":
                    i += 2
                    closed = True
                    break
                i += 1
            if not closed:
                raise SqlGuardError("Unclosed block comment (`/* ... */`) in SQL input.")
            continue

        # 5. Optional raw/bytes string literal prefix (`r'...'`, `b"..."`, `rb'''...'''`)
        prefix_len = 0
        if ch in ("r", "R", "b", "B"):
            if i + 1 < n and sql[i + 1] in ("'", '"'):
                prefix_len = 1
            elif (
                i + 2 < n
                and sql[i + 1] in ("r", "R", "b", "B")
                and sql[i + 1].lower() != ch.lower()
                and sql[i + 2] in ("'", '"')
            ):
                prefix_len = 2

        if prefix_len > 0 or ch in ("'", '"'):
            start = i
            i += prefix_len
            quote = sql[i]
            triple = i + 2 < n and sql[i + 1] == quote and sql[i + 2] == quote
            if triple:
                delim = quote * 3
                i += 3
                closed = False
                while i < n:
                    # In GoogleSQL, backslashes escape closing quotes in BOTH raw and non-raw strings.
                    if sql[i] == "\\":
                        if i + 1 >= n:
                            raise SqlGuardError(
                                "Trailing backslash at EOF in triple-quoted string literal."
                            )
                        i += 2
                        continue
                    if sql[i : i + 3] == delim:
                        i += 3
                        closed = True
                        break
                    i += 1
                if not closed:
                    raise SqlGuardError(f"Unclosed triple-quoted string literal ({delim}).")
            else:
                i += 1
                closed = False
                while i < n:
                    cur = sql[i]
                    if cur in ("\n", "\r"):
                        raise SqlGuardError("Unclosed single-line string literal before newline.")
                    # In GoogleSQL, backslashes escape closing quotes in BOTH raw and non-raw strings.
                    if cur == "\\":
                        if i + 1 >= n or sql[i + 1] in ("\n", "\r"):
                            raise SqlGuardError(
                                "Invalid trailing backslash before newline or EOF in string literal."
                            )
                        i += 2
                        continue
                    if cur == quote:
                        i += 1
                        closed = True
                        break
                    i += 1
                if not closed:
                    raise SqlGuardError(f"Unclosed string literal ({quote}).")
            tokens.append(SqlToken("string", sql[start:i]))
            continue

        # 6. Backtick-quoted identifier (`` `...` ``)
        if ch == "`":
            start = i
            i += 1
            closed = False
            while i < n:
                cur = sql[i]
                if cur in ("\n", "\r"):
                    raise SqlGuardError("Unclosed backtick identifier before newline.")
                if cur == "\\":
                    if i + 1 >= n or sql[i + 1] in ("\n", "\r"):
                        raise SqlGuardError("Invalid escape sequence in backtick identifier.")
                    i += 2
                    continue
                if cur == "`":
                    i += 1
                    closed = True
                    break
                i += 1
            if not closed:
                raise SqlGuardError("Unclosed backtick identifier literal.")
            tokens.append(SqlToken("ident", sql[start:i]))
            continue

        # 7. Named parameter (`@param_name`)
        if ch == "@":
            start = i
            i += 1
            if i >= n or not _is_word_start(sql[i]):
                raise SqlGuardError(f"Invalid SQL parameter token near offset {start}.")
            while i < n and _is_word_part(sql[i]):
                i += 1
            tokens.append(SqlToken("param", sql[start:i]))
            continue

        # 8. Numeric literal
        if ch.isdigit() or (ch == "." and i + 1 < n and sql[i + 1].isdigit()):
            start = i
            seen_dot = ch == "."
            i += 1
            while i < n:
                cur = sql[i]
                if cur.isdigit():
                    i += 1
                elif cur == "." and not seen_dot:
                    seen_dot = True
                    i += 1
                elif cur in ("e", "E"):
                    i += 1
                    if i < n and sql[i] in ("+", "-"):
                        i += 1
                else:
                    break
            tokens.append(SqlToken("number", sql[start:i]))
            continue

        # 9. Word / identifier / keyword
        if _is_word_start(ch):
            start = i
            i += 1
            while i < n and _is_word_part(sql[i]):
                i += 1
            tokens.append(SqlToken("word", sql[start:i]))
            continue

        # 10. Punctuation
        if ch in "(),.;[]":
            tokens.append(SqlToken("punct", ch))
            i += 1
            continue

        # 11. Operators (2-char first, then 1-char)
        if i + 1 < n and sql[i : i + 2] in ("!=", "<>", "<=", ">=", "||", "==", "<<", ">>"):
            tokens.append(SqlToken("op", sql[i : i + 2]))
            i += 2
            continue
        if ch in "+-*/%=<>!&|^~:?":
            tokens.append(SqlToken("op", ch))
            i += 1
            continue

        raise SqlGuardError(f"Unexpected character {ch!r} in SQL input at offset {i}.")

    # Reject multi-statement queries: `;` is only permitted as the final token.
    for idx, tok in enumerate(tokens):
        if tok.kind == "punct" and tok.value == ";" and idx < len(tokens) - 1:
            raise SqlGuardError("Multi-statement SQL (tokens following ';') is forbidden.")

    return tokens


_SIMPLE_SQL_ESCAPES: dict[str, str] = {
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
    "\\": "\\",
    "'": "'",
    '"': '"',
    "`": "`",
    "?": "?",
}

_HEX_DIGITS: frozenset[str] = frozenset("0123456789abcdefABCDEF")
_OCT_DIGITS: frozenset[str] = frozenset("01234567")

_FROM_CLAUSE_END_KEYWORDS: frozenset[str] = frozenset(
    {
        "WHERE",
        "GROUP",
        "HAVING",
        "ORDER",
        "LIMIT",
        "UNION",
        "EXCEPT",
        "INTERSECT",
        "QUALIFY",
        "WINDOW",
        "SET",
        "INTO",
        "VALUES",
    }
)

_NON_TABLE_FROM_FUNCTIONS: frozenset[str] = frozenset({"EXTRACT", "TRIM", "SUBSTRING"})


def _decode_googlesql_escapes(text: str) -> str:
    """Decode GoogleSQL backslash escapes (`\\xHH`, `\\uHHHH`, `\\UHHHHHHHH`, `\\OOO`, etc.) in O(n)."""
    if "\\" not in text:
        return text
    out: list[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= n:
            raise SqlGuardError("Trailing backslash in GoogleSQL identifier.")
        nxt = text[i + 1]
        if nxt in _SIMPLE_SQL_ESCAPES:
            out.append(_SIMPLE_SQL_ESCAPES[nxt])
            i += 2
            continue
        if nxt in ("x", "X"):
            hex_part = text[i + 2 : i + 4]
            if len(hex_part) != 2 or not all(c in _HEX_DIGITS for c in hex_part):
                raise SqlGuardError(f"Invalid hex escape sequence in identifier: {text!r}")
            out.append(chr(int(hex_part, 16)))
            i += 4
            continue
        if nxt == "u":
            hex_part = text[i + 2 : i + 6]
            if len(hex_part) != 4 or not all(c in _HEX_DIGITS for c in hex_part):
                raise SqlGuardError(f"Invalid \\u escape sequence in identifier: {text!r}")
            out.append(chr(int(hex_part, 16)))
            i += 6
            continue
        if nxt == "U":
            hex_part = text[i + 2 : i + 10]
            if len(hex_part) != 8 or not all(c in _HEX_DIGITS for c in hex_part):
                raise SqlGuardError(f"Invalid \\U escape sequence in identifier: {text!r}")
            codepoint = int(hex_part, 16)
            if codepoint > 0x10FFFF:
                raise SqlGuardError(f"Out-of-range \\U escape sequence in identifier: {text!r}")
            out.append(chr(codepoint))
            i += 10
            continue
        if nxt in _OCT_DIGITS:
            end = i + 2
            while end < n and end < i + 4 and text[end] in _OCT_DIGITS:
                end += 1
            oct_part = text[i + 1 : end]
            codepoint = int(oct_part, 8)
            if codepoint > 0xFF:
                raise SqlGuardError(f"Out-of-range octal escape sequence in identifier: {text!r}")
            out.append(chr(codepoint))
            i = end
            continue
        raise SqlGuardError(f"Unsupported escape sequence \\{nxt} in GoogleSQL identifier.")
    return "".join(out)


def _decode_ident_segments(raw_ident: str) -> list[str]:
    inner = raw_ident[1:-1] if raw_ident.startswith("`") and raw_ident.endswith("`") else raw_ident
    decoded = _decode_googlesql_escapes(inner)
    return [seg.strip().strip("`") for seg in decoded.split(".") if seg.strip().strip("`")]


def _check_ident_for_information_schema(raw_ident: str) -> None:
    for segment in _decode_ident_segments(raw_ident):
        cleaned = segment.upper()
        if cleaned == "INFORMATION_SCHEMA" or "INFORMATION_SCHEMA" in cleaned:
            raise SqlGuardError(
                f"INFORMATION_SCHEMA access is forbidden in backticked identifier: {raw_ident!r}"
            )


def canonicalize_googlesql(sql: str) -> tuple[str, ...]:
    """Normalize GoogleSQL tokens while enforcing read-only SELECT/WITH and blocking INFORMATION_SCHEMA."""
    tokens = tokenize_googlesql(sql)
    if tokens and tokens[-1].kind == "punct" and tokens[-1].value == ";":
        tokens = tokens[:-1]
    if not tokens:
        raise SqlGuardError("SQL statement is empty.")

    first = tokens[0]
    if first.kind != "word" or first.value.upper() not in ALLOWED_START_TOKENS:
        raise SqlGuardError(
            f"Read-only SQL must start with SELECT or WITH, got {first.value!r}."
        )

    canonical: list[str] = []
    for tok in tokens:
        if tok.kind == "word":
            upper = tok.value.upper()
            if upper in FORBIDDEN_SQL_KEYWORDS:
                raise SqlGuardError(f"Forbidden SQL keyword detected: {upper!r}.")
            if upper == "INFORMATION_SCHEMA":
                raise SqlGuardError("INFORMATION_SCHEMA access is forbidden.")
            canonical.append(upper)
        elif tok.kind == "ident":
            _check_ident_for_information_schema(tok.value)
            canonical.append(tok.value)
        else:
            canonical.append(tok.value)

    return tuple(canonical)


def _read_dotted_ref(tokens: Sequence[SqlToken], start_idx: int) -> tuple[list[str], int]:
    """Read alternating `word`/`ident` tokens separated by `.` and return `(parts, next_idx)`."""
    parts: list[str] = []
    j = start_idx
    n = len(tokens)
    while j < n:
        cur = tokens[j]
        if cur.kind == "ident":
            parts.extend(_decode_ident_segments(cur.value))
            j += 1
        elif cur.kind == "word":
            parts.append(cur.value)
            j += 1
        else:
            break
        if j < n and tokens[j].kind == "punct" and tokens[j].value == ".":
            j += 1
            continue
        break
    return parts, j


def extract_sql_table_fqns(sql: str) -> list[str]:
    """Extract referenced 2-part/3-part table/model/TVF FQNs across FROM lists, JOINs, TVFs, and backticks."""
    tokens = tokenize_googlesql(sql)
    fqns: list[str] = []
    seen: set[str] = set()
    n = len(tokens)

    def _record(parts: Sequence[str]) -> None:
        if len(parts) >= 2:
            fqn = ".".join(parts)
            if fqn not in seen:
                seen.add(fqn)
                fqns.append(fqn)

    def _consume_table_factor(pos: int) -> None:
        if pos >= n:
            return
        cur = tokens[pos]
        if cur.kind == "punct" and cur.value == "(":
            return
        if cur.kind == "word" and cur.value.upper() in {"TABLE", "MODEL"}:
            parts, _ = _read_dotted_ref(tokens, pos + 1)
            _record(parts)
            return
        if (
            cur.kind == "word"
            and cur.value.upper() == "UNNEST"
            and pos + 1 < n
            and tokens[pos + 1].kind == "punct"
            and tokens[pos + 1].value == "("
        ):
            return

        parts, next_pos = _read_dotted_ref(tokens, pos)
        if not parts:
            return
        # Record 3-part cross-project TVFs (e.g., `proj.ds.my_tvf()`); 2-part built-ins like `ML.PREDICT`
        # still have their inner `TABLE`/`MODEL` operands captured by the main scan.
        if next_pos < n and tokens[next_pos].kind == "punct" and tokens[next_pos].value == "(":
            if len(parts) >= 3:
                _record(parts)
            return
        _record(parts)

    # Track active FROM clause per parenthesis nesting level so commas inside USING(...),
    # TIMESTAMP(...), UNNEST([1, 2]), PIVOT(...), or subqueries never disrupt outer FROM state.
    from_active_stack: list[bool] = [False]
    non_table_paren_stack: list[bool] = [False]
    bracket_depth = 0

    for i, tok in enumerate(tokens):
        if tok.kind == "ident":
            dotted_parts, _ = _read_dotted_ref(tokens, i)
            if len(dotted_parts) >= 3:
                _record(dotted_parts)
            continue

        if tok.kind == "punct":
            if tok.value == "[":
                bracket_depth += 1
            elif tok.value == "]":
                bracket_depth = max(0, bracket_depth - 1)
            elif tok.value == "(":
                prev_word = (
                    tokens[i - 1].value.upper()
                    if i > 0 and tokens[i - 1].kind == "word"
                    else ""
                )
                from_active_stack.append(False)
                non_table_paren_stack.append(prev_word in _NON_TABLE_FROM_FUNCTIONS)
            elif tok.value == ")":
                if len(from_active_stack) > 1:
                    from_active_stack.pop()
                    non_table_paren_stack.pop()
            elif tok.value == ";":
                from_active_stack[-1] = False
            elif tok.value == "," and bracket_depth == 0 and from_active_stack[-1]:
                _consume_table_factor(i + 1)
            continue

        if tok.kind != "word":
            continue
        upper = tok.value.upper()

        if upper in {"TABLE", "MODEL"}:
            parts, _ = _read_dotted_ref(tokens, i + 1)
            _record(parts)
        elif bracket_depth == 0:
            if upper == "FROM" and not non_table_paren_stack[-1]:
                from_active_stack[-1] = True
                _consume_table_factor(i + 1)
            elif upper == "JOIN":
                _consume_table_factor(i + 1)
            elif upper in _FROM_CLAUSE_END_KEYWORDS:
                from_active_stack[-1] = False

    return fqns


def validate_bq_identifier(
    value: str,
    *,
    kind: Literal["project", "dataset", "table", "column"],
) -> str:
    """Validate BigQuery project, dataset, table, or column identifier against strict allowlists."""
    if not isinstance(value, str) or not value.strip():
        raise SqlGuardError(f"BigQuery {kind} identifier must be a non-empty string.")
    cleaned = value.strip()
    if kind == "project":
        if not BQ_PROJECT_RE.match(cleaned):
            raise SqlGuardError(f"Invalid BigQuery project identifier: {cleaned!r}")
        return cleaned
    if kind in {"dataset", "table", "column"}:
        if not BQ_IDENTIFIER_RE.match(cleaned):
            raise SqlGuardError(f"Invalid BigQuery {kind} identifier: {cleaned!r}")
        return cleaned
    raise ValueError(f"Unsupported BigQuery identifier kind: {kind!r}")


def check_fqn_allowed(fqn: str, allowed_projects: Collection[str]) -> str:
    """Fail-closed guard blocking INFORMATION_SCHEMA and unauthorized 3-part cross-project FQNs."""
    if not isinstance(fqn, str) or not fqn.strip():
        raise SqlGuardError("BigQuery table FQN must be non-empty.")
    cleaned = fqn.strip().strip("`")
    raw_parts = [p.strip().strip("`") for p in cleaned.split(".")]
    if any(not p for p in raw_parts):
        raise SqlGuardError(f"Malformed BigQuery FQN: {fqn!r}")

    for part in raw_parts:
        if part.upper() == "INFORMATION_SCHEMA" or "INFORMATION_SCHEMA" in part.upper():
            raise SqlGuardError(f"INFORMATION_SCHEMA access is forbidden: {fqn!r}")

    if len(raw_parts) < 2 or len(raw_parts) > 3:
        raise SqlGuardError(
            f"Expected 2-part (`dataset.table`) or 3-part (`project.dataset.table`) FQN, got {fqn!r}."
        )

    if len(raw_parts) == 3:
        proj, ds, tbl = raw_parts
        validate_bq_identifier(proj, kind="project")
        validate_bq_identifier(ds, kind="dataset")
        validate_bq_identifier(tbl, kind="table")
        allowed_lower = {p.strip().lower() for p in allowed_projects}
        if proj.lower() not in allowed_lower:
            raise SqlGuardError(
                f"Cross-project BigQuery FQN {fqn!r} is outside allowed projects {sorted(allowed_lower)}."
            )
    else:
        ds, tbl = raw_parts
        validate_bq_identifier(ds, kind="dataset")
        validate_bq_identifier(tbl, kind="table")

    return ".".join(raw_parts)


def extract_computation_block(doc: OkfDocument, bundle_root: Path) -> tuple[str, str]:
    """Extract `(runtime, code)` from an `Attested Computation` external path or `## Computation` fence."""
    runtime = str(doc.frontmatter.get("runtime", "")).strip().lower()
    if not runtime:
        raise AttestationError(
            f"Concept {doc.concept_id!r} is missing required `runtime` in frontmatter."
        )

    comp_ref = doc.frontmatter.get("computation")
    if isinstance(comp_ref, str) and comp_ref.strip():
        try:
            comp_path = resolve_okf_link(bundle_root, doc.path, comp_ref.strip())
        except PathSecurityError as exc:
            raise AttestationError(
                f"Unsafe `computation` link in {doc.concept_id!r}: {exc}"
            ) from exc
        if not comp_path.is_file():
            raise AttestationError(
                f"External computation file not found for {doc.concept_id!r}: {comp_ref!r}"
            )
        if comp_path.stat().st_size > MAX_SQL_BYTES:
            raise AttestationError(
                f"Computation file {comp_ref!r} exceeds {MAX_SQL_BYTES} byte limit."
            )
        raw_bytes = comp_path.read_bytes()
        if len(raw_bytes) > MAX_SQL_BYTES:
            raise AttestationError(
                f"Computation file {comp_ref!r} exceeds {MAX_SQL_BYTES} byte limit."
            )
        return runtime, raw_bytes.decode("utf-8").strip()

    sec_match = _COMP_SECTION_RE.search(doc.body)
    if sec_match is None:
        raise AttestationError(
            f"Concept {doc.concept_id!r} has no external `computation` or `## Computation` section."
        )
    tail = doc.body[sec_match.end() :]
    next_h2 = re.search(r"(?m)^##\s+", tail)
    section = tail[: next_h2.start()] if next_h2 else tail
    block_match = _FENCED_BLOCK_RE.search(section)
    if block_match is None or not block_match.group(2).strip():
        raise AttestationError(
            f"Concept {doc.concept_id!r} has no fenced code block under `## Computation`."
        )
    return runtime, block_match.group(2).strip()


def _sanitize_bq_label(concept_id: str) -> str:
    slug = _LABEL_SANITIZE_RE.sub("-", concept_id.lower()).strip("-")
    if not slug:
        slug = "okf-concept"
    if not slug[0].isalpha():
        slug = f"c-{slug}"
    return slug[:63]


def _coerce_param_value(name: str, bq_type: str, value: Any) -> Any:
    if value is None:
        raise AttestationError(f"Parameter {name!r} cannot be None.")
    if bq_type == "INT64":
        if isinstance(value, bool):
            raise AttestationError(f"Parameter {name!r} expects INT64, got bool.")
        return int(value)
    if bq_type == "FLOAT64":
        if isinstance(value, bool):
            raise AttestationError(f"Parameter {name!r} expects FLOAT64, got bool.")
        return float(value)
    if bq_type == "BOOL":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
            return value.strip().lower() == "true"
        raise AttestationError(f"Parameter {name!r} expects BOOL, got {value!r}.")
    if bq_type == "DATE":
        val_str = str(value).strip()
        try:
            datetime.date.fromisoformat(val_str)
        except ValueError as exc:
            raise AttestationError(
                f"Parameter {name!r} expects ISO DATE (YYYY-MM-DD), got {value!r}."
            ) from exc
        return val_str
    return str(value)


def build_bq_query_job_config(
    concept_id: str,
    parameters: Mapping[str, Any],
    declared_params: Sequence[Mapping[str, Any]],
    *,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> dict[str, Any]:
    """Validate typed named BigQuery parameters and build a billing-capped job config dict."""
    if isinstance(max_bytes_billed, bool) or not isinstance(max_bytes_billed, int):
        raise AttestationError("`max_bytes_billed` must be an integer.")
    if max_bytes_billed < MIN_BYTES_BILLED:
        raise AttestationError(
            f"`max_bytes_billed` ({max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB floor)."
        )

    declared_by_name: dict[str, Mapping[str, Any]] = {}
    for spec in declared_params:
        if not isinstance(spec, Mapping) or not spec.get("name"):
            raise AttestationError(f"Malformed declared parameter spec: {spec!r}")
        p_name = str(spec["name"]).strip()
        validate_bq_identifier(p_name, kind="column")
        declared_by_name[p_name] = spec

    unknown = sorted(set(parameters.keys()) - set(declared_by_name.keys()))
    if unknown:
        raise AttestationError(
            f"Undeclared parameter(s) passed for {concept_id!r}: {', '.join(unknown)}."
        )

    query_params: list[dict[str, Any]] = []
    for p_name, spec in declared_by_name.items():
        raw_type = str(spec.get("type", "string")).strip().lower()
        bq_type = _PARAM_TYPE_MAP.get(raw_type)
        if bq_type is None:
            raise AttestationError(
                f"Unsupported parameter type {raw_type!r} on {concept_id!r}.{p_name}."
            )
        required = bool(spec.get("required", "default" not in spec))
        if p_name in parameters:
            val = _coerce_param_value(p_name, bq_type, parameters[p_name])
        elif "default" in spec and spec["default"] is not None:
            val = _coerce_param_value(p_name, bq_type, spec["default"])
        elif required:
            raise AttestationError(
                f"Missing required parameter {p_name!r} for computation {concept_id!r}."
            )
        else:
            continue
        query_params.append({"name": p_name, "type_": bq_type, "value": val})

    return {
        "use_legacy_sql": False,
        "maximum_bytes_billed": max_bytes_billed,
        "labels": {"okf_concept": _sanitize_bq_label(concept_id)},
        "query_parameters": query_params,
    }


def _to_sdk_query_job_config(cfg_dict: Mapping[str, Any], *, dry_run: bool) -> Any:
    from google.cloud import bigquery

    sdk_params = [
        bigquery.ScalarQueryParameter(p["name"], p["type_"], p["value"])
        for p in cfg_dict.get("query_parameters", ())
    ]
    return bigquery.QueryJobConfig(
        use_legacy_sql=False,
        dry_run=dry_run,
        maximum_bytes_billed=int(cfg_dict["maximum_bytes_billed"]),
        labels=dict(cfg_dict.get("labels") or {}),
        query_parameters=sdk_params,
    )


def execute_attested_bq(
    doc: OkfDocument,
    bundle_root: Path,
    parameters: Mapping[str, Any],
    cfg: OkfConfig,
    *,
    bq_client: Any | None = None,
    dry_run: bool = True,
    allowed_projects: Collection[str] | None = None,
) -> dict[str, Any]:
    """Execute a parameterized BigQuery `Attested Computation` and return an ephemeral receipt."""
    if str(doc.frontmatter.get("type", "")).strip() != "Attested Computation":
        raise AttestationError(
            f"Concept {doc.concept_id!r} has type {doc.frontmatter.get('type')!r}, "
            "expected 'Attested Computation'."
        )

    runtime, sql = extract_computation_block(doc, bundle_root)
    if runtime not in EXECUTION_PERMITTED_RUNTIMES:
        raise AttestationError(
            f"Refusing to execute non-BigQuery runtime {runtime!r} on {doc.concept_id!r} "
            "(inspect-only runtime)."
        )

    canonicalize_googlesql(sql)
    eff_allowed = (
        tuple(allowed_projects)
        if allowed_projects is not None
        else ((cfg.project_id,) if cfg.is_valid_project else ())
    )
    for fqn in extract_sql_table_fqns(sql):
        check_fqn_allowed(fqn, eff_allowed)

    declared_params = doc.frontmatter.get("parameters") or ()
    job_cfg_dict = build_bq_query_job_config(
        doc.concept_id,
        parameters,
        declared_params,
        max_bytes_billed=cfg.max_bytes_billed,
    )
    normalized_params = {p["name"]: p["value"] for p in job_cfg_dict["query_parameters"]}

    if bq_client is None and dry_run:
        return {
            "concept_id": doc.concept_id,
            "job_id": f"dry-run-{_sanitize_bq_label(doc.concept_id)}",
            "project_id": cfg.project_id,
            "executed_sql": sql,
            "parameters": normalized_params,
            "result": [],
            "bytes_billed": 0,
            "dry_run": True,
        }

    client = bq_client
    if client is None:
        from google.cloud import bigquery

        client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)

    sdk_job_cfg = _to_sdk_query_job_config(job_cfg_dict, dry_run=dry_run)
    job = client.query(sql, job_config=sdk_job_cfg)
    rows = [] if dry_run else [dict(r) for r in job.result()]
    bytes_billed = int(getattr(job, "total_bytes_billed", 0) or 0)
    project_id = str(getattr(job, "project", cfg.project_id) or cfg.project_id)

    return {
        "concept_id": doc.concept_id,
        "job_id": str(getattr(job, "job_id", "")),
        "project_id": project_id,
        "executed_sql": sql,
        "parameters": normalized_params,
        "result": rows,
        "bytes_billed": bytes_billed,
        "dry_run": bool(dry_run),
    }


def _extract_job_parameters(raw_params: Any) -> dict[str, Any]:
    """Normalize BigQuery job query parameters whether exposed as SDK objects or dicts."""
    params: dict[str, Any] = {}
    if not raw_params:
        return params
    for item in raw_params:
        if isinstance(item, Mapping):
            name = item.get("name")
            value = item.get("value")
        else:
            name = getattr(item, "name", None)
            value = getattr(item, "value", None)
        if name is not None:
            params[str(name)] = value
    return params


def _normalize_param_comparison(value: Any) -> str:
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    return str(value)


def _normalize_rows(raw_rows: Any) -> list[dict[str, Any]]:
    if raw_rows is None:
        return []
    out: list[dict[str, Any]] = []
    for row in raw_rows:
        if isinstance(row, Mapping):
            out.append(dict(row))
        else:
            out.append(dict(row.items()) if hasattr(row, "items") else dict(row))
    return out


def attest_sql_equality(
    doc: OkfDocument,
    bundle_root: Path,
    receipt: Mapping[str, Any],
    *,
    bq_client: Any,
    expected_project: str,
    as_of: datetime.datetime | None = None,
) -> AttestationVerdict:
    """Deterministic fail-closed attester verifying authoritative BigQuery job provenance and fidelity."""
    concept_id = doc.concept_id
    job_id = str(receipt.get("job_id", "")).strip() if isinstance(receipt, Mapping) else ""
    stale_flag, stale_reason = is_stale(doc.frontmatter, as_of=as_of)
    stale_warning = f"Concept is stale ({stale_reason})." if stale_flag else None

    def _fail(reason: str) -> AttestationVerdict:
        return AttestationVerdict(
            ok=False,
            reason=reason,
            concept_id=concept_id,
            job_id=job_id,
            stale_warning=stale_warning,
            receipt_summary={"expected_project": expected_project},
        )

    if str(doc.frontmatter.get("type", "")).strip() != "Attested Computation":
        return _fail(f"Concept type {doc.frontmatter.get('type')!r} is not 'Attested Computation'.")
    if not doc.frontmatter.get("attester"):
        return _fail("Concept frontmatter is missing required `attester` declaration.")
    if not job_id:
        return _fail("Receipt is missing authoritative `job_id`.")

    try:
        runtime, contract_sql = extract_computation_block(doc, bundle_root)
    except AttestationError as exc:
        return _fail(str(exc))

    if runtime != "bigquery":
        return _fail(f"Unsupported attester runtime {runtime!r}; expected 'bigquery'.")

    try:
        expected_canonical = canonicalize_googlesql(contract_sql)
    except SqlGuardError as exc:
        return _fail(f"Contract SQL failed read-only guard: {exc}")

    try:
        job = bq_client.get_job(job_id)
    except Exception as exc:
        return _fail(f"Failed to fetch authoritative BigQuery job {job_id!r}: {exc}")

    job_state = str(getattr(job, "state", "")).upper()
    if job_state != "DONE":
        return _fail(f"Authoritative job {job_id!r} state is {job_state!r}, expected 'DONE'.")

    if getattr(job, "dry_run", False) is True:
        return _fail(f"Authoritative job {job_id!r} was a dry-run (`dry_run=True`), not executed.")

    if getattr(job, "error_result", None):
        return _fail(f"Authoritative job {job_id!r} reported an error_result and failed.")

    job_project = str(getattr(job, "project", ""))
    if job_project != expected_project:
        return _fail(
            f"Authoritative job project {job_project!r} does not match expected {expected_project!r}."
        )

    if getattr(job, "use_legacy_sql", False) is not False:
        return _fail("Authoritative job used legacy SQL (`use_legacy_sql != False`).")

    job_sql = getattr(job, "query", None)
    if not isinstance(job_sql, str) or not job_sql.strip():
        return _fail("Authoritative job is missing `query` SQL text.")

    try:
        actual_canonical = canonicalize_googlesql(job_sql)
    except SqlGuardError as exc:
        return _fail(f"Authoritative job SQL failed read-only guard: {exc}")

    if actual_canonical != expected_canonical:
        return _fail("Authoritative job SQL does not match canonical OKF contract SQL.")

    try:
        for fqn in extract_sql_table_fqns(job_sql):
            check_fqn_allowed(fqn, (expected_project,))
    except SqlGuardError as exc:
        return _fail(f"Authoritative job SQL referenced disallowed table FQN: {exc}")

    # Verify parameters match authoritative job.query_parameters
    claimed_params_raw = receipt.get("parameters") or {}
    if not isinstance(claimed_params_raw, Mapping):
        return _fail("Receipt `parameters` must be a mapping.")
    job_params = _extract_job_parameters(getattr(job, "query_parameters", ()))
    claimed_norm = {
        str(k): _normalize_param_comparison(v) for k, v in claimed_params_raw.items()
    }
    job_norm = {str(k): _normalize_param_comparison(v) for k, v in job_params.items()}
    if job_norm != claimed_norm:
        return _fail(
            f"Authoritative job parameters {job_norm!r} do not match receipt {claimed_norm!r}."
        )

    # Verify authoritative result rows match claimed receipt result (fidelity check)
    try:
        authoritative_rows = _normalize_rows(job.result())
    except Exception as exc:
        return _fail(f"Failed to read authoritative rows from job {job_id!r}: {exc}")

    if "result" not in receipt:
        return _fail("Receipt is missing `result` rows for fidelity verification.")
    raw_claimed_result = receipt.get("result")
    if not isinstance(raw_claimed_result, (list, tuple)):
        return _fail("Receipt `result` must be a list or tuple of row mappings.")
    try:
        claimed_rows = _normalize_rows(raw_claimed_result)
    except Exception as exc:
        return _fail(f"Malformed receipt `result` rows: {exc}")

    if authoritative_rows != claimed_rows:
        return _fail("Claimed receipt `result` rows do not match authoritative BigQuery job output.")

    return AttestationVerdict(
        ok=True,
        reason="Authoritative BigQuery job SQL, parameters, project, state, and result rows verified.",
        concept_id=concept_id,
        job_id=job_id,
        stale_warning=stale_warning,
        receipt_summary={
            "project": job_project,
            "state": job_state,
            "row_count": len(authoritative_rows),
            "bytes_billed": int(getattr(job, "total_bytes_billed", 0) or 0),
        },
    )


def verify_ossie_model_hash(model_path: Path, expected_hash: str) -> tuple[bool, str]:
    """Compute SHA-256 of an Apache Ossie semantic model file and verify in constant time."""
    path = Path(model_path)
    if not path.is_file():
        raise FileNotFoundError(f"Ossie semantic model file not found: {path}")
    file_size = path.stat().st_size
    if file_size > MAX_FILE_BYTES:
        raise AttestationError(
            f"Ossie semantic model file {path.name!r} ({file_size} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES})."
        )
    raw_bytes = path.read_bytes()
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise AttestationError(
            f"Ossie semantic model file {path.name!r} ({len(raw_bytes)} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES})."
        )
    digest = hashlib.sha256(raw_bytes).hexdigest()
    computed = f"sha256:{digest}"
    expected_clean = str(expected_hash or "").strip()
    return hmac.compare_digest(computed, expected_clean), computed
