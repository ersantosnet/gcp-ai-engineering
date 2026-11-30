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
"""Stateless Google Calendar template URL and RFC 5545 `.ics` time-block builders (zero OAuth calendar scopes)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from stride.clock import (
    Clock,
    parse_hhmm_minutes,
    parse_iso_date,
    validate_timezone,
)
from stride.models import (
    Activity,
    Task,
    User,
    validate_safe_id,
    validate_safe_text,
)
from stride.storage.base import StrideRepository

GOOGLE_CALENDAR_RENDER_ENDPOINT: str = "https://calendar.google.com/calendar/render"
ICS_MAX_LINE_OCTETS: int = 75


class CalendarValidationError(ValueError):
    """Domain validation error mapped to HTTP 422."""


class CalendarNotFoundError(LookupError):
    """Missing or cross-tenant task/activity lookup failure mapped to HTTP 404."""


@dataclass(frozen=True)
class ResolvedCalendarBlock:
    """Timezone-resolved calendar time block ready for Google Calendar URL or RFC 5545 `.ics` export."""

    user_id: str
    timezone: str
    title: str
    details: str
    local_date: str
    start_hhmm: str
    minutes: int
    utc_start_compact: str
    utc_end_compact: str
    uid: str
    filename: str


def resolve_calendar_block(
    *,
    repo: StrideRepository,
    clock: Clock,
    user: User,
    title: str | None = None,
    date_str: str | None = None,
    start_hhmm: str | None = None,
    minutes: int | None = None,
    task_id: str | None = None,
    activity_id: str | None = None,
) -> ResolvedCalendarBlock:
    """Resolves and validates an owned calendar block (`404` on foreign/missing IDs, `422` on bad parameters)."""
    task: Task | None = None
    if task_id is not None:
        try:
            cleaned_tid = validate_safe_id(task_id, field_name="task_id")
        except ValueError as exc:
            raise CalendarValidationError(str(exc)) from exc
        task = repo.get_task(user.user_id, cleaned_tid)
        if task is None:
            raise CalendarNotFoundError("Task not found.")

    activity: Activity | None = None
    if activity_id is not None:
        try:
            cleaned_aid = validate_safe_id(activity_id, field_name="activity_id")
        except ValueError as exc:
            raise CalendarValidationError(str(exc)) from exc
        activity = repo.get_activity(user.user_id, cleaned_aid)
        if activity is None:
            raise CalendarNotFoundError("Activity not found.")

    if title is not None and title.strip():
        try:
            resolved_title = validate_safe_text(title, field_name="title", max_length=160)
        except ValueError as exc:
            raise CalendarValidationError(str(exc)) from exc
    elif title is not None and not title.strip() and task is None and activity is None:
        raise CalendarValidationError("Calendar block title cannot be empty.")
    elif task is not None:
        resolved_title = task.title
    elif activity is not None:
        resolved_title = activity.title
    else:
        raise CalendarValidationError("Provide 'title', 'task_id', or 'activity_id'.")

    if date_str is not None:
        try:
            parsed_date = parse_iso_date(date_str)
        except ValueError as exc:
            raise CalendarValidationError(str(exc)) from exc
    elif task is not None and (task.planned_date or task.due_date):
        try:
            parsed_date = parse_iso_date(str(task.planned_date or task.due_date))
        except ValueError as exc:
            raise CalendarValidationError(str(exc)) from exc
    elif task is not None or activity is not None:
        parsed_date = clock.today_local_date(user.timezone)
    else:
        raise CalendarValidationError("Calendar date (YYYY-MM-DD) is required.")

    raw_hhmm = start_hhmm if start_hhmm is not None else "09:00"
    try:
        start_total_min = parse_hhmm_minutes(raw_hhmm)
    except ValueError as exc:
        raise CalendarValidationError(str(exc)) from exc
    resolved_hhmm = raw_hhmm.strip()

    if minutes is not None:
        if isinstance(minutes, bool) or minutes < 1 or minutes > 1440:
            raise CalendarValidationError("Duration minutes must be between 1 and 1440.")
        resolved_minutes = int(minutes)
    elif task is not None:
        resolved_minutes = int(task.estimated_minutes)
    elif activity is not None:
        resolved_minutes = int(activity.daily_target) if activity.kind == "duration" else 15
    else:
        resolved_minutes = 30

    tz = validate_timezone(user.timezone)
    local_start = datetime(
        parsed_date.year,
        parsed_date.month,
        parsed_date.day,
        start_total_min // 60,
        start_total_min % 60,
        0,
        tzinfo=tz,
    )
    utc_start = local_start.astimezone(UTC)
    utc_end = utc_start + timedelta(minutes=resolved_minutes)
    utc_start_compact = utc_start.strftime("%Y%m%dT%H%M%SZ")
    utc_end_compact = utc_end.strftime("%Y%m%dT%H%M%SZ")

    if task is not None:
        cat = (
            repo.get_category(user.user_id, task.category_id)
            if task.category_id is not None
            else None
        )
        cat_label = cat.name if cat is not None else "Task"
        details = f"Stride task ({cat_label})" + (f" - {task.notes}" if task.notes else "")
    elif activity is not None:
        cat = (
            repo.get_category(user.user_id, activity.category_id)
            if activity.category_id is not None
            else None
        )
        cat_label = cat.name if cat is not None else "Activity"
        details = f"Stride activity ({cat_label})"
    else:
        details = "Planned time block in Stride"

    uid_seed = (
        f"{user.user_id}|{task.task_id if task else ''}|"
        f"{activity.activity_id if activity else ''}|{resolved_title}|"
        f"{utc_start_compact}|{utc_end_compact}"
    )
    uid_hash = hashlib.sha256(uid_seed.encode("utf-8")).hexdigest()[:24]
    uid = f"stride-{uid_hash}@stride.local"

    slug = re.sub(r"[^a-z0-9]+", "-", resolved_title.lower()).strip("-")[:40] or "block"
    filename = f"stride-{slug}-{parsed_date.isoformat()}.ics"

    return ResolvedCalendarBlock(
        user_id=user.user_id,
        timezone=user.timezone,
        title=resolved_title,
        details=details,
        local_date=parsed_date.isoformat(),
        start_hhmm=resolved_hhmm,
        minutes=resolved_minutes,
        utc_start_compact=utc_start_compact,
        utc_end_compact=utc_end_compact,
        uid=uid,
        filename=filename,
    )


def build_google_calendar_url(block: ResolvedCalendarBlock) -> str:
    """Builds a stateless `calendar.google.com/calendar/render?action=TEMPLATE` URL."""
    params = urlencode(
        {
            "action": "TEMPLATE",
            "text": block.title,
            "dates": f"{block.utc_start_compact}/{block.utc_end_compact}",
            "details": block.details,
            "ctz": block.timezone,
        }
    )
    return f"{GOOGLE_CALENDAR_RENDER_ENDPOINT}?{params}"


def escape_ics_text(value: str) -> str:
    """Escapes TEXT property values per RFC 5545 Section 3.3.11."""
    normalized = (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    normalized = normalized.replace(";", r"\;").replace(",", r"\,")
    return normalized.replace("\n", r"\n")


def fold_ics_line(line: str, max_octets: int = ICS_MAX_LINE_OCTETS) -> str:
    """Folds a logical iCalendar line to `<= 75` UTF-8 octets per RFC 5545 Section 3.1 without splitting codepoints."""
    if len(line.encode("utf-8")) <= max_octets:
        return line

    segments: list[str] = []
    current_chars: list[str] = []
    current_bytes = 0
    limit = max_octets

    for ch in line:
        ch_len = len(ch.encode("utf-8"))
        if current_chars and current_bytes + ch_len > limit:
            segments.append("".join(current_chars))
            current_chars = [ch]
            current_bytes = ch_len
            limit = max_octets - 1  # account for leading space on continuation lines
        else:
            current_chars.append(ch)
            current_bytes += ch_len

    if current_chars:
        segments.append("".join(current_chars))

    return "\r\n ".join(segments)


def build_ics_document(block: ResolvedCalendarBlock, clock: Clock) -> str:
    """Generates a deterministic RFC 5545 `.ics` document with CRLF (`\\r\\n`) line endings."""
    dtstamp = clock.now_utc().strftime("%Y%m%dT%H%M%SZ")
    lines = (
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Stride//Time Blocking//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-TIMEZONE:{escape_ics_text(block.timezone)}",
        "BEGIN:VEVENT",
        f"UID:{block.uid}",
        f"DTSTAMP:{dtstamp}",
        f"DTSTART:{block.utc_start_compact}",
        f"DTEND:{block.utc_end_compact}",
        f"SUMMARY:{escape_ics_text(block.title)}",
        f"DESCRIPTION:{escape_ics_text(block.details)}",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR",
    )
    return "\r\n".join(fold_ics_line(line) for line in lines) + "\r\n"
