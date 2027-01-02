"""CLI commands, interactive QOL workflows, and grouped help."""
from __future__ import annotations

import datetime as dt
import math
import os
import shlex
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

from . import actions
from . import config
from . import constants as C
from . import fsutil
from . import playlists
from . import scheduler
from . import timeutil as T
from . import urls

COMMANDS: dict[str, tuple] = {}
ALIASES = {"d": "done", "s": "skip", "+": "more", "edit": "set", "remove": "rm", "?": "help"}


def command(name: str, group: str, usage: str, summary: str):
    def deco(fn):
        COMMANDS[name] = (fn, group, usage, summary)
        return fn
    return deco


# ------------------------------------------------------------------ Helpers

def show_list(ctx):
    for line in ctx.ui.list_lines(ctx):
        ctx.say(line)


def open_url(url: str) -> bool:
    for cmd in (
        ["termux-open-url", url],
        ["am", "start", "-a", "android.intent.action.VIEW", "-d", url],
        ["xdg-open", url],
    ):
        if shutil.which(cmd[0]):
            try:
                subprocess.run(
                    cmd,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                )
                return True
            except (OSError, subprocess.SubprocessError):
                continue
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def best_link(ctx) -> str | None:
    play_all = urls.play_all(ctx.today.items)
    if play_all:
        return play_all[0]
    for p in ctx.today.items:
        if p.is_chunk and not p.done and not p.skipped:
            return urls.video_url(p, p.start)
    return None


def match_bookmarks(ctx, query: str):
    q = query.strip().lower()
    exact_area = [b for b in ctx.bookmarks if b.area.lower() == q]
    if exact_area:
        return exact_area
    return [
        b for b in ctx.bookmarks
        if q == b.key.lower() or q in ctx.lib.title(b).lower() or q in b.area.lower()
    ]


def choose_bookmark(ctx, bms):
    if not bms:
        return None
    if len(bms) == 1:
        return bms[0]
    if not ctx.can_prompt():
        ctx.say(C.MSG["need_tty"])
        return None
    ctx.say(C.MSG["choose"])
    for i, b in enumerate(bms, 1):
        ctx.say(f"  {i} {ctx.lib.title(b)} {C.SYM_DOT} {b.area}")
    try:
        n = int(ctx.ask("> ").strip())
        if 1 <= n <= len(bms):
            return bms[n - 1]
    except (ValueError, EOFError, KeyboardInterrupt):
        pass
    return None


def resolve_one(ctx, query: str):
    hits = match_bookmarks(ctx, query)
    if not hits:
        ctx.say(C.MSG["no_match"].format(q=query))
        return None
    return choose_bookmark(ctx, hits)


def _ask_schedule(ctx, prompt_text: str) -> dict | None:
    """Prompt for schedule words. None = keep current; {} = clear to defaults."""
    while True:
        ans = ctx.ask(prompt_text).strip()
        if not ans or ans.lower() in ("skip", "keep", "default"):
            return None
        if ans.lower() == "clear":
            return {}
        try:
            changes, warns = playlists.parse_words(shlex.split(ans))
        except ValueError as e:
            changes, warns = {}, [str(e)]
        if not warns:
            return changes
        for w in warns:
            ctx.say(ctx.ui.yellow("! " + w))
        ctx.say("  examples: 2/day | 30m | due 2027-01-15 | shuffle 2/day | days mon,wed")


def _save_entry(ctx, bm, changes: dict | None = None, drop: tuple = ()):
    """Edit one playlist entry in playlists.toml, keeping every other entry as it is."""
    raw = ctx.raw
    entry = dict(raw.playlists[bm.line_no])
    for k in drop:
        entry.pop(k, None)
    entry.update(changes or {})
    raw.playlists[bm.line_no] = entry
    ctx.save_playlists(raw)


def _remember(ctx, key: str):
    bm = ctx.bm_by_key.get(key)
    if bm:
        ctx.state.known_bookmarks[key] = bm.tokens_raw


def _show(val) -> str:
    if isinstance(val, bool):
        return "on" if val else "off"
    return str(val) if val not in ("", None) else "(none)"


def onboard_bookmarks(ctx):
    """Detect newly pasted or edited playlists; explain understanding or offer to configure."""
    if not ctx.bookmarks:
        return
    known = ctx.state.known_bookmarks

    for bm in list(ctx.bookmarks):
        prev = known.get(bm.key)
        if prev is None:
            if bm.has_explicit_schedule:
                known[bm.key] = bm.tokens_raw
                ctx.note(f"understood: {ctx.lib.title(bm)} -> {ctx.ui.describe_schedule(bm, ctx)}")
                continue

            ctx.lib.ensure([bm], missing_only=True)
            title = ctx.lib.title(bm)
            c = ctx.lib.cached(bm)
            extra = ""
            if c and c.get("entries"):
                total = sum(max(0, e["d"]) for e in c["entries"])
                extra = f" ({len(c['entries'])} videos, {T.fmt_dur(total)})"
            ctx.say(ctx.ui.bold(f"New playlist: {title}{extra} under '{bm.area}'"))
            ctx.say(f"  understood as: {ctx.ui.describe_schedule(bm, ctx)}")

            if ctx.can_prompt():
                changes = _ask_schedule(
                    ctx,
                    "  configure? [Enter = keep default, or e.g. '2/day', '30m', 'due 2027-01-15', 'shuffle']: ",
                )
                if changes:
                    _save_entry(ctx, bm, changes)
                    _remember(ctx, bm.key)
                    updated = ctx.bm_by_key.get(bm.key)
                    if updated:
                        ctx.say(f"  saved: {title} -> {ctx.ui.describe_schedule(updated, ctx)}")
                    continue
            known[bm.key] = bm.tokens_raw
        elif prev != bm.tokens_raw:
            known[bm.key] = bm.tokens_raw
            ctx.note(f"updated: {ctx.lib.title(bm)} -> {ctx.ui.describe_schedule(bm, ctx)}")


# ------------------------------------------------------------------ Daily

@command("run", "Daily", "yt", "generate or show today's list (default)")
def cmd_run(ctx, args):
    if not ctx.bookmarks:
        ctx.say(C.MSG["no_bookmarks"])
        return
    onboard_bookmarks(ctx)
    scheduler.ensure_today(ctx)
    show_list(ctx)
    if ctx.config.auto_open:
        url = best_link(ctx)
        if url:
            open_url(url)


@command("list", "Daily", "yt list", "redraw today's list")
def cmd_list(ctx, args):
    scheduler.ensure_today(ctx)
    show_list(ctx)


@command("go", "Daily", "yt go", "generate today's list and open link")
def cmd_go(ctx, args):
    if not ctx.bookmarks:
        ctx.say(C.MSG["no_bookmarks"])
        return
    scheduler.ensure_today(ctx)
    show_list(ctx)
    url = best_link(ctx)
    if url:
        open_url(url)
    else:
        ctx.say(C.MSG["no_link"])


def _done_targets(ctx, args):
    items = ctx.today.items
    open_idx = [i for i, p in enumerate(items) if not p.done and not p.skipped]
    if not args:
        ctx.say(C.MSG["usage"].format(text="done 1 3 | done all | done first N"))
        return None
    if args[0].lower() == "all":
        return open_idx
    if args[0].lower() == "first":
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
        return open_idx[:n]
    out = []
    for a in args:
        for tok in a.split(","):
            tok = tok.strip()
            if not tok:
                continue
            if not tok.isdigit():
                ctx.say(C.MSG["usage"].format(text="done 1 3 | done all | done first N"))
                return None
            n = int(tok)
            if not 1 <= n <= len(items):
                ctx.say(C.MSG["bad_number"].format(n=n))
                continue
            out.append(n - 1)
    return out


@command("done", "Daily", "yt done 1 3 | all | first N", "mark picks watched (bare numbers work at done> prompt)")
def cmd_done(ctx, args):
    scheduler.ensure_today(ctx)
    idxs = _done_targets(ctx, args)
    if idxs is None:
        return
    for i in idxs:
        p = ctx.today.items[i]
        if p.done or p.skipped:
            ctx.say(C.MSG["already_done"].format(n=i + 1))
            continue
        snap = actions.apply_done(ctx, p)
        ctx.state.push_history({"op": "done", "idx": i, "snap": snap})
    show_list(ctx)


@command("skip", "Daily", "yt skip N", "skip item N for today (returns tomorrow)")
def cmd_skip(ctx, args):
    scheduler.ensure_today(ctx)
    if not args or not args[0].isdigit():
        ctx.say(C.MSG["usage"].format(text="skip N"))
        return
    n = int(args[0])
    items = ctx.today.items
    if not 1 <= n <= len(items):
        ctx.say(C.MSG["bad_number"].format(n=n))
        return
    p = items[n - 1]
    if p.done or p.skipped:
        ctx.say(C.MSG["already_done"].format(n=n))
        return
    p.skipped = True
    ctx.state.add_skipped(ctx.day_iso, p.vid)
    added = actions.refill_from_held_area(ctx, p)
    ctx.state.push_history({"op": "skip", "idx": n - 1, "added": len(added)})
    ctx.log_dirty = True
    ctx.say(C.MSG["skipped_item"].format(n=n, title=p.title))
    show_list(ctx)


@command("undo", "Daily", "yt undo", "undo last done, skip, more, or easy (up to 10)")
def cmd_undo(ctx, args):
    scheduler.ensure_today(ctx)
    op = actions.undo(ctx)
    ctx.say(C.MSG["undone"].format(op=op) if op else C.MSG["nothing_undo"])
    if op:
        show_list(ctx)


@command("more", "Daily", "yt more NAME [N]", "add N extra picks from a playlist or area")
def cmd_more(ctx, args):
    scheduler.ensure_today(ctx)
    words = list(args)
    n = 1
    if len(words) > 1 and words[-1].isdigit():
        n = max(1, int(words.pop()))
    q = " ".join(words).strip()
    live = [b for b in ctx.bookmarks if not b.pause]
    if not q:
        bm = choose_bookmark(ctx, live)
    else:
        area_hits = [b for b in live if b.area.lower() == q.lower()]
        if area_hits:
            ctx.lib.ensure(area_hits)
            taken = scheduler.taken_ids(ctx)
            avail = [b for b in area_hits if any(e.id not in taken for e in ctx.lib.candidates(b))]
            bm = min(avail, key=lambda b: ctx.state.last_picked.get(b.key, "")) if avail else None
            if bm is None:
                ctx.say(C.MSG["more_none"].format(title=q))
                return
        else:
            hits = [b for b in match_bookmarks(ctx, q) if not b.pause]
            if not hits:
                ctx.say(C.MSG["no_match"].format(q=q))
                return
            bm = choose_bookmark(ctx, hits)
    if bm is None:
        return
    ctx.lib.ensure([bm])
    added = 0
    slot = scheduler.make_slot(bm, 0, ctx)
    for _ in range(n):
        p = scheduler.pick_one_for_slot(slot, ctx)
        if p is None:
            ctx.say(C.MSG["more_none"].format(title=ctx.lib.title(bm)))
            break
        p.reason = "manual: more"
        slot.picks.append(p)
        slot.total += p.dur
        actions.add_picks(ctx, [p])
        added += 1
    if added:
        ctx.state.push_history({"op": "more", "n": added})
        show_list(ctx)


@command("easy", "Daily", "yt easy", "add one short (<=15m) unwatched video")
def cmd_easy(ctx, args):
    scheduler.ensure_today(ctx)
    live = []
    for b in ctx.bookmarks:
        if b.pause:
            continue
        until = ctx.state.snooze.get(b.key)
        if until and ctx.day_iso <= until:
            continue
        live.append(b)
    ctx.lib.ensure(live)
    taken = scheduler.taken_ids(ctx)
    pool = []
    for b in live:
        cands = [e for e in ctx.lib.candidates(b) if e.id not in taken]
        if b.mode == "ordered":
            cands = cands[:1]
        for e in cands:
            rem = max(0, e.dur - ctx.state.resume.get(e.id, 0)) if e.dur > 0 else 0
            pool.append((b, e, rem))
    if not pool:
        ctx.say(C.MSG["easy_none"])
        return
    short = [x for x in pool if 0 < x[2] <= C.EASY_MAX_SEC] or [min(pool, key=lambda x: x[2] or 999999)]
    bm, e, _ = ctx.rng.choice(short)
    resolved = ctx.lib.resolve(e)
    if resolved is None:
        ctx.say(C.MSG["easy_none"])
        return
    slot = scheduler.make_slot(bm, 0, ctx)
    pick = scheduler.shape_entry(slot, resolved, ctx)
    if pick is None:
        ctx.say(C.MSG["easy_none"])
        return
    pick.reason = "manual: easy"
    actions.add_picks(ctx, [pick])
    ctx.state.push_history({"op": "easy", "n": 1})
    show_list(ctx)


@command("link", "Daily", "yt link", "print today's play-all or chunk link")
def cmd_link(ctx, args):
    scheduler.ensure_today(ctx)
    url = best_link(ctx)
    ctx.say(url or C.MSG["no_link"])


@command("open", "Daily", "yt open", "open today's link in the browser/YouTube app")
def cmd_open(ctx, args):
    scheduler.ensure_today(ctx)
    url = best_link(ctx)
    if url:
        open_url(url)
    else:
        ctx.say(C.MSG["no_link"])


@command("regen", "Daily", "yt regen", "rebuild today's remaining unchecked picks")
def cmd_regen(ctx, args):
    scheduler.ensure_today(ctx)
    kept = [p for p in ctx.today.items if p.done or p.skipped]
    ctx.today.items = list(kept)
    new = scheduler.generate(ctx, existing_picks=kept)
    actions.add_picks(ctx, new)
    show_list(ctx)


# ---------------------------------------------------------------- Library

@command("add", "Library", "yt add [URL] [area] [schedule...]", "add a YouTube playlist or video from CLI")
def cmd_add(ctx, args):
    if not args:
        if not ctx.can_prompt():
            ctx.say(C.MSG["usage"].format(text="add URL [area] [schedule...]"))
            return
        url_str = ctx.ask("YouTube URL: ").strip()
        if not url_str:
            return
        rest: list[str] = []
    else:
        url_str, rest = args[0], list(args[1:])

    try:
        link = urls.parse(url_str)
    except ValueError as e:
        ctx.say(ctx.ui.red(f"! {e}"))
        return

    if link.id in ctx.bm_by_key:
        existing = ctx.bm_by_key[link.id]
        ctx.say(f"already tracked as playlist #{existing.line_no + 1} ({existing.area})")
        return

    # The first word is an area unless it parses as a schedule word.
    area, words = "", []
    if rest:
        _, probe_warns = playlists.parse_words([rest[0]])
        if probe_warns:
            area, words = rest[0], rest[1:]
        else:
            words = rest
    if not area:
        if ctx.can_prompt():
            areas = []
            for b in ctx.bookmarks:
                if b.area not in areas:
                    areas.append(b.area)
            if areas:
                ctx.say("Areas: " + ", ".join(f"{i}:{a}" for i, a in enumerate(areas, 1)))
            ans = ctx.ask(f"Area [Enter = {C.INBOX_AREA}]: ").strip()
            if ans.isdigit() and 1 <= int(ans) <= len(areas):
                area = areas[int(ans) - 1]
            else:
                area = ans or C.INBOX_AREA
        else:
            area = C.INBOX_AREA

    changes: dict = {}
    if words:
        changes, warns = playlists.parse_words(words)
        if warns:
            for w in warns:
                ctx.say(ctx.ui.red("! " + w))
            return
    elif ctx.can_prompt() and not rest:
        changes = _ask_schedule(
            ctx,
            "Schedule [Enter = 1/day, or e.g. '2/day', '30m', 'due 2027-01-15', 'shuffle']: ",
        ) or {}

    title = ""
    try:
        data = ctx.source.playlist(link.id) if link.kind == "playlist" else ctx.source.video(link.id)
        title = data.get("title") or ""
        ctx.state.cache[link.id] = {
            "fetched": ctx.now.isoformat(timespec="seconds"),
            "title": title,
            "entries": [
                {"id": e["id"], "t": e.get("title", ""), "d": int(e["dur"])}
                for e in data["entries"]
            ],
            "skipped": int(data.get("skipped", 0)),
        }
    except Exception as e:
        ctx.note(f"added offline (title and videos fetched later: {str(e)[:100]})")

    entry = {"url": urls.canonical(link), "area": area}
    if title:
        entry["title"] = title
    entry.update(changes)
    ctx.raw.playlists.append(entry)
    ctx.save_playlists(ctx.raw)

    ctx.say(C.MSG["added_line"].format(area=area, title=title or link.id))
    bm = ctx.bm_by_key.get(link.id)
    if bm:
        _remember(ctx, link.id)
        ctx.say(f"  understood as: {ctx.ui.describe_schedule(bm, ctx)}")


@command("set", "Library", "yt set NAME [schedule...]", "replace scheduling options for a playlist (clear resets)")
def cmd_set(ctx, args):
    bm = None
    tok_args: list[str] = []
    if not args:
        if not ctx.can_prompt():
            ctx.say(C.MSG["usage"].format(text="set NAME [schedule... | clear]"))
            return
        bm = choose_bookmark(ctx, ctx.bookmarks)
    else:
        # Longest leading query that matches a playlist names it; the rest are schedule words.
        for split in range(len(args), 0, -1):
            hits = match_bookmarks(ctx, " ".join(args[:split]))
            if hits:
                bm = choose_bookmark(ctx, hits)
                tok_args = list(args[split:])
                break
        if bm is None:
            ctx.say(C.MSG["no_match"].format(q=args[0]))
            return
    if bm is None:
        return

    title = ctx.lib.title(bm)
    if not tok_args:
        if not ctx.can_prompt():
            ctx.say(f"{title}: {ctx.ui.describe_schedule(bm, ctx)}")
            return
        ctx.say(f"{title} currently: {ctx.ui.describe_schedule(bm, ctx)}")
        changes = _ask_schedule(ctx, "New schedule [Enter = cancel, 'clear' = reset to defaults]: ")
        if changes is None:
            return
    elif tok_args == ["clear"]:
        changes = {}
    else:
        changes, warns = playlists.parse_words(tok_args)
        if warns:
            for w in warns:
                ctx.say(ctx.ui.red("! " + w))
            return

    _save_entry(ctx, bm, changes, drop=C.CLEARABLE)
    _remember(ctx, bm.key)
    updated = ctx.bm_by_key.get(bm.key)
    if updated:
        ctx.say(f"updated {title}: {ctx.ui.describe_schedule(updated, ctx)}")


@command("pause", "Library", "yt pause NAME", "pause a playlist without deleting it")
def cmd_pause(ctx, args):
    if not args:
        ctx.say(C.MSG["usage"].format(text="pause NAME"))
        return
    bm = resolve_one(ctx, " ".join(args))
    if not bm:
        return
    _save_entry(ctx, bm, {"paused": True})
    _remember(ctx, bm.key)
    ctx.say(f"paused: {ctx.lib.title(bm)}")


@command("unpause", "Library", "yt unpause NAME", "resume a paused playlist")
def cmd_unpause(ctx, args):
    if not args:
        ctx.say(C.MSG["usage"].format(text="unpause NAME"))
        return
    bm = resolve_one(ctx, " ".join(args))
    if not bm:
        return
    _save_entry(ctx, bm, drop=("paused",))
    _remember(ctx, bm.key)
    ctx.say(f"unpaused: {ctx.lib.title(bm)}")


@command("rm", "Library", "yt rm NAME", "remove a playlist from playlists.toml")
def cmd_rm(ctx, args):
    if not args:
        ctx.say(C.MSG["usage"].format(text="rm NAME"))
        return
    bm = resolve_one(ctx, " ".join(args))
    if not bm:
        return
    title = ctx.lib.title(bm)
    if ctx.can_prompt():
        ans = ctx.ask(f"Remove '{title}' ({bm.area})? [y/N]: ").strip().lower()
        if ans not in ("y", "yes"):
            ctx.say("cancelled")
            return
    raw = ctx.raw
    raw.playlists.pop(bm.line_no)
    ctx.save_playlists(raw)
    ctx.say(f"removed: {title}")


@command("snooze", "Library", "yt snooze NAME DAYS", "hide a playlist for N days")
def cmd_snooze(ctx, args):
    if len(args) < 2 or not args[-1].isdigit():
        ctx.say(C.MSG["usage"].format(text="snooze NAME DAYS"))
        return
    bm = resolve_one(ctx, " ".join(args[:-1]))
    if not bm:
        return
    until = (ctx.day + dt.timedelta(days=int(args[-1]))).isoformat()
    ctx.state.snooze[bm.key] = until
    ctx.say(C.MSG["snoozed"].format(title=ctx.lib.title(bm), date=until))


@command("watched", "Library", "yt watched URL", "mark any video watched outside today's plan")
def cmd_watched(ctx, args):
    if not args:
        ctx.say(C.MSG["usage"].format(text="watched VIDEO_URL"))
        return
    try:
        link = urls.parse(args[0])
    except ValueError as e:
        ctx.say(ctx.ui.red(f"! {e}"))
        return
    if link.kind != "video":
        ctx.say(C.MSG["usage"].format(text="watched VIDEO_URL"))
        return
    ctx.state.watched[link.id] = ctx.day_iso
    ctx.state.resume.pop(link.id, None)
    ctx.state.chunks.pop(link.id, None)
    ctx.say(C.MSG["marked_watched"].format(title=link.id))
    for bm in ctx.bookmarks:
        if any(e.id == link.id for e in ctx.lib.entries(bm)):
            actions.check_complete(ctx, bm)


@command("reset", "Library", "yt reset NAME", "mark a playlist unwatched again")
def cmd_reset(ctx, args):
    if not args:
        ctx.say(C.MSG["usage"].format(text="reset NAME"))
        return
    bm = resolve_one(ctx, " ".join(args))
    if not bm:
        return
    actions.reset_bookmark(ctx, bm)
    ctx.say(C.MSG["reset_done"].format(title=ctx.lib.title(bm)))


@command("refresh", "Library", "yt refresh", "refetch all active playlists now")
def cmd_refresh(ctx, args):
    live = [b for b in ctx.bookmarks if not b.pause]
    ctx.lib.ensure(live, force=True)
    for b in live:
        c = ctx.lib.cached(b)
        if c:
            ctx.say(
                C.MSG["refreshed"].format(
                    title=ctx.lib.title(b),
                    n=len(c["entries"]),
                    hidden=c.get("skipped", 0),
                )
            )


# ----------------------------------------------------------- Inspect & Setup

@command("check", "Inspect", "yt check", "validate config & playlists offline and explain schedule")
def cmd_check(ctx, args):
    if ctx.warnings:
        ctx.say(ctx.ui.yellow(f"Found {len(ctx.warnings)} warning(s):"))
        for w in ctx.warnings:
            ctx.say(ctx.ui.yellow("  ! " + w))
        ctx.warnings.clear()
        ctx.exit_code = 2
    else:
        ctx.say(ctx.ui.green("config.toml and playlists.toml: OK (0 warnings)"))

    if not ctx.bookmarks:
        ctx.say(C.MSG["no_bookmarks"])
        return

    ctx.say("")
    area = None
    for bm in ctx.bookmarks:
        if bm.area != area:
            area = bm.area
            ctx.say(ctx.ui.bold(area))
        c = ctx.lib.cached(bm)
        cache_info = f" ({len(ctx.lib.entries(bm))} videos)" if c else " (not fetched yet)"
        ctx.say(f"  {ctx.lib.title(bm)}{cache_info}: {ctx.ui.describe_schedule(bm, ctx)}")


@command("why", "Inspect", "yt why", "explain what each playlist did today and why")
def cmd_why(ctx, args):
    if not ctx.bookmarks:
        ctx.say(C.MSG["no_bookmarks"])
        return
    generated = ctx.today.date == ctx.day_iso
    # Only today's plan may be described. A stored plan from a previous day is stale.
    held_by_key = {h.get("key"): h for h in ctx.today.held_back} if generated else {}
    for bm in ctx.bookmarks:
        ctx.say(ctx.ui.bold(f"{bm.area} / {ctx.lib.title(bm)}"))
        ctx.say(f"  schedule: {ctx.ui.describe_schedule(bm, ctx)}")
        cache = ctx.lib.cached(bm)
        if not cache:
            ctx.say("  not fetched yet: run refresh")
            continue
        watched, total = ctx.lib.progress(bm)
        ctx.say(f"  {total} usable videos, {watched} watched, {cache.get('skipped', 0)} hidden")
        block = scheduler.explain_blockers(bm, ctx)
        picks = (
            [p for p in ctx.today.items if p.key == bm.key and not p.skipped]
            if generated
            else []
        )
        hb = held_by_key.get(bm.key)
        if picks:
            ctx.say(
                "  today: "
                + " + ".join(
                    f"{p.title} {T.fmt_dur(p.dur)} ({p.reason})" if p.reason else f"{p.title} {T.fmt_dur(p.dur)}"
                    for p in picks
                )
            )
        elif hb:
            ctx.say(f"  held back today: {hb.get('reason', 'capped')}")
        elif block:
            ctx.say("  sits out today: " + ", ".join(block))
        elif not ctx.lib.candidates(bm):
            ctx.say("  nothing left unwatched")
        elif not generated:
            ctx.say("  not generated yet")
        else:
            ctx.say("  not scheduled today")


@command("status", "Inspect", "yt status", "per-playlist progress, time left, ETA, due & snoozes")
def cmd_status(ctx, args):
    if not ctx.bookmarks:
        ctx.say(C.MSG["no_bookmarks"])
        return
    ctx.lib.ensure(ctx.bookmarks, missing_only=True)
    area = None
    cut = (ctx.day - dt.timedelta(days=14)).isoformat()
    for b in sorted(ctx.bookmarks, key=lambda b: (b.area.lower(), b.line_no)):
        if b.area != area:
            area = b.area
            ctx.say(ctx.ui.bold(area.upper()))
        watched, total = ctx.lib.progress(b)
        frac = watched / total if total else 0.0
        left = ctx.lib.remaining_sec(b)
        bits = [f"{ctx.lib.title(b)} {ctx.ui.bar(frac)} {watched}/{total}"]
        if t:
            bits.append(f"{T.fmt_dur(left)} left")
            if t - w > 0:
                recent = sum(1 for e in ctx.lib.entries(b) if ctx.state.watched.get(e.id, "") >= cut)
                rate = recent / 14.0 if recent else float(b.daily or 1)
                eta = math.ceil((t - w) / rate) if rate else None
                if eta:
                    bits.append(f"ETA ~{eta}d")
        if b.due:
            if b.due < ctx.day:
                bits.append(ctx.ui.red("overdue"))
            else:
                _, _, need, need_vids = scheduler.due_pace(b, ctx)
                flag = f"due {b.due.isoformat()}"
                over_b = ctx.config.daily_budget > 0 and need > ctx.config.daily_budget
                over_v = ctx.config.daily_videos > 0 and need_vids > ctx.config.daily_videos
                if over_b or over_v:
                    flag += f", behind: needs {T.fmt_dur(need)}/day"
                bits.append(flag)
        until = ctx.state.snooze.get(b.key)
        if until and until >= ctx.day_iso:
            bits.append(f"snoozed until {until}")
        if b.pause:
            bits.append("paused")
        if ctx.state.finished.get(b.key):
            bits.append("✦ finished")
        ctx.say("  " + f" {C.SYM_DOT} ".join(bits))


@command("config", "Setup", "yt config [KEY [VALUE]]", "view or change settings in config.toml")
def cmd_config(ctx, args):
    if not args:
        ctx.say(f"config file: {ctx.paths.config}")
        for key, default in C.CONFIG_DEFAULTS.items():
            explicit = key in ctx.config_raw
            val = ctx.config_raw[key] if explicit else default
            src = "config.toml" if explicit else "default"
            ctx.say(f"  {key:15} = {_show(val):10} [{src}]  {ctx.ui.dim(C.CONFIG_HELP[key])}")
        return

    key = args[0].lower()
    if key not in C.CONFIG_DEFAULTS:
        ctx.say(ctx.ui.red(f"! unknown setting '{args[0]}'"))
        return
    if len(args) == 1:
        val = ctx.config_raw.get(key, C.CONFIG_DEFAULTS[key])
        ctx.say(f"{key} = {_show(val)}  ({C.CONFIG_HELP[key]})")
        return

    text = " ".join(args[1:]).strip()
    if key == "rest_day" and text.lower() in ("none", "clear", "off"):
        text = ""
    try:
        new_text = config.set_value(fsutil.read_text(ctx.paths.config), key, text)
    except ValueError as e:
        ctx.say(ctx.ui.red(f"! {e}"))
        return
    fsutil.atomic_write(ctx.paths.config, new_text, dry=ctx.dry)
    ctx.say(f"set {key}: {text or '(none)'}")


@command("init", "Setup", "yt init", "create starter config.toml and playlists.toml")
def cmd_init(ctx, args):
    for path, text in ((ctx.paths.config, config.template()), (ctx.paths.playlists, playlists.TEMPLATE)):
        if path.exists():
            ctx.say(C.MSG["init_exists"].format(path=path))
        else:
            fsutil.atomic_write(path, text, dry=ctx.dry)
            ctx.say(C.MSG["init_wrote"].format(path=path))


@command("doctor", "Setup", "yt doctor", "check python, yt-dlp, paths, write access, and caches")
def cmd_doctor(ctx, args):
    p = ctx.paths
    ctx.say(f"python {sys.version.split()[0]}")
    try:
        import yt_dlp  # type: ignore
        ctx.say(f"yt-dlp {yt_dlp.version.__version__} (python module)")
    except ImportError:
        exe = shutil.which("yt-dlp")
        ctx.say(f"yt-dlp binary: {exe}" if exe else "yt-dlp: NOT FOUND (pip install yt-dlp)")
    ctx.say(f"data folder: {p.data_dir} ({'ok' if p.data_dir.exists() else 'MISSING'})")
    for label, path in (
        ("config", p.config),
        ("playlists", p.playlists),
        ("state", p.state),
        ("log", p.watchlog(ctx.day.year)),
    ):
        ctx.say(f"{label}: {path} ({'ok' if path.exists() else 'absent'})")
    try:
        p.data_dir.mkdir(parents=True, exist_ok=True)
        probe = p.data_dir / ".write-test"
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
        ctx.say("write access: ok")
    except OSError as e:
        ctx.say(f"write access: FAILED ({e})")
    live = [b for b in ctx.bookmarks if not b.pause]
    skipped = sum(c.get("skipped", 0) for c in ctx.state.cache.values())
    ctx.say(f"tracked: {len(live)} active of {len(ctx.bookmarks)} playlists; hidden unavailable: {skipped}")
    for b in ctx.bookmarks:
        c = ctx.lib.cached(b)
        info = f"{len(c['entries'])} videos, fetched {c['fetched']}" if c else "not fetched"
        ctx.say(f"  {b.area} / {ctx.lib.title(b)}: {info}")


@command("install", "Setup", "yt install", "write launcher shortcuts for Termux or Linux")
def cmd_install(ctx, args):
    here = Path(__file__).resolve()
    # Inside a zipapp (dist/yt.py), ytlib sits under the archive itself.
    entry = here.parents[1]
    script = entry if entry.is_file() else here.parents[1] / C.ENTRY_SCRIPT
    termux = "com.termux" in os.environ.get("PREFIX", "") or "com.termux" in sys.executable
    targets = []
    if termux:
        fg = Path(C.SHORTCUT_DIR_TERMUX).expanduser() / C.SHORTCUT_FG
        bg = Path(C.SHORTCUT_BG_DIR_TERMUX).expanduser() / C.SHORTCUT_BG
        targets.append((fg, f'#!/usr/bin/env bash\npython3 "{script}" "$@"\necho; read -r -p "enter to close " _\n'))
        targets.append((bg, f'#!/usr/bin/env bash\npython3 "{script}" --no-prompt go\n'))
    else:
        fg = Path(C.SHORTCUT_DIR_LINUX).expanduser() / C.SHORTCUT_FG
        targets.append((fg, f'#!/usr/bin/env bash\nexec python3 "{script}" "$@"\n'))
    for path, body in targets:
        if ctx.dry:
            ctx.say(f"would write {path}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
        ctx.say(C.MSG["installed"].format(path=path))


@command("help", "Setup", "yt help [COMMAND]", "show commands and examples")
def cmd_help(ctx, args):
    if args:
        name = ALIASES.get(args[0].lower(), args[0].lower())
        if name in COMMANDS:
            _, grp, usage, summary = COMMANDS[name]
            ctx.say(f"{ctx.ui.bold(name)} ({grp}): {summary}")
            ctx.say(f"  usage: {usage}")
            return
    for grp in ("Daily", "Library", "Inspect", "Setup"):
        ctx.say(ctx.ui.bold(grp))
        for name, (_, g, usage, summary) in COMMANDS.items():
            if g == grp:
                ctx.say(f"  {name:10} {summary:52} {ctx.ui.dim(usage)}")
    ctx.say(ctx.ui.dim("Prompt shortcuts: bare numbers '1 3' = done, '+ NAME' = more, 's N' = skip, 'q' = quit"))
    ctx.say(ctx.ui.dim("Schedule words: 2/day  30m  1h  due 2027-01-15  days mon,wed  from 4  shuffle  reverse  pause"))
    ctx.say(ctx.ui.dim("Flags: --dry  --date YYYY-MM-DD  --data-dir PATH  --no-prompt  --source NAME  -v"))
