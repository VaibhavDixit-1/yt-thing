"""playlists.toml: tracked playlists, per-area defaults, and schedule words."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import constants as C
from . import fileformats
from . import timeutil as T
from . import urls
from .models import Bookmark

# Bare CLI words that name a key and take the next word as their value.
_WORD_KEYS = {
    "due": "due", "by": "due", "days": "days", "from": "from", "daily": "daily",
    "target": "target_minutes", "mode": "mode", "on_complete": "on_complete",
}

TEMPLATE = """# Tracked YouTube playlists. Add one with: yt add URL [area] [schedule]
#
# [area.Guitar]            # defaults for every playlist in this area
# daily = 2
#
# [[playlist]]
# url = "https://www.youtube.com/playlist?list=PL..."
# area = "Guitar"
# due = 2027-01-15
"""


@dataclass
class Raw:
    """playlists.toml as written. Playlist index i is Bookmark.line_no == i."""
    areas: dict = field(default_factory=dict)
    playlists: list = field(default_factory=list)


def load_raw(text: str | None) -> Raw:
    if not text:
        return Raw()
    data = fileformats.load(text)
    return Raw(
        areas={name: dict(body) for name, body in data.get("area", {}).items()},
        playlists=[dict(e) for e in data.get("playlist", [])],
    )


def dump(raw: Raw) -> str:
    sections = [(fileformats.header("area", name), _ordered(body, C.AREA_KEYS))
                for name, body in raw.areas.items()]
    sections += [(fileformats.header("playlist", array=True), _ordered(e, C.ENTRY_KEYS))
                 for e in raw.playlists]
    return fileformats.dumps({}, sections)


def _ordered(body: dict, order) -> dict:
    out = {k: body[k] for k in order if k in body}
    out.update((k, v) for k, v in body.items() if k not in out)
    return out


# ------------------------------------------------------------ validation

def _int(val, minimum: int) -> int:
    if isinstance(val, bool):
        raise ValueError(f"expected a whole number, got '{val}'")
    try:
        n = int(str(val).strip())
    except ValueError:
        raise ValueError(f"invalid whole number '{val}'") from None
    if n < minimum:
        raise ValueError(f"must be at least {minimum}, got {n}")
    return n


def _check(name: str, val) -> dict:
    """Validate one schedule value. Returns {key: typed value} or raises ValueError."""
    if name == "mode":
        v = str(val).strip().lower()
        if v not in C.MODE_VALUES:
            raise ValueError(f"invalid mode '{val}' (use ordered or shuffle)")
        return {"mode": v}
    if name == "daily":
        return {"daily": _int(str(val).strip().lower().removesuffix("/day"), 1)}
    if name == "target_minutes":
        sec = T.parse_dur(str(val), bare="m")
        if not sec or sec < 60:
            raise ValueError(f"invalid target '{val}' (use minutes like 30, or 30m / 1h)")
        return {"target_minutes": sec // 60}
    if name == "due":
        d = T.parse_date(val)
        if d is None:
            raise ValueError(f"invalid date '{val}' (use YYYY-MM-DD)")
        return {"due": d}
    if name == "days":
        items = val.split(",") if isinstance(val, str) else list(val)
        days: list[str] = []
        for item in items:
            weekday = T.norm_weekday(str(item))
            if weekday is None:
                raise ValueError(f"invalid weekday '{item}' (use mon..sun)")
            if weekday not in days:
                days.append(weekday)
        if not days:
            raise ValueError("no weekdays given")
        return {"days": days}
    if name == "on_complete":
        v = str(val).strip().lower()
        if v not in C.ON_COMPLETE_VALUES:
            raise ValueError(f"invalid on_complete '{val}' (use keep, archive or loop)")
        return {"on_complete": v}
    if name == "from":
        return {"from": _int(val, 1)}
    if name in ("reverse", "paused"):
        flag = T.parse_bool(val)
        if flag is None:
            raise ValueError(f"invalid on/off value '{val}' for {name}")
        return {name: flag}
    raise ValueError(f"unknown setting '{name}'")


def _schedule(body: dict, label: str, warns: list[str]) -> dict:
    out: dict = {}
    for name, val in body.items():
        if name not in C.ENTRY_KEYS or name in ("url", "title", "area"):
            continue
        try:
            out.update(_check(name, val))
        except ValueError as e:
            warns.append(f"playlists.toml {label}: {e}")
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "inbox"


def _describe(line: dict) -> str:
    return ";".join(f"{k}={v}" for k, v in sorted(line.items()))


# ------------------------------------------------------------ build

def build(raw: Raw, cfg) -> tuple[list[Bookmark], list[str]]:
    """Turn the file model into Bookmarks. Invalid entries are skipped with a warning."""
    warns: list[str] = []
    for name, body in raw.areas.items():
        for k in body:
            if k not in C.AREA_KEYS:
                warns.append(f"playlists.toml [area.{name}]: unknown setting '{k}'")

    bms: list[Bookmark] = []
    seen: dict[str, int] = {}
    for idx, entry in enumerate(raw.playlists):
        label = f"playlist #{idx + 1}"
        for k in entry:
            if k not in C.ENTRY_KEYS:
                warns.append(f"playlists.toml {label}: unknown setting '{k}'")
        url = str(entry.get("url", ""))
        try:
            link = urls.parse(url)
        except ValueError as e:
            warns.append(f"playlists.toml {label}: {e}")
            continue
        if link.id in seen:
            warns.append(f"playlists.toml {label}: duplicate of playlist #{seen[link.id]}, ignored")
            continue
        seen[link.id] = idx + 1

        area = str(entry.get("area", C.INBOX_AREA)).strip() or C.INBOX_AREA
        line = _schedule(entry, label, warns)
        area_body = raw.areas.get(area, {})
        area_opts = _schedule({k: v for k, v in area_body.items() if k in C.AREA_KEYS}, f"[area.{area}]", warns)
        merged = {"mode": "ordered", "on_complete": cfg.on_complete}
        merged.update(area_opts)
        merged.update(line)

        target_min = merged.get("target_minutes")
        bms.append(Bookmark(
            key=link.id,
            kind=link.kind,
            title=str(entry.get("title", "")).strip(),
            area=area,
            tag=_slug(area),
            line_no=idx,
            canon=urls.canonical(link),
            tokens_raw=_describe(line),
            mode=merged["mode"],
            daily=merged.get("daily"),
            target=target_min * 60 if target_min else None,
            due=merged.get("due"),
            days=list(merged.get("days", [])),
            from_n=merged.get("from"),
            reverse=bool(merged.get("reverse", False)),
            pause=bool(merged.get("paused", False)),
            on_complete=merged["on_complete"],
            has_explicit_schedule=bool(line or area_opts),
        ))
    return bms, warns


# ------------------------------------------------------------ CLI words

def parse_words(words: list[str]) -> tuple[dict, list[str]]:
    """Schedule words (from CLI args or a prompt) -> entry keys.

    Accepts key=value, 'key value' for due/days/from/daily/target/mode/on_complete,
    and shorthands: 2/day, 30m, 1h, shuffle, ordered, archive, reverse, pause, unpause.
    """
    out: dict = {}
    warns: list[str] = []
    i = 0
    while i < len(words):
        word = words[i].strip()
        i += 1
        low = word.lower()
        if "=" in low or ":" in low:
            sep = "=" if "=" in low else ":"
            k, _, v = low.partition(sep)
            name, val = _WORD_KEYS.get(k, k), v
        elif low in _WORD_KEYS and i < len(words):
            name, val = _WORD_KEYS[low], words[i]
            i += 1
        elif low in ("ordered", "shuffle"):
            name, val = "mode", low
        elif low in C.ON_COMPLETE_VALUES:
            name, val = "on_complete", low
        elif low == "reverse":
            name, val = "reverse", True
        elif low == "pause":
            name, val = "paused", True
        elif low == "unpause":
            name, val = "paused", False
        elif low.endswith("/day") and low[:-4].isdigit():
            name, val = "daily", low[:-4]
        elif low.isdigit():
            name, val = "daily", low
        elif T.parse_dur(low):
            name, val = "target_minutes", low
        else:
            warns.append(f"unknown word '{word}'")
            continue
        try:
            out.update(_check(name, val))
        except ValueError as e:
            warns.append(str(e))
    return out, warns
