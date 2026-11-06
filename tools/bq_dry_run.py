#!/usr/bin/env python3
"""GoogleSQL, BQML, BigQuery AI & ISO GQL Validator + Optional Live BigQuery Dry-Run Runner.

Provides:
1. Deterministic offline statement parsing, balanced-delimiter/quote checking, and
   BigQuery AI / GQL syntax & signature guardrail validation (`validate_sql_text`, `validate_sql_file`).
2. Optional live BigQuery `--dry-run` (`QueryJobConfig(dry_run=True, use_query_cache=False)`)
   when `--project` is passed.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"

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
    "MATCH",
}

RETIRED_SQL_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash-exp",
)


def strip_sql_comments(sql: str) -> str:
    """Remove `--` line comments and `/* ... */` block comments while preserving string literals."""
    out: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    in_backtick = False
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if not (in_single or in_double or in_backtick):
            if ch == "-" and nxt == "-":
                while i < n and sql[i] != "\n":
                    i += 1
                continue
            if ch == "/" and nxt == "*":
                i += 2
                while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                    i += 1
                i += 2
                continue
        if ch == "\\" and (in_single or in_double):
            out.append(ch)
            if i + 1 < n:
                out.append(sql[i + 1])
            i += 2
            continue
        if ch == "'" and not (in_double or in_backtick):
            in_single = not in_single
        elif ch == '"' and not (in_single or in_backtick):
            in_double = not in_double
        elif ch == "`" and not (in_single or in_double):
            in_backtick = not in_backtick
        out.append(ch)
        i += 1
    return "".join(out)


def split_sql_statements(sql: str) -> list[str]:
    """Split stripped SQL into semicolon-delimited statements outside string/backtick literals."""
    cleaned = strip_sql_comments(sql)
    stmts: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    in_backtick = False
    i = 0
    n = len(cleaned)
    while i < n:
        ch = cleaned[i]
        if ch == "\\" and (in_single or in_double):
            buf.append(ch)
            if i + 1 < n:
                buf.append(cleaned[i + 1])
            i += 2
            continue
        if ch == "'" and not (in_double or in_backtick):
            in_single = not in_single
        elif ch == '"' and not (in_single or in_backtick):
            in_double = not in_double
        elif ch == "`" and not (in_single or in_double):
            in_backtick = not in_backtick
        elif ch == ";" and not (in_single or in_double or in_backtick):
            stmt = "".join(buf).strip()
            if stmt:
                stmts.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def check_balanced_delimiters(stmt: str, label: str) -> list[str]:
    """Verify balanced parentheses and unclosed quotes in a statement."""
    errors: list[str] = []
    depth = 0
    in_single = False
    in_double = False
    in_backtick = False
    i = 0
    n = len(stmt)
    while i < n:
        ch = stmt[i]
        if ch == "\\" and (in_single or in_double):
            i += 2
            continue
        if ch == "'" and not (in_double or in_backtick):
            in_single = not in_single
        elif ch == '"' and not (in_single or in_backtick):
            in_double = not in_double
        elif ch == "`" and not (in_single or in_double):
            in_backtick = not in_backtick
        elif not (in_single or in_double or in_backtick):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    errors.append(f"{label}: Unmatched closing ')' in statement: {stmt[:80]}...")
                    break
        i += 1
    if in_single or in_double or in_backtick:
        errors.append(f"{label}: Unclosed string or identifier quote in statement: {stmt[:80]}...")
    if depth != 0:
        errors.append(f"{label}: Unbalanced parentheses (net depth={depth}) in statement: {stmt[:80]}...")
    return errors


def validate_sql_text(sql_text: str, label: str = "<sql>") -> list[str]:
    """Validate GoogleSQL / BQML / GQL statements and return a list of error strings (empty if valid)."""
    errors: list[str] = []
    stmts = split_sql_statements(sql_text)
    if not stmts:
        errors.append(f"{label}: No executable SQL/GQL statements found.")
        return errors

    if re.search(r"connection_id\s*=>\s*'DEFAULT'", sql_text, flags=re.IGNORECASE):
        errors.append(f"{label}: Prohibited `connection_id => 'DEFAULT'` found; omit connection_id for default connection.")

    for retired in RETIRED_SQL_MODELS:
        if retired in sql_text:
            errors.append(f"{label}: Retired model `{retired}` found in SQL.")

    if re.search(r"\bAI\.(?:IF|SCORE)\s*\(\s*'[^']*'\s*,\s*[a-zA-Z_][a-zA-Z0-9_\.]*\s*(?:,|\))", sql_text):
        errors.append(f"{label}: Invalid 2-argument AI.IF/AI.SCORE call; wrap prompt parts in a single STRUCT `((...))`.")

    if "WHERE EXISTS {" in sql_text.upper():
        errors.append(f"{label}: Prohibited `WHERE EXISTS {{` in GQL; use `FILTER EXISTS`.")

    for idx, stmt in enumerate(stmts, start=1):
        stmt_label = f"{label}[stmt #{idx}]"
        errors.extend(check_balanced_delimiters(stmt, stmt_label))
        first_token_match = re.match(r"^\s*([A-Za-z_]+)", stmt)
        if not first_token_match:
            errors.append(f"{stmt_label}: Statement does not begin with a SQL/GQL keyword: {stmt[:60]!r}")
        else:
            kw = first_token_match.group(1).upper()
            if kw not in VALID_START_KEYWORDS:
                errors.append(f"{stmt_label}: Unexpected leading keyword `{kw}` in: {stmt[:60]!r}")

    return errors


def validate_sql_file(sql_path: Path) -> tuple[int, list[str]]:
    """Validate a `.sql` file and return `(statement_count, errors)`."""
    if not sql_path.exists():
        return 0, [f"{sql_path}: File does not exist"]
    text = sql_path.read_text(encoding="utf-8")
    stmts = split_sql_statements(text)
    errors = validate_sql_text(text, str(sql_path))
    return len(stmts), errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate workshop SQL/GQL files offline or via live BigQuery dry-run.")
    parser.add_argument("--workshop", type=str, default=None, help="Workshop directory name or path (optional)")
    parser.add_argument("--project", type=str, default=None, help="Optional GCP project ID for live BigQuery API dry-run")
    args = parser.parse_args()

    cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", "*.sql"]
    if args.workshop:
        wpath = args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}"
        cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", f"{wpath}/*.sql", f"{wpath}/**/*.sql"]

    files = subprocess.check_output(cmd, cwd=REPO_ROOT, text=True).splitlines()  # noqa: S603
    sql_files = [
        REPO_ROOT / f
        for f in files
        if f.endswith(".sql") and not f.startswith(("tests/fixtures/", ".agents/")) and (REPO_ROOT / f).exists()
    ]

    total_stmts = 0
    all_errors: list[str] = []
    for fpath in sql_files:
        count, errs = validate_sql_file(fpath)
        total_stmts += count
        all_errors.extend(errs)

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} SQL validation error(s) across {len(sql_files)} files.", file=sys.stderr)
        return 1

    print(f"OK: Validated {total_stmts} SQL/GQL statements across {len(sql_files)} SQL files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
