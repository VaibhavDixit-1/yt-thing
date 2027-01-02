"""Cohesive 4-stage daily scheduler: filter -> slots -> priority allocate -> within-tier order."""
from __future__ import annotations
import datetime as dt
import math
import random
from typing import List
from . import constants as C
from . import timeutil as T
from .models import Bookmark, DayPlan, Entry, Pick, Slot


def slot_rng(ctx, key: str) -> random.Random:
    """Deterministic per-(date, playlist) RNG so regen and multi-device runs match."""
    seed = getattr(ctx, "seed", None)
    token = f"{seed}:{ctx.day_iso}:{key}" if seed is not None else f"{ctx.day_iso}:{key}"
    return random.Random(token)


def taken_ids(ctx) -> set[str]:
    ids = {p.vid for p in ctx.today.items}
    ids |= ctx.state.skipped_ids(ctx.day_iso)
    ids |= ctx.planned_ids
    return ids


def day_allowed(bm: Bookmark, date: dt.date, cfg) -> bool:
    weekday = T.weekday_abbr(date)
    if cfg.rest_day and weekday == cfg.rest_day:
        return False
    if bm.days and weekday not in bm.days:
        return False
    return True


def days_left(bm: Bookmark, due: dt.date, ctx) -> int:
    until = ctx.state.snooze.get(bm.key)
    count, day = 0, ctx.day
    while day <= due:
        if day_allowed(bm, day, ctx.config) and not (until and day.isoformat() <= until):
            count += 1
        day += dt.timedelta(days=1)
    return max(1, count)


def due_pace(bm: Bookmark, ctx, cands: List[Entry] | None = None) -> tuple[int, int, float, float]:
    """Return (days_left, pace_days, need_sec_per_day, need_vids_per_day) for a due bookmark."""
    if cands is None:
        cands = ctx.lib.candidates(bm)
    left = days_left(bm, bm.due, ctx)
    pace_days = max(1, left - 1)
    rem_sec = ctx.lib.remaining_sec(bm, cands)
    rem_vids = len(cands)
    return left, pace_days, rem_sec / pace_days, rem_vids / pace_days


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


def make_pick(
    bm: Bookmark,
    e: Entry,
    start: int = 0,
    end: int | None = None,
    part: int = 1,
    parts: int = 1,
    reason: str = "",
) -> Pick:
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
        reason=reason,
    )


def shape_entry(slot: Slot, e: Entry, ctx) -> Pick | None:
    """Turn an Entry into a whole Pick or chunked Pick.

    Caps are strict; the only overshoot allowed is the first pick of an empty slot
    (including absorbing a <= 10m tail so a 40m video doesn't leave a 10m crumb).
    """
    st = ctx.state
    resume = st.resume.get(e.id, 0)
    if resume >= e.dur:
        resume = 0
    remaining = e.dur - resume
    done_parts = st.chunks.get(e.id, 0)
    budget = slot.effective_budget

    if not slot.picks:
        size = max(C.CHUNK_MIN_SEC, (int(budget) // C.CHUNK_ROUND_SEC) * C.CHUNK_ROUND_SEC)
        if remaining <= size + C.CHUNK_MIN_SEC:
            if resume == 0:
                return make_pick(slot.bm, e, reason=slot.reason)
            return make_pick(
                slot.bm, e, start=resume, end=None,
                part=done_parts + 1, parts=done_parts + 1, reason=slot.reason,
            )
        end = resume + size
    else:
        room = budget - slot.total
        if room <= 0:
            return None
        if remaining <= room:
            if resume == 0:
                return make_pick(slot.bm, e, reason=slot.reason)
            return make_pick(
                slot.bm, e, start=resume, end=None,
                part=done_parts + 1, parts=done_parts + 1, reason=slot.reason,
            )
        if room < C.CHUNK_MIN_SEC:
            return None
        size = (int(room) // C.CHUNK_ROUND_SEC) * C.CHUNK_ROUND_SEC
        tail = remaining - size
        if 0 < tail < C.CHUNK_MIN_SEC and remaining - C.CHUNK_MIN_SEC >= C.CHUNK_MIN_SEC:
            size = remaining - C.CHUNK_MIN_SEC
        end = None if size >= remaining else resume + size

    left = remaining - (e.dur - resume if end is None else end - resume)
    parts = done_parts + 1 + (math.ceil(left / budget) if left > 0 else 0)
    return make_pick(slot.bm, e, start=resume, end=end, part=done_parts + 1, parts=parts, reason=slot.reason)


def pick_one_for_slot(slot: Slot, ctx) -> Pick | None:
    """Pick and shape the next single item for a slot without mutating taken_ids yet."""
    bm = slot.bm
    taken = taken_ids(ctx)
    rng = slot_rng(ctx, bm.key)
    while True:
        if bm.mode == "shuffle":
            cands = [e for e in ctx.lib.candidates(bm) if e.id not in taken]
            if not cands:
                return None
            in_prog = [e for e in cands if ctx.state.resume.get(e.id, 0) > 0]
            if in_prog:
                cand = in_prog[0]
            else:
                cand = rng.choice(cands)
                if slot.picks and slot.time_target is not None:
                    room = slot.time_target - slot.total
                    if cand.dur > room:
                        for _ in range(C.SHUFFLE_REDRAWS):
                            alt = rng.choice(cands)
                            if alt.dur <= room:
                                cand = alt
                                break
        else:
            cand = ctx.lib.first_candidate(bm, taken)
            if cand is None:
                return None

        resolved = ctx.lib.resolve(cand)
        if resolved is None:
            taken.add(cand.id)
            continue

        pick = shape_entry(slot, resolved, ctx)
        if pick is None:
            return None
        return pick


def make_slot(
    bm: Bookmark,
    index: int,
    ctx,
    existing_picks: List[Pick] | None = None,
    cands: List[Entry] | None = None,
) -> Slot:
    existing = [p for p in (existing_picks or []) if p.key == bm.key and p.done]
    seed_total = sum(p.dur for p in existing)

    count_cap: int | None
    time_target: int | None
    tier = 2
    behind_need: int | None = None
    reason = ""
    pace = None

    if bm.due is not None:
        if bm.due < ctx.day:
            ctx.warn(C.MSG["overdue"].format(title=ctx.lib.title(bm), due=bm.due.isoformat()))
            tier = 0
            count_cap = bm.daily
            time_target = bm.target
            reason = f"overdue (due {bm.due.isoformat()})"
        else:
            pace = due_pace(bm, ctx, cands)
            days_left, _, need_sec, _ = pace
            desired = max(bm.target or 0, int(math.ceil(need_sec)))
            time_target = desired
            tier = 1
            count_cap = None
            reason = f"due in {days_left}d, needs {T.fmt_dur(need_sec)}/day"
            # remaining_sec already excludes today's done picks, so don't double-count seed_total
            seed_total = 0
            existing = []
    elif bm.target is not None:
        time_target = bm.target
        count_cap = bm.daily
    elif bm.daily is not None:
        count_cap = bm.daily
        time_target = None
    else:
        count_cap = 1
        time_target = None

    if not reason:
        if not ctx.state.last_served.get(bm.key):
            reason = "rotation: new playlist"
        else:
            reason = "rotation: least recently served"

    slot = Slot(
        bm=bm,
        index=index,
        count_cap=count_cap,
        time_target=time_target,
        tier=tier,
        due=bm.due,
        behind_need=behind_need,
        reason=reason,
        total=seed_total,
    )
    slot._existing_count = len(existing)  # type: ignore[attr-defined]
    slot._pace = pace  # type: ignore[attr-defined]
    return slot


def build_slots(active: List[Bookmark], ctx, existing_picks: List[Pick] | None = None) -> List[Slot]:
    slots: List[Slot] = []
    taken = taken_ids(ctx)
    for idx, bm in enumerate(active):
        cands = ctx.lib.candidates(bm)
        if ctx.state.finished.get(bm.key) and cands:
            ctx.state.finished.pop(bm.key, None)
        if not any(e.id not in taken for e in cands):
            _explain_empty(ctx, bm)
            continue
        slots.append(make_slot(bm, idx, ctx, existing_picks, cands=cands))

    # Collective & individual feasibility check for on-time due playlists
    on_time_due = [s for s in slots if s.due is not None and s.due >= ctx.day]
    if on_time_due:
        budget = ctx.config.daily_budget
        max_vids = ctx.config.daily_videos
        paces = {}
        for s in on_time_due:
            pace = getattr(s, "_pace", None)
            paces[s.bm.key] = pace if pace is not None else due_pace(s.bm, ctx)
        total_sec = sum(paces[s.bm.key][2] for s in on_time_due)
        total_vids = sum(paces[s.bm.key][3] for s in on_time_due)
        sum_over_budget = budget > 0 and total_sec > budget
        sum_over_vids = max_vids > 0 and total_vids > max_vids

        for s in on_time_due:
            days_left, _, need_sec, need_vids = paces[s.bm.key]
            ind_over = (budget > 0 and need_sec > budget) or (max_vids > 0 and need_vids > max_vids)
            if ind_over or sum_over_budget or sum_over_vids:
                s.tier = 0
                s.behind_need = int(math.ceil(need_sec))
                s.reason = f"due in {days_left}d (behind), needs {T.fmt_dur(need_sec)}/day"
                if budget > 0 and (s.time_target or 0) > budget:
                    s.time_target = budget
                if ind_over:
                    ctx.note(C.MSG["behind"].format(title=ctx.lib.title(s.bm), need=T.fmt_dur(need_sec)))

        if (sum_over_budget or sum_over_vids) and len(on_time_due) > 1:
            parts = []
            if sum_over_budget:
                parts.append(f"{T.fmt_dur(total_sec)}/day vs {T.fmt_dur(budget)} budget")
            if sum_over_vids:
                parts.append(f"{total_vids:.1f} videos/day vs {max_vids} cap")
            ctx.note("behind: combined due playlists need " + ", ".join(parts))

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


def allocate(slots: List[Slot], ctx, existing_picks: List[Pick] | None = None) -> tuple[List[Pick], List[dict]]:
    done_existing = [p for p in (existing_picks or []) if p.done]
    used_videos = len(done_existing)
    used_budget = sum(p.dur for p in done_existing)
    max_videos = ctx.config.daily_videos
    max_budget = ctx.config.daily_budget
    hb_reason: dict[str, str] = {}

    def slot_satisfied(s: Slot) -> bool:
        ex = getattr(s, "_existing_count", 0)
        count_now = ex + len(s.picks)
        if s.count_cap is not None and count_now >= s.count_cap:
            return True
        if s.time_target is not None and (s.picks or ex > 0) and s.total >= s.time_target:
            return True
        if s.picks and s.picks[-1].is_chunk and s.bm.mode == "ordered":
            return True
        return False

    def cap_blocker(dur: int | None = None) -> str | None:
        if max_videos > 0 and used_videos >= max_videos:
            return "capped by daily_videos"
        if max_budget > 0 and used_videos > 0:
            if dur is None and used_budget >= max_budget:
                return "capped by daily_budget"
            if dur is not None and used_budget + dur > max_budget:
                return "capped by daily_budget"
        return None

    def try_add(s: Slot) -> bool:
        nonlocal used_videos, used_budget
        pre = cap_blocker()
        if pre:
            hb_reason.setdefault(s.bm.key, pre)
            return False
        p = pick_one_for_slot(s, ctx)
        if p is None:
            return False
        post = cap_blocker(p.dur)
        if post:
            hb_reason.setdefault(s.bm.key, post)
            return False
        s.picks.append(p)
        s.total += p.dur
        used_videos += 1
        used_budget += p.dur
        ctx.planned_ids.add(p.vid)
        return True

    # Phase A: Tier 0 & Tier 1 (due) slots allocate fully first
    for s in slots:
        if s.tier not in (0, 1):
            continue
        while not slot_satisfied(s):
            if not try_add(s):
                break

    # Phase B: Tier 2 breadth — 1 pick per slot in rotation order
    for s in slots:
        if s.tier != 2 or slot_satisfied(s):
            continue
        try_add(s)

    # Phase C: Tier 2 depth — fulfill remaining daily / target from what remains
    for s in slots:
        if s.tier != 2:
            continue
        while not slot_satisfied(s):
            if not try_add(s):
                break

    held_back = [
        {
            "key": s.bm.key,
            "title": ctx.lib.title(s.bm),
            "area": s.bm.area,
            "reason": hb_reason[s.bm.key],
        }
        for s in slots
        if not s.picks and s.bm.key in hb_reason
    ]
    tier_by_key = {s.bm.key: s.tier for s in slots}
    return order_picks([p for s in slots for p in s.picks], tier_by_key), held_back


def order_picks(picks: List[Pick], tier_by_key: dict[str, int] | None = None) -> List[Pick]:
    """Group by playlist priority, moving the shortest-lead group first within each tier."""
    groups: dict[str, List[Pick]] = {}
    order: List[str] = []
    for p in picks:
        if p.key not in groups:
            groups[p.key] = []
            order.append(p.key)
        groups[p.key].append(p)

    if not tier_by_key:
        if len(order) >= 2:
            first = min(order, key=lambda k: groups[k][0].dur)
            order.remove(first)
            order.insert(0, first)
        return [p for k in order for p in groups[k]]

    reordered: List[str] = []
    for tier in (0, 1, 2):
        t_keys = [k for k in order if tier_by_key.get(k, 2) == tier]
        if len(t_keys) >= 2:
            first = min(t_keys, key=lambda k: groups[k][0].dur)
            t_keys.remove(first)
            t_keys.insert(0, first)
        reordered.extend(t_keys)
    return [p for k in reordered for p in groups[k]]


def generate(ctx, existing_picks: List[Pick] | None = None) -> List[Pick]:
    ctx.planned_ids = set()
    active = filter_active(ctx.bookmarks, ctx)
    if not active:
        ctx.today.held_back = []
        return []
    ctx.lib.ensure(active)
    slots = build_slots(active, ctx, existing_picks)
    if not slots:
        ctx.today.held_back = []
        return []
    picks, held_back = allocate(slots, ctx, existing_picks)
    ctx.today.held_back = held_back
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
