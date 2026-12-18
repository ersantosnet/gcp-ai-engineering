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
"""Hardened YAML 1.2 Core Schema frontmatter parser, RFC 3339 validator, and OKF document serializer."""

from __future__ import annotations

import datetime
import os
import re
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from okf_lab.paths import classify_bundle_file, ensure_within_bundle

MAX_FILE_BYTES: int = 1_048_576  # 1 MiB
MAX_FRONTMATTER_BYTES: int = 65_536  # 64 KB
MAX_YAML_DEPTH: int = 16
MAX_YAML_NODES: int = 2_000

LIST_FIELDS: frozenset[str] = frozenset({"tags", "sources", "verified", "parameters"})
TIMESTAMP_FIELDS: frozenset[str] = frozenset(
    {"stale_after", "at", "last_modified", "from", "to"}
)

_ALLOWED_YAML12_TAGS: frozenset[str] = frozenset(
    {
        "tag:yaml.org,2002:str",
        "tag:yaml.org,2002:int",
        "tag:yaml.org,2002:float",
        "tag:yaml.org,2002:bool",
        "tag:yaml.org,2002:null",
        "tag:yaml.org,2002:seq",
        "tag:yaml.org,2002:map",
    }
)

_YAML12_BOOL_RE: re.Pattern[str] = re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$")
_YAML12_INT_RE: re.Pattern[str] = re.compile(r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$")
_YAML12_FLOAT_RE: re.Pattern[str] = re.compile(
    r"^(?:[-+]?(?:\.[0-9]+|[0-9]+\.[0-9]*)(?:[eE][-+]?[0-9]+)?"
    r"|[-+]?[0-9]+[eE][-+]?[0-9]+"
    r"|[-+]?\.(?:inf|Inf|INF)"
    r"|\.(?:nan|NaN|NAN))$"
)

_RFC3339_DATE_RE: re.Pattern[str] = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$", re.ASCII)
_RFC3339_DATETIME_RE: re.Pattern[str] = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})"
    r"(?:\.([0-9]{1,9}))?"
    r"(?:([Zz])|([+-])([0-9]{2}):([0-9]{2}))$",
    re.ASCII,
)

_AMBIGUOUS_YAML_SCALAR_RE: re.Pattern[str] = re.compile(
    r"^(?:yes|no|on|off|y|n|true|false|null|~|"
    r"[-+]?(?:0[xo]?[0-9a-fA-F_]+|[0-9]+(?:\.[0-9]*)?(?:[eE][-+]?[0-9]+)?)|"
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[Tt].*)?)$",
    re.IGNORECASE | re.ASCII,
)


class OkfParseError(ValueError):
    """Raised when an OKF document violates file caps, YAML 1.2 safety, or RFC 3339 rules."""

    def __init__(self, message: str, *, code: str = "INVALID_FRONTMATTER") -> None:
        super().__init__(message)
        self.code: str = code


@dataclass(frozen=True)
class OkfDocument:
    """Parsed OKF v0.3 Markdown document with normalized YAML 1.2 frontmatter."""

    concept_id: str
    path: Path
    rel_path: str
    frontmatter: dict[str, Any]
    body: str
    raw_frontmatter: str
    has_frontmatter: bool
    kind: str
    warnings: tuple[str, ...] = ()


def _build_yaml12_implicit_resolvers() -> dict[str | None, list[tuple[str, re.Pattern[str]]]]:
    """Copy `SafeLoader` implicit resolvers and replace YAML 1.1 bool/timestamp/int/float/merge rules with YAML 1.2 Core Schema."""
    stripped_tags = {
        "tag:yaml.org,2002:bool",
        "tag:yaml.org,2002:timestamp",
        "tag:yaml.org,2002:int",
        "tag:yaml.org,2002:float",
        "tag:yaml.org,2002:merge",
        "tag:yaml.org,2002:value",
    }
    resolvers: dict[str | None, list[tuple[str, re.Pattern[str]]]] = {}
    for first_char, entries in yaml.SafeLoader.yaml_implicit_resolvers.items():
        filtered = [(tag, pattern) for tag, pattern in entries if tag not in stripped_tags]
        if filtered:
            resolvers[first_char] = filtered

    for ch in ("t", "T", "f", "F"):
        resolvers.setdefault(ch, []).append(("tag:yaml.org,2002:bool", _YAML12_BOOL_RE))
    for ch in ("-", "+", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
        resolvers.setdefault(ch, []).append(("tag:yaml.org,2002:int", _YAML12_INT_RE))
        resolvers.setdefault(ch, []).append(("tag:yaml.org,2002:float", _YAML12_FLOAT_RE))
    resolvers.setdefault(".", []).append(("tag:yaml.org,2002:float", _YAML12_FLOAT_RE))
    return resolvers


class YAML12SafeLoader(yaml.SafeLoader):
    """Hardened YAML 1.2 Core Schema SafeLoader rejecting aliases, custom tags, duplicate keys, and depth/node bombs."""

    yaml_implicit_resolvers = _build_yaml12_implicit_resolvers()

    def __init__(self, stream: Any) -> None:
        super().__init__(stream)
        self._okf_depth: int = 0
        self._okf_nodes: int = 0

    def compose_node(self, parent: Any, index: Any) -> yaml.Node:
        if self.check_event(yaml.AliasEvent):
            raise OkfParseError(
                "YAML aliases are forbidden in OKF frontmatter.",
                code="YAML_ALIAS_FORBIDDEN",
            )
        event = self.peek_event()
        if getattr(event, "anchor", None) is not None:
            raise OkfParseError(
                f"YAML anchors are forbidden in OKF frontmatter (anchor: &{event.anchor}).",
                code="YAML_ALIAS_FORBIDDEN",
            )
        event_tag = getattr(event, "tag", None)
        if event_tag is not None and event_tag not in _ALLOWED_YAML12_TAGS:
            raise OkfParseError(
                f"Custom or non-standard YAML tag is forbidden: {event_tag!r}",
                code="YAML_TAG_FORBIDDEN",
            )

        self._okf_nodes += 1
        if self._okf_nodes > MAX_YAML_NODES:
            raise OkfParseError(
                f"YAML frontmatter exceeds maximum node count ({MAX_YAML_NODES}).",
                code="YAML_DEPTH_EXCEEDED",
            )

        is_collection = isinstance(event, (yaml.SequenceStartEvent, yaml.MappingStartEvent))
        if is_collection:
            self._okf_depth += 1
            if self._okf_depth > MAX_YAML_DEPTH:
                raise OkfParseError(
                    f"YAML frontmatter exceeds maximum nesting depth ({MAX_YAML_DEPTH}).",
                    code="YAML_DEPTH_EXCEEDED",
                )
        try:
            node = super().compose_node(parent, index)
        finally:
            if is_collection:
                self._okf_depth -= 1

        if node.tag not in _ALLOWED_YAML12_TAGS:
            raise OkfParseError(
                f"Resolved YAML tag is forbidden: {node.tag!r}",
                code="YAML_TAG_FORBIDDEN",
            )
        return node

    def construct_yaml_bool(self, node: yaml.ScalarNode) -> bool:
        value = self.construct_scalar(node)
        if value in {"true", "True", "TRUE"}:
            return True
        if value in {"false", "False", "FALSE"}:
            return False
        raise OkfParseError(
            f"Invalid YAML 1.2 boolean literal: {value!r}",
            code="INVALID_FRONTMATTER",
        )

    def construct_yaml_int(self, node: yaml.ScalarNode) -> int:
        value = str(self.construct_scalar(node))
        try:
            if value.startswith(("0o", "0O")):
                return int(value[2:], 8)
            if value.startswith(("0x", "0X")):
                return int(value[2:], 16)
            return int(value, 10)
        except ValueError as exc:
            raise OkfParseError(
                f"Invalid or oversized YAML 1.2 integer scalar: {exc}",
                code="INVALID_FRONTMATTER",
            ) from exc

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        if not isinstance(node, yaml.MappingNode):
            raise OkfParseError(
                f"Expected a YAML mapping node, got {type(node).__name__}.",
                code="INVALID_FRONTMATTER",
            )
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, Hashable):
                raise OkfParseError(
                    f"Unhashable YAML mapping key: {key!r}",
                    code="INVALID_FRONTMATTER",
                )
            if key in mapping:
                raise OkfParseError(
                    f"Duplicate YAML mapping key: {key!r}",
                    code="DUPLICATE_KEY",
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


YAML12SafeLoader.add_constructor("tag:yaml.org,2002:bool", YAML12SafeLoader.construct_yaml_bool)
YAML12SafeLoader.add_constructor("tag:yaml.org,2002:int", YAML12SafeLoader.construct_yaml_int)
YAML12SafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    YAML12SafeLoader.construct_mapping,
)


class _YAML12SafeDumper(yaml.SafeDumper):
    """Safe YAML dumper disabling aliases and quoting YAML 1.1 ambiguous strings."""

    def ignore_aliases(self, data: Any) -> bool:
        return True


def _represent_yaml12_str(dumper: yaml.SafeDumper, data: str) -> yaml.ScalarNode:
    if "\n" in data:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")
    if _AMBIGUOUS_YAML_SCALAR_RE.match(data):
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style='"')
    return dumper.represent_scalar("tag:yaml.org,2002:str", data)


_YAML12SafeDumper.add_representer(str, _represent_yaml12_str)


def parse_rfc3339(value: Any) -> datetime.datetime:
    """Parse strict RFC 3339 date-only (`YYYY-MM-DD` as UTC midnight) or offset date-time."""
    if not isinstance(value, str):
        raise OkfParseError(
            f"RFC 3339 timestamp must be a string, got {type(value).__name__}.",
            code="INVALID_TIMESTAMP",
        )
    text = value.strip()
    if text != value or not text:
        raise OkfParseError(
            f"Invalid RFC 3339 timestamp: {value!r}",
            code="INVALID_TIMESTAMP",
        )

    date_match = _RFC3339_DATE_RE.match(text)
    if date_match:
        year, month, day = (int(g) for g in date_match.groups())
        try:
            return datetime.datetime(year, month, day, 0, 0, 0, tzinfo=datetime.UTC)
        except ValueError as exc:
            raise OkfParseError(
                f"Invalid calendar date in RFC 3339 timestamp {value!r}: {exc}",
                code="INVALID_TIMESTAMP",
            ) from exc

    dt_match = _RFC3339_DATETIME_RE.match(text)
    if dt_match:
        year = int(dt_match.group(1))
        month = int(dt_match.group(2))
        day = int(dt_match.group(3))
        hour = int(dt_match.group(4))
        minute = int(dt_match.group(5))
        second = int(dt_match.group(6))
        frac = dt_match.group(7)
        microsecond = int(frac.ljust(6, "0")[:6]) if frac else 0

        if dt_match.group(8) is not None:
            tzinfo: datetime.tzinfo = datetime.UTC
        else:
            sign = 1 if dt_match.group(9) == "+" else -1
            off_h = int(dt_match.group(10))
            off_m = int(dt_match.group(11))
            if off_h > 23 or off_m > 59:
                raise OkfParseError(
                    f"Invalid UTC offset in RFC 3339 timestamp: {value!r}",
                    code="INVALID_TIMESTAMP",
                )
            tzinfo = datetime.timezone(sign * datetime.timedelta(hours=off_h, minutes=off_m))

        try:
            return datetime.datetime(
                year, month, day, hour, minute, second, microsecond, tzinfo=tzinfo
            )
        except ValueError as exc:
            raise OkfParseError(
                f"Invalid date-time in RFC 3339 timestamp {value!r}: {exc}",
                code="INVALID_TIMESTAMP",
            ) from exc

    raise OkfParseError(
        f"Timestamp {value!r} is not valid RFC 3339 (expected YYYY-MM-DD or offset date-time).",
        code="INVALID_TIMESTAMP",
    )


def _normalize_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        cleaned_map: dict[str, Any] = {}
        for k, v in value.items():
            norm_v = _normalize_value(v)
            if norm_v is None or norm_v == "" or norm_v == []:
                continue
            cleaned_map[str(k)] = norm_v
        return cleaned_map
    if isinstance(value, list):
        out: list[Any] = []
        for item in value:
            norm_item = _normalize_value(item)
            if norm_item is None or norm_item == "" or norm_item == []:
                continue
            out.append(norm_item)
        return out
    return value


def normalize_frontmatter(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize OKF v0.3 frontmatter: drop null/empty values, wrap scalar list fields, preserve `x-*`."""
    normalized: dict[str, Any] = {}
    for key, val in raw.items():
        key_str = str(key)
        if key_str in LIST_FIELDS:
            if val is None or val == "" or val == []:
                continue
            if isinstance(val, list):
                norm_list = _normalize_value(val)
                if norm_list:
                    normalized[key_str] = norm_list
            else:
                norm_item = _normalize_value(val)
                if norm_item is not None and norm_item != "" and norm_item != []:
                    normalized[key_str] = [norm_item]
            continue

        norm_val = _normalize_value(val)
        if norm_val is None or norm_val == "" or norm_val == []:
            continue
        normalized[key_str] = norm_val
    return normalized


def _split_frontmatter(text: str) -> tuple[bool, str, str]:
    """Split optional leading YAML frontmatter (`---` ... `---`) from Markdown body."""
    cleaned = text[1:] if text.startswith("\ufeff") else text
    lines = cleaned.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return False, "", cleaned

    for idx in range(1, len(lines)):
        if lines[idx].rstrip("\r\n") == "---":
            raw_fm = "".join(lines[1:idx])
            body = "".join(lines[idx + 1 :])
            return True, raw_fm, body

    raise OkfParseError(
        "Unterminated YAML frontmatter: missing closing '---' delimiter.",
        code="INVALID_FRONTMATTER",
    )


def parse_okf_text(text: str, *, path: Path, bundle_root: Path) -> OkfDocument:
    """Parse an OKF v0.3 Markdown text string enforcing file/frontmatter byte caps and YAML 1.2 safety."""
    encoded_bytes = len(text.encode("utf-8"))
    if encoded_bytes > MAX_FILE_BYTES:
        raise OkfParseError(
            f"Document {path.name} ({encoded_bytes} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES}).",
            code="FILE_TOO_LARGE",
        )

    safe_path = ensure_within_bundle(bundle_root, path)
    root_real = os.path.realpath(bundle_root)
    rel_path = Path(os.path.relpath(safe_path, root_real)).as_posix()
    concept_id = rel_path[:-3] if rel_path.endswith(".md") else rel_path

    has_fm, raw_fm, body = _split_frontmatter(text)
    fm: dict[str, Any] = {}
    warnings: list[str] = []

    if has_fm:
        fm_bytes = len(raw_fm.encode("utf-8"))
        if fm_bytes > MAX_FRONTMATTER_BYTES:
            raise OkfParseError(
                f"Frontmatter in {rel_path} ({fm_bytes} bytes) exceeds MAX_FRONTMATTER_BYTES ({MAX_FRONTMATTER_BYTES}).",
                code="FRONTMATTER_TOO_LARGE",
            )
        if raw_fm.strip():
            try:
                parsed = yaml.load(raw_fm, Loader=YAML12SafeLoader)  # noqa: S506
            except OkfParseError:
                raise
            except (yaml.YAMLError, ValueError, RecursionError) as exc:
                raise OkfParseError(
                    f"Invalid YAML frontmatter in {rel_path}: {exc}",
                    code="INVALID_FRONTMATTER",
                ) from exc
            if parsed is not None:
                if not isinstance(parsed, Mapping):
                    raise OkfParseError(
                        f"YAML frontmatter in {rel_path} must be a mapping, got {type(parsed).__name__}.",
                        code="INVALID_FRONTMATTER",
                    )
                fm = normalize_frontmatter(parsed)

    has_type = isinstance(fm.get("type"), str) and bool(fm["type"].strip())
    kind = classify_bundle_file(bundle_root, safe_path, has_type_frontmatter=has_type)

    return OkfDocument(
        concept_id=concept_id,
        path=safe_path,
        rel_path=rel_path,
        frontmatter=fm,
        body=body,
        raw_frontmatter=raw_fm,
        has_frontmatter=has_fm,
        kind=kind,
        warnings=tuple(warnings),
    )


def parse_okf_file(bundle_root: Path, file_path: Path) -> OkfDocument:
    """Validate path containment and byte cap via `stat()` before reading and parsing an OKF file."""
    safe_path = ensure_within_bundle(bundle_root, file_path)
    try:
        file_size = safe_path.stat().st_size
    except OSError as exc:
        raise OkfParseError(
            f"Unable to stat OKF file {file_path!s}: {exc}",
            code="INVALID_FRONTMATTER",
        ) from exc

    if file_size > MAX_FILE_BYTES:
        raise OkfParseError(
            f"File {safe_path.name} ({file_size} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES}).",
            code="FILE_TOO_LARGE",
        )

    raw_bytes = safe_path.read_bytes()
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise OkfParseError(
            f"File {safe_path.name} ({len(raw_bytes)} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES}).",
            code="FILE_TOO_LARGE",
        )
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise OkfParseError(
            f"File {safe_path.name} is not valid UTF-8: {exc}",
            code="INVALID_FRONTMATTER",
        ) from exc

    return parse_okf_text(text, path=safe_path, bundle_root=bundle_root)


def dump_okf_document(frontmatter: Mapping[str, Any], body: str) -> str:
    """Serialize normalized frontmatter and Markdown body into canonical YAML 1.2 OKF text."""
    if not frontmatter:
        return body
    dumped = yaml.dump(
        dict(frontmatter),
        Dumper=_YAML12SafeDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    )
    if not body:
        return f"---\n{dumped}---\n"
    if body.startswith("\n"):
        return f"---\n{dumped}---\n{body}"
    return f"---\n{dumped}---\n\n{body}"
