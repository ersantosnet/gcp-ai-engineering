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
"""Verify ADK lesson README code, YAML, and shell snippets match real lesson files.

Usage:
  python3 tools/check_adk_snippets.py <workshop_or_lesson_path> [...]
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
import textwrap
from collections.abc import Iterator, Sequence
from pathlib import Path

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent

ADK_CURRICULUM_MODULE_RE = re.compile(r"^m(?!00_)\d{2}_[a-z0-9_]+$")
ADK_LESSON_DIR_RE = re.compile(r"^l\d{2}_\d+_[a-z0-9_]+$")
FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
H2_HEADING_RE = re.compile(r"^##\s+(.*)$")
YAML_TOP_KEY_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:")
PYTHON_CMD_RE = re.compile(
    r"(?:^|[;&|][ \t]*)"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=[^\s;&|]+[ \t]+)*"
    r"(?:uv[ \t]+run[ \t]+(?:--[^\s;&|]+(?:[ \t]+(?!(?:uv|python3?)\b)[^\s;&|-][^\s;&|]*)?[ \t]+)*)?"
    r"python3?[ \t]+(?:-[A-Za-z0-9]+(?:[ \t]+(?!python3?\b)[^\s;&|-][^\s;&|]*)??[ \t]+)*"
    r"([A-Za-z0-9_./-]+\.py)\b"
)
UV_DIRECTORY_FLAG_RE = re.compile(r"--directory(?:=|\s+)([^\s]+)")
CD_CMD_RE = re.compile(r"^\s*cd\s+([^\s;&|]+)")
UVICORN_A2A_BAD_RE = re.compile(r"\buvicorn\b(?:(?!\buvicorn\b)[^\n])*agent:a2a_app\b")
HOST_ZERO_RE = re.compile(r"--host(?:=|\s+)0\.0\.0\.0\b")
EXCLUDED_DIRS: frozenset[str] = frozenset(
    {".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".adk", ".terraform"}
)


def _iter_readme_fences(md_text: str) -> Iterator[tuple[str, str, int, str]]:
    """Yield `(active_h2_heading, lang, block_start_lineno, block_code)` for each fenced block."""
    active_h2 = ""
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    fence_start_line = 0
    buf: list[str] = []

    for lineno, raw_line in enumerate(md_text.splitlines(), 1):
        if not in_fence:
            h2_m = H2_HEADING_RE.match(raw_line)
            if h2_m:
                active_h2 = h2_m.group(1).strip()
                continue
            open_m = FENCE_OPEN_RE.match(raw_line)
            if open_m and ("`" not in open_m.group(2) if open_m.group(1)[0] == "`" else True):
                in_fence = True
                fence_char = open_m.group(1)[0]
                fence_len = len(open_m.group(1))
                fence_lang = open_m.group(2).strip()
                fence_start_line = lineno + 1
                buf = []
        else:
            if re.match(rf"^[ \t]*{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", raw_line):
                yield active_h2, fence_lang, fence_start_line, "\n".join(buf)
                in_fence = False
            else:
                buf.append(raw_line)


def _collect_assign_names(target: ast.AST, out: set[str]) -> None:
    if isinstance(target, ast.Name):
        out.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            _collect_assign_names(elt, out)


def _collect_yaml_keys(obj: object, all_keys: set[str], top_keys: set[str], *, is_top: bool = False) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                all_keys.add(k)
                if is_top:
                    top_keys.add(k)
            _collect_yaml_keys(v, all_keys, top_keys, is_top=False)
    elif isinstance(obj, list):
        for item in obj:
            _collect_yaml_keys(item, all_keys, top_keys, is_top=False)


def _build_lesson_index(
    lesson_dir: Path,
    workshop_dir: Path | None,
) -> tuple[set[str], set[str], set[str], bool]:
    """Return `(defined_symbols, yaml_all_keys, yaml_top_keys, has_yaml_files)`."""
    defined_symbols: set[str] = set()
    yaml_all_keys: set[str] = set()
    yaml_top_keys: set[str] = set()
    has_yaml_files = False

    py_sources: list[Path] = sorted(lesson_dir.glob("*.py"))
    yaml_sources: list[Path] = sorted(list(lesson_dir.glob("*.yaml")) + list(lesson_dir.glob("*.yml")))

    if workshop_dir is not None:
        ref_app = workshop_dir / "reference_app"
        if ref_app.is_dir():
            for p in sorted(ref_app.rglob("*.py")):
                if not any(part in EXCLUDED_DIRS for part in p.parts):
                    py_sources.append(p)
            for ext in ("*.yaml", "*.yml"):
                for p in sorted(ref_app.rglob(ext)):
                    if not any(part in EXCLUDED_DIRS for part in p.parts):
                        yaml_sources.append(p)

    for py_path in py_sources:
        try:
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    _collect_assign_names(tgt, defined_symbols)
            elif isinstance(node, ast.AnnAssign):
                _collect_assign_names(node.target, defined_symbols)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defined_symbols.add(node.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    defined_symbols.add(alias.name)
                    defined_symbols.add(alias.name.split(".", 1)[0])
                    if alias.asname:
                        defined_symbols.add(alias.asname)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    defined_symbols.add(alias.name)
                    if alias.asname:
                        defined_symbols.add(alias.asname)

    for yml_path in yaml_sources:
        has_yaml_files = True
        try:
            raw = yml_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line in raw.splitlines():
            m = YAML_TOP_KEY_RE.match(line)
            if m:
                yaml_top_keys.add(m.group(1))
                yaml_all_keys.add(m.group(1))
        if yaml is not None:
            try:
                for doc in yaml.safe_load_all(raw):
                    _collect_yaml_keys(doc, yaml_all_keys, yaml_top_keys, is_top=True)
            except yaml.YAMLError:
                continue

    return defined_symbols, yaml_all_keys, yaml_top_keys, has_yaml_files


def _is_illustrative_snippet(block_code: str) -> bool:
    for line in block_code.splitlines():
        stripped = line.strip().lower()
        if not stripped:
            continue
        return stripped.startswith("#") and ("illustrative" in stripped or "pseudo" in stripped)
    return False


def _has_forbidden_tool_module_key_in_obj(obj: object) -> bool:
    if isinstance(obj, dict):
        tools_val = obj.get("tools")
        if isinstance(tools_val, list):
            for item in tools_val:
                if isinstance(item, dict) and "module" in item:
                    return True
        for val in obj.values():
            if _has_forbidden_tool_module_key_in_obj(val):
                return True
    elif isinstance(obj, list):
        return any(_has_forbidden_tool_module_key_in_obj(item) for item in obj)
    return False


_YAML_BLOCK_SCALAR_RE = re.compile(r"^[|>](?:[+-]\d*|\d+[+-]?)?$")
_YAML_FLOW_STOP_CHARS: frozenset[str] = frozenset(",[]{}")


def _strip_yaml_comment(text: str) -> str:
    """Strip a trailing `#...` YAML comment outside single/double quotes in O(n)."""
    quote: str | None = None
    just_closed_quote = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote == '"':
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                quote = None
                just_closed_quote = True
            i += 1
            continue
        if quote == "'":
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    i += 2
                    continue
                quote = None
                just_closed_quote = True
            i += 1
            continue
        if ch in ('"', "'") and (i == 0 or text[i - 1] in " \t[{,:"):
            quote = ch
            just_closed_quote = False
            i += 1
            continue
        if ch == "#" and (i == 0 or just_closed_quote or text[i - 1] in " \t]}"):
            return text[:i].rstrip(" \t")
        just_closed_quote = False
        i += 1
    return text.rstrip(" \t")


def _strip_yaml_node_props(text: str) -> str:
    """Strip leading YAML `&anchor` / `!tag` node properties from a value prefix."""
    cur = text.lstrip(" \t")
    while cur.startswith(("&", "!")):
        i = 0
        n = len(cur)
        while i < n and cur[i] not in " \t,[]{}":
            i += 1
        if i == n or cur[i] not in " \t":
            break
        cur = cur[i:].lstrip(" \t")
    return cur


def _is_yaml_seq_dash(text: str) -> bool:
    return text == "-" or text.startswith(("- ", "-\t"))


def _scan_yaml_quoted_scalar(text: str, start: int) -> tuple[str, int] | None:
    """Scan a single-line YAML single- or double-quoted scalar starting at `start`."""
    quote = text[start]
    chars: list[str] = []
    i = start + 1
    n = len(text)
    if quote == '"':
        while i < n:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                chars.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                return "".join(chars), i + 1
            chars.append(ch)
            i += 1
        return None
    while i < n:
        ch = text[i]
        if ch == "'":
            if i + 1 < n and text[i + 1] == "'":
                chars.append("'")
                i += 2
                continue
            return "".join(chars), i + 1
        chars.append(ch)
        i += 1
    return None


def _parse_yaml_block_key(text: str) -> tuple[str, str] | None:
    """Parse a YAML block mapping `key: rhs` (unquoted or quoted) in O(n)."""
    cleaned = _strip_yaml_comment(text)
    if not cleaned:
        return None
    n = len(cleaned)
    if cleaned[0] in ('"', "'"):
        scanned = _scan_yaml_quoted_scalar(cleaned, 0)
        if scanned is None:
            return None
        key, i = scanned
        while i < n and cleaned[i] in " \t":
            i += 1
        if i >= n or cleaned[i] != ":" or (i + 1 < n and cleaned[i + 1] not in " \t"):
            return None
        return key, cleaned[i + 1 :].strip()
    if cleaned[0] in "[{-":
        return None
    for i, ch in enumerate(cleaned):
        if ch in _YAML_FLOW_STOP_CHARS:
            return None
        if ch == ":" and (i + 1 == n or cleaned[i + 1] in " \t"):
            key = cleaned[:i].strip()
            return (key, cleaned[i + 1 :].strip()) if key else None
    return None


class _YamlFlowToolsScanner:
    """Linear-time O(n) YAML flow-collection scanner for `tools[].module` keys."""

    def __init__(self) -> None:
        self.stack: list[list[object]] = []
        self.expect_tools_list: bool = False
        self.expect_tool_item: bool = False
        self.pending_key: tuple[str, int] | None = None
        self.in_quote: str | None = None
        self.quote_buf: list[str] = []
        self.quote_line: int = 0

    @property
    def active(self) -> bool:
        return (
            bool(self.stack)
            or self.expect_tools_list
            or self.expect_tool_item
            or self.in_quote is not None
        )

    def _record_scalar(self, scalar: str, line_idx: int) -> None:
        if self.stack and self.stack[-1][0] in ("dict", "tool_dict") and self.stack[-1][1]:
            self.pending_key = (scalar, line_idx)
        else:
            self.expect_tools_list = False

    def feed(self, text: str, line_idx: int) -> int | None:
        """Scan one flow segment at `line_idx`; return 0-based line index on forbidden `module:`."""
        i = 0
        n = len(text)
        just_closed_quote = False

        while i < n:
            if self.in_quote == '"':
                ch = text[i]
                if ch == "\\":
                    if i + 1 < n:
                        self.quote_buf.append(text[i + 1])
                        i += 2
                    else:
                        i += 1
                    continue
                if ch == '"':
                    self.in_quote = None
                    scalar = "".join(self.quote_buf)
                    self.quote_buf = []
                    self._record_scalar(scalar, self.quote_line)
                    just_closed_quote = True
                    i += 1
                    continue
                self.quote_buf.append(ch)
                i += 1
                continue

            if self.in_quote == "'":
                ch = text[i]
                if ch == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        self.quote_buf.append("'")
                        i += 2
                        continue
                    self.in_quote = None
                    scalar = "".join(self.quote_buf)
                    self.quote_buf = []
                    self._record_scalar(scalar, self.quote_line)
                    just_closed_quote = True
                    i += 1
                    continue
                self.quote_buf.append(ch)
                i += 1
                continue

            ch = text[i]
            if ch in " \t":
                just_closed_quote = False
                i += 1
                continue
            if ch == "#" and (i == 0 or just_closed_quote or text[i - 1] in " \t]}"):
                break
            just_closed_quote = False

            if ch == "[":
                kind = "tools_list" if self.expect_tools_list else "list"
                self.expect_tools_list = False
                self.expect_tool_item = False
                self.pending_key = None
                self.stack.append([kind, False])
                i += 1
                continue

            if ch == "{":
                if self.expect_tool_item or (self.stack and self.stack[-1][0] == "tools_list"):
                    kind = "tool_dict"
                else:
                    kind = "dict"
                self.expect_tools_list = False
                self.expect_tool_item = False
                self.pending_key = None
                self.stack.append([kind, True])
                i += 1
                continue

            if ch in "]}":
                self.expect_tools_list = False
                self.expect_tool_item = False
                self.pending_key = None
                if self.stack:
                    self.stack.pop()
                i += 1
                if not self.stack:
                    break
                continue

            if ch == ",":
                self.expect_tools_list = False
                self.pending_key = None
                if self.stack and self.stack[-1][0] in ("dict", "tool_dict"):
                    self.stack[-1][1] = True
                i += 1
                continue

            if ch == ":":
                if self.stack and self.stack[-1][0] in ("dict", "tool_dict"):
                    if self.pending_key is not None:
                        key_name, key_line = self.pending_key
                        if self.stack[-1][0] == "tool_dict" and key_name == "module":
                            return key_line
                        if key_name == "tools":
                            self.expect_tools_list = True
                        self.pending_key = None
                    self.stack[-1][1] = False
                i += 1
                continue

            if ch in ('"', "'"):
                self.in_quote = ch
                self.quote_buf = []
                self.quote_line = line_idx
                i += 1
                continue

            if ch in ("&", "!"):
                while i < n and text[i] not in " \t,[]{}":
                    i += 1
                continue

            start = i
            while i < n:
                c = text[i]
                if c in _YAML_FLOW_STOP_CHARS:
                    break
                if c == "#" and i > start and text[i - 1] in " \t":
                    break
                if c == ":" and (
                    i + 1 == n or text[i + 1] in " \t" or text[i + 1] in _YAML_FLOW_STOP_CHARS
                ):
                    break
                i += 1
            self._record_scalar(text[start:i].strip(), line_idx)
        return None


def _find_forbidden_tool_module_line(block_code: str) -> int | None:
    """Return 0-based line offset if `module:` appears under a `tools:` YAML block."""
    scanner = _YamlFlowToolsScanner()
    in_tools = False
    tools_key_col = -1
    seq_indent: int | None = None
    item_key_col: int | None = None
    block_scalar_indent: int | None = None

    def _enter_flow(
        flow_text: str,
        line_idx: int,
        *,
        tools_list: bool = False,
        tool_item: bool = False,
    ) -> int | None:
        scanner.expect_tools_list = tools_list
        scanner.expect_tool_item = tool_item
        hit = scanner.feed(flow_text, line_idx)
        if hit is not None:
            return hit
        if not scanner.stack:
            scanner.expect_tools_list = False
            scanner.expect_tool_item = False
        return None

    def _handle_tool_seq_item(
        indent: int, stripped: str, line_idx: int
    ) -> tuple[int | None, int | None, int | None]:
        rest = stripped[1:]
        if not rest.strip() or rest.lstrip(" \t").startswith("#"):
            return None, None, None
        after_dash_ws = len(rest) - len(rest.lstrip(" \t"))
        item_text = rest.lstrip(" \t")
        if _is_yaml_seq_dash(item_text):
            return None, -1, None
        item_val = _strip_yaml_node_props(_strip_yaml_comment(item_text))
        if item_val.startswith("{"):
            return _enter_flow(item_val, line_idx, tool_item=True), -1, None
        if item_val.startswith("["):
            return _enter_flow(item_val, line_idx), -1, None
        if _YAML_BLOCK_SCALAR_RE.match(item_val):
            return None, -1, indent
        new_key_col = indent + 1 + after_dash_ws
        parsed = _parse_yaml_block_key(item_text)
        if parsed is not None:
            key, rhs = parsed
            if key == "module":
                return line_idx, new_key_col, None
            rhs_val = _strip_yaml_node_props(rhs)
            if _YAML_BLOCK_SCALAR_RE.match(rhs_val):
                return None, new_key_col, indent
            if rhs_val.startswith(("[", "{")):
                hit = _enter_flow(rhs_val, line_idx, tools_list=(key == "tools"))
                return hit, new_key_col, None
        return None, new_key_col, None

    for idx, line in enumerate(block_code.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip(" "))

        if block_scalar_indent is not None:
            if indent > block_scalar_indent:
                continue
            block_scalar_indent = None

        if scanner.active:
            if indent == 0 and stripped in ("---", "..."):
                scanner = _YamlFlowToolsScanner()
                in_tools = False
                seq_indent = None
                item_key_col = None
                continue
            hit = scanner.feed(line, idx)
            if hit is not None:
                return hit
            continue

        if stripped.startswith("#"):
            continue

        if indent == 0 and (stripped in ("---", "...") or stripped.startswith(("--- ", "---\t"))):
            in_tools = False
            seq_indent = None
            item_key_col = None
            if stripped.startswith(("--- ", "---\t")):
                doc_rhs = _strip_yaml_node_props(_strip_yaml_comment(stripped[3:].strip()))
                if doc_rhs.startswith(("[", "{")):
                    hit = _enter_flow(doc_rhs, idx)
                    if hit is not None:
                        return hit
            continue

        if in_tools:
            if seq_indent is None:
                if indent >= tools_key_col and _is_yaml_seq_dash(stripped):
                    seq_indent = indent
                    hit, item_key_col, block_scalar_indent = _handle_tool_seq_item(indent, stripped, idx)
                    if hit is not None:
                        return hit
                    continue
                if indent > tools_key_col:
                    val_stripped = _strip_yaml_node_props(_strip_yaml_comment(stripped))
                    in_tools = False
                    if val_stripped.startswith("["):
                        hit = _enter_flow(val_stripped, idx, tools_list=True)
                        if hit is not None:
                            return hit
                        continue
                else:
                    in_tools = False
            elif indent < seq_indent or (indent == seq_indent and not _is_yaml_seq_dash(stripped)):
                in_tools = False
                seq_indent = None
                item_key_col = None
            elif indent == seq_indent:
                hit, item_key_col, block_scalar_indent = _handle_tool_seq_item(indent, stripped, idx)
                if hit is not None:
                    return hit
                continue
            else:
                if item_key_col is None:
                    val_stripped = _strip_yaml_node_props(_strip_yaml_comment(stripped))
                    if _is_yaml_seq_dash(stripped):
                        item_key_col = -1
                        continue
                    if val_stripped.startswith("{"):
                        hit = _enter_flow(val_stripped, idx, tool_item=True)
                        if hit is not None:
                            return hit
                        item_key_col = -1
                        continue
                    if val_stripped.startswith("["):
                        hit = _enter_flow(val_stripped, idx)
                        if hit is not None:
                            return hit
                        item_key_col = -1
                        continue
                    if _YAML_BLOCK_SCALAR_RE.match(val_stripped):
                        block_scalar_indent = indent
                        item_key_col = -1
                        continue
                    item_key_col = indent

                if indent == item_key_col:
                    parsed = _parse_yaml_block_key(stripped)
                    if parsed is not None:
                        key, rhs = parsed
                        if key == "module":
                            return idx
                        rhs_val = _strip_yaml_node_props(rhs)
                        if _YAML_BLOCK_SCALAR_RE.match(rhs_val):
                            block_scalar_indent = indent
                        elif rhs_val.startswith(("[", "{")):
                            hit = _enter_flow(rhs_val, idx, tools_list=(key == "tools"))
                            if hit is not None:
                                return hit
                else:
                    cand = stripped[1:].lstrip(" \t") if _is_yaml_seq_dash(stripped) else stripped
                    cand_val = _strip_yaml_node_props(_strip_yaml_comment(cand))
                    if cand_val.startswith(("[", "{")):
                        hit = _enter_flow(cand_val, idx)
                        if hit is not None:
                            return hit
                    else:
                        parsed = _parse_yaml_block_key(cand)
                        if parsed is not None:
                            key, rhs = parsed
                            rhs_val = _strip_yaml_node_props(rhs)
                            if _YAML_BLOCK_SCALAR_RE.match(rhs_val):
                                block_scalar_indent = indent
                            elif rhs_val.startswith(("[", "{")):
                                hit = _enter_flow(rhs_val, idx, tools_list=(key == "tools"))
                                if hit is not None:
                                    return hit
                continue

        line_text = stripped
        key_col = indent
        if _is_yaml_seq_dash(line_text):
            rest = line_text[1:]
            after_dash_ws = len(rest) - len(rest.lstrip(" \t"))
            line_text = rest.lstrip(" \t")
            key_col = indent + 1 + after_dash_ws
            if not line_text or line_text.startswith("#"):
                continue

        val_start = _strip_yaml_node_props(_strip_yaml_comment(line_text))
        if val_start.startswith(("[", "{")):
            hit = _enter_flow(val_start, idx)
            if hit is not None:
                return hit
            continue

        parsed = _parse_yaml_block_key(line_text)
        if parsed is None:
            continue
        key, rhs = parsed
        rhs_val = _strip_yaml_node_props(rhs)
        if _YAML_BLOCK_SCALAR_RE.match(rhs_val):
            block_scalar_indent = indent
            continue
        if key == "tools":
            if not rhs_val:
                in_tools = True
                tools_key_col = key_col
                seq_indent = None
                item_key_col = None
            elif rhs_val.startswith("["):
                hit = _enter_flow(rhs_val, idx, tools_list=True)
                if hit is not None:
                    return hit
            elif rhs_val.startswith("{"):
                hit = _enter_flow(rhs_val, idx, tools_list=False)
                if hit is not None:
                    return hit
        elif rhs_val.startswith(("[", "{")):
            hit = _enter_flow(rhs_val, idx)
            if hit is not None:
                return hit

    return None


def _check_python_ast_common(tree: ast.Module, readme_path: Path, start_line: int) -> list[str]:
    """Check uncalled `is_final_response`, `has_api_key = True`, and `sys.path.insert`."""
    errors: list[str] = []
    parent_map: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parent_map[child] = parent

    sys_aliases: set[str] = {"sys"}
    sys_path_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sys":
                    sys_aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module == "sys":
            for alias in node.names:
                if alias.name == "path":
                    sys_path_aliases.add(alias.asname or alias.name)

    for node in ast.walk(tree):
        lineno = start_line + getattr(node, "lineno", 1) - 1
        if isinstance(node, ast.Attribute) and node.attr == "is_final_response":
            parent = parent_map.get(node)
            is_called = isinstance(parent, ast.Call) and parent.func is node
            is_callable_arg = (
                isinstance(parent, ast.Call)
                and isinstance(parent.func, ast.Name)
                and parent.func.id == "callable"
                and node in parent.args
            )
            if not is_called and not is_callable_arg:
                errors.append(
                    f"{readme_path}:{lineno}: Uncalled 'is_final_response' attribute in README snippet; "
                    "use event.is_final_response()"
                )
        elif isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Constant) and node.value.value is True:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id.lower() == "has_api_key":
                        errors.append(
                            f"{readme_path}:{lineno}: Prohibited 'has_api_key = True' pattern in README snippet"
                        )
        elif isinstance(node, ast.AnnAssign):
            if (
                isinstance(node.target, ast.Name)
                and node.target.id.lower() == "has_api_key"
                and isinstance(node.value, ast.Constant)
                and node.value.value is True
            ):
                errors.append(
                    f"{readme_path}:{lineno}: Prohibited 'has_api_key = True' pattern in README snippet"
                )
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "insert"
        ):
            target_val = node.func.value
            is_sys_path = (
                isinstance(target_val, ast.Attribute)
                and target_val.attr == "path"
                and isinstance(target_val.value, ast.Name)
                and target_val.value.id in sys_aliases
            ) or (isinstance(target_val, ast.Name) and target_val.id in sys_path_aliases)
            if is_sys_path:
                errors.append(
                    f"{readme_path}:{lineno}: Prohibited 'sys.path.insert' in README snippet"
                )
    return errors


def _script_target_exists(
    script_rel: str,
    *,
    lesson_dir: Path,
    workshop_dir: Path | None,
    current_cd: Path | None,
    uv_dir_arg: str | None,
) -> bool:
    candidates: list[Path] = []
    if uv_dir_arg:
        uv_dir_path = Path(uv_dir_arg)
        if not uv_dir_path.is_absolute():
            if workshop_dir is not None:
                candidates.append(workshop_dir / uv_dir_path / script_rel)
            candidates.append(REPO_ROOT / uv_dir_path / script_rel)
            candidates.append(lesson_dir / uv_dir_path / script_rel)
        else:
            candidates.append(uv_dir_path / script_rel)
    if current_cd is not None:
        candidates.append(current_cd / script_rel)
    candidates.append(lesson_dir / script_rel)
    if "/" in script_rel:
        if workshop_dir is not None:
            candidates.append(workshop_dir / script_rel)
        candidates.append(REPO_ROOT / script_rel)
    return any(c.is_file() for c in candidates)


def check_lesson_dir(lesson_dir: Path, *, workshop_dir: Path | None = None) -> list[str]:
    """Validate code, YAML, and shell fenced snippets in `lesson_dir / 'README.md'`."""
    readme_path = lesson_dir / "README.md"
    if not readme_path.is_file():
        return [f"{readme_path}:1: Missing lesson README.md"]

    inferred_ws = workshop_dir
    if (
        inferred_ws is None
        and len(lesson_dir.parents) >= 2
        and ADK_CURRICULUM_MODULE_RE.match(lesson_dir.parent.name)
    ):
        inferred_ws = lesson_dir.parent.parent

    defined_symbols, yaml_all_keys, yaml_top_keys, has_yaml_files = _build_lesson_index(
        lesson_dir, inferred_ws
    )
    readme_text = readme_path.read_text(encoding="utf-8")
    errors: list[str] = []

    for heading, raw_lang, start_line, block_code in _iter_readme_fences(readme_text):
        lang = raw_lang.split()[0].lower() if raw_lang.strip() else ""
        in_walkthrough = "code walkthrough" in heading.lower()

        if lang in {"python", "py"}:
            dedented = textwrap.dedent(block_code)
            try:
                tree = ast.parse(dedented, filename=str(readme_path))
            except SyntaxError:
                continue

            errors.extend(_check_python_ast_common(tree, readme_path, start_line))

            if in_walkthrough and not _is_illustrative_snippet(block_code):
                for node in tree.body:
                    lineno = start_line + getattr(node, "lineno", 1) - 1
                    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                        if node.name not in defined_symbols:
                            errors.append(
                                f"{readme_path}:{lineno}: Code Walkthrough defines '{node.name}' "
                                "which does not exist in lesson .py files"
                            )
                    elif isinstance(node, ast.ImportFrom):
                        mod = node.module or ""
                        if mod in {"google.adk", "adk_lab"} or mod.startswith(("google.adk.", "adk_lab.")):
                            for alias in node.names:
                                if alias.name == "*":
                                    continue
                                if alias.name not in defined_symbols and (
                                    not alias.asname or alias.asname not in defined_symbols
                                ):
                                    errors.append(
                                        f"{readme_path}:{lineno}: Code Walkthrough imports '{alias.name}' "
                                        f"from '{mod}' which is not imported in lesson .py files"
                                    )
                    elif isinstance(node, ast.Assign):
                        for tgt in node.targets:
                            if (
                                isinstance(tgt, ast.Name)
                                and tgt.id in {"root_agent", "app"}
                                and tgt.id not in defined_symbols
                            ):
                                errors.append(
                                    f"{readme_path}:{lineno}: Code Walkthrough assigns '{tgt.id}' "
                                    "which is not exported in lesson .py files"
                                )
                    elif (
                        isinstance(node, ast.AnnAssign)
                        and isinstance(node.target, ast.Name)
                        and node.target.id in {"root_agent", "app"}
                        and node.target.id not in defined_symbols
                    ):
                        errors.append(
                            f"{readme_path}:{lineno}: Code Walkthrough assigns '{node.target.id}' "
                            "which is not exported in lesson .py files"
                        )

        elif lang in {"yaml", "yml"} and not _is_illustrative_snippet(block_code):
            bad_mod_offset = _find_forbidden_tool_module_line(block_code)
            if bad_mod_offset is not None:
                errors.append(
                    f"{readme_path}:{start_line + bad_mod_offset}: Forbidden YAML 'module:' key under 'tools:' "
                    "(ADK ToolConfig uses extra='forbid')"
                )
            elif yaml is not None:
                try:
                    yaml_docs = list(yaml.safe_load_all(block_code))
                except yaml.YAMLError:
                    yaml_docs = []
                for doc in yaml_docs:
                    if _has_forbidden_tool_module_key_in_obj(doc):
                        errors.append(
                            f"{readme_path}:{start_line}: Forbidden YAML 'module:' key under 'tools:' "
                            "(ADK ToolConfig uses extra='forbid')"
                        )
                        break

            if in_walkthrough and has_yaml_files:
                valid_keys = yaml_top_keys | yaml_all_keys
                for offset, raw_line in enumerate(block_code.splitlines()):
                    m_key = YAML_TOP_KEY_RE.match(raw_line)
                    if m_key and m_key.group(1) not in valid_keys:
                        errors.append(
                            f"{readme_path}:{start_line + offset}: YAML snippet top-level key "
                            f"'{m_key.group(1)}' does not exist in lesson YAML file(s)"
                        )

        elif lang in {"bash", "sh", "shell", "zsh"}:
            current_cd: Path | None = None
            for offset, raw_line in enumerate(block_code.splitlines()):
                line_no = start_line + offset
                stripped = raw_line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if UVICORN_A2A_BAD_RE.search(stripped):
                    errors.append(
                        f"{readme_path}:{line_no}: Prohibited 'uvicorn ... agent:a2a_app' command in README snippet"
                    )
                if HOST_ZERO_RE.search(stripped):
                    errors.append(
                        f"{readme_path}:{line_no}: Prohibited '--host 0.0.0.0' in README shell snippet; bind 127.0.0.1"
                    )
                cd_m = CD_CMD_RE.match(stripped)
                if cd_m:
                    cd_target = cd_m.group(1).strip("\"'")
                    if not cd_target.startswith(("/", "$", "~")):
                        for base in [d for d in (current_cd, lesson_dir, inferred_ws, REPO_ROOT) if d is not None]:
                            cand = (base / cd_target).resolve()
                            if cand.is_dir():
                                current_cd = cand
                                break
                uv_dir_m = UV_DIRECTORY_FLAG_RE.search(stripped)
                uv_dir_arg = uv_dir_m.group(1).strip("\"'") if uv_dir_m else None
                for cmd_m in PYTHON_CMD_RE.finditer(stripped):
                    script_rel = cmd_m.group(1)
                    if script_rel.startswith(("/", "$", "~", "-")):
                        continue
                    if not _script_target_exists(
                        script_rel,
                        lesson_dir=lesson_dir,
                        workshop_dir=inferred_ws,
                        current_cd=current_cd,
                        uv_dir_arg=uv_dir_arg,
                    ):
                        errors.append(
                            f"{readme_path}:{line_no}: Shell snippet references missing script '{script_rel}'"
                        )

    return errors


def check_workshop_snippets(workshop_dir: Path) -> list[str]:
    """Validate snippets across all curriculum lesson directories in `workshop_dir`."""
    errors: list[str] = []
    if not workshop_dir.is_dir():
        return [f"{workshop_dir}:1: Directory does not exist"]
    for mod_dir in sorted(workshop_dir.iterdir(), key=lambda p: p.name):
        if not mod_dir.is_dir() or not ADK_CURRICULUM_MODULE_RE.match(mod_dir.name):
            continue
        for lesson_dir in sorted(mod_dir.iterdir(), key=lambda p: p.name):
            if lesson_dir.is_dir() and ADK_LESSON_DIR_RE.match(lesson_dir.name):
                errors.extend(check_lesson_dir(lesson_dir, workshop_dir=workshop_dir))
    return errors


def _is_workshop_dir(path: Path) -> bool:
    return any(
        d.is_dir() and ADK_CURRICULUM_MODULE_RE.match(d.name)
        for d in path.iterdir()
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify ADK lesson README code, YAML, and shell snippets against real lesson files."
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="One or more ADK workshop directories or individual lesson directories.",
    )
    args = parser.parse_args(argv)

    all_errors: list[str] = []
    for raw in args.paths:
        target = Path(raw)
        if not target.is_dir():
            all_errors.append(f"{target}:1: Directory does not exist")
            continue
        if _is_workshop_dir(target):
            all_errors.extend(check_workshop_snippets(target))
        else:
            all_errors.extend(check_lesson_dir(target))

    if all_errors:
        for err in all_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    print("[OK] All ADK README snippets match real lesson files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
