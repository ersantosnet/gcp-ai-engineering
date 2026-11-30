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
"""Curated phased starter blueprints and deterministic availability/horizon scaling (`F25`)."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from stride.clock import parse_iso_date
from stride.models import (
    BlueprintCustomizeResponse,
    BlueprintSummary,
    CheckpointCadenceType,
    DraftPhaseHabitOverride,
    DraftPhaseMetricTarget,
    GoalDraftHabit,
    GoalDraftMetric,
    GoalDraftPhase,
    GoalDraftPlan,
    GoalDraftTask,
    GoalVisibilityType,
    IfThenPlan,
    User,
    WeeklyCapacitySummary,
)
from stride.services.schedule_service import compute_weekly_capacity_summary
from stride.storage.base import StrideRepository

HEALTH_DISCLAIMER: str = (
    "General educational guidance — not medical advice. Consult a qualified healthcare "
    "professional before starting or changing nutrition or exercise routines."
)

MIN_TARGET_WEEKS: int = 2
MAX_TARGET_WEEKS: int = 104
MIN_AVAILABILITY_DAYS: int = 1
MAX_AVAILABILITY_DAYS: int = 7

_WORD_RE = re.compile(r"[a-z0-9]+")
_EVEN_WEEKDAY_SPREAD: dict[int, tuple[int, ...]] = {
    1: (0,),
    2: (0, 3),
    3: (0, 2, 4),
    4: (0, 1, 3, 5),
    5: (0, 1, 2, 4, 5),
    6: (0, 1, 2, 3, 4, 5),
    7: (0, 1, 2, 3, 4, 5, 6),
}


class BlueprintNotFoundError(LookupError):
    """Unknown starter blueprint identifier mapped to HTTP 404."""


class BlueprintValidationError(ValueError):
    """Invalid blueprint customization inputs mapped to HTTP 422."""


@dataclass(frozen=True)
class BlueprintPhaseTemplate:
    """Immutable phase stage definition scaled proportionally during customization."""

    phase_id: str
    title: str
    weight_weeks: int
    metric_targets: tuple[tuple[str, float], ...]
    habit_overrides: tuple[DraftPhaseHabitOverride, ...]


@dataclass(frozen=True)
class BlueprintTaskTemplate:
    """Immutable milestone task anchored proportionally inside its target phase."""

    title: str
    notes: str
    phase_id: str
    phase_label: str
    phase_fraction: float
    estimated_minutes: int
    is_hard_task: bool = False


@dataclass(frozen=True)
class BlueprintDefinition:
    """Complete immutable starter blueprint specification."""

    blueprint_id: str
    title: str
    tagline: str
    why: str
    identity_statement: str
    color: str
    default_weeks: int
    checkpoint_cadence: CheckpointCadenceType
    checkpoint_interval_days: int
    checkpoint_weekday: int
    expected_lag_days: int
    disclaimer: str
    tags: tuple[str, ...]
    default_visibility: GoalVisibilityType
    metrics: tuple[GoalDraftMetric, ...]
    phases: tuple[BlueprintPhaseTemplate, ...]
    habits: tuple[GoalDraftHabit, ...]
    tasks: tuple[BlueprintTaskTemplate, ...]

    def to_summary(self) -> BlueprintSummary:
        return BlueprintSummary(
            blueprint_id=self.blueprint_id,
            title=self.title,
            tagline=self.tagline,
            default_weeks=self.default_weeks,
            phase_titles=[p.title for p in self.phases],
            disclaimer=self.disclaimer,
            tags=list(self.tags),
            default_visibility=self.default_visibility,
        )


def _slugify_key(raw: str) -> str:
    return "_".join(_WORD_RE.findall(raw.strip().lower()))


def _coerce_start_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    try:
        return parse_iso_date(value)
    except ValueError as exc:
        raise BlueprintValidationError(str(exc)) from exc


def evenly_spaced_weekdays(count: int) -> list[int]:
    """Returns `count` (`1..7`) evenly distributed sorted weekday indices (`0=Mon..6=Sun`)."""
    clamped = max(1, min(7, int(count)))
    return list(_EVEN_WEEKDAY_SPREAD[clamped])


def allocate_proportional_phase_dates(
    start_dt: date,
    total_days: int,
    weights: Sequence[int],
) -> list[tuple[date, date]]:
    """Allocates contiguous, strictly non-overlapping `[start, end]` ranges totaling `total_days`.

    Every phase receives at least `1` calendar day so even tight `2`-week horizons stay valid.
    """
    n_phases = len(weights)
    if n_phases == 0:
        return []
    if total_days < n_phases:
        raise BlueprintValidationError(
            f"Horizon of {total_days} days is too short for {n_phases} non-overlapping phases."
        )

    positive_weights = [max(1, int(w)) for w in weights]
    weight_sum = float(sum(positive_weights))
    raw_days = [total_days * (w / weight_sum) for w in positive_weights]
    alloc = [max(1, math.floor(d)) for d in raw_days]

    diff = total_days - sum(alloc)
    if diff > 0:
        order = sorted(
            range(n_phases),
            key=lambda i: (raw_days[i] - alloc[i], positive_weights[i], -i),
            reverse=True,
        )
        for idx in range(diff):
            alloc[order[idx % n_phases]] += 1
    elif diff < 0:
        to_remove = -diff
        while to_remove > 0:
            candidates = [i for i in range(n_phases) if alloc[i] > 1]
            if not candidates:
                break
            candidates.sort(key=lambda i: (raw_days[i] - alloc[i], -alloc[i], i))
            alloc[candidates[0]] -= 1
            to_remove -= 1

    ranges: list[tuple[date, date]] = []
    cursor = start_dt
    for days_count in alloc:
        p_end = cursor + timedelta(days=days_count - 1)
        ranges.append((cursor, p_end))
        cursor = p_end + timedelta(days=1)
    return ranges


def compute_draft_required_weekly_rates(
    metrics: Sequence[GoalDraftMetric],
    total_days: int,
) -> dict[str, float | None]:
    """Computes required weekly progress rate per metric across a `total_days` horizon."""
    weeks = total_days / 7.0
    rates: dict[str, float | None] = {}
    for metric in metrics:
        if weeks <= 0.0:
            rates[metric.name] = None
            continue
        delta = abs(float(metric.target) - float(metric.baseline))
        rates[metric.name] = round(delta / weeks, 2)
    return rates


# ---------------------------------------------------------------------------
# Curated 6 Phased Starter Blueprints
# ---------------------------------------------------------------------------

_BLUEPRINT_CATALOG: tuple[BlueprintDefinition, ...] = (
    # 1. Lose Weight Sustainably
    BlueprintDefinition(
        blueprint_id="weight_loss",
        title="Lose Weight Sustainably",
        tagline="Steady nutrition habits, daily movement, and progressive training across 3 phases.",
        why="Build lasting energy, metabolic health, and sustainable body composition without crash dieting.",
        identity_statement="I am someone who plans nourishing meals and moves consistently every week.",
        color="#2F7D6D",
        default_weeks=16,
        checkpoint_cadence="weekly",
        checkpoint_interval_days=7,
        checkpoint_weekday=6,
        expected_lag_days=21,
        disclaimer=HEALTH_DISCLAIMER,
        tags=(
            "weight loss",
            "lose weight",
            "fat loss",
            "health",
            "nutrition",
            "walking",
            "fitness",
            "kg",
            "lbs",
            "waist",
        ),
        default_visibility="private",
        metrics=(
            GoalDraftMetric(
                metric_id="body_weight",
                name="Body Weight",
                unit="kg",
                measure_kind="number",
                direction="decrease",
                baseline=82.0,
                target=76.0,
                min_valid=30.0,
                max_valid=300.0,
                cadence="weekly",
            ),
            GoalDraftMetric(
                metric_id="waist_cm",
                name="Waist Circumference",
                unit="cm",
                measure_kind="number",
                direction="decrease",
                baseline=94.0,
                target=88.0,
                min_valid=40.0,
                max_valid=250.0,
                cadence="every_two_weeks",
            ),
        ),
        phases=(
            BlueprintPhaseTemplate(
                phase_id="wl_p1",
                title="Baseline Rhythm",
                weight_weeks=4,
                metric_targets=(("Body Weight", 80.5), ("Waist Circumference", 92.8)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="wl_workout",
                        habit_title="Strength & Brisk Cardio",
                        daily_target=30,
                        schedule_mode="times_per_week",
                        frequency_target=3,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="wl_p2",
                title="Steady Deficit",
                weight_weeks=8,
                metric_targets=(("Body Weight", 77.2), ("Waist Circumference", 89.2)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="wl_workout",
                        habit_title="Strength & Brisk Cardio",
                        daily_target=40,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="wl_p3",
                title="Maintenance Lock-In",
                weight_weeks=4,
                metric_targets=(("Body Weight", 76.0), ("Waist Circumference", 88.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="wl_workout",
                        habit_title="Strength & Brisk Cardio",
                        daily_target=35,
                        schedule_mode="times_per_week",
                        frequency_target=3,
                        schedule_days=[],
                    ),
                ),
            ),
        ),
        habits=(
            GoalDraftHabit(
                activity_id="wl_nutrition",
                title="Protein & Veggie Meal Plan",
                kind="yes_no",
                daily_target=1,
                target_unit="yes_no",
                schedule_mode="fixed_days",
                schedule_days=[0, 1, 2, 3, 4, 5, 6],
                minimum_version="Include one palm-sized protein and one vegetable at your next meal.",
                cue_time="12:00",
                cue_location="Kitchen",
                stack_after_text="After finishing morning coffee",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Work runs through lunch and I have no time to cook",
                        action="Order or assemble a pre-decided high-protein salad bowl.",
                    ),
                    IfThenPlan(
                        trigger="I am dining out with friends or family",
                        action="Start with vegetables and lean protein before deciding on extras.",
                    ),
                ],
                scales_with_availability=False,
            ),
            GoalDraftHabit(
                activity_id="wl_avoid_sugary",
                title="Avoid Sugary Drinks & Late Snacks",
                kind="avoid",
                daily_target=1,
                target_unit="avoid",
                schedule_mode="fixed_days",
                schedule_days=[0, 1, 2, 3, 4, 5, 6],
                minimum_version="Pour sparkling water or herbal tea after dinner dishes.",
                cue_time="20:30",
                cue_location="Kitchen",
                friction_plan="Keep sweetened drinks out of the fridge and place a water pitcher on the counter.",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Sweet cravings hit after dinner",
                        action="Brew herbal tea and wait 10 minutes before opening the pantry.",
                    ),
                    IfThenPlan(
                        trigger="Afternoon stress makes me reach for soda",
                        action="Drink cold sparkling water with citrus and take a 5-minute walk.",
                    ),
                ],
                scales_with_availability=False,
            ),
            GoalDraftHabit(
                activity_id="wl_workout",
                title="Strength & Brisk Cardio",
                kind="duration",
                daily_target=35,
                target_unit="minutes",
                schedule_mode="times_per_week",
                frequency_target=4,
                schedule_days=[],
                quick_increments=[15, 30, 45],
                minimum_version="Put on athletic shoes and walk briskly outside for 2 minutes.",
                cue_time="07:30",
                cue_location="Front door or gym",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Heavy rain blocks my outdoor walk or run",
                        action="Complete a 20-minute indoor bodyweight circuit at home.",
                    ),
                    IfThenPlan(
                        trigger="Morning schedule gets disrupted",
                        action="Take a brisk 20-minute walk immediately after dinner.",
                    ),
                ],
                scales_with_availability=True,
            ),
        ),
        tasks=(
            BlueprintTaskTemplate(
                title="Record baseline weight, waist measurement, and staple grocery list",
                notes="Weigh in the morning after waking and stock high-protein staples for week 1.",
                phase_id="wl_p1",
                phase_label="Baseline Rhythm",
                phase_fraction=0.10,
                estimated_minutes=30,
            ),
            BlueprintTaskTemplate(
                title="Mid-program portion and step-count check",
                notes="Review weekly average weight trend and adjust portions gently if stalled.",
                phase_id="wl_p2",
                phase_label="Steady Deficit",
                phase_fraction=0.50,
                estimated_minutes=25,
            ),
            BlueprintTaskTemplate(
                title="Write sustainable maintenance meal and movement checklist",
                notes="Lock in favorite everyday meals to maintain results effortlessly.",
                phase_id="wl_p3",
                phase_label="Maintenance Lock-In",
                phase_fraction=0.80,
                estimated_minutes=30,
            ),
        ),
    ),
    # 2. Eat Better Every Week
    BlueprintDefinition(
        blueprint_id="eat_better",
        title="Eat Better Every Week",
        tagline="Simple batch prep, whole-food plates, and snack boundaries across 3 phases.",
        why="Fuel daily focus, mood, and long-term health with repeatable home-cooked meals.",
        identity_statement="I am someone who cooks balanced whole-food meals without overcomplicating dinner.",
        color="#4E8A58",
        default_weeks=12,
        checkpoint_cadence="weekly",
        checkpoint_interval_days=7,
        checkpoint_weekday=6,
        expected_lag_days=14,
        disclaimer=HEALTH_DISCLAIMER,
        tags=(
            "eat better",
            "nutrition",
            "healthy eating",
            "diet",
            "cooking",
            "meal prep",
            "produce",
            "vegetables",
            "food",
            "health",
        ),
        default_visibility="private",
        metrics=(
            GoalDraftMetric(
                metric_id="balanced_meals",
                name="Balanced Whole-Food Days",
                unit="sessions",
                measure_kind="cumulative",
                direction="increase",
                baseline=0.0,
                target=66.0,
                min_valid=0.0,
                max_valid=500.0,
                cadence="weekly",
                source_activity_titles=["Daily Produce & Whole-Food Plate"],
                cumulative_source_field="sessions",
            ),
            GoalDraftMetric(
                metric_id="kitchen_milestones",
                name="Kitchen System Milestones",
                unit="milestones",
                measure_kind="milestone",
                direction="increase",
                baseline=0.0,
                target=3.0,
                min_valid=0.0,
                max_valid=10.0,
                cadence="every_two_weeks",
            ),
        ),
        phases=(
            BlueprintPhaseTemplate(
                phase_id="eb_p1",
                title="Prep Foundation",
                weight_weeks=4,
                metric_targets=(("Balanced Whole-Food Days", 20.0), ("Kitchen System Milestones", 1.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="eb_meal_prep",
                        habit_title="Batch Meal Prep Session",
                        daily_target=40,
                        schedule_mode="times_per_week",
                        frequency_target=1,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="eb_p2",
                title="Balanced Plate",
                weight_weeks=4,
                metric_targets=(("Balanced Whole-Food Days", 44.0), ("Kitchen System Milestones", 2.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="eb_meal_prep",
                        habit_title="Batch Meal Prep Session",
                        daily_target=45,
                        schedule_mode="times_per_week",
                        frequency_target=2,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="eb_p3",
                title="Sustainable Routine",
                weight_weeks=4,
                metric_targets=(("Balanced Whole-Food Days", 66.0), ("Kitchen System Milestones", 3.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="eb_meal_prep",
                        habit_title="Batch Meal Prep Session",
                        daily_target=40,
                        schedule_mode="times_per_week",
                        frequency_target=2,
                        schedule_days=[],
                    ),
                ),
            ),
        ),
        habits=(
            GoalDraftHabit(
                activity_id="eb_produce",
                title="Daily Produce & Whole-Food Plate",
                kind="yes_no",
                daily_target=1,
                target_unit="yes_no",
                schedule_mode="fixed_days",
                schedule_days=[0, 1, 2, 3, 4, 5, 6],
                minimum_version="Add one piece of fruit or handful of greens to your next meal.",
                cue_time="12:30",
                cue_location="Kitchen",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Fresh produce runs low before grocery day",
                        action="Steam a bag of frozen mixed vegetables to pair with dinner.",
                    ),
                    IfThenPlan(
                        trigger="Lunch break is shorter than 15 minutes",
                        action="Eat pre-portioned Greek yogurt, mixed nuts, and an apple.",
                    ),
                ],
                scales_with_availability=False,
            ),
            GoalDraftHabit(
                activity_id="eb_avoid_upf",
                title="Avoid Ultra-Processed Snacks",
                kind="avoid",
                daily_target=1,
                target_unit="avoid",
                schedule_mode="fixed_days",
                schedule_days=[0, 1, 2, 3, 4, 5, 6],
                minimum_version="Keep fruit and unsalted nuts on the front shelf at eye level.",
                cue_time="15:30",
                cue_location="Pantry",
                friction_plan="Remove single-serve chips and candy from desk drawers and car console.",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Mid-afternoon energy dips at my desk",
                        action="Eat pre-portioned almonds with fruit and drink a glass of water.",
                    ),
                    IfThenPlan(
                        trigger="I head to the grocery store feeling hungry",
                        action="Eat a quick protein snack first and stick strictly to the written list.",
                    ),
                ],
                scales_with_availability=False,
            ),
            GoalDraftHabit(
                activity_id="eb_meal_prep",
                title="Batch Meal Prep Session",
                kind="duration",
                daily_target=45,
                target_unit="minutes",
                schedule_mode="times_per_week",
                frequency_target=2,
                schedule_days=[],
                quick_increments=[15, 30, 45],
                minimum_version="Wash and chop one container of vegetables for 2 minutes.",
                cue_time="16:00",
                cue_location="Kitchen counter",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Weekend plans eliminate my Sunday afternoon prep block",
                        action="Run a 20-minute sheet-pan roast on Monday evening instead.",
                    ),
                    IfThenPlan(
                        trigger="I feel too tired to cook complex recipes",
                        action="Assemble overnight oats, rotisserie chicken, and bagged greens in 15 minutes.",
                    ),
                ],
                scales_with_availability=True,
            ),
        ),
        tasks=(
            BlueprintTaskTemplate(
                title="Build a repeatable 5-meal weekly grocery template",
                notes="List breakfast, lunch, and dinner staples that take under 25 minutes.",
                phase_id="eb_p1",
                phase_label="Prep Foundation",
                phase_fraction=0.15,
                estimated_minutes=30,
            ),
            BlueprintTaskTemplate(
                title="Test three 20-minute balanced weeknight dinners",
                notes="Save the quickest two recipes into your regular rotation.",
                phase_id="eb_p2",
                phase_label="Balanced Plate",
                phase_fraction=0.50,
                estimated_minutes=40,
            ),
            BlueprintTaskTemplate(
                title="Audit snack pantry and refresh go-to healthy backups",
                notes="Restock frozen veggies, legumes, nuts, and whole grains.",
                phase_id="eb_p3",
                phase_label="Sustainable Routine",
                phase_fraction=0.80,
                estimated_minutes=25,
            ),
        ),
    ),
    # 3. Build a Gym Habit
    BlueprintDefinition(
        blueprint_id="gym_habit",
        title="Build a Gym Habit",
        tagline="Gradual 2x -> 3x -> 4x/week strength ramp-up so consistency sticks.",
        why="Build lifelong strength, posture, and workout consistency without early burnout.",
        identity_statement="I am someone who shows up to train consistently and lifts with good form.",
        color="#2B6CB0",
        default_weeks=12,
        checkpoint_cadence="weekly",
        checkpoint_interval_days=7,
        checkpoint_weekday=6,
        expected_lag_days=21,
        disclaimer=HEALTH_DISCLAIMER,
        tags=(
            "gym",
            "strength",
            "workout",
            "lifting",
            "weights",
            "muscle",
            "exercise",
            "fitness",
            "health",
        ),
        default_visibility="private",
        metrics=(
            GoalDraftMetric(
                metric_id="gym_sessions",
                name="Completed Gym Sessions",
                unit="sessions",
                measure_kind="cumulative",
                direction="increase",
                baseline=0.0,
                target=36.0,
                min_valid=0.0,
                max_valid=500.0,
                cadence="weekly",
                source_activity_titles=["Gym Strength Workout"],
                cumulative_source_field="sessions",
            ),
            GoalDraftMetric(
                metric_id="strength_milestones",
                name="Strength Routine Milestones",
                unit="milestones",
                measure_kind="milestone",
                direction="increase",
                baseline=0.0,
                target=3.0,
                min_valid=0.0,
                max_valid=10.0,
                cadence="every_two_weeks",
            ),
        ),
        phases=(
            BlueprintPhaseTemplate(
                phase_id="gym_p1",
                title="Habit Lock-In 2x/wk",
                weight_weeks=4,
                metric_targets=(("Completed Gym Sessions", 8.0), ("Strength Routine Milestones", 1.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="gym_workout",
                        habit_title="Gym Strength Workout",
                        daily_target=35,
                        schedule_mode="times_per_week",
                        frequency_target=2,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="gym_p2",
                title="Foundation 3x/wk",
                weight_weeks=4,
                metric_targets=(("Completed Gym Sessions", 20.0), ("Strength Routine Milestones", 2.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="gym_workout",
                        habit_title="Gym Strength Workout",
                        daily_target=45,
                        schedule_mode="times_per_week",
                        frequency_target=3,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="gym_p3",
                title="Progression 4x/wk",
                weight_weeks=4,
                metric_targets=(("Completed Gym Sessions", 36.0), ("Strength Routine Milestones", 3.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="gym_workout",
                        habit_title="Gym Strength Workout",
                        daily_target=50,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
        ),
        habits=(
            GoalDraftHabit(
                activity_id="gym_workout",
                title="Gym Strength Workout",
                kind="duration",
                daily_target=45,
                target_unit="minutes",
                schedule_mode="times_per_week",
                frequency_target=4,
                schedule_days=[],
                quick_increments=[20, 35, 45, 60],
                minimum_version="Pack gym bag and do 5 push-ups.",
                cue_time="07:00",
                cue_location="Gym",
                stack_after_text="Right after changing into workout clothes",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Energy feels low after a long workday",
                        action="Commit to a 10-minute warm-up and just the first compound lift.",
                    ),
                    IfThenPlan(
                        trigger="Main squat racks or benches are all occupied",
                        action="Run a 25-minute dumbbell full-body circuit without waiting.",
                    ),
                ],
                scales_with_availability=True,
            ),
            GoalDraftHabit(
                activity_id="gym_mobility",
                title="Mobility & Recovery Stretch",
                kind="duration",
                daily_target=10,
                target_unit="minutes",
                schedule_mode="fixed_days",
                schedule_days=[0, 2, 4],
                quick_increments=[5, 10, 15],
                minimum_version="Do 2 minutes of shoulder circles and hip openers.",
                cue_time="20:30",
                cue_location="Living room floor",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Evening schedule runs past 21:30",
                        action="Do 3 minutes of gentle hamstring and thoracic stretches before sleep.",
                    ),
                    IfThenPlan(
                        trigger="Muscles feel extra sore after a heavy session",
                        action="Swap stretching for 10 minutes of light foam rolling and walking.",
                    ),
                ],
                scales_with_availability=True,
            ),
        ),
        tasks=(
            BlueprintTaskTemplate(
                title="Pack dedicated gym bag and pick a simple 3-lift starter plan",
                notes="Prepare shoes, water bottle, and a clear workout card before session 1.",
                phase_id="gym_p1",
                phase_label="Habit Lock-In 2x/wk",
                phase_fraction=0.10,
                estimated_minutes=30,
            ),
            BlueprintTaskTemplate(
                title="Record baseline working weights for lower, push, and pull",
                notes="Log comfortable 8-rep weights so progression stays measurable.",
                phase_id="gym_p2",
                phase_label="Foundation 3x/wk",
                phase_fraction=0.45,
                estimated_minutes=20,
            ),
            BlueprintTaskTemplate(
                title="Review training log and schedule next 4-week overload split",
                notes="Celebrate consistency and adjust volume to fit upcoming calendar.",
                phase_id="gym_p3",
                phase_label="Progression 4x/wk",
                phase_fraction=0.80,
                estimated_minutes=25,
            ),
        ),
    ),
    # 4. Run a Marathon (4 phases: Base -> Build -> Peak -> Taper with realistic Peak -> Taper dip)
    BlueprintDefinition(
        blueprint_id="run_marathon",
        title="Run a Marathon",
        tagline="Structured 4-phase Base -> Build -> Peak -> Taper training with realistic race taper.",
        why="Build aerobic durability, pace discipline, and confidence to finish 42.2 km healthy.",
        identity_statement="I am a disciplined endurance runner who respects easy miles and recovery.",
        color="#C05621",
        default_weeks=20,
        checkpoint_cadence="every_two_weeks",
        checkpoint_interval_days=14,
        checkpoint_weekday=6,
        expected_lag_days=21,
        disclaimer=HEALTH_DISCLAIMER,
        tags=(
            "marathon",
            "running",
            "run",
            "half marathon",
            "race",
            "5k",
            "10k",
            "endurance",
            "cardio",
            "fitness",
            "health",
        ),
        default_visibility="private",
        metrics=(
            GoalDraftMetric(
                metric_id="long_run_km",
                name="Long Run Distance",
                unit="km",
                measure_kind="number",
                direction="increase",
                baseline=10.0,
                target=32.0,
                min_valid=1.0,
                max_valid=50.0,
                cadence="weekly",
            ),
            GoalDraftMetric(
                metric_id="pace_10k_sec",
                name="10K Benchmark Time",
                unit="sec",
                measure_kind="duration_sec",
                direction="decrease",
                baseline=3600.0,
                target=3120.0,
                min_valid=1500.0,
                max_valid=7200.0,
                cadence="monthly",
            ),
            GoalDraftMetric(
                metric_id="total_run_minutes",
                name="Cumulative Run Minutes",
                unit="min",
                measure_kind="cumulative",
                direction="increase",
                baseline=0.0,
                target=3200.0,
                min_valid=0.0,
                max_valid=20000.0,
                cadence="every_two_weeks",
                source_activity_titles=["Structured Aerobic Run"],
                cumulative_source_field="minutes",
            ),
        ),
        phases=(
            BlueprintPhaseTemplate(
                phase_id="mar_p1",
                title="Base",
                weight_weeks=6,
                metric_targets=(
                    ("Long Run Distance", 18.0),
                    ("10K Benchmark Time", 3480.0),
                    ("Cumulative Run Minutes", 800.0),
                ),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="mar_run",
                        habit_title="Structured Aerobic Run",
                        daily_target=40,
                        schedule_mode="times_per_week",
                        frequency_target=3,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="mar_p2",
                title="Build",
                weight_weeks=6,
                metric_targets=(
                    ("Long Run Distance", 26.0),
                    ("10K Benchmark Time", 3300.0),
                    ("Cumulative Run Minutes", 1800.0),
                ),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="mar_run",
                        habit_title="Structured Aerobic Run",
                        daily_target=50,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="mar_p3",
                title="Peak",
                weight_weeks=5,
                metric_targets=(
                    ("Long Run Distance", 34.0),
                    ("10K Benchmark Time", 3180.0),
                    ("Cumulative Run Minutes", 2800.0),
                ),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="mar_run",
                        habit_title="Structured Aerobic Run",
                        daily_target=60,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="mar_p4",
                title="Taper",
                weight_weeks=3,
                metric_targets=(
                    ("Long Run Distance", 18.0),
                    ("10K Benchmark Time", 3120.0),
                    ("Cumulative Run Minutes", 3200.0),
                ),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="mar_run",
                        habit_title="Structured Aerobic Run",
                        daily_target=35,
                        schedule_mode="times_per_week",
                        frequency_target=3,
                        schedule_days=[],
                    ),
                ),
            ),
        ),
        habits=(
            GoalDraftHabit(
                activity_id="mar_run",
                title="Structured Aerobic Run",
                kind="duration",
                daily_target=45,
                target_unit="minutes",
                schedule_mode="times_per_week",
                frequency_target=4,
                schedule_days=[],
                quick_increments=[20, 35, 50, 75],
                minimum_version="Lace up running shoes and jog or brisk-walk for 2 minutes outside.",
                cue_time="06:30",
                cue_location="Front door",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Stormy weather makes outdoor running unsafe",
                        action="Complete a 30-minute indoor treadmill run or easy bike spin.",
                    ),
                    IfThenPlan(
                        trigger="Legs feel unusually heavy at the start of a planned workout",
                        action="Convert the session to half-length easy conversational miles.",
                    ),
                ],
                scales_with_availability=True,
            ),
            GoalDraftHabit(
                activity_id="mar_strength",
                title="Runner Strength & Mobility",
                kind="duration",
                daily_target=20,
                target_unit="minutes",
                schedule_mode="every_n_days",
                frequency_target=3,
                schedule_days=[],
                quick_increments=[10, 20, 30],
                minimum_version="Complete 2 minutes of calf raises and single-leg balance.",
                cue_time="19:00",
                cue_location="Living room mat",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Travel keeps me away from home equipment",
                        action="Do a 10-minute hotel-room calf, glute, and ankle mobility flow.",
                    ),
                    IfThenPlan(
                        trigger="Calves or knees feel tender after a long run",
                        action="Replace strength sets with 10 minutes of gentle mobility work.",
                    ),
                ],
                scales_with_availability=True,
            ),
        ),
        tasks=(
            BlueprintTaskTemplate(
                title="Confirm marathon race registration and running shoe rotation",
                notes="Verify race date, logistics, and cushioned primary training shoes.",
                phase_id="mar_p1",
                phase_label="Base",
                phase_fraction=0.15,
                estimated_minutes=25,
            ),
            BlueprintTaskTemplate(
                title="Run half-marathon tune-up and test race fueling gels",
                notes="Practice carbohydrate and hydration timing at goal marathon effort.",
                phase_id="mar_p2",
                phase_label="Build",
                phase_fraction=0.65,
                estimated_minutes=120,
                is_hard_task=True,
            ),
            BlueprintTaskTemplate(
                title="Complete peak long run with full race-morning breakfast rehearsal",
                notes="Rehearse wake-up timing, clothing, electrolytes, and steady pacing.",
                phase_id="mar_p3",
                phase_label="Peak",
                phase_fraction=0.70,
                estimated_minutes=180,
                is_hard_task=True,
            ),
            BlueprintTaskTemplate(
                title="Pack race kit, pacing band, and taper sleep checklist",
                notes="Lay out bib, socks, fuel belt, and early bedtime schedule.",
                phase_id="mar_p4",
                phase_label="Taper",
                phase_fraction=0.80,
                estimated_minutes=30,
            ),
        ),
    ),
    # 5. Learn a New Profession (non-medical)
    BlueprintDefinition(
        blueprint_id="new_profession",
        title="Learn a New Profession",
        tagline="Focused study hours, portfolio projects, and interview readiness across 3 phases.",
        why="Transition into a new career track through visible proof-of-work and steady deep study.",
        identity_statement="I am a dedicated builder who learns deeply and ships real portfolio work.",
        color="#5A4FCF",
        default_weeks=24,
        checkpoint_cadence="every_two_weeks",
        checkpoint_interval_days=14,
        checkpoint_weekday=6,
        expected_lag_days=21,
        disclaimer="",
        tags=(
            "career",
            "profession",
            "job",
            "coding",
            "software",
            "engineering",
            "data",
            "portfolio",
            "interview",
            "study",
            "certification",
        ),
        default_visibility="private",
        metrics=(
            GoalDraftMetric(
                metric_id="deep_study_hours",
                name="Deep Study Hours",
                unit="hours",
                measure_kind="cumulative",
                direction="increase",
                baseline=0.0,
                target=140.0,
                min_valid=0.0,
                max_valid=5000.0,
                cadence="weekly",
                source_activity_titles=["Deep Skill Study Block"],
                cumulative_source_field="hours",
            ),
            GoalDraftMetric(
                metric_id="career_milestones",
                name="Portfolio & Interview Milestones",
                unit="milestones",
                measure_kind="milestone",
                direction="increase",
                baseline=0.0,
                target=5.0,
                min_valid=0.0,
                max_valid=20.0,
                cadence="every_two_weeks",
            ),
        ),
        phases=(
            BlueprintPhaseTemplate(
                phase_id="prof_p1",
                title="Foundations",
                weight_weeks=8,
                metric_targets=(("Deep Study Hours", 40.0), ("Portfolio & Interview Milestones", 1.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="prof_deep_study",
                        habit_title="Deep Skill Study Block",
                        daily_target=60,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="prof_p2",
                title="Portfolio Projects",
                weight_weeks=10,
                metric_targets=(("Deep Study Hours", 105.0), ("Portfolio & Interview Milestones", 3.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="prof_deep_study",
                        habit_title="Deep Skill Study Block",
                        daily_target=75,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="prof_p3",
                title="Interview Prep",
                weight_weeks=6,
                metric_targets=(("Deep Study Hours", 140.0), ("Portfolio & Interview Milestones", 5.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="prof_deep_study",
                        habit_title="Deep Skill Study Block",
                        daily_target=60,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
        ),
        habits=(
            GoalDraftHabit(
                activity_id="prof_deep_study",
                title="Deep Skill Study Block",
                kind="duration",
                daily_target=60,
                target_unit="minutes",
                schedule_mode="times_per_week",
                frequency_target=4,
                schedule_days=[],
                quick_increments=[25, 45, 60, 90],
                minimum_version="Open project workspace and write one concept note for 2 minutes.",
                cue_time="08:00",
                cue_location="Desk",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Day-job meetings consume my morning study window",
                        action="Run a distraction-free 25-minute evening study sprint after dinner.",
                    ),
                    IfThenPlan(
                        trigger="I feel stuck on a difficult concept or bug",
                        action="Write a 3-bullet problem summary and work through one small example.",
                    ),
                ],
                scales_with_availability=True,
            ),
            GoalDraftHabit(
                activity_id="prof_micro_review",
                title="Daily Concept Micro-Review",
                kind="duration",
                daily_target=10,
                target_unit="minutes",
                schedule_mode="fixed_days",
                schedule_days=[0, 1, 2, 3, 4, 5, 6],
                quick_increments=[5, 10, 15],
                minimum_version="Review 3 key flashcards or study notes for 2 minutes.",
                cue_time="21:00",
                cue_location="Desk or couch",
                if_then_plans=[
                    IfThenPlan(
                        trigger="I am traveling without my laptop",
                        action="Review saved study notes on my phone for 5 minutes.",
                    ),
                    IfThenPlan(
                        trigger="Mental energy is depleted late at night",
                        action="Skim one architecture diagram or summary sheet and stop.",
                    ),
                ],
                scales_with_availability=False,
            ),
        ),
        tasks=(
            BlueprintTaskTemplate(
                title="Map target role skill syllabus and scope two portfolio projects",
                notes="Compare 10 real job descriptions to focus strictly on high-signal skills.",
                phase_id="prof_p1",
                phase_label="Foundations",
                phase_fraction=0.12,
                estimated_minutes=45,
            ),
            BlueprintTaskTemplate(
                title="Ship first end-to-end portfolio project with clear README",
                notes="Include tests, architecture notes, and measurable results.",
                phase_id="prof_p2",
                phase_label="Portfolio Projects",
                phase_fraction=0.45,
                estimated_minutes=90,
                is_hard_task=True,
            ),
            BlueprintTaskTemplate(
                title="Ship second capstone project and tailor target-role resume",
                notes="Highlight quantifiable project outcomes aligned with target roles.",
                phase_id="prof_p2",
                phase_label="Portfolio Projects",
                phase_fraction=0.85,
                estimated_minutes=90,
            ),
            BlueprintTaskTemplate(
                title="Complete three timed mock interviews and close top skill gaps",
                notes="Debrief each mock session with concrete drills for weak areas.",
                phase_id="prof_p3",
                phase_label="Interview Prep",
                phase_fraction=0.70,
                estimated_minutes=60,
                is_hard_task=True,
            ),
        ),
    ),
    # 6. Learn a New Language (non-medical, ordinal CEFR A1..C2 + cumulative hours)
    BlueprintDefinition(
        blueprint_id="new_language",
        title="Learn a New Language",
        tagline="Daily vocabulary review and progressive speaking practice from A1 Core to B1 Fluency.",
        why="Hold confident everyday conversations while traveling, connecting, and working across cultures.",
        identity_statement="I am a daily language speaker who welcomes imperfect real-world practice.",
        color="#0E7C86",
        default_weeks=26,
        checkpoint_cadence="every_two_weeks",
        checkpoint_interval_days=14,
        checkpoint_weekday=6,
        expected_lag_days=28,
        disclaimer="",
        tags=(
            "language",
            "spanish",
            "french",
            "german",
            "italian",
            "portuguese",
            "japanese",
            "mandarin",
            "cefr",
            "speaking",
            "vocabulary",
            "fluency",
        ),
        default_visibility="private",
        metrics=(
            GoalDraftMetric(
                metric_id="cefr_level",
                name="CEFR Proficiency Level",
                unit="CEFR",
                measure_kind="ordinal",
                direction="increase",
                baseline=0.0,
                target=2.0,
                min_valid=0.0,
                max_valid=5.0,
                cadence="monthly",
                ordinal_labels=["A1", "A2", "B1", "B2", "C1", "C2"],
            ),
            GoalDraftMetric(
                metric_id="language_hours",
                name="Listening & Speaking Hours",
                unit="hours",
                measure_kind="cumulative",
                direction="increase",
                baseline=0.0,
                target=110.0,
                min_valid=0.0,
                max_valid=5000.0,
                cadence="weekly",
                source_activity_titles=["Speaking & Listening Practice", "Daily Vocabulary Review"],
                cumulative_source_field="hours",
            ),
        ),
        phases=(
            BlueprintPhaseTemplate(
                phase_id="lang_p1",
                title="A1 Core",
                weight_weeks=8,
                metric_targets=(("CEFR Proficiency Level", 1.0), ("Listening & Speaking Hours", 30.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="lang_speaking",
                        habit_title="Speaking & Listening Practice",
                        daily_target=25,
                        schedule_mode="times_per_week",
                        frequency_target=3,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="lang_p2",
                title="A2 Conversation",
                weight_weeks=10,
                metric_targets=(("CEFR Proficiency Level", 1.5), ("Listening & Speaking Hours", 75.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="lang_speaking",
                        habit_title="Speaking & Listening Practice",
                        daily_target=30,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
            BlueprintPhaseTemplate(
                phase_id="lang_p3",
                title="B1 Fluency",
                weight_weeks=8,
                metric_targets=(("CEFR Proficiency Level", 2.0), ("Listening & Speaking Hours", 110.0)),
                habit_overrides=(
                    DraftPhaseHabitOverride(
                        activity_id="lang_speaking",
                        habit_title="Speaking & Listening Practice",
                        daily_target=35,
                        schedule_mode="times_per_week",
                        frequency_target=4,
                        schedule_days=[],
                    ),
                ),
            ),
        ),
        habits=(
            GoalDraftHabit(
                activity_id="lang_vocab",
                title="Daily Vocabulary Review",
                kind="duration",
                daily_target=15,
                target_unit="minutes",
                schedule_mode="fixed_days",
                schedule_days=[0, 1, 2, 3, 4, 5, 6],
                quick_increments=[5, 10, 15, 20],
                minimum_version="Review 5 spaced-repetition cards aloud for 2 minutes.",
                cue_time="07:45",
                cue_location="Breakfast table",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Morning starts in a rush",
                        action="Review 10 vocabulary cards during lunch break instead.",
                    ),
                    IfThenPlan(
                        trigger="Day ends without opening flashcards",
                        action="Listen to 5 minutes of vocabulary review audio before sleep.",
                    ),
                ],
                scales_with_availability=False,
            ),
            GoalDraftHabit(
                activity_id="lang_speaking",
                title="Speaking & Listening Practice",
                kind="duration",
                daily_target=30,
                target_unit="minutes",
                schedule_mode="times_per_week",
                frequency_target=4,
                schedule_days=[],
                quick_increments=[15, 30, 45],
                minimum_version="Shadow 2 minutes of native audio or record a 2-minute voice note.",
                cue_time="18:30",
                cue_location="Quiet study spot",
                if_then_plans=[
                    IfThenPlan(
                        trigger="Conversation partner or tutor cancels last minute",
                        action="Shadow a 15-minute native podcast episode aloud.",
                    ),
                    IfThenPlan(
                        trigger="I feel shy or tired after work",
                        action="Listen to a 10-minute graded story on a walk and summarize aloud.",
                    ),
                ],
                scales_with_availability=True,
            ),
        ),
        tasks=(
            BlueprintTaskTemplate(
                title="Take baseline CEFR placement check and set up spaced-repetition deck",
                notes="Identify starting level and select top 500 high-frequency phrases.",
                phase_id="lang_p1",
                phase_label="A1 Core",
                phase_fraction=0.08,
                estimated_minutes=30,
            ),
            BlueprintTaskTemplate(
                title="Hold first 15-minute unscripted conversation with a native speaker",
                notes="Focus on everyday topics without switching back to your native language.",
                phase_id="lang_p2",
                phase_label="A2 Conversation",
                phase_fraction=0.50,
                estimated_minutes=30,
                is_hard_task=True,
            ),
            BlueprintTaskTemplate(
                title="Complete 20-minute B1 mock speaking evaluation",
                notes="Record the session and compare fluency against your week-1 baseline.",
                phase_id="lang_p3",
                phase_label="B1 Fluency",
                phase_fraction=0.80,
                estimated_minutes=35,
            ),
        ),
    ),
)

_BLUEPRINTS_BY_ID: dict[str, BlueprintDefinition] = {
    bp.blueprint_id: bp for bp in _BLUEPRINT_CATALOG
}
BLUEPRINT_IDS: tuple[str, ...] = tuple(bp.blueprint_id for bp in _BLUEPRINT_CATALOG)


# ---------------------------------------------------------------------------
# Public Catalog, Fallback Matching & Deterministic Customization API
# ---------------------------------------------------------------------------


def list_blueprints() -> list[BlueprintSummary]:
    """Returns all 6 curated phased starter blueprint summaries in canonical order."""
    return [bp.to_summary() for bp in _BLUEPRINT_CATALOG]


def get_blueprint(blueprint_id: str) -> BlueprintDefinition:
    """Returns a curated `BlueprintDefinition` by ID or raises `BlueprintNotFoundError` (404)."""
    cleaned = (blueprint_id or "").strip().lower()
    found = _BLUEPRINTS_BY_ID.get(cleaned)
    if found is None:
        raise BlueprintNotFoundError(f"Starter blueprint '{blueprint_id}' not found.")
    return found


def suggest_matching_blueprints(
    query_text: str,
    *,
    limit: int = 3,
) -> list[BlueprintSummary]:
    """Deterministically ranks starter blueprints against `query_text` for `503` AI fallback."""
    safe_limit = max(1, min(len(_BLUEPRINT_CATALOG), int(limit)))
    lowered = (query_text or "").strip().lower()
    tokens = set(_WORD_RE.findall(lowered))

    scored: list[tuple[int, int, BlueprintDefinition]] = []
    for order_idx, bp in enumerate(_BLUEPRINT_CATALOG):
        score = 0
        if lowered:
            if bp.blueprint_id.replace("_", " ") in lowered:
                score += 10
            for tag in bp.tags:
                tag_lower = tag.lower()
                if " " in tag_lower:
                    if tag_lower in lowered:
                        score += 6
                elif tag_lower in tokens:
                    score += 4
                elif len(tag_lower) >= 4 and tag_lower in lowered:
                    score += 2
            title_tokens = set(_WORD_RE.findall(bp.title.lower()))
            tagline_tokens = set(_WORD_RE.findall(bp.tagline.lower()))
            score += 3 * len(tokens & title_tokens)
            score += len(tokens & tagline_tokens)
        scored.append((score, -order_idx, bp))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [bp.to_summary() for _, _, bp in scored[:safe_limit]]


def _apply_baseline_overrides(
    metrics: Sequence[GoalDraftMetric],
    baseline_overrides: Mapping[str, float] | None,
    scaling_notes: list[str],
) -> tuple[list[GoalDraftMetric], dict[str, tuple[float, float, float, float]]]:
    """Applies validated baseline overrides while preserving metric direction and bounds.

    Returns `(updated_metrics, rescale_map)` where `rescale_map[metric.name]` holds
    `(orig_baseline, orig_target, new_baseline, new_target)` for proportional phase-target rescaling.
    """
    normalized_overrides: dict[str, float] = {}
    if baseline_overrides:
        for raw_key, raw_val in baseline_overrides.items():
            if isinstance(raw_val, bool) or raw_val is None:
                raise BlueprintValidationError(
                    f"Baseline override for '{raw_key}' must be a finite number."
                )
            try:
                fval = float(raw_val)
            except (TypeError, ValueError) as exc:
                raise BlueprintValidationError(
                    f"Baseline override for '{raw_key}' must be a finite number."
                ) from exc
            if not math.isfinite(fval):
                raise BlueprintValidationError(
                    f"Baseline override for '{raw_key}' must be finite."
                )
            normalized_overrides[str(raw_key).strip().lower()] = fval
            slug = _slugify_key(str(raw_key))
            if slug:
                normalized_overrides[slug] = fval

    updated_metrics: list[GoalDraftMetric] = []
    rescale_map: dict[str, tuple[float, float, float, float]] = {}

    for metric in metrics:
        orig_base = float(metric.baseline)
        orig_target = float(metric.target)
        matched_val: float | None = None
        for key_candidate in (
            (metric.metric_id or "").strip().lower(),
            metric.name.strip().lower(),
            _slugify_key(metric.name),
        ):
            if key_candidate and key_candidate in normalized_overrides:
                matched_val = normalized_overrides[key_candidate]
                break

        if matched_val is None:
            updated_metrics.append(metric.model_copy(deep=True))
            continue

        min_v = float(metric.min_valid) if metric.min_valid is not None else None
        max_v = float(metric.max_valid) if metric.max_valid is not None else None
        if metric.measure_kind == "ordinal":
            max_idx = float(len(metric.ordinal_labels) - 1)
            if not (0.0 <= matched_val <= max_idx):
                raise BlueprintValidationError(
                    f"Baseline override for ordinal metric '{metric.name}' must lie within [0, {int(max_idx)}]."
                )
        if min_v is not None and matched_val < min_v:
            raise BlueprintValidationError(
                f"Baseline override for '{metric.name}' ({matched_val}) is below min_valid ({min_v})."
            )
        if max_v is not None and matched_val > max_v:
            raise BlueprintValidationError(
                f"Baseline override for '{metric.name}' ({matched_val}) exceeds max_valid ({max_v})."
            )

        new_base = round(matched_val, 2)
        new_target = orig_target
        orig_delta = abs(orig_target - orig_base)

        if metric.direction == "increase" and new_base >= new_target:
            candidate_target = round(new_base + orig_delta, 2)
            if metric.measure_kind == "ordinal":
                max_idx = float(len(metric.ordinal_labels) - 1)
                candidate_target = min(max_idx, candidate_target)
            elif max_v is not None:
                candidate_target = min(max_v, candidate_target)
            if candidate_target <= new_base:
                raise BlueprintValidationError(
                    f"Baseline override ({new_base}) leaves no valid upward target for '{metric.name}'."
                )
            new_target = candidate_target
            scaling_notes.append(
                f"Adjusted '{metric.name}' target to {new_target:g} {metric.unit} to stay above your {new_base:g} {metric.unit} baseline."
            )
        elif metric.direction == "decrease" and new_base <= new_target:
            candidate_target = round(new_base - orig_delta, 2)
            if min_v is not None:
                candidate_target = max(min_v, candidate_target)
            if candidate_target >= new_base:
                raise BlueprintValidationError(
                    f"Baseline override ({new_base}) leaves no valid downward target for '{metric.name}'."
                )
            new_target = candidate_target
            scaling_notes.append(
                f"Adjusted '{metric.name}' target to {new_target:g} {metric.unit} to stay below your {new_base:g} {metric.unit} baseline."
            )

        updated_metrics.append(
            metric.model_copy(update={"baseline": new_base, "target": new_target})
        )
        rescale_map[metric.name] = (orig_base, orig_target, new_base, new_target)

    return updated_metrics, rescale_map


def _rescale_phase_metric_target(
    metric_name: str,
    orig_phase_value: float,
    rescale_map: Mapping[str, tuple[float, float, float, float]],
    metrics_by_name: Mapping[str, GoalDraftMetric],
) -> float:
    if metric_name not in rescale_map:
        return float(orig_phase_value)
    orig_base, orig_target, new_base, new_target = rescale_map[metric_name]
    orig_span = orig_target - orig_base
    if abs(orig_span) < 1e-9:
        return new_target
    ratio = (orig_phase_value - orig_base) / orig_span
    scaled = round(new_base + ratio * (new_target - new_base), 2)
    metric = metrics_by_name.get(metric_name)
    if metric is not None:
        if metric.min_valid is not None:
            scaled = max(float(metric.min_valid), scaled)
        if metric.max_valid is not None:
            scaled = min(float(metric.max_valid), scaled)
    return scaled


def customize_blueprint(
    blueprint_id: str,
    *,
    start_date: str | date,
    target_weeks: int | None = None,
    availability_days_per_week: int = 4,
    baseline_overrides: Mapping[str, float] | None = None,
    user: User | None = None,
    repo: StrideRepository | None = None,
    week_monday: str | date | None = None,
) -> BlueprintCustomizeResponse:
    """Deterministically customizes a starter blueprint to horizon, availability, and baselines.

    Guarantees:
    - Contiguous, strictly non-overlapping `GoalDraftPhase` ranges spanning `[start_date, target_date]`.
    - `scales_with_availability=True` habits (and their `PhaseHabitOverride`s) clamp to
      `<= availability_days_per_week` (`times_per_week`) or evenly space `fixed_days`.
    - `scales_with_availability=False` daily lifestyle/`avoid` habits preserve their 7-day cadence
      and record a clear explanation in `scaling_notes`.
    - Output `GoalDraftPlan` validates 100% and commits atomically via `goals_service.create_objective_plan`.
    """
    bp = get_blueprint(blueprint_id)
    start_dt = _coerce_start_date(start_date)

    resolved_weeks = bp.default_weeks if target_weeks is None else target_weeks
    if isinstance(resolved_weeks, bool) or not isinstance(resolved_weeks, int):
        raise BlueprintValidationError("target_weeks must be an integer between 2 and 104.")
    if not (MIN_TARGET_WEEKS <= resolved_weeks <= MAX_TARGET_WEEKS):
        raise BlueprintValidationError(
            f"target_weeks must be between {MIN_TARGET_WEEKS} and {MAX_TARGET_WEEKS}."
        )

    if isinstance(availability_days_per_week, bool) or not isinstance(
        availability_days_per_week, int
    ):
        raise BlueprintValidationError(
            "availability_days_per_week must be an integer between 1 and 7."
        )
    if not (MIN_AVAILABILITY_DAYS <= availability_days_per_week <= MAX_AVAILABILITY_DAYS):
        raise BlueprintValidationError(
            f"availability_days_per_week must be between {MIN_AVAILABILITY_DAYS} and {MAX_AVAILABILITY_DAYS}."
        )

    total_days = resolved_weeks * 7
    target_dt = start_dt + timedelta(days=total_days - 1)
    scaling_notes: list[str] = []

    if resolved_weeks != bp.default_weeks:
        scaling_notes.append(
            f"Scaled {len(bp.phases)} phases proportionally from {bp.default_weeks} weeks to "
            f"{resolved_weeks} weeks ({start_dt.isoformat()} to {target_dt.isoformat()})."
        )

    # 1. Apply optional baseline overrides and build rescaling map for phase metric targets
    scaled_metrics, rescale_map = _apply_baseline_overrides(
        bp.metrics,
        baseline_overrides,
        scaling_notes,
    )
    metrics_by_name = {m.name: m for m in scaled_metrics}

    # 2. Scale habits respecting `scales_with_availability`
    scaled_habits: list[GoalDraftHabit] = []
    habit_scales_by_key: dict[str, bool] = {}
    habit_mode_by_key: dict[str, str] = {}

    for habit in bp.habits:
        if habit.activity_id:
            habit_scales_by_key[habit.activity_id] = habit.scales_with_availability
            habit_mode_by_key[habit.activity_id] = habit.schedule_mode
        habit_scales_by_key[habit.title] = habit.scales_with_availability
        habit_mode_by_key[habit.title] = habit.schedule_mode

        if not habit.scales_with_availability:
            scaled_habits.append(habit.model_copy(deep=True))
            if availability_days_per_week < 7:
                scaling_notes.append(
                    f"Kept '{habit.title}' on its daily cadence despite {availability_days_per_week}-day "
                    "availability because daily lifestyle habits work best without off-days."
                )
            continue

        if habit.schedule_mode == "times_per_week":
            orig_freq = int(habit.frequency_target or 1)
            new_freq = min(orig_freq, availability_days_per_week)
            scaled_habits.append(habit.model_copy(update={"frequency_target": new_freq}))
            if new_freq < orig_freq:
                scaling_notes.append(
                    f"Clamped '{habit.title}' from {orig_freq}x/wk to {new_freq}x/wk to match "
                    f"your {availability_days_per_week}-day weekly availability."
                )
        elif habit.schedule_mode == "fixed_days":
            orig_days = list(habit.schedule_days)
            target_count = min(len(orig_days), availability_days_per_week)
            if target_count < len(orig_days):
                spaced_days = evenly_spaced_weekdays(target_count)
                scaled_habits.append(habit.model_copy(update={"schedule_days": spaced_days}))
                scaling_notes.append(
                    f"Spaced '{habit.title}' evenly across {target_count} days/wk to fit "
                    f"your {availability_days_per_week}-day availability."
                )
            else:
                scaled_habits.append(habit.model_copy(deep=True))
        elif habit.schedule_mode == "every_n_days":
            orig_interval = int(habit.frequency_target or 2)
            min_interval = max(2, math.ceil(7.0 / availability_days_per_week))
            new_interval = min(30, max(orig_interval, min_interval))
            scaled_habits.append(habit.model_copy(update={"frequency_target": new_interval}))
            if new_interval > orig_interval:
                scaling_notes.append(
                    f"Adjusted '{habit.title}' cadence from every {orig_interval}d to every "
                    f"{new_interval}d to fit {availability_days_per_week} days/wk."
                )
        else:
            scaled_habits.append(habit.model_copy(deep=True))

    # 3. Allocate contiguous proportional phase dates and clamp scalable phase overrides
    phase_ranges = allocate_proportional_phase_dates(
        start_dt,
        total_days,
        [p.weight_weeks for p in bp.phases],
    )
    scaled_phases: list[GoalDraftPhase] = []
    phase_bounds_by_id: dict[str, tuple[date, date]] = {}
    clamped_override_notes: set[str] = set()

    for idx, (phase_tpl, (p_start, p_end)) in enumerate(
        zip(bp.phases, phase_ranges, strict=True)
    ):
        phase_bounds_by_id[phase_tpl.phase_id] = (p_start, p_end)
        p_days = (p_end - p_start).days + 1
        p_metric_targets = [
            DraftPhaseMetricTarget(
                metric_name=m_name,
                target_value=_rescale_phase_metric_target(
                    m_name, m_val, rescale_map, metrics_by_name
                ),
            )
            for m_name, m_val in phase_tpl.metric_targets
        ]

        p_overrides: list[DraftPhaseHabitOverride] = []
        for ov in phase_tpl.habit_overrides:
            ov_key = ov.activity_id or ov.habit_title
            scales = habit_scales_by_key.get(ov_key, True)
            if not scales:
                p_overrides.append(ov.model_copy(deep=True))
                continue

            effective_mode = ov.schedule_mode or habit_mode_by_key.get(ov_key, "times_per_week")
            new_freq = ov.frequency_target
            new_days = list(ov.schedule_days) if ov.schedule_days is not None else None

            if effective_mode == "times_per_week" and new_freq is not None:
                clamped_freq = min(int(new_freq), availability_days_per_week)
                if clamped_freq < int(new_freq):
                    clamped_override_notes.add(
                        f"Capped phase ramp-ups for '{ov.habit_title or ov.activity_id}' at "
                        f"{availability_days_per_week}x/wk to respect weekly availability."
                    )
                new_freq = clamped_freq
            elif effective_mode == "fixed_days" and new_days is not None:
                target_cnt = min(len(new_days), availability_days_per_week)
                if target_cnt < len(new_days):
                    new_days = evenly_spaced_weekdays(target_cnt)
                    clamped_override_notes.add(
                        f"Spaced phase schedule for '{ov.habit_title or ov.activity_id}' to "
                        f"{target_cnt} days/wk."
                    )

            p_overrides.append(
                DraftPhaseHabitOverride(
                    activity_id=ov.activity_id,
                    habit_title=ov.habit_title,
                    daily_target=ov.daily_target,
                    schedule_mode=ov.schedule_mode,
                    frequency_target=new_freq,
                    schedule_days=new_days,
                )
            )

        scaled_phases.append(
            GoalDraftPhase(
                phase_id=phase_tpl.phase_id,
                title=phase_tpl.title,
                start_date=p_start.isoformat(),
                end_date=p_end.isoformat(),
                duration_weeks=max(1, round(p_days / 7.0)),
                sort_order=idx,
                metric_targets=p_metric_targets,
                habit_overrides=p_overrides,
            )
        )

    scaling_notes.extend(sorted(clamped_override_notes))

    # 4. Anchor milestone tasks cleanly inside their scaled phase windows
    scaled_tasks: list[GoalDraftTask] = []
    for task_tpl in bp.tasks:
        p_start, p_end = phase_bounds_by_id.get(task_tpl.phase_id, (start_dt, target_dt))
        span_days = max(0, (p_end - p_start).days)
        offset = round(span_days * min(1.0, max(0.0, task_tpl.phase_fraction)))
        due_dt = min(p_end, max(p_start, p_start + timedelta(days=offset)))
        due_iso = due_dt.isoformat()
        scaled_tasks.append(
            GoalDraftTask(
                title=task_tpl.title,
                notes=task_tpl.notes,
                due_date=due_iso,
                planned_date=due_iso,
                due_offset_days=max(0, (due_dt - start_dt).days),
                estimated_minutes=task_tpl.estimated_minutes,
                phase_id=task_tpl.phase_id,
                phase_label=task_tpl.phase_label,
                is_hard_task=task_tpl.is_hard_task,
            )
        )

    # 5. Compute required weekly rate and optional weekly capacity impact
    required_rates = compute_draft_required_weekly_rates(scaled_metrics, total_days)

    draft = GoalDraftPlan(
        title=bp.title,
        why=bp.why,
        identity_statement=bp.identity_statement,
        start_date=start_dt.isoformat(),
        target_date=target_dt.isoformat(),
        color=bp.color,
        blueprint_id=bp.blueprint_id,
        visibility=bp.default_visibility,
        share_measurements_with_household=False,
        checkpoint_cadence=bp.checkpoint_cadence,
        checkpoint_interval_days=bp.checkpoint_interval_days,
        checkpoint_weekday=bp.checkpoint_weekday,
        expected_lag_days=bp.expected_lag_days,
        disclaimer=bp.disclaimer,
        scaling_notes=scaling_notes[:12],
        metrics=scaled_metrics,
        phases=scaled_phases,
        habits=scaled_habits,
        tasks=scaled_tasks,
    )

    weekly_capacity_impact: WeeklyCapacitySummary | None = None
    if user is not None and repo is not None:
        anchor_week = (
            _coerce_start_date(week_monday)
            if week_monday is not None
            else start_dt - timedelta(days=start_dt.weekday())
        )
        weekly_capacity_impact = compute_weekly_capacity_summary(
            repo,
            user,
            anchor_week,
            extra_habits=draft.habits,
            extra_tasks=draft.tasks,
        )

    return BlueprintCustomizeResponse(
        blueprint=bp.to_summary(),
        draft=draft,
        scaling_notes=scaling_notes[:16],
        required_weekly_rate=required_rates,
        disclaimer=bp.disclaimer,
        weekly_capacity_impact=weekly_capacity_impact,
    )
