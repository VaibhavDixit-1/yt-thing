"""Duration, clock, date, weekday, and logical day helpers."""
from __future__ import annotations
import datetime as dt
import re
from . import constants as C

_DUR = re.compile(
    r"^\s*(?:(\d+(?:\.\d+)?)\s*h)?\s*(?:(\d+(?:\.\d+)?)\s*m)?\s*(?:(\d+(?:\.\d+)?)\s*s)?\s*$",
    re.I,
)


def parse_dur(text, bare: str | None = None) -> int | None:
    """Parse '30m', '1h30m', '90s' -> seconds. bare='m' treats unitless numbers as minutes."""
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    if bare and re.fullmatch(r"\d+(?:\.\d+)?", s):
        return int(round(float(s) * {"s": 1, "m": 60, "h": 3600}[bare]))
    m = _DUR.match(s)
    if not m or not any(m.groups()):
        return None
    h, mi, se = (float(x) if x else 0.0 for x in m.groups())
    return int(round(h * 3600 + mi * 60 + se))


def fmt_dur(sec: int | float) -> str:
    sec = max(0, int(round(sec)))
    if sec < 60:
        return f"{sec}s"
    if sec < 3600:
        return f"{max(1, round(sec / 60))}m"
    h, rem = divmod(sec, 3600)
    m = round(rem / 60)
    if m == 60:
        h, m = h + 1, 0
    return f"{h}h" if m == 0 else f"{h}h{m:02d}m"


def fmt_clock(sec: int | float) -> str:
    sec = max(0, int(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_clock(text: str) -> int:
    parts = [int(p) for p in str(text).split(":")]
    out = 0
    for p in parts:
        out = out * 60 + p
    return out


def parse_time(text: str) -> int | None:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(text))
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    return hh * 60 + mm


def parse_date(text) -> dt.date | None:
    if isinstance(text, dt.date):
        return text
    try:
        return dt.date.fromisoformat(str(text).strip())
    except ValueError:
        return None


def parse_bool(text) -> bool | None:
    if isinstance(text, bool):
        return text
    s = str(text).strip().lower()
    if s in ("on", "true", "yes", "1"):
        return True
    if s in ("off", "false", "no", "0"):
        return False
    return None


def norm_weekday(word: str) -> str | None:
    w = word.strip().lower()[:3]
    return w if w in C.WEEKDAYS else None


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def effective_day(now: dt.datetime, day_start_min: int) -> dt.date:
    return (now - dt.timedelta(minutes=day_start_min)).date()


def weekday_abbr(d: dt.date) -> str:
    return C.WEEKDAYS[d.weekday()]
