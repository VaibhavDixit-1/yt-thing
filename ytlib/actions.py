"""Shared state-changing actions for commands and watchlog tick sync."""
from __future__ import annotations
from . import constants as C
from . import log
from . import scheduler
from . import timeutil as T


def _akey(vid: str, start: int) -> str:
    return f"{vid}@{start}"


def snapshot(ctx, pick) -> dict:
    st = ctx.state
    return {
        "vid": pick.vid,
        "key": pick.key,
        "watched": st.watched.get(pick.vid),
        "resume": st.resume.get(pick.vid),
        "chunks": st.chunks.get(pick.vid),
        "started": st.started.get(pick.key),
        "finished": st.finished.get(pick.key),
        "applied": st.applied.get(_akey(pick.vid, pick.start)),
        "cel_len": len(ctx.today.celebrations),
        "start": pick.start,
    }


def _put(section: dict, key: str, val):
    if val is None:
        section.pop(key, None)
    else:
        section[key] = val


def restore(ctx, snap: dict):
    st = ctx.state
    _put(st.watched, snap["vid"], snap["watched"])
    _put(st.resume, snap["vid"], snap["resume"])
    _put(st.chunks, snap["vid"], snap["chunks"])
    _put(st.started, snap["key"], snap["started"])
    _put(st.finished, snap["key"], snap["finished"])
    _put(st.applied, _akey(snap["vid"], snap["start"]), snap["applied"])
    del ctx.today.celebrations[snap["cel_len"] :]


def check_complete(ctx, bm):
    if bm is None or bm.kind != "playlist" or ctx.state.finished.get(bm.key):
        return
    if ctx.lib.candidates(bm):
        return
    entries = ctx.lib.entries(bm)
    if not entries:
        return
    ctx.state.finished[bm.key] = ctx.day_iso
    started = T.parse_date(ctx.state.started.get(bm.key, ctx.day_iso)) or ctx.day
    total_dur = sum(e.dur for e in entries)
    days = max(1, (ctx.day - started).days + 1)
    title = ctx.lib.title(bm)
    ctx.say(
        C.MSG["finished"].format(
            title=title,
            bar=ctx.ui.bar(1.0),
            n=len(entries),
            dur=T.fmt_dur(total_dur),
            days=days,
        )
    )
    ctx.today.celebrations.append({"title": title, "n": len(entries), "dur": total_dur})
    if bm.on_complete == "archive":
        ctx.archive_keys.add(bm.key)
    elif bm.on_complete == "loop":
        reset_bookmark(ctx, bm)


def apply_done(ctx, pick) -> dict:
    st = ctx.state
    snap = snapshot(ctx, pick)
    if pick.is_final:
        st.watched[pick.vid] = ctx.day_iso
        st.resume.pop(pick.vid, None)
        st.chunks.pop(pick.vid, None)
    else:
        st.resume[pick.vid] = pick.end
        st.chunks[pick.vid] = st.chunks.get(pick.vid, 0) + 1
    st.started.setdefault(pick.key, ctx.day_iso)
    st.applied[_akey(pick.vid, pick.start)] = ctx.day_iso
    pick.done = True
    ctx.log_dirty = True
    if pick.is_final:
        check_complete(ctx, ctx.bm_by_key.get(pick.key))
    return snap


def add_picks(ctx, picks):
    for p in picks:
        ctx.today.items.append(p)
        ctx.state.last_picked[p.key] = ctx.day_iso
        ctx.state.last_served[p.key] = ctx.day_iso
        ctx.state.last_served_area[p.area] = ctx.day_iso
    ctx.log_dirty = True


def refill_from_held_area(ctx, skipped_pick) -> list:
    """Promote 1 pick only from a same-area playlist that got nothing today and fits budget."""
    live = [p for p in ctx.today.items if not p.skipped]
    used_videos = len(live)
    used_budget = sum(p.dur for p in live)
    if ctx.config.daily_videos > 0 and used_videos >= ctx.config.daily_videos:
        return []
    already_today = {p.key for p in live}
    active = [
        b for b in scheduler.filter_active(ctx.bookmarks, ctx)
        if b.area == skipped_pick.area and b.key != skipped_pick.key and b.key not in already_today
    ]
    if not active:
        return []
    ctx.lib.ensure(active)
    slots = scheduler.build_slots(active, ctx)
    for s in slots:
        p = scheduler.pick_one_for_slot(s, ctx)
        if p is None:
            continue
        if ctx.config.daily_budget > 0 and used_videos > 0 and used_budget + p.dur > ctx.config.daily_budget:
            continue
        p.reason = "promoted after skip"
        ctx.today.held_back = [h for h in ctx.today.held_back if h.get("key") != p.key]
        add_picks(ctx, [p])
        return [p]
    return []


def undo(ctx) -> str | None:
    st = ctx.state
    if not st.history:
        return None
    rec = st.history.pop()
    op = rec["op"]
    items = ctx.today.items
    if op == "done":
        restore(ctx, rec["snap"])
        if rec["idx"] < len(items):
            items[rec["idx"]].done = False
    elif op == "skip":
        added = rec.get("added", 0)
        if added > 0:
            del items[-added:]
        if rec["idx"] < len(items):
            items[rec["idx"]].skipped = False
            st.remove_skipped(ctx.day_iso, items[rec["idx"]].vid)
    elif op in ("more", "easy"):
        n = rec.get("n", 0)
        if n > 0:
            del items[-n:]
    ctx.log_dirty = True
    return op


def reset_bookmark(ctx, bm):
    st = ctx.state
    for e in ctx.lib.entries(bm):
        st.watched.pop(e.id, None)
        st.resume.pop(e.id, None)
        st.chunks.pop(e.id, None)
    st.started.pop(bm.key, None)
    st.finished.pop(bm.key, None)


def sync_ticks(ctx):
    st = ctx.state
    for t in log.read_ticks(ctx):
        key = _akey(t.vid, t.start)
        if not t.checked or key in st.applied:
            continue
        pick = next(
            (p for p in ctx.today.items if p.vid == t.vid and p.start == t.start and not p.skipped),
            None,
        )
        if pick and not pick.done:
            apply_done(ctx, pick)
        elif pick is None:
            if t.end is None:
                st.watched.setdefault(t.vid, ctx.day_iso)
            else:
                st.resume[t.vid] = max(st.resume.get(t.vid, 0), t.end)
        st.applied[key] = ctx.day_iso
        ctx.log_dirty = True
