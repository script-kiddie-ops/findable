"""Civil-date validity and household time zone conversion."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CIVIL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FULL_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T")


def validity_field_kind(raw: str) -> Literal["civil", "bad_validity"]:
    if FULL_TIMESTAMP_RE.match(raw):
        return "bad_validity"
    if not CIVIL_DATE_RE.match(raw):
        return "bad_validity"
    try:
        date.fromisoformat(raw)
    except ValueError:
        return "bad_validity"
    return "civil"


def household_local_date(observed_at: str, tz_name: str) -> str | Literal["bad_timezone"]:
    try:
        zone = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return "bad_timezone"
    dt = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    return dt.astimezone(zone).date().isoformat()


def civil_date_to_utc_instant(civil: str, tz_name: str) -> str | Literal["bad_timezone"]:
    try:
        zone = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return "bad_timezone"
    try:
        day = date.fromisoformat(civil)
    except ValueError:
        return "bad_timezone"
    next_day = day + timedelta(days=1)
    local_midnight = datetime(next_day.year, next_day.month, next_day.day, 0, 0, 0, tzinfo=zone)
    return local_midnight.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
