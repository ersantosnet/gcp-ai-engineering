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
"""Stdlib-only process offline-mode gate shared across `adk_lab` without heavy imports."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

_OFFLINE_ACTIVE: bool = False
_TRUTHY: frozenset[str] = frozenset({"1", "true", "yes"})


class OfflineModeRequiredError(RuntimeError):
    """Raised when an offline-only helper or fake is used without `--offline` / `ADK_OFFLINE=1`."""


def activate_offline_mode(enabled: bool = True) -> None:
    """Explicitly enable or disable offline execution mode for the current process."""
    global _OFFLINE_ACTIVE
    _OFFLINE_ACTIVE = bool(enabled)
    if enabled:
        os.environ["ADK_OFFLINE"] = "1"
    else:
        os.environ.pop("ADK_OFFLINE", None)


def is_offline_mode() -> bool:
    """Return True ONLY when offline mode was explicitly activated via flag or `ADK_OFFLINE=1`."""
    if _OFFLINE_ACTIVE:
        return True
    return os.environ.get("ADK_OFFLINE", "").strip().lower() in _TRUTHY


@contextmanager
def offline_mode_context(enabled: bool = True) -> Iterator[None]:
    """Temporarily set offline mode and cleanly restore prior state on exit."""
    global _OFFLINE_ACTIVE
    prev_flag = _OFFLINE_ACTIVE
    prev_env = os.environ.get("ADK_OFFLINE")
    activate_offline_mode(enabled)
    try:
        yield
    finally:
        _OFFLINE_ACTIVE = prev_flag
        if prev_env is None:
            os.environ.pop("ADK_OFFLINE", None)
        else:
            os.environ["ADK_OFFLINE"] = prev_env
