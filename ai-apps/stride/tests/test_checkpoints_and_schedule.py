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
"""Phase 3 tests for atomic Objective Plans, phase extensions, idempotent Checkpoints, and Check-ins/Schedule service."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from stride.clock import FixedClock
from stride.models import (
    Activity,
    ActivityUpsertRequest,
    Category,
    CheckpointAdjustmentInput,
    CheckpointCreateRequest,
    CheckpointMeasurementInput,
    DraftPhaseHabitOverride,
    DraftPhaseMetricTarget,
    GoalDraftHabit,
    GoalDraftMetric,
    GoalDraftPhase,
    GoalDraftPlan,
    GoalDraftTask,
    GoalPhase,
    IfThenPlan,
    PhaseHabitOverride,
    Task,
    TimeEntry,
    User,
    WeeklyReviewRequest,
)
from stride.services.consistency_service import (
    compute_activity_period_stats,
    resolve_effective_habit_spec,
)
from stride.services.goals_service import (
    GoalsValidationError,
    compute_next_checkpoint_date,
    create_objective_plan,
    extend_goal_phase,
    list_due_checkpoints,
    prepare_checkpoint_preview,
    submit_checkpoint,
)
from stride.services.goals_service import (
    ResourceNotFoundError as GoalsNotFoundError,
)
from stride.services.schedule_service import (
    CHECK_ACTIVITY_WEIGHT_MINUTES,
    ScheduleValidationError,
    build_checkins_response,
    compute_weekly_capacity_summary,
    submit_weekly_review_v2,
    upsert_planned_activity,
    weekly_commitment_minutes,
)
from stride.services.schedule_service import (
    ResourceNotFoundError as ScheduleNotFoundError,
)
from stride.storage.base import StrideRepository


def _seed_user(
    repo: StrideRepository,
    *,
    user_id: str = "user_ana",
    email: str = "ana@example.com",
    name: str = "Ana",
    weekly_capacity_hours: float | None = 15.0,
    drift_alert_threshold_pct: int = 60,
) -> User:
    return repo.upsert_user(
        User(
            user_id=user_id,
            email=email,
            name=name,
            timezone="UTC",
            weekly_capacity_hours=weekly_capacity_hours,
            drift_alert_threshold_pct=drift_alert_threshold_pct,
        )
    )


def _record_log(
    repo: StrideRepository,
    user_id: str,
    activity_id: str,
    local_date: str,
    *,
    minutes: int = 0,
    count_value: int = 0,
    outcome: str = "done",
    key: str,
) -> None:
    repo.record_time_entry(
        user_id,
        TimeEntry(
            user_id=user_id,
            activity_id=activity_id,
            category_id=None,
            minutes=minutes,
            count_value=count_value,
            outcome=outcome,  # type: ignore[arg-type]
            local_date=local_date,
            idempotency_key=key,
        ),
    )


# ---------------------------------------------------------------------------
# 1. Atomic create_objective_plan & Zero-Partial-Write Rollback (SQLite + Firestore)
# ---------------------------------------------------------------------------


def test_create_objective_plan_atomic_commit_mapping_and_full_rollback_parity(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T09:00:00Z")  # Monday
    ana = _seed_user(repo)
    bob = _seed_user(repo, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_cat = repo.upsert_category(
        bob.user_id,
        Category(category_id="cat_bob_only", user_id=bob.user_id, name="Bob Cat", color="#112233"),
    )

    # 1. Foreign category_id -> ResourceNotFoundError (404) & ZERO writes
    with pytest.raises(GoalsNotFoundError):
        create_objective_plan(
            repo,
            clock,
            ana,
            GoalDraftPlan(
                title="Foreign Category Goal",
                category_id=bob_cat.category_id,
                metrics=[
                    GoalDraftMetric(name="M1", unit="u", direction="increase", baseline=0, target=10)
                ],
                habits=[GoalDraftHabit(title="H1", daily_target=30)],
            ),
        )
    assert repo.list_goals(ana.user_id, include_archived=True) == []
    assert repo.list_metrics(ana.user_id) == []
    assert repo.list_activities(ana.user_id, include_archived=True) == []
    assert repo.list_tasks(ana.user_id) == []

    # 2. Nested validation errors (unknown metric_name in phase, unknown habit_title in phase, overlapping phases) -> ZERO writes!
    bad_plans = [
        GoalDraftPlan(
            title="Bad Phase Metric Ref",
            start_date="2026-11-02",
            metrics=[GoalDraftMetric(name="Weight", unit="kg", direction="decrease", baseline=80, target=74)],
            phases=[
                GoalDraftPhase(
                    title="P1",
                    duration_weeks=2,
                    metric_targets=[DraftPhaseMetricTarget(metric_name="Nonexistent Metric", target_value=77)],
                )
            ],
        ),
        GoalDraftPlan(
            title="Bad Phase Habit Ref",
            start_date="2026-11-02",
            metrics=[GoalDraftMetric(name="Weight", unit="kg", direction="decrease", baseline=80, target=74)],
            phases=[
                GoalDraftPhase(
                    title="P1",
                    duration_weeks=2,
                    habit_overrides=[DraftPhaseHabitOverride(habit_title="Missing Habit", daily_target=20)],
                )
            ],
            habits=[GoalDraftHabit(title="Walk", daily_target=30)],
        ),
        GoalDraftPlan(
            title="Overlapping Phases",
            start_date="2026-11-02",
            metrics=[GoalDraftMetric(name="Weight", unit="kg", direction="decrease", baseline=80, target=74)],
            phases=[
                GoalDraftPhase(title="P1", start_date="2026-11-02", end_date="2026-11-20"),
                GoalDraftPhase(title="P2", start_date="2026-11-15", end_date="2026-12-01"),
            ],
        ),
    ]
    for bad_plan in bad_plans:
        with pytest.raises(GoalsValidationError):
            create_objective_plan(repo, clock, ana, bad_plan)
    assert repo.list_goals(ana.user_id, include_archived=True) == []
    assert repo.list_metrics(ana.user_id) == []
    assert repo.list_activities(ana.user_id, include_archived=True) == []
    assert repo.list_tasks(ana.user_id) == []

    # 3. Valid full multi-phase Objective Plan with metric_targets, habit_overrides (by title & ID), cumulative metric, every_n_days anchor, and tasks
    plan = GoalDraftPlan(
        title="Half Marathon Ready",
        why="Build durable aerobic fitness",
        identity_statement="I am a steady endurance runner",
        start_date="2026-11-02",
        target_date="2026-12-27",
        visibility="household",
        checkpoint_cadence="weekly",
        checkpoint_weekday=6,
        metrics=[
            GoalDraftMetric(
                metric_id="m_pace",
                name="5K Time",
                unit="sec",
                measure_kind="duration_sec",
                direction="decrease",
                baseline=1800.0,
                target=1500.0,
            ),
            GoalDraftMetric(
                name="Total Run Minutes",
                unit="min",
                measure_kind="cumulative",
                direction="increase",
                baseline=0.0,
                target=600.0,
                source_activity_titles=["Easy Run"],
                cumulative_source_field="minutes",
            ),
        ],
        phases=[
            GoalDraftPhase(
                phase_id="p_base",
                title="Base",
                duration_weeks=4,
                metric_targets=[DraftPhaseMetricTarget(metric_name="5K Time", target_value=1680.0)],
                habit_overrides=[
                    DraftPhaseHabitOverride(habit_title="Easy Run", daily_target=30, schedule_mode="times_per_week", frequency_target=3, schedule_days=[]),
                ],
            ),
            GoalDraftPhase(
                phase_id="p_build",
                title="Build",
                duration_weeks=4,
                metric_targets=[DraftPhaseMetricTarget(metric_name="m_pace", target_value=1560.0)],
                habit_overrides=[
                    DraftPhaseHabitOverride(activity_id="h_run", daily_target=45, schedule_mode="times_per_week", frequency_target=4, schedule_days=[]),
                ],
            ),
        ],
        habits=[
            GoalDraftHabit(
                activity_id="h_run",
                title="Easy Run",
                kind="duration",
                daily_target=35,
                schedule_mode="times_per_week",
                frequency_target=3,
                schedule_days=[],
                minimum_version="10-min easy jog",
                if_then_plans=[IfThenPlan(trigger="If raining", action="Run on treadmill")],
            ),
            GoalDraftHabit(
                title="Strength Mobility",
                kind="duration",
                daily_target=20,
                schedule_mode="every_n_days",
                frequency_target=2,
                schedule_days=[],
            ),
        ],
        tasks=[
            GoalDraftTask(title="Buy running shoes", due_offset_days=3, phase_id="p_base", estimated_minutes=45),
            GoalDraftTask(title="Run 10K tune-up", due_offset_days=35, phase_label="Build", estimated_minutes=60),
        ],
    )
    committed = create_objective_plan(repo, clock, ana, plan)

    assert committed.goal.goal_id.startswith("goal_")
    assert committed.goal.next_checkpoint_date == "2026-11-08"  # Monday Nov 2 -> Sunday Nov 8!
    assert len(committed.goal.phases) == 2
    p_base, p_build = committed.goal.phases
    assert p_base.phase_id.startswith("ph_")
    assert p_base.start_date == "2026-11-02" and p_base.end_date == "2026-11-29"
    assert p_build.start_date == "2026-11-30" and p_build.end_date == "2026-12-27"

    met_5k = committed.metrics[0]
    met_cum = committed.metrics[1]
    act_run = committed.activities[0]
    act_mob = committed.activities[1]
    assert met_5k.metric_id.startswith("met_")
    assert act_run.activity_id.startswith("act_")
    assert met_cum.source_activity_ids == [act_run.activity_id]

    # Phase metric_targets & habit_overrides resolved to generated IDs
    assert p_base.metric_targets == {met_5k.metric_id: 1680.0}
    assert p_build.metric_targets == {met_5k.metric_id: 1560.0}
    assert p_base.habit_overrides[0].activity_id == act_run.activity_id
    assert p_build.habit_overrides[0].activity_id == act_run.activity_id

    # Initial FrequencyRule matches Phase 1 spec during Base AND automatically switches during Build!
    assert len(act_run.frequency_history) == 1
    assert act_run.frequency_history[0].effective_date == "2026-11-02"
    assert resolve_effective_habit_spec(act_run, committed.goal.phases, "2026-11-10").daily_target == 30
    assert resolve_effective_habit_spec(act_run, committed.goal.phases, "2026-11-10").frequency_target == 3
    assert resolve_effective_habit_spec(act_run, committed.goal.phases, "2026-12-05").daily_target == 45
    assert resolve_effective_habit_spec(act_run, committed.goal.phases, "2026-12-05").frequency_target == 4

    # every_n_days habit initialized with cycle_anchor_date == start_date
    assert act_mob.cycle_anchor_date == "2026-11-02"

    # Tasks resolved phase_id, phase_label, and due_offset_days
    assert committed.tasks[0].task_id.startswith("tsk_")
    assert committed.tasks[0].phase_id == p_base.phase_id
    assert committed.tasks[0].phase_label == "Base"
    assert committed.tasks[0].due_date == "2026-11-05"
    assert committed.tasks[1].phase_id == p_build.phase_id
    assert committed.tasks[1].phase_label == "Build"
    assert committed.tasks[1].due_date == "2026-12-07"
    assert committed.weekly_capacity is not None
    assert committed.weekly_capacity.task_minutes == 45


# ---------------------------------------------------------------------------
# 2. extend_goal_phase (Active/Future Shift, Immutable History, 422/404 Guards)
# ---------------------------------------------------------------------------


def test_extend_goal_phase_shifts_active_and_future_preserves_history_and_rejects_completed(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T09:00:00Z")
    ana = _seed_user(repo)
    bob = _seed_user(repo, user_id="user_bob", email="bob@example.com", name="Bob")

    committed = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Marathon Progression",
            start_date="2026-11-02",
            target_date="2027-01-24",
            metrics=[GoalDraftMetric(name="Long Run", unit="km", direction="increase", baseline=10, target=32)],
            phases=[
                GoalDraftPhase(
                    title="Base",
                    start_date="2026-11-02",
                    end_date="2026-11-29",
                    metric_targets=[DraftPhaseMetricTarget(metric_name="Long Run", target_value=16)],
                    habit_overrides=[DraftPhaseHabitOverride(habit_title="Run", daily_target=35)],
                ),
                GoalDraftPhase(
                    title="Build",
                    start_date="2026-11-30",
                    end_date="2026-12-27",
                    metric_targets=[DraftPhaseMetricTarget(metric_name="Long Run", target_value=26)],
                    habit_overrides=[DraftPhaseHabitOverride(habit_title="Run", daily_target=55)],
                ),
                GoalDraftPhase(
                    title="Peak",
                    start_date="2026-12-28",
                    end_date="2027-01-24",
                    metric_targets=[DraftPhaseMetricTarget(metric_name="Long Run", target_value=32)],
                    habit_overrides=[DraftPhaseHabitOverride(habit_title="Run", daily_target=65)],
                ),
            ],
            habits=[GoalDraftHabit(title="Run", kind="duration", daily_target=35)],
        ),
    )
    goal_id = committed.goal.goal_id
    p_base, p_build, _p_peak = committed.goal.phases
    base_snapshot = p_base.model_dump()

    # Move clock into Phase 2 ("Build": 2026-12-10), so Phase 1 ("Base") is completed historical!
    clock.set_utc("2026-12-10T09:00:00Z")

    # Extending completed Phase 1 -> GoalsValidationError (422)
    with pytest.raises(GoalsValidationError):
        extend_goal_phase(repo, clock, ana, goal_id, p_base.phase_id, 7)

    # Invalid extra_days (0, 91, True) -> GoalsValidationError (422)
    for bad_days in (0, -7, 91, True):
        with pytest.raises(GoalsValidationError):
            extend_goal_phase(repo, clock, ana, goal_id, p_build.phase_id, bad_days)  # type: ignore[arg-type]

    # Unknown phase or foreign user -> ResourceNotFoundError (404)
    with pytest.raises(GoalsNotFoundError):
        extend_goal_phase(repo, clock, ana, goal_id, "ph_missing", 7)
    with pytest.raises(GoalsNotFoundError):
        extend_goal_phase(repo, clock, bob, goal_id, p_build.phase_id, 7)

    # Extend active Phase 2 ("Build") by +7 days with shift_target_date=False
    ext1 = extend_goal_phase(
        repo, clock, ana, goal_id, p_build.phase_id, 7, shift_target_date=False
    )
    assert ext1.phases[0].model_dump() == base_snapshot  # Completed Phase 1 byte-identical!
    assert ext1.phases[1].start_date == "2026-11-30"
    assert ext1.phases[1].end_date == "2027-01-03"  # +7d from 2026-12-27
    assert ext1.phases[2].start_date == "2027-01-04"  # +7d from 2026-12-28
    assert ext1.phases[2].end_date == "2027-01-31"  # +7d from 2027-01-24
    assert ext1.target_date == "2027-01-24"  # Unchanged when shift_target_date=False

    # Extend again by +14 days with shift_target_date=True
    ext2 = extend_goal_phase(
        repo, clock, ana, goal_id, p_build.phase_id, 14, shift_target_date=True
    )
    assert ext2.phases[0].model_dump() == base_snapshot  # Still byte-identical!
    assert ext2.phases[1].end_date == "2027-01-17"
    assert ext2.phases[2].start_date == "2027-01-18"
    assert ext2.phases[2].end_date == "2027-02-14"
    assert ext2.target_date == "2027-02-07"  # +14d from 2027-01-24


# ---------------------------------------------------------------------------
# 3. compute_next_checkpoint_date (All 4 Cadences, Weekday Snapping, Feb 28/29)
# ---------------------------------------------------------------------------


def test_compute_next_checkpoint_date_all_four_cadences_weekday_snapping_and_feb_28_29() -> None:
    # Weekly snapping to Sunday (6): >= base + 4 days
    # 2026-11-02 (Mon) -> 2026-11-08 (Sun, +6d)
    # 2026-11-04 (Wed) -> 2026-11-08 (Sun, +4d)
    # 2026-11-05 (Thu) -> 2026-11-15 (Sun, +10d — never fires 3 days later)
    # 2026-11-07 (Sat) -> 2026-11-15 (Sun, +8d — never fires next morning!)
    # 2026-11-08 (Sun) -> 2026-11-15 (Sun, exact +7d!)
    expected_weekly = {
        "2026-11-02": "2026-11-08",
        "2026-11-03": "2026-11-08",
        "2026-11-04": "2026-11-08",
        "2026-11-05": "2026-11-15",
        "2026-11-06": "2026-11-15",
        "2026-11-07": "2026-11-15",
        "2026-11-08": "2026-11-15",
    }
    for base_iso, exp in expected_weekly.items():
        got = compute_next_checkpoint_date(base_iso, "weekly", checkpoint_weekday=6)
        assert got == exp
        assert date.fromisoformat(got).weekday() == 6

    # Every two weeks snapping to Sunday (6): Sun -> exact +14d
    assert compute_next_checkpoint_date("2026-11-08", "every_two_weeks", checkpoint_weekday=6) == "2026-11-22"
    assert compute_next_checkpoint_date("2026-11-02", "every_two_weeks", checkpoint_weekday=6) == "2026-11-15"
    assert date.fromisoformat(
        compute_next_checkpoint_date("2026-11-05", "every_two_weeks", checkpoint_weekday=4)
    ).weekday() == 4

    # Monthly clamping: Jan 31 -> Feb 28 (non-leap 2026) and Feb 29 (leap 2028!), Mar 31 -> Apr 30, Dec -> Jan
    assert compute_next_checkpoint_date("2026-01-31", "monthly") == "2026-02-28"
    assert compute_next_checkpoint_date("2028-01-31", "monthly") == "2028-02-29"
    assert compute_next_checkpoint_date("2026-03-31", "monthly") == "2026-04-30"
    assert compute_next_checkpoint_date("2026-12-15", "monthly") == "2027-01-15"

    # Custom days
    assert compute_next_checkpoint_date("2026-11-02", "custom_days", interval_days=10) == "2026-11-12"

    # Validation guards
    with pytest.raises(GoalsValidationError):
        compute_next_checkpoint_date("2026-11-02", "weekly", checkpoint_weekday=7)
    with pytest.raises(GoalsValidationError):
        compute_next_checkpoint_date("2026-11-02", "custom_days", interval_days=0)


# ---------------------------------------------------------------------------
# 4. submit_checkpoint: All 9 Adjustments, Zero Retroactive Drift, +15 Pts & Idempotency
# ---------------------------------------------------------------------------


def test_submit_checkpoint_all_nine_adjustments_no_retroactive_drift_points_and_idempotency_replay(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T09:00:00Z")  # Monday
    ana = _seed_user(repo)

    committed = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Fitness Rebuild",
            start_date="2026-11-02",
            target_date="2026-12-27",
            checkpoint_cadence="weekly",
            checkpoint_weekday=6,
            metrics=[
                GoalDraftMetric(
                    name="Body Weight",
                    unit="kg",
                    direction="decrease",
                    baseline=80.0,
                    target=74.0,
                    min_valid=40.0,
                    max_valid=200.0,
                )
            ],
            phases=[
                GoalDraftPhase(title="Foundation", start_date="2026-11-02", end_date="2026-11-29"),
                GoalDraftPhase(title="Progression", start_date="2026-11-30", end_date="2026-12-27"),
            ],
            habits=[
                GoalDraftHabit(
                    title="Cardio Session",
                    kind="duration",
                    daily_target=60,
                    schedule_mode="times_per_week",
                    frequency_target=5,
                    schedule_days=[],
                    minimum_version="10-min walk",
                ),
                GoalDraftHabit(
                    title="Daily Protein",
                    kind="count",
                    daily_target=4,
                    schedule_mode="fixed_days",
                    schedule_days=[0, 1, 2, 3, 4, 5, 6],
                    minimum_version="1 protein shake",
                ),
            ],
        ),
    )
    goal = committed.goal
    metric = committed.metrics[0]
    cardio = committed.activities[0]
    protein = committed.activities[1]

    # Week 1 (Nov 2..Nov 8): log 3 of 5 cardio sessions (60m each) -> 60% adherence in Week 1!
    for idx, day_iso in enumerate(("2026-11-02", "2026-11-04", "2026-11-06")):
        _record_log(
            repo,
            ana.user_id,
            cardio.activity_id,
            day_iso,
            minutes=60,
            outcome="done",
            key=f"w1-cardio-{idx}",
        )
    rollups_before = repo.list_habit_month_rollups(ana.user_id)
    w1_stats_before = compute_activity_period_stats(
        cardio, rollups_before, "2026-11-02", "2026-11-08", goal_phases=goal.phases, as_of_date="2026-11-09"
    )
    assert w1_stats_before.planned_actions == 5
    assert w1_stats_before.completed_actions == 3
    assert w1_stats_before.missed_actions == 2
    assert w1_stats_before.left_actions == 0
    assert w1_stats_before.adherence_pct == 60.0

    # Advance to Sunday Nov 8 -> checkpoint is due!
    clock.set_utc("2026-11-08T18:00:00Z")
    due = list_due_checkpoints(repo, clock, ana)
    assert len(due) == 1 and due[0].goal_id == goal.goal_id and due[0].days_overdue == 0

    preview = prepare_checkpoint_preview(repo, clock, ana, goal.goal_id)
    assert preview.window_start_date == "2026-11-02"
    assert preview.window_end_date == "2026-11-08"
    assert preview.active_phase is not None and preview.active_phase.title == "Foundation"

    # Submit Checkpoint #1 on Monday Nov 9 (so Week 1 Mon-Sun Nov 2..8 is strictly before Nov 9!)
    # Apply MULTIPLE adjustments in one atomic checkpoint (incl. 2 mutations on cardio -> tests Firestore WriteBatch dedup!)
    clock.set_utc("2026-11-09T10:00:00Z")
    cp1_req = CheckpointCreateRequest(
        idempotency_key="cp-week1-key",
        measurements=[CheckpointMeasurementInput(metric_id=metric.metric_id, value=79.1, note="Steady start")],
        reflection_note="Week 1 was busy mid-week",
        obstacle_note="Late meetings",
        adjustments=[
            CheckpointAdjustmentInput(action="keep_plan"),
            CheckpointAdjustmentInput(action="shrink_targets", activity_id=cardio.activity_id),  # 60 -> 45m
            CheckpointAdjustmentInput(
                action="adjust_frequency",
                activity_id=cardio.activity_id,
                schedule_mode="times_per_week",
                frequency_target=3,
                schedule_days=[],
            ),
            CheckpointAdjustmentInput(action="enter_7d_recovery", activity_id=protein.activity_id),
            CheckpointAdjustmentInput(
                action="extend_phase",
                phase_id=goal.phases[0].phase_id,
                extra_days=7,
                shift_target_date=False,
            ),
            CheckpointAdjustmentInput(
                action="add_if_then",
                activity_id=cardio.activity_id,
                if_then_plan=IfThenPlan(trigger="If meeting runs past 18:00", action="Do 15-min stationary bike"),
            ),
            CheckpointAdjustmentInput(
                action="add_corrective_task",
                task_title="Prep gym bag every Sunday night",
                task_due_date="2026-11-12",
                task_estimated_minutes=15,
            ),
            CheckpointAdjustmentInput(action="extend_target_date", extra_days=14),
            CheckpointAdjustmentInput(action="graduate_maintenance", activity_id=protein.activity_id),
        ],
    )
    cp1_resp = submit_checkpoint(repo, clock, ana, goal.goal_id, cp1_req)
    assert cp1_resp.deduplicated is False
    assert cp1_resp.points_awarded == 15
    assert cp1_resp.total_points == 15
    assert cp1_resp.next_checkpoint_date == "2026-11-15"  # Mon Nov 9 -> Sun Nov 15
    assert cp1_resp.diagnostic is not None
    assert len(cp1_resp.checkpoint.adjustments_applied) == 9

    # Verify ALL 9 adjustment mutations persisted cleanly
    updated_cardio = repo.get_activity(ana.user_id, cardio.activity_id)
    updated_protein = repo.get_activity(ana.user_id, protein.activity_id)
    updated_goal = repo.get_goal(ana.user_id, goal.goal_id)
    goal_tasks = repo.list_tasks(ana.user_id, goal_id=goal.goal_id)
    assert updated_cardio is not None and updated_protein is not None and updated_goal is not None

    assert updated_cardio.daily_target == 45
    assert updated_cardio.frequency_target == 3
    assert len(updated_cardio.frequency_history) == 2
    assert updated_cardio.frequency_history[0].effective_date == "2026-11-02"
    assert updated_cardio.frequency_history[0].daily_target == 60
    assert updated_cardio.frequency_history[0].frequency_target == 5
    assert updated_cardio.frequency_history[1].effective_date == "2026-11-09"
    assert updated_cardio.frequency_history[1].daily_target == 45
    assert updated_cardio.frequency_history[1].frequency_target == 3
    assert len(updated_cardio.if_then_plans) == 1

    assert updated_protein.recovery_until_date == "2026-11-15"  # Nov 9 + 6d = 7 inclusive days!
    assert updated_protein.habit_state == "maintenance"

    assert updated_goal.phases[0].end_date == "2026-12-06"  # +7d from Nov 29
    assert updated_goal.phases[1].start_date == "2026-12-07"
    assert updated_goal.target_date == "2027-01-10"  # +14d from Dec 27
    assert updated_goal.last_checkpoint_date == "2026-11-09"
    assert updated_goal.next_checkpoint_date == "2026-11-15"
    assert len(goal_tasks) == 1
    assert goal_tasks[0].title == "Prep gym bag every Sunday night"
    assert goal_tasks[0].phase_id == goal.phases[0].phase_id

    # CRITICAL: Week 1 (Nov 2..8) adherence MUST remain 100% UNCHANGED after Week 2 resize!
    w1_stats_after = compute_activity_period_stats(
        updated_cardio,
        rollups_before,
        "2026-11-02",
        "2026-11-08",
        goal_phases=updated_goal.phases,
        as_of_date="2026-11-09",
    )
    assert w1_stats_after.planned_actions == 5
    assert w1_stats_after.completed_actions == 3
    assert w1_stats_after.missed_actions == 2
    assert w1_stats_after.left_actions == 0
    assert w1_stats_after.adherence_pct == 60.0

    # CRITICAL: Duplicate replay with SAME idempotency_key -> deduplicated=True, ZERO double tweaks/points/tasks/measurements!
    replay_resp = submit_checkpoint(repo, clock, ana, goal.goal_id, cp1_req)
    assert replay_resp.deduplicated is True
    assert replay_resp.checkpoint.checkpoint_id == cp1_resp.checkpoint.checkpoint_id
    assert replay_resp.points_awarded == 0
    assert replay_resp.total_points == 15
    assert repo.sum_score_points(ana.user_id) == 15
    assert len(repo.list_measurements(ana.user_id, metric_id=metric.metric_id)) == 1
    assert len(repo.list_tasks(ana.user_id, goal_id=goal.goal_id)) == 1
    after_replay_goal = repo.get_goal(ana.user_id, goal.goal_id)
    assert after_replay_goal is not None
    assert after_replay_goal.phases[0].end_date == "2026-12-06"  # NOT extended twice!
    assert after_replay_goal.target_date == "2027-01-10"  # NOT extended twice!

    # Cross-goal replay with same idempotency_key -> GoalsValidationError (422)
    other_goal = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Second Goal",
            metrics=[GoalDraftMetric(name="Score", unit="pts", direction="increase", baseline=0, target=100)],
        ),
    ).goal
    with pytest.raises(GoalsValidationError):
        submit_checkpoint(
            repo,
            clock,
            ana,
            other_goal.goal_id,
            CheckpointCreateRequest(idempotency_key="cp-week1-key"),
        )


# ---------------------------------------------------------------------------
# 5. weekly_commitment_minutes Normalization Table & Capacity Guardrail
# ---------------------------------------------------------------------------


def test_weekly_commitment_minutes_normalization_table_and_nonblocking_capacity_guardrail(
    repo: StrideRepository,
) -> None:
    ana = _seed_user(repo, weekly_capacity_hours=5.0)  # 300 minutes/week guardrail

    act_fixed = Activity(
        activity_id="act_fixed",
        user_id=ana.user_id,
        title="Mon/Wed/Fri Run",
        kind="duration",
        daily_target=40,
        schedule_mode="fixed_days",
        schedule_days=[0, 2, 4],
        created_local_date="2026-11-02",
    )
    act_tpw = Activity(
        activity_id="act_tpw",
        user_id=ana.user_id,
        title="Gym 4x",
        kind="duration",
        daily_target=45,
        schedule_mode="times_per_week",
        frequency_target=4,
        schedule_days=[],
        created_local_date="2026-11-02",
    )
    act_end = Activity(
        activity_id="act_end",
        user_id=ana.user_id,
        title="Mobility Every 3d",
        kind="duration",
        daily_target=30,
        schedule_mode="every_n_days",
        frequency_target=3,
        schedule_days=[],
        created_local_date="2026-11-02",
    )
    act_tpm = Activity(
        activity_id="act_tpm",
        user_id=ana.user_id,
        title="Long Hike 4x/mo",
        kind="duration",
        daily_target=60,
        schedule_mode="times_per_month",
        frequency_target=4,
        schedule_days=[],
        created_local_date="2026-11-02",
    )
    act_check = Activity(
        activity_id="act_check",
        user_id=ana.user_id,
        title="No Late Snacking",
        kind="avoid",
        daily_target=1,
        schedule_mode="fixed_days",
        schedule_days=[0, 1, 2, 3, 4],
        created_local_date="2026-11-02",
    )
    act_paused = Activity(
        activity_id="act_paused",
        user_id=ana.user_id,
        title="Paused Habit",
        kind="duration",
        daily_target=60,
        schedule_mode="fixed_days",
        schedule_days=[0, 1, 2, 3, 4, 5, 6],
        habit_state="paused",
        created_local_date="2026-11-02",
    )

    # Exact normalization table verification
    assert CHECK_ACTIVITY_WEIGHT_MINUTES == 15
    assert weekly_commitment_minutes(act_fixed) == 3 * 40  # 120
    assert weekly_commitment_minutes(act_tpw) == 4 * 45  # 180
    assert weekly_commitment_minutes(act_end) == round((7 / 3) * 30)  # 70
    assert weekly_commitment_minutes(act_tpm) == round((4 * 12 / 52) * 60)  # 55
    assert weekly_commitment_minutes(act_check) == 5 * 15  # 75
    assert weekly_commitment_minutes(act_paused) == 0

    # Phase override sensitivity on week_monday
    phase_peak = GoalPhase(
        phase_id="ph_peak",
        title="Peak",
        start_date="2026-11-16",
        end_date="2026-11-29",
        habit_overrides=[PhaseHabitOverride(activity_id="act_tpw", daily_target=60, frequency_target=5)],
    )
    assert weekly_commitment_minutes(act_tpw, [phase_peak], "2026-11-09") == 180
    assert weekly_commitment_minutes(act_tpw, [phase_peak], "2026-11-16") == 300

    # Persist habits + 1 current-week milestone task (30m) + 1 next-week task (ignored!)
    for a in (act_fixed, act_tpw, act_check, act_paused):
        repo.upsert_activity(ana.user_id, a)
    repo.upsert_task(
        ana.user_id,
        Task(
            task_id="tsk_this_wk",
            user_id=ana.user_id,
            title="Current week milestone",
            planned_date="2026-11-05",
            estimated_minutes=30,
        ),
    )
    repo.upsert_task(
        ana.user_id,
        Task(
            task_id="tsk_next_wk",
            user_id=ana.user_id,
            title="Next week milestone",
            planned_date="2026-11-12",
            estimated_minutes=90,
        ),
    )

    # Total = 120 + 180 + 75 + 0 + 30 = 405 min (> 300 min = 5.0 h -> soft warning!)
    cap = compute_weekly_capacity_summary(repo, ana, "2026-11-02")
    assert cap.habit_minutes == 375
    assert cap.task_minutes == 30
    assert cap.total_committed_minutes == 405
    assert cap.total_committed_hours == 6.75
    assert cap.over_capacity is True
    assert cap.over_by_minutes == 105
    assert cap.warning_message != ""

    # Extra draft preview (Wizard Step 5) adds on top without writing to repo
    preview_cap = compute_weekly_capacity_summary(
        repo,
        ana,
        "2026-11-02",
        extra_habits=[GoalDraftHabit(title="Extra Study", kind="duration", daily_target=30, schedule_mode="times_per_week", frequency_target=2, schedule_days=[])],
        extra_tasks=[GoalDraftTask(title="Extra Task", due_date="2026-11-06", estimated_minutes=20)],
    )
    assert preview_cap.total_committed_minutes == 405 + 60 + 20

    # weekly_capacity_hours is None -> warning completely suppressed
    ana_unlimited = ana.model_copy(update={"weekly_capacity_hours": None})
    cap_none = compute_weekly_capacity_summary(repo, ana_unlimited, "2026-11-02")
    assert cap_none.weekly_capacity_hours is None
    assert cap_none.over_capacity is False
    assert cap_none.over_by_minutes == 0
    assert cap_none.warning_message == ""


# ---------------------------------------------------------------------------
# 6. upsert_planned_activity (4 Modes, Immutable frequency_history, Stack DAG)
# ---------------------------------------------------------------------------


def test_upsert_planned_activity_v2_modes_immutable_history_if_then_and_stack_cycle_guards(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T09:00:00Z")
    ana = _seed_user(repo)
    bob = _seed_user(repo, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_cat = repo.upsert_category(
        bob.user_id,
        Category(category_id="cat_bob", user_id=bob.user_id, name="Bob", color="#112233"),
    )
    bob_goal = create_objective_plan(
        repo,
        clock,
        bob,
        GoalDraftPlan(
            title="Bob Goal",
            metrics=[GoalDraftMetric(name="M", unit="u", direction="increase", baseline=0, target=10)],
        ),
    ).goal
    bob_act = upsert_planned_activity(
        repo, clock, bob, ActivityUpsertRequest(title="Bob Habit", kind="yes_no")
    )

    ana_goal = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Ana Language",
            start_date="2026-11-02",
            metrics=[GoalDraftMetric(name="Vocab", unit="words", direction="increase", baseline=0, target=500)],
        ),
    ).goal

    # Foreign category_id / goal_id / stack_after_activity_id / activity_id -> 404
    with pytest.raises(ScheduleNotFoundError):
        upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(title="X", category_id=bob_cat.category_id))
    with pytest.raises(ScheduleNotFoundError):
        upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(title="X", goal_id=bob_goal.goal_id))
    with pytest.raises(ScheduleNotFoundError):
        upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(title="X", stack_after_activity_id=bob_act.activity_id))
    with pytest.raises(ScheduleNotFoundError):
        upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(activity_id=bob_act.activity_id, title="Hijack"))

    # Create category-less flexible goal-linked habit with If-Then plans and planned_week_days
    h1 = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(
            title="Flashcards",
            category_id=None,
            goal_id=ana_goal.goal_id,
            kind="duration",
            daily_target=30,
            schedule_mode="times_per_week",
            frequency_target=5,
            schedule_days=[],
            planned_week_days=[4, 0, 2, 0],
            if_then_plans=[
                IfThenPlan(trigger="If tired after lunch", action="Do 5 cards standing up"),
            ],
        ),
    )
    assert h1.category_id is None
    assert h1.goal_id == ana_goal.goal_id
    assert h1.planned_week_days == [0, 2, 4]
    assert len(h1.frequency_history) == 1
    assert h1.frequency_history[0].effective_date == "2026-11-02"
    synced_goal = repo.get_goal(ana.user_id, ana_goal.goal_id)
    assert synced_goal is not None and h1.activity_id in synced_goal.linked_activity_ids

    # Log 3 of 5 sessions in Week 1 (Nov 2..8) -> 60%
    for i, d_iso in enumerate(("2026-11-02", "2026-11-04", "2026-11-06")):
        _record_log(repo, ana.user_id, h1.activity_id, d_iso, minutes=30, outcome="done", key=f"fc-{i}")
    rollups = repo.list_habit_month_rollups(ana.user_id)
    w1_before = compute_activity_period_stats(h1, rollups, "2026-11-02", "2026-11-08", as_of_date="2026-11-09")
    assert w1_before.adherence_pct == 60.0

    # Mid-month edit on Nov 9: lower to 3x/wk, 20m -> appends immutable FrequencyRule(2026-11-09), Week 1 stays 60%!
    clock.set_utc("2026-11-09T09:00:00Z")
    h1_upd = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(
            activity_id=h1.activity_id,
            title="Flashcards",
            kind="duration",
            daily_target=20,
            schedule_mode="times_per_week",
            frequency_target=3,
            schedule_days=[],
        ),
    )
    assert len(h1_upd.frequency_history) == 2
    assert h1_upd.frequency_history[0].effective_date == "2026-11-02"
    assert h1_upd.frequency_history[0].frequency_target == 5
    assert h1_upd.frequency_history[1].effective_date == "2026-11-09"
    assert h1_upd.frequency_history[1].frequency_target == 3
    w1_after = compute_activity_period_stats(h1_upd, rollups, "2026-11-02", "2026-11-08", as_of_date="2026-11-09")
    assert w1_after.adherence_pct == 60.0

    # every_n_days pause & resume re-anchors cycle_anchor_date to today_local
    h_cycle = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(
            title="Speaking Tutor",
            kind="duration",
            daily_target=30,
            schedule_mode="every_n_days",
            frequency_target=3,
            schedule_days=[],
        ),
    )
    assert h_cycle.cycle_anchor_date == "2026-11-09"
    h_paused = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(activity_id=h_cycle.activity_id, title="Speaking Tutor", habit_state="paused"),
    )
    assert h_paused.habit_state == "paused"
    clock.set_utc("2026-11-18T09:00:00Z")
    h_resumed = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(activity_id=h_cycle.activity_id, title="Speaking Tutor", habit_state="building"),
    )
    assert h_resumed.cycle_anchor_date == "2026-11-18"

    # Habit-stack self-link, archived anchor, and transitive 3-node cycle -> ScheduleValidationError (422)
    h_arch = upsert_planned_activity(
        repo, clock, ana, ActivityUpsertRequest(title="Old Anchor", kind="yes_no", archived=True)
    )
    with pytest.raises(ScheduleValidationError):
        upsert_planned_activity(
            repo, clock, ana, ActivityUpsertRequest(title="Bad", kind="yes_no", stack_after_activity_id=h_arch.activity_id)
        )
    a1 = upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(title="A1", kind="yes_no"))
    a2 = upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(title="A2", kind="yes_no", stack_after_activity_id=a1.activity_id))
    a3 = upsert_planned_activity(repo, clock, ana, ActivityUpsertRequest(title="A3", kind="yes_no", stack_after_activity_id=a2.activity_id))
    with pytest.raises(ScheduleValidationError):
        upsert_planned_activity(
            repo, clock, ana, ActivityUpsertRequest(activity_id=a1.activity_id, title="A1", kind="yes_no", stack_after_activity_id=a1.activity_id)
        )
    with pytest.raises(ScheduleValidationError):
        upsert_planned_activity(
            repo, clock, ana, ActivityUpsertRequest(activity_id=a1.activity_id, title="A1", kind="yes_no", stack_after_activity_id=a3.activity_id)
        )


# ---------------------------------------------------------------------------
# 7. build_checkins_response (All 4 Periods, Hotspots, Upgraded Goldilocks, Sunday Review v2)
# ---------------------------------------------------------------------------


def test_build_checkins_response_all_four_periods_hotspots_goldilocks_and_sunday_review_v2(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T09:00:00Z")  # Monday
    ana = _seed_user(repo, weekly_capacity_hours=10.0, drift_alert_threshold_pct=60)
    bob = _seed_user(repo, user_id="user_bob", email="bob@example.com", name="Bob")
    bob_act = upsert_planned_activity(
        repo, clock, bob, ActivityUpsertRequest(title="Bob Private", kind="yes_no")
    )

    # Objective 1: Phased goal entering Phase 2 on Nov 16 with < 60% adherence -> triggers extend_phase & enter_recovery!
    obj1 = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Spanish B1",
            start_date="2026-11-02",
            target_date="2026-12-27",
            checkpoint_cadence="weekly",
            checkpoint_weekday=6,
            metrics=[GoalDraftMetric(name="Lessons", unit="lessons", direction="increase", baseline=0, target=30)],
            phases=[
                GoalDraftPhase(title="A1 Core", start_date="2026-11-02", end_date="2026-11-15"),
                GoalDraftPhase(title="A2 Drills", start_date="2026-11-16", end_date="2026-12-27"),
            ],
            habits=[
                GoalDraftHabit(
                    title="Daily Spanish",
                    kind="duration",
                    daily_target=30,
                    schedule_mode="fixed_days",
                    schedule_days=[0, 1, 2, 3, 4, 5, 6],
                    minimum_version="2-min flashcard review",
                ),
            ],
        ),
    )
    # Objective 2: Flexible habit goal on track with upcoming checkpoint
    obj2 = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Strength Habit",
            start_date="2026-11-02",
            target_date="2026-12-27",
            checkpoint_cadence="custom_days",
            checkpoint_interval_days=25,
            metrics=[GoalDraftMetric(name="Workouts", unit="sessions", direction="increase", baseline=0, target=20)],
            habits=[
                GoalDraftHabit(
                    title="Gym Lift",
                    kind="duration",
                    daily_target=45,
                    schedule_mode="times_per_week",
                    frequency_target=3,
                    schedule_days=[],
                ),
            ],
        ),
    )

    spanish_act = obj1.activities[0]
    gym_act = obj2.activities[0]

    # Over 15 days (Nov 2 .. Nov 16):
    # - Daily Spanish: logged full on Mondays & Wednesdays only (5 full + 1 minimum on Sunday Nov 8 -> misses Tue/Thu/Fri/Sat -> < 45% adherence!)
    # - Gym Lift: logged 3x/wk in Week 1 and Week 2 (100% adherence!)
    start_d = date(2026, 11, 2)
    for offset in range(15):
        cur = start_d + timedelta(days=offset)
        cur_iso = cur.isoformat()
        if cur.weekday() in (0, 2):
            _record_log(repo, ana.user_id, spanish_act.activity_id, cur_iso, minutes=30, outcome="done", key=f"sp-{offset}")
        elif cur_iso == "2026-11-08":
            _record_log(repo, ana.user_id, spanish_act.activity_id, cur_iso, minutes=2, outcome="minimum", key="sp-min")
        if cur.weekday() in (0, 2, 4) and offset < 14:
            _record_log(repo, ana.user_id, gym_act.activity_id, cur_iso, minutes=45, outcome="done", key=f"gym-{offset}")

    # Advance to Monday Nov 16 (Day 1 of Phase 2 "A2 Drills", Spanish B1 checkpoint is overdue from Nov 8!)
    clock.set_utc("2026-11-16T12:00:00Z")

    for period_name in ("this_week", "last_7_days", "last_14_days", "last_30_days"):
        resp = build_checkins_response(repo, clock, ana, period=period_name)
        assert resp.period == period_name
        assert resp.week_start_date == "2026-11-16"
        assert len(resp.due_checkpoints) == 1
        assert resp.due_checkpoints[0].goal_id == obj1.goal.goal_id
        assert resp.due_checkpoints[0].days_overdue == 8
        assert resp.due_checkpoints[0].active_phase_title == "A2 Drills"
        assert len(resp.upcoming_checkpoints) == 1
        assert resp.upcoming_checkpoints[0].goal_id == obj2.goal.goal_id
        assert len(resp.objective_execution) == 2
        assert [h.activity_id for h in resp.flexible_habits] == [gym_act.activity_id]
        assert resp.weekly_capacity is not None

    resp_14d = build_checkins_response(repo, clock, ana, period="last_14_days")
    rows_by_goal = {row.goal_id: row for row in resp_14d.objective_execution}
    sp_row = rows_by_goal[obj1.goal.goal_id]
    assert sp_row.completed_actions >= 4
    assert sp_row.minimum_rescued_actions == 1
    assert sp_row.missed_actions >= 7
    assert sp_row.adherence_pct < 60.0

    # Weekday miss hotspots detect Tue/Thu/Fri/Sat misses
    hotspot_weekdays = {h.weekday for h in resp_14d.weekday_miss_hotspots}
    assert {1, 3, 4, 5}.issubset(hotspot_weekdays)

    # Upgraded Goldilocks surfaces BOTH extend_phase AND enter_recovery (capped <= 3, zero book jargon)
    assert 1 <= len(resp_14d.goldilocks_suggestions) <= 3
    rules = {s.rule for s in resp_14d.goldilocks_suggestions}
    assert "extend_phase" in rules
    assert "enter_recovery" in rules
    for s in resp_14d.goldilocks_suggestions:
        assert "atomic habits" not in s.summary.lower()
        assert "james clear" not in s.summary.lower()

    # Submit a checkpoint and confirm recent_checkpoints timeline populates
    submit_checkpoint(
        repo,
        clock,
        ana,
        obj1.goal.goal_id,
        CheckpointCreateRequest(idempotency_key="cp-timeline-1", reflection_note="Logged in Check-ins test"),
    )
    after_cp = build_checkins_response(repo, clock, ana, period="this_week")
    assert len(after_cp.recent_checkpoints) == 1
    assert after_cp.recent_checkpoints[0].reflection_note == "Logged in Check-ins test"

    # Submit Sunday weekly review v2 (no allocations required!) with flexible habit day placement
    rev_resp = submit_weekly_review_v2(
        repo,
        clock,
        ana,
        WeeklyReviewRequest(
            week_start_date="2026-11-16",
            wins_note="Hit every gym session",
            misses_note="Skipped Tue/Thu Spanish",
            adjustment_note="Anchor Spanish right after breakfast",
            planned_week_days_by_activity={gym_act.activity_id: [4, 0, 2]},
        ),
    )
    assert "next_week_allocations" not in rev_resp.weekly_review.model_dump()
    assert rev_resp.weekly_review.wins_note == "Hit every gym session"
    assert len(rev_resp.updated_activities) == 1
    assert rev_resp.updated_activities[0].planned_week_days == [0, 2, 4]
    reloaded_gym = repo.get_activity(ana.user_id, gym_act.activity_id)
    assert reloaded_gym is not None and reloaded_gym.planned_week_days == [0, 2, 4]

    # Foreign activity_id in planned_week_days_by_activity -> 404 (with zero mutation)
    with pytest.raises(ScheduleNotFoundError):
        submit_weekly_review_v2(
            repo,
            clock,
            ana,
            WeeklyReviewRequest(
                week_start_date="2026-11-16",
                planned_week_days_by_activity={bob_act.activity_id: [0, 2]},
            ),
        )

    # Unsupported period -> ScheduleValidationError (422)
    with pytest.raises(ScheduleValidationError):
        build_checkins_response(repo, clock, ana, period="quarterly")  # type: ignore[arg-type]


def test_checkpoint_if_then_cap_bounds_rollback_and_7d_recovery_full_weight(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-02T09:00:00Z")
    ana = _seed_user(repo)
    committed = create_objective_plan(
        repo,
        clock,
        ana,
        GoalDraftPlan(
            title="Consistent Reading",
            start_date="2026-11-02",
            metrics=[
                GoalDraftMetric(
                    name="Pages",
                    unit="pages",
                    direction="increase",
                    baseline=0.0,
                    target=300.0,
                    min_valid=0.0,
                    max_valid=1000.0,
                )
            ],
            habits=[
                GoalDraftHabit(
                    title="Evening Read",
                    kind="duration",
                    daily_target=30,
                    schedule_mode="fixed_days",
                    schedule_days=[0, 1, 2, 3, 4, 5, 6],
                    minimum_version="Read 2 pages",
                    if_then_plans=[
                        IfThenPlan(trigger="If sleepy", action="Read 2 pages sitting up"),
                        IfThenPlan(trigger="If traveling", action="Read on phone"),
                        IfThenPlan(trigger="If late", action="Read 1 paragraph"),
                    ],
                )
            ],
        ),
    )
    goal = committed.goal
    metric = committed.metrics[0]
    read_act = committed.activities[0]

    clock.set_utc("2026-11-09T09:00:00Z")
    # 1. 4th If-Then plan -> GoalsValidationError (422) & zero checkpoints/points/measurements written
    with pytest.raises(GoalsValidationError):
        submit_checkpoint(
            repo,
            clock,
            ana,
            goal.goal_id,
            CheckpointCreateRequest(
                idempotency_key="cp-fail-ifthen",
                measurements=[CheckpointMeasurementInput(metric_id=metric.metric_id, value=25.0)],
                adjustments=[
                    CheckpointAdjustmentInput(
                        action="add_if_then",
                        activity_id=read_act.activity_id,
                        if_then_plan=IfThenPlan(trigger="4th", action="Too many"),
                    )
                ],
            ),
        )
    assert repo.list_checkpoints(ana.user_id) == []
    assert repo.list_measurements(ana.user_id) == []
    assert repo.sum_score_points(ana.user_id) == 0

    # 2. Out-of-bounds measurement -> GoalsValidationError (422) & zero writes
    with pytest.raises(GoalsValidationError):
        submit_checkpoint(
            repo,
            clock,
            ana,
            goal.goal_id,
            CheckpointCreateRequest(
                idempotency_key="cp-fail-bounds",
                measurements=[CheckpointMeasurementInput(metric_id=metric.metric_id, value=1500.0)],
            ),
        )
    assert repo.list_checkpoints(ana.user_id) == []

    # 3. Enter 7-day recovery on Nov 9 -> recovery_until_date == Nov 15 (7 inclusive days)
    cp_rec = submit_checkpoint(
        repo,
        clock,
        ana,
        goal.goal_id,
        CheckpointCreateRequest(
            idempotency_key="cp-rec-ok",
            adjustments=[CheckpointAdjustmentInput(action="enter_7d_recovery")],
        ),
    )
    assert cp_rec.deduplicated is False
    rec_act = repo.get_activity(ana.user_id, read_act.activity_id)
    assert rec_act is not None and rec_act.recovery_until_date == "2026-11-15"

    # Log 2-min minimum on Nov 10 (inside recovery -> 1.0 weight) and Nov 16 (after recovery -> 0.5 weight)
    _record_log(repo, ana.user_id, read_act.activity_id, "2026-11-10", minutes=2, outcome="minimum", key="m-rec")
    _record_log(repo, ana.user_id, read_act.activity_id, "2026-11-16", minutes=2, outcome="minimum", key="m-post")
    rollups = repo.list_habit_month_rollups(ana.user_id)
    in_rec_stats = compute_activity_period_stats(rec_act, rollups, "2026-11-10", "2026-11-10", as_of_date="2026-11-10")
    post_rec_stats = compute_activity_period_stats(rec_act, rollups, "2026-11-16", "2026-11-16", as_of_date="2026-11-16")
    assert in_rec_stats.adherence_pct == 100.0
    assert post_rec_stats.adherence_pct == 50.0


def test_checkins_goldilocks_cold_start_noop_guards_and_weekly_review_v2_validation(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-09T09:00:00Z")
    ana = _seed_user(repo)

    scale_act = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(title="Long Study", kind="duration", daily_target=60, minimum_version="Read 1 page"),
    )
    min_act = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(title="Quick Sketch", kind="yes_no", minimum_version=""),
    )
    level_act = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(title="Daily Practice", kind="duration", daily_target=50, minimum_version="2-min warmup"),
    )
    floor_noop = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(title="Floor Habit", kind="duration", daily_target=10, minimum_version="1-min breath"),
    )
    cap_noop = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(title="Cap Habit", kind="duration", daily_target=180, minimum_version="5-min sprint"),
    )
    archived_act = upsert_planned_activity(
        repo,
        clock,
        ana,
        ActivityUpsertRequest(title="Archived Flexible", kind="duration", daily_target=30, schedule_mode="times_per_week", frequency_target=3, schedule_days=[], archived=True),
    )

    # Cold start Day 1 -> 0 Goldilocks suggestions
    day1 = build_checkins_response(repo, clock, ana, period="last_14_days")
    assert day1.goldilocks_suggestions == []

    # Simulate 14 days (Nov 9 .. Nov 22)
    start_d = date(2026, 11, 9)
    for offset in range(14):
        d_iso = (start_d + timedelta(days=offset)).isoformat()
        if offset < 13:
            _record_log(repo, ana.user_id, level_act.activity_id, d_iso, minutes=50, outcome="done", key=f"lv-{offset}")
            _record_log(repo, ana.user_id, cap_noop.activity_id, d_iso, minutes=180, outcome="done", key=f"cp-{offset}")
        if offset in (0, 2, 12):
            _record_log(repo, ana.user_id, scale_act.activity_id, d_iso, minutes=60, outcome="done", key=f"sc-{offset}")
        if offset < 8:
            _record_log(repo, ana.user_id, min_act.activity_id, d_iso, outcome="done", key=f"mn-{offset}")

    clock.set_utc("2026-11-22T12:00:00Z")
    day14 = build_checkins_response(repo, clock, ana, period="last_14_days")
    assert len(day14.goldilocks_suggestions) == 3
    by_act = {s.activity_id: s for s in day14.goldilocks_suggestions}
    assert cap_noop.activity_id not in by_act
    assert by_act[scale_act.activity_id].rule == "scale_down"
    assert by_act[scale_act.activity_id].suggested_target == 45
    assert by_act[min_act.activity_id].rule == "add_minimum"
    assert by_act[min_act.activity_id].suggested_minimum_version == "2-min starter: Quick Sketch"
    assert by_act[level_act.activity_id].rule == "level_up"
    assert by_act[level_act.activity_id].suggested_target == 55
    assert floor_noop.activity_id not in by_act

    # Weekly review v2 rejects archived activity in planned_week_days_by_activity with ZERO partial writes
    with pytest.raises(ScheduleValidationError):
        submit_weekly_review_v2(
            repo,
            clock,
            ana,
            WeeklyReviewRequest(
                week_start_date="2026-11-16",
                wins_note="Should not save",
                planned_week_days_by_activity={
                    level_act.activity_id: [0, 2],
                    archived_act.activity_id: [1, 3],
                },
            ),
        )
    assert repo.list_weekly_reviews(ana.user_id) == []
    reloaded_level = repo.get_activity(ana.user_id, level_act.activity_id)
    assert reloaded_level is not None and reloaded_level.planned_week_days == []

