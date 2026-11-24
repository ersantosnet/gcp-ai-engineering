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
"""Thread- and process-safe cloud resource ledger (`.adk_lab_state.json`)."""

from __future__ import annotations

import fcntl
import json
import os
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_LEDGER_NAME = ".adk_lab_state.json"
_THREAD_LOCK = threading.RLock()


def _utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def resolve_ledger_path(
    ledger_path: Path | None = None,
    *,
    workshop_root: Path | None = None,
) -> Path:
    """Resolve the active ledger JSON path, honoring `ADK_LAB_LEDGER_PATH` first."""
    if ledger_path is not None:
        return Path(ledger_path).expanduser().resolve()
    env_override = os.environ.get("ADK_LAB_LEDGER_PATH", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()
    base = Path(workshop_root).expanduser().resolve() if workshop_root is not None else Path.cwd()
    return (base / DEFAULT_LEDGER_NAME).resolve()


def _empty_state() -> dict[str, Any]:
    return {"version": 1, "updated_at": _utc_now_iso(), "resources": []}


def _read_raw_state(ledger_path: Path) -> dict[str, Any]:
    if not ledger_path.is_file():
        return _empty_state()
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("resources"), list):
            return data
    except (OSError, ValueError):
        return _empty_state()
    return _empty_state()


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
    """Acquire `RLock` + `fcntl.flock(LOCK_EX)` and atomically persist changes."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = ledger_path.with_name(f"{ledger_path.name}.lock")
    with _THREAD_LOCK, lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            state = _read_raw_state(ledger_path)
            before_serialized = json.dumps(state, sort_keys=True)
            yield state
            after_serialized = json.dumps(state, sort_keys=True)
            if after_serialized != before_serialized or not ledger_path.exists():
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
    workshop: str = "",
    status: str = "ACTIVE",
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Upsert a tracked cloud resource keyed by `(kind, resource_id)` under `owner_tag`."""
    if not kind.strip():
        raise ValueError("`kind` must be a non-empty string.")
    if not resource_id.strip():
        raise ValueError("`resource_id` must be a non-empty string.")
    if not owner_tag.strip():
        raise ValueError("`owner_tag` must be a non-empty string.")

    path = resolve_ledger_path(ledger_path)
    now = _utc_now_iso()
    clean_meta = dict(metadata or {})

    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = state.setdefault("resources", [])
        for existing in resources:
            if existing.get("kind") == kind and existing.get("resource_id") == resource_id:
                existing["owner_tag"] = owner_tag
                if workshop:
                    existing["workshop"] = workshop
                existing["status"] = status
                existing["updated_at"] = now
                merged_meta = dict(existing.get("metadata") or {})
                merged_meta.update(clean_meta)
                existing["metadata"] = merged_meta
                return dict(existing)

        entry = {
            "kind": kind,
            "resource_id": resource_id,
            "owner_tag": owner_tag,
            "workshop": workshop,
            "status": status,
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
    """Update lifecycle status (`DELETED`, `RESTORED`, `FAILED`) for a tracked resource."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return False
    now = _utc_now_iso()
    with _locked_ledger(path) as state:
        for entry in state.get("resources", []):
            if entry.get("kind") == kind and entry.get("resource_id") == resource_id:
                if (
                    expected_owner_tag is not None
                    and entry.get("owner_tag") != expected_owner_tag
                ):
                    return False
                entry["status"] = status
                entry["updated_at"] = now
                if error:
                    meta = dict(entry.get("metadata") or {})
                    meta["last_error"] = error
                    entry["metadata"] = meta
                return True
    return False


def list_resources(
    owner_tag: str | None = None,
    *,
    workshop: str | None = None,
    kind: str | None = None,
    active_only: bool = True,
    ledger_path: Path | None = None,
) -> list[dict[str, Any]]:
    """List tracked cloud resources filtered by `owner_tag`, `workshop`, `kind`, and status."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return []
    with _locked_ledger(path) as state:
        results: list[dict[str, Any]] = []
        for entry in state.get("resources", []):
            if owner_tag is not None and entry.get("owner_tag") != owner_tag:
                continue
            if workshop is not None and entry.get("workshop") != workshop:
                continue
            if kind is not None and entry.get("kind") != kind:
                continue
            if active_only and str(entry.get("status", "")).upper() != "ACTIVE":
                continue
            results.append(dict(entry))
        return results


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
    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = state.get("resources", [])
        kept = [
            r
            for r in resources
            if not (r.get("kind") == kind and r.get("resource_id") == resource_id)
        ]
        if len(kept) == len(resources):
            return False
        state["resources"] = kept
        return True


def clear_ledger(
    *,
    owner_tag: str | None = None,
    workshop: str | None = None,
    ledger_path: Path | None = None,
) -> int:
    """Clear all entries (or those matching `owner_tag` / `workshop`) and return count removed."""
    path = resolve_ledger_path(ledger_path)
    if not path.is_file():
        return 0
    with _locked_ledger(path) as state:
        resources: list[dict[str, Any]] = state.get("resources", [])
        if owner_tag is None and workshop is None:
            removed = len(resources)
            state["resources"] = []
            return removed
        kept: list[dict[str, Any]] = []
        for item in resources:
            matches_owner = owner_tag is None or item.get("owner_tag") == owner_tag
            matches_workshop = workshop is None or item.get("workshop") == workshop
            if matches_owner and matches_workshop:
                continue
            kept.append(item)
        removed = len(resources) - len(kept)
        state["resources"] = kept
        return removed
