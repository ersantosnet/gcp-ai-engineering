# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Shared pytest fixtures for fast isolated `adk_lab` unit tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from adk_lab._offline_state import activate_offline_mode


@pytest.fixture(scope="session")
def _session_ledger_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("adk_lab_ledgers")


@pytest.fixture(autouse=True)
def isolated_env(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    _session_ledger_dir: Path,
) -> Iterator[Path]:
    """Ensure every test starts in clean live-default mode with an isolated temp ledger."""
    activate_offline_mode(False)
    monkeypatch.delenv("ADK_OFFLINE", raising=False)
    if "tmp_path" in request.fixturenames:
        base_dir = request.getfixturevalue("tmp_path")
        ledger_file = base_dir / ".adk_lab_state.json"
    else:
        safe_name = "".join(
            ch if ch.isalnum() or ch in {"_", "-"} else "_"
            for ch in request.node.name
        )[:80]
        ledger_file = _session_ledger_dir / f"{safe_name}.adk_lab_state.json"
    monkeypatch.setenv("ADK_LAB_LEDGER_PATH", str(ledger_file))
    yield ledger_file
    activate_offline_mode(False)
