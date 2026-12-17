"""Cohesive 4-stage daily scheduler: filter -> slots -> 2-pass allocate -> order."""
from __future__ import annotations
import datetime as dt
import math
from typing import List
from . import constants as C
from . import timeutil as T
from .models import Bookmark, DayPlan, Entry, Pick, Slot


def taken_ids(ctx) -> set[str]:
    ids = {p.vid for p in ctx.today.items}
    ids |= ctx.state.skipped_ids(ctx.day_iso)
    ids |= ctx.planned_ids
    return ids


def day_allowed(bm: Bookmark, date: dt.date, cfg) -> bool:
    wd = T.weekday_abbr(date)
    if cfg.rest_day and wd == cfg.rest_day:
        return False
    if bm.days and wd not in bm.days:
        return False
    return True


def days_left(bm: Bookmark, due: dt.date, ctx) -> int:
    n, d = 0, ctx.day
    while d <= due:
        if day_allowed(bm, d, ctx.config):
            n += 1
        d += dt.timedelta(days=1)
    return max(1, n)


def filter_active(bms: List[Bookmark], ctx) -> List[Bookmark]:
    if ctx.config.rest_day and T.weekday_abbr(ctx.day) == ctx.config.rest_day:
        ctx.note(C.MSG["rest_day"])
        return []
    out = []
    for bm in bms:
        if bm.pause:
            continue
        until = ctx.state.snooze.get(bm.key)
        if until and ctx.day_iso <= until:
            continue
        if not day_allowed(bm, ctx.day, ctx.config):
            continue
        out.append(bm)
    return out


def explain_blockers(bm: Bookmark, ctx) -> List[str]:
    reasons = []
    if bm.pause:
        reasons.append("paused")
    until = ctx.state.snooze.get(bm.key)
    if until and ctx.day_iso <= until:
        reasons.append(f"snoozed until {until}")
    if not day_allowed(bm, ctx.day, ctx.config):
        if ctx.config.rest_day and T.weekday_abbr(ctx.day) == ctx.config.rest_day:
            reasons.append("rest day")
        else:
            reasons.append(f"days filter ({','.join(bm.days)})")
    return reasons


def make_pick(bm: Bookmark, e: Entry, start: int = 0, end: int | None = None, part: int = 1, parts: int = 1) -> Pick:
    dur = (end if end is not None else e.dur) - start
    return Pick(
        vid=e.id,
        title=e.title,
        dur=dur,
        total=e.dur,
        key=bm.key,
        plist=bm.key if bm.kind == "playlist" else None,
        area=bm.area,
        tag=bm.tag,
        start=start,
        end=end,
        part=part,
        parts=parts,
    )


def shape_entry(slot: Slot, e: Entry, ctx) -> Pick | None:
    """Turn an Entry into a whole Pick or a chunked Pick respecting slot budget and resume."""
    st = ctx.state
    resume = st.resume.get(e.id, 0)
    if resume >= e.dur:
        resume = 0
    remaining = e.dur - resume
    done_parts = st.chunks.get(e.id, 0)
    room = slot.max_t - slot.total

    if remaining <= room:
        if resume == 0:
            return make_pick(slot.bm, e)
        return make_pick(slot.bm, e, start=resume, end=None, part=done_parts + 1, parts=done_parts + 1)

    if slot.picks and slot.time_target is not None and slot.total >= slot.min_t:
        return None

    raw_size = (slot.time_target - slot.total) if slot.time_target is not None else C.DEFAULT_CHUNK_SEC
    size = max(C.CHUNK_MIN_SEC, (int(raw_size) // C.CHUNK_ROUND_SEC) * C.CHUNK_ROUND_SEC)
    tail = remaining - size
    if 0 < tail < C.CHUNK_MIN_SEC:
        size = remaining - C.CHUNK_MIN_SEC if remaining - C.CHUNK_MIN_SEC >= C.CHUNK_MIN_SEC else remaining

    if size >= remaining:
        end = None
    else:
        end = resume + size

    left = remaining - (e.dur - resume if end is None else end - resume)
    est = slot.effective_budget
    parts = done_parts + 1 + (math.ceil(left / est) if left > 0 else 0)
    return make_pick(slot.bm, e, start=resume, end=end, part=done_parts + 1, parts=parts)


def pick_one_for_slot(slot: Slot, ctx) -> Pick | None:
    """Pick and shape the next single item for a slot without mutating taken_ids yet."""
    bm = slot.bm
    taken = taken_ids(ctx)
    while True:
        cands = [e for e in ctx.lib.candidates(bm) if e.id not in taken]
        if not cands:
            return None

        if bm.mode == "shuffle":
            in_prog = [e for e in cands if ctx.state.resume.get(e.id, 0) > 0]
            if in_prog:
                cand = in_prog[0]
            else:
                cand = ctx.rng.choice(cands)
                if slot.picks and cand.dur + slot.total > slot.max_t:
                    for _ in range(C.SHUFFLE_REDRAWS):
                        alt = ctx.rng.choice(cands)
                        if alt.dur + slot.total <= slot.max_t:
                            cand = alt
                            break
        else:
            cand = cands[0]

        resolved = ctx.lib.resolve(cand)
        if resolved is None:
            taken.add(cand.id)
            continue

        pick = shape_entry(slot, resolved, ctx)
        if pick is None:
            return None
        return pick


def make_slot(bm: Bookmark, index: int, ctx, existing_picks: List[Pick] | None = None) -> Slot:
    existing = [p for p in (existing_picks or []) if p.key == bm.key and p.done]
    seed_total = sum(p.dur for p in existing)

    count_cap: int | None
    time_target: int | None
    tier = 2
    behind_need: int | None = None

    if bm.due is not None:
        if bm.due < ctx.day:
            ctx.warn(C.MSG["overdue"].format(title=ctx.lib.title(bm), due=bm.due.isoformat()))
            tier = 0
            count_cap = bm.daily
            time_target = bm.target
        else:
            dl = days_left(bm, bm.due, ctx)
            need = ctx.lib.remaining_sec(bm) / dl
            desired = max(bm.target or 0, int(math.ceil(need)))
            budget = ctx.config.daily_budget
            if budget > 0 and desired > budget:
                behind_need = int(math.ceil(need))
                time_target = budget
                tier = 0
                ctx.note(C.MSG["behind"].format(title=ctx.lib.title(bm), need=T.fmt_dur(need)))
            else:
                time_target = desired
                tier = 1
            count_cap = None
    elif bm.target is not None:
        time_target = bm.target
        count_cap = bm.daily
    elif bm.daily is not None:
        count_cap = bm.daily
        time_target = None
    else:
        count_cap = 1
        time_target = None

    slot = Slot(
        bm=bm,
        index=index,
        count_cap=count_cap,
        time_target=time_target,
        tier=tier,
        due=bm.due,
        behind_need=behind_need,
        total=seed_total,
    )
    slot._existing_count = len(existing)  # type: ignore[attr-defined]
    return slot


def build_slots(active: List[Bookmark], ctx, existing_picks: List[Pick] | None = None) -> List[Slot]:
    slots: List[Slot] = []
    taken = taken_ids(ctx)
    for idx, bm in enumerate(active):
        if ctx.state.finished.get(bm.key) and ctx.lib.candidates(bm):
            ctx.state.finished.pop(bm.key, None)
        if not [e for e in ctx.lib.candidates(bm) if e.id not in taken]:
            _explain_empty(ctx, bm)
            continue
        slots.append(make_slot(bm, idx, ctx, existing_picks))

    slots.sort(
        key=lambda s: (
            s.tier,
            s.due.toordinal() if s.due and s.due >= ctx.day else 0,
            ctx.state.last_served.get(s.bm.key, ""),
            ctx.state.last_served_area.get(s.bm.area, ""),
            s.index,
        )
    )
    return slots


def _explain_empty(ctx, bm: Bookmark):
    c = ctx.lib.cached(bm)
    if not c:
        return
    n = len(ctx.lib.entries(bm))
    if n == 0:
        ctx.note(C.MSG["empty_list"].format(title=ctx.lib.title(bm), hidden=c.get("skipped", 0)))
    elif not ctx.lib.candidates(bm):
        ctx.note(C.MSG["all_watched"].format(title=ctx.lib.title(bm), n=n))


def allocate(slots: List[Slot], ctx, existing_picks: List[Pick] | None = None) -> List[Pick]:
    done_existing = [p for p in (existing_picks or []) if p.done]
    used_videos = len(done_existing)
    used_budget = sum(p.dur for p in done_existing)
    max_videos = ctx.config.daily_videos
    max_budget = ctx.config.daily_budget
    max_budget_pass1 = int(max_budget * C.MAX_RATIO) if max_budget > 0 else 0

    def slot_satisfied(s: Slot) -> bool:
        ex = getattr(s, "_existing_count", 0)
        count_now = ex + len(s.picks)
        if s.count_cap is not None and count_now >= s.count_cap:
            return True
        if s.time_target is not None and (s.picks or ex > 0) and s.total >= s.min_t:
            return True
        if s.picks and s.picks[-1].is_chunk and s.bm.mode == "ordered":
            return True
        return False

    # Pass 1: Breadth — give each eligible slot 1 pick in priority order
    for s in slots:
        if max_videos > 0 and used_videos >= max_videos:
            break
        if max_budget > 0 and used_budget >= max_budget and used_videos > 0:
            break
        if slot_satisfied(s):
            continue
        p = pick_one_for_slot(s, ctx)
        if p is None:
            continue
        if max_budget_pass1 > 0 and used_videos > 0 and used_budget + p.dur > max_budget_pass1:
            continue
        s.picks.append(p)
        s.total += p.dur
        used_videos += 1
        used_budget += p.dur
        ctx.planned_ids.add(p.vid)

    # Pass 2: Depth — fulfill multi-video / time / due targets
    for s in slots:
        while True:
            if max_videos > 0 and used_videos >= max_videos:
                break
            if max_budget > 0 and used_budget >= max_budget:
                break
            if slot_satisfied(s):
                break
            p = pick_one_for_slot(s, ctx)
            if p is None:
                break
            if max_budget_pass1 > 0 and used_budget + p.dur > max_budget_pass1:
                break
            s.picks.append(p)
            s.total += p.dur
            used_videos += 1
            used_budget += p.dur
            ctx.planned_ids.add(p.vid)

    return order_picks([p for s in slots for p in s.picks])


def order_picks(picks: List[Pick]) -> List[Pick]:
    """Group by playlist priority, moving the group with shortest lead video first (warm-up)."""
    groups: dict[str, List[Pick]] = {}
    order: List[str] = []
    for p in picks:
        if p.key not in groups:
            groups[p.key] = []
            order.append(p.key)
        groups[p.key].append(p)
    if len(order) >= 2:
        first = min(order, key=lambda k: groups[k][0].dur)
        order.remove(first)
        order.insert(0, first)
    return [p for k in order for p in groups[k]]


def generate(ctx, existing_picks: List[Pick] | None = None) -> List[Pick]:
    ctx.planned_ids = set()
    active = filter_active(ctx.bookmarks, ctx)
    if not active:
        return []
    ctx.lib.ensure(active)
    slots = build_slots(active, ctx, existing_picks)
    if not slots:
        return []
    picks = allocate(slots, ctx, existing_picks)
    ctx.planned_ids = set()
    return picks


def ensure_today(ctx):
    if ctx.today.date == ctx.day_iso and ctx.today.items:
        return
    ctx.today = DayPlan(date=ctx.day_iso)
    ctx.new_day = True
    picks = generate(ctx)
    ctx.today.items = picks
    for p in picks:
        ctx.state.last_picked[p.key] = ctx.day_iso
        ctx.state.last_served[p.key] = ctx.day_iso
        ctx.state.last_served_area[p.area] = ctx.day_iso
    ctx.log_dirty = True
