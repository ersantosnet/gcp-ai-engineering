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
"""Process- and thread-safe cloud resource ledger (`.kc_ai_lab_state.json`)."""

from __future__ import annotations

import fcntl
import json
import os
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from kc_ai_lab.config import WORKSHOP_ROOT

DEFAULT_LEDGER_PATH: Path = WORKSHOP_ROOT / ".kc_ai_lab_state.json"
_THREAD_LOCK = threading.RLock()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")  # noqa: UP017


def resolve_ledger_path(ledger_path: Path | None = None) -> Path:
    """Resolve active ledger JSON path, honoring `KC_AI_LAB_LEDGER_PATH`."""
    if ledger_path is not None:
        return Path(ledger_path).expanduser().resolve()
    env_override = os.environ.get("KC_AI_LAB_LEDGER_PATH", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()
    return DEFAULT_LEDGER_PATH


def _read_raw_state(ledger_path: Path) -> dict[str, Any]:
    if not ledger_path.is_file():
        return {"version": 1, "updated_at": _utc_now_iso(), "resources": []}
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("resources"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"version": 1, "updated_at": _utc_now_iso(), "resources": []}


def _atomic_write_json(target_path: Path, payload: dict[str, Any]) -> None:
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


@contextmanager
def _locked_ledger(ledger_path: Path) -> Iterator[dict[str, Any]]:
    """Acquire thread + `fcntl.flock` exclusive lock and atomically persist modifications."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = ledger_path.with_name(f"{ledger_path.name}.lock")
    with _THREAD_LOCK, lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            state = _read_raw_state(ledger_path)
            before = json.dumps(state, sort_keys=True)
            yield state
            after = json.dumps(state, sort_keys=True)
            if after != before or not ledger_path.exists():
                state["updated_at"] = _utc_now_iso()
                _atomic_write_json(ledger_path, state)
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def record_resource(
    kind: str,
    resource_id: str,
    owner_tag: str = "default",
    metadata: dict[str, Any] | None = None,
    *,
    status: str = "ACTIVE",
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Upsert a tracked cloud resource entry inside the locked JSON ledger."""
    if not kind.strip():
        raise ValueError("`kind` must be a non-empty string.")
    if not resource_id.strip():
        raise ValueError("`resource_id` must be a non-empty string.")

    path = resolve_ledger_path(ledger_path)
    now = _utc_now_iso()
    clean_owner = owner_tag.strip() or "default"
    clean_status = status.strip().upper() or "ACTIVE"
    clean_meta = dict(metadata or {})

    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = state.setdefault("resources", [])
        for existing in resources:
            if existing.get("kind") == kind and existing.get("resource_id") == resource_id:
                existing["owner_tag"] = clean_owner
                existing["status"] = clean_status
                existing["updated_at"] = now
                merged = dict(existing.get("metadata") or {})
                merged.update(clean_meta)
                existing["metadata"] = merged
                return dict(existing)

        entry = {
            "kind": kind,
            "resource_id": resource_id,
            "owner_tag": clean_owner,
            "status": clean_status,
            "created_at": now,
            "updated_at": now,
            "metadata": clean_meta,
        }
        resources.append(entry)
        return dict(entry)


def mark_resource_status(
    kind: str,
    resource_id: str,
    status: str,
    *,
    expected_owner_tag: str | None = None,
    error: str | None = None,
    ledger_path: Path | None = None,
) -> bool:
    """Update lifecycle status (`DELETED`, `FAILED`, `SKIPPED`) for a ledger record."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return False
    now = _utc_now_iso()
    clean_status = status.strip().upper()

    with _locked_ledger(path) as state:
        for existing in state.get("resources", []):
            if existing.get("kind") != kind or existing.get("resource_id") != resource_id:
                continue
            if expected_owner_tag is not None and existing.get("owner_tag") != expected_owner_tag:
                return False
            existing["status"] = clean_status
            existing["updated_at"] = now
            if error:
                existing["last_error"] = error
            return True
    return False


def list_resources(
    *,
    owner_tag: str | None = None,
    status: str | None = None,
    kind: str | None = None,
    ledger_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return filtered snapshots of tracked cloud resources."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return []
    with _THREAD_LOCK:
        state = _read_raw_state(path)
    results: list[dict[str, Any]] = []
    for item in state.get("resources", []):
        if owner_tag is not None and item.get("owner_tag") != owner_tag:
            continue
        if status is not None and item.get("status") != status.upper():
            continue
        if kind is not None and item.get("kind") != kind:
            continue
        results.append(dict(item))
    return results


def active_resources(
    *,
    owner_tag: str | None = None,
    kind: str | None = None,
    ledger_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return all currently `ACTIVE` resources, optionally scoped by owner or kind."""
    return list_resources(
        owner_tag=owner_tag,
        status="ACTIVE",
        kind=kind,
        ledger_path=ledger_path,
    )
