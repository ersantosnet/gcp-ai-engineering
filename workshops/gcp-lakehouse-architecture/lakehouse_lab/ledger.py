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
"""Process- and thread-safe cloud resource ledger (`.lakehouse_lab_state.json`)."""

from __future__ import annotations

import fcntl
import json
import os
import tempfile
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from lakehouse_lab.config import WORKSHOP_ROOT

DEFAULT_LEDGER_PATH: Path = WORKSHOP_ROOT / ".lakehouse_lab_state.json"
_THREAD_LOCK = threading.RLock()


def _utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def resolve_ledger_path(ledger_path: Path | None = None) -> Path:
    """Resolve active ledger JSON path, honoring `LAKEHOUSE_LAB_LEDGER_PATH`."""
    if ledger_path is not None:
        return Path(ledger_path).expanduser().resolve()
    env_override = os.environ.get("LAKEHOUSE_LAB_LEDGER_PATH", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()
    return DEFAULT_LEDGER_PATH


def _read_raw_state(ledger_path: Path) -> dict[str, Any]:
    if not ledger_path.is_file():
        return {"version": 1, "updated_at": _utc_now_iso(), "resources": []}
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("resources"), list):
            valid_entries = [item for item in data["resources"] if isinstance(item, dict)]
            return {
                "version": data.get("version", 1),
                "updated_at": data.get("updated_at", _utc_now_iso()),
                "resources": valid_entries,
            }
    except (OSError, ValueError):
        return {"version": 1, "updated_at": _utc_now_iso(), "resources": []}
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
    """Acquire thread + `fcntl.flock` exclusive lock and atomically persist changes."""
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
    owner_tag: str = "workshop",
    metadata: Mapping[str, Any] | None = None,
    *,
    status: str = "ACTIVE",
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Upsert a tracked cloud resource entry inside the locked JSON ledger."""
    clean_kind = kind.strip()
    clean_id = resource_id.strip()
    if not clean_kind:
        raise ValueError("`kind` must be a non-empty string.")
    if not clean_id:
        raise ValueError("`resource_id` must be a non-empty string.")

    path = resolve_ledger_path(ledger_path)
    now = _utc_now_iso()
    clean_owner = owner_tag.strip() or "workshop"
    clean_status = status.strip().upper() or "ACTIVE"
    clean_meta = dict(metadata or {})

    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = state.setdefault("resources", [])
        for existing in resources:
            if existing.get("kind") == clean_kind and existing.get("resource_id") == clean_id:
                existing["owner_tag"] = clean_owner
                existing["status"] = clean_status
                existing["updated_at"] = now
                merged_meta = dict(existing.get("metadata") or {})
                merged_meta.update(clean_meta)
                existing["metadata"] = merged_meta
                return dict(existing)

        entry = {
            "kind": clean_kind,
            "resource_id": clean_id,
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
    """Update the lifecycle status (`DELETED`, `TERMINATED`, `FAILED`) of a ledger item."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return False
    now = _utc_now_iso()
    clean_kind = kind.strip()
    clean_id = resource_id.strip()
    clean_status = status.strip().upper()
    with _locked_ledger(path) as state:
        for entry in state.get("resources", []):
            if not isinstance(entry, dict):
                continue
            if entry.get("kind") == clean_kind and entry.get("resource_id") == clean_id:
                if (
                    expected_owner_tag is not None
                    and entry.get("owner_tag") != expected_owner_tag
                ):
                    return False
                entry["status"] = clean_status
                entry["updated_at"] = now
                if error:
                    meta = dict(entry.get("metadata") or {})
                    meta["last_error"] = error
                    entry["metadata"] = meta
                return True
    return False


def list_resources(
    *,
    owner_tag: str | None = None,
    status: str | None = None,
    kind: str | None = None,
    ledger_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return tracked resources filtered by optional `owner_tag`, `status`, and `kind`."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return []
    target_status = status.strip().upper() if status is not None else None
    with _locked_ledger(path) as state:
        results: list[dict[str, Any]] = []
        for entry in state.get("resources", []):
            if owner_tag is not None and entry.get("owner_tag") != owner_tag:
                continue
            if kind is not None and entry.get("kind") != kind:
                continue
            if target_status is not None and str(entry.get("status", "")).upper() != target_status:
                continue
            results.append(dict(entry))
        return results


def active_resources(
    *,
    owner_tag: str | None = None,
    kind: str | None = None,
    ledger_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Return all currently `ACTIVE` tracked resources (optionally filtered by owner/kind)."""
    return list_resources(
        owner_tag=owner_tag,
        status="ACTIVE",
        kind=kind,
        ledger_path=ledger_path,
    )


def remove_resource(
    kind: str,
    resource_id: str,
    *,
    ledger_path: Path | None = None,
) -> bool:
    """Remove a specific `(kind, resource_id)` entry from the ledger."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return False
    clean_kind = kind.strip()
    clean_id = resource_id.strip()
    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = [
            r for r in state.get("resources", []) if isinstance(r, dict)
        ]
        kept = [
            r
            for r in resources
            if not (r.get("kind") == clean_kind and r.get("resource_id") == clean_id)
        ]
        if len(kept) == len(resources):
            return False
        state["resources"] = kept
        return True


def clear_ledger(
    *,
    owner_tag: str | None = None,
    ledger_path: Path | None = None,
) -> None:
    """Clear all entries (or all entries for `owner_tag`) from the ledger."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return
    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = state.get("resources", [])
        if owner_tag is None:
            state["resources"] = []
        else:
            state["resources"] = [r for r in resources if r.get("owner_tag") != owner_tag]


__all__ = [
    "DEFAULT_LEDGER_PATH",
    "active_resources",
    "clear_ledger",
    "list_resources",
    "mark_resource_status",
    "record_resource",
    "remove_resource",
    "resolve_ledger_path",
]
