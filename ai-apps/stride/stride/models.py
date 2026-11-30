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
"""Pydantic v2 domain entities, input allow-lists, PII masking, and API DTOs."""

from __future__ import annotations

import itertools
import math
import re
import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from stride.clock import parse_hhmm_minutes, parse_iso_date, validate_timezone

# ---------------------------------------------------------------------------
# Regex Allow-Lists & Default Seed Constants
# ---------------------------------------------------------------------------

SAFE_TEXT_RE = re.compile(r"^[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f]*$")
ID_RE = re.compile(r"^[a-zA-Z0-9_\-.]{1,64}$")
USER_ID_RE = re.compile(r"^[a-zA-Z0-9_\-.]{1,64}$")
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YEAR_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
HHMM_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
EMAIL_SIMPLE_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Hard nested payload caps (A-13)
USER_PLAN_MAX_METRICS: int = 5
USER_PLAN_MAX_PHASES: int = 8
USER_PLAN_MAX_HABITS: int = 12
USER_PLAN_MAX_TASKS: int = 15
AI_DRAFT_MAX_METRICS: int = 3
AI_DRAFT_MAX_PHASES: int = 4
AI_DRAFT_MAX_HABITS: int = 6
AI_DRAFT_MAX_TASKS: int = 8
MAX_OBJECTIVE_PLAN_WRITES: int = 33
MAX_CHECKPOINT_WRITES: int = 25

DEFAULT_CATEGORY_SPECS: tuple[dict[str, Any], ...] = (
    {
        "slug": "core_work",
        "name": "Core work",
        "color": "#2F66D0",
        "icon": "briefcase",
        "sort_order": 0,
    },
    {
        "slug": "housekeeping",
        "name": "Housekeeping",
        "color": "#E09B2D",
        "icon": "home",
        "sort_order": 1,
    },
    {
        "slug": "self_improvement",
        "name": "Self-improvement",
        "color": "#6C9E78",
        "icon": "spark",
        "sort_order": 2,
    },
    {
        "slug": "other",
        "name": "Other",
        "color": "#D15F3B",
        "icon": "grid",
        "sort_order": 3,
    },
)

# ---------------------------------------------------------------------------
# Helpers & Boundary Validators
# ---------------------------------------------------------------------------


def utc_now_iso() -> str:
    """Returns current UTC timestamp in `YYYY-MM-DDTHH:MM:SSZ` format."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id(prefix: str) -> str:
    """Generates a prefixed 48-bit random identifier matching `ID_RE`."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def mask_email(email: str) -> str:
    """Masks an email (`alex.smith@example.com` -> `a***@example.com`) for PII safety."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if not local or not domain:
        return "***"
    return f"{local[0]}***@{domain}"


def normalize_email(email: str) -> str:
    """Trims, lowercases, and validates an email address."""
    if not isinstance(email, str):
        raise ValueError("Email must be a string.")  # noqa: TRY004 (Pydantic v2 requires ValueError)
    cleaned = email.strip().lower()
    if not cleaned or len(cleaned) > 254 or not SAFE_TEXT_RE.match(cleaned):
        raise ValueError("Invalid email address.")
    if not EMAIL_SIMPLE_RE.match(cleaned):
        raise ValueError(f"Malformed email address: {mask_email(cleaned)}")
    return cleaned


def validate_safe_id(val: Any, *, field_name: str = "id") -> str:
    """Validates a document-safe identifier (no empty string, slashes, `.`/`..`, or `__.*__`)."""
    if not isinstance(val, str):
        raise ValueError(f"Field '{field_name}' must be a string.")  # noqa: TRY004
    cleaned = val.strip()
    if (
        not cleaned
        or cleaned in (".", "..")
        or ".." in cleaned
        or (cleaned.startswith("__") and cleaned.endswith("__") and len(cleaned) >= 4)
        or ID_RE.fullmatch(cleaned) is None
    ):
        raise ValueError(f"Invalid identifier for '{field_name}'.")
    return cleaned


def validate_safe_text(
    val: Any,
    *,
    field_name: str = "text",
    allow_empty: bool = False,
    max_length: int | None = None,
) -> str:
    """Strips surrounding whitespace and rejects ASCII control characters."""
    if not isinstance(val, str):
        raise ValueError(f"Field '{field_name}' must be a string.")  # noqa: TRY004
    cleaned = val.strip()
    if not SAFE_TEXT_RE.match(cleaned):
        raise ValueError(f"Field '{field_name}' contains invalid control characters.")
    if not allow_empty and not cleaned:
        raise ValueError(f"Field '{field_name}' cannot be empty.")
    if max_length is not None and len(cleaned) > max_length:
        raise ValueError(f"Field '{field_name}' exceeds maximum length of {max_length}.")
    return cleaned


def _coerce_safe_id(val: Any) -> str:
    return validate_safe_id(val)


def _coerce_iso_date(val: Any) -> str:
    if not isinstance(val, str):
        raise ValueError("Date must be a YYYY-MM-DD string.")  # noqa: TRY004
    cleaned = val.strip()
    parse_iso_date(cleaned)
    return cleaned


def _coerce_year_month(val: Any) -> str:
    if not isinstance(val, str):
        raise ValueError("year_month must be a YYYY-MM string.")  # noqa: TRY004
    cleaned = val.strip()
    if YEAR_MONTH_RE.fullmatch(cleaned) is None:
        raise ValueError("year_month must match YYYY-MM (01..12).")
    return cleaned


def _coerce_opt_hex_color(val: Any) -> str | None:
    if val is None:
        return None
    if not isinstance(val, str):
        raise ValueError("color must be a #RRGGBB hex string.")  # noqa: TRY004
    cleaned = val.strip()
    if not cleaned:
        return None
    if HEX_COLOR_RE.fullmatch(cleaned) is None:
        raise ValueError("color must match #RRGGBB hex format.")
    return cleaned.upper()


def _validate_weekday_list(
    days: list[int],
    *,
    field_name: str = "schedule_days",
    allow_empty: bool = False,
) -> list[int]:
    if not allow_empty and not days:
        raise ValueError(f"{field_name} must include at least one weekday (0=Mon..6=Sun).")
    for day in days:
        if isinstance(day, bool) or day < 0 or day > 6:
            raise ValueError(f"Weekday {day} in {field_name} out of range 0..6.")
    return sorted(set(days))


def _validate_frequency_spec(
    schedule_mode: ScheduleModeType,
    frequency_target: int | None,
    schedule_days: list[int],
) -> None:
    if schedule_mode == "fixed_days":
        if not schedule_days:
            raise ValueError("fixed_days schedule_mode requires non-empty schedule_days (0..6).")
        if frequency_target is not None and not (1 <= frequency_target <= 7):
            raise ValueError("frequency_target for fixed_days must be between 1 and 7 when provided.")
    elif schedule_mode == "times_per_week":
        if frequency_target is None or not (1 <= frequency_target <= 7):
            raise ValueError("times_per_week requires frequency_target between 1 and 7.")
    elif schedule_mode == "every_n_days":
        if frequency_target is None or not (2 <= frequency_target <= 30):
            raise ValueError("every_n_days requires frequency_target between 2 and 30.")
    elif schedule_mode == "times_per_month" and (
        frequency_target is None or not (1 <= frequency_target <= 31)
    ):
        raise ValueError("times_per_month requires frequency_target between 1 and 31.")


def _validate_weekly_capacity_hours(val: float | None) -> float | None:
    if val is None:
        return None
    if val < 1.0 or val > 112.0:
        raise ValueError("weekly_capacity_hours must be between 1.0 and 112.0 (or null).")
    return val


def _coerce_hhmm(val: Any) -> str:
    if not isinstance(val, str):
        raise ValueError("Time must be an HH:MM string.")  # noqa: TRY004
    cleaned = val.strip()
    parse_hhmm_minutes(cleaned)
    return cleaned


def _coerce_finite_float(val: Any) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError("Numeric value required (boolean/null not allowed).")
    if isinstance(val, str):
        stripped = val.strip()
        if not stripped:
            raise ValueError("Numeric value cannot be empty.")
        val = stripped
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError("Value must be a valid finite number.") from exc
    if not math.isfinite(num):
        raise ValueError("Value must be finite (NaN and Infinity are not allowed).")
    return num


def _reject_bool_int(val: Any) -> Any:
    if isinstance(val, bool) or val is None:
        raise ValueError("Integer value required (boolean/null not allowed).")
    return val


def _reject_bool_opt_int(val: Any) -> Any:
    if isinstance(val, bool):
        raise ValueError("Integer value required (boolean not allowed).")  # noqa: TRY004
    return val


_REASON_ALIASES: dict[str, str] = {
    "avoiding discomfort": "avoiding_discomfort",
    "avoiding_discomfort": "avoiding_discomfort",
    "distracted": "distracted",
    "underestimated time": "underestimated_time",
    "underestimated_time": "underestimated_time",
    "low energy": "low_energy",
    "low_energy": "low_energy",
    "real emergency": "real_emergency",
    "real_emergency": "real_emergency",
}

_CADENCE_ALIASES: dict[str, str] = {
    "daily": "daily",
    "weekly": "weekly",
    "every two weeks": "every_two_weeks",
    "every_two_weeks": "every_two_weeks",
    "biweekly": "every_two_weeks",
    "monthly": "monthly",
}

_PERIOD_ALIASES: dict[str, str] = {
    "today": "today",
    "this week": "this_week",
    "this_week": "this_week",
    "last 7 days": "last_7_days",
    "last_7_days": "last_7_days",
    "last 14 days": "last_14_days",
    "last_14_days": "last_14_days",
    "this month": "this_month",
    "this_month": "this_month",
    "last 30 days": "last_30_days",
    "last_30_days": "last_30_days",
}


def _normalize_reason_code(val: Any) -> Any:
    if isinstance(val, str):
        cleaned = val.strip().lower()
        return _REASON_ALIASES.get(cleaned, val)
    return val


def _normalize_cadence(val: Any) -> Any:
    if isinstance(val, str):
        cleaned = val.strip().lower()
        return _CADENCE_ALIASES.get(cleaned, val)
    return val


def _normalize_period(val: Any) -> Any:
    if isinstance(val, str):
        cleaned = val.strip().lower()
        return _PERIOD_ALIASES.get(cleaned, val)
    return val


# ---------------------------------------------------------------------------
# Annotated Scalar Types & Enumerations
# ---------------------------------------------------------------------------

SafeIdStr = Annotated[str, BeforeValidator(_coerce_safe_id)]
IsoDateStr = Annotated[str, BeforeValidator(_coerce_iso_date)]
YearMonthStr = Annotated[str, BeforeValidator(_coerce_year_month)]
HhmmStr = Annotated[str, BeforeValidator(_coerce_hhmm)]
FiniteFloat = Annotated[float, BeforeValidator(_coerce_finite_float), Field(allow_inf_nan=False)]
SafeInt = Annotated[int, BeforeValidator(_reject_bool_int)]

ToneType = Literal["supportive", "balanced", "direct"]
ThemeType = Literal["light", "dark", "system"]
ReminderChannelType = Literal["web_push", "email"]
CronWindowType = Literal["morning", "midday", "evening"]
HouseholdRoleType = Literal["admin", "member"]
InvitationStatusType = Literal["pending", "accepted", "revoked"]
ActivityKindType = Literal["duration", "count", "yes_no", "avoid"]
TaskStatusType = Literal["todo", "done", "archived"]
TimeEntryOutcomeType = Literal["logged", "done", "minimum", "kept", "slip"]

ScheduleModeType = Literal["fixed_days", "times_per_week", "every_n_days", "times_per_month"]
MeasureKindType = Literal["number", "duration_sec", "ordinal", "milestone", "cumulative"]
CumulativeSourceFieldType = Literal["minutes", "hours", "count", "sessions"]
GoalVisibilityType = Literal["private", "household"]
CheckpointCadenceType = Literal["weekly", "every_two_weeks", "monthly", "custom_days"]
HabitStateType = Literal["building", "maintenance", "paused"]
UrgencyStateType = Literal[
    "met_window",
    "urgent_must_do_today",
    "behind_window",
    "flexible_open",
    "due_today",
    "not_due",
]
DiagnosticVerdictType = Literal[
    "achieved",
    "getting_started",
    "working_on_track",
    "working_behind_pace",
    "plateau_early",
    "plan_adjustment_needed",
    "ahead_despite_gaps",
    "execution_gap",
]
CheckpointAdjustmentActionType = Literal[
    "keep_plan",
    "shrink_targets",
    "adjust_frequency",
    "enter_7d_recovery",
    "extend_phase",
    "add_if_then",
    "add_corrective_task",
    "extend_target_date",
    "graduate_maintenance",
]

RawPostponeReasonLiteral = Literal[
    "avoiding_discomfort",
    "distracted",
    "underestimated_time",
    "low_energy",
    "real_emergency",
]
PostponeReasonCode = Annotated[RawPostponeReasonLiteral, BeforeValidator(_normalize_reason_code)]
ALL_POSTPONE_REASON_CODES: tuple[RawPostponeReasonLiteral, ...] = (
    "avoiding_discomfort",
    "distracted",
    "underestimated_time",
    "low_energy",
    "real_emergency",
)

RawMetricCadenceLiteral = Literal["daily", "weekly", "every_two_weeks", "monthly"]
MetricCadenceType = Annotated[RawMetricCadenceLiteral, BeforeValidator(_normalize_cadence)]

RawCheckinsPeriodLiteral = Literal[
    "this_week",
    "last_7_days",
    "last_14_days",
    "last_30_days",
]
CheckinsPeriodType = Annotated[RawCheckinsPeriodLiteral, BeforeValidator(_normalize_period)]

ScoreEventReasonType = Literal[
    "activity_minutes",
    "activity_check",
    "task_complete",
    "hard_task_bonus",
    "start_timer_bonus",
    "all_due_met_bonus",
    "checkpoint_complete",
    "undo_reversal",
]
GoalStatusType = Literal["active", "paused", "achieved", "archived"]
MetricDirectionType = Literal["increase", "decrease"]
TaskRequestStatusType = Literal["pending", "accepted", "declined", "counter_proposed"]
TaskRequestDecisionType = Literal["accept", "decline", "counter_propose"]
SenderRequestStatusType = Literal["pending", "scheduled", "done", "overdue"]
HardTimerActionType = Literal["start", "finish"]

ActivityKindLiteral = ActivityKindType
CheerCodeLiteral = Literal[
    "streak",
    "consistency",
    "milestone",
    "keep_going",
    "checkin_nudge",
    "phase_milestone",
]
CheerCodeType = CheerCodeLiteral
ALL_CHEER_CODES: tuple[CheerCodeLiteral, ...] = (
    "streak",
    "consistency",
    "milestone",
    "keep_going",
    "checkin_nudge",
    "phase_milestone",
)
CHEER_CODE_LABELS: dict[CheerCodeLiteral, str] = {
    "streak": "Cheering your streak!",
    "consistency": "Cheering your consistency!",
    "milestone": "Celebrating your milestone!",
    "keep_going": "Keep going — one small rep counts!",
    "checkin_nudge": "Checking in — ready for your next review?",
    "phase_milestone": "Celebrating your new phase milestone!",
}
ChainDayStatusLiteral = Literal["met", "minimum", "slip", "missed", "not_due", "pending"]
GoalMomentumStateLiteral = Literal[
    "achieved",
    "getting_started",
    "plateau_stay_course",
    "compounding",
    "effort_gap",
]
GoldilocksRuleLiteral = Literal[
    "scale_down",
    "add_minimum",
    "level_up",
    "extend_phase",
    "enter_recovery",
]

# ---------------------------------------------------------------------------
# 1. SharingSettings, User, UserPublic, SessionRecord & OAuthPendingState
# ---------------------------------------------------------------------------


class SharingSettings(BaseModel):
    """Owner-controlled household sharing flags (4 default ON, 5 opt-in OFF).

    Supports backward-compatible `share_execution_summary` alias synchronized with
    legacy `share_plan_vs_actual` (A-14).
    """

    share_points: bool = True
    share_streaks: bool = True
    share_plan_vs_actual: bool = True
    share_execution_summary: bool = True
    share_sent_task_status: bool = True
    share_measurements: bool = False
    share_task_titles: bool = False
    share_time_entries: bool = False
    share_discipline_score: bool = False
    share_postpone_reasons: bool = False

    @model_validator(mode="before")
    @classmethod
    def _sync_execution_summary_alias(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        copied = dict(data)
        has_legacy = (
            "share_plan_vs_actual" in copied and copied["share_plan_vs_actual"] is not None
        )
        has_new = (
            "share_execution_summary" in copied
            and copied["share_execution_summary"] is not None
        )
        if has_new and not has_legacy:
            copied["share_plan_vs_actual"] = copied["share_execution_summary"]
        elif has_legacy and not has_new:
            copied["share_execution_summary"] = copied["share_plan_vs_actual"]
        elif has_new and has_legacy:
            copied["share_plan_vs_actual"] = copied["share_execution_summary"]
        return copied


class PartialSharingSettings(BaseModel):
    """Partial update payload for `SharingSettings`."""

    share_points: bool | None = None
    share_streaks: bool | None = None
    share_plan_vs_actual: bool | None = None
    share_execution_summary: bool | None = None
    share_sent_task_status: bool | None = None
    share_measurements: bool | None = None
    share_task_titles: bool | None = None
    share_time_entries: bool | None = None
    share_discipline_score: bool | None = None
    share_postpone_reasons: bool | None = None

    @model_validator(mode="after")
    def _sync_partial_execution_alias(self) -> PartialSharingSettings:
        if self.share_execution_summary is not None and self.share_plan_vs_actual is None:
            self.share_plan_vs_actual = self.share_execution_summary
        elif self.share_plan_vs_actual is not None and self.share_execution_summary is None:
            self.share_execution_summary = self.share_plan_vs_actual
        elif (
            self.share_execution_summary is not None
            and self.share_plan_vs_actual is not None
        ):
            self.share_plan_vs_actual = self.share_execution_summary
        return self


class UserPublic(BaseModel):
    """Client-safe user profile projection exposing `email_masked` (never raw `email`)."""

    user_id: SafeIdStr
    email_masked: str = Field(min_length=3, max_length=120)
    name: str = Field(min_length=1, max_length=80)
    timezone: str = Field(default="America/Los_Angeles", min_length=1, max_length=64)
    weekly_capacity_hours: FiniteFloat | None = Field(default=15.0)
    drift_alert_threshold_pct: SafeInt = Field(default=60, ge=0, le=100)
    weekly_accountability_digest: bool = Field(default=True)
    tone: ToneType = Field(default="balanced")
    theme: ThemeType = Field(default="light")
    sound_enabled: bool = Field(default=True)
    motion_enabled: bool = Field(default=True)
    quiet_hours_start: HhmmStr = Field(default="22:00")
    quiet_hours_end: HhmmStr = Field(default="07:00")
    reminder_channels: list[ReminderChannelType] = Field(default_factory=lambda: ["web_push"])
    sharing: SharingSettings = Field(default_factory=SharingSettings)
    streak_freezes_available: SafeInt = Field(default=1, ge=0, le=5)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("email_masked", mode="before")
    @classmethod
    def _ensure_masked(cls, v: Any) -> str:
        if not isinstance(v, str):
            return "***"
        if "@" in v and "***" not in v:
            return mask_email(v)
        return v.strip() or "***"

    @field_validator("weekly_capacity_hours")
    @classmethod
    def _check_capacity_hours(cls, v: float | None) -> float | None:
        return _validate_weekly_capacity_hours(v)

    @classmethod
    def from_user(cls, user: User) -> UserPublic:
        return user.to_public()


class User(BaseModel):
    """Server-side persisted tenant user record."""

    user_id: SafeIdStr
    google_sub: str | None = Field(default=None, max_length=128)
    email: str = Field(min_length=3, max_length=254)
    email_masked: str = Field(default="", max_length=120)
    name: str = Field(min_length=1, max_length=80)
    timezone: str = Field(default="America/Los_Angeles", min_length=1, max_length=64)
    weekly_capacity_hours: FiniteFloat | None = Field(default=15.0)
    drift_alert_threshold_pct: SafeInt = Field(default=60, ge=0, le=100)
    weekly_accountability_digest: bool = Field(default=True)
    tone: ToneType = Field(default="balanced")
    theme: ThemeType = Field(default="light")
    sound_enabled: bool = Field(default=True)
    motion_enabled: bool = Field(default=True)
    quiet_hours_start: HhmmStr = Field(default="22:00")
    quiet_hours_end: HhmmStr = Field(default="07:00")
    reminder_channels: list[ReminderChannelType] = Field(default_factory=lambda: ["web_push"])
    sharing: SharingSettings = Field(default_factory=SharingSettings)
    streak_freezes_available: SafeInt = Field(default=1, ge=0, le=5)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, v: str) -> str:
        return normalize_email(v)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)

    @field_validator("timezone")
    @classmethod
    def _clean_timezone(cls, v: str) -> str:
        cleaned = v.strip()
        validate_timezone(cleaned)
        return cleaned

    @field_validator("weekly_capacity_hours")
    @classmethod
    def _check_capacity_hours(cls, v: float | None) -> float | None:
        return _validate_weekly_capacity_hours(v)

    @model_validator(mode="after")
    def _validate_user_invariants(self) -> User:
        self.email_masked = mask_email(self.email)
        return self

    def to_public(self) -> UserPublic:
        """Returns a safe `UserPublic` DTO with raw `email` and `google_sub` stripped."""
        return UserPublic(
            user_id=self.user_id,
            email_masked=mask_email(self.email),
            name=self.name,
            timezone=self.timezone,
            weekly_capacity_hours=self.weekly_capacity_hours,
            drift_alert_threshold_pct=self.drift_alert_threshold_pct,
            weekly_accountability_digest=self.weekly_accountability_digest,
            tone=self.tone,
            theme=self.theme,
            sound_enabled=self.sound_enabled,
            motion_enabled=self.motion_enabled,
            quiet_hours_start=self.quiet_hours_start,
            quiet_hours_end=self.quiet_hours_end,
            reminder_channels=list(self.reminder_channels),
            sharing=self.sharing.model_copy(),
            streak_freezes_available=self.streak_freezes_available,
            created_at=self.created_at,
        )


class SessionRecord(BaseModel):
    """Persisted server-side session keyed by SHA-256 hex hash of raw cookie token."""

    session_hash: str = Field(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")
    user_id: SafeIdStr
    csrf_token: str = Field(min_length=16, max_length=160)
    created_at: FiniteFloat
    expires_at: FiniteFloat


Session = SessionRecord


class OAuthPendingState(BaseModel):
    """Short-lived OAuth 2.0 PKCE, CSRF state, and OIDC nonce record."""

    state: str = Field(min_length=16, max_length=128)
    code_verifier: str = Field(min_length=43, max_length=128)
    nonce: str = Field(min_length=16, max_length=128)
    redirect_after: str = Field(default="/", max_length=512)
    redirect_uri: str = Field(default="", max_length=512)
    created_at: FiniteFloat = Field(default_factory=lambda: datetime.now(UTC).timestamp())
    expires_at: FiniteFloat


# ---------------------------------------------------------------------------
# 2. Household, Membership & HouseholdInvitation
# ---------------------------------------------------------------------------


class Household(BaseModel):
    """Family/household collaboration boundary."""

    household_id: SafeIdStr = Field(default_factory=lambda: new_id("hh"))
    name: str = Field(min_length=1, max_length=80)
    created_by_user_id: SafeIdStr
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)


class Membership(BaseModel):
    """User membership and role (`admin` or `member`) inside a `Household`."""

    household_id: SafeIdStr
    user_id: SafeIdStr
    role: HouseholdRoleType = Field(default="member")
    joined_at: str = Field(default_factory=utc_now_iso)


class HouseholdInvitation(BaseModel):
    """Email-based household invitation gating invite-only sign-in and household join."""

    invite_id: SafeIdStr = Field(default_factory=lambda: new_id("inv"))
    household_id: SafeIdStr
    invited_email_normalized: str = Field(min_length=3, max_length=254)
    invited_email_masked: str = Field(default="", max_length=120)
    role: HouseholdRoleType = Field(default="member")
    invited_by_user_id: SafeIdStr
    status: InvitationStatusType = Field(default="pending")
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("invited_email_normalized")
    @classmethod
    def _clean_invited_email(cls, v: str) -> str:
        return normalize_email(v)

    @model_validator(mode="after")
    def _populate_masked_email(self) -> HouseholdInvitation:
        self.invited_email_masked = mask_email(self.invited_email_normalized)
        return self

    def to_public_dict(self) -> dict[str, Any]:
        """Serializes invitation with masked email only (omits raw `invited_email_normalized`)."""
        return {
            "invite_id": self.invite_id,
            "household_id": self.household_id,
            "invited_email_masked": mask_email(self.invited_email_normalized),
            "role": self.role,
            "invited_by_user_id": self.invited_by_user_id,
            "status": self.status,
            "created_at": self.created_at,
        }


Invitation = HouseholdInvitation

# ---------------------------------------------------------------------------
# 3. Category
# ---------------------------------------------------------------------------


class Category(BaseModel):
    """User-defined category with single color token (`#RRGGBB`) and icon."""

    category_id: SafeIdStr = Field(default_factory=lambda: new_id("cat"))
    user_id: SafeIdStr
    name: str = Field(min_length=1, max_length=40)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    icon: str = Field(default="circle", min_length=1, max_length=32)
    sort_order: SafeInt = Field(default=0, ge=0, le=1000)
    archived: bool = Field(default=False)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=40)

    @field_validator("icon")
    @classmethod
    def _clean_icon(cls, v: str) -> str:
        return validate_safe_text(v, field_name="icon", max_length=32)


# ---------------------------------------------------------------------------
# 4. FrequencyRule, IfThenPlan, Activity, Task, TimeEntry, Rollups, Review, ScoreEvent
# ---------------------------------------------------------------------------


class FrequencyRule(BaseModel):
    """Immutable effective-dated habit schedule & daily-target rule (A-28)."""

    effective_date: IsoDateStr
    schedule_mode: ScheduleModeType = Field(default="fixed_days")
    frequency_target: SafeInt | None = Field(default=None)
    schedule_days: list[SafeInt] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    daily_target: SafeInt = Field(default=1, ge=1, le=10000)

    @field_validator("schedule_days")
    @classmethod
    def _validate_days(cls, v: list[int]) -> list[int]:
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @model_validator(mode="after")
    def _validate_mode_spec(self) -> FrequencyRule:
        _validate_frequency_spec(self.schedule_mode, self.frequency_target, self.schedule_days)
        return self


class IfThenPlan(BaseModel):
    """Implementation-intention obstacle backup plan (`If <trigger>, then <action>`) (A-07)."""

    trigger: str = Field(min_length=1, max_length=120)
    action: str = Field(min_length=1, max_length=160)

    @field_validator("trigger")
    @classmethod
    def _clean_trigger(cls, v: str) -> str:
        return validate_safe_text(v, field_name="trigger", max_length=120)

    @field_validator("action")
    @classmethod
    def _clean_action(cls, v: str) -> str:
        return validate_safe_text(v, field_name="action", max_length=160)


class PhaseHabitOverride(BaseModel):
    """Per-phase habit target or frequency override applied automatically by date (Q1, A-23)."""

    activity_id: SafeIdStr
    daily_target: SafeInt | None = Field(default=None, ge=1, le=10000)
    schedule_mode: ScheduleModeType | None = Field(default=None)
    frequency_target: SafeInt | None = Field(default=None)
    schedule_days: list[SafeInt] | None = Field(default=None)

    @field_validator("schedule_days")
    @classmethod
    def _validate_opt_days(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @model_validator(mode="after")
    def _validate_override_mode(self) -> PhaseHabitOverride:
        if self.schedule_mode is not None:
            if self.schedule_mode == "fixed_days":
                if self.schedule_days is not None and not self.schedule_days:
                    raise ValueError(
                        "fixed_days override requires non-empty schedule_days when provided."
                    )
                if self.frequency_target is not None and not (1 <= self.frequency_target <= 7):
                    raise ValueError(
                        "frequency_target for fixed_days must be between 1 and 7 when provided."
                    )
            else:
                _validate_frequency_spec(
                    self.schedule_mode,
                    self.frequency_target,
                    self.schedule_days or [],
                )
        elif self.frequency_target is not None and not (1 <= self.frequency_target <= 31):
            raise ValueError("frequency_target must be between 1 and 31.")
        return self


class GoalPhase(BaseModel):
    """Structured multi-stage phase within a `Goal` (`<= 8` non-overlapping phases) (Q1, A-23)."""

    phase_id: SafeIdStr = Field(default_factory=lambda: new_id("phs"))
    title: str = Field(min_length=1, max_length=80)
    start_date: IsoDateStr
    end_date: IsoDateStr
    sort_order: SafeInt = Field(default=0, ge=0, le=100)
    metric_targets: dict[str, FiniteFloat] = Field(default_factory=dict)
    habit_overrides: list[PhaseHabitOverride] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=80)

    @field_validator("metric_targets")
    @classmethod
    def _validate_metric_targets(cls, v: dict[str, float]) -> dict[str, float]:
        if len(v) > 20:
            raise ValueError("metric_targets cannot contain more than 20 entries.")
        cleaned: dict[str, float] = {}
        for key, val in v.items():
            safe_k = validate_safe_id(key, field_name="metric_id")
            cleaned[safe_k] = _coerce_finite_float(val)
        return cleaned

    @field_validator("habit_overrides")
    @classmethod
    def _validate_habit_overrides(
        cls, v: list[PhaseHabitOverride]
    ) -> list[PhaseHabitOverride]:
        if len(v) > 24:
            raise ValueError("habit_overrides cannot contain more than 24 entries.")
        seen: set[str] = set()
        for ov in v:
            if ov.activity_id in seen:
                raise ValueError(
                    f"Duplicate activity_id '{ov.activity_id}' in phase habit_overrides."
                )
            seen.add(ov.activity_id)
        return v

    @model_validator(mode="after")
    def _validate_date_bounds(self) -> GoalPhase:
        if parse_iso_date(self.start_date) > parse_iso_date(self.end_date):
            raise ValueError("GoalPhase start_date must be <= end_date.")
        return self


class HabitDaySummary(BaseModel):
    """Single calendar-day habit execution summary stored inside `HabitMonthRollup` (A-01)."""

    local_date: IsoDateStr
    logged_minutes: SafeInt = Field(default=0, ge=0)
    logged_count: SafeInt = Field(default=0, ge=0)
    has_done: bool = False
    has_minimum: bool = False
    has_kept: bool = False
    has_slip: bool = False
    is_met: bool = False
    entry_count: SafeInt = Field(default=0, ge=0)


class HabitMonthRollup(BaseModel):
    """Compact per-(user_id, activity_id, YYYY-MM) rollup (`<= 31` days, `< 4 KB`) (A-01)."""

    user_id: SafeIdStr
    activity_id: SafeIdStr
    year_month: YearMonthStr
    days: dict[str, HabitDaySummary] = Field(default_factory=dict)
    updated_at: str = Field(default="")

    @model_validator(mode="after")
    def _validate_month_days(self) -> HabitMonthRollup:
        if len(self.days) > 31:
            raise ValueError("HabitMonthRollup days cannot exceed 31 entries.")
        prefix = f"{self.year_month}-"
        for day_key, summary in self.days.items():
            parse_iso_date(day_key)
            if not day_key.startswith(prefix):
                raise ValueError(
                    f"Day key '{day_key}' does not belong to year_month '{self.year_month}'."
                )
            if summary.local_date != day_key:
                raise ValueError(
                    f"HabitDaySummary.local_date '{summary.local_date}' must match key '{day_key}'."
                )
        return self


class CheckpointMetricSnapshot(BaseModel):
    """Metric pace snapshot captured when a `Checkpoint` is previewed or persisted."""

    metric_id: SafeIdStr
    metric_name: str = Field(default="", max_length=80)
    measure_kind: MeasureKindType = Field(default="number")
    unit: str = Field(default="", max_length=24)
    recorded_value: FiniteFloat
    expected_value: FiniteFloat | None = Field(default=None)
    actual_progress_pct: FiniteFloat = Field(default=0.0)
    expected_progress_pct: FiniteFloat | None = Field(default=None)
    pace_delta_pct: FiniteFloat | None = Field(default=None)
    projected_completion_date: IsoDateStr | None = Field(default=None)

    @field_validator("metric_name", mode="before")
    @classmethod
    def _clean_metric_name(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="metric_name", allow_empty=True, max_length=80)

    @field_validator("unit", mode="before")
    @classmethod
    def _clean_unit(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="unit", allow_empty=True, max_length=24)


class Checkpoint(BaseModel):
    """Persisted objective checkpoint review deduplicated by `(user_id, idempotency_key)`."""

    checkpoint_id: SafeIdStr = Field(default_factory=lambda: new_id("chk"))
    goal_id: SafeIdStr
    user_id: SafeIdStr
    local_date: IsoDateStr
    window_start_date: IsoDateStr
    window_end_date: IsoDateStr
    idempotency_key: str = Field(min_length=1, max_length=128)
    planned_actions: SafeInt = Field(default=0, ge=0)
    completed_actions: SafeInt = Field(default=0, ge=0)
    minimum_rescued_actions: SafeInt = Field(default=0, ge=0)
    missed_actions: SafeInt = Field(default=0, ge=0)
    adherence_pct: FiniteFloat = Field(default=0.0, ge=0.0, le=100.0)
    verdict: DiagnosticVerdictType = Field(default="getting_started")
    metric_snapshots: list[CheckpointMetricSnapshot] = Field(default_factory=list)
    reflection_note: str = Field(default="", max_length=600)
    obstacle_note: str = Field(default="", max_length=400)
    adjustments_applied: list[str] = Field(default_factory=list)
    active_phase_id: SafeIdStr | None = Field(default=None)
    points_awarded: SafeInt = Field(default=0, ge=0)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("idempotency_key")
    @classmethod
    def _clean_idem_key(cls, v: str) -> str:
        return validate_safe_text(v, field_name="idempotency_key", max_length=128)

    @field_validator("reflection_note", mode="before")
    @classmethod
    def _clean_reflection_note(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="reflection_note", allow_empty=True, max_length=600)

    @field_validator("obstacle_note", mode="before")
    @classmethod
    def _clean_obstacle_note(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="obstacle_note", allow_empty=True, max_length=400)

    @field_validator("adjustments_applied")
    @classmethod
    def _clean_adjustments_applied(cls, v: list[str]) -> list[str]:
        if len(v) > 20:
            raise ValueError("adjustments_applied cannot exceed 20 items.")
        return [
            validate_safe_text(item, field_name="adjustment", max_length=160)
            for item in v
        ]

    @model_validator(mode="after")
    def _validate_window(self) -> Checkpoint:
        if parse_iso_date(self.window_start_date) > parse_iso_date(self.window_end_date):
            raise ValueError("Checkpoint window_start_date must be <= window_end_date.")
        return self


class AiDraftUsage(BaseModel):
    """Persisted per-user daily counter for optional AI plan drafting quota (A-17)."""

    user_id: SafeIdStr
    local_date: IsoDateStr
    request_count: SafeInt = Field(default=0, ge=0)
    updated_at: str = Field(default="")


class Activity(BaseModel):
    """Recurring scheduled activity (`duration`, `count`, `yes_no`, or `avoid`)."""

    activity_id: SafeIdStr = Field(default_factory=lambda: new_id("act"))
    user_id: SafeIdStr
    category_id: SafeIdStr | None = Field(default=None)
    goal_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=120)
    kind: ActivityKindType = Field(default="duration")
    daily_target: SafeInt = Field(default=30, ge=1, le=10000)
    target_unit: str = Field(default="", max_length=24)
    schedule_mode: ScheduleModeType = Field(default="fixed_days")
    frequency_target: SafeInt | None = Field(default=None)
    schedule_days: list[SafeInt] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    cycle_anchor_date: IsoDateStr | None = Field(default=None)
    frequency_history: list[FrequencyRule] = Field(default_factory=list)
    quick_increments: list[SafeInt] = Field(default_factory=lambda: [15, 30, 60])
    minimum_version: str = Field(default="", max_length=160)
    if_then_plans: list[IfThenPlan] = Field(default_factory=list)
    planned_week_days: list[SafeInt] = Field(default_factory=list)
    habit_state: HabitStateType = Field(default="building")
    recovery_until_date: IsoDateStr | None = Field(default=None)
    identity_label: str = Field(default="", max_length=80)
    cue_time: HhmmStr | None = Field(default=None)
    cue_location: str = Field(default="", max_length=80)
    stack_after_activity_id: SafeIdStr | None = Field(default=None)
    stack_after_text: str = Field(default="", max_length=100)
    reward_bundle: str = Field(default="", max_length=120)
    friction_plan: str = Field(default="", max_length=160)
    created_local_date: IsoDateStr
    archived: bool = Field(default=False)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=120)

    @field_validator("target_unit", mode="before")
    @classmethod
    def _clean_target_unit(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="target_unit", allow_empty=True, max_length=24)

    @field_validator("minimum_version", mode="before")
    @classmethod
    def _clean_min_version(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="minimum_version", allow_empty=True, max_length=160)

    @field_validator("identity_label", mode="before")
    @classmethod
    def _clean_identity_label(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="identity_label", allow_empty=True, max_length=80)

    @field_validator("cue_time", mode="before")
    @classmethod
    def _clean_cue_time(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("cue_location", mode="before")
    @classmethod
    def _clean_cue_location(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="cue_location", allow_empty=True, max_length=80)

    @field_validator("stack_after_activity_id", mode="before")
    @classmethod
    def _clean_stack_after_id(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("stack_after_text", mode="before")
    @classmethod
    def _clean_stack_after_text(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="stack_after_text", allow_empty=True, max_length=100)

    @field_validator("reward_bundle", mode="before")
    @classmethod
    def _clean_reward_bundle(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="reward_bundle", allow_empty=True, max_length=120)

    @field_validator("friction_plan", mode="before")
    @classmethod
    def _clean_friction_plan(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="friction_plan", allow_empty=True, max_length=160)

    @field_validator("schedule_days")
    @classmethod
    def _validate_schedule_days(cls, v: list[int]) -> list[int]:
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @field_validator("planned_week_days")
    @classmethod
    def _validate_planned_week_days(cls, v: list[int]) -> list[int]:
        return _validate_weekday_list(v, field_name="planned_week_days", allow_empty=True)

    @field_validator("if_then_plans")
    @classmethod
    def _validate_if_then_plans(cls, v: list[IfThenPlan]) -> list[IfThenPlan]:
        if len(v) > 3:
            raise ValueError("An activity may have at most 3 if_then_plans.")
        return v

    @field_validator("frequency_history")
    @classmethod
    def _validate_frequency_history(cls, v: list[FrequencyRule]) -> list[FrequencyRule]:
        if len(v) > 100:
            raise ValueError("frequency_history cannot exceed 100 entries.")
        return sorted(v, key=lambda rule: rule.effective_date)

    @field_validator("quick_increments")
    @classmethod
    def _validate_quick_increments(cls, v: list[int]) -> list[int]:
        if len(v) > 8:
            raise ValueError("Too many quick_increments (max 8).")
        for inc in v:
            if inc < 1 or inc > 480:
                raise ValueError(f"quick_increment {inc} must be between 1 and 480.")
        return v

    @model_validator(mode="after")
    def _validate_target_by_kind(self) -> Activity:
        _validate_frequency_spec(self.schedule_mode, self.frequency_target, self.schedule_days)
        if self.kind == "duration" and self.daily_target > 1440:
            raise ValueError("Duration activity daily_target cannot exceed 1440 minutes.")
        if self.kind in ("yes_no", "avoid"):
            self.daily_target = 1
        return self


class PostponementRecord(BaseModel):
    """Audit entry recorded whenever a `Task` is postponed to a later date."""

    postponed_at: str = Field(default_factory=utc_now_iso)
    from_date: IsoDateStr | None = Field(default=None)
    to_date: IsoDateStr
    reason_code: PostponeReasonCode


class Task(BaseModel):
    """Actionable one-off, goal/phase milestone, or household-accepted task."""

    task_id: SafeIdStr = Field(default_factory=lambda: new_id("tsk"))
    user_id: SafeIdStr
    category_id: SafeIdStr | None = Field(default=None)
    goal_id: SafeIdStr | None = Field(default=None)
    phase_id: SafeIdStr | None = Field(default=None)
    phase_label: str = Field(default="", max_length=80)
    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(default="", max_length=600)
    due_date: IsoDateStr | None = Field(default=None)
    planned_date: IsoDateStr | None = Field(default=None)
    estimated_minutes: SafeInt = Field(default=30, ge=1, le=480)
    sender_user_id: str | None = Field(default=None, max_length=64)
    sender_name: str | None = Field(default=None, max_length=80)
    source_request_id: str | None = Field(default=None, max_length=64)
    status: TaskStatusType = Field(default="todo")
    carry_over_count: SafeInt = Field(default=0, ge=0)
    is_hard_task: bool = Field(default=False)
    hard_timer_started_at: str | None = Field(default=None, max_length=40)
    hard_timer_completed_at: str | None = Field(default=None, max_length=40)
    completed_at: str | None = Field(default=None, max_length=40)
    completed_local_date: IsoDateStr | None = Field(default=None)
    postponements: list[PostponementRecord] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=160)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="notes", allow_empty=True, max_length=600)

    @field_validator("phase_label", mode="before")
    @classmethod
    def _clean_phase_label(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="phase_label", allow_empty=True, max_length=80)

    @field_validator("sender_name")
    @classmethod
    def _clean_sender_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="sender_name", allow_empty=True, max_length=80) or None


class TimeEntry(BaseModel):
    """Append-only source-of-truth log record deduplicated by `(user_id, idempotency_key)`."""

    entry_id: SafeIdStr = Field(default_factory=lambda: new_id("ent"))
    user_id: SafeIdStr
    activity_id: str | None = Field(default=None, max_length=64)
    task_id: str | None = Field(default=None, max_length=64)
    category_id: SafeIdStr | None = Field(default=None)
    minutes: SafeInt = Field(default=0, ge=0, le=1440)
    count_value: SafeInt = Field(default=0, ge=0, le=10000)
    outcome: TimeEntryOutcomeType = Field(default="logged")
    local_date: IsoDateStr
    logged_late: bool = Field(default=False)
    source: str = Field(default="quick_card", min_length=1, max_length=64)
    idempotency_key: str = Field(min_length=1, max_length=128)
    started_at: str | None = Field(default=None, max_length=40)
    created_at: str = Field(default_factory=utc_now_iso)
    undone_at: str | None = Field(default=None, max_length=40)

    @field_validator("idempotency_key")
    @classmethod
    def _clean_idem_key(cls, v: str) -> str:
        return validate_safe_text(v, field_name="idempotency_key", max_length=128)

    @field_validator("source")
    @classmethod
    def _clean_source(cls, v: str) -> str:
        return validate_safe_text(v, field_name="source", max_length=64)


class DailyRollup(BaseModel):
    """Transactional per-(user_id, local_date, category_id) logged minute aggregate."""

    user_id: SafeIdStr
    local_date: IsoDateStr
    category_id: SafeIdStr
    logged_minutes: SafeInt = Field(default=0, ge=0)
    entry_count: SafeInt = Field(default=0, ge=0)
    updated_at: str = Field(default_factory=utc_now_iso)


class WeeklyReview(BaseModel):
    """5-minute Sunday weekly reflection."""

    review_id: SafeIdStr = Field(default_factory=lambda: new_id("rev"))
    user_id: SafeIdStr
    week_start_date: IsoDateStr
    wins_note: str = Field(default="", max_length=1000)
    misses_note: str = Field(default="", max_length=1000)
    adjustment_note: str = Field(default="", max_length=1000)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("wins_note", "misses_note", "adjustment_note")
    @classmethod
    def _clean_review_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="review_note", allow_empty=True, max_length=1000)


class ScoreEvent(BaseModel):
    """Append-only points ledger record (positive awards and negative undo reversals)."""

    event_id: SafeIdStr = Field(default_factory=lambda: new_id("pts"))
    user_id: SafeIdStr
    local_date: IsoDateStr
    points: SafeInt
    reason: str = Field(min_length=1, max_length=64)
    source_entry_id: str | None = Field(default=None, max_length=64)
    source_task_id: str | None = Field(default=None, max_length=64)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        return validate_safe_text(v, field_name="reason", max_length=64)


# ---------------------------------------------------------------------------
# 5. Goal, Metric, Measurement, TaskRequest & PushSubscription
# ---------------------------------------------------------------------------


class Goal(BaseModel):
    """Outcome objective with optional phased progression, checkpoint cadence, and visibility."""

    goal_id: SafeIdStr = Field(default_factory=lambda: new_id("goal"))
    user_id: SafeIdStr
    title: str = Field(min_length=1, max_length=140)
    why: str = Field(default="", max_length=400)
    identity_statement: str = Field(default="", max_length=160)
    start_date: IsoDateStr | None = Field(default=None)
    target_date: IsoDateStr | None = Field(default=None)
    category_id: SafeIdStr | None = Field(default=None)
    color: str | None = Field(default=None)
    blueprint_id: SafeIdStr | None = Field(default=None)
    visibility: GoalVisibilityType = Field(default="private")
    share_measurements_with_household: bool = Field(default=False)
    phases: list[GoalPhase] = Field(default_factory=list)
    checkpoint_cadence: CheckpointCadenceType = Field(default="weekly")
    checkpoint_interval_days: SafeInt = Field(default=7, ge=1, le=90)
    checkpoint_weekday: SafeInt = Field(default=6, ge=0, le=6)
    next_checkpoint_date: IsoDateStr | None = Field(default=None)
    last_checkpoint_date: IsoDateStr | None = Field(default=None)
    expected_lag_days: SafeInt = Field(default=14, ge=0, le=180)
    linked_activity_ids: list[str] = Field(default_factory=list)
    status: GoalStatusType = Field(default="active")
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=140)

    @field_validator("why")
    @classmethod
    def _clean_why(cls, v: str) -> str:
        return validate_safe_text(v, field_name="why", allow_empty=True, max_length=400)

    @field_validator("color", mode="before")
    @classmethod
    def _clean_color(cls, v: Any) -> str | None:
        return _coerce_opt_hex_color(v)

    @field_validator("identity_statement", mode="before")
    @classmethod
    def _clean_identity_statement(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(
            v,
            field_name="identity_statement",
            allow_empty=True,
            max_length=160,
        )

    @field_validator("linked_activity_ids")
    @classmethod
    def _clean_activity_ids(cls, v: list[str]) -> list[str]:
        cleaned: list[str] = []
        for aid in v:
            item = validate_safe_id(aid, field_name="linked_activity_id")
            if item not in cleaned:
                cleaned.append(item)
        return cleaned

    @model_validator(mode="after")
    def _validate_goal_dates_and_phases(self) -> Goal:
        if (
            self.start_date is not None
            and self.target_date is not None
            and parse_iso_date(self.start_date) > parse_iso_date(self.target_date)
        ):
            raise ValueError("Goal start_date must be <= target_date.")
        if len(self.phases) > USER_PLAN_MAX_PHASES:
            raise ValueError(f"Goal cannot exceed {USER_PLAN_MAX_PHASES} phases.")
        if self.phases:
            seen_ids: set[str] = set()
            for phase in self.phases:
                if phase.phase_id in seen_ids:
                    raise ValueError(f"Duplicate phase_id '{phase.phase_id}' in Goal.phases.")
                seen_ids.add(phase.phase_id)
            ordered = sorted(self.phases, key=lambda p: (p.start_date, p.sort_order, p.phase_id))
            for prev, curr in itertools.pairwise(ordered):
                if parse_iso_date(prev.end_date) >= parse_iso_date(curr.start_date):
                    raise ValueError(
                        f"Overlapping Goal phases: '{prev.title}' ({prev.start_date}..{prev.end_date}) "
                        f"overlaps '{curr.title}' ({curr.start_date}..{curr.end_date})."
                    )
            self.phases = ordered
        return self


def resolve_default_metric_bounds(
    baseline: float,
    target: float,
    min_valid: float | None,
    max_valid: float | None,
) -> tuple[float, float]:
    """Resolves sensible numeric bounds when `min_valid` / `max_valid` are omitted."""
    low_anchor = min(baseline, target)
    high_anchor = max(abs(baseline), abs(target))
    resolved_min = (
        min_valid
        if min_valid is not None
        else (0.0 if low_anchor >= 0.0 else -1_000_000.0)
    )
    resolved_max = (
        max_valid
        if max_valid is not None
        else max(100_000.0, high_anchor * 100.0)
    )
    return resolved_min, resolved_max


class Metric(BaseModel):
    """Directional measurable target across 5 measure kinds with check-in cadence (A-03, A-29)."""

    metric_id: SafeIdStr = Field(default_factory=lambda: new_id("met"))
    goal_id: SafeIdStr
    user_id: SafeIdStr
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=24)
    measure_kind: MeasureKindType = Field(default="number")
    direction: MetricDirectionType
    baseline: FiniteFloat
    target: FiniteFloat
    min_valid: FiniteFloat = Field(default=0.0)
    max_valid: FiniteFloat = Field(default=100_000.0)
    cadence: MetricCadenceType = Field(default="weekly")
    ordinal_labels: list[str] = Field(default_factory=list)
    source_activity_ids: list[SafeIdStr] = Field(default_factory=list)
    cumulative_source_field: CumulativeSourceFieldType = Field(default="minutes")
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)

    @field_validator("unit")
    @classmethod
    def _clean_unit(cls, v: str) -> str:
        return validate_safe_text(v, field_name="unit", max_length=24)

    @field_validator("ordinal_labels")
    @classmethod
    def _clean_ordinal_labels(cls, v: list[str]) -> list[str]:
        if len(v) > 20:
            raise ValueError("ordinal_labels cannot exceed 20 stages.")
        return [
            validate_safe_text(label, field_name="ordinal_label", max_length=40)
            for label in v
        ]

    @field_validator("source_activity_ids")
    @classmethod
    def _dedup_source_activity_ids(cls, v: list[str]) -> list[str]:
        if len(v) > 20:
            raise ValueError("source_activity_ids cannot exceed 20 items.")
        cleaned: list[str] = []
        for aid in v:
            if aid not in cleaned:
                cleaned.append(aid)
        return cleaned

    @model_validator(mode="after")
    def _validate_metric_direction_and_bounds(self) -> Metric:
        if self.direction == "increase" and self.target <= self.baseline:
            raise ValueError("For 'increase' metrics, target must be greater than baseline.")
        if self.direction == "decrease" and self.target >= self.baseline:
            raise ValueError("For 'decrease' metrics, target must be less than baseline.")
        if self.min_valid > self.max_valid:
            raise ValueError("min_valid cannot exceed max_valid.")
        if not (self.min_valid <= self.baseline <= self.max_valid):
            raise ValueError("baseline must lie within [min_valid, max_valid].")
        if not (self.min_valid <= self.target <= self.max_valid):
            raise ValueError("target must lie within [min_valid, max_valid].")
        if self.measure_kind == "ordinal":
            if len(self.ordinal_labels) < 2:
                raise ValueError("Ordinal metrics require at least 2 ordinal_labels.")
            max_idx = float(len(self.ordinal_labels) - 1)
            if not (0.0 <= self.baseline <= max_idx and 0.0 <= self.target <= max_idx):
                raise ValueError(
                    f"Ordinal baseline and target must be indices within [0, {int(max_idx)}]."
                )
        elif self.measure_kind == "duration_sec":
            if self.baseline < 0.0 or self.target < 0.0:
                raise ValueError("duration_sec baseline and target must be >= 0 seconds.")
        elif self.measure_kind in ("milestone", "cumulative") and (
            self.baseline < 0.0 or self.target < 0.0
        ):
            raise ValueError(f"{self.measure_kind} baseline and target must be >= 0.")
        return self


class Measurement(BaseModel):
    """Recorded numeric check-in value for a `Metric`."""

    measurement_id: SafeIdStr = Field(default_factory=lambda: new_id("msr"))
    metric_id: SafeIdStr
    goal_id: SafeIdStr
    user_id: SafeIdStr
    value: FiniteFloat
    local_date: IsoDateStr
    note: str = Field(default="", max_length=300)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("note")
    @classmethod
    def _clean_note(cls, v: str) -> str:
        return validate_safe_text(v, field_name="note", allow_empty=True, max_length=300)


class TaskRequest(BaseModel):
    """Household peer task request supporting accept, decline, and counter-proposal."""

    request_id: SafeIdStr = Field(default_factory=lambda: new_id("req"))
    household_id: SafeIdStr
    sender_user_id: SafeIdStr
    sender_name: str = Field(min_length=1, max_length=80)
    recipient_user_id: SafeIdStr
    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(default="", max_length=500)
    estimated_minutes: SafeInt = Field(default=30, ge=1, le=480)
    suggested_category_id: str | None = Field(default=None, max_length=64)
    suggested_date: IsoDateStr
    counter_proposed_date: IsoDateStr | None = Field(default=None)
    status: TaskRequestStatusType = Field(default="pending")
    decline_reason: PostponeReasonCode | None = Field(default=None)
    spawned_task_id: str | None = Field(default=None, max_length=64)
    created_at: str = Field(default_factory=utc_now_iso)
    decided_at: str | None = Field(default=None, max_length=40)

    @field_validator("sender_name")
    @classmethod
    def _clean_sender_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="sender_name", max_length=80)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=160)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="notes", allow_empty=True, max_length=500)

    @model_validator(mode="after")
    def _check_decline_reason(self) -> TaskRequest:
        if self.status == "declined" and self.decline_reason is None:
            raise ValueError("decline_reason is required when status is 'declined'.")
        return self


class HouseholdCheer(BaseModel):
    """Privacy-gated 1-tap household cheer deduplicated by `(household_id, sender, recipient, local_date)`."""

    cheer_id: SafeIdStr
    household_id: SafeIdStr
    sender_user_id: SafeIdStr
    sender_display_name: str = Field(min_length=1, max_length=80)
    recipient_user_id: SafeIdStr
    recipient_display_name: str = Field(min_length=1, max_length=80)
    cheer_code: CheerCodeLiteral = Field(default="consistency")
    local_date: IsoDateStr
    created_at: FiniteFloat

    @field_validator("sender_display_name")
    @classmethod
    def _clean_sender_display_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="sender_display_name", max_length=80)

    @field_validator("recipient_display_name")
    @classmethod
    def _clean_recipient_display_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="recipient_display_name", max_length=80)


class PushSubscription(BaseModel):
    """RFC 8030 / RFC 8291 Web Push subscription credentials for a user device."""

    subscription_id: SafeIdStr = Field(default_factory=lambda: new_id("sub"))
    user_id: SafeIdStr
    endpoint: str = Field(min_length=8, max_length=2048)
    p256dh: str = Field(min_length=1, max_length=256)
    auth: str = Field(min_length=1, max_length=128)
    user_agent: str = Field(default="", max_length=256)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("endpoint")
    @classmethod
    def _clean_endpoint(cls, v: str) -> str:
        cleaned = validate_safe_text(v, field_name="endpoint", max_length=2048)
        if not cleaned.startswith(
            ("https://", "http://127.0.0.1", "http://localhost", "http://testserver")
        ):
            raise ValueError("Web Push endpoint must be an https:// URL.")
        return cleaned

    @field_validator("p256dh", "auth")
    @classmethod
    def _clean_keys(cls, v: str) -> str:
        return validate_safe_text(v, field_name="push_key", max_length=256)


# ---------------------------------------------------------------------------
# 6. API Request & Response DTOs (M1, M2 & M3)
# ---------------------------------------------------------------------------

# --- M1: Health & Auth ---


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    app: Literal["stride"] = "stride"
    storage_backend: str


class DevPersonaInfo(BaseModel):
    user_id: str
    name: str


class AuthSessionResponse(BaseModel):
    authenticated: bool
    user: UserPublic | None = None
    csrf_token: str | None = None
    local_dev_auth: bool = False
    personas: list[DevPersonaInfo] = Field(default_factory=list)


class DevLoginRequest(BaseModel):
    user_id: SafeIdStr
    email: str | None = Field(default=None, max_length=254)
    name: str | None = Field(default=None, max_length=80)
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("email")
    @classmethod
    def _clean_opt_email(cls, v: str | None) -> str | None:
        return normalize_email(v) if v else None

    @field_validator("name")
    @classmethod
    def _clean_opt_name(cls, v: str | None) -> str | None:
        return validate_safe_text(v, field_name="name", max_length=80) if v else None

    @field_validator("timezone")
    @classmethod
    def _clean_opt_timezone(cls, v: str | None) -> str | None:
        if not v:
            return None
        cleaned = v.strip()
        validate_timezone(cleaned)
        return cleaned


class DevLoginResponse(BaseModel):
    authenticated: Literal[True] = True
    user: UserPublic
    csrf_token: str


class LogoutResponse(BaseModel):
    status: Literal["logged_out"] = "logged_out"


# --- M2: Today, Quick Logging & Tasks ---


class LogEntryRequest(BaseModel):
    activity_id: str | None = Field(default=None, max_length=64)
    task_id: str | None = Field(default=None, max_length=64)
    category_id: SafeIdStr | None = Field(default=None)
    minutes: SafeInt | None = Field(default=None, ge=0, le=1440)
    count_value: SafeInt | None = Field(default=None, ge=0, le=10000)
    outcome: TimeEntryOutcomeType = Field(default="logged")
    local_date: IsoDateStr | None = Field(default=None)
    idempotency_key: str = Field(min_length=1, max_length=128)
    source: str = Field(default="quick_card", min_length=1, max_length=64)
    started_at: str | None = Field(default=None, max_length=40)

    @field_validator("idempotency_key")
    @classmethod
    def _clean_idem_key(cls, v: str) -> str:
        return validate_safe_text(v, field_name="idempotency_key", max_length=128)

    @field_validator("source")
    @classmethod
    def _clean_source(cls, v: str) -> str:
        return validate_safe_text(v, field_name="source", max_length=64)

    @model_validator(mode="after")
    def _require_target_or_category(self) -> LogEntryRequest:
        if self.category_id is None and self.activity_id is None and self.task_id is None:
            raise ValueError("Provide category_id, activity_id, or task_id.")
        return self


class IdentityVoteFeedback(BaseModel):
    goal_id: str | None = None
    goal_title: str = ""
    identity_statement: str
    votes_30d: int
    votes_total: int


class StackedActivityPrompt(BaseModel):
    activity_id: str
    title: str
    category_id: str | None = None
    kind: ActivityKindLiteral
    suggested_minutes: int | None = None
    minimum_version: str = ""


class LogEntryResponse(BaseModel):
    entry: TimeEntry
    deduplicated: bool = False
    logged_late: bool = False
    points_awarded: int = 0
    total_points: int = 0
    new_records: list[str] = Field(default_factory=list)
    praise_message: str = ""
    identity_vote: IdentityVoteFeedback | None = None
    next_stacked_activity: StackedActivityPrompt | None = None


class UndoEntryResponse(BaseModel):
    undone_entry_id: str
    points_reversed: int
    total_points: int


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    category_id: SafeIdStr | None = Field(default=None)
    goal_id: SafeIdStr | None = Field(default=None)
    phase_id: SafeIdStr | None = Field(default=None)
    phase_label: str = Field(default="", max_length=80)
    due_date: IsoDateStr | None = Field(default=None)
    planned_date: IsoDateStr | None = Field(default=None)
    estimated_minutes: SafeInt = Field(default=30, ge=1, le=480)
    notes: str = Field(default="", max_length=600)
    is_hard_task: bool = Field(default=False)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=160)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="notes", allow_empty=True, max_length=600)

    @field_validator("phase_label", mode="before")
    @classmethod
    def _clean_phase_label(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="phase_label", allow_empty=True, max_length=80)

    @model_validator(mode="after")
    def _require_category_or_goal(self) -> TaskCreateRequest:
        if self.category_id is None and self.goal_id is None:
            raise ValueError("Provide category_id or goal_id.")
        if self.phase_id is not None and self.goal_id is None:
            raise ValueError("phase_id requires goal_id.")
        return self


class TaskResponse(BaseModel):
    task: Task


class TaskCompleteRequest(BaseModel):
    actual_minutes: SafeInt | None = Field(default=None, ge=0, le=1440)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class TaskCompleteResponse(BaseModel):
    task: Task
    entry: TimeEntry
    points_awarded: int
    total_points: int
    new_records: list[str] = Field(default_factory=list)
    praise_message: str = ""


class TaskPostponeRequest(BaseModel):
    to_date: IsoDateStr
    reason_code: PostponeReasonCode


class HardTimerRequest(BaseModel):
    action: HardTimerActionType
    started_at: str | None = Field(default=None, max_length=40)


class HardTimerResponse(BaseModel):
    task: Task
    elapsed_seconds: float
    timer_completed: bool
    points_awarded: int


class TodayUserSummary(BaseModel):
    user_id: str
    name: str
    tone: ToneType
    theme: ThemeType
    sound_enabled: bool
    motion_enabled: bool


class DisciplineFormulaTerm(BaseModel):
    activity_id: str
    title: str
    weight: int
    days_met: int
    days_due: int


class DisciplineFormulaDisplay(BaseModel):
    score: int
    total_weight: int
    terms: list[DisciplineFormulaTerm] = Field(default_factory=list)


class HardTaskSummary(BaseModel):
    task_id: str
    title: str
    carry_over_count: int
    hard_timer_started_at: str | None = None
    hard_timer_completed_at: str | None = None
    estimated_minutes: int
    category_id: str | None = None
    goal_id: SafeIdStr | None = None


class WeekStripDay(BaseModel):
    date: str
    status: Literal["met", "missed", "not_due", "pending"]


class ActivityConsistency7d(BaseModel):
    days_met: int
    days_due: int
    pct: int
    week_strip: list[WeekStripDay] = Field(default_factory=list)


class TodayActivityCard(BaseModel):
    activity_id: str
    title: str
    category_id: str | None = None
    category_color: str
    kind: ActivityKindType
    daily_target: int
    logged_today_minutes: int
    logged_today_count: int
    today_outcome: TimeEntryOutcomeType | None = None
    is_met_today: bool
    quick_increments: list[int]
    minimum_version: str
    current_streak: int
    consistency_7d: ActivityConsistency7d
    due_today: bool = True
    identity_label: str = ""
    identity_statement: str = ""
    cue_time: HhmmStr | None = None
    cue_location: str = ""
    stack_after_activity_id: SafeIdStr | None = None
    stack_after_text: str = ""
    stack_after_label: str = ""
    reward_bundle: str = ""
    friction_plan: str = ""
    previous_due_date: IsoDateStr | None = None
    at_risk_of_miss_twice: bool = False
    rescued_miss_twice_today: bool = False
    avoid_days_kept: int = 0
    avoid_days_due: int = 0
    goal_id: SafeIdStr | None = None
    schedule_mode: ScheduleModeType = "fixed_days"
    frequency_target: SafeInt | None = None
    target_unit: str = ""
    phase_id: SafeIdStr | None = None
    phase_title: str = ""
    urgency_state: UrgencyStateType = "not_due"
    unrecoverable_misses: SafeInt = 0
    days_left_in_window: SafeInt = 0
    window_done: SafeInt = 0
    window_target: SafeInt = 0
    surfaced_if_then_plans: list[IfThenPlan] = Field(default_factory=list)
    habit_state: HabitStateType = "building"
    recovery_until_date: IsoDateStr | None = None
    streak_unit: Literal["days", "weeks", "cycles"] = "days"
    identity_votes_total: SafeInt = 0


class TodayTaskCard(BaseModel):
    task_id: str
    title: str
    category_id: str | None = None
    category_color: str
    goal_id: SafeIdStr | None = None
    phase_id: SafeIdStr | None = None
    phase_label: str = ""
    due_date: str | None = None
    planned_date: str | None = None
    estimated_minutes: int
    status: TaskStatusType
    is_hard_task: bool
    carry_over_count: int
    sender_name: str | None = None


class DueMeasurementPrompt(BaseModel):
    metric_id: str
    goal_id: str
    goal_title: str
    metric_name: str
    unit: str
    cadence: RawMetricCadenceLiteral
    last_measured_date: str | None = None


class SendCheerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient_user_id: SafeIdStr
    cheer_code: CheerCodeLiteral = "consistency"


class HouseholdCheerView(BaseModel):
    cheer_id: str
    household_id: str
    sender_user_id: str
    sender_display_name: str
    recipient_user_id: str
    recipient_display_name: str
    cheer_code: CheerCodeLiteral
    label: str
    local_date: IsoDateStr
    created_at: FiniteFloat


class SendCheerResponse(BaseModel):
    cheer: HouseholdCheerView
    deduplicated: bool


class TodayResponse(BaseModel):
    local_date: str
    local_time: str
    user: TodayUserSummary
    discipline_score: int
    formula_display: DisciplineFormulaDisplay
    execution_reality: TodayExecutionReality
    due_checkpoints: list[DueCheckpointItem] = Field(default_factory=list)
    hard_task: HardTaskSummary | None = None
    activities: list[TodayActivityCard] = Field(default_factory=list)
    tasks: list[TodayTaskCard] = Field(default_factory=list)
    due_measurements: list[DueMeasurementPrompt] = Field(default_factory=list)
    inbox_pending_count: int = 0
    points_today: int = 0
    total_points: int = 0
    level: int = 1
    streak_days: int = 0
    recent_cheers: list[HouseholdCheerView] = Field(default_factory=list)


# --- M2: Activities, Weekly Review & Goldilocks ---


class ActivityUpsertRequest(BaseModel):
    activity_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=120)
    category_id: str | None = Field(default=None)
    goal_id: str | None = Field(default=None)
    kind: ActivityKindType = Field(default="duration")
    daily_target: SafeInt = Field(default=1, ge=1, le=10000)
    target_unit: str | None = Field(default=None, max_length=24)
    schedule_mode: ScheduleModeType | None = Field(default=None)
    frequency_target: SafeInt | None = Field(default=None)
    schedule_days: list[SafeInt] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    cycle_anchor_date: IsoDateStr | None = Field(default=None)
    quick_increments: list[SafeInt] | None = Field(default=None)
    minimum_version: str | None = Field(default=None, max_length=160)
    if_then_plans: list[IfThenPlan] | None = Field(default=None)
    planned_week_days: list[SafeInt] | None = Field(default=None)
    habit_state: HabitStateType | None = Field(default=None)
    recovery_until_date: str | None = Field(default=None)
    identity_label: str | None = Field(default=None, max_length=80)
    cue_time: str | None = Field(default=None)
    cue_location: str | None = Field(default=None, max_length=80)
    stack_after_activity_id: str | None = Field(default=None)
    stack_after_text: str | None = Field(default=None, max_length=100)
    reward_bundle: str | None = Field(default=None, max_length=120)
    friction_plan: str | None = Field(default=None, max_length=160)
    archived: bool = Field(default=False)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=120)

    @field_validator("category_id", mode="before")
    @classmethod
    def _clean_category_id(cls, v: Any) -> str | None:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Field 'category_id' must be a string.")  # noqa: TRY004
        cleaned = v.strip()
        if not cleaned:
            return ""
        return validate_safe_id(cleaned, field_name="category_id")

    @field_validator("goal_id", mode="before")
    @classmethod
    def _clean_goal_id(cls, v: Any) -> str | None:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Field 'goal_id' must be a string.")  # noqa: TRY004
        cleaned = v.strip()
        if not cleaned:
            return ""
        return validate_safe_id(cleaned, field_name="goal_id")

    @field_validator("target_unit", mode="before")
    @classmethod
    def _clean_target_unit(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="target_unit", allow_empty=True, max_length=24)

    @field_validator("minimum_version", mode="before")
    @classmethod
    def _clean_min_version(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="minimum_version", allow_empty=True, max_length=160)

    @field_validator("if_then_plans")
    @classmethod
    def _validate_if_then(cls, v: list[IfThenPlan] | None) -> list[IfThenPlan] | None:
        if v is None:
            return None
        if len(v) > 3:
            raise ValueError("An activity may have at most 3 if_then_plans.")
        return v

    @field_validator("planned_week_days")
    @classmethod
    def _validate_planned_days(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        return _validate_weekday_list(v, field_name="planned_week_days", allow_empty=True)

    @field_validator("recovery_until_date", mode="before")
    @classmethod
    def _clean_recovery_until(cls, v: Any) -> str | None:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Date must be a YYYY-MM-DD string.")  # noqa: TRY004
        cleaned = v.strip()
        if not cleaned:
            return ""
        parse_iso_date(cleaned)
        return cleaned

    @field_validator("identity_label", mode="before")
    @classmethod
    def _clean_identity_label(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="identity_label", allow_empty=True, max_length=80)

    @field_validator("cue_time", mode="before")
    @classmethod
    def _clean_cue_time(cls, v: Any) -> str | None:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Time must be an HH:MM string.")  # noqa: TRY004
        cleaned = v.strip()
        if not cleaned:
            return ""
        parse_hhmm_minutes(cleaned)
        return cleaned

    @field_validator("cue_location", mode="before")
    @classmethod
    def _clean_cue_location(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="cue_location", allow_empty=True, max_length=80)

    @field_validator("stack_after_activity_id", mode="before")
    @classmethod
    def _clean_stack_after_id(cls, v: Any) -> str | None:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Field 'stack_after_activity_id' must be a string.")  # noqa: TRY004
        cleaned = v.strip()
        if not cleaned:
            return ""
        return validate_safe_id(cleaned, field_name="stack_after_activity_id")

    @field_validator("stack_after_text", mode="before")
    @classmethod
    def _clean_stack_after_text(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="stack_after_text", allow_empty=True, max_length=100)

    @field_validator("reward_bundle", mode="before")
    @classmethod
    def _clean_reward_bundle(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="reward_bundle", allow_empty=True, max_length=120)

    @field_validator("friction_plan", mode="before")
    @classmethod
    def _clean_friction_plan(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="friction_plan", allow_empty=True, max_length=160)

    @field_validator("schedule_days")
    @classmethod
    def _validate_days(cls, v: list[int]) -> list[int]:
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @model_validator(mode="after")
    def _normalize_defaults_for_kind(self) -> ActivityUpsertRequest:
        if self.schedule_mode is not None:
            _validate_frequency_spec(self.schedule_mode, self.frequency_target, self.schedule_days)
        else:
            if not self.schedule_days:
                raise ValueError("schedule_days cannot be empty.")
            if self.frequency_target is not None and not (1 <= self.frequency_target <= 31):
                raise ValueError("frequency_target must be between 1 and 31.")
        if self.kind == "duration" and self.daily_target > 1440:
            raise ValueError("Duration daily_target cannot exceed 1440 minutes.")
        if self.kind in ("yes_no", "avoid"):
            self.daily_target = 1
        if self.quick_increments is None:
            if self.kind == "duration":
                self.quick_increments = [15, 30, 60]
            elif self.kind == "count":
                self.quick_increments = [1]
            else:
                self.quick_increments = []
        else:
            for inc in self.quick_increments:
                if inc < 1 or inc > 480:
                    raise ValueError("Each quick_increment must be between 1 and 480.")
        return self


class ActivityResponse(BaseModel):
    activity: Activity


class WeeklyReviewRequest(BaseModel):
    week_start_date: IsoDateStr
    wins_note: str = Field(default="", max_length=1000)
    misses_note: str = Field(default="", max_length=1000)
    adjustment_note: str = Field(default="", max_length=1000)
    planned_week_days_by_activity: dict[str, list[SafeInt]] | None = Field(default=None)

    @field_validator("wins_note", "misses_note", "adjustment_note")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="review_note", allow_empty=True, max_length=1000)

    @field_validator("planned_week_days_by_activity")
    @classmethod
    def _validate_planned_map(
        cls, v: dict[str, list[int]] | None
    ) -> dict[str, list[int]] | None:
        if v is None:
            return None
        if len(v) > 50:
            raise ValueError("planned_week_days_by_activity cannot exceed 50 entries.")
        cleaned: dict[str, list[int]] = {}
        for raw_aid, raw_days in v.items():
            safe_aid = validate_safe_id(raw_aid, field_name="activity_id")
            cleaned[safe_aid] = _validate_weekday_list(
                raw_days, field_name="planned_week_days", allow_empty=True
            )
        return cleaned


class ReviewDigestSummary(BaseModel):
    on_pace_days_7d: int = 0
    chains_rescued_7d: int = 0
    identity_votes_7d: int = 0
    top_postpone_reason: RawPostponeReasonLiteral | None = None


class GoldilocksSuggestion(BaseModel):
    activity_id: str
    title: str
    kind: ActivityKindLiteral
    rule: GoldilocksRuleLiteral
    days_due_14d: int
    consistency_14d_pct: int
    current_target: int
    suggested_target: int
    suggested_minimum_version: str = ""
    summary: str
    goal_id: SafeIdStr | None = Field(default=None)
    phase_id: SafeIdStr | None = Field(default=None)


# --- M2: Me, Scoring, Settings, Export & Account Deletion ---


class UserSettingsUpdateRequest(BaseModel):
    """Partial user preferences & sharing update (accepts nested or flat sharing keys)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    weekly_capacity_hours: FiniteFloat | None = Field(default=None)
    drift_alert_threshold_pct: SafeInt | None = Field(default=None, ge=0, le=100)
    weekly_accountability_digest: bool | None = None
    tone: ToneType | None = None
    theme: ThemeType | None = None
    sound_enabled: bool | None = None
    motion_enabled: bool | None = None
    quiet_hours_start: HhmmStr | None = Field(default=None)
    quiet_hours_end: HhmmStr | None = Field(default=None)
    reminder_channels: list[ReminderChannelType] | None = None
    streak_freezes_available: SafeInt | None = Field(default=None, ge=0, le=5)
    sharing: PartialSharingSettings | None = None

    # Optional flat sharing flags for caller convenience
    share_points: bool | None = None
    share_streaks: bool | None = None
    share_plan_vs_actual: bool | None = None
    share_execution_summary: bool | None = None
    share_sent_task_status: bool | None = None
    share_measurements: bool | None = None
    share_task_titles: bool | None = None
    share_time_entries: bool | None = None
    share_discipline_score: bool | None = None
    share_postpone_reasons: bool | None = None

    @field_validator("name")
    @classmethod
    def _clean_opt_name(cls, v: str | None) -> str | None:
        return validate_safe_text(v, field_name="name", max_length=80) if v is not None else None

    @field_validator("timezone")
    @classmethod
    def _clean_opt_tz(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        validate_timezone(cleaned)
        return cleaned

    @field_validator("weekly_capacity_hours")
    @classmethod
    def _check_opt_capacity_hours(cls, v: float | None) -> float | None:
        return _validate_weekly_capacity_hours(v)

    def merge_into_sharing(self, current: SharingSettings) -> SharingSettings:
        """Applies both nested `sharing` and flat `share_*` fields onto `current`."""
        data = current.model_dump()
        if self.sharing is not None:
            for key, val in self.sharing.model_dump(exclude_none=True).items():
                data[key] = val
        for key in list(data):
            flat_val = getattr(self, key, None)
            if flat_val is not None:
                data[key] = flat_val
        # Keep legacy `share_plan_vs_actual` and v2 `share_execution_summary` synchronized
        if self.share_execution_summary is not None:
            data["share_execution_summary"] = self.share_execution_summary
            data["share_plan_vs_actual"] = self.share_execution_summary
        elif self.share_plan_vs_actual is not None:
            data["share_plan_vs_actual"] = self.share_plan_vs_actual
            data["share_execution_summary"] = self.share_plan_vs_actual
        return SharingSettings.model_validate(data)


class UserSettingsResponse(BaseModel):
    user: UserPublic
    sharing: SharingSettings


class CategoryUpsertRequest(BaseModel):
    category_id: SafeIdStr | None = Field(default=None)
    name: str = Field(min_length=1, max_length=40)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    icon: str = Field(default="circle", min_length=1, max_length=32)
    sort_order: SafeInt | None = Field(default=None, ge=0, le=1000)
    archived: bool = Field(default=False)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=40)

    @field_validator("icon")
    @classmethod
    def _clean_icon(cls, v: str) -> str:
        return validate_safe_text(v, field_name="icon", max_length=32)


class CategoryResponse(BaseModel):
    category: Category


class PushKeysPayload(BaseModel):
    p256dh: str = Field(min_length=1, max_length=256)
    auth: str = Field(min_length=1, max_length=128)


class PushSubscriptionRequest(BaseModel):
    endpoint: str = Field(min_length=8, max_length=2048)
    keys: PushKeysPayload


class PushSubscriptionResponse(BaseModel):
    subscription_id: str


class DeleteAccountRequest(BaseModel):
    confirm: Literal["DELETE"]


class DeleteAccountResponse(BaseModel):
    status: Literal["deleted"] = "deleted"


class PostponeReasonBreakdownItem(BaseModel):
    reason_code: RawPostponeReasonLiteral
    count: int
    percent: int


class PersonalRecordsSummary(BaseModel):
    best_day_points: int = 0
    best_week_points: int = 0
    longest_activity_streak: int = 0
    most_weekly_activity_minutes: int = 0
    longest_all_targets_met_run: int = 0
    best_discipline_score: int = 0
    longest_no_postpone_run: int = 0


class ChainDayItem(BaseModel):
    local_date: IsoDateStr
    status: ChainDayStatusLiteral


class MeResponse(BaseModel):
    user: UserPublic
    sharing: SharingSettings
    total_points: int
    level: int
    next_level_points: int
    discipline_score: int
    formula_display: DisciplineFormulaDisplay
    consistency_7d: list[dict[str, Any]] = Field(default_factory=list)
    consistency_30d: list[dict[str, Any]] = Field(default_factory=list)
    streaks: list[dict[str, Any]] = Field(default_factory=list)
    personal_records: PersonalRecordsSummary = Field(default_factory=PersonalRecordsSummary)
    postpone_reason_breakdown: list[PostponeReasonBreakdownItem] = Field(default_factory=list)
    categories: list[Category] = Field(default_factory=list)
    score_events_total_check: int = 0
    chain_30d: list[ChainDayItem] = Field(default_factory=list)
    consistency_7d_delta_pct: int | None = None
    weekly_capacity_hours: FiniteFloat | None = None
    drift_alert_threshold_pct: SafeInt = 60
    weekly_accountability_digest: bool = True
    ai_planner_enabled: bool = False


# --- M3: Goals & Measurements ---


class GoalUpsertRequest(BaseModel):
    goal_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=140)
    why: str = Field(default="", max_length=400)
    identity_statement: str | None = Field(default=None, max_length=160)
    start_date: IsoDateStr | None = Field(default=None)
    target_date: IsoDateStr | None = Field(default=None)
    category_id: str | None = Field(default=None)
    color: str | None = Field(default=None)
    visibility: GoalVisibilityType | None = Field(default=None)
    share_measurements_with_household: bool | None = Field(default=None)
    phases: list[GoalPhase] | None = Field(default=None)
    checkpoint_cadence: CheckpointCadenceType | None = Field(default=None)
    checkpoint_interval_days: SafeInt | None = Field(default=None, ge=1, le=90)
    checkpoint_weekday: SafeInt | None = Field(default=None, ge=0, le=6)
    expected_lag_days: SafeInt | None = Field(default=None, ge=0, le=180)
    linked_activity_ids: list[str] = Field(default_factory=list)
    status: GoalStatusType = Field(default="active")

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=140)

    @field_validator("why")
    @classmethod
    def _clean_why(cls, v: str) -> str:
        return validate_safe_text(v, field_name="why", allow_empty=True, max_length=400)

    @field_validator("identity_statement", mode="before")
    @classmethod
    def _clean_identity_statement(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(
            v,
            field_name="identity_statement",
            allow_empty=True,
            max_length=160,
        )

    @field_validator("category_id", mode="before")
    @classmethod
    def _clean_category_id(cls, v: Any) -> str | None:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Field 'category_id' must be a string.")  # noqa: TRY004
        cleaned = v.strip()
        if not cleaned:
            return ""
        return validate_safe_id(cleaned, field_name="category_id")

    @field_validator("color", mode="before")
    @classmethod
    def _clean_color(cls, v: Any) -> str | None:
        if v is None:
            return None
        if isinstance(v, str) and not v.strip():
            return ""
        return _coerce_opt_hex_color(v)


class GoalResponse(BaseModel):
    goal: Goal


class MetricCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=24)
    measure_kind: MeasureKindType = Field(default="number")
    direction: MetricDirectionType
    baseline: FiniteFloat
    target: FiniteFloat
    cadence: MetricCadenceType = Field(default="weekly")
    min_valid: FiniteFloat | None = Field(default=None)
    max_valid: FiniteFloat | None = Field(default=None)
    ordinal_labels: list[str] = Field(default_factory=list)
    source_activity_ids: list[SafeIdStr] = Field(default_factory=list)
    cumulative_source_field: CumulativeSourceFieldType = Field(default="minutes")

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)

    @field_validator("unit")
    @classmethod
    def _clean_unit(cls, v: str) -> str:
        return validate_safe_text(v, field_name="unit", max_length=24)

    @field_validator("ordinal_labels")
    @classmethod
    def _clean_ordinal_labels(cls, v: list[str]) -> list[str]:
        if len(v) > 20:
            raise ValueError("ordinal_labels cannot exceed 20 stages.")
        return [
            validate_safe_text(label, field_name="ordinal_label", max_length=40)
            for label in v
        ]

    @model_validator(mode="after")
    def _validate_and_fill_bounds(self) -> MetricCreateRequest:
        if self.direction == "increase" and self.target <= self.baseline:
            raise ValueError("For 'increase' metrics, target must be greater than baseline.")
        if self.direction == "decrease" and self.target >= self.baseline:
            raise ValueError("For 'decrease' metrics, target must be less than baseline.")
        r_min, r_max = resolve_default_metric_bounds(
            self.baseline,
            self.target,
            self.min_valid,
            self.max_valid,
        )
        if r_min > r_max:
            raise ValueError("min_valid cannot exceed max_valid.")
        if not (r_min <= self.baseline <= r_max) or not (r_min <= self.target <= r_max):
            raise ValueError("baseline and target must lie within [min_valid, max_valid].")
        if self.measure_kind == "ordinal":
            if len(self.ordinal_labels) < 2:
                raise ValueError("Ordinal metrics require at least 2 ordinal_labels.")
            max_idx = float(len(self.ordinal_labels) - 1)
            if not (0.0 <= self.baseline <= max_idx and 0.0 <= self.target <= max_idx):
                raise ValueError(
                    f"Ordinal baseline and target must be indices within [0, {int(max_idx)}]."
                )
        elif self.measure_kind in ("duration_sec", "milestone", "cumulative") and (
            self.baseline < 0.0 or self.target < 0.0
        ):
            raise ValueError(f"{self.measure_kind} baseline and target must be >= 0.")
        self.min_valid = r_min
        self.max_valid = r_max
        return self


class MetricUpdateRequest(BaseModel):
    """Partial metric update payload (`POST /api/goals/{goal_id}/metrics/{metric_id}`)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    unit: str | None = Field(default=None, min_length=1, max_length=24)
    measure_kind: MeasureKindType | None = Field(default=None)
    direction: MetricDirectionType | None = Field(default=None)
    baseline: FiniteFloat | None = Field(default=None)
    target: FiniteFloat | None = Field(default=None)
    min_valid: FiniteFloat | None = Field(default=None)
    max_valid: FiniteFloat | None = Field(default=None)
    cadence: MetricCadenceType | None = Field(default=None)
    ordinal_labels: list[str] | None = Field(default=None)
    source_activity_ids: list[SafeIdStr] | None = Field(default=None)
    cumulative_source_field: CumulativeSourceFieldType | None = Field(default=None)

    @field_validator("name")
    @classmethod
    def _clean_opt_name(cls, v: str | None) -> str | None:
        return validate_safe_text(v, field_name="name", max_length=80) if v is not None else None

    @field_validator("unit")
    @classmethod
    def _clean_opt_unit(cls, v: str | None) -> str | None:
        return validate_safe_text(v, field_name="unit", max_length=24) if v is not None else None

    @field_validator("ordinal_labels")
    @classmethod
    def _clean_opt_ordinals(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        if len(v) > 20:
            raise ValueError("ordinal_labels cannot exceed 20 stages.")
        return [
            validate_safe_text(label, field_name="ordinal_label", max_length=40)
            for label in v
        ]


class MetricResponse(BaseModel):
    metric: Metric


class MeasurementCreateRequest(BaseModel):
    value: FiniteFloat
    local_date: IsoDateStr | None = Field(default=None)
    note: str = Field(default="", max_length=300)

    @field_validator("note")
    @classmethod
    def _clean_note(cls, v: str) -> str:
        return validate_safe_text(v, field_name="note", allow_empty=True, max_length=300)


class MeasurementCreateResponse(BaseModel):
    measurement: Measurement
    progress_pct: int


class EnrichedMetricView(BaseModel):
    metric: Metric
    progress_pct: int
    is_due: bool
    latest_value: float | None = None
    measurements: list[Measurement] = Field(default_factory=list)
    expected_value_today: float | None = None
    expected_progress_pct: float | None = None
    pace_delta_pct: float | None = None
    required_weekly_rate: float | None = None
    projected_completion_date: IsoDateStr | None = None
    expected_curve: list[tuple[str, float]] = Field(default_factory=list)


class GoalLinkedActivityView(BaseModel):
    activity_id: str
    title: str
    kind: ActivityKindType
    consistency_7d_pct: int
    consistency_30d_pct: int
    current_streak: int


class GoalMomentumSignal(BaseModel):
    state: GoalMomentumStateLiteral
    label: str
    summary: str
    due_days_14d: int
    avg_effort_consistency_14d_pct: int
    avg_metric_progress_pct: float | None = None


class EnrichedGoalView(BaseModel):
    goal: Goal
    metrics: list[EnrichedMetricView] = Field(default_factory=list)
    linked_activities: list[GoalLinkedActivityView] = Field(default_factory=list)
    identity_votes_30d: int = 0
    identity_votes_total: int = 0
    momentum_signal: GoalMomentumSignal
    diagnostic: ObjectiveDiagnostic | None = None
    expected_curve: dict[str, list[tuple[str, float]]] = Field(default_factory=dict)
    checkpoints_count: SafeInt = 0
    active_phase: GoalPhase | None = None
    linked_tasks: list[Task] = Field(default_factory=list)


class GoalsListResponse(BaseModel):
    goals: list[EnrichedGoalView] = Field(default_factory=list)
    weekly_capacity: WeeklyCapacitySummary | None = None
    ai_planner_enabled: bool = False


# --- M3: Family, Households, TaskRequests & Privacy Sharing ---


class HouseholdCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)


class HouseholdCreateResponse(BaseModel):
    household: Household
    membership: Membership


class HouseholdInviteRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    role: HouseholdRoleType = Field(default="member")

    @field_validator("email")
    @classmethod
    def _clean_email(cls, v: str) -> str:
        return normalize_email(v)


class HouseholdInviteResponse(BaseModel):
    invitation: dict[str, Any]


class TaskRequestCreateRequest(BaseModel):
    recipient_user_id: SafeIdStr
    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(default="", max_length=500)
    estimated_minutes: SafeInt = Field(default=30, ge=1, le=480)
    suggested_category_id: str | None = Field(default=None, max_length=64)
    suggested_date: IsoDateStr

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=160)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="notes", allow_empty=True, max_length=500)


class TaskRequestResponse(BaseModel):
    task_request: TaskRequest


class TaskRequestDecideRequest(BaseModel):
    decision: TaskRequestDecisionType
    category_id: str | None = Field(default=None, max_length=64)
    goal_id: str | None = Field(default=None, max_length=64)
    planned_date: IsoDateStr | None = Field(default=None)
    decline_reason: PostponeReasonCode | None = Field(default=None)
    reason_code: PostponeReasonCode | None = Field(default=None)
    counter_proposed_date: IsoDateStr | None = Field(default=None)

    @model_validator(mode="after")
    def _enforce_decision_requirements(self) -> TaskRequestDecideRequest:
        if self.decline_reason is None and self.reason_code is not None:
            self.decline_reason = self.reason_code
        if self.decision == "accept":
            if self.category_id is not None:
                cleaned_cat = self.category_id.strip()
                self.category_id = (
                    validate_safe_id(cleaned_cat, field_name="category_id")
                    if cleaned_cat
                    else None
                )
            if self.goal_id is not None:
                cleaned_goal = self.goal_id.strip()
                self.goal_id = (
                    validate_safe_id(cleaned_goal, field_name="goal_id")
                    if cleaned_goal
                    else None
                )
        elif self.decision == "decline" and self.decline_reason is None:
            raise ValueError("decline_reason is required when declining a TaskRequest.")
        elif self.decision == "counter_propose" and not self.counter_proposed_date:
            raise ValueError("counter_proposed_date is required when counter-proposing.")
        return self


class TaskRequestDecideResponse(BaseModel):
    task_request: TaskRequest
    spawned_task: Task | None = None


class SentRequestStatusView(BaseModel):
    request_id: str
    recipient_user_id: str
    title: str
    estimated_minutes: int
    suggested_date: str
    counter_proposed_date: str | None = None
    sender_status: SenderRequestStatusType


class FamilyResponse(BaseModel):
    household: Household | None = None
    role: HouseholdRoleType | None = None
    invitations: list[dict[str, Any]] = Field(default_factory=list)
    members: list[dict[str, Any]] = Field(default_factory=list)
    inbox_requests: list[TaskRequest] = Field(default_factory=list)
    sent_requests: list[SentRequestStatusView] = Field(default_factory=list)
    my_on_time_rate_pct: int | None = None
    recent_cheers: list[HouseholdCheerView] = Field(default_factory=list)


# --- M3: Cron Reminders & Stateless Calendar ---


class CronDispatchResponse(BaseModel):
    window: CronWindowType
    processed_users: int
    dispatched_count: int
    suppressed_quiet_hours_count: int


class CalendarLinkResponse(BaseModel):
    google_calendar_url: str


# ---------------------------------------------------------------------------
# 7. Stride v2 Additive Diagnostic, Checkpoint, Draft Plan & Accountability DTOs
# ---------------------------------------------------------------------------


class ObjectiveDiagnostic(BaseModel):
    """Gap-free 8-state 2x2 execution-vs-outcome diagnostic summary (Q3, A-06)."""

    verdict: DiagnosticVerdictType
    label: str = Field(min_length=1, max_length=120)
    headline: str = Field(default="", max_length=120)
    summary: str = Field(min_length=1, max_length=400)
    recommended_action: CheckpointAdjustmentActionType | None = Field(default=None)
    recommended_actions: list[CheckpointAdjustmentActionType] = Field(default_factory=list)
    adherence_pct: FiniteFloat = Field(default=0.0, ge=0.0, le=100.0)
    planned_actions: SafeInt = Field(default=0, ge=0)
    completed_actions: SafeInt = Field(default=0, ge=0)
    minimum_rescued_actions: SafeInt = Field(default=0, ge=0)
    missed_actions: SafeInt = Field(default=0, ge=0)
    left_actions: SafeInt = Field(default=0, ge=0)
    avg_actual_progress_pct: FiniteFloat | None = Field(default=None)
    avg_expected_progress_pct: FiniteFloat | None = Field(default=None)
    avg_pace_delta_pct: FiniteFloat | None = Field(default=None)
    projected_completion_date: IsoDateStr | None = Field(default=None)
    active_phase_id: SafeIdStr | None = Field(default=None)
    active_phase_title: str = Field(default="", max_length=80)
    phase_transition_warning: bool = Field(default=False)
    drift_alert: bool = Field(default=False)


class WeekdayMissHotspot(BaseModel):
    """Per-weekday miss frequency breakdown across an objective or Check-ins window."""

    weekday: SafeInt = Field(ge=0, le=6)
    weekday_label: str = Field(default="", max_length=16)
    planned: SafeInt = Field(default=0, ge=0)
    missed: SafeInt = Field(default=0, ge=0)
    miss_rate_pct: SafeInt = Field(default=0, ge=0, le=100)


class CheckpointMeasurementInput(BaseModel):
    """Metric measurement submitted as Step 1 of a guided Checkpoint review."""

    metric_id: SafeIdStr
    value: FiniteFloat
    note: str = Field(default="", max_length=300)

    @field_validator("note", mode="before")
    @classmethod
    def _clean_note(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="note", allow_empty=True, max_length=300)


class CheckpointAdjustmentInput(BaseModel):
    """Structured 1-tap adjustment requested during a guided Checkpoint review."""

    action: CheckpointAdjustmentActionType
    activity_id: SafeIdStr | None = Field(default=None)
    phase_id: SafeIdStr | None = Field(default=None)
    daily_target: SafeInt | None = Field(default=None, ge=1, le=10000)
    schedule_mode: ScheduleModeType | None = Field(default=None)
    frequency_target: SafeInt | None = Field(default=None, ge=1, le=31)
    schedule_days: list[SafeInt] | None = Field(default=None)
    extra_days: SafeInt | None = Field(default=None, ge=1, le=90)
    shift_target_date: bool = Field(default=True)
    new_target_date: IsoDateStr | None = Field(default=None)
    if_then_plan: IfThenPlan | None = Field(default=None)
    task_title: str | None = Field(default=None, max_length=160)
    task_due_date: IsoDateStr | None = Field(default=None)
    task_estimated_minutes: SafeInt = Field(default=30, ge=1, le=480)

    @field_validator("schedule_days")
    @classmethod
    def _validate_opt_days(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @field_validator("task_title", mode="before")
    @classmethod
    def _clean_task_title(cls, v: Any) -> str | None:
        if v is None:
            return None
        cleaned = validate_safe_text(v, field_name="task_title", allow_empty=True, max_length=160)
        return cleaned or None


class CheckpointCreateRequest(BaseModel):
    """Idempotent Checkpoint submission payload (`POST /api/goals/{goal_id}/checkpoints`)."""

    idempotency_key: str = Field(min_length=1, max_length=128)
    local_date: IsoDateStr | None = Field(default=None)
    measurements: list[CheckpointMeasurementInput] = Field(default_factory=list, max_length=10)
    reflection_note: str = Field(default="", max_length=600)
    obstacle_note: str = Field(default="", max_length=400)
    adjustments: list[CheckpointAdjustmentInput] = Field(default_factory=list, max_length=10)

    @field_validator("idempotency_key")
    @classmethod
    def _clean_idem(cls, v: str) -> str:
        return validate_safe_text(v, field_name="idempotency_key", max_length=128)

    @field_validator("reflection_note", mode="before")
    @classmethod
    def _clean_reflection(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="reflection_note", allow_empty=True, max_length=600)

    @field_validator("obstacle_note", mode="before")
    @classmethod
    def _clean_obstacle(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="obstacle_note", allow_empty=True, max_length=400)


class CheckpointCreateResponse(BaseModel):
    """Response returned after idempotently persisting a `Checkpoint`."""

    checkpoint: Checkpoint
    deduplicated: bool = False
    points_awarded: int = 0
    total_points: int = 0
    next_checkpoint_date: IsoDateStr | None = None
    diagnostic: ObjectiveDiagnostic | None = None


class CheckpointPreviewResponse(BaseModel):
    """Read-only preview payload powering the 4-step Checkpoint review modal."""

    goal_id: SafeIdStr
    goal_title: str
    window_start_date: IsoDateStr
    window_end_date: IsoDateStr
    planned_actions: SafeInt = Field(default=0, ge=0)
    completed_actions: SafeInt = Field(default=0, ge=0)
    minimum_rescued_actions: SafeInt = Field(default=0, ge=0)
    missed_actions: SafeInt = Field(default=0, ge=0)
    adherence_pct: FiniteFloat = Field(default=0.0, ge=0.0, le=100.0)
    metric_snapshots: list[CheckpointMetricSnapshot] = Field(default_factory=list)
    diagnostic: ObjectiveDiagnostic
    weekday_miss_hotspots: list[WeekdayMissHotspot] = Field(default_factory=list)
    active_phase: GoalPhase | None = None
    phase_transition_warning: bool = False
    suggested_adjustments: list[CheckpointAdjustmentActionType] = Field(default_factory=list)


class PhaseExtendRequest(BaseModel):
    """1-tap `Extend Current Phase` payload (`POST /api/goals/{goal_id}/phases/extend`)."""

    phase_id: SafeIdStr
    extra_days: SafeInt = Field(default=7, ge=1, le=90)
    shift_target_date: bool = Field(default=True)


class DraftPhaseMetricTarget(BaseModel):
    """Typed metric-target pair for Gemini API schema compatibility (zero `additionalProperties`)."""

    metric_name: str = Field(min_length=1, max_length=80)
    target_value: FiniteFloat

    @field_validator("metric_name")
    @classmethod
    def _clean_metric_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="metric_name", max_length=80)


class DraftPhaseHabitOverride(BaseModel):
    """Draft per-phase habit override keyed by placeholder `activity_id` or `habit_title`."""

    activity_id: SafeIdStr | None = Field(default=None)
    habit_title: str = Field(default="", max_length=120)
    daily_target: int | None = Field(default=None, ge=1, le=10000)
    schedule_mode: ScheduleModeType | None = Field(default=None)
    frequency_target: SafeInt | None = Field(default=None)
    schedule_days: list[SafeInt] | None = Field(default=None)

    @field_validator("daily_target", mode="before")
    @classmethod
    def _reject_bool_daily_target(cls, v: Any) -> Any:
        return _reject_bool_opt_int(v)

    @field_validator("habit_title", mode="before")
    @classmethod
    def _clean_habit_title(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="habit_title", allow_empty=True, max_length=120)

    @field_validator("schedule_days")
    @classmethod
    def _validate_opt_days(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @model_validator(mode="after")
    def _validate_draft_override(self) -> DraftPhaseHabitOverride:
        if self.activity_id is None and not self.habit_title:
            raise ValueError("DraftPhaseHabitOverride requires activity_id or habit_title.")
        if self.schedule_mode is not None:
            if self.schedule_mode == "fixed_days":
                if self.schedule_days is not None and not self.schedule_days:
                    raise ValueError(
                        "fixed_days override requires non-empty schedule_days when provided."
                    )
                if self.frequency_target is not None and not (1 <= self.frequency_target <= 7):
                    raise ValueError(
                        "frequency_target for fixed_days must be between 1 and 7 when provided."
                    )
            else:
                _validate_frequency_spec(
                    self.schedule_mode,
                    self.frequency_target,
                    self.schedule_days or [],
                )
        elif self.frequency_target is not None and not (1 <= self.frequency_target <= 31):
            raise ValueError("frequency_target must be between 1 and 31.")
        return self


class GoalDraftPhase(BaseModel):
    """Draft phase definition inside `GoalDraftPlan` (supports typed-list or dict `metric_targets`)."""

    phase_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=80)
    start_date: IsoDateStr | None = Field(default=None)
    end_date: IsoDateStr | None = Field(default=None)
    duration_weeks: int | None = Field(default=None, ge=1, le=104)
    sort_order: SafeInt = Field(default=0, ge=0, le=100)
    metric_targets: list[DraftPhaseMetricTarget] = Field(default_factory=list, max_length=10)
    habit_overrides: list[DraftPhaseHabitOverride] = Field(default_factory=list, max_length=12)

    @field_validator("duration_weeks", mode="before")
    @classmethod
    def _reject_bool_duration_weeks(cls, v: Any) -> Any:
        return _reject_bool_opt_int(v)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=80)

    @field_validator("metric_targets", mode="before")
    @classmethod
    def _coerce_metric_targets(cls, v: Any) -> Any:
        if v is None:
            return []
        if isinstance(v, dict):
            return [
                {"metric_name": str(k), "target_value": val}
                for k, val in v.items()
            ]
        return v

    @field_validator("habit_overrides", mode="before")
    @classmethod
    def _coerce_habit_overrides(cls, v: Any) -> Any:
        if v is None:
            return []
        if isinstance(v, list):
            return [
                item.model_dump() if isinstance(item, PhaseHabitOverride) else item
                for item in v
            ]
        return v

    @model_validator(mode="after")
    def _validate_dates(self) -> GoalDraftPhase:
        if (
            self.start_date is not None
            and self.end_date is not None
            and parse_iso_date(self.start_date) > parse_iso_date(self.end_date)
        ):
            raise ValueError("GoalDraftPhase start_date must be <= end_date.")
        return self


class GoalDraftMetric(BaseModel):
    """Draft metric definition inside `GoalDraftPlan`."""

    metric_id: SafeIdStr | None = Field(default=None)
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=24)
    measure_kind: MeasureKindType = Field(default="number")
    direction: MetricDirectionType = Field(default="increase")
    baseline: FiniteFloat
    target: FiniteFloat
    min_valid: FiniteFloat | None = Field(default=None)
    max_valid: FiniteFloat | None = Field(default=None)
    cadence: MetricCadenceType = Field(default="weekly")
    ordinal_labels: list[str] = Field(default_factory=list, max_length=20)
    source_activity_titles: list[str] = Field(default_factory=list, max_length=12)
    cumulative_source_field: CumulativeSourceFieldType = Field(default="minutes")

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)

    @field_validator("unit")
    @classmethod
    def _clean_unit(cls, v: str) -> str:
        return validate_safe_text(v, field_name="unit", max_length=24)

    @field_validator("ordinal_labels")
    @classmethod
    def _clean_ordinal_labels(cls, v: list[str]) -> list[str]:
        return [
            validate_safe_text(item, field_name="ordinal_label", max_length=40)
            for item in v
        ]

    @field_validator("source_activity_titles")
    @classmethod
    def _clean_source_titles(cls, v: list[str]) -> list[str]:
        return [
            validate_safe_text(item, field_name="source_activity_title", max_length=120)
            for item in v
        ]

    @model_validator(mode="after")
    def _validate_draft_metric(self) -> GoalDraftMetric:
        if self.direction == "increase" and self.target <= self.baseline:
            raise ValueError("For 'increase' metrics, target must be greater than baseline.")
        if self.direction == "decrease" and self.target >= self.baseline:
            raise ValueError("For 'decrease' metrics, target must be less than baseline.")
        if self.measure_kind == "ordinal" and len(self.ordinal_labels) < 2:
            raise ValueError("Ordinal metrics require at least 2 ordinal_labels.")
        return self


class GoalDraftHabit(BaseModel):
    """Draft habit definition inside `GoalDraftPlan`."""

    activity_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=120)
    category_id: SafeIdStr | None = Field(default=None)
    kind: ActivityKindType = Field(default="duration")
    daily_target: SafeInt = Field(default=30, ge=1, le=10000)
    target_unit: str = Field(default="", max_length=24)
    schedule_mode: ScheduleModeType = Field(default="fixed_days")
    frequency_target: SafeInt | None = Field(default=None)
    schedule_days: list[SafeInt] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    quick_increments: list[SafeInt] | None = Field(default=None)
    minimum_version: str = Field(default="", max_length=160)
    cue_time: HhmmStr | None = Field(default=None)
    cue_location: str = Field(default="", max_length=80)
    stack_after_text: str = Field(default="", max_length=100)
    friction_plan: str = Field(default="", max_length=160)
    if_then_plans: list[IfThenPlan] = Field(default_factory=list, max_length=3)
    scales_with_availability: bool = Field(default=True)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=120)

    @field_validator("target_unit", mode="before")
    @classmethod
    def _clean_unit(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="target_unit", allow_empty=True, max_length=24)

    @field_validator("minimum_version", mode="before")
    @classmethod
    def _clean_min(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="minimum_version", allow_empty=True, max_length=160)

    @field_validator("cue_time", mode="before")
    @classmethod
    def _clean_cue(cls, v: Any) -> Any:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v

    @field_validator("cue_location", mode="before")
    @classmethod
    def _clean_loc(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="cue_location", allow_empty=True, max_length=80)

    @field_validator("stack_after_text", mode="before")
    @classmethod
    def _clean_stack(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="stack_after_text", allow_empty=True, max_length=100)

    @field_validator("friction_plan", mode="before")
    @classmethod
    def _clean_friction(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="friction_plan", allow_empty=True, max_length=160)

    @field_validator("schedule_days")
    @classmethod
    def _validate_days(cls, v: list[int]) -> list[int]:
        return _validate_weekday_list(v, field_name="schedule_days", allow_empty=True)

    @model_validator(mode="after")
    def _validate_draft_habit(self) -> GoalDraftHabit:
        _validate_frequency_spec(self.schedule_mode, self.frequency_target, self.schedule_days)
        if self.kind == "duration" and self.daily_target > 1440:
            raise ValueError("Duration daily_target cannot exceed 1440 minutes.")
        if self.kind in ("yes_no", "avoid"):
            self.daily_target = 1
        return self


class GoalDraftTask(BaseModel):
    """Draft milestone task definition inside `GoalDraftPlan`."""

    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(default="", max_length=600)
    due_date: IsoDateStr | None = Field(default=None)
    planned_date: IsoDateStr | None = Field(default=None)
    due_offset_days: int | None = Field(default=None, ge=0, le=730)
    estimated_minutes: SafeInt = Field(default=30, ge=1, le=480)
    phase_id: SafeIdStr | None = Field(default=None)
    phase_label: str = Field(default="", max_length=80)
    category_id: SafeIdStr | None = Field(default=None)
    is_hard_task: bool = Field(default=False)

    @field_validator("due_offset_days", mode="before")
    @classmethod
    def _reject_bool_due_offset_days(cls, v: Any) -> Any:
        return _reject_bool_opt_int(v)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=160)

    @field_validator("notes", mode="before")
    @classmethod
    def _clean_notes(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="notes", allow_empty=True, max_length=600)

    @field_validator("phase_label", mode="before")
    @classmethod
    def _clean_phase_label(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="phase_label", allow_empty=True, max_length=80)


class GoalDraftPlan(BaseModel):
    """Complete objective blueprint/wizard/AI draft bundle with DoS payload caps (A-13).

    User plan caps: `<= 5` metrics, `<= 8` phases, `<= 12` habits, `<= 15` tasks.
    AI draft output is further clamped via `clamp_goal_draft_for_ai()` to
    `<= 3` metrics, `<= 4` phases, `<= 6` habits, `<= 8` tasks.
    """

    title: str = Field(min_length=1, max_length=140)
    why: str = Field(default="", max_length=400)
    identity_statement: str = Field(default="", max_length=160)
    start_date: IsoDateStr | None = Field(default=None)
    target_date: IsoDateStr | None = Field(default=None)
    category_id: SafeIdStr | None = Field(default=None)
    color: str | None = Field(default=None)
    blueprint_id: SafeIdStr | None = Field(default=None)
    visibility: GoalVisibilityType = Field(default="private")
    share_measurements_with_household: bool = Field(default=False)
    checkpoint_cadence: CheckpointCadenceType = Field(default="weekly")
    checkpoint_interval_days: SafeInt = Field(default=7, ge=1, le=90)
    checkpoint_weekday: SafeInt = Field(default=6, ge=0, le=6)
    expected_lag_days: SafeInt = Field(default=14, ge=0, le=180)
    disclaimer: str = Field(default="", max_length=300)
    scaling_notes: list[str] = Field(default_factory=list, max_length=12)
    metrics: list[GoalDraftMetric] = Field(min_length=1, max_length=USER_PLAN_MAX_METRICS)
    phases: list[GoalDraftPhase] = Field(default_factory=list, max_length=USER_PLAN_MAX_PHASES)
    habits: list[GoalDraftHabit] = Field(default_factory=list, max_length=USER_PLAN_MAX_HABITS)
    tasks: list[GoalDraftTask] = Field(default_factory=list, max_length=USER_PLAN_MAX_TASKS)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        return validate_safe_text(v, field_name="title", max_length=140)

    @field_validator("why", mode="before")
    @classmethod
    def _clean_why(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="why", allow_empty=True, max_length=400)

    @field_validator("identity_statement", mode="before")
    @classmethod
    def _clean_identity(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(
            v, field_name="identity_statement", allow_empty=True, max_length=160
        )

    @field_validator("color", mode="before")
    @classmethod
    def _clean_color(cls, v: Any) -> str | None:
        return _coerce_opt_hex_color(v)

    @field_validator("disclaimer", mode="before")
    @classmethod
    def _clean_disclaimer(cls, v: Any) -> str:
        if v is None:
            return ""
        return validate_safe_text(v, field_name="disclaimer", allow_empty=True, max_length=300)

    @model_validator(mode="after")
    def _validate_draft_dates(self) -> GoalDraftPlan:
        if (
            self.start_date is not None
            and self.target_date is not None
            and parse_iso_date(self.start_date) > parse_iso_date(self.target_date)
        ):
            raise ValueError("GoalDraftPlan start_date must be <= target_date.")
        return self


def clamp_goal_draft_for_ai(plan: GoalDraftPlan) -> GoalDraftPlan:
    """Clamps a `GoalDraftPlan` to strict AI caps (`<=3` metrics, `<=4` phases, `<=6` habits, `<=8` tasks)."""
    return plan.model_copy(
        update={
            "metrics": list(plan.metrics[:AI_DRAFT_MAX_METRICS]),
            "phases": list(plan.phases[:AI_DRAFT_MAX_PHASES]),
            "habits": [
                h.model_copy(update={"if_then_plans": list(h.if_then_plans[:3])})
                for h in plan.habits[:AI_DRAFT_MAX_HABITS]
            ],
            "tasks": list(plan.tasks[:AI_DRAFT_MAX_TASKS]),
        }
    )


class WeeklyCapacitySummary(BaseModel):
    """Non-blocking weekly commitment sanity check against `User.weekly_capacity_hours` (A-09, A-32)."""

    week_start_date: IsoDateStr
    habit_minutes: SafeInt = Field(default=0, ge=0)
    task_minutes: SafeInt = Field(default=0, ge=0)
    total_committed_minutes: SafeInt = Field(default=0, ge=0)
    total_committed_hours: FiniteFloat = Field(default=0.0, ge=0.0)
    weekly_capacity_hours: FiniteFloat | None = Field(default=None)
    weekly_capacity_minutes: SafeInt | None = Field(default=None, ge=0)
    over_capacity: bool = False
    over_by_minutes: SafeInt = Field(default=0, ge=0)
    warning_message: str = Field(default="", max_length=240)


class WeeklyCapacityUpdateRequest(BaseModel):
    """Explicit capacity guardrail update (`POST /api/me/capacity`); `None` disables warning."""

    weekly_capacity_hours: FiniteFloat | None = Field(default=None)

    @field_validator("weekly_capacity_hours")
    @classmethod
    def _check_capacity(cls, v: float | None) -> float | None:
        return _validate_weekly_capacity_hours(v)


class WeeklyCapacityUpdateResponse(BaseModel):
    """Response returned after updating `User.weekly_capacity_hours` (`POST /api/me/capacity`)."""

    user: UserPublic
    weekly_capacity: WeeklyCapacitySummary


class ObjectivePlanCommitResponse(BaseModel):
    """Response returned after atomically persisting a full objective plan bundle."""

    goal: Goal
    metrics: list[Metric] = Field(default_factory=list)
    activities: list[Activity] = Field(default_factory=list)
    tasks: list[Task] = Field(default_factory=list)
    weekly_capacity: WeeklyCapacitySummary | None = None


class GoalCheckpointsListResponse(BaseModel):
    """Response returned by `GET /api/goals/{goal_id}/checkpoints`."""

    goal_id: SafeIdStr
    checkpoints: list[Checkpoint] = Field(default_factory=list)


class DueCheckpointItem(BaseModel):
    """Due or upcoming objective checkpoint entry in `Today` and `Check-ins` queues."""

    goal_id: SafeIdStr
    goal_title: str
    next_checkpoint_date: IsoDateStr
    days_overdue: SafeInt = 0
    is_due: bool = True
    active_phase_title: str = ""


class ObjectiveExecutionRow(BaseModel):
    """Cross-objective planned vs. done / 2-min / missed / left summary row for `Check-ins`."""

    goal_id: SafeIdStr
    goal_title: str
    planned_actions: SafeInt = Field(default=0, ge=0)
    completed_actions: SafeInt = Field(default=0, ge=0)
    minimum_rescued_actions: SafeInt = Field(default=0, ge=0)
    missed_actions: SafeInt = Field(default=0, ge=0)
    left_actions: SafeInt = Field(default=0, ge=0)
    adherence_pct: FiniteFloat = Field(default=0.0, ge=0.0, le=100.0)
    verdict: DiagnosticVerdictType = Field(default="getting_started")


class CheckinsResponse(BaseModel):
    """Dedicated `Check-ins` hub payload (`GET /api/checkins`) (Q6, A-25)."""

    period: RawCheckinsPeriodLiteral = "this_week"
    week_start_date: IsoDateStr
    due_checkpoints: list[DueCheckpointItem] = Field(default_factory=list)
    upcoming_checkpoints: list[DueCheckpointItem] = Field(default_factory=list)
    objective_execution: list[ObjectiveExecutionRow] = Field(default_factory=list)
    weekday_miss_hotspots: list[WeekdayMissHotspot] = Field(default_factory=list)
    review_digest: ReviewDigestSummary = Field(default_factory=ReviewDigestSummary)
    goldilocks_suggestions: list[GoldilocksSuggestion] = Field(default_factory=list)
    flexible_habits: list[Activity] = Field(default_factory=list)
    latest_weekly_review: WeeklyReview | None = None
    recent_checkpoints: list[Checkpoint] = Field(default_factory=list)
    weekly_capacity: WeeklyCapacitySummary | None = None


class WeeklyReviewV2Response(BaseModel):
    """Response returned after saving a v2 Sunday weekly review and optional day placements."""

    weekly_review: WeeklyReview
    updated_activities: list[Activity] = Field(default_factory=list)
    weekly_capacity: WeeklyCapacitySummary | None = None


class SharedObjectiveView(BaseModel):
    """Privacy-filtered household projection for a `visibility='household'` objective (Q5, A-24)."""

    goal_id: SafeIdStr
    title: str
    status: GoalStatusType
    active_phase_title: str = ""
    adherence_pct: FiniteFloat = Field(default=0.0, ge=0.0, le=100.0)
    planned_actions: SafeInt = Field(default=0, ge=0)
    completed_actions: SafeInt = Field(default=0, ge=0)
    minimum_rescued_actions: SafeInt = Field(default=0, ge=0)
    missed_actions: SafeInt = Field(default=0, ge=0)
    verdict: DiagnosticVerdictType = Field(default="getting_started")
    verdict_headline: str = ""
    verdict_label: str = ""
    best_streak: SafeInt = Field(default=0, ge=0)
    current_streak: SafeInt = Field(default=0, ge=0)
    due_checkpoint: bool = False
    next_checkpoint_date: IsoDateStr | None = None
    measurements: list[dict[str, Any]] = Field(default_factory=list)


class TodayExecutionReality(BaseModel):
    """Weekly `Done · 2-min · Missed · Left` reality strip & drift alert for `Today` (Q2, Q3)."""

    week_start_date: IsoDateStr
    done_actions: SafeInt = Field(default=0, ge=0)
    minimum_rescued_actions: SafeInt = Field(default=0, ge=0)
    missed_actions: SafeInt = Field(default=0, ge=0)
    remaining_actions: SafeInt = Field(default=0, ge=0)
    planned_actions: SafeInt = Field(default=0, ge=0)
    adherence_pct: FiniteFloat = Field(default=0.0, ge=0.0, le=100.0)
    drift_alert: bool = False
    drift_alert_active: bool = False
    drift_threshold_pct: SafeInt = Field(default=60, ge=0, le=100)
    recovery_active: bool = False
    recovery_recommended: bool = False
    next_best_action: dict[str, Any] | None = None


class BlueprintSummary(BaseModel):
    """Curated phased starter blueprint summary (`GET /api/blueprints` & `503` AI fallback)."""

    blueprint_id: SafeIdStr
    title: str = Field(min_length=1, max_length=120)
    tagline: str = Field(min_length=1, max_length=240)
    default_weeks: SafeInt = Field(ge=2, le=104)
    phase_titles: list[str] = Field(default_factory=list, max_length=USER_PLAN_MAX_PHASES)
    disclaimer: str = Field(default="", max_length=300)
    tags: list[str] = Field(default_factory=list, max_length=16)
    default_visibility: GoalVisibilityType = Field(default="private")


class BlueprintsListResponse(BaseModel):
    """Response returned by `GET /api/blueprints`."""

    blueprints: list[BlueprintSummary] = Field(default_factory=list)


class BlueprintCustomizeRequest(BaseModel):
    """Customization request payload (`POST /api/blueprints/{blueprint_id}/customize`)."""

    start_date: IsoDateStr | None = Field(default=None)
    target_weeks: int | None = Field(default=None, ge=2, le=104)
    availability_days_per_week: SafeInt = Field(default=4, ge=1, le=7)
    baseline_overrides: dict[str, FiniteFloat] = Field(default_factory=dict, max_length=10)

    @field_validator("target_weeks", mode="before")
    @classmethod
    def _reject_bool_target_weeks(cls, v: Any) -> Any:
        return _reject_bool_opt_int(v)


class BlueprintCustomizeResponse(BaseModel):
    """Deterministic customized blueprint draft with scaling notes and capacity impact (`F25`)."""

    blueprint: BlueprintSummary
    draft: GoalDraftPlan
    scaling_notes: list[str] = Field(default_factory=list, max_length=16)
    required_weekly_rate: dict[str, FiniteFloat | None] = Field(default_factory=dict)
    disclaimer: str = Field(default="", max_length=300)
    weekly_capacity_impact: WeeklyCapacitySummary | None = Field(default=None)


class AiDraftRequest(BaseModel):
    """Single-shot AI plan drafting request (`POST /api/goals/ai-draft`) (`F26`)."""

    user_goal: str = Field(min_length=1, max_length=500)
    target_weeks: int | None = Field(default=None, ge=2, le=104)
    availability_days_per_week: SafeInt = Field(default=4, ge=1, le=7)

    @field_validator("user_goal")
    @classmethod
    def _clean_user_goal(cls, v: str) -> str:
        return validate_safe_text(v, field_name="user_goal", max_length=500)

    @field_validator("target_weeks", mode="before")
    @classmethod
    def _reject_bool_target_weeks(cls, v: Any) -> Any:
        return _reject_bool_opt_int(v)


class AiDraftResponse(BaseModel):
    """Single-shot AI objective plan draft response (never auto-committed) (`F26`)."""

    draft: GoalDraftPlan
    model: str = Field(min_length=1, max_length=120)
    remaining_requests_today: SafeInt = Field(ge=0)
    disclosure: str = Field(min_length=1, max_length=400)
    disclaimer: str = Field(default="", max_length=300)
    required_weekly_rate: dict[str, FiniteFloat | None] = Field(default_factory=dict)
    weekly_capacity_impact: WeeklyCapacitySummary | None = Field(default=None)


TodayResponse.model_rebuild()
EnrichedGoalView.model_rebuild()
GoalsListResponse.model_rebuild()


