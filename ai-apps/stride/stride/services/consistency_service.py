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
"""Log-derived trailing 7d/30d consistency, slip-segmented streaks with freeze, and 0-100 discipline score."""

from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from typing import Any, Literal

from stride.clock import parse_iso_date
from stride.models import (
    Activity,
    ActivityConsistency7d,
    ChainDayItem,
    ChainDayStatusLiteral,
    DisciplineFormulaDisplay,
    DisciplineFormulaTerm,
    Goal,
    TimeEntry,
    TimeEntryOutcomeType,
    TodayActivityCard,
    User,
    WeekStripDay,
)
from stride.storage.base import StrideRepository

CHECK_ACTIVITY_WEIGHT_MINUTES: int = 15
DEFAULT_CATEGORY_COLOR: str = "#6C9E78"
WeekStripStatus = Literal["met", "missed", "not_due", "pending"]

_ID_LOCK = threading.Lock()
_ID_SEQ: int = 0
_LAST_NS: int = 0


def next_monotonic_id(prefix: str, *, suffix: str = "") -> str:
    """Mints a thread-safe, lexicographically monotonic `SafeIdStr` (`<= 64` chars) preserving FIFO order."""
    global _ID_SEQ, _LAST_NS
    with _ID_LOCK:
        now_ns = time.time_ns()
        if now_ns < _LAST_NS:
            now_ns = _LAST_NS
        else:
            _LAST_NS = now_ns
        _ID_SEQ = (_ID_SEQ + 1) & 0xFFFFFFFF
        if _ID_SEQ == 0:
            now_ns += 1
            _LAST_NS = now_ns
            _ID_SEQ = 1
        seq = _ID_SEQ
    rand = uuid.uuid4().hex[:6]
    tail = f"_{suffix}" if suffix else ""
    return f"{prefix}_{now_ns:016x}_{seq:08x}_{rand}{tail}"


@dataclass(frozen=True)
class ActivityDayEvaluation:
    """Single-day evaluation of an activity from active (non-undone) `TimeEntry` rows."""

    local_date: str
    logged_minutes: int
    logged_count: int
    today_outcome: TimeEntryOutcomeType | None
    is_met: bool
    has_minimum: bool
    has_slip: bool


def half_up_round_pct(numerator: int | Fraction, denominator: int | Fraction) -> int:
    """Computes `round_half_up(100 * numerator / denominator)` via exact rational arithmetic."""
    denom_frac = Fraction(denominator)
    if denom_frac <= 0:
        return 0
    ratio = Fraction(100, 1) * Fraction(numerator) / denom_frac
    return int((2 * ratio.numerator + ratio.denominator) // (2 * ratio.denominator))


def is_activity_due_on_date(activity: Activity, target_date: date) -> bool:
    """Returns True when `activity` is active, already created on `target_date`, and scheduled for that weekday."""
    if activity.archived:
        return False
    created = parse_iso_date(activity.created_local_date)
    return target_date >= created and target_date.weekday() in activity.schedule_days


def evaluate_activity_day(
    activity: Activity,
    entries_on_day: Sequence[TimeEntry],
    *,
    local_date: str = "",
) -> ActivityDayEvaluation:
    """Evaluates logged minutes/counts, outcome precedence, minimum version, and target satisfaction for one day."""
    active = [
        e
        for e in entries_on_day
        if e.undone_at is None and e.activity_id == activity.activity_id
    ]
    resolved_date = local_date or (active[0].local_date if active else "")
    logged_minutes = sum(int(e.minutes) for e in active)
    logged_count = sum(
        (
            int(e.count_value)
            if e.count_value > 0
            else (1 if e.outcome == "done" else 0)
        )
        for e in active
    )
    has_slip = activity.kind == "avoid" and any(e.outcome == "slip" for e in active)
    has_kept = activity.kind == "avoid" and any(e.outcome == "kept" for e in active)
    has_minimum = any(e.outcome == "minimum" for e in active)

    if not active:
        today_outcome: TimeEntryOutcomeType | None = None
    elif has_slip:
        today_outcome = "slip"
    elif has_kept:
        today_outcome = "kept"
    else:
        today_outcome = active[-1].outcome

    if activity.kind == "duration":
        is_met = logged_minutes >= activity.daily_target
    elif activity.kind == "count":
        is_met = logged_count >= activity.daily_target
    elif activity.kind == "yes_no":
        is_met = any(
            e.outcome in ("done", "logged")
            or (e.outcome != "minimum" and (e.count_value >= 1 or e.minutes >= 1))
            for e in active
        )
    else:  # "avoid"
        is_met = has_kept and not has_slip

    return ActivityDayEvaluation(
        local_date=resolved_date,
        logged_minutes=logged_minutes,
        logged_count=logged_count,
        today_outcome=today_outcome,
        is_met=is_met,
        has_minimum=has_minimum,
        has_slip=has_slip,
    )


def is_activity_met_on_date(
    activity: Activity,
    active_entries_on_date: Sequence[TimeEntry],
) -> bool:
    """Convenience predicate returning True iff `activity` met its full daily target on that date."""
    return evaluate_activity_day(activity, active_entries_on_date).is_met


def are_all_due_activities_met(
    activities: Sequence[Activity],
    active_entries_on_date: Sequence[TimeEntry],
    target_local_date: str,
) -> bool:
    """Returns True when at least one active activity is due on `target_local_date` and every due one is met."""
    target_dt = parse_iso_date(target_local_date)
    due = [a for a in activities if is_activity_due_on_date(a, target_dt)]
    if not due:
        return False
    by_act: dict[str, list[TimeEntry]] = defaultdict(list)
    for entry in active_entries_on_date:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act[entry.activity_id].append(entry)
    return all(
        evaluate_activity_day(a, by_act.get(a.activity_id, ()), local_date=target_local_date).is_met
        for a in due
    )


def are_all_due_activities_met_on_date(
    repo: StrideRepository,
    user_id: str,
    local_date: str,
) -> bool:
    """Repository-backed check of whether all due activities for `user_id` on `local_date` are met."""
    activities = repo.list_activities(user_id, include_archived=False)
    entries = repo.list_time_entries(
        user_id,
        start_date=local_date,
        end_date=local_date,
        include_undone=False,
    )
    return are_all_due_activities_met(activities, entries, local_date)


def _index_active_entries_by_date(
    activity_id: str,
    entries: Sequence[TimeEntry],
) -> dict[str, list[TimeEntry]]:
    by_date: dict[str, list[TimeEntry]] = defaultdict(list)
    for entry in entries:
        if entry.undone_at is None and entry.activity_id == activity_id:
            by_date[entry.local_date].append(entry)
    return by_date


def _build_monday_to_sunday_week_strip(
    activity: Activity,
    by_date: dict[str, list[TimeEntry]],
    today_dt: date,
    created_dt: date,
) -> list[dict[str, str]]:
    monday = today_dt - timedelta(days=today_dt.weekday())
    strip: list[dict[str, str]] = []
    for offset in range(7):
        day_dt = monday + timedelta(days=offset)
        day_iso = day_dt.isoformat()
        if day_dt < created_dt or day_dt.weekday() not in activity.schedule_days:
            status: WeekStripStatus = "not_due"
        elif day_dt > today_dt:
            status = "pending"
        else:
            ev = evaluate_activity_day(
                activity,
                by_date.get(day_iso, ()),
                local_date=day_iso,
            )
            if ev.has_slip:
                status = "missed"
            elif ev.is_met or ev.has_minimum:
                status = "met"
            elif day_dt == today_dt:
                status = "pending"
            else:
                status = "missed"
        strip.append({"date": day_iso, "status": status})
    return strip


def compute_activity_consistency(
    activity: Activity,
    active_entries: Sequence[TimeEntry],
    today_local: str,
    *,
    window_days: int = 7,
) -> dict[str, Any]:
    """Computes trailing `window_days` consistency (`days_met / days_due`) and duration hours vs target."""
    if window_days < 1:
        raise ValueError("window_days must be >= 1.")
    today_dt = parse_iso_date(today_local)
    created_dt = parse_iso_date(activity.created_local_date)
    by_date = _index_active_entries_by_date(activity.activity_id, active_entries)

    window_dates = [
        today_dt - timedelta(days=offset)
        for offset in range(window_days - 1, -1, -1)
    ]
    due_dates = [
        d
        for d in window_dates
        if d >= created_dt and d.weekday() in activity.schedule_days
    ]
    days_due = len(due_dates)
    days_met = sum(
        1
        for d in due_dates
        if evaluate_activity_day(
            activity,
            by_date.get(d.isoformat(), ()),
            local_date=d.isoformat(),
        ).is_met
    )
    pct = half_up_round_pct(days_met, days_due)

    logged_minutes = sum(
        int(e.minutes)
        for d in window_dates
        if d >= created_dt
        for e in by_date.get(d.isoformat(), ())
    )
    target_minutes = days_due * int(activity.daily_target) if activity.kind == "duration" else 0
    logged_hours = round(logged_minutes / 60.0, 1) if activity.kind == "duration" else 0.0
    target_hours = round(target_minutes / 60.0, 1) if activity.kind == "duration" else 0.0

    result: dict[str, Any] = {
        "activity_id": activity.activity_id,
        "title": activity.title,
        "category_id": activity.category_id,
        "kind": activity.kind,
        "daily_target": int(activity.daily_target),
        "window_days": window_days,
        "days_met": days_met,
        "days_due": days_due,
        "pct": pct,
        "logged_minutes": logged_minutes,
        "target_minutes": target_minutes,
        "logged_hours": logged_hours,
        "target_hours": target_hours,
    }
    if window_days == 7:
        result["week_strip"] = _build_monday_to_sunday_week_strip(
            activity,
            by_date,
            today_dt,
            created_dt,
        )
    return result


def to_consistency_7d_model(c7_dict: dict[str, Any]) -> ActivityConsistency7d:
    """Converts a 7-day consistency dictionary into the `ActivityConsistency7d` response model."""
    raw_strip = c7_dict.get("week_strip") or []
    return ActivityConsistency7d(
        days_met=int(c7_dict["days_met"]),
        days_due=int(c7_dict["days_due"]),
        pct=int(c7_dict["pct"]),
        week_strip=[
            item if isinstance(item, WeekStripDay) else WeekStripDay.model_validate(item)
            for item in raw_strip
        ],
    )


def compute_activity_streak(
    activity: Activity,
    active_entries: Sequence[TimeEntry],
    today_local: str,
    *,
    streak_freezes_available: int = 1,
) -> dict[str, Any]:
    """Computes consecutive due-day `current_streak` and `longest_streak` with freeze bridges and hard slip resets."""
    today_dt = parse_iso_date(today_local)
    created_dt = parse_iso_date(activity.created_local_date)
    freezes_cap = max(0, int(streak_freezes_available))

    if today_dt < created_dt:
        return {
            "activity_id": activity.activity_id,
            "title": activity.title,
            "kind": activity.kind,
            "current_streak": 0,
            "longest_streak": 0,
            "freezes_used": 0,
            "freeze_used_dates": [],
        }

    by_date = _index_active_entries_by_date(activity.activity_id, active_entries)
    span_days = (today_dt - created_dt).days
    due_dates = [
        created_dt + timedelta(days=offset)
        for offset in range(span_days + 1)
        if (created_dt + timedelta(days=offset)).weekday() in activity.schedule_days
    ]

    # Segment due dates cleanly at every explicit `slip` (a slip is never bridged by a streak freeze).
    segments: list[list[tuple[str, Literal["hit", "miss"]]]] = [[]]
    for d in due_dates:
        d_iso = d.isoformat()
        ev = evaluate_activity_day(activity, by_date.get(d_iso, ()), local_date=d_iso)
        if ev.has_slip:
            segments.append([])
        elif ev.is_met or ev.has_minimum:
            segments[-1].append((d_iso, "hit"))
        elif d == today_dt:
            # Unlogged due day in progress today neither breaks nor consumes a freeze.
            continue
        else:
            segments[-1].append((d_iso, "miss"))

    longest_streak = 0
    for seg in segments:
        left = 0
        miss_count = 0
        hit_count = 0
        for _d_iso, st in seg:
            if st == "hit":
                hit_count += 1
            else:
                miss_count += 1
            while miss_count > freezes_cap and left < len(seg):
                if seg[left][1] == "hit":
                    hit_count -= 1
                else:
                    miss_count -= 1
                left += 1
            longest_streak = max(longest_streak, hit_count)

    final_seg = segments[-1]
    suffix_reversed: list[tuple[str, Literal["hit", "miss"]]] = []
    misses_seen = 0
    for d_iso, st in reversed(final_seg):
        if st == "hit":
            suffix_reversed.append((d_iso, st))
        else:
            if misses_seen + 1 > freezes_cap:
                break
            misses_seen += 1
            suffix_reversed.append((d_iso, st))

    suffix = list(reversed(suffix_reversed))
    # Drop any leading misses that precede the earliest hit in the active suffix.
    while suffix and suffix[0][1] == "miss":
        suffix.pop(0)

    current_streak = sum(1 for _d_iso, st in suffix if st == "hit")
    freeze_used_dates = (
        [d_iso for d_iso, st in suffix if st == "miss"]
        if current_streak > 0
        else []
    )
    longest_streak = max(longest_streak, current_streak)

    return {
        "activity_id": activity.activity_id,
        "title": activity.title,
        "kind": activity.kind,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "freezes_used": len(freeze_used_dates),
        "freeze_used_dates": freeze_used_dates,
    }


def compute_discipline_score(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> tuple[int, DisciplineFormulaDisplay]:
    """Computes the reproducible 0-100 weighted trailing 7-day discipline score and formula breakdown."""
    terms: list[DisciplineFormulaTerm] = []
    for act in activities:
        if act.archived:
            continue
        c7 = compute_activity_consistency(act, active_entries, today_local, window_days=7)
        days_due = int(c7["days_due"])
        if days_due <= 0:
            continue
        weight = (
            int(act.daily_target)
            if act.kind == "duration"
            else CHECK_ACTIVITY_WEIGHT_MINUTES
        )
        terms.append(
            DisciplineFormulaTerm(
                activity_id=act.activity_id,
                title=act.title,
                weight=weight,
                days_met=int(c7["days_met"]),
                days_due=days_due,
            )
        )

    total_weight = sum(t.weight for t in terms)
    if total_weight <= 0:
        empty_display = DisciplineFormulaDisplay(score=0, total_weight=0, terms=[])
        return 0, empty_display

    weighted_sum = sum(
        (Fraction(t.weight * t.days_met, t.days_due) for t in terms),
        start=Fraction(0, 1),
    )
    raw_score = half_up_round_pct(weighted_sum, Fraction(total_weight, 1))
    score = min(100, max(0, raw_score))
    display = DisciplineFormulaDisplay(
        score=score,
        total_weight=total_weight,
        terms=terms,
    )
    return score, display


def is_positive_effort_vote_day(
    activity: Activity,
    entries_on_day: Sequence[TimeEntry],
    *,
    local_date: str = "",
) -> bool:
    """Returns True when `entries_on_day` cast a positive-effort identity vote (`1` max per day)."""
    ev = evaluate_activity_day(activity, entries_on_day, local_date=local_date)
    if activity.kind == "avoid":
        return ev.is_met
    return bool(
        ev.is_met or ev.has_minimum or ev.logged_minutes > 0 or ev.logged_count > 0
    )


def count_activity_identity_votes(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> tuple[int, int]:
    """Computes `(votes_30d, votes_total)` across full non-undone history (`1` vote per `(activity_id, local_date)`)."""
    today_dt = parse_iso_date(today_local)
    start_30d_iso = (today_dt - timedelta(days=29)).isoformat()

    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    votes_30d = 0
    votes_total = 0
    seen_ids: set[str] = set()
    for act in activities:
        if act.archived or act.activity_id in seen_ids:
            continue
        seen_ids.add(act.activity_id)
        for day_iso, day_entries in by_act_date.get(act.activity_id, {}).items():
            if not (act.created_local_date <= day_iso <= today_local):
                continue
            if is_positive_effort_vote_day(act, day_entries, local_date=day_iso):
                votes_total += 1
                if day_iso >= start_30d_iso:
                    votes_30d += 1
    return votes_30d, votes_total


def evaluate_miss_twice_state(
    activity: Activity,
    by_date: dict[str, list[TimeEntry]],
    target_dt: date,
) -> tuple[str | None, bool, bool]:
    """Inspects the most recent scheduled due date strictly `< target_dt` (`>= created_local_date`).

    Returns `(previous_due_date, at_risk_of_miss_twice, rescued_miss_twice_today)`.
    """
    if activity.archived:
        return None, False, False
    created_dt = parse_iso_date(activity.created_local_date)
    prev_due_dt: date | None = None
    cursor = target_dt - timedelta(days=1)
    while cursor >= created_dt:
        if cursor.weekday() in activity.schedule_days:
            prev_due_dt = cursor
            break
        cursor -= timedelta(days=1)

    if prev_due_dt is None:
        return None, False, False

    prev_iso = prev_due_dt.isoformat()
    prev_ev = evaluate_activity_day(
        activity,
        by_date.get(prev_iso, ()),
        local_date=prev_iso,
    )
    prev_missed = prev_ev.has_slip or not (prev_ev.is_met or prev_ev.has_minimum)
    due_on_target = is_activity_due_on_date(activity, target_dt)
    if not (prev_missed and due_on_target):
        return prev_iso, False, False

    target_iso = target_dt.isoformat()
    target_ev = evaluate_activity_day(
        activity,
        by_date.get(target_iso, ()),
        local_date=target_iso,
    )
    rescued = (target_ev.is_met or target_ev.has_minimum) and not target_ev.has_slip
    at_risk = (not rescued) and (not target_ev.has_slip)
    return prev_iso, at_risk, rescued


def compute_avoid_kept_counts(
    activity: Activity,
    by_date: dict[str, list[TimeEntry]],
    today_dt: date,
) -> tuple[int, int]:
    """Returns full-history `(avoid_days_kept, avoid_days_due)` for `avoid` habits (`(0, 0)` otherwise)."""
    if activity.kind != "avoid" or activity.archived:
        return 0, 0
    created_dt = parse_iso_date(activity.created_local_date)
    if today_dt < created_dt:
        return 0, 0
    days_kept = 0
    days_due = 0
    span_days = (today_dt - created_dt).days
    for offset in range(span_days + 1):
        d = created_dt + timedelta(days=offset)
        if d.weekday() in activity.schedule_days:
            days_due += 1
            d_iso = d.isoformat()
            if evaluate_activity_day(
                activity,
                by_date.get(d_iso, ()),
                local_date=d_iso,
            ).is_met:
                days_kept += 1
    return days_kept, days_due


def sort_activities_for_today(
    activities: Sequence[Activity],
) -> tuple[list[Activity], dict[str, str]]:
    """Topologically orders timed roots + pre-order followers, then untimed roots + pre-order followers."""
    active_list = [a for a in activities if not a.archived]
    active_by_id = {a.activity_id: a for a in active_list}
    stack_labels: dict[str, str] = {}
    children_by_parent: dict[str, list[Activity]] = defaultdict(list)
    timed_roots: list[Activity] = []
    untimed_roots: list[Activity] = []

    for act in active_list:
        raw_pid = act.stack_after_activity_id
        valid_parent_id: str | None = None
        if raw_pid is not None and raw_pid in active_by_id and raw_pid != act.activity_id:
            stack_labels[act.activity_id] = active_by_id[raw_pid].title
            seen_ancestors: set[str] = {act.activity_id}
            cur_id: str | None = raw_pid
            has_cycle = False
            while cur_id is not None and cur_id in active_by_id:
                if cur_id in seen_ancestors:
                    has_cycle = True
                    break
                seen_ancestors.add(cur_id)
                cur_id = active_by_id[cur_id].stack_after_activity_id
            if not has_cycle:
                valid_parent_id = raw_pid
        else:
            stack_labels[act.activity_id] = act.stack_after_text

        if valid_parent_id is not None:
            children_by_parent[valid_parent_id].append(act)
        elif act.cue_time is not None:
            timed_roots.append(act)
        else:
            untimed_roots.append(act)

    timed_roots.sort(key=lambda a: (a.cue_time or "", a.created_local_date, a.activity_id))
    untimed_roots.sort(key=lambda a: (a.created_local_date, a.activity_id))
    for children in children_by_parent.values():
        children.sort(
            key=lambda c: (
                0 if c.cue_time else 1,
                c.cue_time or "",
                c.created_local_date,
                c.activity_id,
            )
        )

    ordered: list[Activity] = []
    emitted: set[str] = set()

    def _emit_subtree(node: Activity) -> None:
        if node.activity_id in emitted:
            return
        emitted.add(node.activity_id)
        ordered.append(node)
        for child in children_by_parent.get(node.activity_id, ()):
            _emit_subtree(child)

    for root in timed_roots:
        _emit_subtree(root)
    for root in untimed_roots:
        _emit_subtree(root)
    for fallback in sorted(active_list, key=lambda a: (a.created_local_date, a.activity_id)):
        if fallback.activity_id not in emitted:
            _emit_subtree(fallback)

    return ordered, stack_labels


def resolve_activity_identity_statement(
    activity: Activity,
    active_goals: Sequence[Goal],
) -> str:
    """Resolves inherited `Goal.identity_statement` from the first active linked goal, else `activity.identity_label`."""
    for goal in active_goals:
        if (
            goal.status == "active"
            and activity.activity_id in goal.linked_activity_ids
            and goal.identity_statement
        ):
            return goal.identity_statement
    return activity.identity_label


def build_30_day_chain(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> list[ChainDayItem]:
    """Builds 30 chronological `ChainDayItem`s for `[today_dt - 29d .. today_dt]` ascending."""
    today_dt = parse_iso_date(today_local)
    active_acts = [a for a in activities if not a.archived]
    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.undone_at is None and entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    chain: list[ChainDayItem] = []
    for offset in range(29, -1, -1):
        d = today_dt - timedelta(days=offset)
        d_iso = d.isoformat()
        due_acts = [a for a in active_acts if is_activity_due_on_date(a, d)]
        if not due_acts:
            status: ChainDayStatusLiteral = "not_due"
        else:
            evs = [
                evaluate_activity_day(
                    a,
                    by_act_date[a.activity_id].get(d_iso, ()),
                    local_date=d_iso,
                )
                for a in due_acts
            ]
            if any(ev.has_slip for ev in evs):
                status = "slip"
            elif all(ev.is_met for ev in evs):
                status = "met"
            elif all(ev.is_met or ev.has_minimum for ev in evs):
                status = "minimum"
            elif d == today_dt:
                status = "pending"
            elif any(ev.has_minimum for ev in evs):
                status = "minimum"
            else:
                status = "missed"
        chain.append(ChainDayItem(local_date=d_iso, status=status))
    return chain


def compute_consistency_7d_delta_pct(
    activities: Sequence[Activity],
    active_entries: Sequence[TimeEntry],
    today_local: str,
) -> int | None:
    """Computes `cur_7d_pct - prev_7d_pct` (`None` when prior 7d `[today_dt - 13d .. today_dt - 7d]` had `0` due days)."""
    today_dt = parse_iso_date(today_local)
    prev_end_iso = (today_dt - timedelta(days=7)).isoformat()
    active_acts = [a for a in activities if not a.archived]
    if not active_acts:
        return None

    prev_c7s = [
        compute_activity_consistency(act, active_entries, prev_end_iso, window_days=7)
        for act in active_acts
    ]
    prev_due = sum(int(c["days_due"]) for c in prev_c7s)
    if prev_due <= 0:
        return None
    prev_met = sum(int(c["days_met"]) for c in prev_c7s)

    cur_c7s = [
        compute_activity_consistency(act, active_entries, today_local, window_days=7)
        for act in active_acts
    ]
    cur_due = sum(int(c["days_due"]) for c in cur_c7s)
    if cur_due <= 0:
        return None
    cur_met = sum(int(c["days_met"]) for c in cur_c7s)

    return int(half_up_round_pct(cur_met, cur_due) - half_up_round_pct(prev_met, prev_due))


def compute_today_consistency_bundle(
    repo: StrideRepository,
    user: User,
    local_date: str,
) -> tuple[
    list[TodayActivityCard],
    dict[str, dict[str, int | float]],
    int,
    DisciplineFormulaDisplay,
    int,
]:
    """Builds `TodayActivityCard`s, per-activity 7d hour/minute extras, `discipline_score`, `formula_display`, and `streak_days`."""
    today_dt = parse_iso_date(local_date)
    activities = repo.list_activities(user.user_id, include_archived=False)
    sorted_activities, stack_labels = sort_activities_for_today(activities)
    active_goals = repo.list_goals(user.user_id, status="active")
    categories = repo.list_categories(user.user_id, include_archived=True)
    color_by_cat = {c.category_id: c.color for c in categories}

    # Fetch all active entries up to `local_date` so full consecutive due-day streaks & 7d consistency resolve.
    active_entries = repo.list_time_entries(
        user.user_id,
        end_date=local_date,
        include_undone=False,
    )
    by_act_date: dict[str, dict[str, list[TimeEntry]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for entry in active_entries:
        if entry.activity_id is not None:
            by_act_date[entry.activity_id][entry.local_date].append(entry)

    cards: list[TodayActivityCard] = []
    c7_extras_by_act: dict[str, dict[str, int | float]] = {}
    for act in sorted_activities:
        act_by_date = by_act_date[act.activity_id]
        day_ev = evaluate_activity_day(
            act,
            act_by_date.get(local_date, ()),
            local_date=local_date,
        )
        c7_dict = compute_activity_consistency(
            act,
            active_entries,
            local_date,
            window_days=7,
        )
        streak_info = compute_activity_streak(
            act,
            active_entries,
            local_date,
            streak_freezes_available=user.streak_freezes_available,
        )
        c7_extras_by_act[act.activity_id] = {
            "logged_minutes": int(c7_dict["logged_minutes"]),
            "target_minutes": int(c7_dict["target_minutes"]),
            "logged_hours": float(c7_dict["logged_hours"]),
            "target_hours": float(c7_dict["target_hours"]),
        }
        due_today = is_activity_due_on_date(act, today_dt)
        prev_due_iso, at_risk_miss_twice, rescued_miss_twice = evaluate_miss_twice_state(
            act,
            act_by_date,
            today_dt,
        )
        avoid_kept, avoid_due = compute_avoid_kept_counts(act, act_by_date, today_dt)
        cards.append(
            TodayActivityCard(
                activity_id=act.activity_id,
                title=act.title,
                category_id=act.category_id,
                category_color=color_by_cat.get(act.category_id, DEFAULT_CATEGORY_COLOR),
                kind=act.kind,
                daily_target=int(act.daily_target),
                logged_today_minutes=day_ev.logged_minutes,
                logged_today_count=day_ev.logged_count,
                today_outcome=day_ev.today_outcome,
                is_met_today=day_ev.is_met,
                quick_increments=[int(x) for x in act.quick_increments],
                minimum_version=act.minimum_version,
                current_streak=int(streak_info["current_streak"]),
                consistency_7d=to_consistency_7d_model(c7_dict),
                due_today=due_today,
                identity_label=act.identity_label,
                identity_statement=resolve_activity_identity_statement(act, active_goals),
                cue_time=act.cue_time,
                cue_location=act.cue_location,
                stack_after_activity_id=act.stack_after_activity_id,
                stack_after_text=act.stack_after_text,
                stack_after_label=stack_labels.get(act.activity_id, act.stack_after_text),
                reward_bundle=act.reward_bundle,
                friction_plan=act.friction_plan,
                previous_due_date=prev_due_iso,
                at_risk_of_miss_twice=at_risk_miss_twice,
                rescued_miss_twice_today=rescued_miss_twice,
                avoid_days_kept=avoid_kept,
                avoid_days_due=avoid_due,
            )
        )

    discipline_score, formula_display = compute_discipline_score(
        activities,
        active_entries,
        local_date,
    )
    streak_days = max((c.current_streak for c in cards), default=0)
    return cards, c7_extras_by_act, discipline_score, formula_display, streak_days


def compute_today_activity_cards_and_discipline(
    repo: StrideRepository,
    user: User,
    local_date: str,
) -> tuple[list[TodayActivityCard], int, DisciplineFormulaDisplay, int]:
    """Builds `TodayActivityCard`s, 0-100 `discipline_score`, `formula_display`, and headline `streak_days`."""
    (
        cards,
        _c7_extras,
        discipline_score,
        formula_display,
        streak_days,
    ) = compute_today_consistency_bundle(repo, user, local_date)
    return cards, discipline_score, formula_display, streak_days
