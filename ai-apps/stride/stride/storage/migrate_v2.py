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
"""Idempotent zero-`ALTER TABLE` v1-to-v2 backfill for `Activity.goal_id` and `HabitMonthRollup`."""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from collections.abc import Sequence

from stride.config import CONFIG
from stride.models import Goal, HabitDaySummary, HabitMonthRollup, TimeEntry
from stride.storage.base import StrideRepository, compute_habit_day_summary
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.sqlite_repo import SQLiteRepository

_GOAL_STATUS_PRIORITY: dict[str, int] = {
    "active": 0,
    "paused": 1,
    "achieved": 2,
    "archived": 3,
}


def backfill_v2_for_user(
    repo: StrideRepository,
    user_id: str,
    *,
    dry_run: bool = False,
) -> dict[str, int]:
    """Idempotently backfills `Activity.goal_id` and `HabitMonthRollup` rows/docs for one user.

    Operates strictly through `StrideRepository` (zero SQLite `ALTER TABLE`), so it runs
    identically against upgraded v1 SQLite databases and Cloud Firestore collections.
    """
    goals = repo.list_goals(user_id, include_archived=True)
    activities = repo.list_activities(user_id, include_archived=True)
    activity_by_id = {act.activity_id: act for act in activities}
    goals_by_id: dict[str, Goal] = {g.goal_id: g for g in goals}

    # 1. Sync legacy Goal.linked_activity_ids -> Activity.goal_id in payload_json
    prioritized_goals = sorted(
        goals,
        key=lambda g: (_GOAL_STATUS_PRIORITY.get(g.status, 9), g.target_date or "9999-99-99", g.goal_id),
    )
    first_goal_for_activity: dict[str, str] = {}
    for goal in prioritized_goals:
        for aid in goal.linked_activity_ids:
            first_goal_for_activity.setdefault(aid, goal.goal_id)

    activities_linked = 0
    for act in activities:
        if act.goal_id is None and act.activity_id in first_goal_for_activity:
            target_goal_id = first_goal_for_activity[act.activity_id]
            activities_linked += 1
            updated_act = act.model_copy(update={"goal_id": target_goal_id})
            activity_by_id[act.activity_id] = updated_act
            if not dry_run:
                repo.upsert_activity(user_id, updated_act)

    # 2. Backfill HabitMonthRollup rows/docs from active (non-undone) TimeEntry rows
    active_entries = repo.list_time_entries(user_id, include_undone=False)
    existing_rollups = {
        (r.activity_id, r.year_month): r for r in repo.list_habit_month_rollups(user_id)
    }

    entries_by_act_month: dict[tuple[str, str], dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.activity_id is None:
            continue
        year_month = entry.local_date[:7]
        entries_by_act_month[(entry.activity_id, year_month)][entry.local_date].append(entry)

    rollups_upserted = 0
    rollups_unchanged = 0
    rollup_days_written = 0

    for (activity_id, year_month), by_day in sorted(entries_by_act_month.items()):
        act = activity_by_id.get(activity_id)
        goal_phases = ()
        if act is not None and act.goal_id is not None:
            linked_goal = goals_by_id.get(act.goal_id)
            if linked_goal is not None:
                goal_phases = tuple(linked_goal.phases)

        days: dict[str, HabitDaySummary] = {}
        latest_created_at = ""
        for local_date in sorted(by_day):
            day_entries = by_day[local_date]
            for e in day_entries:
                latest_created_at = max(latest_created_at, e.created_at)
            summary = compute_habit_day_summary(
                local_date,
                day_entries,
                act,
                goal_phases=goal_phases,
            )
            if summary is not None:
                days[local_date] = summary

        if not days:
            continue

        desired = HabitMonthRollup(
            user_id=user_id,
            activity_id=activity_id,
            year_month=year_month,
            days=days,
            updated_at=latest_created_at,
        )
        existing = existing_rollups.get((activity_id, year_month))
        if existing is not None and existing.days == desired.days:
            rollups_unchanged += 1
            continue

        rollups_upserted += 1
        rollup_days_written += len(days)
        if not dry_run:
            repo.upsert_habit_month_rollup(desired)

    return {
        "users_scanned": 1,
        "activities_linked_to_goals": activities_linked,
        "rollups_upserted": rollups_upserted,
        "rollups_unchanged": rollups_unchanged,
        "rollup_days_written": rollup_days_written,
    }


def backfill_v2_all_users(
    repo: StrideRepository,
    *,
    dry_run: bool = False,
) -> dict[str, int]:
    """Runs idempotent v1-to-v2 backfill across every user in `repo`."""
    totals: dict[str, int] = {
        "users_scanned": 0,
        "activities_linked_to_goals": 0,
        "rollups_upserted": 0,
        "rollups_unchanged": 0,
        "rollup_days_written": 0,
    }
    for user in repo.list_users():
        per_user = backfill_v2_for_user(repo, user.user_id, dry_run=dry_run)
        for key, val in per_user.items():
            totals[key] = totals.get(key, 0) + val
    return totals


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m stride.storage.migrate_v2",
        description="Idempotent v1-to-v2 Stride backfill for Activity.goal_id and HabitMonthRollup.",
    )
    parser.add_argument(
        "--backend",
        choices=("sqlite", "firestore"),
        default=CONFIG.storage_backend,
        help="Target storage backend (defaults to STORAGE_BACKEND).",
    )
    parser.add_argument(
        "--sqlite-path",
        default=CONFIG.sqlite_db_path,
        help="Path to SQLite database file (sqlite backend only).",
    )
    parser.add_argument(
        "--collection-prefix",
        default=CONFIG.firestore_collection_prefix,
        help="Firestore top-level collection prefix (firestore backend only).",
    )
    parser.add_argument(
        "--project",
        default=os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
        help="Optional Google Cloud project ID for Firestore (defaults to GOOGLE_CLOUD_PROJECT env).",
    )
    parser.add_argument(
        "--user-id",
        default="",
        help="Optional single user_id to scope the backfill.",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview backfill counts without mutating storage (default).",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="Apply backfill mutations to the target storage backend.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for zero-`ALTER TABLE` SQLite and Firestore v1->v2 backfill."""
    parser = _build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    dry_run = not bool(args.apply)

    if args.backend == "firestore":
        repo: StrideRepository = FirestoreRepository(
            collection_prefix=args.collection_prefix,
            project=(args.project or "").strip() or None,
        )
    else:
        repo = SQLiteRepository(args.sqlite_path)

    try:
        user_id = (args.user_id or "").strip()
        if user_id:
            counts = backfill_v2_for_user(repo, user_id, dry_run=dry_run)
        else:
            counts = backfill_v2_all_users(repo, dry_run=dry_run)
        output = {
            "backend": repo.backend_name,
            "dry_run": dry_run,
            **counts,
        }
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0
    finally:
        repo.close()


if __name__ == "__main__":
    raise SystemExit(main())
