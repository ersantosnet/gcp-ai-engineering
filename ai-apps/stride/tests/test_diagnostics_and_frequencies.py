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
"""Phase 2 tests for GoalPhase + FrequencyRule engine, 4 recurrence modes, weighted adherence, 5 measure kinds, piecewise pace, OLS ETA, and gap-free 2x2 diagnostics."""

from __future__ import annotations

import re
from datetime import date, timedelta

from stride.config import AppConfig
from stride.models import (
    Activity,
    DiagnosticVerdictType,
    FrequencyRule,
    Goal,
    GoalPhase,
    HabitDaySummary,
    HabitMonthRollup,
    IfThenPlan,
    Measurement,
    Metric,
    PhaseHabitOverride,
    Task,
    TimeEntry,
    ToneType,
    User,
)
from stride.services.consistency_service import (
    compute_activity_period_stats,
    compute_activity_streak,
    compute_activity_streak_detail,
    compute_activity_today_urgency,
    compute_discipline_score,
    compute_prorated_weekly_target,
    compute_today_consistency_bundle,
    resolve_effective_habit_spec,
    round_half_up,
)
from stride.services.diagnostics_service import (
    MetricPaceResolution,
    ObjectiveExecutionAudit,
    build_piecewise_expected_curve,
    compute_objective_execution_audit,
    compute_objective_verdict,
    compute_today_execution_reality,
    resolve_metric_value_and_pace,
)
from stride.storage.base import StrideRepository

_ALL_8_VERDICTS: set[DiagnosticVerdictType] = {
    "achieved",
    "getting_started",
    "working_on_track",
    "working_behind_pace",
    "plateau_early",
    "plan_adjustment_needed",
    "ahead_despite_gaps",
    "execution_gap",
}

_BANNED_JARGON_RE = re.compile(
    r"atomic[\s_-]*habits?|james\s+clear|plateau\s+of\s+latent\s+potential|"
    r"tiny\s+habits|bj\s+fogg|gollwitzer|lally|harkin",
    re.IGNORECASE,
)


def _num_tokens(text: str) -> list[str]:
    return re.findall(r"-?\d+(?:\.\d+)?", text)


def _make_rollup(
    activity_id: str,
    year_month: str,
    days: dict[str, HabitDaySummary],
    *,
    user_id: str = "user_ana",
) -> HabitMonthRollup:
    return HabitMonthRollup(
        user_id=user_id,
        activity_id=activity_id,
        year_month=year_month,
        days=days,
    )


def test_round_half_up_and_phase_frequency_rule_precedence_zero_retroactive_drift() -> None:
    # Mathematical half-up (not Python banker's rounding!)
    assert round_half_up(0.4) == 0
    assert round_half_up(0.5) == 1
    assert round_half_up(2.5) == 3
    assert round_half_up(3.5) == 4

    # 2-phase (plus 3rd phase) habit:
    # Phase 1 (Base, Feb 1..28): 3x/wk 30m
    # Phase 2 (Build, Mar 1..31): 4x/wk 50m
    # Phase 3 (Peak, Apr 1..30): 5x/wk 60m
    phases = [
        GoalPhase(
            phase_id="phs_base",
            title="Base",
            start_date="2026-02-01",
            end_date="2026-02-28",
            sort_order=0,
            habit_overrides=[
                PhaseHabitOverride(
                    activity_id="act_run",
                    daily_target=30,
                    schedule_mode="times_per_week",
                    frequency_target=3,
                    schedule_days=[],
                )
            ],
        ),
        GoalPhase(
            phase_id="phs_build",
            title="Build",
            start_date="2026-03-01",
            end_date="2026-03-31",
            sort_order=1,
            habit_overrides=[
                PhaseHabitOverride(
                    activity_id="act_run",
                    daily_target=50,
                    schedule_mode="times_per_week",
                    frequency_target=4,
                    schedule_days=[],
                )
            ],
        ),
        GoalPhase(
            phase_id="phs_peak",
            title="Peak",
            start_date="2026-04-01",
            end_date="2026-04-30",
            sort_order=2,
            habit_overrides=[
                PhaseHabitOverride(
                    activity_id="act_run",
                    daily_target=60,
                    schedule_mode="times_per_week",
                    frequency_target=5,
                    schedule_days=[],
                )
            ],
        ),
    ]
    act = Activity(
        activity_id="act_run",
        user_id="user_ana",
        goal_id="goal_hm",
        title="Easy Run",
        kind="duration",
        daily_target=30,
        schedule_mode="times_per_week",
        frequency_target=3,
        schedule_days=[],
        created_local_date="2026-02-01",
    )

    # Logs: 3x 30m in week Feb 9..15 (meets Base 3x/wk 30m) and 4x 50m in week Mar 2..8 (meets Build 4x/wk 50m)
    entries = [
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-09", idempotency_key="f1"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-11", idempotency_key="f2"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-13", idempotency_key="f3"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=50, local_date="2026-03-02", idempotency_key="m1"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=50, local_date="2026-03-04", idempotency_key="m2"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=50, local_date="2026-03-06", idempotency_key="m3"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=50, local_date="2026-03-08", idempotency_key="m4"),
    ]

    feb_before = compute_activity_period_stats(act, entries, "2026-02-09", "2026-02-15", goal_phases=phases)
    mar_w1_before = compute_activity_period_stats(act, entries, "2026-03-02", "2026-03-08", goal_phases=phases)
    assert feb_before.planned_actions == 3 and feb_before.completed_actions == 3 and feb_before.adherence_pct == 100.0
    assert mar_w1_before.planned_actions == 4 and mar_w1_before.completed_actions == 4 and mar_w1_before.adherence_pct == 100.0

    # Add a manual effective-dated FrequencyRule on 2026-03-16 (mid-Build): 2x/wk 40m
    act_edited = act.model_copy(
        update={
            "frequency_history": [
                FrequencyRule(
                    effective_date="2026-03-16",
                    schedule_mode="times_per_week",
                    frequency_target=2,
                    schedule_days=[],
                    daily_target=40,
                )
            ]
        }
    )

    # E02 precedence check across all 4 segments
    s_feb = resolve_effective_habit_spec(act_edited, phases, "2026-02-15")
    assert (s_feb.daily_target, s_feb.frequency_target, s_feb.active_phase_title) == (30, 3, "Base")

    s_mar_early = resolve_effective_habit_spec(act_edited, phases, "2026-03-05")
    assert (s_mar_early.daily_target, s_mar_early.frequency_target, s_mar_early.active_phase_title) == (50, 4, "Build")

    s_mar_late = resolve_effective_habit_spec(act_edited, phases, "2026-03-18")
    assert (s_mar_late.daily_target, s_mar_late.frequency_target, s_mar_late.active_phase_title) == (40, 2, "Build")

    s_apr = resolve_effective_habit_spec(act_edited, phases, "2026-04-01")
    assert (s_apr.daily_target, s_apr.frequency_target, s_apr.active_phase_title) == (60, 5, "Peak")

    # Zero retroactive drift on earlier weeks after adding the March 16 rule!
    feb_after = compute_activity_period_stats(act_edited, entries, "2026-02-09", "2026-02-15", goal_phases=phases)
    mar_w1_after = compute_activity_period_stats(act_edited, entries, "2026-03-02", "2026-03-08", goal_phases=phases)
    assert feb_after == feb_before
    assert mar_w1_after == mar_w1_before

    # Standalone manual FrequencyRule edit mid-week (5x/wk -> 3x/wk on Thu 2026-03-19)
    # Mon..Wed (3 days * 5 = 15) + Thu..Sun (4 days * 3 = 12) => 27 / 7 = 3.857 => round_half_up = 4!
    manual_act = Activity(
        activity_id="act_study",
        user_id="user_ana",
        title="Study",
        kind="duration",
        daily_target=30,
        schedule_mode="times_per_week",
        frequency_target=3,
        schedule_days=[],
        frequency_history=[
            FrequencyRule(
                effective_date="2026-03-01",
                schedule_mode="times_per_week",
                frequency_target=5,
                schedule_days=[],
                daily_target=45,
            ),
            FrequencyRule(
                effective_date="2026-03-19",
                schedule_mode="times_per_week",
                frequency_target=3,
                schedule_days=[],
                daily_target=30,
            ),
        ],
        created_local_date="2026-03-01",
    )
    assert compute_prorated_weekly_target(manual_act, (), "2026-03-09") == 5
    assert compute_prorated_weekly_target(manual_act, (), "2026-03-16") == 4
    assert compute_prorated_weekly_target(manual_act, (), "2026-03-23") == 3

    # Transition week stats require 4 sessions (not 5 or 3), and earlier week stays 5
    study_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_study", minutes=45, local_date=f"2026-03-{9 + i:02d}", idempotency_key=f"s1-{i}")
        for i in range(5)
    ] + [
        TimeEntry(user_id="user_ana", activity_id="act_study", minutes=45, local_date="2026-03-16", idempotency_key="s2-0"),
        TimeEntry(user_id="user_ana", activity_id="act_study", minutes=45, local_date="2026-03-17", idempotency_key="s2-1"),
        TimeEntry(user_id="user_ana", activity_id="act_study", minutes=30, local_date="2026-03-19", idempotency_key="s2-2"),
        TimeEntry(user_id="user_ana", activity_id="act_study", minutes=30, local_date="2026-03-21", idempotency_key="s2-3"),
    ]
    w1_stats = compute_activity_period_stats(manual_act, study_entries, "2026-03-09", "2026-03-15")
    w2_stats = compute_activity_period_stats(manual_act, study_entries, "2026-03-16", "2026-03-22")
    assert w1_stats.planned_actions == 5 and w1_stats.completed_actions == 5 and w1_stats.adherence_pct == 100.0
    assert w2_stats.planned_actions == 4 and w2_stats.completed_actions == 4 and w2_stats.adherence_pct == 100.0

    # Two switches in the same week (Mon-Tue 2x, Wed-Thu 4x, Fri-Sun 6x => (4+8+18)/7 = 30/7 = 4.28 => 4)
    multi_switch = manual_act.model_copy(
        update={
            "frequency_history": [
                FrequencyRule(effective_date="2026-03-16", schedule_mode="times_per_week", frequency_target=2, schedule_days=[], daily_target=30),
                FrequencyRule(effective_date="2026-03-18", schedule_mode="times_per_week", frequency_target=4, schedule_days=[], daily_target=30),
                FrequencyRule(effective_date="2026-03-20", schedule_mode="times_per_week", frequency_target=6, schedule_days=[], daily_target=30),
            ]
        }
    )
    assert compute_prorated_weekly_target(multi_switch, (), "2026-03-16") == 4


def test_weighted_adherence_q2_normal_minimum_recovery_paused_and_avoid_slip() -> None:
    act = Activity(
        activity_id="act_gym",
        user_id="user_ana",
        title="Gym",
        kind="duration",
        daily_target=45,
        schedule_mode="fixed_days",
        schedule_days=[0, 1, 2, 3],  # Mon..Thu (4 planned)
        created_local_date="2026-11-16",
    )
    entries = [
        # Mon: full (1.0)
        TimeEntry(user_id="user_ana", activity_id="act_gym", minutes=45, local_date="2026-11-16", idempotency_key="w1"),
        # Tue: minimum (0.5 normal, 1.0 in recovery)
        TimeEntry(user_id="user_ana", activity_id="act_gym", minutes=2, outcome="minimum", local_date="2026-11-17", idempotency_key="w2"),
        # Wed: minimum (0.5 normal, 1.0 in recovery)
        TimeEntry(user_id="user_ana", activity_id="act_gym", minutes=2, outcome="minimum", local_date="2026-11-18", idempotency_key="w3"),
        # Thu: missed (0.0)
    ]
    rollup = _make_rollup(
        "act_gym",
        "2026-11",
        {
            "2026-11-16": HabitDaySummary(local_date="2026-11-16", logged_minutes=45, is_met=True, entry_count=1),
            "2026-11-17": HabitDaySummary(local_date="2026-11-17", logged_minutes=2, has_minimum=True, is_met=False, entry_count=1),
            "2026-11-18": HabitDaySummary(local_date="2026-11-18", logged_minutes=2, has_minimum=True, is_met=False, entry_count=1),
        },
    )

    # Normal week: 1 full (1.0) + 2 minimums (0.5 + 0.5 = 1.0) + 1 missed = 2.0 / 4 = 50.0%
    for source in (entries, [rollup]):
        normal = compute_activity_period_stats(act, source, "2026-11-16", "2026-11-22")
        assert normal.planned_actions == 4
        assert normal.completed_actions == 1
        assert normal.minimum_rescued_actions == 2
        assert normal.missed_actions == 1
        assert normal.left_actions == 0
        assert normal.weighted_completed == 2.0
        assert normal.adherence_pct == 50.0

    # Streak always credits 1.0 for minimum logs (Mon + Tue + Wed = 3 days!)
    st_count, st_unit = compute_activity_streak_detail(act, entries, "2026-11-18", streak_freezes_available=0)
    assert (st_count, st_unit) == (3, "days")

    # Active 7-day Recovery Reset through Tue 2026-11-17:
    # Tue minimum scores 1.0, Wed minimum (after recovery_until_date) scores 0.5!
    # Total weighted = 1.0 + 1.0 + 0.5 = 2.5 / 4 = 62.5%, while minimum_rescued_actions stays 2!
    act_rec = act.model_copy(update={"habit_state": "recovery", "recovery_until_date": "2026-11-17"})
    rec_stats = compute_activity_period_stats(act_rec, [rollup], "2026-11-16", "2026-11-22")
    assert rec_stats.completed_actions == 1
    assert rec_stats.minimum_rescued_actions == 2
    assert rec_stats.missed_actions == 1
    assert rec_stats.weighted_completed == 2.5
    assert rec_stats.adherence_pct == 62.5

    # Full recovery week through 2026-11-22 -> both minimums score 1.0 => 3.0 / 4 = 75.0%, still separate!
    act_rec_all = act.model_copy(update={"habit_state": "recovery", "recovery_until_date": "2026-11-22"})
    rec_all = compute_activity_period_stats(act_rec_all, [rollup], "2026-11-16", "2026-11-22")
    assert rec_all.completed_actions == 1
    assert rec_all.minimum_rescued_actions == 2
    assert rec_all.weighted_completed == 3.0
    assert rec_all.adherence_pct == 75.0

    # Paused habit -> 0 denominator penalty
    act_paused = act.model_copy(update={"habit_state": "paused"})
    paused_stats = compute_activity_period_stats(act_paused, [], "2026-11-16", "2026-11-22")
    assert paused_stats.planned_actions == 0
    assert paused_stats.missed_actions == 0
    assert paused_stats.adherence_pct == 0.0

    # Avoid habit with same-day kept + slip -> 0.0 credit, counts as missed, breaks streak
    avoid_act = Activity(
        activity_id="act_sugar",
        user_id="user_ana",
        title="No Sugar",
        kind="avoid",
        daily_target=1,
        schedule_days=[0, 1],
        created_local_date="2026-11-16",
    )
    avoid_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_sugar", outcome="kept", local_date="2026-11-16", idempotency_key="a1"),
        TimeEntry(user_id="user_ana", activity_id="act_sugar", outcome="kept", local_date="2026-11-17", idempotency_key="a2k"),
        TimeEntry(user_id="user_ana", activity_id="act_sugar", outcome="slip", local_date="2026-11-17", idempotency_key="a2s"),
    ]
    avoid_stats = compute_activity_period_stats(avoid_act, avoid_entries, "2026-11-16", "2026-11-17")
    assert avoid_stats.planned_actions == 2
    assert avoid_stats.completed_actions == 1
    assert avoid_stats.missed_actions == 1
    assert avoid_stats.weighted_completed == 1.0
    assert avoid_stats.adherence_pct == 50.0
    assert compute_activity_streak(avoid_act, avoid_entries, "2026-11-17")["current_streak"] == 0


def test_four_recurrence_modes_anti_cramming_caps_ceil_proration_and_feb_dst() -> None:
    # 1. times_per_week: anti-cramming max 1/day + per-period cap + no carryover
    tpw = Activity(
        activity_id="act_tpw",
        user_id="user_ana",
        title="Strength",
        kind="duration",
        daily_target=30,
        schedule_mode="times_per_week",
        frequency_target=3,
        schedule_days=[],
        created_local_date="2026-11-02",  # Monday
    )
    # Anti-cramming: 3 separate logs on Sunday Nov 8 still count as 1 session (not 3!)
    cram_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_tpw", minutes=30, local_date="2026-11-08", idempotency_key=f"c{i}")
        for i in range(3)
    ]
    cram_stats = compute_activity_period_stats(tpw, cram_entries, "2026-11-02", "2026-11-08")
    assert cram_stats.planned_actions == 3
    assert cram_stats.completed_actions == 1
    assert cram_stats.missed_actions == 2

    # Per-period cap: 5 logs in Week 1 capped at 3/3; Week 2 with 1 log stays 1/3 (zero rollover!)
    cap_entries = [
        *(
            TimeEntry(user_id="user_ana", activity_id="act_tpw", minutes=30, local_date=f"2026-11-{2 + i:02d}", idempotency_key=f"w1-{i}")
            for i in range(5)
        ),
        TimeEntry(user_id="user_ana", activity_id="act_tpw", minutes=30, local_date="2026-11-10", idempotency_key="w2-0"),
    ]
    two_wk_stats = compute_activity_period_stats(tpw, cap_entries, "2026-11-02", "2026-11-15")
    assert two_wk_stats.planned_actions == 6
    assert two_wk_stats.completed_actions == 4  # 3 (capped) + 1 (no rollover)
    assert two_wk_stats.missed_actions == 2
    assert two_wk_stats.adherence_pct == 66.7

    # First-period ceil proration: 3x/wk created on Friday (3 active days Fri..Sun) => ceil(3*3/7) = 2
    tpw_fri = tpw.model_copy(update={"created_local_date": "2026-11-06"})
    fri_stats = compute_activity_period_stats(tpw_fri, [], "2026-11-02", "2026-11-08")
    assert fri_stats.planned_actions == 2

    # 2. every_n_days anchored at cycle_anchor_date (n=3)
    evn = Activity(
        activity_id="act_evn",
        user_id="user_ana",
        title="Mobility",
        kind="yes_no",
        daily_target=1,
        schedule_mode="every_n_days",
        frequency_target=3,
        schedule_days=[],
        cycle_anchor_date="2026-11-01",
        created_local_date="2026-11-01",
    )
    # Cycles over Nov 1..Nov 9: [Nov 1..3], [Nov 4..6], [Nov 7..9] (3 cycles)
    # Log twice in Cycle 1 (Nov 1 & Nov 2 -> capped at 1), skip Cycle 2, minimum in Cycle 3 (Nov 8)
    evn_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_evn", outcome="done", local_date="2026-11-01", idempotency_key="e1"),
        TimeEntry(user_id="user_ana", activity_id="act_evn", outcome="done", local_date="2026-11-02", idempotency_key="e2"),
        TimeEntry(user_id="user_ana", activity_id="act_evn", outcome="minimum", local_date="2026-11-08", idempotency_key="e3"),
    ]
    evn_stats = compute_activity_period_stats(evn, evn_entries, "2026-11-01", "2026-11-09")
    assert evn_stats.planned_actions == 3
    assert evn_stats.completed_actions == 1
    assert evn_stats.minimum_rescued_actions == 1
    assert evn_stats.missed_actions == 1
    assert evn_stats.weighted_completed == 1.5
    assert evn_stats.adherence_pct == 50.0

    # Streak for every_n_days uses "cycles" and credits minimum rescue
    evn_streak_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_evn", outcome="done", local_date="2026-11-01", idempotency_key="es1"),
        TimeEntry(user_id="user_ana", activity_id="act_evn", outcome="minimum", local_date="2026-11-05", idempotency_key="es2"),
        TimeEntry(user_id="user_ana", activity_id="act_evn", outcome="done", local_date="2026-11-09", idempotency_key="es3"),
    ]
    assert compute_activity_streak_detail(evn, evn_streak_entries, "2026-11-09", streak_freezes_available=0) == (3, "cycles")

    # 3. times_per_month across non-leap Feb (28d), leap Feb (29d), and DST months (Mar 2026 / Nov 2026)
    tpm = Activity(
        activity_id="act_tpm",
        user_id="user_ana",
        title="Long Run",
        kind="duration",
        daily_target=60,
        schedule_mode="times_per_month",
        frequency_target=4,
        schedule_days=[],
        created_local_date="2026-02-01",
    )
    # Non-leap Feb 2026 (28 days): 4 logs met
    feb26_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_tpm", minutes=60, local_date=f"2026-02-{d:02d}", idempotency_key=f"fb-{d}")
        for d in (1, 8, 15, 28)
    ]
    feb26_stats = compute_activity_period_stats(tpm, feb26_entries, "2026-02-01", "2026-02-28")
    assert feb26_stats.planned_actions == 4 and feb26_stats.completed_actions == 4 and feb26_stats.adherence_pct == 100.0

    # Leap Feb 2028 (29 days): mid-month creation on Feb 15 (15 active days -> ceil(4*15/29) = 3)
    tpm_leap = tpm.model_copy(update={"created_local_date": "2028-02-15"})
    leap_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_tpm", minutes=60, local_date=d, idempotency_key=f"lp-{d}")
        for d in ("2028-02-16", "2028-02-22", "2028-02-29")
    ]
    leap_stats = compute_activity_period_stats(tpm_leap, leap_entries, "2028-02-01", "2028-02-29")
    assert leap_stats.planned_actions == 3 and leap_stats.completed_actions == 3 and leap_stats.adherence_pct == 100.0

    # DST spring-forward month (March 2026, 31d) + fall-back month (Nov 2026, 30d)
    mar_dst = compute_activity_period_stats(tpm, [], "2026-03-01", "2026-03-31")
    nov_dst = compute_activity_period_stats(tpm, [], "2026-11-01", "2026-11-30")
    assert mar_dst.planned_actions == 4 and nov_dst.planned_actions == 4

    # times_per_week streak uses "weeks"
    tpw_streak_entries = [
        *(TimeEntry(user_id="user_ana", activity_id="act_tpw", minutes=30, local_date=d, idempotency_key=f"ws1-{d}") for d in ("2026-11-02", "2026-11-04", "2026-11-06")),
        *(TimeEntry(user_id="user_ana", activity_id="act_tpw", minutes=30, local_date=d, idempotency_key=f"ws2-{d}") for d in ("2026-11-09", "2026-11-11")),
        TimeEntry(user_id="user_ana", activity_id="act_tpw", minutes=2, outcome="minimum", local_date="2026-11-13", idempotency_key="ws2-min"),
    ]
    assert compute_activity_streak_detail(tpw, tpw_streak_entries, "2026-11-15", streak_freezes_available=0) == (2, "weeks")


def test_all_six_urgency_states_and_today_card_enrichment_with_if_then_surfacing(
    sqlite_repo: StrideRepository,
) -> None:
    # 1. Fixed-days: due_today, not_due, met_window
    fixed = Activity(
        activity_id="act_fix",
        user_id="user_ana",
        title="Read",
        kind="duration",
        daily_target=20,
        schedule_mode="fixed_days",
        schedule_days=[0, 2, 4],  # Mon, Wed, Fri
        created_local_date="2026-11-01",
    )
    assert compute_activity_today_urgency(fixed, [], "2026-11-02").urgency_state == "due_today"  # Mon
    assert compute_activity_today_urgency(fixed, [], "2026-11-03").urgency_state == "not_due"    # Tue
    fix_done = [TimeEntry(user_id="user_ana", activity_id="act_fix", minutes=20, local_date="2026-11-02", idempotency_key="fd1")]
    assert compute_activity_today_urgency(fixed, fix_done, "2026-11-02").urgency_state == "met_window"

    # 2. Flexible times_per_week (3x/wk): flexible_open, urgent_must_do_today, behind_window, met_window
    flex = Activity(
        activity_id="act_flex",
        user_id="user_ana",
        title="Gym",
        kind="duration",
        daily_target=45,
        schedule_mode="times_per_week",
        frequency_target=3,
        schedule_days=[],
        if_then_plans=[IfThenPlan(trigger="If meetings run past 6pm", action="Do 15-min kettlebell circuit at home")],
        created_local_date="2026-11-02",  # Monday
    )
    u_open = compute_activity_today_urgency(flex, [], "2026-11-03")  # Tue: 6 days left, need 3
    assert u_open.urgency_state == "flexible_open"
    assert u_open.unrecoverable_misses == 0 and u_open.days_left_in_window == 6

    u_urgent = compute_activity_today_urgency(flex, [], "2026-11-06")  # Fri: 3 days left (Fri..Sun), need 3
    assert u_urgent.urgency_state == "urgent_must_do_today"
    assert u_urgent.unrecoverable_misses == 0 and u_urgent.days_left_in_window == 3

    u_behind = compute_activity_today_urgency(flex, [], "2026-11-07")  # Sat: 2 days left (Sat..Sun), need 3
    assert u_behind.urgency_state == "behind_window"
    assert u_behind.unrecoverable_misses == 1 and u_behind.days_left_in_window == 2

    flex_met_entries = [
        TimeEntry(user_id="user_ana", activity_id="act_flex", minutes=45, local_date=d, idempotency_key=f"fm-{d}")
        for d in ("2026-11-02", "2026-11-04", "2026-11-05")
    ]
    u_met = compute_activity_today_urgency(flex, flex_met_entries, "2026-11-06")
    assert u_met.urgency_state == "met_window" and u_met.window_done == 3 and u_met.window_target == 3

    # 3. times_per_month leap-year Feb 28 (2 days left) vs non-leap Feb 28 (1 day left)
    tpm = Activity(
        activity_id="act_m",
        user_id="user_ana",
        title="Long Swim",
        kind="yes_no",
        daily_target=1,
        schedule_mode="times_per_month",
        frequency_target=2,
        schedule_days=[],
        created_local_date="2026-02-01",
    )
    assert compute_activity_today_urgency(tpm, [], "2026-02-28").urgency_state == "behind_window"
    assert compute_activity_today_urgency(tpm, [], "2026-02-28").unrecoverable_misses == 1
    assert compute_activity_today_urgency(tpm, [], "2028-02-28").urgency_state == "urgent_must_do_today"
    assert compute_activity_today_urgency(tpm, [], "2028-02-28").days_left_in_window == 2

    # 4. End-to-end TodayActivityCard enrichment (category_id=None, phase_title, surfaced if_then_plans, maturity reps)
    user = sqlite_repo.upsert_user(
        User(user_id="user_ana", email="ana@example.com", name="Ana", timezone="UTC")
    )
    goal = sqlite_repo.upsert_goal(
        user.user_id,
        Goal(
            goal_id="goal_fit",
            user_id=user.user_id,
            title="Build Gym Habit",
            start_date="2026-11-01",
            target_date="2026-12-31",
            phases=[
                GoalPhase(
                    phase_id="phs_lock",
                    title="Habit Lock-In",
                    start_date="2026-11-01",
                    end_date="2026-11-30",
                    sort_order=0,
                    habit_overrides=[
                        PhaseHabitOverride(
                            activity_id="act_flex",
                            daily_target=40,
                            schedule_mode="times_per_week",
                            frequency_target=3,
                            schedule_days=[],
                        )
                    ],
                )
            ],
        ),
    )
    # Category-less activity linked to goal
    sqlite_repo.upsert_activity(
        user.user_id,
        flex.model_copy(update={"goal_id": goal.goal_id, "category_id": None}),
    )

    # On Tue Nov 3 (flexible_open): if_then_plans NOT surfaced
    cards_tue, _ex, _ds, _fd, _sd = compute_today_consistency_bundle(sqlite_repo, user, "2026-11-03")
    assert len(cards_tue) == 1
    c_tue = cards_tue[0]
    assert c_tue.category_id is None
    assert c_tue.phase_title == "Habit Lock-In"
    assert c_tue.daily_target == 40
    assert c_tue.urgency_state == "flexible_open"
    assert c_tue.surfaced_if_then_plans == []
    assert c_tue.streak_unit == "weeks"

    # On Fri Nov 6 (urgent_must_do_today): if_then_plans ARE surfaced!
    cards_fri, _ex, _ds, _fd, _sd = compute_today_consistency_bundle(sqlite_repo, user, "2026-11-06")
    c_fri = cards_fri[0]
    assert c_fri.urgency_state == "urgent_must_do_today"
    assert len(c_fri.surfaced_if_then_plans) == 1
    assert c_fri.surfaced_if_then_plans[0].trigger == "If meetings run past 6pm"


def test_five_measure_kinds_piecewise_marathon_taper_dip_and_ols_eta_edge_cases() -> None:
    # 1. Marathon 4-phase piecewise curve including Taper dip (Peak 65 km/wk -> Taper 35 km/wk)
    marathon = Goal(
        goal_id="goal_hm",
        user_id="user_ana",
        title="Run Half-Marathon",
        start_date="2026-01-01",
        target_date="2026-04-30",
        phases=[
            GoalPhase(phase_id="p1", title="Base", start_date="2026-01-01", end_date="2026-01-31", sort_order=0, metric_targets={"met_vol": 30.0}),
            GoalPhase(phase_id="p2", title="Build", start_date="2026-02-01", end_date="2026-03-15", sort_order=1, metric_targets={"met_vol": 50.0}),
            GoalPhase(phase_id="p3", title="Peak", start_date="2026-03-16", end_date="2026-04-15", sort_order=2, metric_targets={"met_vol": 65.0}),
            GoalPhase(phase_id="p4", title="Taper", start_date="2026-04-16", end_date="2026-04-30", sort_order=3, metric_targets={"met_vol": 35.0}),
        ],
    )
    met_vol = Metric(
        metric_id="met_vol",
        goal_id="goal_hm",
        user_id="user_ana",
        name="Weekly Volume",
        unit="km/wk",
        measure_kind="number",
        direction="increase",
        baseline=15.0,
        target=65.0,
    )
    curve = build_piecewise_expected_curve(marathon, met_vol)
    assert curve == [
        ("2026-01-01", 15.0),
        ("2026-01-31", 30.0),
        ("2026-03-15", 50.0),
        ("2026-04-15", 65.0),
        ("2026-04-30", 35.0),
    ]

    # Peak end -> 65.0; mid-Taper (Apr 22 = 7/15 of taper) -> 65 + (35-65)*(7/15) = 51.0; Taper end -> 35.0
    p_peak = resolve_metric_value_and_pace(marathon, met_vol, [], "2026-04-15")
    p_taper_mid = resolve_metric_value_and_pace(marathon, met_vol, [], "2026-04-22")
    p_taper_end = resolve_metric_value_and_pace(marathon, met_vol, [], "2026-04-30")
    assert p_peak.expected_value_today == 65.0
    assert p_taper_mid.expected_value_today == 51.0
    assert p_taper_end.expected_value_today == 35.0
    assert p_taper_mid.expected_value_today < p_peak.expected_value_today  # explicit downward taper dip!

    # 2. duration_sec (decrease direction: 5K 1800s -> 1500s) + exact OLS ETA projection
    met_5k = Metric(
        metric_id="met_5k",
        goal_id="goal_hm",
        user_id="user_ana",
        name="5K Time",
        unit="sec",
        measure_kind="duration_sec",
        direction="decrease",
        baseline=1800.0,
        target=1500.0,
    )
    ms_5k = [
        Measurement(metric_id="met_5k", goal_id="goal_hm", user_id="user_ana", value=1800.0, local_date="2026-01-01"),
        Measurement(metric_id="met_5k", goal_id="goal_hm", user_id="user_ana", value=1700.0, local_date="2026-01-31"),
        Measurement(metric_id="met_5k", goal_id="goal_hm", user_id="user_ana", value=1600.0, local_date="2026-03-02"),
    ]
    res_5k = resolve_metric_value_and_pace(marathon, met_5k, ms_5k, "2026-03-02")
    assert res_5k.actual_progress_pct == 66.7
    assert res_5k.projected_completion_date == "2026-04-01"  # -100s every 30d -> 1500s at +90d = Apr 1
    assert res_5k.is_moving_toward_target is True
    assert res_5k.required_weekly_rate is not None and res_5k.required_weekly_rate > 0.0

    # 3. ordinal (CEFR A1..C2)
    lang_goal = Goal(goal_id="goal_es", user_id="user_ana", title="Spanish B1", start_date="2026-01-01", target_date="2026-07-01")
    met_ord = Metric(
        metric_id="met_cefr",
        goal_id="goal_es",
        user_id="user_ana",
        name="CEFR Level",
        unit="level",
        measure_kind="ordinal",
        direction="increase",
        baseline=0.0,
        target=2.0,
        ordinal_labels=["A1", "A2", "B1", "B2", "C1", "C2"],
    )
    ms_ord = [Measurement(metric_id="met_cefr", goal_id="goal_es", user_id="user_ana", value=1.0, local_date="2026-03-01")]
    res_ord = resolve_metric_value_and_pace(lang_goal, met_ord, ms_ord, "2026-04-01")
    assert res_ord.actual_progress_pct == 50.0
    assert res_ord.is_moving_toward_target is True

    # 4. milestone (0 -> 4 certifications/exams)
    met_ms = Metric(
        metric_id="met_proj",
        goal_id="goal_es",
        user_id="user_ana",
        name="Portfolio Projects",
        unit="projects",
        measure_kind="milestone",
        direction="increase",
        baseline=0.0,
        target=4.0,
    )
    res_ms = resolve_metric_value_and_pace(
        lang_goal,
        met_ms,
        [Measurement(metric_id="met_proj", goal_id="goal_es", user_id="user_ana", value=4.0, local_date="2026-04-01")],
        "2026-04-01",
    )
    assert res_ms.actual_progress_pct == 100.0
    assert res_ms.projected_completion_date is None  # already achieved

    # 5. cumulative across all 4 cumulative_source_field modes from HabitMonthRollup
    rollups = [
        _make_rollup(
            "act_study",
            "2026-03",
            {
                "2026-03-01": HabitDaySummary(local_date="2026-03-01", logged_minutes=90, logged_count=15, is_met=True, entry_count=1),
                "2026-03-08": HabitDaySummary(local_date="2026-03-08", logged_minutes=150, logged_count=25, is_met=True, entry_count=1),
                "2026-03-15": HabitDaySummary(local_date="2026-03-15", logged_minutes=60, logged_count=10, has_minimum=True, is_met=False, entry_count=1),
            },
        )
    ]
    for src_field, target_val, expected_val in (
        ("minutes", 600.0, 300.0),
        ("hours", 10.0, 5.0),
        ("count", 100.0, 50.0),
        ("sessions", 6.0, 3.0),
    ):
        met_cum = Metric(
            metric_id=f"met_cum_{src_field}",
            goal_id="goal_es",
            user_id="user_ana",
            name=f"Cumulative {src_field}",
            unit=src_field,
            measure_kind="cumulative",
            direction="increase",
            baseline=0.0,
            target=target_val,
            source_activity_ids=["act_study"],
            cumulative_source_field=src_field,  # type: ignore[arg-type]
        )
        res_cum = resolve_metric_value_and_pace(
            lang_goal, met_cum, [], "2026-03-20", month_rollups_or_entries=rollups
        )
        assert res_cum.current_value == expected_val
        assert res_cum.actual_progress_pct == 50.0
        assert res_cum.projected_completion_date is not None

    # 6. OLS ETA edge cases (E05) + no target_date fallback
    open_goal = Goal(goal_id="goal_open", user_id="user_ana", title="Open Ended", start_date="2026-01-01", target_date=None)
    met_open = Metric(metric_id="met_o", goal_id="goal_open", user_id="user_ana", name="Weight", unit="kg", direction="decrease", baseline=80.0, target=70.0)
    # 0 points & no target_date
    r0 = resolve_metric_value_and_pace(open_goal, met_open, [], "2026-02-01")
    assert r0.expected_value_today is None and r0.pace_delta_pct is None and r0.projected_completion_date is None and r0.required_weekly_rate is None
    # 1 point
    r1 = resolve_metric_value_and_pace(open_goal, met_open, [Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=78.0, local_date="2026-01-10")], "2026-02-01")
    assert r1.projected_completion_date is None
    # Same-day measurements (var(x) == 0)
    r_same = resolve_metric_value_and_pace(
        open_goal,
        met_open,
        [
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=79.0, local_date="2026-01-10"),
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=78.0, local_date="2026-01-10"),
        ],
        "2026-02-01",
    )
    assert r_same.projected_completion_date is None
    # Flat slope
    r_flat = resolve_metric_value_and_pace(
        open_goal,
        met_open,
        [
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=79.0, local_date="2026-01-10"),
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=79.0, local_date="2026-01-24"),
        ],
        "2026-02-01",
    )
    assert r_flat.projected_completion_date is None and r_flat.is_moving_toward_target is False
    # Wrong-direction slope (weight going UP on a decrease metric)
    r_wrong = resolve_metric_value_and_pace(
        open_goal,
        met_open,
        [
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=79.0, local_date="2026-01-10"),
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=81.0, local_date="2026-01-24"),
        ],
        "2026-02-01",
    )
    assert r_wrong.projected_completion_date is None and r_wrong.is_moving_toward_target is False
    # Tiny slope date overflow (> 9999-12-31)
    r_overflow = resolve_metric_value_and_pace(
        open_goal,
        met_open,
        [
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=80.0, local_date="2026-01-01"),
            Measurement(metric_id="met_o", goal_id="goal_open", user_id="user_ana", value=79.999999, local_date="2026-01-31"),
        ],
        "2026-02-01",
    )
    assert r_overflow.projected_completion_date is None


def test_objective_execution_audit_hotspots_overdue_tasks_and_phase_transition_warning() -> None:
    goal = Goal(
        goal_id="goal_hm",
        user_id="user_ana",
        title="Half-Marathon",
        start_date="2026-02-01",
        target_date="2026-04-30",
        phases=[
            GoalPhase(phase_id="p1", title="Base", start_date="2026-02-01", end_date="2026-02-28", sort_order=0),
            GoalPhase(phase_id="p2", title="Build", start_date="2026-03-01", end_date="2026-03-31", sort_order=1),
        ],
    )
    act = Activity(
        activity_id="act_run",
        user_id="user_ana",
        goal_id="goal_hm",
        title="Run",
        kind="duration",
        daily_target=30,
        schedule_mode="fixed_days",
        schedule_days=[0, 2, 4],  # Mon, Wed, Fri
        created_local_date="2026-02-01",
    )
    tasks = [
        Task(task_id="tsk_done", user_id="user_ana", goal_id="goal_hm", title="Buy shoes", status="done", planned_date="2026-02-24", completed_local_date="2026-02-24"),
        Task(task_id="tsk_over", user_id="user_ana", goal_id="goal_hm", title="Register for race", status="todo", due_date="2026-02-27", planned_date="2026-02-27"),
    ]
    # Window Feb 23..Mar 1 (Mon..Sun), evaluated on Mar 2 (entering Build phase!)
    # Habit due Mon Feb 23 (done), Wed Feb 25 (missed), Fri Feb 27 (missed) -> 1/3 habits + 1 done task + 1 overdue task = 2/5 = 40% (< 70%)
    entries = [
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-23", idempotency_key="a1"),
    ]
    audit = compute_objective_execution_audit(
        goal,
        [act],
        entries,
        tasks,
        "2026-02-23",
        "2026-03-01",
        as_of_date="2026-03-02",
        adherence_cutoff_pct=70,
    )
    assert audit.planned_actions == 5
    assert audit.completed_actions == 2
    assert audit.missed_actions == 3
    assert audit.adherence_pct == 40.0
    assert len(audit.overdue_tasks) == 1 and audit.overdue_tasks[0].task_id == "tsk_over"
    assert audit.active_phase is not None and audit.active_phase.phase_id == "p2"
    assert audit.phase_transition_warning is True
    assert len(audit.weekday_miss_hotspots) >= 1
    assert any(h.weekday == 4 for h in audit.weekday_miss_hotspots)  # Friday misses

    # If adherence >= 70%, phase_transition_warning is False
    entries_high = [
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-23", idempotency_key="h1"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-25", idempotency_key="h2"),
        TimeEntry(user_id="user_ana", activity_id="act_run", minutes=30, local_date="2026-02-27", idempotency_key="h3"),
    ]
    audit_high = compute_objective_execution_audit(
        goal,
        [act],
        entries_high,
        [tasks[0]],
        "2026-02-23",
        "2026-03-01",
        as_of_date="2026-03-02",
        adherence_cutoff_pct=70,
    )
    assert audit_high.adherence_pct == 100.0
    assert audit_high.phase_transition_warning is False


def test_exhaustive_2x2_verdict_sweep_all_8_states_tones_and_zero_book_jargon() -> None:
    goal = Goal(
        goal_id="goal_sweep",
        user_id="user_ana",
        title="Lose 6 kg",
        start_date="2026-10-01",
        target_date="2027-01-01",
        expected_lag_days=14,
    )
    cfg = AppConfig(app_env="test", diag_adherence_cutoff_pct=70, diag_on_pace_tolerance_pct=-10)

    def _audit(adherence: float, *, planned: int = 10, active_days: int = 21) -> ObjectiveExecutionAudit:
        done = round_half_up(planned * adherence / 100.0)
        return ObjectiveExecutionAudit(
            goal_id=goal.goal_id,
            window_start_date="2026-11-01",
            window_end_date="2026-11-21",
            planned_actions=planned,
            completed_actions=done,
            minimum_rescued_actions=0,
            missed_actions=max(0, planned - done),
            left_actions=0,
            weighted_completed=float(done),
            adherence_pct=adherence,
            habit_breakdowns=[],
            overdue_tasks=[],
            active_phase=None,
            phase_transition_warning=False,
            weekday_miss_hotspots=[],
            active_days=active_days,
        )

    def _pace(pace_delta: float, *, actual: float = 40.0, moving: bool = True) -> MetricPaceResolution:
        return MetricPaceResolution(
            metric_id="met_wt",
            metric_name="Weight",
            measure_kind="number",
            unit="kg",
            current_value=72.0,
            expected_value_today=71.0,
            actual_progress_pct=actual,
            expected_progress_pct=max(0.0, min(100.0, actual - pace_delta)),
            pace_delta_pct=pace_delta,
            required_weekly_rate=0.5,
            projected_completion_date="2026-12-20" if moving else None,
            slope_per_week=-0.5 if moving else 0.0,
            is_moving_toward_target=moving,
            expected_curve=[],
        )

    # Exhaustive sweep: adherence 0..100 x pace_delta -100..+100 x moving (False/True) = 40,602 combinations!
    seen_in_sweep: set[str] = set()
    for adherence in range(101):
        aud = _audit(float(adherence))
        for pace_delta in range(-100, 101):
            for moving in (True, False):
                diag = compute_objective_verdict(
                    goal,
                    aud,
                    [_pace(float(pace_delta), moving=moving)],
                    checkpoints_count=2,
                    tone="balanced",
                    config=cfg,
                )
                assert diag.verdict in _ALL_8_VERDICTS
                seen_in_sweep.add(diag.verdict)
                if adherence >= 70:
                    if moving:
                        assert diag.verdict == (
                            "working_on_track" if pace_delta >= -10 else "working_behind_pace"
                        )
                    else:
                        assert diag.verdict == "plan_adjustment_needed"
                else:
                    assert diag.verdict == (
                        "ahead_despite_gaps" if pace_delta >= -10 else "execution_gap"
                    )

    # Verify the remaining 3 states (achieved, getting_started, plateau_early) and boundary thresholds
    cases: dict[DiagnosticVerdictType, tuple[Goal, ObjectiveExecutionAudit, list[MetricPaceResolution], int]] = {
        "achieved": (goal, _audit(90.0), [_pace(10.0, actual=100.0, moving=True)], 2),
        "getting_started": (goal, _audit(100.0, planned=2, active_days=3), [_pace(0.0, actual=10.0)], 0),
        "working_on_track": (goal, _audit(70.0), [_pace(-10.0, actual=40.0, moving=True)], 2),
        "working_behind_pace": (goal, _audit(70.0), [_pace(-11.0, actual=30.0, moving=True)], 2),
        "plateau_early": (goal, _audit(80.0, active_days=10), [_pace(-20.0, actual=0.0, moving=False)], 1),
        "plan_adjustment_needed": (goal, _audit(80.0, active_days=21), [_pace(-20.0, actual=0.0, moving=False)], 2),
        "ahead_despite_gaps": (goal, _audit(69.0), [_pace(-10.0, actual=50.0, moving=True)], 2),
        "execution_gap": (goal, _audit(69.0), [_pace(-11.0, actual=20.0, moving=False)], 2),
    }
    assert set(cases.keys()) == _ALL_8_VERDICTS
    assert seen_in_sweep == {
        "working_on_track",
        "working_behind_pace",
        "plan_adjustment_needed",
        "ahead_despite_gaps",
        "execution_gap",
    }

    # Check plateau_early when active_days >= lag_days yet checkpoints_count < 2
    diag_few_cp = compute_objective_verdict(
        goal,
        _audit(85.0, active_days=30),
        [_pace(-15.0, actual=0.0, moving=False)],
        checkpoints_count=1,
        config=cfg,
    )
    assert diag_few_cp.verdict == "plateau_early"

    # Check custom AppConfig cutoff override (e.g., 80% cutoff, -5% tolerance)
    strict_cfg = AppConfig(app_env="test", diag_adherence_cutoff_pct=80, diag_on_pace_tolerance_pct=-5)
    assert compute_objective_verdict(goal, _audit(75.0), [_pace(-10.0, moving=True)], checkpoints_count=2, config=strict_cfg).verdict == "execution_gap"
    assert compute_objective_verdict(goal, _audit(80.0), [_pace(-6.0, moving=True)], checkpoints_count=2, config=strict_cfg).verdict == "working_behind_pace"

    # Tone parity + zero third-party book/author jargon across all 8 verdicts x 3 tones
    tones: tuple[ToneType, ...] = ("supportive", "balanced", "direct")
    for expected_verdict, (g_case, aud_case, paces_case, cp_cnt) in cases.items():
        outputs = {}
        for tone in tones:
            diag = compute_objective_verdict(
                g_case,
                aud_case,
                paces_case,
                checkpoints_count=cp_cnt,
                tone=tone,
                config=cfg,
            )
            assert diag.verdict == expected_verdict
            assert diag.headline == diag.label
            full_text = f"{diag.headline} {diag.summary}"
            assert _BANNED_JARGON_RE.search(full_text) is None, f"Banned jargon in {expected_verdict}/{tone}: {full_text}"
            outputs[tone] = full_text

        assert len(set(outputs.values())) == 3, f"Tones must be distinct for {expected_verdict}"
        assert (
            _num_tokens(outputs["supportive"])
            == _num_tokens(outputs["balanced"])
            == _num_tokens(outputs["direct"])
        ), f"Numeric tokens diverged across tones for {expected_verdict}: {outputs}"


def test_today_execution_reality_drift_alert_recovery_and_next_best_action_priority() -> None:
    user = User(
        user_id="user_ana",
        email="ana@example.com",
        name="Ana",
        drift_alert_threshold_pct=60,
    )
    # 1. Cold start guard: 0 planned actions -> drift_alert_active is False
    cold = compute_today_execution_reality(user, [], [], [], [], "2026-11-18")
    assert cold.planned_actions == 0
    assert cold.drift_alert_active is False
    assert cold.recovery_recommended is False
    assert cold.next_best_action is None

    # 2. Weekly Mon..Sun reality on Fri 2026-11-20 with drift (< 60%) and priority verification
    goal_due = Goal(
        goal_id="goal_1",
        user_id="user_ana",
        title="Spanish B1",
        start_date="2026-11-01",
        next_checkpoint_date="2026-11-19",  # due!
    )
    urgent_flex = Activity(
        activity_id="act_u",
        user_id="user_ana",
        goal_id="goal_1",
        title="Conversation Practice",
        kind="duration",
        daily_target=30,
        schedule_mode="times_per_week",
        frequency_target=3,
        schedule_days=[],
        created_local_date="2026-11-16",
    )
    at_risk_fixed = Activity(
        activity_id="act_r",
        user_id="user_ana",
        goal_id="goal_1",
        title="Flashcards",
        kind="yes_no",
        daily_target=1,
        schedule_mode="fixed_days",
        schedule_days=[0, 1, 2, 3, 4],  # missed Mon..Thu -> at_risk on Fri!
        created_local_date="2026-11-16",
    )
    overdue_task = Task(
        task_id="tsk_o",
        user_id="user_ana",
        goal_id="goal_1",
        title="Book tutor",
        due_date="2026-11-18",
        planned_date="2026-11-18",
    )
    entries = [
        # 1 full on Mon, 1 minimum on Tue -> Mon done, Tue 2-min, Wed missed, Thu missed + 1 overdue task
        TimeEntry(user_id="user_ana", activity_id="act_r", outcome="done", local_date="2026-11-16", idempotency_key="r1"),
        TimeEntry(user_id="user_ana", activity_id="act_r", outcome="minimum", local_date="2026-11-17", idempotency_key="r2"),
    ]

    # Priority 1: Due checkpoint wins over everything
    r_p1 = compute_today_execution_reality(
        user, [goal_due], [urgent_flex, at_risk_fixed], entries, [overdue_task], "2026-11-20"
    )
    assert r_p1.done_actions == 1
    assert r_p1.minimum_rescued_actions == 1
    assert r_p1.missed_actions == 3  # Wed + Thu flashcards + overdue task
    assert r_p1.remaining_actions == 4  # 3 urgent_flex (Fri..Sun) + Fri flashcards
    assert r_p1.planned_actions == 9
    assert r_p1.adherence_pct == 30.0  # (1.0 + 0.5) / 5 = 30.0%
    assert r_p1.drift_alert is True and r_p1.drift_alert_active is True
    assert r_p1.recovery_recommended is True
    assert r_p1.next_best_action is not None and r_p1.next_best_action["kind"] == "checkpoint"

    # Priority 2: Without due checkpoint, urgent flexible habit wins
    goal_not_due = goal_due.model_copy(update={"next_checkpoint_date": "2026-11-25"})
    r_p2 = compute_today_execution_reality(
        user, [goal_not_due], [urgent_flex, at_risk_fixed], entries, [overdue_task], "2026-11-20"
    )
    assert r_p2.next_best_action is not None and r_p2.next_best_action["target_id"] == "act_u"

    # Priority 3: Without urgent flexible habit, at-risk habit wins
    r_p3 = compute_today_execution_reality(
        user, [goal_not_due], [at_risk_fixed], entries, [overdue_task], "2026-11-20"
    )
    assert r_p3.next_best_action is not None and r_p3.next_best_action["target_id"] == "act_r"

    # Priority 4: Without at-risk habit, overdue milestone task wins
    r_p4 = compute_today_execution_reality(
        user, [goal_not_due], [], [], [overdue_task], "2026-11-20"
    )
    assert r_p4.next_best_action is not None and r_p4.next_best_action["target_id"] == "tsk_o"

    # Priority 5: Normal due habit when no checkpoint/urgent/at-risk/overdue exists
    fresh_due = Activity(
        activity_id="act_fresh",
        user_id="user_ana",
        title="Morning Walk",
        kind="yes_no",
        daily_target=1,
        schedule_days=[4],  # Friday
        created_local_date="2026-11-20",
    )
    r_p5 = compute_today_execution_reality(
        user, [goal_not_due], [fresh_due], [], [], "2026-11-20"
    )
    assert r_p5.next_best_action is not None and r_p5.next_best_action["target_id"] == "act_fresh"

    # Active recovery suppresses recovery_recommended while reporting recovery_active=True
    rec_act = at_risk_fixed.model_copy(update={"habit_state": "recovery", "recovery_until_date": "2026-11-22"})
    r_rec = compute_today_execution_reality(
        user, [goal_not_due], [rec_act], entries, [overdue_task], "2026-11-20"
    )
    assert r_rec.recovery_active is True
    assert r_rec.recovery_recommended is False


def test_discipline_score_rollup_backed_phase_aware_and_skips_paused() -> None:
    phases = [
        GoalPhase(
            phase_id="p_mar",
            title="March Build",
            start_date="2026-03-01",
            end_date="2026-03-31",
            sort_order=0,
            habit_overrides=[
                PhaseHabitOverride(
                    activity_id="act_a",
                    daily_target=50,
                    schedule_mode="fixed_days",
                    schedule_days=[0, 1, 2, 3, 4, 5, 6],
                )
            ],
        )
    ]
    act_a = Activity(
        activity_id="act_a",
        user_id="user_ana",
        goal_id="goal_1",
        title="Run",
        kind="duration",
        daily_target=30,
        schedule_days=[0, 1, 2, 3, 4, 5, 6],
        created_local_date="2026-03-01",
    )
    act_paused = Activity(
        activity_id="act_p",
        user_id="user_ana",
        title="Paused Piano",
        kind="duration",
        daily_target=60,
        habit_state="paused",
        created_local_date="2026-03-01",
    )
    days = {
        (date(2026, 3, 1) + timedelta(days=i)).isoformat(): HabitDaySummary(
            local_date=(date(2026, 3, 1) + timedelta(days=i)).isoformat(),
            logged_minutes=50,
            is_met=True,
            entry_count=1,
        )
        for i in range(7)
    }
    rollup = _make_rollup("act_a", "2026-03", days)
    score, disp = compute_discipline_score(
        [act_a, act_paused],
        [],
        "2026-03-07",
        month_rollups=[rollup],
        goal_phases_by_goal={"goal_1": phases},
    )
    assert score == 100
    assert disp.total_weight == 50  # uses active phase's 50m weight, paused habit excluded!
    assert len(disp.terms) == 1 and disp.terms[0].activity_id == "act_a"
