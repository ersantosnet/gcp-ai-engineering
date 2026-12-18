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
"""Lesson 01.3 learner exercise: YAML 1.2 scalar preservation, RFC 3339, and parser defenses."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any


def audit_yaml12_scalar_preservation(raw_tokens: Sequence[str]) -> dict[str, Any]:
    """Parse unquoted tokens as YAML 1.2 tags and verify none coerce to Python `bool`.

    Return `{"parsed": list[Any], "all_strings": bool, "types": list[str]}`.
    """
    raise NotImplementedError("TODO: Parse `tags` via `okf_lab.parser.parse_okf_text` and inspect types.")


def validate_timestamp_batch(samples: Sequence[str]) -> dict[str, list[str]]:
    """Partition RFC 3339 timestamp strings into `valid` (ISO UTC output) and `invalid` inputs.

    Return `{"valid": [...], "invalid": [...]}` using `okf_lab.parser.parse_rfc3339`.
    """
    raise NotImplementedError("TODO: Validate every sample with `parse_rfc3339` and catch `OkfParseError`.")


def probe_parser_defenses(bundle_root: Path) -> dict[str, str]:
    """Run adversarial frontmatter payloads against `parse_okf_text` and record caught error codes.

    Must test at least `duplicate_key`, `alias_bomb`, `custom_tag`, and `oversized_frontmatter`,
    returning `{probe_name: exc.code}`.
    """
    raise NotImplementedError("TODO: Trigger each defense and return its `OkfParseError.code`.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 01.3 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
