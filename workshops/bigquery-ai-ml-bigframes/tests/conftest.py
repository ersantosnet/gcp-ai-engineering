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
"""Shared offline pytest fixtures for BigQuery AI, ML & BigFrames."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

_TESTS_DIR: Path = Path(__file__).resolve().parent
WORKSHOP_ROOT: Path = _TESTS_DIR.parent
REPO_ROOT: Path = WORKSHOP_ROOT.parent.parent

for _p in (str(_TESTS_DIR), str(WORKSHOP_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _bq_ai_test_helpers import (  # noqa: E402, F401
    DlpOrderSpy,
    ModelArmorOrderSpy,
    OfflineCredentials,
    RecordingBqClient,
    RecordingBqJob,
)


@pytest.fixture(autouse=True)
def _isolate_offline_environment(
    request: pytest.FixtureRequest,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Isolate ledger state and keep offline tests independent of ambient GCP ADC."""
    if "live" in request.keywords:
        return

    monkeypatch.setenv("BQ_AI_LAB_LEDGER_PATH", str(tmp_path / ".bq_ai_lab_state.json"))

    import google.auth

    monkeypatch.setattr(
        google.auth,
        "default",
        lambda scopes=None, **_kwargs: (OfflineCredentials(), "acme-analytics-prod"),
    )


@pytest.fixture()
def sample_cfg() -> Any:
    """Return a valid immutable BqAiConfig bound to a synthetic test project."""
    from bq_ai_lab.config import BqAiConfig

    return BqAiConfig(project_id="acme-analytics-prod")


@pytest.fixture()
def isolated_ledger(tmp_path: Path) -> Path:
    """Return an isolated temporary ledger JSON path."""
    return tmp_path / "isolated_ledger.json"
