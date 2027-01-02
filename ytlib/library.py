"""Playlist cache, stale refresh, offline fallback, and candidate resolution."""
from __future__ import annotations
import datetime as dt
import time
from typing import List
from . import constants as C
from .models import Bookmark, Entry


class Library:
    def __init__(self, ctx):
        self.ctx = ctx

    @property
    def cache(self) -> dict:
        return self.ctx.state.cache

    def cached(self, bm: Bookmark) -> dict | None:
        return self.cache.get(bm.key)

    def title(self, bm: Bookmark) -> str:
        if bm.has_good_title():
            return bm.title
        c = self.cached(bm)
        return (c or {}).get("title") or bm.key

    def fresh(self, bm: Bookmark) -> bool:
        c = self.cached(bm)
        if not c or not c.get("entries"):
            return False
        try:
            age = self.ctx.now - dt.datetime.fromisoformat(c["fetched"])
        except (KeyError, ValueError):
            return False
        return age.total_seconds() < self.ctx.config.refresh_hours * 3600

    def ensure(self, bms: List[Bookmark], force: bool = False, missing_only: bool = False):
        errors, fetched, seen = 0, False, set()
        for bm in bms:
            if bm.key in seen:
                continue
            seen.add(bm.key)
            if missing_only and self.cached(bm):
                continue
            if not force and self.fresh(bm):
                continue
            if errors >= C.FETCH_MAX_ERRORS:
                self.ctx.note(C.MSG["fetch_stop"].format(n=errors))
                break
            if fetched and getattr(self.ctx.source, "pause", 0):
                time.sleep(self.ctx.source.pause)
            try:
                data = (
                    self.ctx.source.playlist(bm.key)
                    if bm.kind == "playlist"
                    else self.ctx.source.video(bm.key)
                )
                self.cache[bm.key] = {
                    "fetched": self.ctx.now.isoformat(timespec="seconds"),
                    "title": data.get("title", ""),
                    "entries": [
                        {"id": e["id"], "t": e.get("title", ""), "d": int(e["dur"])}
                        for e in data["entries"]
                    ],
                    "skipped": int(data.get("skipped", 0)),
                }
                errors = 0
            except Exception as e:
                errors += 1
                t = self.title(bm)
                self.ctx.note(C.MSG["fetch_err"].format(title=t, err=str(e)[:140]))
                self.ctx.note(
                    C.MSG["offline"].format(title=t)
                    if self.cached(bm)
                    else C.MSG["no_cache"].format(title=t)
                )
            fetched = True

    def entries(self, bm: Bookmark) -> List[Entry]:
        c = self.cached(bm)
        if not c:
            return []
        out = [Entry(e["id"], e["t"], e["d"]) for e in c["entries"] if e["d"] != C.HIDDEN_DUR]
        if bm.reverse:
            out.reverse()
        return out

    def first_candidate(self, bm: Bookmark, taken: set[str]) -> Entry | None:
        """First unwatched entry in display order, without building the whole list.

        Equivalent to the first element of candidates() excluding taken ids:
        hidden entries are dropped, then `from` is applied, then watched/taken.
        """
        c = self.cached(bm)
        if not c:
            return None
        watched = self.ctx.state.watched
        skip = self.from_n(bm) - 1
        raw = c["entries"]
        seq = reversed(raw) if bm.reverse else raw
        for e in seq:
            if e["d"] == C.HIDDEN_DUR:
                continue
            if skip > 0:
                skip -= 1
                continue
            if e["id"] in watched or e["id"] in taken:
                continue
            return Entry(e["id"], e["t"], e["d"])
        return None

    def from_n(self, bm: Bookmark) -> int:
        return max(1, bm.from_n) if bm.from_n else 1

    def candidates(self, bm: Bookmark) -> List[Entry]:
        w = self.ctx.state.watched
        return [e for e in self.entries(bm)[self.from_n(bm) - 1 :] if e.id not in w]

    def progress(self, bm: Bookmark) -> tuple[int, int]:
        ents = self.entries(bm)
        start = self.from_n(bm)
        watched_ids = self.ctx.state.watched
        watched = min(start - 1, len(ents)) + sum(1 for e in ents[start - 1 :] if e.id in watched_ids)
        return watched, len(ents)

    def remaining_sec(self, bm: Bookmark, cands: List[Entry] | None = None) -> int:
        if cands is None:
            cands = self.candidates(bm)
        res = self.ctx.state.resume
        known = [e.dur for e in cands if e.dur > 0]
        est_dur = int(sum(known) / len(known)) if known else C.DEFAULT_CHUNK_SEC
        return sum(max(0, (e.dur if e.dur > 0 else est_dur) - res.get(e.id, 0)) for e in cands)

    def resolve(self, e: Entry) -> Entry | None:
        if e.dur > 0:
            return e
        try:
            data = self.ctx.source.video(e.id)
            dur = int(data["entries"][0]["dur"])
        except Exception as err:
            self.ctx.debug(f"resolve {e.id}: {err}")
            dur = C.HIDDEN_DUR
        for c in self.cache.values():
            for x in c["entries"]:
                if x["id"] == e.id:
                    x["d"] = dur
        return Entry(e.id, e.title, dur) if dur > 0 else None
