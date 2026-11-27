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

import itertools
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from adk_lab._offline_state import activate_offline_mode

_TMP_DIR_COUNTER = itertools.count(1)


@pytest.fixture(scope="session")
def _fast_tmp_root() -> Iterator[Path]:
    """Session-isolated temp root avoiding `_pytest.tmpdir` cross-session directory sweeps."""
    with tempfile.TemporaryDirectory(prefix="adk_shared_tests_") as tmp_dir:
        yield Path(tmp_dir)


@pytest.fixture(scope="session")
def _session_ledger_dir(_fast_tmp_root: Path) -> Path:
    ledger_dir = _fast_tmp_root / "adk_lab_ledgers"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    return ledger_dir


@pytest.fixture
def tmp_path(request: pytest.FixtureRequest, _fast_tmp_root: Path) -> Path:
    """Fast per-test `tmp_path` override isolated from `/tmp/pytest-of-<user>/`."""
    safe_name = "".join(
        ch if ch.isalnum() or ch in {"_", "-"} else "_"
        for ch in request.node.name
    )[:60]
    path = _fast_tmp_root / f"t_{next(_TMP_DIR_COUNTER)}_{safe_name}"
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture(autouse=True)
def isolated_env(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    _session_ledger_dir: Path,
) -> Iterator[Path]:
    """Ensure every test starts in clean live-default mode with an isolated temp ledger."""
    activate_offline_mode(False)
    monkeypatch.delenv("ADK_OFFLINE", raising=False)
    monkeypatch.setenv("GOOGLE_API_USE_CLIENT_CERTIFICATE", "false")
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
