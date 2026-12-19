"""Parse metadata values. A value that cannot be trusted becomes None and is counted."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, datetime, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

import pandas as pd

from canopy.common import ConfigError

MISSING = {"", "na", "n/a", "nan", "nat", "null", "none", "-", "--", "?", "unknown"}
NUMERIC_DATE = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](?:\d{4}|\d{2})(?!\d)")
# Values from which pandas would invent the missing day, month or date.
INCOMPLETE = re.compile(r"^(\d{4}([-/.]\d{1,2})?|[a-z]+\.?,? \d{4}|\d{1,2}:\d{2}.*)$", re.I)
CLOCK = re.compile(r"\d{1,2}:\d{2}|\dT\d{2}|\d{8}[ _T-]?\d{4}|\d\s*[ap]m\b", re.I)
PLAIN_NUMBER = re.compile(r"^-?(0|[1-9]\d*)(\.\d+)?$")


def text(value: Any) -> str | None:
    """A cell as clean text, or None for empty and missing markers."""
    if value is None or value is pd.NaT or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, datetime):
        # Spreadsheets store a date as midnight; keep it a date so no time is implied.
        midnight = value.time() == datetime.min.time()
        return value.date().isoformat() if midnight else value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # spreadsheets and JSON turn ids such as 12 into 12.0
    cleaned = " ".join(str(value).split())
    return None if cleaned.casefold() in MISSING else cleaned


def number(value: str | None, low: float = -math.inf, high: float = math.inf) -> float | None:
    """A finite float within range, else None."""
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) and low <= result <= high else None


def env_value(value: str | None) -> Any:
    """Environmental value: a number when it plainly is one (``007`` stays text)."""
    return float(value) if value is not None and PLAIN_NUMBER.match(value) else value


def has_clock(raw: str | None) -> bool:
    """True if the original text contains a time of day, not only a date."""
    return bool(raw and CLOCK.search(raw))


def timestamp_parser(
    values: list[str | None], fmt: str | None, zone: str, warn: Callable[[str], None], where: str,
) -> Callable[[str | None], pd.Timestamp | None]:
    """Build a parser for one column, deciding once whether the day comes first."""
    try:
        tz = ZoneInfo(zone)
    except Exception as error:
        raise ConfigError(f"{where}: unknown timezone {zone!r}") from error

    day_first: bool | None = False
    if fmt is None:
        pairs = [(int(m[1]), int(m[2])) for v in values if v and (m := NUMERIC_DATE.match(v))]
        day, month = any(a > 12 for a, _ in pairs), any(b > 12 for _, b in pairs)
        if day and month:
            day_first = None
            warn(f"{where}: mixes day-first and month-first dates; ambiguous ones are left empty")
        elif day or (pairs and not month):
            day_first = True
            if not day:
                warn(f"{where}: cannot tell day from month (e.g. {next(v for v in values if v and NUMERIC_DATE.match(v))!r}); "
                     "read as day first. Set timestamp_format to be sure")
    latest = datetime.now(timezone.utc).year + 1

    def parse(raw: str | None) -> pd.Timestamp | None:
        if raw is None:
            return None
        try:
            if fmt:
                stamp = pd.Timestamp(datetime.strptime(raw, fmt))
            else:
                if INCOMPLETE.match(raw):
                    return None
                first = day_first
                if (m := NUMERIC_DATE.match(raw)) and first is None:
                    if int(m[1]) <= 12 and int(m[2]) <= 12 and m[1] != m[2]:
                        return None
                    first = int(m[1]) > 12
                exif = re.sub(r"^(\d{4}):(\d{2}):(\d{2})", r"\1-\2-\3", raw)
                stamp = pd.to_datetime(exif, dayfirst=bool(first and m))
            if stamp is pd.NaT:
                return None
            if stamp.tzinfo is None:
                # Hours skipped or repeated by a clock change have no single UTC value.
                stamp = stamp.tz_localize(tz, ambiguous="NaT", nonexistent="NaT")
                if stamp is pd.NaT:
                    return None
            stamp = stamp.tz_convert("UTC")
        except (ValueError, OverflowError, TypeError):
            return None
        return stamp if 1990 <= stamp.year <= latest else None

    return parse


class Problems:
    """Count rejected values per column and report each column once."""

    def __init__(self) -> None:
        self.counts: Counter[str] = Counter()
        self.examples: dict[str, str] = {}

    def check(self, where: str, raw: str | None, parsed: Any) -> Any:
        """Return ``parsed``, counting a failure when text was present but unusable."""
        if raw is not None and parsed is None:
            self.counts[where] += 1
            self.examples.setdefault(where, raw)
        return parsed

    def report(self, warn: Callable[[str], None]) -> None:
        for where, n in self.counts.items():
            warn(f"{where}: {n} value(s) could not be used and were left empty, e.g. {self.examples[where]!r}")
