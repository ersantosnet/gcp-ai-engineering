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
"""Lesson 01.3 demo: Hardened YAML 1.2 Core Schema frontmatter, caps, and RFC 3339 rules."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import yaml

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import (  # noqa: E402
    MAX_FILE_BYTES,
    MAX_FRONTMATTER_BYTES,
    OkfParseError,
    YAML12SafeLoader,
    normalize_frontmatter,
    parse_okf_text,
    parse_rfc3339,
)


def compare_yaml11_vs_yaml12() -> dict[str, object]:
    """Contrast PyYAML 1.1 `safe_load` coercions with `YAML12SafeLoader` preservation."""
    sample = "tags: [yes, no, on, off, y, n, NO]\nactive: true\narchived: FALSE\n"
    y11 = yaml.safe_load(sample)
    y12 = yaml.load(sample, Loader=YAML12SafeLoader)  # noqa: S506
    return {
        "yaml11_tags": y11["tags"],
        "yaml12_tags": y12["tags"],
        "yaml12_booleans": (y12["active"], y12["archived"]),
    }


def run_rfc3339_checks() -> list[tuple[str, str]]:
    """Evaluate valid and invalid RFC 3339 timestamp samples."""
    samples = (
        "2027-12-31",
        "2026-10-15T12:00:00Z",
        "2026-10-15T07:00:00-05:00",
        "2026-10-15T12:00:00",
        "2026-02-30",
        "10/15/2026",
    )
    results: list[tuple[str, str]] = []
    for raw in samples:
        try:
            dt = parse_rfc3339(raw)
            results.append((raw, f"VALID -> {dt.isoformat()}"))
        except OkfParseError as exc:
            results.append((raw, f"REJECTED ({exc.code})"))
    return results


def run_adversarial_parser_probes() -> dict[str, str]:
    """Verify all 6 hardened YAML 1.2 defenses fail closed with expected `OkfParseError.code`."""
    outcomes: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="okf_l01_3_") as tmp:
        root = Path(tmp) / "bundle"
        root.mkdir()
        target = root / "probe.md"

        nested = "a:\n" + "".join("  " * i + f"k{i}:\n" for i in range(1, 20)) + "  " * 20 + "v: 1\n"
        oversized_fm = "type: Metric\ndescription: " + ("x" * (MAX_FRONTMATTER_BYTES + 128)) + "\n"
        giant_int = "type: Metric\nbig_id: " + ("9" * 4500) + "\n"

        payloads: list[tuple[str, str]] = [
            ("duplicate_key", "---\ntype: Metric\nstatus: deprecated\nstatus: stable\n---\n# Body\n"),
            ("alias_bomb", "---\ntype: Metric\na: &a [x, x]\nb: [*a, *a]\n---\n# Body\n"),
            ("custom_tag", "---\ntype: Metric\nevil: !custom_exec payload\n---\n# Body\n"),
            ("oversized_frontmatter", f"---\n{oversized_fm}---\n# Body\n"),
            ("excessive_depth", f"---\ntype: Metric\n{nested}---\n# Body\n"),
            ("giant_integer", f"---\n{giant_int}---\n# Body\n"),
        ]
        for label, text in payloads:
            try:
                parse_okf_text(text, path=target, bundle_root=root)
                outcomes[label] = "UNEXPECTED_ALLOW"
            except OkfParseError as exc:
                outcomes[label] = f"BLOCKED ({exc.code})"
    return outcomes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.3: YAML 1.2 Frontmatter & RFC 3339 Rules.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print(
        f"[01.3] YAML 1.2 Frontmatter & RFC 3339 Rules "
        f"(MAX_FILE_BYTES={MAX_FILE_BYTES:,}, MAX_FRONTMATTER_BYTES={MAX_FRONTMATTER_BYTES:,})"
    )
    if args.print_plan and not args.dry_run:
        print("  1. Compare PyYAML 1.1 bool coercion against YAML 1.2 Core Schema preservation.")
        print("  2. Test RFC 3339 date-only, UTC offset, and rejected naive/invalid timestamps.")
        print("  3. Verify absent-key stripping, comma-safe scalar list wrapping, and x- extension preservation.")
        print("  4. Run 6 adversarial Break-It frontmatter probes.")
        return 0

    cmp_yaml = compare_yaml11_vs_yaml12()
    print("\n--- YAML 1.1 vs. YAML 1.2 Core Schema ---")
    print(f"  YAML 1.1 safe_load : {cmp_yaml['yaml11_tags']}")
    print(f"  YAML 1.2 SafeLoader: {cmp_yaml['yaml12_tags']} | bools={cmp_yaml['yaml12_booleans']}")

    norm = normalize_frontmatter(
        {
            "type": "Policy",
            "tags": "retail, finance",
            "description": "",
            "sources": [],
            "x-acme-owner": "finops",
        }
    )
    print("\n--- Normalization & Extensions ---")
    print(f"  normalized={norm}")

    print("\n--- Strict RFC 3339 Timestamps ---")
    for sample, status in run_rfc3339_checks():
        print(f"  {sample:25s} -> {status}")

    print("\n--- Adversarial Parser Break-It Probes ---")
    for name, verdict in run_adversarial_parser_probes().items():
        print(f"  {name:24s}: {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
