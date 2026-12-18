"""JSON state persistence with backup recovery and migration."""
from __future__ import annotations
import datetime as dt
import json
from . import constants as C
from . import fsutil

SCHEMA = 2
DICT_KEYS = (
    "watched",
    "resume",
    "chunks",
    "cache",
    "snooze",
    "last_served",
    "last_served_area",
    "last_picked",
    "started",
    "finished",
    "applied",
    "known_bookmarks",
)


class State:
    """Versioned JSON state. Unknown keys are preserved across versions."""

    def __init__(self, data: dict | None = None):
        self.data = data if isinstance(data, dict) else {}
        for k in DICT_KEYS:
            self.data.setdefault(k, {})
        self.data.setdefault("history", [])
        self.data.setdefault("skipped", {"date": "", "ids": []})
        self.data.setdefault("today", {})
        self._migrate()

    def _migrate(self):
        self.data["schema"] = max(int(self.data.get("schema", 0)), SCHEMA)

    watched = property(lambda s: s.data["watched"])
    resume = property(lambda s: s.data["resume"])
    chunks = property(lambda s: s.data["chunks"])
    cache = property(lambda s: s.data["cache"])
    snooze = property(lambda s: s.data["snooze"])
    last_served = property(lambda s: s.data["last_served"])
    last_served_area = property(lambda s: s.data["last_served_area"])
    last_picked = property(lambda s: s.data["last_picked"])
    started = property(lambda s: s.data["started"])
    finished = property(lambda s: s.data["finished"])
    applied = property(lambda s: s.data["applied"])
    known_bookmarks = property(lambda s: s.data["known_bookmarks"])
    history = property(lambda s: s.data["history"])

    def skipped_ids(self, day_iso: str) -> set[str]:
        sk = self.data["skipped"]
        return set(sk["ids"]) if sk.get("date") == day_iso else set()

    def add_skipped(self, day_iso: str, vid: str):
        sk = self.data["skipped"]
        if sk.get("date") != day_iso:
            sk["date"], sk["ids"] = day_iso, []
        if vid not in sk["ids"]:
            sk["ids"].append(vid)

    def remove_skipped(self, day_iso: str, vid: str):
        sk = self.data["skipped"]
        if sk.get("date") == day_iso and vid in sk["ids"]:
            sk["ids"].remove(vid)

    def push_history(self, rec: dict):
        self.history.append(rec)
        del self.history[:-C.HISTORY_MAX]

    @classmethod
    def load(cls, paths: fsutil.Paths, warn) -> "State":
        for p, restored in ((paths.state, False), (paths.state_bak, True)):
            text = fsutil.read_text(p)
            if text is None:
                continue
            try:
                st = cls(json.loads(text))
                if restored:
                    warn(C.MSG["state_restored"])
                return st
            except (ValueError, TypeError):
                continue
        if fsutil.read_text(paths.state) is not None:
            warn(C.MSG["state_corrupt"].format(bak=paths.state_bak.name))
        return cls()

    def save(self, paths: fsutil.Paths, dry: bool = False):
        if dry:
            return
        cutoff = (dt.date.today() - dt.timedelta(days=C.APPLIED_KEEP_DAYS)).isoformat()
        for k in [k for k, v in self.applied.items() if v < cutoff]:
            del self.applied[k]
        text = json.dumps(self.data, indent=1, ensure_ascii=False, sort_keys=True)
        fsutil.atomic_write(paths.state, text, backup=paths.state_bak)
