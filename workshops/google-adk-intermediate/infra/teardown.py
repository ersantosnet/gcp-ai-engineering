#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0
"""Ledger-backed cloud resource teardown CLI for workshops/google-adk-intermediate/."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

WORKSHOP_SLUG = "google-adk-intermediate"
INFRA_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = INFRA_DIR.parent
SHARED_DIR = WORKSHOP_DIR.parent / "google-adk-shared"
DEFAULT_LEDGER_PATH = WORKSHOP_DIR / ".adk_lab_state.json"


def _resolve_ledger_path(explicit: str) -> Path:
    if explicit.strip():
        return Path(explicit).expanduser().resolve()
    env_override = os.environ.get("ADK_LAB_LEDGER_PATH", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()
    return DEFAULT_LEDGER_PATH


def _import_adk_lab() -> tuple[Any | None, Any | None]:
    try:
        from adk_lab import ledger, teardown  # type: ignore[import-not-found]

        return ledger, teardown
    except ImportError:
        if SHARED_DIR.is_dir() and str(SHARED_DIR) not in sys.path:
            sys.path.append(str(SHARED_DIR))
        try:
            from adk_lab import ledger, teardown  # type: ignore[import-not-found]

            return ledger, teardown
        except ImportError:
            return None, None


def _stdlib_dry_run_summary(ledger_path: Path, owner: str | None, workshop: str | None) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    if ledger_path.is_file():
        raw = json.loads(ledger_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            rows = raw.get("resources", raw.get("entries", []))
        elif isinstance(raw, list):
            rows = raw
        else:
            rows = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            status = str(row.get("status", "ACTIVE")).upper()
            if status not in {"ACTIVE", "FAILED"}:
                continue
            if owner and str(row.get("owner_tag", "")) != owner:
                continue
            if workshop and str(row.get("workshop", "")) != workshop:
                continue
            entries.append(row)
    return {
        "workshop": workshop or WORKSHOP_SLUG,
        "owner_tag": owner or "*",
        "ledger_path": str(ledger_path),
        "dry_run": True,
        "active_entries": len(entries),
        "planned_teardown": entries,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Tear down ledger-tracked resources for {WORKSHOP_SLUG}.")
    parser.add_argument("--owner", default=None, help="Optional owner_tag to scope teardown to one lesson.")
    parser.add_argument("--workshop", default=None, help="Optional workshop slug filter for shared ledgers.")
    parser.add_argument("--ledger", default="", help="Optional path override for .adk_lab_state.json.")
    parser.add_argument("--dry-run", action="store_true", help="Preview active ledger entries without cloud calls.")
    args = parser.parse_args(argv)

    ledger_path = _resolve_ledger_path(args.ledger)
    owner = (args.owner or "").strip() or None
    workshop = (args.workshop or "").strip() or None
    _ledger_mod, teardown_mod = _import_adk_lab()

    if teardown_mod is not None:
        if owner and workshop:
            if hasattr(teardown_mod, "teardown_owner"):
                try:
                    summary = teardown_mod.teardown_owner(
                        owner,
                        workshop=workshop,
                        ledger_path=ledger_path,
                        dry_run=args.dry_run,
                    )
                except TypeError:
                    if hasattr(teardown_mod, "_execute_teardown"):
                        summary = teardown_mod._execute_teardown(
                            owner_tag=owner,
                            workshop=workshop,
                            config=None,
                            ledger_path=ledger_path,
                            dry_run=args.dry_run,
                        )
                    else:
                        raise
            elif hasattr(teardown_mod, "_execute_teardown"):
                summary = teardown_mod._execute_teardown(
                    owner_tag=owner,
                    workshop=workshop,
                    config=None,
                    ledger_path=ledger_path,
                    dry_run=args.dry_run,
                )
            else:
                summary = _stdlib_dry_run_summary(ledger_path, owner, workshop)
        elif owner and hasattr(teardown_mod, "teardown_owner"):
            summary = teardown_mod.teardown_owner(owner, ledger_path=ledger_path, dry_run=args.dry_run)
        elif workshop and hasattr(teardown_mod, "teardown_workshop"):
            summary = teardown_mod.teardown_workshop(workshop, ledger_path=ledger_path, dry_run=args.dry_run)
        elif hasattr(teardown_mod, "teardown_all"):
            summary = teardown_mod.teardown_all(ledger_path=ledger_path, dry_run=args.dry_run)
        else:
            summary = _stdlib_dry_run_summary(ledger_path, owner, workshop)
    elif args.dry_run:
        summary = _stdlib_dry_run_summary(ledger_path, owner, workshop)
    else:
        print(
            f"ERROR: adk_lab package is required for live teardown. "
            f"Run via `uv run --directory workshops/{WORKSHOP_SLUG} python infra/teardown.py`.",
            file=sys.stderr,
        )
        return 2

    if args.dry_run:
        print(f"[DRY-RUN] {WORKSHOP_SLUG} teardown preview (zero cloud calls):")
    print(json.dumps(summary, indent=2, default=str))
    return 1 if isinstance(summary, dict) and summary.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
