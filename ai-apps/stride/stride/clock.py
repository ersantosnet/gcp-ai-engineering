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
"""Injectable timezone-aware clock and IANA timezone resolution utilities."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_ISO_DATE_STRICT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HHMM_STRICT_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_TZ_SAFE_RE = re.compile(r"^[A-Za-z0-9_\-+/\s]{1,64}$")


def validate_timezone(tz_name: str) -> ZoneInfo:
    """Validates an IANA timezone identifier and returns its `ZoneInfo` object.

    Raises `ValueError` on empty, malformed, or unknown IANA timezone names so
    Pydantic v2 validators map invalid timezones directly to HTTP 422.
    """
    if not isinstance(tz_name, str):
        raise ValueError("Timezone must be a string.")  # noqa: TRY004 (Pydantic v2 requires ValueError)
    cleaned = tz_name.strip()
    if not cleaned or not _TZ_SAFE_RE.match(cleaned):
        raise ValueError(f"Invalid IANA timezone format: {tz_name!r}")
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(f"Unknown IANA timezone: {cleaned!r}") from exc


def is_valid_timezone(tz_name: str) -> bool:
    """Returns True when `tz_name` resolves in the local IANA tzdata database."""
    try:
        validate_timezone(tz_name)
        return True
    except ValueError:
        return False


def parse_iso_date(date_str: str) -> date:
    """Strictly parses a `YYYY-MM-DD` calendar date string into `datetime.date`."""
    if not isinstance(date_str, str):
        raise ValueError("Date must be a YYYY-MM-DD string.")  # noqa: TRY004 (Pydantic v2 requires ValueError)
    cleaned = date_str.strip()
    if not _ISO_DATE_STRICT_RE.match(cleaned):
        raise ValueError(f"Invalid date format {date_str!r}; expected YYYY-MM-DD.")
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date {date_str!r}.") from exc


def parse_hhmm_minutes(hhmm: str) -> int:
    """Parses `HH:MM` (24-hour) into minutes since midnight (`0..1439`)."""
    if not isinstance(hhmm, str):
        raise ValueError("Time must be an HH:MM string.")  # noqa: TRY004 (Pydantic v2 requires ValueError)
    match = _HHMM_STRICT_RE.match(hhmm.strip())
    if not match:
        raise ValueError(f"Invalid HH:MM time {hhmm!r}; expected 00:00..23:59.")
    return int(match.group(1)) * 60 + int(match.group(2))


def parse_utc_timestamp(raw: str | datetime) -> datetime:
    """Parses an ISO-8601 timestamp string or `datetime` into timezone-aware UTC `datetime`."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned:
            raise ValueError("Timestamp cannot be empty.")
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
        except ValueError as exc:
            raise ValueError(f"Invalid ISO-8601 timestamp {raw!r}.") from exc
    else:
        raise ValueError("Timestamp must be an ISO-8601 string or datetime.")  # noqa: TRY004

    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def format_utc_iso(dt: datetime) -> str:
    """Formats a `datetime` as canonical UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`)."""
    utc_dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Injectable system clock resolving UTC instants and user-local dates/times."""

    def now_utc(self) -> datetime:
        """Returns the current timezone-aware UTC `datetime`."""
        return datetime.now(UTC)

    def timestamp(self) -> float:
        """Returns current UTC epoch seconds as `float`."""
        return self.now_utc().timestamp()

    def now_utc_iso(self) -> str:
        """Returns current UTC instant formatted as `YYYY-MM-DDTHH:MM:SSZ`."""
        return format_utc_iso(self.now_utc())

    def now_local(self, tz_name: str) -> datetime:
        """Converts `now_utc()` into the user's validated IANA timezone."""
        tz = validate_timezone(tz_name)
        return self.now_utc().astimezone(tz)

    def today_local_date(self, tz_name: str) -> date:
        """Returns the user's local calendar `date` in `tz_name`."""
        return self.now_local(tz_name).date()

    def today_local(self, tz_name: str) -> str:
        """Returns the user's local calendar date as `YYYY-MM-DD` in `tz_name`."""
        return self.now_local(tz_name).strftime("%Y-%m-%d")

    def time_hhmm_local(self, tz_name: str) -> str:
        """Returns the user's local 24-hour wall time as `HH:MM` in `tz_name`."""
        return self.now_local(tz_name).strftime("%H:%M")

    def minutes_since_midnight_local(self, tz_name: str) -> float:
        """Returns fractional minutes elapsed since local midnight (`0.0..1440.0`)."""
        local_dt = self.now_local(tz_name)
        return local_dt.hour * 60.0 + local_dt.minute + local_dt.second / 60.0


class FixedClock(Clock):
    """Deterministic controllable `Clock` for unit, repository, pace, and E2E tests."""

    def __init__(self, fixed_utc: datetime | str) -> None:
        self._fixed_utc: datetime = parse_utc_timestamp(fixed_utc)

    @classmethod
    def from_local(
        cls,
        local_date: str,
        local_hhmm: str,
        tz_name: str = "UTC",
        *,
        seconds: int = 0,
    ) -> FixedClock:
        """Constructs a `FixedClock` anchored at a specific local date and `HH:MM` in `tz_name`."""
        tz = validate_timezone(tz_name)
        d = parse_iso_date(local_date)
        mins = parse_hhmm_minutes(local_hhmm)
        local_dt = datetime(d.year, d.month, d.day, mins // 60, mins % 60, seconds, tzinfo=tz)
        return cls(local_dt.astimezone(UTC))

    def now_utc(self) -> datetime:
        return self._fixed_utc

    def set_utc(self, new_utc: datetime | str) -> datetime:
        """Moves the fixed clock to `new_utc` (aware `datetime` or ISO-8601 string)."""
        self._fixed_utc = parse_utc_timestamp(new_utc)
        return self._fixed_utc

    def advance(
        self,
        seconds: float = 0.0,
        days: int = 0,
        *,
        minutes: float = 0.0,
        hours: float = 0.0,
    ) -> datetime:
        """Advances the fixed clock by the specified delta and returns the new UTC instant."""
        self._fixed_utc = self._fixed_utc + timedelta(
            days=days,
            hours=hours,
            minutes=minutes,
            seconds=seconds,
        )
        return self._fixed_utc
