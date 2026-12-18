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
"""Lesson 01.3 reference solution: YAML 1.2 scalar preservation, RFC 3339, and parser defenses."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import (  # noqa: E402
    MAX_FRONTMATTER_BYTES,
    OkfParseError,
    normalize_frontmatter,
    parse_okf_text,
    parse_rfc3339,
)


def audit_yaml12_scalar_preservation(raw_tokens: Sequence[str]) -> dict[str, Any]:
    """Parse unquoted tokens as YAML 1.2 tags and verify none coerce to Python `bool`."""
    tag_lines = "\n".join(f"  - {token}" for token in raw_tokens)
    raw_doc = f"---\ntype: Metric\ntags:\n{tag_lines}\n---\n# Scalar Audit\n"
    with tempfile.TemporaryDirectory(prefix="okf_l01_3_tags_") as tmp:
        root = Path(tmp)
        doc = parse_okf_text(raw_doc, path=root / "scalar.md", bundle_root=root)
    parsed = list(doc.frontmatter.get("tags", []))
    return {
        "parsed": parsed,
        "all_strings": all(type(item) is str for item in parsed),
        "types": [type(item).__name__ for item in parsed],
    }


def validate_timestamp_batch(samples: Sequence[str]) -> dict[str, list[str]]:
    """Partition RFC 3339 timestamp strings into `valid` and `invalid` lists."""
    valid: list[str] = []
    invalid: list[str] = []
    for sample in samples:
        try:
            dt = parse_rfc3339(sample)
            valid.append(dt.isoformat())
        except OkfParseError:
            invalid.append(sample)
    return {"valid": valid, "invalid": invalid}


def probe_parser_defenses(bundle_root: Path) -> dict[str, str]:
    """Run adversarial frontmatter payloads against `parse_okf_text` and record caught error codes."""
    target = bundle_root / "adversarial.md"
    cases: dict[str, str] = {
        "duplicate_key": "---\ntype: Metric\nstatus: deprecated\nstatus: stable\n---\n# Dup\n",
        "alias_bomb": "---\ntype: Metric\nbase: &b [a, a]\nexp: [*b, *b]\n---\n# Alias\n",
        "custom_tag": "---\ntype: Metric\nbad: !forbidden value\n---\n# Tag\n",
        "oversized_frontmatter": (
            f"---\ntype: Metric\npad: {'a' * (MAX_FRONTMATTER_BYTES + 64)}\n---\n# Big\n"
        ),
    }
    codes: dict[str, str] = {}
    for name, text in cases.items():
        try:
            parse_okf_text(text, path=target, bundle_root=bundle_root)
            codes[name] = "UNEXPECTED_ALLOW"
        except OkfParseError as exc:
            codes[name] = exc.code
    return codes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.3 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    scalar_res = audit_yaml12_scalar_preservation(("yes", "no", "on", "off", "y", "n", "NO"))
    assert scalar_res["all_strings"] is True, scalar_res
    assert scalar_res["parsed"] == ["yes", "no", "on", "off", "y", "n", "NO"], scalar_res

    ts_res = validate_timestamp_batch(
        ("2027-12-31", "2026-10-15T12:00:00Z", "2026-10-15T12:00:00", "2026-02-30")
    )
    assert len(ts_res["valid"]) == 2 and len(ts_res["invalid"]) == 2, ts_res

    norm = normalize_frontmatter({"type": "Metric", "tags": "retail, finance", "notes": ""})
    assert norm == {"type": "Metric", "tags": ["retail, finance"]}, norm

    with tempfile.TemporaryDirectory(prefix="okf_l01_3_sol_") as tmp:
        defenses = probe_parser_defenses(Path(tmp))
    assert defenses == {
        "duplicate_key": "DUPLICATE_KEY",
        "alias_bomb": "YAML_ALIAS_FORBIDDEN",
        "custom_tag": "YAML_TAG_FORBIDDEN",
        "oversized_frontmatter": "FRONTMATTER_TOO_LARGE",
    }, defenses

    print(
        f"[01.3][solution] PASS | yaml12_strings={len(scalar_res['parsed'])} "
        f"valid_ts={len(ts_res['valid'])} blocked_probes={defenses}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
