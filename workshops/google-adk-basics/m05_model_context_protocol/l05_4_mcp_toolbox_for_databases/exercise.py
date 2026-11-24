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
"""Lesson l05_4 Exercise — Validating MCP Toolbox for Databases `tools.yaml`."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def validate_toolbox_manifest(manifest_path: Path) -> dict[str, Any]:
    """TODO 1: Parse and validate a `tools.yaml` manifest for MCP Toolbox for Databases.

    Requirements:
      - Parse YAML via `yaml.safe_load`.
      - Assert `sources`, `tools`, and `toolsets` are non-empty mappings.
      - Verify every tool's SQL `statement` uses `@` parameterized inputs (no `{...}` interpolation)
        and contains zero mutating DDL/DML statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`).
      - Return `{"sources": [...], "tools": [...], "toolsets": [...]}`.
    """
    raise NotImplementedError("TODO 1: Implement validate_toolbox_manifest(manifest_path).")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    validate_toolbox_manifest(Path(__file__).resolve().parent / "tools.yaml")


if __name__ == "__main__":
    run_checks()
