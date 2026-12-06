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
"""Shared offline pytest fixtures and fast `/dev/shm` temp storage for Lakehouse tests."""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

# Prevent bytecode cache leaks under the workshop tree during test runs.
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
os.environ.setdefault("GOOGLE_API_USE_CLIENT_CERTIFICATE", "false")
sys.dont_write_bytecode = True

# Cache Matplotlib font metadata in /dev/shm so read-only sandboxes avoid cold rebuilds.
if "MPLCONFIGDIR" not in os.environ:
    _mpl_cache = Path("/dev/shm/lakehouse_mpl_cache")
    try:
        _mpl_cache.mkdir(parents=True, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = str(_mpl_cache)
    except OSError:
        pass

_TESTS_DIR: Path = Path(__file__).resolve().parent
WORKSHOP_ROOT: Path = _TESTS_DIR.parent

for _entry in (str(_TESTS_DIR), str(WORKSHOP_ROOT)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from _lakehouse_test_helpers import OfflineCredentials  # noqa: E402

_SAFE_NAME_RE: re.Pattern[str] = re.compile(r"[^A-Za-z0-9_.-]+")


@pytest.fixture(scope="session")
def _fast_tmp_root(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """Use `/dev/shm` tmpfs when writable so `os.fsync()` ledger tests avoid disk stalls."""
    shm_dir = Path("/dev/shm")
    if shm_dir.is_dir() and os.access(shm_dir, os.W_OK | os.X_OK):
        root: Path | None = None
        try:
            root = Path(tempfile.mkdtemp(prefix="lakehouse_pytest_", dir=str(shm_dir)))
        except OSError:
            root = None
        if root is not None:
            try:
                yield root
            finally:
                shutil.rmtree(root, ignore_errors=True)
            return
    yield tmp_path_factory.mktemp("lakehouse_pytest")


@pytest.fixture()
def tmp_path(request: pytest.FixtureRequest, _fast_tmp_root: Path) -> Path:
    """Provide an isolated per-test temporary directory rooted on fast session storage."""
    slug = _SAFE_NAME_RE.sub("_", request.node.name)[:48].strip("_") or "case"
    return Path(tempfile.mkdtemp(prefix=f"{slug}_", dir=str(_fast_tmp_root)))


@pytest.fixture(autouse=True)
def _isolate_offline_environment(
    request: pytest.FixtureRequest,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Isolate ledger state, disable broken mTLS, and block ambient ADC in offline tests."""
    if "live" in request.keywords:
        return

    monkeypatch.setenv("GOOGLE_API_USE_CLIENT_CERTIFICATE", "false")
    monkeypatch.setenv("LAKEHOUSE_LAB_LEDGER_PATH", str(tmp_path / ".lakehouse_lab_state.json"))

    import google.auth

    monkeypatch.setattr(
        google.auth,
        "default",
        lambda scopes=None, **_kwargs: (OfflineCredentials(), "acme-lakehouse-prod"),
    )


@pytest.fixture()
def sample_cfg() -> Any:
    """Return a valid immutable `LakehouseConfig` targeting a synthetic project."""
    from lakehouse_lab.config import LakehouseConfig

    return LakehouseConfig(project_id="acme-lakehouse-prod")


@pytest.fixture()
def isolated_ledger(tmp_path: Path) -> Path:
    """Return an isolated per-test ledger JSON path."""
    return tmp_path / "isolated_ledger.json"
