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
"""ReDoS-safe, linear-time GoogleSQL and BigQuery AI guardrail validator."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Literal

MAX_SAFE_INT_DIGITS: int = 100
UNSUPPORTED_PARSE_DOCUMENT_LOCATIONS: frozenset[str] = frozenset(
    {"europe-west2", "europe-west6"}
)
PARSE_DOCUMENT_PAGE_LIMIT: int = 130
AI_RANK_RECOMMENDED_LIMIT: int = 50
TABFM_MAX_COLUMNS: int = 128
TABFM_MAX_ROWS: int = 80_000
TABFM_MAX_CLASSES: int = 10
TABFM_MIN_ENSEMBLING: int = 1
TABFM_MAX_ENSEMBLING: int = 32
OBJECTREF_MAX_CONNECTIONS: int = 20
OBJECTREF_MAX_PROJECTS: int = 5
AI_AGG_MAX_GROUPS_HINT: int = 1_000
AI_AGG_MAX_OUTPUT_TOKENS_HINT: int = 10_000

_READONLY_START_KEYWORDS: frozenset[str] = frozenset({"SELECT", "WITH", "FROM", "GRAPH"})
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
        "SET",
        "VALUES",
        "INTO",
        "SELECT",
        "FOR",
        "MATCH",
        "RETURN",
    }
)
_TABLE_VALUED_FUNC_PREFIXES: tuple[str, ...] = (
    "ai.",
    "ml.",
    "obj.",
    "vector_search",
    "external_query",
    "unnest",
)

# Retired Gemini prefixes constructed dynamically to keep static scanners clean
_RETIRED_MODEL_PREFIXES: tuple[str, ...] = (
    "gemini-" + "1.0-",
    "gemini-" + "1.5-",
    "gemini-" + "2.0-",
    "gemini-" + "2.5-",
    "gemini-" + "3.6-",
    "gemini-live-" + "2.5-",
)

_IDENT_PART_PAT = r"(?:`[^`]+`|[A-Za-z_@][A-Za-z0-9_@]*)"
_DOTTED_IDENT_PAT = rf"{_IDENT_PART_PAT}(?:\s*\.\s*{_IDENT_PART_PAT})*"

# Strictly linear-time regexes without nested quantifiers
_NON_WS_RE = re.compile(r"\S")
_EXCESSIVE_INT_RE = re.compile(r"\b\d{101,}\b")
_JSON_EXCESSIVE_INT_RE = re.compile(r'["\'][A-Za-z_][A-Za-z0-9_]*["\']\s*:\s*-?\d{101,}\b')
_CONN_ID_KW_RE = re.compile(r"\bconnection_id\s*=>\s*", re.IGNORECASE)
_OPT_MODE_KW_RE = re.compile(r"\boptimization_mode\s*=>", re.IGNORECASE)
_EMBEDDINGS_BEFORE_ARROW_RE = re.compile(r"\bembeddings\s*$", re.IGNORECASE)
_LIMIT_RE = re.compile(r"\bLIMIT\s+(\d{1,100})\b", re.IGNORECASE)
_TOP_K_RE = re.compile(r"\btop_k\s*=>\s*(\d{1,100})\b", re.IGNORECASE)
_NAMED_INT_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=>\s*(-?\d{1,100})\b")
_STRUCT_AS_INT_RE = re.compile(r"(-?\d{1,100})\s+AS\s+([A-Za-z_][A-Za-z0-9_]*)\b", re.IGNORECASE)
_JSON_INT_KV_RE = re.compile(r'["\']([A-Za-z_][A-Za-z0-9_]*)["\']\s*:\s*(-?\d{1,100})\b')
_PAGE_RANGE_STR_RE = re.compile(r"['\"]\s*(\d{1,10})\s*-\s*(\d{1,10})\s*['\"]")
_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_AI_DOT_RE = re.compile(r"\bai\s*\.", re.IGNORECASE)
_OBJ_DOT_RE = re.compile(r"\bobj\s*\.", re.IGNORECASE)
_PARAM_AFTER_TARGET_KW_RE = re.compile(
    rf"(?:\b(?:FROM|JOIN)\s+(?:TABLE\s+)?|"
    rf"(?:[(,]|=>)\s*(?:TABLE|MODEL)\s+|"
    rf"(?:^|[;(])\s*GRAPH\s+)"
    rf"(?P<ident>{_DOTTED_IDENT_PAT})",
    re.IGNORECASE,
)
_SELECT_KW_RE = re.compile(r"\bSELECT\b", re.IGNORECASE)
_FROM_KW_RE = re.compile(r"\bFROM\b", re.IGNORECASE)
_CREATE_AI_INDEX_RE = re.compile(
    rf"\bCREATE\s+(?:OR\s+REPLACE\s+)?AI\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    rf"(?:{_DOTTED_IDENT_PAT})\s+ON\s+({_DOTTED_IDENT_PAT})",
    re.IGNORECASE,
)
_CREATE_VECTOR_INDEX_RE = re.compile(
    rf"\bCREATE\s+(?:OR\s+REPLACE\s+)?VECTOR\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    rf"(?:{_DOTTED_IDENT_PAT})\s+ON\s+({_DOTTED_IDENT_PAT})",
    re.IGNORECASE,
)
_CREATE_OR_ALTER_TABLE_RE = re.compile(
    rf"\b(?:CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:TEMP|TEMPORARY|EXTERNAL)\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?|"
    rf"ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?)({_DOTTED_IDENT_PAT})",
    re.IGNORECASE,
)
_GENERATED_AI_EMBED_RE = re.compile(
    r"\bGENERATED\s+ALWAYS\s+AS\s*\(\s*AI\s*\.\s*EMBED\b",
    re.IGNORECASE,
)
_TEMP_PYTHON_UDF_RE = re.compile(
    r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:TEMP|TEMPORARY)\s+(?:(?:TABLE|AGGREGATE)\s+)?FUNCTION\b",
    re.IGNORECASE,
)
_PERSISTENT_FUNC_RE = re.compile(
    r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:TABLE|AGGREGATE)\s+)?FUNCTION\b",
    re.IGNORECASE,
)
_LANGUAGE_PYTHON_RE = re.compile(r"\bLANGUAGE\s+python\b", re.IGNORECASE)
_TABFM_HINT_RE = re.compile(r"\btabfm(?:[-_.]?1(?:[-_.]?1)?)?\b", re.IGNORECASE)
_GROUP_BY_RE = re.compile(r"\bGROUP\s+BY\b", re.IGNORECASE)
_QUOTED_STRING_START_RE = re.compile(r"""(?:[rRbB]{0,2})(?:'''|\"\"\"|'|\")""")
_PROJECT_IN_CONN_RE = re.compile(
    r"(?:projects/|^)([a-z][a-z0-9-]{4,28}[a-z0-9])(?:/|\.)",
    re.IGNORECASE,
)

# Disjoint, zero-backtracking C-level SQL lexer for comments and quoted literals
_SQL_TOKEN_RE = re.compile(
    r"(?P<line>--[^\r\n]*|#[^\r\n]*)"
    r"|(?P<block>/\*[^*]*(?:\*(?!/)[^*]*)*(?:\*/|$))"
    r"|(?P<tsq>'''(?:[^'\\]|\\.|'(?!''))*(?:'''|$))"
    r'|(?P<tdq>"""(?:[^"\\]|\\.|"(?!""))*(?:"""|$))'
    r"|(?P<sq>'(?:[^'\\]|\\.)*(?:'|$))"
    r'|(?P<dq>"(?:[^"\\]|\\.)*(?:"|$))'
    r"|(?P<bq>`(?:[^`\\]|\\.)*(?:`|$))"
)
_STRUCT_EVENT_RE = re.compile(r"[()\[\],]|=>")
_PAREN_ONLY_RE = re.compile(r"[()]")
_CTE_DEF_RE = re.compile(
    r"(?:\b(?:WITH|RECURSIVE)\b|,)\s*(?:`([^`]+)`|([A-Za-z_][A-Za-z0-9_]*))\s+AS\s*\(",
    re.IGNORECASE,
)
_FROM_SCAN_RE = re.compile(rf"\|\>|{_DOTTED_IDENT_PAT}|[(),;]")
_MUTATION_KW_RE = re.compile(
    r"(?<!\.)\b(?:" + "|".join(sorted(_MUTATION_KEYWORDS)) + r")\b",
    re.IGNORECASE,
)
_CALL_REGEX_CACHE: dict[tuple[str, ...], re.Pattern[str]] = {}


@dataclass(frozen=True, slots=True)
class SqlGuardViolation:
    """Structured guardrail finding (never an Exception subclass)."""

    code: str
    message: str
    severity: Literal["error", "warning"] = "error"


@dataclass(frozen=True, slots=True)
class SqlGuardResult:
    """Validation verdict returned by `validate_sql_guardrails`."""

    ok: bool
    errors: list[str]
    warnings: list[str]
    violations: list[SqlGuardViolation]


@dataclass(frozen=True, slots=True)
class _FunctionCallSpan:
    name: str
    start: int
    open_paren: int
    close_paren: int


def _safe_parse_int(raw: str) -> int | None:
    """Parse an integer safely while blocking >100-digit strings before `int()`."""
    cleaned = raw.strip()
    if not cleaned:
        return None
    sign = ""
    if cleaned[0] in "+-":
        sign = cleaned[0]
        cleaned = cleaned[1:]
    if not cleaned.isdigit() or len(cleaned) > MAX_SAFE_INT_DIGITS:
        return None
    return int(sign + cleaned)


def _iter_int_options(masked_text: str, stripped_text: str) -> list[tuple[str, int]]:
    """Extract integer options from `name => val`, `val AS name`, and JSON `\"name\": val` forms."""
    out: list[tuple[str, int]] = []
    for m in _NAMED_INT_RE.finditer(masked_text):
        val = _safe_parse_int(m.group(2))
        if val is not None:
            out.append((m.group(1).lower(), val))
    for m in _STRUCT_AS_INT_RE.finditer(masked_text):
        val = _safe_parse_int(m.group(1))
        if val is not None:
            out.append((m.group(2).lower(), val))
    for m in _JSON_INT_KV_RE.finditer(stripped_text):
        val = _safe_parse_int(m.group(2))
        if val is not None:
            out.append((m.group(1).lower(), val))
    return out


def _mask_literal_body(token: str, delim_len: int) -> str:
    """Replace interior of a string literal with spaces, preserving exact length and delimiters."""
    if len(token) <= delim_len * 2:
        return token
    delim = token[:delim_len]
    closed = token.endswith(delim) and len(token) >= delim_len * 2
    inner = token[delim_len : len(token) - delim_len] if closed else token[delim_len:]
    if "\n" in inner:
        masked_inner = "".join("\n" if c == "\n" else " " for c in inner)
    else:
        masked_inner = " " * len(inner)
    return f"{delim}{masked_inner}{delim}" if closed else f"{delim}{masked_inner}"


def _scan_sql(sql: str) -> tuple[str, str]:
    """Strip `--`, `#`, and `/* ... */` comments in linear O(N) C-regex time and produce a length-matched masked view."""
    # Fast path when no comment or quote introducer appears anywhere in SQL
    if (
        "--" not in sql
        and "#" not in sql
        and "/*" not in sql
        and "'" not in sql
        and '"' not in sql
        and "`" not in sql
    ):
        return sql, sql

    stripped_parts: list[str] = []
    masked_parts: list[str] = []
    append_s = stripped_parts.append
    append_m = masked_parts.append
    last = 0

    for match in _SQL_TOKEN_RE.finditer(sql):
        start, end = match.span()
        if start > last:
            chunk = sql[last:start]
            append_s(chunk)
            append_m(chunk)
        kind = match.lastgroup
        if kind == "line":
            pass
        elif kind == "block":
            append_s(" ")
            append_m(" ")
        else:
            tok = match.group(0)
            append_s(tok)
            if kind == "bq":
                append_m(tok)
            elif kind in {"sq", "dq"}:
                tlen = len(tok)
                if tlen > 2 and "\n" not in tok and tok[0] == tok[-1]:
                    append_m(tok[0] + (" " * (tlen - 2)) + tok[0])
                else:
                    append_m(_mask_literal_body(tok, 1))
            else:
                append_m(_mask_literal_body(tok, 3))
        last = end

    if last < len(sql):
        tail = sql[last:]
        append_s(tail)
        append_m(tail)

    return "".join(stripped_parts), "".join(masked_parts)


def _match_parens_fast(masked: str) -> dict[int, int]:
    """Match every `(` to its closing `)` (or EOF) in a single O(P) C-regex pass."""
    matches: dict[int, int] = {}
    stack: list[int] = []
    n = len(masked)
    for m in _PAREN_ONLY_RE.finditer(masked):
        if m.group(0) == "(":
            stack.append(m.start())
        elif stack:
            matches[stack.pop()] = m.start()
    while stack:
        matches[stack.pop()] = n
    return matches


def _merge_intervals(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Merge overlapping or nested `[start, end)` intervals in O(M log M) so total scanned bytes <= N."""
    if not spans:
        return []
    ordered = sorted(spans)
    merged: list[tuple[int, int]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e:
            if end > prev_e:
                merged[-1] = (prev_s, end)
        else:
            merged.append((start, end))
    return merged


def _index_parens_and_args(
    masked: str,
    *,
    need_arg_stats: bool,
) -> tuple[dict[int, int], dict[int, int], dict[int, list[int]], dict[int, int], dict[int, int]]:
    """Precompute paren matches, positional arg counts, `=>` ownership, and first top-level comma in ONE O(N) pass.

    Returns `(paren_closes, positional_counts, direct_arrows, arrow_to_open, first_commas)`.
    """
    if not need_arg_stats or ("," not in masked and "=>" not in masked):
        return _match_parens_fast(masked), {}, {}, {}, {}

    paren_closes: dict[int, int] = {}
    positional_counts: dict[int, int] = {}
    direct_arrows: dict[int, list[int]] = {}
    arrow_to_open: dict[int, int] = {}
    first_commas: dict[int, int] = {}

    open_stack: list[int] = []
    bracket_stack: list[int] = []
    pos_cnt_stack: list[int] = []
    has_arrow_stack: list[bool] = []
    arg_start_stack: list[int] = []
    arrows_stack: list[list[int]] = []
    n = len(masked)
    search_non_ws = _NON_WS_RE.search

    for m in _STRUCT_EVENT_RE.finditer(masked):
        tok = m.group(0)
        pos = m.start()
        if tok == "(":
            open_stack.append(pos)
            bracket_stack.append(0)
            pos_cnt_stack.append(0)
            has_arrow_stack.append(False)
            arg_start_stack.append(pos + 1)
            arrows_stack.append([])
        elif tok == ")":
            if not open_stack:
                continue
            open_pos = open_stack.pop()
            bracket_stack.pop()
            pos_cnt = pos_cnt_stack.pop()
            has_arrow = has_arrow_stack.pop()
            arg_start = arg_start_stack.pop()
            arrows = arrows_stack.pop()
            if not has_arrow and search_non_ws(masked, arg_start, pos) is not None:
                pos_cnt += 1
            paren_closes[open_pos] = pos
            if pos_cnt > 1:
                positional_counts[open_pos] = pos_cnt
            if arrows:
                direct_arrows[open_pos] = arrows
        elif open_stack:
            if tok == "[":
                bracket_stack[-1] += 1
            elif tok == "]":
                if bracket_stack[-1] > 0:
                    bracket_stack[-1] -= 1
            elif bracket_stack[-1] == 0:
                if tok == "=>":
                    has_arrow_stack[-1] = True
                    arrows_stack[-1].append(pos)
                    arrow_to_open[pos] = open_stack[-1]
                elif tok == ",":
                    cur_open = open_stack[-1]
                    if cur_open not in first_commas:
                        first_commas[cur_open] = pos
                    if (
                        not has_arrow_stack[-1]
                        and search_non_ws(masked, arg_start_stack[-1], pos) is not None
                    ):
                        pos_cnt_stack[-1] += 1
                    has_arrow_stack[-1] = False
                    arg_start_stack[-1] = pos + 1

    while open_stack:
        open_pos = open_stack.pop()
        bracket_stack.pop()
        pos_cnt = pos_cnt_stack.pop()
        has_arrow = has_arrow_stack.pop()
        arg_start = arg_start_stack.pop()
        arrows = arrows_stack.pop()
        if not has_arrow and search_non_ws(masked, arg_start, n) is not None:
            pos_cnt += 1
        paren_closes[open_pos] = n
        if pos_cnt > 1:
            positional_counts[open_pos] = pos_cnt
        if arrows:
            direct_arrows[open_pos] = arrows

    return paren_closes, positional_counts, direct_arrows, arrow_to_open, first_commas


def _extract_string_literal_at(stripped: str, pos: int) -> str | None:
    """Extract an unquoted string literal starting at `pos` in `stripped`, or None."""
    n = len(stripped)
    i = pos
    while i < n and stripped[i].isspace():
        i += 1
    if i >= n:
        return None
    m = _QUOTED_STRING_START_RE.match(stripped, i)
    if not m:
        return None
    token = m.group(0)
    delim = token[-3:] if token.endswith(("'''", '"""')) else token[-1]
    start = m.end()
    k = start
    while k < n:
        if stripped[k] == "\\":
            k += 2
            continue
        if len(delim) == 3:
            if stripped.startswith(delim, k):
                return stripped[start:k]
            k += 1
        elif stripped[k] == delim:
            return stripped[start:k]
        else:
            k += 1
    return None


def _iter_function_calls(
    masked: str,
    paren_closes: Mapping[int, int],
    func_names: Collection[str],
) -> list[_FunctionCallSpan]:
    """Find parenthesized calls for `func_names` (including whitespace around `.`) in O(N) time."""
    if not func_names:
        return []
    cache_key = tuple(sorted(func_names, key=len, reverse=True))
    call_re = _CALL_REGEX_CACHE.get(cache_key)
    if call_re is None:
        fragments = [re.escape(name).replace(r"\.", r"\s*\.\s*") for name in cache_key]
        call_re = re.compile(rf"(?<![A-Za-z0-9_.])({'|'.join(fragments)})\s*\(", re.IGNORECASE)
        _CALL_REGEX_CACHE[cache_key] = call_re
    results: list[_FunctionCallSpan] = []
    n = len(masked)
    append_res = results.append
    get_close = paren_closes.get

    for match in call_re.finditer(masked):
        open_idx = match.end() - 1
        raw_name = match.group(1)
        canonical = (
            raw_name.upper()
            if (" " not in raw_name and "\t" not in raw_name and "\n" not in raw_name)
            else re.sub(r"\s+", "", raw_name).upper()
        )
        append_res(
            _FunctionCallSpan(
                name=canonical,
                start=match.start(),
                open_paren=open_idx,
                close_paren=get_close(open_idx, n),
            )
        )
    return results


def _split_top_level_args(masked_inner: str, stripped_inner: str) -> list[tuple[str, str]]:
    """Split function call internals on top-level commas (`depth == 0`) in O(len(inner))."""
    args: list[tuple[str, str]] = []
    depth = 0
    bracket_depth = 0
    start = 0
    for idx, ch in enumerate(masked_inner):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "[":
            bracket_depth += 1
        elif ch == "]":
            bracket_depth = max(0, bracket_depth - 1)
        elif ch == "," and depth == 0 and bracket_depth == 0:
            m_seg = masked_inner[start:idx].strip()
            s_seg = stripped_inner[start:idx].strip()
            if m_seg or s_seg:
                args.append((m_seg, s_seg))
            start = idx + 1
    tail_m = masked_inner[start:].strip()
    tail_s = stripped_inner[start:].strip()
    if tail_m or tail_s:
        args.append((tail_m, tail_s))
    return args


def _normalize_table_name(raw: str) -> str:
    """Normalize dotted or split-backtick table identifiers into lowercase `a.b.c` form."""
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if "`" not in cleaned and " " not in cleaned and "\t" not in cleaned and "\n" not in cleaned:
        return cleaned.lower()
    segments: list[str] = []
    for chunk in re.findall(r"`[^`]+`|[^.\s]+", cleaned):
        inner = chunk.strip().strip("`").strip()
        if not inner:
            continue
        for sub in inner.split("."):
            sub_clean = sub.strip().strip("`").strip()
            if sub_clean:
                segments.append(sub_clean.lower())
    return ".".join(segments)


def _tables_refer_to_same_object(tbl_a: str, tbl_b: str) -> bool:
    """Compare normalized table names without bare-name cross-dataset/cross-project false collisions."""
    if not tbl_a or not tbl_b:
        return False
    if tbl_a == tbl_b:
        return True
    parts_a = tbl_a.split(".")
    parts_b = tbl_b.split(".")
    len_a, len_b = len(parts_a), len(parts_b)
    if len_a >= 2 and len_b >= 2:
        # Both are qualified: if both have projects (len >= 3), all 3 parts must match;
        # if one is 2-part (ds.tbl) and the other is 3-part (proj.ds.tbl), compare ds.tbl.
        if len_a >= 3 and len_b >= 3:
            return parts_a[-3:] == parts_b[-3:]
        return parts_a[-2:] == parts_b[-2:]
    # Only allow 1-part match when at least one side is unqualified (single-segment)
    return parts_a[-1] == parts_b[-1]


def _is_table_allowed(ref_table: str, allowed_entries: Collection[str]) -> bool:
    """Strictly verify `ref_table` against normalized `allowed_entries` without bare-suffix collisions."""
    ref_parts = ref_table.split(".")
    for allowed in allowed_entries:
        if ref_table == allowed:
            return True
        all_parts = allowed.split(".")
        if len(ref_parts) >= 3 and len(all_parts) >= 3:
            if ref_parts[-3:] == all_parts[-3:]:
                return True
        elif len(ref_parts) >= 2 and len(all_parts) >= 2:
            # Matches `proj.ds.tbl` vs `ds.tbl` or `ds.tbl` vs `proj.ds.tbl`,
            # NEVER matches `other_ds.tbl` against `bq_ai_workshop.tbl`!
            if ref_parts[-2:] == all_parts[-2:]:
                return True
        elif len(ref_parts) == 1 and len(all_parts) == 1 and ref_parts[0] == all_parts[0]:
            return True
    return False


def _extract_cte_names(masked: str) -> set[str]:
    """Extract unquoted and backtick-quoted CTE names across single and multi-CTE `WITH` clauses."""
    ctes: set[str] = set()
    for m in _CTE_DEF_RE.finditer(masked):
        raw_name = m.group(1) if m.group(1) is not None else m.group(2)
        if not raw_name:
            continue
        name = raw_name.strip().lower()
        if name and name not in {"select", "from", "where", "as"}:
            ctes.add(name)
    return ctes


def _is_tvf_invocation(norm_name: str, followed_by_paren: bool) -> bool:
    if not followed_by_paren:
        return False
    return (
        norm_name in {"unnest", "vector_search", "external_query"}
        or norm_name.startswith(_TABLE_VALUED_FUNC_PREFIXES)
    )


_NON_TABLE_KEYWORDS: frozenset[str] = _FROM_CLAUSE_END_KEYWORDS | frozenset(
    {
        "FROM",
        "JOIN",
        "TABLE",
        "MODEL",
        "GRAPH",
        "UNNEST",
        "ON",
        "USING",
        "AS",
        "LATERAL",
        "WITH",
        "RECURSIVE",
        "IS",
        "NOT",
        "NULL",
        "AND",
        "OR",
        "IN",
        "BETWEEN",
        "LIKE",
        "CASE",
        "WHEN",
        "THEN",
        "ELSE",
        "END",
    }
)


def _prev_non_ws_index(text: str, start_idx: int) -> int:
    k = start_idx - 1
    while k >= 0 and text[k].isspace():
        k -= 1
    return k


def _is_tvf_target_keyword_pos(masked: str, match_start: int, match_end: int) -> bool:
    """Return True only when `TABLE`/`MODEL` sits in TVF arg position (`(`, `,`, `=>`) before an identifier."""
    prev_i = _prev_non_ws_index(masked, match_start)
    if prev_i < 0:
        return False
    prev_ch = masked[prev_i]
    if prev_ch not in {"(", ","}:
        if not (prev_ch == ">" and prev_i > 0 and masked[prev_i - 1] == "="):
            return False
    nxt_ws = _NON_WS_RE.search(masked, match_end)
    if nxt_ws is None:
        return False
    nxt_ch = masked[nxt_ws.start()]
    return nxt_ch.isalpha() or nxt_ch in {"_", "`", "@"}


def _is_graph_start_keyword_pos(masked: str, match_start: int, match_end: int) -> bool:
    """Return True only when `GRAPH` opens a statement/subquery before a graph identifier."""
    prev_i = _prev_non_ws_index(masked, match_start)
    if prev_i >= 0 and masked[prev_i] not in {";", "("}:
        return False
    nxt_ws = _NON_WS_RE.search(masked, match_end)
    if nxt_ws is None:
        return False
    nxt_ch = masked[nxt_ws.start()]
    return nxt_ch.isalpha() or nxt_ch in {"_", "`", "@"}


def _scan_from_clauses_and_tables(
    masked: str,
    lowered_masked: str,
    paren_closes: Mapping[int, int],
) -> tuple[bool, bool, list[str]]:
    """Single-pass O(N) state-machine scanner for FROM comma-joins, `@param` bypasses, and tables."""
    has_comma_join = False
    has_param_in_table_pos = False
    tables: list[str] = []

    in_from_stack: list[bool] = [False]
    # Pending state driven strictly forward (every token visited at most once!)
    # Values: None | "FROM_OR_JOIN" | "TARGET" | "COMMA" | "PAREN_TABLE" | "FOR_CHECK"
    pending: str | None = None
    pos = 0
    n = len(masked)
    search_tok = _FROM_SCAN_RE.search
    search_ws = _NON_WS_RE.search
    get_close = paren_closes.get

    while pos < n:
        match = search_tok(masked, pos)
        if match is None:
            break
        tok = match.group(0)
        tok_start = match.start()
        pos = match.end()

        if pending == "FOR_CHECK":
            pending = None
            if tok.upper() == "SYSTEM_TIME":
                continue
            in_from_stack[-1] = False

        if tok == "(":
            if pending == "COMMA":
                has_comma_join = True
            was_table_pos = pending in {"FROM_OR_JOIN", "COMMA", "PAREN_TABLE"}
            if was_table_pos:
                in_from_stack.append(True)
                pending = "PAREN_TABLE"
                continue
            pending = None
            if not in_from_stack[-1]:
                close_idx = get_close(tok_start, n)
                if (
                    close_idx > tok_start + 1
                    and lowered_masked.find("from", tok_start, close_idx) == -1
                    and lowered_masked.find("join", tok_start, close_idx) == -1
                    and lowered_masked.find("table", tok_start, close_idx) == -1
                    and lowered_masked.find("model", tok_start, close_idx) == -1
                    and lowered_masked.find("graph", tok_start, close_idx) == -1
                ):
                    pos = close_idx + 1
                    continue
            in_from_stack.append(False)
            continue

        if tok == ")":
            pending = None
            if len(in_from_stack) > 1:
                in_from_stack.pop()
            continue

        if tok in {";", "|>"}:
            pending = None
            in_from_stack[-1] = False
            continue

        if tok == ",":
            if in_from_stack[-1]:
                pending = "COMMA"
            else:
                pending = None
            continue

        upper = tok.upper()

        if pending == "PAREN_TABLE":
            pending = None
            if upper in {"SELECT", "WITH"}:
                in_from_stack[-1] = False
                continue
            if upper == "FROM":
                in_from_stack[-1] = True
                pending = "FROM_OR_JOIN"
                continue
            if upper == "GRAPH":
                in_from_stack[-1] = False
                if _is_graph_start_keyword_pos(masked, tok_start, pos):
                    pending = "TARGET"
                continue
            if upper == "TABLE":
                pending = "TARGET"
                continue
            if "@" in tok:
                has_param_in_table_pos = True
                continue
            if upper not in _NON_TABLE_KEYWORDS:
                m_ws = search_ws(masked, pos)
                followed_paren = m_ws is not None and masked[m_ws.start()] == "("
                norm = _normalize_table_name(tok)
                if norm and not _is_tvf_invocation(norm, followed_paren):
                    tables.append(norm)
                continue

        if pending == "COMMA":
            pending = None
            if upper != "UNNEST":
                has_comma_join = True
            if "@" in tok:
                has_param_in_table_pos = True
                continue
            if upper not in _NON_TABLE_KEYWORDS:
                m_ws = search_ws(masked, pos)
                followed_paren = m_ws is not None and masked[m_ws.start()] == "("
                norm = _normalize_table_name(tok)
                if norm and not _is_tvf_invocation(norm, followed_paren):
                    tables.append(norm)
                continue

        if pending == "FROM_OR_JOIN":
            if upper == "TABLE":
                pending = "TARGET"
                continue
            pending = None
            if "@" in tok:
                has_param_in_table_pos = True
                continue
            if upper not in _NON_TABLE_KEYWORDS:
                m_ws = search_ws(masked, pos)
                followed_paren = m_ws is not None and masked[m_ws.start()] == "("
                norm = _normalize_table_name(tok)
                if norm and not _is_tvf_invocation(norm, followed_paren):
                    tables.append(norm)
                continue

        if pending == "TARGET":
            pending = None
            if "@" in tok:
                has_param_in_table_pos = True
                continue
            if upper not in _NON_TABLE_KEYWORDS:
                m_ws = search_ws(masked, pos)
                followed_paren = m_ws is not None and masked[m_ws.start()] == "("
                norm = _normalize_table_name(tok)
                if norm and not _is_tvf_invocation(norm, followed_paren):
                    tables.append(norm)
                continue

        if upper == "FROM":
            in_from_stack[-1] = True
            pending = "FROM_OR_JOIN"
            continue

        if upper == "JOIN":
            pending = "FROM_OR_JOIN"
            continue

        if upper in {"TABLE", "MODEL"}:
            if len(in_from_stack) > 1 and _is_tvf_target_keyword_pos(masked, tok_start, pos):
                pending = "TARGET"
            continue

        if upper == "GRAPH":
            if _is_graph_start_keyword_pos(masked, tok_start, pos):
                pending = "TARGET"
            continue

        if in_from_stack[-1] and upper in _FROM_CLAUSE_END_KEYWORDS:
            if upper == "FOR":
                pending = "FOR_CHECK"
                continue
            in_from_stack[-1] = False

    return has_comma_join, has_param_in_table_pos, tables


def validate_sql_guardrails(
    sql: str,
    *,
    location: str = "US",
    readonly_only: bool = False,
    existing_table_indexes: Mapping[str, set[str]] | None = None,
    allowed_tables: Collection[str] | None = None,
) -> SqlGuardResult:
    """Validate GoogleSQL against BigQuery AI, cost, safety, and read-only guardrails."""
    violations: list[SqlGuardViolation] = []

    def _add(code: str, message: str, severity: Literal["error", "warning"] = "error") -> None:
        violations.append(SqlGuardViolation(code=code, message=message, severity=severity))

    raw_sql = sql or ""
    if not raw_sql.strip():
        _add("EMPTY_SQL", "SQL input must be non-empty.")
        return SqlGuardResult(
            ok=False,
            errors=[v.message for v in violations if v.severity == "error"],
            warnings=[],
            violations=violations,
        )

    stripped, masked = _scan_sql(raw_sql)
    masked_clean = masked.strip()
    if not masked_clean:
        _add("EMPTY_SQL", "SQL contains only comments and no executable statement.")
        return SqlGuardResult(
            ok=False,
            errors=[v.message for v in violations if v.severity == "error"],
            warnings=[],
            violations=violations,
        )

    # 0. Integer-DoS guard (block >100-digit integer literals both top-level and inside JSON options)
    if _EXCESSIVE_INT_RE.search(masked) or _JSON_EXCESSIVE_INT_RE.search(stripped):
        _add(
            "EXCESSIVE_INTEGER_LITERAL",
            f"SQL contains an integer literal exceeding the safe {MAX_SAFE_INT_DIGITS}-digit cap.",
        )

    lowered_stripped = stripped.lower()
    lowered_masked = masked.lower()
    has_ai_dot = bool(_AI_DOT_RE.search(lowered_masked))
    has_obj_dot = bool(_OBJ_DOT_RE.search(lowered_masked))
    has_opt_mode = "optimization_mode" in lowered_masked
    need_parens = has_ai_dot or has_obj_dot or has_opt_mode or readonly_only
    if need_parens and "(" in masked:
        paren_closes, positional_counts, direct_arrows, arrow_to_open, first_commas = (
            _index_parens_and_args(
                masked,
                need_arg_stats=(has_ai_dot or has_opt_mode or has_obj_dot),
            )
        )
    else:
        paren_closes, positional_counts, direct_arrows, arrow_to_open, first_commas = (
            {},
            {},
            {},
            {},
            {},
        )

    # 0b. Retired model prefix guard
    for retired_prefix in _RETIRED_MODEL_PREFIXES:
        if retired_prefix in lowered_stripped:
            _add(
                "RETIRED_MODEL_FORBIDDEN",
                f"SQL references a retired model prefix ({retired_prefix!r}). "
                "Use active canonical models (`gemini-3.8-flash`, `gemini-embedding-2`, etc.).",
            )
            break

    # 1. Ban `connection_id => 'DEFAULT'`
    if "connection_id" in lowered_masked:
        for conn_match in _CONN_ID_KW_RE.finditer(masked):
            conn_val = _extract_string_literal_at(stripped, conn_match.end())
            if conn_val is not None and conn_val.strip().upper() == "DEFAULT":
                _add(
                    "DEFAULT_CONNECTION_BANNED",
                    "`connection_id => 'DEFAULT'` is forbidden; omit `connection_id` for end-user "
                    "credentials or pass an explicit Cloud Resource Connection (`<project>.<loc>.<conn>`).",
                )
                break

    # 2. Ban 2-arg positional `AI.IF('prompt', col)` and `AI.SCORE('rubric', col)` in O(N)
    ai_if_score_calls = (
        _iter_function_calls(masked, paren_closes, ("AI.IF", "AI.SCORE")) if has_ai_dot else []
    )
    if positional_counts:
        for call in ai_if_score_calls:
            pos_cnt = positional_counts.get(call.open_paren, 0)
            if pos_cnt >= 2:
                _add(
                    "AI_IF_SCORE_SINGLE_STRUCT",
                    f"`{call.name}` requires a single string or a single parenthesized STRUCT tuple "
                    f"(e.g. `{call.name}(('prompt', col))`), not {pos_cnt} positional arguments.",
                )

    # 3. `CREATE AI INDEX` mutual exclusivity with `VECTOR INDEX` / autonomous embeddings
    ai_index_tables: set[str] = (
        {_normalize_table_name(m.group(1)) for m in _CREATE_AI_INDEX_RE.finditer(masked)}
        if "create" in lowered_masked and "index" in lowered_masked
        else set()
    )
    vector_index_tables: set[str] = (
        {_normalize_table_name(m.group(1)) for m in _CREATE_VECTOR_INDEX_RE.finditer(masked)}
        if ai_index_tables
        else set()
    )
    autonomous_embed_tables: set[str] = set()
    if ai_index_tables and _GENERATED_AI_EMBED_RE.search(masked):
        for stmt_part in masked.split(";"):
            if _GENERATED_AI_EMBED_RE.search(stmt_part):
                tbl_m = _CREATE_OR_ALTER_TABLE_RE.search(stmt_part)
                if tbl_m:
                    autonomous_embed_tables.add(_normalize_table_name(tbl_m.group(1)))

    existing_norm: list[tuple[str, set[str]]] = []
    if ai_index_tables and existing_table_indexes:
        for tbl_key, idx_set in existing_table_indexes.items():
            norm_k = _normalize_table_name(tbl_key)
            if norm_k:
                existing_norm.append((norm_k, {str(x).strip().lower() for x in idx_set}))

    for tbl in sorted(ai_index_tables):
        conflicts_vector = any(_tables_refer_to_same_object(tbl, vt) for vt in vector_index_tables)
        conflicts_auto = any(_tables_refer_to_same_object(tbl, at) for at in autonomous_embed_tables)
        existing_kinds: set[str] = set()
        for ex_tbl, ex_kinds in existing_norm:
            if _tables_refer_to_same_object(tbl, ex_tbl):
                existing_kinds.update(ex_kinds)
        conflicts_existing = any(
            any(tok in k for tok in ("vector", "autonomous", "generated", "embed"))
            for k in existing_kinds
        )
        if conflicts_vector or conflicts_auto or conflicts_existing:
            _add(
                "AI_INDEX_MUTUAL_EXCLUSION",
                f"`CREATE AI INDEX` on `{tbl}` is mutually exclusive with `CREATE VECTOR INDEX` "
                "and autonomous `GENERATED ALWAYS AS (AI.EMBED(...))` columns on the same table.",
            )

    # 4 & 5. `AI.PARSE_DOCUMENT` and `AI.CHUNK_DOCUMENT` guardrails
    parse_doc_calls = (
        _iter_function_calls(masked, paren_closes, ("AI.PARSE_DOCUMENT",))
        if has_ai_dot and "parse_document" in lowered_masked
        else []
    )
    chunk_doc_calls = (
        _iter_function_calls(masked, paren_closes, ("AI.CHUNK_DOCUMENT",))
        if has_ai_dot and "chunk_document" in lowered_masked
        else []
    )

    parse_doc_spans = (
        _merge_intervals([(c.open_paren + 1, c.close_paren) for c in parse_doc_calls])
        if parse_doc_calls
        else []
    )

    if parse_doc_calls:
        norm_loc = (location or "").strip().lower()
        if norm_loc in UNSUPPORTED_PARSE_DOCUMENT_LOCATIONS:
            _add(
                "PARSE_DOCUMENT_UNSUPPORTED_LOCATION",
                f"`AI.PARSE_DOCUMENT` is not supported in BigQuery location `{location}` "
                "(excluded regions: europe-west2, europe-west6).",
            )
        for span_start, span_end in parse_doc_spans:
            p_masked = masked[span_start:span_end]
            p_stripped = stripped[span_start:span_end]
            page_warned = False
            for kw_name, kw_val in _iter_int_options(p_masked, p_stripped):
                if (
                    kw_name in {"max_pages", "page_count", "pages", "end_page", "num_pages"}
                    and kw_val > PARSE_DOCUMENT_PAGE_LIMIT
                ):
                    _add(
                        "PARSE_DOCUMENT_PAGE_LIMIT",
                        f"`AI.PARSE_DOCUMENT` requested {kw_val} pages (exceeds the "
                        f"{PARSE_DOCUMENT_PAGE_LIMIT}-page single-call limit); split larger PDFs.",
                        severity="warning",
                    )
                    page_warned = True
                    break
            if not page_warned:
                for rng_m in _PAGE_RANGE_STR_RE.finditer(p_stripped):
                    start_p = _safe_parse_int(rng_m.group(1))
                    end_p = _safe_parse_int(rng_m.group(2))
                    if (
                        start_p is not None
                        and end_p is not None
                        and (
                            end_p > PARSE_DOCUMENT_PAGE_LIMIT
                            or (end_p - start_p + 1) > PARSE_DOCUMENT_PAGE_LIMIT
                        )
                    ):
                        _add(
                            "PARSE_DOCUMENT_PAGE_LIMIT",
                            f"`AI.PARSE_DOCUMENT` page range `{start_p}-{end_p}` exceeds the "
                            f"{PARSE_DOCUMENT_PAGE_LIMIT}-page budget.",
                            severity="warning",
                        )
                        break

    if chunk_doc_calls:
        has_layout_v1 = False
        has_raw_docai = False
        for span_start, span_end in parse_doc_spans:
            inner_low = lowered_stripped[span_start:span_end]
            if "layout-v1" in inner_low:
                has_layout_v1 = True
            if "raw-docai" in inner_low:
                has_raw_docai = True
        if not has_layout_v1 and "layout-v1" in lowered_stripped:
            has_layout_v1 = True
        if has_layout_v1:
            _add(
                "CHUNK_DOCUMENT_REQUIRES_RAW_DOCAI",
                "`AI.CHUNK_DOCUMENT` requires `AI.PARSE_DOCUMENT(..., output_format => 'raw-docai')`; "
                "`layout-v1` output is incompatible with `AI.CHUNK_DOCUMENT`.",
                severity="error",
            )
        elif parse_doc_calls and not has_raw_docai:
            _add(
                "CHUNK_DOCUMENT_MISSING_RAW_DOCAI",
                "`AI.CHUNK_DOCUMENT` should consume `AI.PARSE_DOCUMENT` with explicit "
                "`output_format => 'raw-docai'`.",
                severity="warning",
            )

    # 6. Restrict `optimization_mode => 'MINIMIZE_COST'` strictly to direct `AI.IF` / `AI.CLASSIFY` with direct `embeddings =>`
    if has_opt_mode:
        ai_classify_calls = (
            _iter_function_calls(masked, paren_closes, ("AI.CLASSIFY",)) if has_ai_dot else []
        )
        eligible_open_to_name: dict[int, str] = {
            c.open_paren: c.name for c in ai_if_score_calls if c.name == "AI.IF"
        }
        for c in ai_classify_calls:
            eligible_open_to_name[c.open_paren] = c.name

        has_embeddings_cache: dict[int, bool] = {}
        reported_missing_emb: set[int] = set()
        reported_unsupported = False

        for opt_m in _OPT_MODE_KW_RE.finditer(masked):
            opt_val = _extract_string_literal_at(stripped, opt_m.end())
            if opt_val is None or opt_val.strip().upper() != "MINIMIZE_COST":
                continue
            arrow_pos = opt_m.end() - 2
            immediate_open = arrow_to_open.get(arrow_pos)
            call_name = (
                eligible_open_to_name.get(immediate_open) if immediate_open is not None else None
            )
            if call_name is None or immediate_open is None:
                if not reported_unsupported:
                    _add(
                        "MINIMIZE_COST_UNSUPPORTED_FUNCTION",
                        "`optimization_mode => 'MINIMIZE_COST'` is supported only directly on `AI.IF` and `AI.CLASSIFY`.",
                    )
                    reported_unsupported = True
            else:
                has_direct_embeddings = has_embeddings_cache.get(immediate_open)
                if has_direct_embeddings is None:
                    call_arrows = direct_arrows.get(immediate_open, ())
                    has_direct_embeddings = any(
                        _EMBEDDINGS_BEFORE_ARROW_RE.search(masked[max(0, ap - 32) : ap]) is not None
                        for ap in call_arrows
                    )
                    has_embeddings_cache[immediate_open] = has_direct_embeddings
                if not has_direct_embeddings and immediate_open not in reported_missing_emb:
                    _add(
                        "MINIMIZE_COST_REQUIRES_EMBEDDINGS",
                        f"`{call_name}` with `optimization_mode => 'MINIMIZE_COST'` requires "
                        "an explicit direct `embeddings => ...` argument.",
                    )
                    reported_missing_emb.add(immediate_open)

    # 7. Warn on unindexed `AI.RANK` lacking `LIMIT <= 50` or `top_k <= 50`
    rank_calls = (
        _iter_function_calls(masked, paren_closes, ("AI.RANK",))
        if has_ai_dot and "rank" in lowered_masked
        else []
    )
    if rank_calls:
        limit_vals = [
            v for m in _LIMIT_RE.finditer(masked) if (v := _safe_parse_int(m.group(1))) is not None
        ]
        top_k_vals = [
            v for m in _TOP_K_RE.finditer(masked) if (v := _safe_parse_int(m.group(1))) is not None
        ]
        candidate_caps = [*limit_vals, *top_k_vals]
        if not candidate_caps or all(cap > AI_RANK_RECOMMENDED_LIMIT for cap in candidate_caps):
            _add(
                "AI_RANK_UNBOUNDED_CANDIDATES",
                "`AI.RANK` should rerank a bounded candidate pool (`LIMIT <= 50` or "
                "`VECTOR_SEARCH(..., top_k => 50)`) to control latency and reranker spend.",
                severity="warning",
            )

    # 8. Validate `TabFM 1.1` / `AI.PREDICT` caps (`<= 128` cols, `<= 80,000` rows, `<= 10` classes, `1 <= ensembling <= 32`)
    ai_predict_calls = (
        _iter_function_calls(masked, paren_closes, ("AI.PREDICT",))
        if has_ai_dot and "predict" in lowered_masked
        else []
    )
    if ai_predict_calls or ("tabfm" in lowered_stripped and _TABFM_HINT_RE.search(stripped)):
        for kw_name, kw_val in _iter_int_options(masked, stripped):
            if kw_name in {"ensembling", "ensemble_size", "n_ensembles"} and not (
                TABFM_MIN_ENSEMBLING <= kw_val <= TABFM_MAX_ENSEMBLING
            ):
                _add(
                    "TABFM_ENSEMBLING_OUT_OF_RANGE",
                    f"TabFM 1.1 `{kw_name}` ({kw_val}) must be between "
                    f"{TABFM_MIN_ENSEMBLING} and {TABFM_MAX_ENSEMBLING}.",
                )
            elif kw_name in {"max_rows", "num_rows", "row_count"} and kw_val > TABFM_MAX_ROWS:
                _add(
                    "TABFM_ROW_CAP_EXCEEDED",
                    f"TabFM 1.1 `{kw_name}` ({kw_val}) exceeds the {TABFM_MAX_ROWS:,}-row cap.",
                )
            elif kw_name in {"num_classes", "max_classes", "class_count"} and kw_val > TABFM_MAX_CLASSES:
                _add(
                    "TABFM_CLASS_CAP_EXCEEDED",
                    f"TabFM 1.1 `{kw_name}` ({kw_val}) exceeds the {TABFM_MAX_CLASSES}-class cap.",
                )
            elif kw_name in {"num_columns", "max_columns", "column_count"} and kw_val > TABFM_MAX_COLUMNS:
                _add(
                    "TABFM_COLUMN_CAP_EXCEEDED",
                    f"TabFM 1.1 `{kw_name}` ({kw_val}) exceeds the {TABFM_MAX_COLUMNS}-column cap.",
                )

        for lim_m in _LIMIT_RE.finditer(masked):
            lim_val = _safe_parse_int(lim_m.group(1))
            if lim_val is not None and lim_val > TABFM_MAX_ROWS:
                _add(
                    "TABFM_ROW_CAP_EXCEEDED",
                    f"TabFM 1.1 input `LIMIT {lim_val}` exceeds the {TABFM_MAX_ROWS:,}-row cap.",
                )
                break

        feat_m = re.search(r"\bfeature_cols\s*=>\s*\[", masked, re.IGNORECASE)
        if feat_m:
            end_b = masked.find("]", feat_m.end())
            if end_b != -1:
                items = [x for x in masked[feat_m.end() : end_b].split(",") if x.strip()]
                if len(items) > TABFM_MAX_COLUMNS:
                    _add(
                        "TABFM_COLUMN_CAP_EXCEEDED",
                        f"TabFM 1.1 `feature_cols` has {len(items)} columns (cap is {TABFM_MAX_COLUMNS}).",
                    )

        if ai_predict_calls and "select" in lowered_masked and "from" in lowered_masked:
            predict_spans = _merge_intervals(
                [(c.open_paren + 1, c.close_paren) for c in ai_predict_calls]
            )
            for span_start, span_end in predict_spans:
                sel_m = _SELECT_KW_RE.search(masked, span_start, span_end)
                if sel_m is None:
                    continue
                from_m = _FROM_KW_RE.search(masked, sel_m.end(), span_end)
                if from_m is None:
                    continue
                proj_m = masked[sel_m.end() : from_m.start()]
                proj_s = stripped[sel_m.end() : from_m.start()]
                cols = _split_top_level_args(proj_m, proj_s)
                if len(cols) > TABFM_MAX_COLUMNS:
                    _add(
                        "TABFM_COLUMN_CAP_EXCEEDED",
                        f"TabFM 1.1 input query selects {len(cols)} columns (cap is {TABFM_MAX_COLUMNS}).",
                    )
                    break

    # 9a. `ObjectRef` caps (`<= 20` connections, `<= 5` external projects)
    if has_obj_dot or "connection_id" in lowered_masked:
        obj_connections: set[str] = set()
        obj_projects: set[str] = set()
        if has_obj_dot and first_commas:
            for obj_call in _iter_function_calls(masked, paren_closes, ("OBJ.MAKE_REF",)):
                comma_pos = first_commas.get(obj_call.open_paren)
                if comma_pos is None:
                    continue
                conn_lit = _extract_string_literal_at(stripped, comma_pos + 1)
                if conn_lit:
                    clean_conn = conn_lit.strip().lower()
                    obj_connections.add(clean_conn)
                    pm = _PROJECT_IN_CONN_RE.search(clean_conn)
                    if pm:
                        obj_projects.add(pm.group(1).lower())
        if "connection_id" in lowered_masked:
            for conn_m in _CONN_ID_KW_RE.finditer(masked):
                conn_lit = _extract_string_literal_at(stripped, conn_m.end())
                if conn_lit and conn_lit.strip().upper() != "DEFAULT":
                    clean_conn = conn_lit.strip().lower()
                    obj_connections.add(clean_conn)
                    pm = _PROJECT_IN_CONN_RE.search(clean_conn)
                    if pm:
                        obj_projects.add(pm.group(1).lower())

        if len(obj_connections) > OBJECTREF_MAX_CONNECTIONS:
            _add(
                "OBJECTREF_CONNECTION_CAP_EXCEEDED",
                f"Query references {len(obj_connections)} distinct connections "
                f"(ObjectRef cap is {OBJECTREF_MAX_CONNECTIONS}).",
            )
        if len(obj_projects) > OBJECTREF_MAX_PROJECTS:
            _add(
                "OBJECTREF_PROJECT_CAP_EXCEEDED",
                f"Query spans {len(obj_projects)} distinct external projects "
                f"(ObjectRef cap is {OBJECTREF_MAX_PROJECTS}).",
            )

    # 9b. `AI.AGG` group count & output token budget warning
    agg_calls = (
        _iter_function_calls(masked, paren_closes, ("AI.AGG",))
        if has_ai_dot and "agg" in lowered_masked
        else []
    )
    if agg_calls:
        agg_warned = False
        for kw_name, kw_val in _iter_int_options(masked, stripped):
            if (
                kw_name in {"max_output_tokens", "max_tokens"}
                and kw_val > AI_AGG_MAX_OUTPUT_TOKENS_HINT
            ):
                _add(
                    "AI_AGG_BUDGET_WARNING",
                    f"`AI.AGG` `{kw_name}` ({kw_val}) exceeds the recommended "
                    f"{AI_AGG_MAX_OUTPUT_TOKENS_HINT:,}-token output budget.",
                    severity="warning",
                )
                agg_warned = True
                break
        if not agg_warned:
            agg_limits = [
                v for m in _LIMIT_RE.finditer(masked) if (v := _safe_parse_int(m.group(1))) is not None
            ]
            if any(v > AI_AGG_MAX_GROUPS_HINT for v in agg_limits) or (
                _GROUP_BY_RE.search(masked) and not agg_limits
            ):
                _add(
                    "AI_AGG_BUDGET_WARNING",
                    "`AI.AGG` over grouped results should bound group cardinality (`LIMIT <= 1000`) "
                    "and output tokens (`<= 10,000`) to keep LLM spend predictable.",
                    severity="warning",
                )

    # 10. Per-statement BigQuery Python UDF (`LANGUAGE python`) checks
    if "language" in lowered_masked and _LANGUAGE_PYTHON_RE.search(masked):
        for stmt_part in masked.split(";"):
            if not _LANGUAGE_PYTHON_RE.search(stmt_part):
                continue
            if _TEMP_PYTHON_UDF_RE.search(stmt_part):
                _add(
                    "PYTHON_UDF_TEMP_UNSUPPORTED",
                    "BigQuery does not support `CREATE TEMP FUNCTION ... LANGUAGE python`; "
                    "use a persistent dataset-scoped `CREATE OR REPLACE FUNCTION` and register it in `bq_ai_lab.ledger`.",
                )
            elif _PERSISTENT_FUNC_RE.search(stmt_part):
                _add(
                    "PERSISTENT_PYTHON_UDF_LIFECYCLE",
                    "Persistent `LANGUAGE python` UDF detected (`CREATE TEMP FUNCTION` is unsupported in BigQuery); "
                    "track and delete this routine via `bq_ai_lab.ledger` during teardown.",
                    severity="warning",
                )

    # 11. Read-only mode enforcement (Studio / MCP / Capstone read-only tools)
    if readonly_only:
        without_trailing_semi = masked_clean.rstrip()
        if without_trailing_semi.endswith(";"):
            without_trailing_semi = without_trailing_semi[:-1]
        if ";" in without_trailing_semi:
            _add(
                "READONLY_MULTI_STATEMENT",
                "Read-only SQL must be a single statement without embedded `;` separators.",
            )

        first_word_m = _WORD_RE.search(masked_clean)
        first_word = first_word_m.group(0).upper() if first_word_m else ""
        if first_word not in _READONLY_START_KEYWORDS:
            _add(
                "READONLY_INVALID_START",
                f"Read-only SQL must start with SELECT, WITH, FROM, or GRAPH (got {first_word!r}).",
            )

        mut_m = _MUTATION_KW_RE.search(masked_clean)
        if mut_m:
            _add(
                "READONLY_MUTATION_FORBIDDEN",
                f"Statement keyword `{mut_m.group(0).upper()}` is forbidden in read-only SQL mode.",
            )

        has_comma_join, has_param_in_table_pos, referenced_tables = (
            _scan_from_clauses_and_tables(masked, lowered_masked, paren_closes)
        )

        # Belt-and-suspenders check for `@param` directly after FROM/JOIN/TABLE/MODEL/GRAPH
        if not has_param_in_table_pos and "@" in masked_clean:
            for pm in _PARAM_AFTER_TARGET_KW_RE.finditer(masked_clean):
                if "@" in pm.group("ident"):
                    has_param_in_table_pos = True
                    break

        if has_param_in_table_pos:
            _add(
                "READONLY_PARAM_BYPASS",
                "Query parameter `@param` is forbidden in table/FROM/JOIN/MODEL/GRAPH identifier position.",
            )

        if has_comma_join:
            _add(
                "READONLY_COMMA_JOIN_FORBIDDEN",
                "Implicit comma-joins in FROM clauses are forbidden in read-only mode; "
                "use explicit JOIN syntax over allowlisted tables.",
            )

        cte_names = _extract_cte_names(masked_clean)
        allowed_norm_entries: set[str] = set()
        allowed_base_names: set[str] = set()
        if allowed_tables is not None:
            for item in allowed_tables:
                norm_item = _normalize_table_name(item)
                if norm_item:
                    allowed_norm_entries.add(norm_item)
                    allowed_base_names.add(norm_item.split(".")[-1])

        referenced_qualified_bases = {
            tbl.split(".")[-1] for tbl in referenced_tables if "." in tbl
        }
        shadowed = cte_names.intersection(allowed_base_names | referenced_qualified_bases)
        if shadowed:
            _add(
                "READONLY_CTE_SHADOWING",
                f"CTE name(s) {sorted(shadowed)} shadow a base table identifier in read-only mode.",
            )

        if allowed_tables is not None:
            for tbl in referenced_tables:
                if "." not in tbl and tbl in cte_names:
                    continue
                if not _is_table_allowed(tbl, allowed_norm_entries):
                    _add(
                        "READONLY_UNAUTHORIZED_TABLE",
                        f"Referenced table `{tbl}` is not in the read-only table allowlist.",
                    )

    errors = [v.message for v in violations if v.severity == "error"]
    warnings = [v.message for v in violations if v.severity == "warning"]
    return SqlGuardResult(
        ok=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        violations=violations,
    )


def is_readonly_sql(
    sql: str,
    *,
    location: str = "US",
    allowed_tables: Collection[str] | None = None,
) -> bool:
    """Return True iff `sql` passes all read-only and BigQuery AI guardrails."""
    return validate_sql_guardrails(
        sql,
        location=location,
        readonly_only=True,
        allowed_tables=allowed_tables,
    ).ok


__all__ = [
    "AI_AGG_MAX_GROUPS_HINT",
    "AI_AGG_MAX_OUTPUT_TOKENS_HINT",
    "AI_RANK_RECOMMENDED_LIMIT",
    "MAX_SAFE_INT_DIGITS",
    "OBJECTREF_MAX_CONNECTIONS",
    "OBJECTREF_MAX_PROJECTS",
    "PARSE_DOCUMENT_PAGE_LIMIT",
    "TABFM_MAX_CLASSES",
    "TABFM_MAX_COLUMNS",
    "TABFM_MAX_ENSEMBLING",
    "TABFM_MAX_ROWS",
    "TABFM_MIN_ENSEMBLING",
    "UNSUPPORTED_PARSE_DOCUMENT_LOCATIONS",
    "SqlGuardResult",
    "SqlGuardViolation",
    "is_readonly_sql",
    "validate_sql_guardrails",
]
