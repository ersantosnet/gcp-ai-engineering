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
"""Opaque-box E2E test harness for Stride with lazy collection-safe imports."""

from __future__ import annotations

import base64
import copy
import hashlib
import importlib
import inspect
import math
import os
import re
import subprocess
import sys
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import pytest

E2E_DIR = Path(__file__).resolve().parent
STRIDE_ROOT = E2E_DIR.parent
REPO_ROOT = STRIDE_ROOT.parents[1]

DEFAULT_OAUTH_CLIENT_ID = "stride-e2e-client.apps.googleusercontent.com"
DEFAULT_CRON_AUDIENCE = "https://stride.example.com/api/cron"
DEFAULT_CRON_SA_EMAIL = "stride-scheduler@example-project.iam.gserviceaccount.com"
VALID_CRON_OIDC_TOKEN = "valid-cron-oidc-token"

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
CSS_VAR_DECL_RE = re.compile(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+);")
FIRESTORE_RESERVED_ID_RE = re.compile(r"^__.*__$", re.DOTALL)

_MISSING = object()
_UNSET = object()


def _ensure_stride_sys_path() -> None:
    stride_path = str(STRIDE_ROOT)
    if stride_path not in sys.path:
        sys.path.insert(0, stride_path)


def load_stride_symbol(module_name: str, symbol_name: str) -> Any:
    """Lazily imports a public entry symbol from stride.* with isolated import-time defaults."""
    main_file = STRIDE_ROOT / "stride" / "main.py"
    assert main_file.is_file(), f"Missing Stride entrypoint deliverable: {main_file}"
    _ensure_stride_sys_path()
    os.environ.setdefault("APP_ENV", "test")
    os.environ.setdefault("STORAGE_BACKEND", "sqlite")
    os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
    if module_name not in sys.modules:
        saved_env = {
            k: os.environ.get(k)
            for k in ("APP_ENV", "STORAGE_BACKEND", "SQLITE_DB_PATH")
        }
        os.environ["APP_ENV"] = "test"
        os.environ["STORAGE_BACKEND"] = "sqlite"
        os.environ["SQLITE_DB_PATH"] = ":memory:"
        try:
            mod = importlib.import_module(module_name)
        finally:
            for k, prev in saved_env.items():
                if prev is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = prev
    else:
        mod = importlib.import_module(module_name)
    return getattr(mod, symbol_name)


def load_test_client_cls() -> Any:
    """Lazily imports FastAPI TestClient inside fixture execution."""
    from fastapi.testclient import TestClient

    return TestClient


# ---------------------------------------------------------------------------
# WCAG 2.1 Contrast & CSS / JS Static Inspection Helpers
# ---------------------------------------------------------------------------


def expand_hex_color(raw: str) -> str | None:
    """Normalizes #RGB or #RRGGBB hex strings to uppercase #RRGGBB."""
    val = raw.strip()
    if not HEX_COLOR_RE.match(val):
        return None
    if len(val) == 4:
        return f"#{val[1]*2}{val[2]*2}{val[3]*2}".upper()
    return val.upper()


def srgb_relative_luminance(hex_color: str) -> float:
    """Computes WCAG 2.1 relative luminance for a normalized hex color."""
    norm = expand_hex_color(hex_color)
    assert norm is not None, f"Expected valid hex color, got {hex_color!r}"
    r_srgb = int(norm[1:3], 16) / 255.0
    g_srgb = int(norm[3:5], 16) / 255.0
    b_srgb = int(norm[5:7], 16) / 255.0

    def _linearize(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * _linearize(r_srgb)
        + 0.7152 * _linearize(g_srgb)
        + 0.0722 * _linearize(b_srgb)
    )


def wcag_contrast_ratio(hex_fg: str, hex_bg: str) -> float:
    """Computes WCAG 2.1 contrast ratio between two hex colors."""
    lum_a = srgb_relative_luminance(hex_fg)
    lum_b = srgb_relative_luminance(hex_bg)
    lighter = max(lum_a, lum_b)
    darker = min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def _resolve_single_css_value(
    raw_val: str,
    resolved: dict[str, str],
    *,
    self_key: str = "",
) -> str:
    val = raw_val.strip()
    if "var(" not in val:
        return val
    out: list[str] = []
    pos = 0
    n = len(val)
    while pos < n:
        vstart = val.find("var(", pos)
        if vstart == -1:
            out.append(val[pos:])
            break
        out.append(val[pos:vstart])
        depth = 1
        cursor = vstart + 4
        comma_idx = -1
        while cursor < n and depth > 0:
            ch = val[cursor]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 1 and comma_idx == -1:
                comma_idx = cursor
            cursor += 1
        if depth != 0:
            out.append(val[vstart:])
            break
        if comma_idx != -1:
            ref_name = val[vstart + 4 : comma_idx].strip()
            fallback: str | None = val[comma_idx + 1 : cursor - 1].strip()
        else:
            ref_name = val[vstart + 4 : cursor - 1].strip()
            fallback = None
        if ref_name in resolved and ref_name != self_key:
            out.append(resolved[ref_name])
        elif fallback is not None:
            out.append(_resolve_single_css_value(fallback, resolved, self_key=self_key))
        else:
            out.append(val[vstart:cursor])
        pos = cursor
    return "".join(out).strip()


def _resolve_css_var_map(raw_map: dict[str, str]) -> dict[str, str]:
    resolved = dict(raw_map)
    for _ in range(10):
        changed = False
        for key, val in list(resolved.items()):
            next_val = _resolve_single_css_value(val, resolved, self_key=key)
            if next_val != val:
                resolved[key] = next_val
                changed = True
        if not changed:
            break
    return resolved


def _strip_css_not_clauses(selector_part: str) -> str:
    """Strips balanced `:not(...)` pseudo-classes so negated selectors are never misclassified."""
    out: list[str] = []
    pos = 0
    lower = selector_part.lower()
    n = len(selector_part)
    while pos < n:
        idx = lower.find(":not(", pos)
        if idx == -1:
            out.append(selector_part[pos:])
            break
        out.append(selector_part[pos:idx])
        depth = 1
        cursor = idx + 5
        while cursor < n and depth > 0:
            if selector_part[cursor] == "(":
                depth += 1
            elif selector_part[cursor] == ")":
                depth -= 1
            cursor += 1
        pos = cursor
    return "".join(out).strip()


def _classify_css_theme_selector(
    selector: str,
    *,
    media_scheme: str | None = None,
) -> set[str]:
    targets: set[str] = set()
    for raw_part in selector.split(","):
        part = raw_part.strip().lower()
        if not part:
            continue
        positive = re.sub(r"\s+", " ", _strip_css_not_clauses(part)).strip()
        if not positive or "data-motion" in positive:
            continue
        is_explicit_dark = (
            'data-theme="dark"' in positive
            or "data-theme='dark'" in positive
            or "data-theme=dark]" in positive
            or ".theme-dark" in positive
        )
        is_explicit_light = (
            'data-theme="light"' in positive
            or "data-theme='light'" in positive
            or "data-theme=light]" in positive
            or ".theme-light" in positive
        )
        is_system_theme = (
            'data-theme="system"' in positive
            or "data-theme='system'" in positive
            or "data-theme=system]" in positive
        )
        has_other_attr = "[" in positive and not (
            is_explicit_dark or is_explicit_light or is_system_theme
        )
        if has_other_attr:
            continue
        if is_explicit_dark:
            targets.add("dark")
        elif is_explicit_light:
            targets.add("light")
        elif media_scheme == "dark" and (is_system_theme or positive in (":root", "html")):
            targets.add("dark")
        elif media_scheme in (None, "light") and positive in (":root", "html"):
            targets.add("light")
    return targets


def _extract_raw_css_theme_tokens(
    cleaned_css: str,
    *,
    media_scheme: str | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    light_raw: dict[str, str] = {}
    dark_raw: dict[str, str] = {}
    pos = 0
    length = len(cleaned_css)
    while pos < length:
        brace_open = cleaned_css.find("{", pos)
        if brace_open == -1:
            break
        selector = cleaned_css[pos:brace_open].strip()
        depth = 1
        cursor = brace_open + 1
        while cursor < length and depth > 0:
            if cleaned_css[cursor] == "{":
                depth += 1
            elif cleaned_css[cursor] == "}":
                depth -= 1
            cursor += 1
        block_body = cleaned_css[brace_open + 1 : cursor - 1]
        pos = cursor

        if selector.startswith("@media"):
            sel_lower = selector.lower()
            if "prefers-color-scheme" in sel_lower and "prefers-reduced-motion" not in sel_lower:
                scheme: str | None = None
                if re.search(r"prefers-color-scheme\s*:\s*dark", sel_lower):
                    scheme = "dark"
                elif re.search(r"prefers-color-scheme\s*:\s*light", sel_lower):
                    scheme = "light"
                if scheme is not None:
                    inner_light, inner_dark = _extract_raw_css_theme_tokens(
                        block_body,
                        media_scheme=scheme,
                    )
                    light_raw.update(inner_light)
                    dark_raw.update(inner_dark)
            continue

        decls = {m.group(1): m.group(2).strip() for m in CSS_VAR_DECL_RE.finditer(block_body)}
        if not decls:
            continue

        targets = _classify_css_theme_selector(selector, media_scheme=media_scheme)
        if "dark" in targets:
            dark_raw.update(decls)
        if "light" in targets:
            light_raw.update(decls)
    return light_raw, dark_raw


def parse_css_theme_tokens(css_text: str) -> tuple[dict[str, str], dict[str, str]]:
    """Extracts light and dark CSS custom property maps from tokens.css."""
    cleaned = CSS_COMMENT_RE.sub("", css_text)
    light_raw, dark_raw = _extract_raw_css_theme_tokens(cleaned)
    merged_dark = dict(light_raw)
    merged_dark.update(dark_raw)
    return _resolve_css_var_map(light_raw), _resolve_css_var_map(merged_dark)


_JS_REGEX_PRECEDING_KEYWORDS = frozenset({
    "return",
    "throw",
    "case",
    "delete",
    "void",
    "typeof",
    "yield",
    "await",
    "in",
    "instanceof",
    "of",
    "new",
    "else",
    "do",
})
_JS_REGEX_PRECEDING_PUNCT = frozenset("=([{,;:?!&|^~+-*%<>/")


def strip_js_comments(source: str) -> str:
    """Removes JS `//` and `/* */` comments while preserving strings, templates, and RegExp literals."""
    out: list[str] = []
    n = len(source)
    i = 0
    can_start_regex = True

    while i < n:
        ch = source[i]
        if ch in " \t\r\n\f\v":
            out.append(ch)
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = source[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(source[i])
                    i += 1
                elif c == quote:
                    break
            can_start_regex = False
            continue
        if ch == "`":
            out.append(ch)
            i += 1
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    out.append(c)
                    out.append(source[i + 1])
                    i += 2
                elif c == "`":
                    out.append(c)
                    i += 1
                    break
                elif c == "$" and i + 1 < n and source[i + 1] == "{":
                    out.append("${")
                    i += 2
                    brace_depth = 1
                    expr_start = i
                    while i < n and brace_depth > 0:
                        ec = source[i]
                        if ec in ("'", '"', "`"):
                            eq = ec
                            i += 1
                            while i < n:
                                sc = source[i]
                                i += 1
                                if sc == "\\" and i < n:
                                    i += 1
                                elif sc == eq:
                                    break
                        elif ec == "/" and i + 1 < n and source[i + 1] == "/":
                            i += 2
                            while i < n and source[i] != "\n":
                                i += 1
                        elif ec == "/" and i + 1 < n and source[i + 1] == "*":
                            i += 2
                            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                                i += 1
                            i = min(n, i + 2)
                        elif ec == "{":
                            brace_depth += 1
                            i += 1
                        elif ec == "}":
                            brace_depth -= 1
                            if brace_depth == 0:
                                out.append(strip_js_comments(source[expr_start:i]))
                                out.append("}")
                                i += 1
                                break
                            i += 1
                        else:
                            i += 1
                else:
                    out.append(c)
                    i += 1
            can_start_regex = False
            continue
        if ch == "/":
            nxt = source[i + 1] if i + 1 < n else ""
            if nxt == "/":
                i += 2
                while i < n and source[i] != "\n":
                    i += 1
                out.append(" ")
                continue
            if nxt == "*":
                i += 2
                has_newline = False
                while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                    if source[i] == "\n":
                        has_newline = True
                    i += 1
                i = min(n, i + 2)
                out.append("\n" if has_newline else " ")
                continue
            if can_start_regex:
                out.append(ch)
                i += 1
                in_class = False
                while i < n:
                    rc = source[i]
                    if rc in ("\n", "\r"):
                        break
                    out.append(rc)
                    i += 1
                    if rc == "\\" and i < n and source[i] not in ("\n", "\r"):
                        out.append(source[i])
                        i += 1
                    elif rc == "[":
                        in_class = True
                    elif rc == "]":
                        in_class = False
                    elif rc == "/" and not in_class:
                        while i < n and (source[i].isalpha() or source[i] == "$"):
                            out.append(source[i])
                            i += 1
                        break
                can_start_regex = False
                continue
            out.append(ch)
            i += 1
            can_start_regex = True
            continue
        if ch.isalpha() or ch in ("_", "$"):
            start = i
            i += 1
            while i < n and (source[i].isalnum() or source[i] in ("_", "$")):
                i += 1
            word = source[start:i]
            out.append(word)
            prev_non_ws = ""
            for prev_tok in reversed(out[:-1]):
                stripped_tok = prev_tok.strip()
                if stripped_tok:
                    prev_non_ws = stripped_tok[-1]
                    break
            can_start_regex = (prev_non_ws != ".") and (word in _JS_REGEX_PRECEDING_KEYWORDS)
            continue
        if ch.isdigit():
            out.append(ch)
            i += 1
            while i < n and (source[i].isalnum() or source[i] in (".", "_")):
                out.append(source[i])
                i += 1
            can_start_regex = False
            continue
        if ch in ("+", "-") and i + 1 < n and source[i + 1] == ch:
            out.append(ch * 2)
            i += 2
            can_start_regex = False
            continue
        out.append(ch)
        i += 1
        can_start_regex = ch in _JS_REGEX_PRECEDING_PUNCT

    return "".join(out)


# ---------------------------------------------------------------------------
# Pure-Python In-Memory FakeFirestoreClient
# ---------------------------------------------------------------------------


class FakeDocSnapshot:
    def __init__(self, doc_id: str, data: dict[str, Any] | None, ref: FakeDocRef) -> None:
        self.id = doc_id
        self._data = copy.deepcopy(data) if data is not None else None
        self.reference = ref

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._data) if self._data is not None else None


def _deep_merge_dicts(base: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, val in incoming.items():
        if isinstance(val, dict) and val and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge_dicts(merged[key], val)
        else:
            merged[key] = copy.deepcopy(val)
    return merged


def _extract_field(doc: dict[str, Any] | None, field_path: str) -> Any:
    if not isinstance(doc, dict):
        return _MISSING
    if field_path in doc:
        return doc[field_path]
    cur: Any = doc
    for part in field_path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


def _firestore_sort_key(val: Any) -> tuple[int, Any]:
    if val is _MISSING or val is None:
        return (99, 0)
    if isinstance(val, bool):
        return (0, int(val))
    if isinstance(val, (int, float)):
        fval = float(val)
        return (1, float("-inf") if math.isnan(fval) else fval)
    if isinstance(val, datetime):
        return (2, val.timestamp())
    if isinstance(val, str):
        return (3, val)
    if isinstance(val, (bytes, bytearray)):
        return (4, bytes(val))
    if isinstance(val, (list, tuple)):
        return (5, tuple(_firestore_sort_key(item) for item in val))
    if isinstance(val, dict):
        return (
            6,
            tuple(
                (str(k), _firestore_sort_key(v))
                for k, v in sorted(val.items(), key=lambda kv: str(kv[0]))
            ),
        )
    return (7, str(val))


class FakeDocRef:
    def __init__(self, store: dict[str, dict[str, Any]], path: str) -> None:
        self._store = store
        self.path = path
        self.id = path.rsplit("/", 1)[-1]

    def set(self, data: dict[str, Any], merge: bool = False) -> None:
        copied = copy.deepcopy(dict(data))
        if merge and self.path in self._store:
            self._store[self.path] = _deep_merge_dicts(self._store[self.path], copied)
        else:
            self._store[self.path] = copied

    def update(self, data: dict[str, Any]) -> None:
        if self.path not in self._store:
            raise KeyError(f"Document does not exist: {self.path}")
        updated = copy.deepcopy(self._store[self.path])
        for key, val in data.items():
            if "." in key:
                parts = key.split(".")
                target = updated
                for part in parts[:-1]:
                    nxt = target.get(part)
                    if not isinstance(nxt, dict):
                        nxt = {}
                        target[part] = nxt
                    target = nxt
                target[parts[-1]] = copy.deepcopy(val)
            else:
                updated[key] = copy.deepcopy(val)
        self._store[self.path] = updated

    def get(self, transaction: Any = None) -> FakeDocSnapshot:
        return FakeDocSnapshot(self.id, self._store.get(self.path), self)

    def delete(self) -> None:
        self._store.pop(self.path, None)

    def collection(self, name: str) -> FakeCollectionRef:
        if not name or "/" in name or name in (".", "..") or FIRESTORE_RESERVED_ID_RE.match(name):
            raise ValueError(f"Invalid Firestore collection name: {name!r}")
        return FakeCollectionRef(self._store, f"{self.path}/{name}")

    def list_collections(self) -> list[FakeCollectionRef]:
        prefix = self.path + "/"
        base_depth = self.path.count("/")
        subcol_names: set[str] = set()
        for key in list(self._store.keys()):
            if key.startswith(prefix):
                parts = key.split("/")
                if len(parts) > base_depth + 2:
                    subcol_names.add(parts[base_depth + 1])
        return [self.collection(name) for name in sorted(subcol_names)]


class FakeQuery:
    def __init__(
        self,
        store: dict[str, dict[str, Any]],
        prefix: str,
        filters: list[tuple[str, str, Any]] | None = None,
        orderings: list[tuple[str, bool]] | None = None,
        limit_count: int | None = None,
    ) -> None:
        self._store = store
        self._prefix = prefix
        self._filters = list(filters or [])
        self._orderings = list(orderings or [])
        self._limit = limit_count

    def where(
        self,
        field_path: str | None = None,
        op_string: str | None = None,
        value: Any = None,
        *,
        filter: Any = None,
    ) -> FakeQuery:
        if filter is not None:
            field_path = getattr(filter, "field_path", field_path)
            op_string = getattr(filter, "op_string", op_string)
            value = getattr(filter, "value", value)
        assert field_path is not None and op_string is not None
        return FakeQuery(
            self._store,
            self._prefix,
            [*self._filters, (field_path, op_string, value)],
            self._orderings,
            self._limit,
        )

    def order_by(self, field_path: str, direction: str = "ASCENDING") -> FakeQuery:
        desc = str(direction).upper().endswith("DESCENDING")
        return FakeQuery(
            self._store,
            self._prefix,
            self._filters,
            [*self._orderings, (field_path, desc)],
            self._limit,
        )

    def limit(self, count: int) -> FakeQuery:
        return FakeQuery(self._store, self._prefix, self._filters, self._orderings, count)

    @staticmethod
    def _matches(doc: dict[str, Any], field_path: str, op: str, expected: Any) -> bool:
        raw = _extract_field(doc, field_path)
        actual = None if raw is _MISSING else raw
        if op == "==":
            return actual == expected
        if op == "!=":
            return actual != expected
        if op == "in":
            return isinstance(expected, (list, tuple, set, frozenset)) and actual in expected
        if op in ("not-in", "not_in"):
            return isinstance(expected, (list, tuple, set, frozenset)) and actual not in expected
        if op in ("array_contains", "array-contains"):
            return isinstance(actual, list) and expected in actual
        if op in ("array_contains_any", "array-contains-any"):
            return (
                isinstance(actual, list)
                and isinstance(expected, (list, tuple, set, frozenset))
                and any(item in expected for item in actual)
            )
        if actual is None:
            return False
        try:
            if op == "<":
                return actual < expected
            if op == "<=":
                return actual <= expected
            if op == ">":
                return actual > expected
            if op == ">=":
                return actual >= expected
        except TypeError:
            return False
        raise ValueError(f"Unsupported FakeQuery operator: {op}")

    def stream(self, transaction: Any = None) -> list[FakeDocSnapshot]:
        target_depth = self._prefix.count("/") + 1
        prefix_slash = self._prefix + "/"
        snaps: list[FakeDocSnapshot] = []
        for path, payload in list(self._store.items()):
            if (
                path.startswith(prefix_slash)
                and path.count("/") == target_depth
                and all(self._matches(payload, f, op, val) for f, op, val in self._filters)
            ):
                ref = FakeDocRef(self._store, path)
                snaps.append(FakeDocSnapshot(ref.id, payload, ref))
        for field_path, desc in reversed(self._orderings):
            snaps.sort(
                key=lambda s, fp=field_path: _firestore_sort_key(
                    _extract_field(s.to_dict() or {}, fp)
                ),
                reverse=desc,
            )
        if self._limit is not None:
            snaps = snaps[: self._limit]
        return snaps

    def get(self, transaction: Any = None) -> list[FakeDocSnapshot]:
        return self.stream(transaction=transaction)


class FakeCollectionRef(FakeQuery):
    def __init__(self, store: dict[str, dict[str, Any]], prefix: str) -> None:
        super().__init__(store, prefix)

    def document(self, doc_id: str | None = None) -> FakeDocRef:
        if doc_id is not None and not isinstance(doc_id, str):
            raise ValueError(f"Invalid Firestore document ID: {doc_id!r}")
        resolved_id = uuid.uuid4().hex if doc_id is None else doc_id
        if (
            not resolved_id
            or "/" in resolved_id
            or resolved_id in (".", "..")
            or FIRESTORE_RESERVED_ID_RE.match(resolved_id)
        ):
            raise ValueError(f"Invalid Firestore document ID: {resolved_id!r}")
        return FakeDocRef(self._store, f"{self._prefix}/{resolved_id}")

    def add(self, data: dict[str, Any]) -> tuple[None, FakeDocRef]:
        ref = self.document()
        ref.set(data)
        return (None, ref)


class FakeWriteBatch:
    MAX_BATCH_OPS: int = 500

    def __init__(self, store: dict[str, dict[str, Any]] | None = None) -> None:
        self._store = store
        self._ops: list[Callable[[], None]] = []
        self._touched_paths: set[str] = set()

    def _record_path(self, ref: FakeDocRef) -> None:
        if ref.path in self._touched_paths:
            raise ValueError(
                f"Firestore WriteBatch cannot modify the same document twice in one commit: {ref.path!r}"
            )
        self._touched_paths.add(ref.path)

    def set(self, ref: FakeDocRef, data: dict[str, Any], merge: bool = False) -> FakeWriteBatch:
        self._record_path(ref)
        copied = copy.deepcopy(dict(data))
        self._ops.append(lambda: ref.set(copied, merge=merge))
        return self

    def update(self, ref: FakeDocRef, data: dict[str, Any]) -> FakeWriteBatch:
        self._record_path(ref)
        copied = copy.deepcopy(dict(data))
        self._ops.append(lambda: ref.update(copied))
        return self

    def delete(self, ref: FakeDocRef) -> FakeWriteBatch:
        self._record_path(ref)
        self._ops.append(ref.delete)
        return self

    def commit(self) -> list[None]:
        if len(self._ops) > self.MAX_BATCH_OPS:
            raise ValueError(
                f"Firestore WriteBatch exceeds maximum of {self.MAX_BATCH_OPS} operations "
                f"(got {len(self._ops)})."
            )
        rollback_snapshot = (
            copy.deepcopy(self._store) if self._store is not None else None
        )
        try:
            for op in self._ops:
                op()
        except Exception:
            if self._store is not None and rollback_snapshot is not None:
                self._store.clear()
                self._store.update(rollback_snapshot)
            raise
        finally:
            self._ops.clear()
            self._touched_paths.clear()
        return []


class FakeTransaction(FakeWriteBatch):
    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if exc_type is None:
            self.commit()

    def get(self, ref_or_query: Any) -> Any:
        return ref_or_query.get(transaction=self)


class FakeFirestoreClient:
    def __init__(self) -> None:
        self.store: dict[str, dict[str, Any]] = {}

    def collection(self, name: str) -> FakeCollectionRef:
        if not name or "/" in name or name in (".", "..") or FIRESTORE_RESERVED_ID_RE.match(name):
            raise ValueError(f"Invalid Firestore collection name: {name!r}")
        return FakeCollectionRef(self.store, name)

    def batch(self) -> FakeWriteBatch:
        return FakeWriteBatch(self.store)

    def transaction(self) -> FakeTransaction:
        return FakeTransaction(self.store)


# ---------------------------------------------------------------------------
# Fake External Boundary Adapters (OAuth PKCE, Cron OIDC, VAPID Push, SMTP)
# ---------------------------------------------------------------------------


@dataclass
class FakeOAuthAdapter:
    """Fake Google OAuth authorization-code exchanger & ID-token claim issuer."""

    clock_fn: Callable[[], datetime]
    client_id: str = DEFAULT_OAUTH_CLIENT_ID
    pending_codes: dict[str, dict[str, Any]] = field(default_factory=dict)
    exchanges: list[dict[str, Any]] = field(default_factory=list)

    def stage_code(
        self,
        code: str,
        *,
        email: str,
        name: str,
        sub: str | None = None,
        nonce: str | None = None,
        expected_code_challenge: str | None = None,
        override_claims: dict[str, Any] | None = None,
        code_verifier_override: Any = _UNSET,
    ) -> None:
        now_ts = int(self.clock_fn().timestamp())
        claims: dict[str, Any] = {
            "iss": "https://accounts.google.com",
            "aud": self.client_id,
            "sub": sub or f"google-sub-{hashlib.sha256(email.lower().encode()).hexdigest()[:16]}",
            "email": email,
            "email_verified": True,
            "name": name,
            "iat": now_ts,
            "exp": now_ts + 3600,
        }
        if nonce is not None:
            claims["nonce"] = nonce
        if override_claims:
            claims.update(override_claims)
        self.pending_codes[code] = {
            "claims": claims,
            "expected_code_challenge": expected_code_challenge,
            "code_verifier_override": code_verifier_override,
        }

    def __call__(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        code = kwargs.get("code") if "code" in kwargs else (args[0] if args else None)
        code_verifier = (
            kwargs.get("code_verifier")
            if "code_verifier" in kwargs
            else (args[1] if len(args) > 1 else None)
        )
        self.exchanges.append(
            {"args": args, "kwargs": kwargs, "code": code, "code_verifier": code_verifier}
        )
        if not code or code not in self.pending_codes:
            raise ValueError(f"Invalid or unknown OAuth authorization code: {code!r}")
        entry = self.pending_codes.pop(code)
        if entry.get("code_verifier_override", _UNSET) is not _UNSET:
            code_verifier = entry["code_verifier_override"]
        expected_challenge = entry.get("expected_code_challenge")
        if expected_challenge is not None:
            if not code_verifier or not str(code_verifier).strip():
                raise ValueError("Missing required PKCE code_verifier")
            digest = hashlib.sha256(str(code_verifier).encode("ascii")).digest()
            computed = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
            if computed != expected_challenge:
                raise ValueError("PKCE S256 code_verifier mismatch")
        return dict(entry["claims"])


@dataclass
class FakeOIDCVerifier:
    """Fake Cloud Scheduler Bearer OIDC JWT verifier."""

    clock_fn: Callable[[], datetime]
    expected_audience: str = DEFAULT_CRON_AUDIENCE
    service_account_email: str = DEFAULT_CRON_SA_EMAIL
    registered_tokens: dict[str, dict[str, Any]] = field(default_factory=dict)
    verifications: list[str] = field(default_factory=list)

    def register_token(self, token: str, claims: dict[str, Any]) -> None:
        self.registered_tokens[token] = dict(claims)

    def __call__(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        raw = (
            kwargs.get("token")
            or kwargs.get("raw_token")
            or kwargs.get("id_token")
            or (args[0] if args else "")
        )
        token = str(raw)
        audience_arg = (
            kwargs.get("expected_audience")
            or kwargs.get("audience")
            or (args[1] if len(args) > 1 else None)
        )
        self.verifications.append(token)
        if token in self.registered_tokens:
            claims = dict(self.registered_tokens[token])
        elif token == VALID_CRON_OIDC_TOKEN:
            now_ts = int(self.clock_fn().timestamp())
            active_aud = (
                self.expected_audience
                or os.getenv("CRON_OIDC_AUDIENCE", "").strip()
                or DEFAULT_CRON_AUDIENCE
            )
            active_sa = (
                self.service_account_email
                or os.getenv("CRON_SERVICE_ACCOUNT_EMAIL", "").strip()
                or DEFAULT_CRON_SA_EMAIL
            )
            claims = {
                "iss": "https://accounts.google.com",
                "aud": active_aud,
                "email": active_sa,
                "email_verified": True,
                "sub": "112233445566778899",
                "iat": now_ts,
                "exp": now_ts + 3600,
            }
        else:
            raise ValueError("Invalid or unauthorized OIDC Bearer token")

        if audience_arg and "aud" in claims and claims["aud"] != audience_arg:
            raise ValueError(
                f"OIDC audience mismatch: expected {audience_arg!r}, got {claims.get('aud')!r}"
            )
        return claims


@dataclass
class FakePushSender:
    """Fake RFC 8030 / VAPID Web Push sender."""

    sent: list[dict[str, Any]] = field(default_factory=list)
    fail_endpoints: set[str] = field(default_factory=set)

    def __call__(self, *args: Any, **kwargs: Any) -> bool:
        endpoint = kwargs.get("endpoint", "")
        subscription = kwargs.get("subscription")
        if not endpoint and subscription is not None:
            endpoint = getattr(
                subscription,
                "endpoint",
                subscription.get("endpoint", "") if isinstance(subscription, dict) else "",
            )
        if not endpoint and args:
            first = args[0]
            endpoint = getattr(
                first,
                "endpoint",
                first.get("endpoint", "") if isinstance(first, dict) else str(first),
            )
        if endpoint in self.fail_endpoints:
            raise RuntimeError(f"Simulated push delivery failure for {endpoint}")
        self.sent.append({"endpoint": endpoint, "args": args, "kwargs": kwargs})
        return True


@dataclass
class FakeEmailSender:
    """Fake SMTP email reminder sender."""

    sent: list[dict[str, Any]] = field(default_factory=list)

    def __call__(self, *args: Any, **kwargs: Any) -> bool:
        to_addr = (
            kwargs.get("to_email")
            or kwargs.get("email")
            or kwargs.get("recipient")
            or kwargs.get("to")
        )
        subject = kwargs.get("subject", "")
        body = kwargs.get("body") or kwargs.get("text") or kwargs.get("message", "")
        if args:
            first = args[0]
            if hasattr(first, "get_content"):
                to_addr = first.get("To", to_addr)
                subject = first.get("Subject", subject)
                body = first.get_content()
            elif isinstance(first, dict):
                to_addr = first.get("to") or first.get("email") or to_addr
                subject = first.get("subject", subject)
                body = first.get("body", body)
            elif to_addr is None:
                to_addr = str(first)
                if len(args) > 1 and not subject:
                    subject = str(args[1])
                if len(args) > 2 and not body:
                    body = str(args[2])
        self.sent.append({"to": to_addr, "subject": subject, "body": body, "raw_kwargs": kwargs})
        return True


# ---------------------------------------------------------------------------
# Opaque-Box Browser Session Helper (Scheme Cookies + X-CSRF-Token)
# ---------------------------------------------------------------------------


class StrideE2EClient:
    """Opaque-box browser session helper managing scheme cookies and X-CSRF-Token."""

    def __init__(
        self,
        app: Any,
        fake_oauth: FakeOAuthAdapter,
        *,
        base_url: str = "http://127.0.0.1:8086",
        client_ip: str = "10.10.0.1",
    ) -> None:
        test_client_cls = load_test_client_cls()
        self._app = app
        self._fake_oauth = fake_oauth
        self._base_url = base_url
        self._ip_octet = int(client_ip.rsplit(".", 1)[-1])
        self._subnet_octet = 10
        self.http = test_client_cls(app, base_url=base_url, client=(client_ip, 50000))
        self.csrf_token: str | None = None
        self.user: dict[str, Any] | None = None

    def rotate_network_ip(self) -> None:
        """Simulates Wi-Fi -> LTE IP handoff while retaining session cookie jar and CSRF token."""
        test_client_cls = load_test_client_cls()
        self._subnet_octet = (self._subnet_octet % 200) + 11
        self._ip_octet = (self._ip_octet % 240) + 10
        new_ip = f"10.{self._subnet_octet}.0.{self._ip_octet}"
        old_cookies = self.http.cookies
        self.http = test_client_cls(
            self._app,
            base_url=self._base_url,
            cookies=old_cookies,
            client=(new_ip, 50000),
        )

    def refresh_session(self) -> dict[str, Any]:
        res = self.http.get("/api/auth/session")
        assert res.status_code == 200, res.text
        payload = res.json()
        self.csrf_token = payload.get("csrf_token")
        self.user = payload.get("user")
        return payload

    def oauth_login(
        self,
        *,
        email: str,
        name: str,
        sub: str | None = None,
        override_claims: dict[str, Any] | None = None,
        tamper_state: str | None = None,
        tamper_code_challenge: str | None = None,
        code_verifier_override: Any = _UNSET,
        tamper_code_verifier: Any = _UNSET,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        """Executes full two-step Google OAuth authorization-code + PKCE redirect handshake."""
        start_res = self.http.get(
            "/api/auth/google/start",
            follow_redirects=False,
            headers=extra_headers,
        )
        assert start_res.status_code in (302, 303, 307), start_res.text
        location = start_res.headers["location"]
        parsed = urlparse(location)
        query = parse_qs(parsed.query)
        state_vals = query.get("state", [])
        assert state_vals and state_vals[0].strip(), "Missing OAuth state in start redirect"
        state = state_vals[0]
        nonce = query.get("nonce", [""])[0]
        assert isinstance(nonce, str) and nonce.strip(), "Missing OAuth nonce in start redirect"
        code_challenge = query.get("code_challenge", [""])[0]
        assert isinstance(code_challenge, str) and code_challenge.strip(), (
            "Missing PKCE code_challenge in start redirect"
        )
        assert query.get("code_challenge_method", [""])[0] == "S256", (
            "Expected PKCE code_challenge_method=S256 in start redirect"
        )
        scope = query.get("scope", [""])[0]
        assert "calendar" not in scope.lower(), "Calendar OAuth scope must never be requested"

        effective_verifier_override = (
            tamper_code_verifier
            if tamper_code_verifier is not _UNSET
            else code_verifier_override
        )
        effective_challenge = (
            tamper_code_challenge if tamper_code_challenge is not None else code_challenge
        )
        code = f"code-{uuid.uuid4().hex[:12]}"
        self._fake_oauth.stage_code(
            code,
            email=email,
            name=name,
            sub=sub,
            nonce=nonce,
            expected_code_challenge=effective_challenge,
            override_claims=override_claims,
            code_verifier_override=effective_verifier_override,
        )
        cb_state = tamper_state if tamper_state is not None else state
        cb_res = self.http.get(
            f"/api/auth/google/callback?code={code}&state={cb_state}",
            follow_redirects=False,
            headers=extra_headers,
        )
        if cb_res.status_code in (302, 303, 307):
            sess_res = self.http.get("/api/auth/session", headers=extra_headers)
            assert sess_res.status_code == 200, sess_res.text
            payload = sess_res.json()
            self.csrf_token = payload.get("csrf_token")
            self.user = payload.get("user")
        return cb_res

    def dev_login(self, user_id: str, *, email: str | None = None, name: str | None = None) -> Any:
        body: dict[str, Any] = {"user_id": user_id}
        if email is not None:
            body["email"] = email
        if name is not None:
            body["name"] = name
        res = self.http.post("/api/auth/dev-login", json=body)
        if res.status_code == 200:
            data = res.json()
            self.csrf_token = data.get("csrf_token")
            self.user = data.get("user")
            if not self.csrf_token:
                self.refresh_session()
        return res

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.http.get(path, **kwargs)

    def post(
        self,
        path: str,
        json: Any = None,
        *,
        include_csrf: bool = True,
        csrf_override: str | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> Any:
        merged_headers = dict(headers or {})
        if include_csrf:
            token = csrf_override if csrf_override is not None else (self.csrf_token or "")
            merged_headers["X-CSRF-Token"] = token
        return self.http.post(path, json=json, headers=merged_headers, **kwargs)

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        return self.http.request(method, path, **kwargs)

    def update_sharing(self, **sharing_flags: bool) -> Any:
        """Updates owner SharingSettings via POST /api/me/settings."""
        res = self.post("/api/me/settings", json={"sharing": sharing_flags})
        if res.status_code == 422:
            res = self.post("/api/me/settings", json=sharing_flags)
        return res

    def category_map(self) -> dict[str, dict[str, Any]]:
        """Returns {category_name: category_dict} for active categories from GET /api/me."""
        res = self.get("/api/me")
        assert res.status_code == 200, res.text
        return {c["name"]: c for c in res.json()["categories"] if not c.get("archived")}

    def logout(self) -> Any:
        res = self.post("/api/auth/logout", json={})
        if res.status_code == 200:
            self.csrf_token = None
            self.user = None
        return res


# ---------------------------------------------------------------------------
# Controllable Clock Builder & Subprocess Node Test Runner
# ---------------------------------------------------------------------------


def build_controllable_clock(initial_utc: datetime) -> Any:
    """Subclasses stride.clock.FixedClock with local-timezone and delta helpers."""
    fixed_clock_cls = load_stride_symbol("stride.clock", "FixedClock")

    class E2EControllableClock(fixed_clock_cls):  # type: ignore[misc, valid-type]
        def __init__(self, start_utc: datetime) -> None:
            super().__init__(start_utc)

        def set_local(self, local_date: str, hhmm: str, tz_name: str = "UTC") -> datetime:
            year, month, day = (int(p) for p in local_date.split("-"))
            parts = [int(p) for p in hhmm.split(":")]
            hour, minute = parts[0], parts[1]
            second = parts[2] if len(parts) > 2 else 0
            local_dt = datetime(year, month, day, hour, minute, second, tzinfo=ZoneInfo(tz_name))
            utc_dt = local_dt.astimezone(UTC)
            self.set_utc(utc_dt)
            return utc_dt

        def advance_by(
            self,
            *,
            days: int = 0,
            hours: int = 0,
            minutes: int = 0,
            seconds: float = 0.0,
        ) -> datetime:
            total_seconds = days * 86400 + hours * 3600 + minutes * 60 + seconds
            self.advance(seconds=total_seconds)
            return self.now_utc()

    return E2EControllableClock(initial_utc)


@dataclass
class NodeTestRunner:
    """Runs `node --test` over Stride ES-module frontend tests via subprocess."""

    stride_root: Path = STRIDE_ROOT

    def run_all(self) -> subprocess.CompletedProcess[str]:
        tests_dir = self.stride_root / "static" / "js" / "tests"
        assert tests_dir.is_dir(), f"Missing frontend test directory deliverable: {tests_dir}"
        test_files = sorted(str(p) for p in tests_dir.glob("*.test.mjs"))
        assert test_files, f"No *.test.mjs files found under {tests_dir}"
        return self.run_files(*test_files)

    def run_matching(self, keyword: str) -> subprocess.CompletedProcess[str]:
        tests_dir = self.stride_root / "static" / "js" / "tests"
        assert tests_dir.is_dir(), f"Missing frontend test directory deliverable: {tests_dir}"
        matched = sorted(
            str(p) for p in tests_dir.glob("*.test.mjs") if keyword.lower() in p.name.lower()
        )
        assert matched, f"No *.test.mjs matched {keyword!r}"
        return self.run_files(*matched)

    def run_files(self, *file_paths: str) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run(
            ["node", "--test", *file_paths],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 0, (
            f"`node --test` failed (rc={proc.returncode}):\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
        return proc


# ---------------------------------------------------------------------------
# Unified E2E Harness & Pytest Fixtures
# ---------------------------------------------------------------------------


@dataclass
class E2EHarness:
    app: Any
    repo: Any
    backend_name: str
    clock: Any
    fake_oauth: FakeOAuthAdapter
    fake_oidc: FakeOIDCVerifier
    fake_push: FakePushSender
    fake_email: FakeEmailSender
    _actor_counter: int = 0

    def make_actor(
        self,
        *,
        scheme: str = "http",
        client_ip: str | None = None,
    ) -> StrideE2EClient:
        self._actor_counter += 1
        ip = client_ip or f"10.10.0.{self._actor_counter}"
        base_url = "https://stride.example.com" if scheme == "https" else "http://127.0.0.1:8086"
        return StrideE2EClient(self.app, self.fake_oauth, base_url=base_url, client_ip=ip)

    def create_authenticated_actor(
        self,
        *,
        email: str = "ana@example.com",
        name: str = "Ana",
        timezone_name: str | None = None,
        scheme: str = "http",
    ) -> StrideE2EClient:
        actor = self.make_actor(scheme=scheme)
        cb_res = actor.oauth_login(email=email, name=name)
        assert cb_res.status_code in (302, 303, 307), cb_res.text
        assert actor.csrf_token, "Expected CSRF token after OAuth callback"
        if timezone_name is not None:
            tz_res = actor.post("/api/me/settings", json={"timezone": timezone_name})
            assert tz_res.status_code == 200, tz_res.text
        return actor

    def trigger_cron(
        self,
        window: str,
        *,
        bearer_token: str | None = VALID_CRON_OIDC_TOKEN,
        raw_auth_header: str | None = None,
    ) -> Any:
        actor = self.make_actor()
        headers: dict[str, str] = {}
        if raw_auth_header is not None:
            headers["Authorization"] = raw_auth_header
        elif bearer_token is not None:
            headers["Authorization"] = f"Bearer {bearer_token}"
        return actor.post(f"/api/cron/{window}", json={}, include_csrf=False, headers=headers)

    def onboard_household_member(
        self,
        admin_client: StrideE2EClient,
        *,
        email: str,
        name: str,
        household_name: str = "Casa Santos",
        role: str = "member",
        scheme: str = "http",
    ) -> StrideE2EClient:
        fam_res = admin_client.get("/api/family")
        assert fam_res.status_code == 200, fam_res.text
        fam = fam_res.json()
        if not fam.get("household"):
            hh_res = admin_client.post("/api/family/households", json={"name": household_name})
            assert hh_res.status_code == 200, hh_res.text
        inv_res = admin_client.post(
            "/api/family/invitations",
            json={"email": email, "role": role},
        )
        assert inv_res.status_code == 200, inv_res.text
        member_client = self.make_actor(scheme=scheme)
        cb_res = member_client.oauth_login(email=email, name=name)
        assert cb_res.status_code in (302, 303, 307), cb_res.text
        return member_client


def _instantiate_repo(backend_name: str, db_file: Path, collection_prefix: str) -> Any:
    if backend_name == "sqlite":
        sqlite_cls = load_stride_symbol("stride.storage.sqlite_repo", "SQLiteRepository")
        sig = inspect.signature(sqlite_cls.__init__)
        params = [p for k, p in sig.parameters.items() if k != "self"]
        if params and params[0].kind == inspect.Parameter.KEYWORD_ONLY:
            return sqlite_cls(**{params[0].name: str(db_file)})
        return sqlite_cls(str(db_file))
    if backend_name == "firestore":
        fs_cls = load_stride_symbol("stride.storage.firestore_repo", "FirestoreRepository")
        fs_fake = FakeFirestoreClient()
        sig = inspect.signature(fs_cls.__init__)
        kwargs: dict[str, Any] = {}
        if "firestore_client" in sig.parameters:
            kwargs["firestore_client"] = fs_fake
        elif "client" in sig.parameters:
            kwargs["client"] = fs_fake
        if "collection_prefix" in sig.parameters:
            kwargs["collection_prefix"] = collection_prefix
        if kwargs:
            return fs_cls(**kwargs)
        return fs_cls(fs_fake)
    raise ValueError(f"Unsupported backend_name: {backend_name}")


@pytest.fixture
def fixed_clock() -> Any:
    return build_controllable_clock(datetime(2026, 11, 16, 14, 30, 0, tzinfo=UTC))


@pytest.fixture
def fake_firestore_client() -> FakeFirestoreClient:
    return FakeFirestoreClient()


@pytest.fixture
def node_test_runner() -> NodeTestRunner:
    return NodeTestRunner()


@pytest.fixture
def make_harness(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Callable[..., E2EHarness]]:
    created_repos: list[Any] = []

    def _factory(
        *,
        backend_name: str = "sqlite",
        app_env: str = "test",
        local_dev_auth: bool = True,
        bootstrap_admins: str = "ana@example.com,admin@example.com",
        initial_utc: datetime | None = None,
        env_overrides: dict[str, str | None] | None = None,
    ) -> E2EHarness:
        db_file = tmp_path / f"stride_{uuid.uuid4().hex[:8]}.sqlite3"
        col_prefix = f"stride_e2e_{uuid.uuid4().hex[:6]}"
        env_map: dict[str, str] = {
            "APP_ENV": app_env,
            "WEB_UI_HOST": "127.0.0.1",
            "WEB_UI_PORT": "8086",
            "PUBLIC_BASE_URL": "http://127.0.0.1:8086",
            "LOCAL_DEV_AUTH": "true" if local_dev_auth else "false",
            "STORAGE_BACKEND": backend_name,
            "SQLITE_DB_PATH": str(db_file),
            "FIRESTORE_COLLECTION_PREFIX": col_prefix,
            "GOOGLE_OAUTH_CLIENT_ID": DEFAULT_OAUTH_CLIENT_ID,
            "GOOGLE_OAUTH_CLIENT_SECRET": "stride-e2e-client-secret-placeholder",
            "BOOTSTRAP_ADMIN_EMAILS": bootstrap_admins,
            "CRON_OIDC_AUDIENCE": DEFAULT_CRON_AUDIENCE,
            "CRON_SERVICE_ACCOUNT_EMAIL": DEFAULT_CRON_SA_EMAIL,
            "SESSION_SECRET_KEY": "a1" * 32,
            "CSRF_SECRET_KEY": "b2" * 32,
            "ENABLE_WEB_PUSH": "true",
            "VAPID_SUBJECT": "mailto:stride@example.com",
            "ENABLE_SMTP_EMAIL": "true",
            "SMTP_HOST": "127.0.0.1",
            "SMTP_PORT": "2525",
            "SMTP_FROM_EMAIL": "stride@example.com",
        }
        if env_overrides:
            for key, val in env_overrides.items():
                if val is None:
                    env_map.pop(key, None)
                    monkeypatch.delenv(key, raising=False)
                else:
                    env_map[key] = str(val)

        for key, val in env_map.items():
            monkeypatch.setenv(key, val)

        create_app = load_stride_symbol("stride.main", "create_app")
        app_config_cls = load_stride_symbol("stride.config", "AppConfig")

        config = (
            app_config_cls.from_env()
            if hasattr(app_config_cls, "from_env")
            else app_config_cls()
        )
        clock = build_controllable_clock(
            initial_utc or datetime(2026, 11, 16, 14, 30, 0, tzinfo=UTC)
        )
        repo = _instantiate_repo(backend_name, db_file, col_prefix)
        created_repos.append(repo)

        fake_oauth = FakeOAuthAdapter(
            clock_fn=clock.now_utc,
            client_id=getattr(config, "google_oauth_client_id", "") or DEFAULT_OAUTH_CLIENT_ID,
        )
        fake_oidc = FakeOIDCVerifier(
            clock_fn=clock.now_utc,
            expected_audience=getattr(config, "cron_oidc_audience", "") or DEFAULT_CRON_AUDIENCE,
            service_account_email=(
                getattr(config, "cron_service_account_email", "") or DEFAULT_CRON_SA_EMAIL
            ),
        )
        fake_push = FakePushSender()
        fake_email = FakeEmailSender()

        app = create_app(
            config=config,
            repo=repo,
            clock=clock,
            oidc_verifier=fake_oidc,
            oauth_exchanger=fake_oauth,
            push_sender=fake_push,
            email_sender=fake_email,
        )
        return E2EHarness(
            app=app,
            repo=repo,
            backend_name=backend_name,
            clock=clock,
            fake_oauth=fake_oauth,
            fake_oidc=fake_oidc,
            fake_push=fake_push,
            fake_email=fake_email,
        )

    try:
        yield _factory
    finally:
        for repo in created_repos:
            close_fn = getattr(repo, "close", None)
            if callable(close_fn):
                close_fn()


@pytest.fixture
def e2e_harness(make_harness: Callable[..., E2EHarness]) -> E2EHarness:
    return make_harness(backend_name="sqlite")


@pytest.fixture(params=["sqlite", "firestore"])
def dual_backend_harness(
    request: pytest.FixtureRequest,
    make_harness: Callable[..., E2EHarness],
) -> E2EHarness:
    return make_harness(backend_name=str(request.param))


@pytest.fixture
def anon_client(e2e_harness: E2EHarness) -> StrideE2EClient:
    return e2e_harness.make_actor(scheme="http")


@pytest.fixture
def https_anon_client(e2e_harness: E2EHarness) -> StrideE2EClient:
    return e2e_harness.make_actor(scheme="https")


@pytest.fixture
def auth_client(e2e_harness: E2EHarness) -> StrideE2EClient:
    return e2e_harness.create_authenticated_actor(email="ana@example.com", name="Ana")
