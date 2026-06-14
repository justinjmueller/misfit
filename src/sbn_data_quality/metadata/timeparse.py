"""Parsers that turn run start/end timestamps into Unix seconds.

Different metadata back-ends store times differently. ICARUS' ``runinfo`` stores
C-style strings such as ``"Wed Jan 15 14:07:04 CST 2020"`` (with an ambiguous
timezone abbreviation), while other sources store integer Unix seconds. Each
parser returns ``None`` for missing or unparseable values so the whitelist can
treat the run as having an unknown duration.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

__all__ = ["parse_icarus_datetime", "parse_unix_seconds"]

# US Central timezone offsets, matching gather_epics.py: CDT is UTC-5, CST UTC-6.
_TZ_OFFSETS = {
    "CDT": timezone(timedelta(hours=-5)),
    "CST": timezone(timedelta(hours=-6)),
}
_ICARUS_FORMAT = "%a %b %d %H:%M:%S %Y"


def parse_unix_seconds(value: object) -> int | None:
    """Parse a value already expressed in Unix seconds.

    Parameters
    ----------
    value : object
        An integer, float, or numeric string. Sentinel values such as ``"---"``,
        empty strings, and negatives are treated as missing.

    Returns
    -------
    int or None
        The Unix timestamp, or ``None`` if the value is missing or invalid.
    """
    if value is None:
        return None
    try:
        seconds = int(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return seconds if seconds >= 0 else None


def parse_icarus_datetime(value: object) -> int | None:
    """Parse an ICARUS ``runinfo`` date string into Unix seconds.

    The expected format is ``"<weekday> <month> <day> <HH:MM:SS> <TZ> <year>"``,
    for example ``"Wed Jan 15 14:07:04 CST 2020"``. The timezone abbreviation is
    interpreted as US Central (``CST`` = UTC-6, ``CDT`` = UTC-5).

    Parameters
    ----------
    value : object
        The date string. Sentinels such as ``"---"`` or empty strings, and any
        unparseable input, are treated as missing.

    Returns
    -------
    int or None
        The Unix timestamp, or ``None`` if the value is missing or invalid.
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text == "---":
        return None

    parts = text.split()
    if len(parts) != 6:
        return None
    *_, tz_abbrev, _year = parts
    tzinfo = _TZ_OFFSETS.get(tz_abbrev)
    if tzinfo is None:
        return None

    without_tz = " ".join(parts[:4] + parts[5:])
    try:
        naive = datetime.strptime(without_tz, _ICARUS_FORMAT)
    except ValueError:
        return None
    return int(naive.replace(tzinfo=tzinfo).timestamp())
