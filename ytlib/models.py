"""Pure dataclasses shared across parser, library, scheduler, log, and UI."""
from __future__ import annotations
import datetime as dt
from dataclasses import dataclass, field, asdict
from typing import List, Optional


@dataclass
class Config:
    daily_videos: int = 6
    daily_budget: int = 90 * 60
    day_start: int = 4 * 60
    rest_day: str = ""
    refresh_hours: float = 24.0
    on_complete: str = "keep"
    auto_open: bool = False
    prompt: bool = True
    raw: dict = field(default_factory=dict)


@dataclass
class Bookmark:
    key: str
    kind: str                          # "playlist" | "video"
    title: str
    area: str
    tag: str
    line_no: int                       # 0-based line index in yt-bookmarks.md
    prefix: str                        # leading "- " / indentation
    canon: str
    orig_url: str
    tokens_raw: str                    # raw tokens without comment
    comment: str                       # trailing // or <!-- ... --> comment
    mode: str = "ordered"
    daily: Optional[int] = None        # explicit count cap (None if unset)
    target: Optional[int] = None       # explicit time target in seconds (None if unset)
    due: Optional[dt.date] = None
    days: List[str] = field(default_factory=list)
    from_n: Optional[int] = None
    reverse: bool = False
    pause: bool = False
    on_complete: str = "keep"
    has_explicit_schedule: bool = False

    def has_good_title(self) -> bool:
        return bool(self.title) and not self.title.startswith("http") and self.title != self.key


@dataclass
class Entry:
    id: str
    title: str
    dur: int


@dataclass
class Pick:
    vid: str
    title: str
    dur: int                           # seconds this pick covers
    total: int                         # full video duration in seconds
    key: str                           # bookmark key (playlist id or video id)
    plist: Optional[str]               # playlist id or None
    area: str
    tag: str
    start: int = 0
    end: Optional[int] = None          # None = plays to end
    part: int = 1
    parts: int = 1
    done: bool = False
    skipped: bool = False

    @property
    def is_chunk(self) -> bool:
        return self.start > 0 or self.end is not None

    @property
    def is_final(self) -> bool:
        return self.end is None

    @property
    def end_s(self) -> int:
        return self.total if self.end is None else self.end

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Pick":
        names = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in d.items() if k in names})


@dataclass
class Slot:
    bm: Bookmark
    index: int
    count_cap: Optional[int]           # None = unlimited count (time/due driven)
    time_target: Optional[int]         # None = count-only; seconds otherwise
    tier: int = 2                      # 0 = overdue/behind, 1 = due, 2 = normal
    due: Optional[dt.date] = None
    behind_need: Optional[int] = None  # seconds/day if behind global budget
    picks: List[Pick] = field(default_factory=list)
    total: int = 0                     # seconds already allocated today

    @property
    def effective_budget(self) -> int:
        from . import constants as C
        return self.time_target if self.time_target is not None else C.DEFAULT_CHUNK_SEC

    @property
    def min_t(self) -> int:
        from . import constants as C
        if self.time_target is None:
            return 0
        return int(self.time_target * C.MIN_RATIO)

    @property
    def max_t(self) -> int:
        from . import constants as C
        return int(self.effective_budget * C.MAX_RATIO)


@dataclass
class DayPlan:
    date: str = ""
    items: List[Pick] = field(default_factory=list)
    celebrations: List[dict] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d) -> "DayPlan":
        d = d or {}
        return cls(
            d.get("date", ""),
            [Pick.from_dict(x) for x in d.get("items", [])],
            list(d.get("celebrations", [])),
        )

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "items": [p.to_dict() for p in self.items],
            "celebrations": self.celebrations,
        }
