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
"""Append-only `ScoreEvent` point caps, bonuses, undo reconciliation, levels, 7 PRs, and postpone breakdown."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta

from stride.clock import Clock, parse_iso_date, parse_utc_timestamp, validate_timezone
from stride.models import (
    ALL_POSTPONE_REASON_CODES,
    Activity,
    HabitMonthRollup,
    PersonalRecordsSummary,
    PostponeReasonBreakdownItem,
    ScoreEvent,
    Task,
    TimeEntry,
    User,
)
from stride.services.consistency_service import (
    CHECK_ACTIVITY_WEIGHT_MINUTES,
    are_all_due_activities_met,
    evaluate_activity_day,
    next_monotonic_id,
)
from stride.storage.base import StrideRepository

POINTS_PER_LEVEL: int = 250
CHECK_ACTIVITY_POINTS: int = 15
CHECKPOINT_COMPLETE_POINTS: int = 15
MINIMUM_VERSION_CHECK_POINTS: int = 2
STANDARD_TASK_POINTS: int = 10
HARD_TASK_BONUS_POINTS: int = 10
START_TIMER_BONUS_POINTS: int = 10
ALL_DUE_MET_BONUS_POINTS: int = 20

TASK_POINT_REASONS: frozenset[str] = frozenset({
    "task_complete",
    "hard_task_bonus",
    "start_timer_bonus",
})

CANONICAL_PR_KEYS: tuple[str, ...] = (
    "best_day_points",
    "best_week_points",
    "longest_activity_streak",
    "most_weekly_activity_minutes",
    "longest_all_targets_met_run",
    "best_discipline_score",
    "longest_no_postpone_run",
)

# Exact integer multipliers `420 // days_due` for `days_due in 1..7` (`lcm(1..7) == 420`).
_DISCIPLINE_LCM_SCALE_420: tuple[int, ...] = (0, 420, 210, 140, 105, 84, 70, 60)


def compute_level(total_points: int) -> tuple[int, int]:
    """Maps `total_points` monotonically to `(level, next_level_points)` with `level >= 1`."""
    clamped = max(0, int(total_points))
    level = 1 + (clamped // POINTS_PER_LEVEL)
    next_level_points = level * POINTS_PER_LEVEL
    return level, next_level_points


def _is_entry_point_eligible(
    entry: TimeEntry,
    tz_name: str,
    positive_scored_entry_ids: set[str],
) -> bool:
    """Returns True when an active `TimeEntry` was eligible for points at creation time (`<= 1` day late)."""
    if entry.entry_id.endswith("_z0"):
        return False
    if entry.entry_id.endswith("_p1"):
        return True
    if not entry.logged_late:
        return True
    if entry.entry_id in positive_scored_entry_ids:
        return True
    tz = validate_timezone(tz_name)
    created_local_date = parse_utc_timestamp(entry.created_at).astimezone(tz).date()
    entry_date = parse_iso_date(entry.local_date)
    return (created_local_date - entry_date).days <= 1


def _compute_day_ledger_and_deserved_state(
    repo: StrideRepository,
    user: User,
    local_date: str,
) -> tuple[
    dict[str, int],
    int,
    dict[str, int],
    int,
    dict[str, Activity],
    dict[str, list[TimeEntry]],
    list[TimeEntry],
]:
    """Computes deserved vs standing activity and `all_due_met_bonus` points on `local_date`."""
    all_activities = repo.list_activities(user.user_id, include_archived=True)
    activities_by_id = {a.activity_id: a for a in all_activities}
    active_activities = [a for a in all_activities if not a.archived]

    all_entries = repo.list_time_entries(
        user.user_id,
        start_date=local_date,
        end_date=local_date,
        include_undone=True,
    )
    entry_to_activity: dict[str, str | None] = {
        e.entry_id: e.activity_id for e in all_entries
    }

    events_on_day = repo.list_score_events(
        user.user_id,
        start_date=local_date,
        end_date=local_date,
    )
    positive_scored_entry_ids = {
        ev.source_entry_id
        for ev in events_on_day
        if ev.source_entry_id is not None and ev.source_task_id is None and ev.points > 0
    }

    standing_by_act: dict[str, int] = defaultdict(int)
    standing_bonus = 0
    for ev in events_on_day:
        if (
            ev.source_task_id is not None
            or ev.reason in TASK_POINT_REASONS
            or ev.reason == "checkpoint_complete"
        ):
            continue
        if ev.reason == "all_due_met_bonus" or (
            ev.reason == "undo_reversal" and ev.source_entry_id is None
        ):
            standing_bonus += int(ev.points)
        elif ev.source_entry_id is not None:
            aid = entry_to_activity.get(ev.source_entry_id)
            if aid is not None:
                standing_by_act[aid] += int(ev.points)

    elig_entries = [
        e
        for e in all_entries
        if e.undone_at is None
        and e.task_id is None
        and (
            e.outcome == "slip"
            or _is_entry_point_eligible(e, user.timezone, positive_scored_entry_ids)
        )
    ]
    elig_by_act: dict[str, list[TimeEntry]] = defaultdict(list)
    for entry in elig_entries:
        if entry.activity_id is not None and entry.activity_id in activities_by_id:
            elig_by_act[entry.activity_id].append(entry)

    deserved_by_act: dict[str, int] = {}
    for aid, group in elig_by_act.items():
        act = activities_by_id[aid]
        ev = evaluate_activity_day(act, group, local_date=local_date)
        if act.kind == "duration":
            pts = min(int(act.daily_target), ev.logged_minutes)
        elif ev.is_met:
            pts = CHECK_ACTIVITY_POINTS
        elif ev.has_minimum:
            pts = min(
                CHECK_ACTIVITY_POINTS,
                max(MINIMUM_VERSION_CHECK_POINTS, ev.logged_minutes),
            )
        else:
            pts = 0
        deserved_by_act[aid] = pts

    deserved_bonus = (
        ALL_DUE_MET_BONUS_POINTS
        if are_all_due_activities_met(active_activities, elig_entries, local_date)
        else 0
    )
    return (
        deserved_by_act,
        deserved_bonus,
        standing_by_act,
        standing_bonus,
        activities_by_id,
        elig_by_act,
        all_entries,
    )


def _reconcile_day_activity_and_bonus_ledger(
    repo: StrideRepository,
    user: User,
    local_date: str,
    *,
    trigger_entry: TimeEntry | None,
    now_iso: str,
) -> tuple[int, int]:
    """Bidirectionally reconciles `standing` to `deserved` on `(user_id, local_date)`."""
    (
        deserved_by_act,
        deserved_bonus,
        standing_by_act,
        standing_bonus,
        activities_by_id,
        elig_by_act,
        all_entries,
    ) = _compute_day_ledger_and_deserved_state(repo, user, local_date)

    any_entry_by_act: dict[str, str] = {
        e.activity_id: e.entry_id
        for e in all_entries
        if e.activity_id is not None
    }

    positive_awarded = 0
    negative_reversed = 0

    for aid in sorted(set(deserved_by_act) | set(standing_by_act)):
        act = activities_by_id.get(aid)
        if act is None:
            continue
        delta = deserved_by_act.get(aid, 0) - standing_by_act.get(aid, 0)
        if delta > 0:
            reason = "activity_minutes" if act.kind == "duration" else "activity_check"
            if (
                trigger_entry is not None
                and trigger_entry.activity_id == aid
                and trigger_entry.undone_at is None
            ):
                src_eid: str | None = trigger_entry.entry_id
            elif elig_by_act.get(aid):
                src_eid = elig_by_act[aid][-1].entry_id
            else:
                src_eid = any_entry_by_act.get(aid)
            repo.append_score_event(
                user.user_id,
                ScoreEvent(
                    event_id=next_monotonic_id("pts"),
                    user_id=user.user_id,
                    local_date=local_date,
                    points=delta,
                    reason=reason,
                    source_entry_id=src_eid,
                    created_at=now_iso,
                ),
            )
            positive_awarded += delta
        elif delta < 0:
            excess = -delta
            src_eid = (
                trigger_entry.entry_id
                if (trigger_entry is not None and trigger_entry.activity_id == aid)
                else any_entry_by_act.get(aid)
            )
            repo.append_score_event(
                user.user_id,
                ScoreEvent(
                    event_id=next_monotonic_id("pts"),
                    user_id=user.user_id,
                    local_date=local_date,
                    points=-excess,
                    reason="undo_reversal",
                    source_entry_id=src_eid,
                    created_at=now_iso,
                ),
            )
            negative_reversed += excess

    bonus_delta = deserved_bonus - standing_bonus
    if bonus_delta > 0:
        repo.append_score_event(
            user.user_id,
            ScoreEvent(
                event_id=next_monotonic_id("pts"),
                user_id=user.user_id,
                local_date=local_date,
                points=bonus_delta,
                reason="all_due_met_bonus",
                source_entry_id=None,
                created_at=now_iso,
            ),
        )
        positive_awarded += bonus_delta
    elif bonus_delta < 0:
        bonus_excess = -bonus_delta
        repo.append_score_event(
            user.user_id,
            ScoreEvent(
                event_id=next_monotonic_id("pts"),
                user_id=user.user_id,
                local_date=local_date,
                points=-bonus_excess,
                reason="undo_reversal",
                source_entry_id=None,
                created_at=now_iso,
            ),
        )
        negative_reversed += bonus_excess

    return positive_awarded, negative_reversed


def award_points_for_entry(
    repo: StrideRepository,
    user: User,
    entry: TimeEntry,
    activity: Activity | None = None,
    *,
    eligible_for_points: bool = True,
    now_iso: str,
) -> int:
    """Reconciles daily activity and `all_due_met_bonus` points (`standing == deserved`) for a new `TimeEntry`."""
    _ = activity
    if entry.task_id is not None:
        return 0
    if not eligible_for_points and entry.outcome != "slip":
        return 0

    positive_awarded, _negative_reversed = _reconcile_day_activity_and_bonus_ledger(
        repo,
        user,
        entry.local_date,
        trigger_entry=entry,
        now_iso=now_iso,
    )
    return positive_awarded if eligible_for_points else 0


def reverse_points_for_undone_entry(
    repo: StrideRepository,
    user: User,
    undone_entry: TimeEntry,
    *,
    now_iso: str,
) -> int:
    """Reconciles `ScoreEvent`s after `undone_entry` is voided (`standing == deserved`); returns non-negative points reversed."""
    if undone_entry.task_id is not None:
        task_events = repo.list_score_events(
            user.user_id,
            source_entry_id=undone_entry.entry_id,
        )
        net_task_pts = sum(int(ev.points) for ev in task_events)
        if net_task_pts > 0:
            repo.append_score_event(
                user.user_id,
                ScoreEvent(
                    event_id=next_monotonic_id("pts"),
                    user_id=user.user_id,
                    local_date=undone_entry.local_date,
                    points=-net_task_pts,
                    reason="undo_reversal",
                    source_entry_id=undone_entry.entry_id,
                    source_task_id=undone_entry.task_id,
                    created_at=now_iso,
                ),
            )
            return net_task_pts
        return 0

    positive_awarded, negative_reversed = _reconcile_day_activity_and_bonus_ledger(
        repo,
        user,
        undone_entry.local_date,
        trigger_entry=undone_entry,
        now_iso=now_iso,
    )
    return max(0, negative_reversed - positive_awarded)


def _net_daily_hard_bonus_points(
    repo: StrideRepository,
    user_id: str,
    local_date: str,
) -> int:
    """Computes net standing daily `2x` hard-task bonus points (`<= 10` cap) on `(user_id, local_date)`."""
    day_events = repo.list_score_events(
        user_id,
        start_date=local_date,
        end_date=local_date,
    )
    timer_bonus = sum(
        int(ev.points)
        for ev in day_events
        if ev.reason == "start_timer_bonus"
    )
    by_entry: dict[str, list[ScoreEvent]] = defaultdict(list)
    for ev in day_events:
        if ev.source_task_id is not None and ev.source_entry_id is not None:
            by_entry[ev.source_entry_id].append(ev)

    completion_bonus = 0
    for entry_evs in by_entry.values():
        gross_bonus = sum(
            int(ev.points) for ev in entry_evs if ev.reason == "hard_task_bonus"
        )
        if gross_bonus > 0:
            net_entry = sum(int(ev.points) for ev in entry_evs)
            completion_bonus += min(
                gross_bonus,
                max(0, net_entry - STANDARD_TASK_POINTS),
            )
    return timer_bonus + completion_bonus


def award_hard_timer_bonus(
    repo: StrideRepository,
    user_id: str,
    task: Task,
    local_date: str,
    now_iso: str,
) -> int:
    """Awards `+10` `start_timer_bonus` once per hard task and at most once per `(user_id, local_date)`."""
    if not task.is_hard_task or task.status == "done":
        return 0
    existing = repo.list_score_events(user_id, source_task_id=task.task_id)
    timer_pts = sum(int(ev.points) for ev in existing if ev.reason == "start_timer_bonus")
    net_total = sum(int(ev.points) for ev in existing)
    if timer_pts >= START_TIMER_BONUS_POINTS or net_total >= START_TIMER_BONUS_POINTS:
        return 0

    daily_remaining = max(
        0,
        START_TIMER_BONUS_POINTS - _net_daily_hard_bonus_points(repo, user_id, local_date),
    )
    if daily_remaining <= 0:
        return 0
    repo.append_score_event(
        user_id,
        ScoreEvent(
            event_id=next_monotonic_id("pts"),
            user_id=user_id,
            local_date=local_date,
            points=daily_remaining,
            reason="start_timer_bonus",
            source_task_id=task.task_id,
            created_at=now_iso,
        ),
    )
    return daily_remaining


def award_task_completion_points(
    repo: StrideRepository,
    user_id: str,
    task: Task,
    entry: TimeEntry,
    local_date: str,
    now_iso: str,
) -> int:
    """Awards `10` pts for task completion + up to `10` `hard_task_bonus` (`<= 1` daily `2x` hard-task bonus)."""
    existing = repo.list_score_events(user_id, source_task_id=task.task_id)
    net_total = sum(int(ev.points) for ev in existing)
    timer_pts = sum(int(ev.points) for ev in existing if ev.reason == "start_timer_bonus")
    net_completion = net_total - timer_pts
    if net_completion >= STANDARD_TASK_POINTS:
        return 0

    base_pts = STANDARD_TASK_POINTS - max(0, net_completion)
    repo.append_score_event(
        user_id,
        ScoreEvent(
            event_id=next_monotonic_id("pts"),
            user_id=user_id,
            local_date=local_date,
            points=base_pts,
            reason="task_complete",
            source_task_id=task.task_id,
            source_entry_id=entry.entry_id,
            created_at=now_iso,
        ),
    )
    awarded = base_pts
    net_after_base = net_total + base_pts

    if task.is_hard_task:
        target_task_total = STANDARD_TASK_POINTS + HARD_TASK_BONUS_POINTS
        task_bonus_needed = max(0, target_task_total - net_after_base)
        daily_bonus_remaining = max(
            0,
            HARD_TASK_BONUS_POINTS - _net_daily_hard_bonus_points(repo, user_id, local_date),
        )
        bonus_pts = min(task_bonus_needed, daily_bonus_remaining)
        if bonus_pts > 0:
            repo.append_score_event(
                user_id,
                ScoreEvent(
                    event_id=next_monotonic_id("pts"),
                    user_id=user_id,
                    local_date=local_date,
                    points=bonus_pts,
                    reason="hard_task_bonus",
                    source_task_id=task.task_id,
                    source_entry_id=entry.entry_id,
                    created_at=now_iso,
                ),
            )
            awarded += bonus_pts

    return awarded


def award_checkpoint_completion_points(
    user_id: str,
    checkpoint_id: str,
    local_date: str,
    now_iso: str,
) -> ScoreEvent:
    """Constructs the `+15` `checkpoint_complete` `ScoreEvent` for atomic checkpoint persistence."""
    return ScoreEvent(
        event_id=next_monotonic_id("pts"),
        user_id=user_id,
        local_date=local_date,
        points=CHECKPOINT_COMPLETE_POINTS,
        reason="checkpoint_complete",
        source_entry_id=checkpoint_id,
        source_task_id=None,
        created_at=now_iso,
    )


def compute_personal_records(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    today_local: str | None = None,
    score_events: Sequence[ScoreEvent] | None = None,
    active_entries: Sequence[TimeEntry] | None = None,
    month_rollups: Sequence[HabitMonthRollup] | None = None,
    all_activities: Sequence[Activity] | None = None,
    tasks: Sequence[Task] | None = None,
) -> PersonalRecordsSummary:
    """Computes all 7 non-negative personal records in `O(|entries| + 365 * |activities|)` time."""
    resolved_today = today_local or clock.today_local(user.timezone)
    today_dt = parse_iso_date(resolved_today)

    resolved_events = (
        score_events if score_events is not None else repo.list_score_events(user.user_id)
    )
    use_rollups = month_rollups is not None and active_entries is None
    resolved_entries: Sequence[TimeEntry] = (
        ()
        if use_rollups
        else (
            active_entries
            if active_entries is not None
            else repo.list_time_entries(user.user_id, include_undone=False)
        )
    )
    resolved_all_activities = (
        all_activities
        if all_activities is not None
        else repo.list_activities(user.user_id, include_archived=True)
    )
    resolved_tasks = tasks if tasks is not None else repo.list_tasks(user.user_id)
    active_activities = [a for a in resolved_all_activities if not a.archived]

    # PR 1 & PR 2: Best day points & best ISO-week points
    day_totals: dict[str, int] = defaultdict(int)
    for ev in resolved_events:
        day_totals[ev.local_date] += int(ev.points)
    best_day_points = max([0, *day_totals.values()])

    monday_cache: dict[str, date] = {}
    week_totals: dict[date, int] = defaultdict(int)
    for d_iso, pts in day_totals.items():
        mon = monday_cache.get(d_iso)
        if mon is None:
            dt = date.fromisoformat(d_iso)
            mon = dt - timedelta(days=dt.weekday())
            monday_cache[d_iso] = mon
        week_totals[mon] += pts
    best_week_points = max([0, *week_totals.values()])

    # Single-pass pre-indexing of `resolved_entries` or `month_rollups` by `(activity_id, local_date)`
    act_week_minutes: dict[tuple[str, date], int] = defaultdict(int)
    per_act_day: dict[str, dict[str, list[int]]] = {
        a.activity_id: {} for a in resolved_all_activities
    }
    min_engagement_iso: str | None = None
    has_activity_history = False

    if use_rollups and month_rollups is not None:
        for rollup in month_rollups:
            aid = rollup.activity_id
            day_map = per_act_day.get(aid)
            for d_iso, summary in rollup.days.items():
                has_activity_history = True
                if min_engagement_iso is None or d_iso < min_engagement_iso:
                    min_engagement_iso = d_iso
                mins = int(summary.logged_minutes)
                if mins > 0:
                    mon = monday_cache.get(d_iso)
                    if mon is None:
                        dt = date.fromisoformat(d_iso)
                        mon = dt - timedelta(days=dt.weekday())
                        monday_cache[d_iso] = mon
                    act_week_minutes[(aid, mon)] += mins
                if day_map is None:
                    continue
                flags = 0
                if summary.has_slip:
                    flags |= 1
                if summary.has_kept:
                    flags |= 2
                if summary.has_minimum:
                    flags |= 4
                if summary.has_done or summary.is_met:
                    flags |= 8
                rec = day_map.get(d_iso)
                if rec is None:
                    day_map[d_iso] = [mins, int(summary.logged_count), flags]
                else:
                    rec[0] += mins
                    rec[1] += int(summary.logged_count)
                    rec[2] |= flags
    else:
        for entry in resolved_entries:
            has_activity_history = True
            d_iso = entry.local_date
            if min_engagement_iso is None or d_iso < min_engagement_iso:
                min_engagement_iso = d_iso
            aid = entry.activity_id
            if aid is None:
                continue
            mins = int(entry.minutes)
            if mins > 0:
                mon = monday_cache.get(d_iso)
                if mon is None:
                    dt = date.fromisoformat(d_iso)
                    mon = dt - timedelta(days=dt.weekday())
                    monday_cache[d_iso] = mon
                act_week_minutes[(aid, mon)] += mins
            day_map = per_act_day.get(aid)
            if day_map is None:
                continue
            out = entry.outcome
            cv = int(entry.count_value)
            cnt_inc = cv if cv > 0 else (1 if out == "done" else 0)
            flags = 0
            if out == "slip":
                flags |= 1
            elif out == "kept":
                flags |= 2
            elif out == "minimum":
                flags |= 4
            if out in ("done", "logged") or (out != "minimum" and (cv >= 1 or mins >= 1)):
                flags |= 8
            rec = day_map.get(d_iso)
            if rec is None:
                day_map[d_iso] = [mins, cnt_inc, flags]
            else:
                rec[0] += mins
                rec[1] += cnt_inc
                rec[2] |= flags

    # PR 4: Most logged minutes in an ISO week for a single activity
    most_weekly_activity_minutes = max([0, *act_week_minutes.values()])

    # Precompute `is_met`, streak-hit (`is_met or has_minimum`), and `has_slip` date sets once per activity
    met_by_act: dict[str, set[str]] = {}
    hit_by_act: dict[str, set[str]] = {}
    slip_by_act: dict[str, set[str]] = {}
    for act in resolved_all_activities:
        aid = act.activity_id
        kind = act.kind
        target = int(act.daily_target)
        m_set: set[str] = set()
        h_set: set[str] = set()
        s_set: set[str] = set()
        for d_iso, (mins, cnt, flags) in per_act_day[aid].items():
            has_slip = False
            if kind == "duration":
                is_met = mins >= target
            elif kind == "count":
                is_met = cnt >= target
            elif kind == "yes_no":
                is_met = bool(flags & 8)
            else:
                has_slip = bool(flags & 1)
                is_met = bool(flags & 2) and not has_slip
            has_min = bool(flags & 4)
            if is_met:
                m_set.add(d_iso)
            if (is_met or has_min) and not has_slip:
                h_set.add(d_iso)
            if has_slip:
                s_set.add(d_iso)
        met_by_act[aid] = m_set
        hit_by_act[aid] = h_set
        slip_by_act[aid] = s_set

    # PR 3 (over `include_archived=True`), PR 5 & PR 6 (over `active_activities`)
    longest_activity_streak = 0
    longest_all_targets_met_run = 0
    best_discipline_score = 0
    if resolved_all_activities:
        all_created = {
            a.activity_id: date.fromisoformat(a.created_local_date)
            for a in resolved_all_activities
        }
        all_sched = {
            a.activity_id: frozenset(a.schedule_days)
            for a in resolved_all_activities
        }
        earliest_any = min(all_created.values())
        if earliest_any <= today_dt:
            total_span = (today_dt - earliest_any).days + 1
            grid_dates = [earliest_any + timedelta(days=i) for i in range(total_span)]
            grid_isos = [d.isoformat() for d in grid_dates]
            grid_wds = [d.weekday() for d in grid_dates]
            freezes_cap = max(0, int(user.streak_freezes_available))

            for act in resolved_all_activities:
                aid = act.activity_id
                c_dt = all_created[aid]
                if today_dt < c_dt:
                    continue
                s_days = all_sched[aid]
                h_set = hit_by_act[aid]
                sl_set = slip_by_act[aid]
                start_i = (c_dt - earliest_any).days
                segments: list[list[int]] = [[]]
                for i in range(start_i, total_span):
                    if grid_wds[i] not in s_days:
                        continue
                    d_iso = grid_isos[i]
                    if d_iso in sl_set:
                        segments.append([])
                    elif d_iso in h_set:
                        segments[-1].append(1)
                    elif i < total_span - 1:
                        segments[-1].append(0)

                best_act_streak = 0
                for seg in segments:
                    left = 0
                    misses = 0
                    hits = 0
                    for st in seg:
                        if st:
                            hits += 1
                        else:
                            misses += 1
                        while misses > freezes_cap:
                            if seg[left]:
                                hits -= 1
                            else:
                                misses -= 1
                            left += 1
                        best_act_streak = max(best_act_streak, hits)
                longest_activity_streak = max(longest_activity_streak, best_act_streak)

            if active_activities:
                earliest_active = min(all_created[a.activity_id] for a in active_activities)
                if earliest_active <= today_dt:
                    act_start_i = (earliest_active - earliest_any).days
                    act_span = total_span - act_start_i
                    a_isos = grid_isos[act_start_i:]
                    a_wds = grid_wds[act_start_i:]
                    act_meta: list[
                        tuple[int, frozenset[int], set[str], set[str], int, list[int], list[int]]
                    ] = []
                    for a in active_activities:
                        aid = a.activity_id
                        c_idx = (all_created[aid] - earliest_active).days
                        s_days = all_sched[aid]
                        m_set = met_by_act[aid]
                        sl_set = slip_by_act[aid]
                        weight = (
                            int(a.daily_target)
                            if a.kind == "duration"
                            else CHECK_ACTIVITY_WEIGHT_MINUTES
                        )
                        pref_due = [0] * (act_span + 1)
                        pref_met = [0] * (act_span + 1)
                        d_acc = 0
                        m_acc = 0
                        for idx in range(act_span):
                            if idx >= c_idx and a_wds[idx] in s_days:
                                d_acc += 1
                                if a_isos[idx] in m_set:
                                    m_acc += 1
                            pref_due[idx + 1] = d_acc
                            pref_met[idx + 1] = m_acc
                        act_meta.append((c_idx, s_days, m_set, sl_set, weight, pref_due, pref_met))

                    run = 0
                    last_idx = act_span - 1
                    for idx in range(act_span):
                        d_iso = a_isos[idx]
                        wd = a_wds[idx]
                        any_due = False
                        all_met = True
                        any_slip = False
                        for c_idx, s_days, m_set, sl_set, _w, _pd, _pm in act_meta:
                            if idx >= c_idx and wd in s_days:
                                any_due = True
                                if d_iso not in m_set:
                                    all_met = False
                                    if d_iso in sl_set:
                                        any_slip = True
                        if any_due:
                            if all_met:
                                run += 1
                                longest_all_targets_met_run = max(longest_all_targets_met_run, run)
                            elif idx < last_idx or any_slip:
                                run = 0

                    if has_activity_history:
                        disc_start = max(today_dt - timedelta(days=365), earliest_active)
                        disc_idx0 = (disc_start - earliest_active).days
                        for idx in range(disc_idx0, act_span):
                            lo = idx - 6 if idx >= 6 else 0
                            hi = idx + 1
                            tot_w = 0
                            scaled_num = 0
                            for _c_idx, _s_days, _m_set, _sl_set, weight, pref_due, pref_met in act_meta:
                                dd = pref_due[hi] - pref_due[lo]
                                if dd > 0:
                                    tot_w += weight
                                    dm = pref_met[hi] - pref_met[lo]
                                    if dm > 0:
                                        scaled_num += weight * dm * _DISCIPLINE_LCM_SCALE_420[dd]
                            if tot_w > 0:
                                sc = min((10 * scaled_num + 21 * tot_w) // (42 * tot_w), 100)
                                best_discipline_score = max(best_discipline_score, sc)

    # PR 7: Longest run of days without postponing a task
    for t in resolved_tasks:
        if t.status == "done" and t.completed_local_date and (
            min_engagement_iso is None or t.completed_local_date < min_engagement_iso
        ):
            min_engagement_iso = t.completed_local_date

    longest_no_postpone_run = 0
    if min_engagement_iso is not None:
        tz = validate_timezone(user.timezone)
        postpone_dates: set[date] = set()
        for task in resolved_tasks:
            for p in task.postponements:
                if p.postponed_at:
                    postpone_dates.add(parse_utc_timestamp(p.postponed_at).astimezone(tz).date())
                elif p.from_date:
                    postpone_dates.add(parse_iso_date(p.from_date))

        start_dt = min(date.fromisoformat(min_engagement_iso), today_dt)
        if not postpone_dates:
            longest_no_postpone_run = (today_dt - start_dt).days + 1
        else:
            blocked = sorted(d for d in postpone_dates if start_dt <= d <= today_dt)
            if not blocked:
                longest_no_postpone_run = (today_dt - start_dt).days + 1
            else:
                longest_no_postpone_run = max(
                    (blocked[0] - start_dt).days,
                    (today_dt - blocked[-1]).days,
                    *(
                        (blocked[i + 1] - blocked[i]).days - 1
                        for i in range(len(blocked) - 1)
                    ),
                )

    return PersonalRecordsSummary(
        best_day_points=max(0, best_day_points),
        best_week_points=max(0, best_week_points),
        longest_activity_streak=max(0, longest_activity_streak),
        most_weekly_activity_minutes=max(0, most_weekly_activity_minutes),
        longest_all_targets_met_run=max(0, longest_all_targets_met_run),
        best_discipline_score=max(0, best_discipline_score),
        longest_no_postpone_run=max(0, longest_no_postpone_run),
    )


def compute_new_records_after_mutation(
    repo: StrideRepository,
    clock: Clock,
    user: User,
    *,
    stored_entry: TimeEntry,
    prior_day_event_ids: set[str],
    today_local: str,
    previous_task: Task | None = None,
) -> list[str]:
    """Detects newly unlocked PRs with a single repository read pass instead of double full-table reads."""
    score_events_after = repo.list_score_events(user.user_id)
    active_entries_after = repo.list_time_entries(user.user_id, include_undone=False)
    all_activities = repo.list_activities(user.user_id, include_archived=True)
    tasks_after = repo.list_tasks(user.user_id)

    entries_before = [e for e in active_entries_after if e.entry_id != stored_entry.entry_id]
    events_before = [
        ev
        for ev in score_events_after
        if ev.local_date != stored_entry.local_date or ev.event_id in prior_day_event_ids
    ]
    tasks_before = (
        [previous_task if t.task_id == previous_task.task_id else t for t in tasks_after]
        if previous_task is not None
        else tasks_after
    )

    prs_before = compute_personal_records(
        repo,
        clock,
        user,
        today_local=today_local,
        score_events=events_before,
        active_entries=entries_before,
        all_activities=all_activities,
        tasks=tasks_before,
    )
    prs_after = compute_personal_records(
        repo,
        clock,
        user,
        today_local=today_local,
        score_events=score_events_after,
        active_entries=active_entries_after,
        all_activities=all_activities,
        tasks=tasks_after,
    )
    return detect_new_records(prs_before, prs_after)


def detect_new_records(
    before: PersonalRecordsSummary,
    after: PersonalRecordsSummary,
) -> list[str]:
    """Returns canonical PR keys in deterministic order where `after` strictly exceeds `before`."""
    return [
        key
        for key in CANONICAL_PR_KEYS
        if getattr(after, key) > getattr(before, key)
    ]


def serialize_personal_records_with_aliases(prs: PersonalRecordsSummary) -> dict[str, int]:
    """Serializes all 7 canonical `PersonalRecordsSummary` fields plus M4 `me.js` tile aliases."""
    payload = prs.model_dump()
    payload["most_minutes_week_activity"] = prs.most_weekly_activity_minutes
    payload["longest_all_targets_run"] = prs.longest_all_targets_met_run
    return payload


def compute_postpone_reason_breakdown(
    repo: StrideRepository,
    user_id: str,
) -> list[PostponeReasonBreakdownItem]:
    """Aggregates task postponements and declined requests into a 100%-sum Hamilton largest-remainder breakdown."""
    counts: dict[str, int] = {code: 0 for code in ALL_POSTPONE_REASON_CODES}
    for task in repo.list_tasks(user_id):
        for record in task.postponements:
            if record.reason_code in counts:
                counts[record.reason_code] += 1

    for req in repo.list_task_requests_for_recipient(user_id, status="declined"):
        if req.decline_reason in counts:
            counts[req.decline_reason] += 1

    total = sum(counts.values())
    if total == 0:
        return [
            PostponeReasonBreakdownItem(reason_code=code, count=0, percent=0)
            for code in ALL_POSTPONE_REASON_CODES
        ]

    floors = [100 * counts[code] // total for code in ALL_POSTPONE_REASON_CODES]
    remainders = [100 * counts[code] % total for code in ALL_POSTPONE_REASON_CODES]
    leftover = 100 - sum(floors)
    ranked_indices = sorted(
        (
            idx
            for idx, code in enumerate(ALL_POSTPONE_REASON_CODES)
            if counts[code] > 0
        ),
        key=lambda idx: (
            -remainders[idx],
            -counts[ALL_POSTPONE_REASON_CODES[idx]],
            idx,
        ),
    )
    for idx in ranked_indices[:leftover]:
        floors[idx] += 1

    return [
        PostponeReasonBreakdownItem(
            reason_code=code,
            count=counts[code],
            percent=floors[idx],
        )
        for idx, code in enumerate(ALL_POSTPONE_REASON_CODES)
    ]
