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
HHMM_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
EMAIL_SIMPLE_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DEFAULT_TRACKED_HOURS_PER_DAY: float = 10.0

DEFAULT_CATEGORY_SPECS: tuple[dict[str, Any], ...] = (
    {
        "slug": "core_work",
        "name": "Core work",
        "color": "#2F66D0",
        "icon": "briefcase",
        "percent": 40.0,
        "sort_order": 0,
    },
    {
        "slug": "housekeeping",
        "name": "Housekeeping",
        "color": "#E09B2D",
        "icon": "home",
        "percent": 30.0,
        "sort_order": 1,
    },
    {
        "slug": "self_improvement",
        "name": "Self-improvement",
        "color": "#6C9E78",
        "icon": "spark",
        "percent": 20.0,
        "sort_order": 2,
    },
    {
        "slug": "other",
        "name": "Other",
        "color": "#D15F3B",
        "icon": "grid",
        "percent": 10.0,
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


def _validate_allocations_sum_100(allocations: list[CategoryAllocation]) -> list[CategoryAllocation]:
    if not allocations:
        raise ValueError("TimeBudget must contain at least one category allocation.")
    seen: set[str] = set()
    total = 0.0
    for item in allocations:
        if item.category_id in seen:
            raise ValueError(f"Duplicate category_id '{item.category_id}' in allocations.")
        seen.add(item.category_id)
        total += item.percent
    if abs(total - 100.0) >= 1e-6:
        raise ValueError(f"Category allocation percentages must sum to 100 (got {total:.4f}).")
    return allocations


# ---------------------------------------------------------------------------
# Annotated Scalar Types & Enumerations
# ---------------------------------------------------------------------------

SafeIdStr = Annotated[str, BeforeValidator(_coerce_safe_id)]
IsoDateStr = Annotated[str, BeforeValidator(_coerce_iso_date)]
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

RawPlanPeriodLiteral = Literal[
    "today",
    "this_week",
    "last_7_days",
    "this_month",
    "last_30_days",
]
PlanPeriodType = Annotated[RawPlanPeriodLiteral, BeforeValidator(_normalize_period)]

ScoreEventReasonType = Literal[
    "activity_minutes",
    "activity_check",
    "task_complete",
    "hard_task_bonus",
    "start_timer_bonus",
    "all_due_met_bonus",
    "undo_reversal",
]
GoalStatusType = Literal["active", "achieved", "archived"]
MetricDirectionType = Literal["increase", "decrease"]
TaskRequestStatusType = Literal["pending", "accepted", "declined", "counter_proposed"]
TaskRequestDecisionType = Literal["accept", "decline", "counter_propose"]
SenderRequestStatusType = Literal["pending", "scheduled", "done", "overdue"]
HardTimerActionType = Literal["start", "finish"]

ActivityKindLiteral = ActivityKindType
CheerCodeLiteral = Literal["streak", "consistency", "milestone", "keep_going"]
ALL_CHEER_CODES: tuple[CheerCodeLiteral, ...] = (
    "streak",
    "consistency",
    "milestone",
    "keep_going",
)
CHEER_CODE_LABELS: dict[CheerCodeLiteral, str] = {
    "streak": "Cheering your streak!",
    "consistency": "Cheering your consistency!",
    "milestone": "Celebrating your milestone!",
    "keep_going": "Keep going — one small rep counts!",
}
ChainDayStatusLiteral = Literal["met", "minimum", "slip", "missed", "not_due", "pending"]
GoalMomentumStateLiteral = Literal[
    "achieved",
    "getting_started",
    "plateau_stay_course",
    "compounding",
    "effort_gap",
]
GoldilocksRuleLiteral = Literal["scale_down", "add_minimum", "level_up"]

# ---------------------------------------------------------------------------
# 1. SharingSettings, User, UserPublic, SessionRecord & OAuthPendingState
# ---------------------------------------------------------------------------


class SharingSettings(BaseModel):
    """Owner-controlled household sharing flags (4 default ON, 5 opt-in OFF)."""

    share_points: bool = True
    share_streaks: bool = True
    share_plan_vs_actual: bool = True
    share_sent_task_status: bool = True
    share_measurements: bool = False
    share_task_titles: bool = False
    share_time_entries: bool = False
    share_discipline_score: bool = False
    share_postpone_reasons: bool = False


class PartialSharingSettings(BaseModel):
    """Partial update payload for `SharingSettings`."""

    share_points: bool | None = None
    share_streaks: bool | None = None
    share_plan_vs_actual: bool | None = None
    share_sent_task_status: bool | None = None
    share_measurements: bool | None = None
    share_task_titles: bool | None = None
    share_time_entries: bool | None = None
    share_discipline_score: bool | None = None
    share_postpone_reasons: bool | None = None


class UserPublic(BaseModel):
    """Client-safe user profile projection exposing `email_masked` (never raw `email`)."""

    user_id: SafeIdStr
    email_masked: str = Field(min_length=3, max_length=120)
    name: str = Field(min_length=1, max_length=80)
    timezone: str = Field(default="America/Los_Angeles", min_length=1, max_length=64)
    active_window_start: HhmmStr = Field(default="07:00")
    active_window_end: HhmmStr = Field(default="22:00")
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
    active_window_start: HhmmStr = Field(default="07:00")
    active_window_end: HhmmStr = Field(default="22:00")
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

    @model_validator(mode="after")
    def _validate_user_invariants(self) -> User:
        if parse_hhmm_minutes(self.active_window_end) <= parse_hhmm_minutes(self.active_window_start):
            raise ValueError("active_window_end must be strictly after active_window_start.")
        self.email_masked = mask_email(self.email)
        return self

    def to_public(self) -> UserPublic:
        """Returns a safe `UserPublic` DTO with raw `email` and `google_sub` stripped."""
        return UserPublic(
            user_id=self.user_id,
            email_masked=mask_email(self.email),
            name=self.name,
            timezone=self.timezone,
            active_window_start=self.active_window_start,
            active_window_end=self.active_window_end,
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
# 3. Category & TimeBudget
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


class CategoryAllocation(BaseModel):
    """Single category share (`0..100` percent) inside a user's `TimeBudget`."""

    category_id: SafeIdStr
    percent: FiniteFloat = Field(ge=0.0, le=100.0)


class TimeBudget(BaseModel):
    """Daily tracked time budget whose category percentages must sum strictly to 100."""

    user_id: SafeIdStr
    tracked_hours_per_day: FiniteFloat = Field(
        default=DEFAULT_TRACKED_HOURS_PER_DAY,
        gt=0.0,
        le=24.0,
    )
    allocations: list[CategoryAllocation] = Field(min_length=1, max_length=50)
    updated_at: str = Field(default_factory=utc_now_iso)

    @model_validator(mode="after")
    def _check_sum_equals_100(self) -> TimeBudget:
        _validate_allocations_sum_100(self.allocations)
        return self


# ---------------------------------------------------------------------------
# 4. Activity, Task, PostponementRecord, TimeEntry, DailyRollup, WeeklyReview, ScoreEvent
# ---------------------------------------------------------------------------


class Activity(BaseModel):
    """Recurring scheduled activity (`duration`, `count`, `yes_no`, or `avoid`)."""

    activity_id: SafeIdStr = Field(default_factory=lambda: new_id("act"))
    user_id: SafeIdStr
    category_id: SafeIdStr
    title: str = Field(min_length=1, max_length=120)
    kind: ActivityKindType = Field(default="duration")
    daily_target: SafeInt = Field(default=30, ge=1, le=10000)
    schedule_days: list[SafeInt] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    quick_increments: list[SafeInt] = Field(default_factory=lambda: [15, 30, 60])
    minimum_version: str = Field(default="", max_length=160)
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
        if not v:
            raise ValueError("schedule_days must include at least one weekday (0=Mon..6=Sun).")
        for day in v:
            if day < 0 or day > 6:
                raise ValueError(f"Weekday {day} out of range 0..6.")
        return sorted(set(v))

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
    """Actionable one-off or household-accepted task with optional daily hard-task flag."""

    task_id: SafeIdStr = Field(default_factory=lambda: new_id("tsk"))
    user_id: SafeIdStr
    category_id: SafeIdStr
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
    category_id: SafeIdStr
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
    """5-minute Sunday weekly reflection and optional next-week budget adjustment."""

    review_id: SafeIdStr = Field(default_factory=lambda: new_id("rev"))
    user_id: SafeIdStr
    week_start_date: IsoDateStr
    wins_note: str = Field(default="", max_length=1000)
    misses_note: str = Field(default="", max_length=1000)
    adjustment_note: str = Field(default="", max_length=1000)
    next_week_allocations: list[CategoryAllocation] | None = Field(default=None)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("wins_note", "misses_note", "adjustment_note")
    @classmethod
    def _clean_review_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="review_note", allow_empty=True, max_length=1000)

    @model_validator(mode="after")
    def _validate_next_week_allocations(self) -> WeeklyReview:
        if self.next_week_allocations is not None:
            _validate_allocations_sum_100(self.next_week_allocations)
        return self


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
    """Outcome goal linked to recurring effort activities (including `avoid` activities)."""

    goal_id: SafeIdStr = Field(default_factory=lambda: new_id("goal"))
    user_id: SafeIdStr
    title: str = Field(min_length=1, max_length=140)
    why: str = Field(default="", max_length=400)
    identity_statement: str = Field(default="", max_length=160)
    target_date: IsoDateStr | None = Field(default=None)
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
    """Directional measurable target (`increase` or `decrease`) with check-in cadence."""

    metric_id: SafeIdStr = Field(default_factory=lambda: new_id("met"))
    goal_id: SafeIdStr
    user_id: SafeIdStr
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=24)
    direction: MetricDirectionType
    baseline: FiniteFloat
    target: FiniteFloat
    min_valid: FiniteFloat = Field(default=0.0)
    max_valid: FiniteFloat = Field(default=100_000.0)
    cadence: MetricCadenceType = Field(default="weekly")
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)

    @field_validator("unit")
    @classmethod
    def _clean_unit(cls, v: str) -> str:
        return validate_safe_text(v, field_name="unit", max_length=24)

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
    category_id: SafeIdStr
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


class IdentityVoteFeedback(BaseModel):
    goal_id: str | None = None
    goal_title: str = ""
    identity_statement: str
    votes_30d: int
    votes_total: int


class StackedActivityPrompt(BaseModel):
    activity_id: str
    title: str
    category_id: str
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
    category_id: SafeIdStr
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


class CategoryPaceSummary(BaseModel):
    category_id: str
    name: str
    color: str
    percent: float
    planned_daily_minutes: int
    expected_now_minutes: int
    logged_minutes: int
    deficit_minutes: int


class CatchUpStep(BaseModel):
    category_id: str
    category_name: str
    target_type: Literal["activity", "task", "category"]
    target_id: str
    title: str
    suggested_minutes: int
    message: str


class PaceSummary(BaseModel):
    status: Literal["behind", "on_pace"]
    elapsed_fraction: float
    expected_minutes: int
    logged_minutes: int
    deficit_minutes: int
    categories: list[CategoryPaceSummary] = Field(default_factory=list)
    unlogged_minutes: int
    catch_up_step: CatchUpStep | None = None


class HardTaskSummary(BaseModel):
    task_id: str
    title: str
    carry_over_count: int
    hard_timer_started_at: str | None = None
    hard_timer_completed_at: str | None = None
    estimated_minutes: int
    category_id: str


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
    category_id: str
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


class TodayTaskCard(BaseModel):
    task_id: str
    title: str
    category_id: str
    category_color: str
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
    pace: PaceSummary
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


# --- M2: Plan, Budget, Capacity Strip & Weekly Review ---


class BudgetUpdateRequest(BaseModel):
    tracked_hours_per_day: FiniteFloat = Field(
        default=DEFAULT_TRACKED_HOURS_PER_DAY,
        gt=0.0,
        le=24.0,
    )
    allocations: list[CategoryAllocation] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _check_sum_equals_100(self) -> BudgetUpdateRequest:
        _validate_allocations_sum_100(self.allocations)
        return self


class BudgetResponse(BaseModel):
    budget: TimeBudget


class ActivityUpsertRequest(BaseModel):
    activity_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=120)
    category_id: SafeIdStr
    kind: ActivityKindType = Field(default="duration")
    daily_target: SafeInt = Field(default=1, ge=1, le=10000)
    schedule_days: list[SafeInt] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    quick_increments: list[SafeInt] | None = Field(default=None)
    minimum_version: str | None = Field(default=None, max_length=160)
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

    @field_validator("minimum_version", mode="before")
    @classmethod
    def _clean_min_version(cls, v: Any) -> str | None:
        if v is None:
            return None
        return validate_safe_text(v, field_name="minimum_version", allow_empty=True, max_length=160)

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
        if not v:
            raise ValueError("schedule_days cannot be empty.")
        for d in v:
            if d < 0 or d > 6:
                raise ValueError(f"Weekday {d} out of range 0..6.")
        return sorted(set(v))

    @model_validator(mode="after")
    def _normalize_defaults_for_kind(self) -> ActivityUpsertRequest:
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
    next_week_allocations: list[CategoryAllocation] | None = Field(default=None)

    @field_validator("wins_note", "misses_note", "adjustment_note")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return validate_safe_text(v, field_name="review_note", allow_empty=True, max_length=1000)

    @model_validator(mode="after")
    def _validate_allocs(self) -> WeeklyReviewRequest:
        if self.next_week_allocations is not None:
            _validate_allocations_sum_100(self.next_week_allocations)
        return self


class WeeklyReviewResponse(BaseModel):
    weekly_review: WeeklyReview
    budget: TimeBudget


class CapacityStripDay(BaseModel):
    date: str
    weekday: str
    committed_minutes: int
    budget_minutes: int
    overloaded: bool


class PlanCategoryComparison(BaseModel):
    category_id: str
    name: str
    color: str
    planned_minutes: int
    logged_minutes: int


class PlanVsActualSummary(BaseModel):
    days_in_period: int
    total_budget_minutes: int
    total_logged_minutes: int
    unlogged_minutes: int
    categories: list[PlanCategoryComparison] = Field(default_factory=list)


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


class PlanResponse(BaseModel):
    period: RawPlanPeriodLiteral
    budget: TimeBudget
    categories: list[Category] = Field(default_factory=list)
    activities: list[Activity] = Field(default_factory=list)
    capacity_strip: list[CapacityStripDay] = Field(default_factory=list)
    plan_vs_actual: PlanVsActualSummary
    week_tasks: list[Task] = Field(default_factory=list)
    latest_weekly_review: WeeklyReview | None = None
    review_digest: ReviewDigestSummary = Field(default_factory=ReviewDigestSummary)
    goldilocks_suggestions: list[GoldilocksSuggestion] = Field(default_factory=list)


# --- M2: Me, Scoring, Settings, Export & Account Deletion ---


class UserSettingsUpdateRequest(BaseModel):
    """Partial user preferences & sharing update (accepts nested or flat sharing keys)."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    active_window_start: HhmmStr | None = Field(default=None)
    active_window_end: HhmmStr | None = Field(default=None)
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

    @model_validator(mode="after")
    def _check_window_pair(self) -> UserSettingsUpdateRequest:
        if (
            self.active_window_start is not None
            and self.active_window_end is not None
            and parse_hhmm_minutes(self.active_window_end)
            <= parse_hhmm_minutes(self.active_window_start)
        ):
            raise ValueError("active_window_end must be strictly after active_window_start.")
        return self

    def merge_into_sharing(self, current: SharingSettings) -> SharingSettings:
        """Applies both nested `sharing` and flat `share_*` fields onto `current`."""
        data = current.model_dump()
        if self.sharing is not None:
            for key, val in self.sharing.model_dump(exclude_none=True).items():
                data[key] = val
        for key in data:
            flat_val = getattr(self, key, None)
            if flat_val is not None:
                data[key] = flat_val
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


# --- M3: Goals & Measurements ---


class GoalUpsertRequest(BaseModel):
    goal_id: SafeIdStr | None = Field(default=None)
    title: str = Field(min_length=1, max_length=140)
    why: str = Field(default="", max_length=400)
    identity_statement: str | None = Field(default=None, max_length=160)
    target_date: IsoDateStr | None = Field(default=None)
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


class GoalResponse(BaseModel):
    goal: Goal


class MetricCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=24)
    direction: MetricDirectionType
    baseline: FiniteFloat
    target: FiniteFloat
    cadence: MetricCadenceType = Field(default="weekly")
    min_valid: FiniteFloat | None = Field(default=None)
    max_valid: FiniteFloat | None = Field(default=None)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        return validate_safe_text(v, field_name="name", max_length=80)

    @field_validator("unit")
    @classmethod
    def _clean_unit(cls, v: str) -> str:
        return validate_safe_text(v, field_name="unit", max_length=24)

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
        self.min_valid = r_min
        self.max_valid = r_max
        return self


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


class GoalsListResponse(BaseModel):
    goals: list[EnrichedGoalView] = Field(default_factory=list)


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
    planned_date: IsoDateStr | None = Field(default=None)
    decline_reason: PostponeReasonCode | None = Field(default=None)
    reason_code: PostponeReasonCode | None = Field(default=None)
    counter_proposed_date: IsoDateStr | None = Field(default=None)

    @model_validator(mode="after")
    def _enforce_decision_requirements(self) -> TaskRequestDecideRequest:
        if self.decline_reason is None and self.reason_code is not None:
            self.decline_reason = self.reason_code
        if self.decision == "accept":
            if not self.category_id:
                raise ValueError("category_id is required when accepting a TaskRequest.")
            self.category_id = validate_safe_id(self.category_id, field_name="category_id")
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
