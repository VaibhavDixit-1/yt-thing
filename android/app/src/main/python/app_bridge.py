"""JSON bridge between Android Kotlin UI and ytlib."""
from __future__ import annotations
import datetime as dt
import io
import json
import os
import random
import shutil
import sys
import threading
import urllib.request
import zipfile
from pathlib import Path

_LOCK = threading.Lock()
_INITIALIZED = False


def _ensure_env(files_dir: str, app_dir: str | None = None):
    global _INITIALIZED
    root = Path(files_dir)
    root.mkdir(parents=True, exist_ok=True)
    app_root = Path(app_dir) if app_dir else root
    override = app_root / "ytdlp_override"
    if override.is_dir() and str(override) not in sys.path:
        sys.path.insert(0, str(override))

    os.environ["YT_VOID"] = str(root)
    if not _INITIALIZED:
        os.environ["HOME"] = str(app_root)
        os.environ["XDG_CACHE_HOME"] = str(app_root / ".cache")
        try:
            import certifi
            os.environ.setdefault("SSL_CERT_FILE", certifi.where())
        except Exception:
            pass
        _INITIALIZED = True

    from ytlib import constants as C
    from ytlib import fsutil
    paths = fsutil.Paths(root, flat=True)
    paths.control.mkdir(parents=True, exist_ok=True)
    if not paths.config.exists():
        lines = [f"{k}: {v}" for k, v in C.CONFIG_DEFAULTS.items()]
        fsutil.atomic_write(paths.config, "\n".join(lines) + "\n")
    if not paths.bookmarks.exists():
        fsutil.atomic_write(paths.bookmarks, "## Inbox\n")


class _OfflineSource:
    pause = 0.0

    def playlist(self, pid: str):
        raise RuntimeError("offline")

    video = playlist


def _build_ctx(files_dir: str, allow_network: bool = False):
    _ensure_env(files_dir)
    from ytlib import actions, cli, constants as C, fsutil, parser, sources, timeutil as T
    from ytlib.state import State

    paths = fsutil.Paths(Path(files_dir), flat=True)
    cfg, cfg_warns, cfg_notes = parser.parse_config(fsutil.read_text(paths.config))
    early = list(cfg_warns)
    state = State.load(paths, early.append)
    now = dt.datetime.now()
    day = T.effective_day(now, cfg.day_start)

    if allow_network:
        try:
            source = sources.get_source("ytdlp")
        except Exception as e:
            source = _OfflineSource()
            early.append(f"YouTube fetcher unavailable: {e}")
    else:
        source = _OfflineSource()

    ctx = cli.Ctx(
        paths=paths,
        config=cfg,
        state=state,
        source=source,
        now=now,
        day=day,
        rng=random.Random(),
        dry=False,
        interactive=False,
        no_prompt=True,
        out=lambda *_: None,
        ask_fn=lambda *_: "",
        verbose=False,
    )
    ctx.warnings.extend(early)
    for n in cfg_notes:
        ctx.note(n)
    bms, bm_warns = parser.parse_bookmarks(fsutil.read_text(paths.bookmarks), cfg)
    ctx.set_bookmarks(bms)
    ctx.warnings.extend(bm_warns)
    actions.sync_ticks(ctx)
    return ctx


def _ytdlp_version() -> str:
    try:
        import yt_dlp
        return getattr(yt_dlp.version, "__version__", "unknown")
    except Exception:
        return "not installed"


def _regen_unchecked(ctx):
    from ytlib import actions, scheduler
    kept = [p for p in ctx.today.items if p.done or p.skipped]
    ctx.today.items = list(kept)
    new = scheduler.generate(ctx, existing_picks=kept)
    actions.add_picks(ctx, new)


def _needs_refresh(ctx) -> bool:
    for bm in ctx.bookmarks:
        if not bm.pause and not ctx.lib.fresh(bm):
            return True
    return False


def _serialize(ctx, extra_msg: str = "") -> str:
    from ytlib import commands, scheduler, timeutil as T, urls

    items = ctx.today.items
    picks_out = []
    for idx, p in enumerate(items):
        bm = ctx.bm_by_key.get(p.key)
        plist_title = ctx.lib.title(bm) if bm else (p.area or "")
        picks_out.append({
            "idx": idx,
            "vid": p.vid,
            "title": p.title,
            "dur_str": T.fmt_dur(p.dur),
            "total_str": T.fmt_dur(p.total),
            "dur_sec": p.dur,
            "area": p.area,
            "playlist_title": plist_title,
            "url": urls.video_url(p, p.start if p.is_chunk else None),
            "done": p.done,
            "skipped": p.skipped,
            "part": p.part,
            "parts": p.parts,
            "is_chunk": p.is_chunk,
        })

    pa = urls.play_all(items)
    best = commands.best_link(ctx) or ""
    if pa:
        pa_url, pa_count, pa_dur = pa
        pa_dur_str = T.fmt_dur(pa_dur)
    else:
        pa_url, pa_count, pa_dur_str = "", 0, ""

    playlists_out = []
    for bm in ctx.bookmarks:
        watched, total = ctx.lib.progress(bm)
        rem_sec = ctx.lib.remaining_sec(bm)
        c = ctx.lib.cached(bm)
        eta = ""
        if c and total > watched:
            slot = scheduler.make_slot(bm, 0, ctx)
            per_day = slot.time_target or ((slot.count_cap or 1) * 15 * 60)
            if per_day > 0:
                days_est = max(1, round(rem_sec / per_day))
                eta = f"~{days_est}d"
        snooze_until = ctx.state.snooze.get(bm.key, "")
        blockers = scheduler.explain_blockers(bm, ctx) if c else []
        playlists_out.append({
            "key": bm.key,
            "title": ctx.lib.title(bm),
            "area": bm.area,
            "canon": bm.canon,
            "kind": bm.kind,
            "mode": bm.mode,
            "daily": bm.daily or 0,
            "target_min": int(bm.target // 60) if bm.target else 0,
            "due": bm.due.isoformat() if bm.due else "",
            "days": ",".join(bm.days),
            "reverse": bm.reverse,
            "pause": bm.pause,
            "watched": watched,
            "total": total,
            "cached": bool(c),
            "schedule_desc": ctx.ui.describe_schedule(bm, ctx),
            "eta": eta,
            "snoozed_until": snooze_until,
            "why": ", ".join(blockers) if blockers else "",
        })

    is_rest = bool(ctx.config.rest_day and T.weekday_abbr(ctx.day) == ctx.config.rest_day)
    payload = {
        "ok": True,
        "date": ctx.day_iso,
        "is_rest_day": is_rest,
        "needs_refresh": _needs_refresh(ctx),
        "play_all_url": pa_url,
        "play_all_count": pa_count,
        "play_all_dur": pa_dur_str,
        "best_url": best,
        "can_undo": bool(ctx.state.history),
        "picks": picks_out,
        "playlists": playlists_out,
        "config": {
            "daily_videos": ctx.config.daily_videos,
            "daily_budget_min": int(ctx.config.daily_budget // 60),
            "rest_day": ctx.config.rest_day,
            "on_complete": ctx.config.on_complete,
        },
        "notes": list(ctx.notes),
        "warnings": list(ctx.warnings),
        "message": extra_msg,
        "ytdlp_version": _ytdlp_version(),
    }
    return json.dumps(payload)


def _err(msg: str) -> str:
    return json.dumps({"ok": False, "error": msg})


def _compose_tokens(daily_str: str, target_str: str, due_str: str, shuffle: bool, reverse: bool, pause: bool, days_str: str) -> tuple[str, list[str]]:
    from ytlib import parser
    toks: list[str] = []
    if shuffle:
        toks.append("shuffle")
    d = (daily_str or "").strip()
    if d and d != "0":
        toks.append(d if d.endswith("/day") else f"{d}/day")
    t = (target_str or "").strip()
    if t and t != "0":
        toks.append(t if any(c.isalpha() for c in t) else f"{t}m")
    due = (due_str or "").strip()
    if due:
        toks.extend(["due", due])
    days = (days_str or "").strip()
    if days:
        toks.extend(["days", days])
    if reverse:
        toks.append("reverse")
    if pause:
        toks.append("pause")
    warns: list[str] = []
    if toks:
        parser.parse_tokens(toks, 1, warns, label="input")
    return " ".join(toks), warns


def get_dashboard(files_dir: str, allow_network: bool = False) -> str:
    from ytlib import scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=allow_network)
        if ctx.bookmarks:
            scheduler.ensure_today(ctx)
            ctx.commit()
        return _serialize(ctx)


def refresh_all(files_dir: str) -> str:
    from ytlib import scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=True)
        live = [b for b in ctx.bookmarks if not b.pause]
        if live:
            ctx.lib.ensure(live, force=True)
        scheduler.ensure_today(ctx)
        if ctx.bookmarks and not any(p.done or p.skipped for p in ctx.today.items):
            _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, "Refreshed playlists" if live else "No active playlists")


def mark_done(files_dir: str, idx: int) -> str:
    from ytlib import actions, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        scheduler.ensure_today(ctx)
        if 0 <= idx < len(ctx.today.items):
            p = ctx.today.items[idx]
            if not p.done and not p.skipped:
                snap = actions.apply_done(ctx, p)
                ctx.state.push_history({"op": "done", "idx": idx, "snap": snap})
        ctx.commit()
        return _serialize(ctx)


def mark_skip(files_dir: str, idx: int) -> str:
    from ytlib import actions, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        scheduler.ensure_today(ctx)
        if 0 <= idx < len(ctx.today.items):
            p = ctx.today.items[idx]
            if not p.done and not p.skipped:
                p.skipped = True
                ctx.state.add_skipped(ctx.day_iso, p.vid)
                added = actions.refill_from_held_area(ctx, p)
                ctx.state.push_history({"op": "skip", "idx": idx, "added": len(added)})
                ctx.log_dirty = True
        ctx.commit()
        return _serialize(ctx)


def undo_last(files_dir: str) -> str:
    from ytlib import actions, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        scheduler.ensure_today(ctx)
        op = actions.undo(ctx)
        ctx.commit()
        return _serialize(ctx, f"Undid {op}" if op else "Nothing to undo")


def add_easy(files_dir: str) -> str:
    from ytlib import commands, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        scheduler.ensure_today(ctx)
        before = len(ctx.today.items)
        commands.cmd_easy(ctx, [])
        ctx.commit()
        msg = "Added 1 short video" if len(ctx.today.items) > before else "No short videos available"
        return _serialize(ctx, msg)


def add_more(files_dir: str, key: str) -> str:
    from ytlib import actions, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        scheduler.ensure_today(ctx)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        slot = scheduler.make_slot(bm, 0, ctx)
        p = scheduler.pick_one_for_slot(slot, ctx)
        if p is None:
            return _serialize(ctx, "No more unwatched videos in this playlist")
        actions.add_picks(ctx, [p])
        ctx.state.push_history({"op": "more", "n": 1})
        ctx.commit()
        return _serialize(ctx, f"Added {p.title}")


def regen_today(files_dir: str) -> str:
    from ytlib import scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, "Rebuilt today's list")


def add_playlist(
    files_dir: str,
    url: str,
    area: str = "Inbox",
    daily_str: str = "",
    target_str: str = "",
    due_str: str = "",
    shuffle: bool = False,
    reverse: bool = False,
    days_str: str = "",
) -> str:
    from ytlib import fsutil, parser, scheduler, urls
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=True)
        try:
            ref = urls.parse(url)
        except ValueError as e:
            return _err(str(e))

        if ref.id in ctx.bm_by_key:
            return _err("This playlist or video is already added")

        tokens_str, warns = _compose_tokens(daily_str, target_str, due_str, shuffle, reverse, False, days_str)
        if warns:
            return _err(warns[0])

        area_clean = (area or "").strip() or "Inbox"
        title = ref.id
        fetch_note = ""
        try:
            data = ctx.source.playlist(ref.id) if ref.kind == "playlist" else ctx.source.video(ref.id)
            title = data.get("title") or ref.id
            ctx.state.cache[ref.id] = {
                "fetched": ctx.now.isoformat(timespec="seconds"),
                "title": title,
                "entries": [
                    {"id": e["id"], "t": e.get("title", ""), "d": int(e["dur"])}
                    for e in data["entries"]
                ],
                "skipped": int(data.get("skipped", 0)),
            }
        except Exception as e:
            fetch_note = f"Added offline (couldn't fetch yet: {str(e)[:80]})"

        text = fsutil.read_text(ctx.paths.bookmarks) or ""
        new_text = parser.add_line(text, area_clean, title, urls.canonical(ref), tokens_str)
        fsutil.atomic_write(ctx.paths.bookmarks, new_text, backup=ctx.paths.bookmarks_bak)
        ctx.reparse_bookmarks()
        bm = ctx.bm_by_key.get(ref.id)
        if bm:
            ctx.state.known_bookmarks[bm.key] = bm.tokens_raw
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, fetch_note or f"Added {title}")


def update_playlist(
    files_dir: str,
    key: str,
    daily_str: str = "",
    target_str: str = "",
    due_str: str = "",
    shuffle: bool = False,
    reverse: bool = False,
    pause: bool = False,
    days_str: str = "",
) -> str:
    from ytlib import fsutil, parser, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        tokens_str, warns = _compose_tokens(daily_str, target_str, due_str, shuffle, reverse, pause, days_str)
        if warns:
            return _err(warns[0])
        title = ctx.lib.title(bm)
        text = fsutil.read_text(ctx.paths.bookmarks) or ""
        new_text = parser.update_line_tokens(text, bm, title, tokens_str)
        fsutil.atomic_write(ctx.paths.bookmarks, new_text, backup=ctx.paths.bookmarks_bak)
        ctx.reparse_bookmarks()
        updated = ctx.bm_by_key.get(key)
        if updated:
            ctx.state.known_bookmarks[updated.key] = updated.tokens_raw
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, f"Updated {title}")


def toggle_pause(files_dir: str, key: str) -> str:
    from ytlib import fsutil, parser, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        toks = [t for t in bm.tokens_raw.split() if t.lower() != "pause"]
        if not bm.pause:
            toks.append("pause")
        new_toks = " ".join(toks)
        title = ctx.lib.title(bm)
        text = fsutil.read_text(ctx.paths.bookmarks) or ""
        new_text = parser.update_line_tokens(text, bm, title, new_toks)
        fsutil.atomic_write(ctx.paths.bookmarks, new_text, backup=ctx.paths.bookmarks_bak)
        ctx.reparse_bookmarks()
        ctx.state.known_bookmarks[bm.key] = new_toks
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, f"{'Resumed' if bm.pause else 'Paused'} {title}")


def remove_playlist(files_dir: str, key: str) -> str:
    from ytlib import fsutil, parser, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        title = ctx.lib.title(bm)
        text = fsutil.read_text(ctx.paths.bookmarks) or ""
        new_text = parser.remove_line(text, bm)
        fsutil.atomic_write(ctx.paths.bookmarks, new_text, backup=ctx.paths.bookmarks_bak)
        ctx.reparse_bookmarks()
        ctx.today.items = [p for p in ctx.today.items if p.key != key or p.done or p.skipped]
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, f"Removed {title}")


def snooze_playlist(files_dir: str, key: str, days: int = 1) -> str:
    from ytlib import scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        d = max(1, int(days))
        until = (ctx.day + dt.timedelta(days=d)).isoformat()
        ctx.state.snooze[bm.key] = until
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, f"Snoozed {ctx.lib.title(bm)} until {until}")


def unsnooze_playlist(files_dir: str, key: str) -> str:
    from ytlib import scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        ctx.state.snooze.pop(bm.key, None)
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, f"Unsnoozed {ctx.lib.title(bm)}")


def reset_playlist(files_dir: str, key: str) -> str:
    from ytlib import actions, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        bm = ctx.bm_by_key.get(key)
        if not bm:
            return _err("Playlist not found")
        actions.reset_bookmark(ctx, bm)
        scheduler.ensure_today(ctx)
        _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, f"Reset {ctx.lib.title(bm)}")


def update_config(files_dir: str, daily_videos: int, daily_budget_min: int, rest_day: str = "", on_complete: str = "keep") -> str:
    from ytlib import constants as C, fsutil, parser, scheduler
    with _LOCK:
        ctx = _build_ctx(files_dir, allow_network=False)
        text = fsutil.read_text(ctx.paths.config) or ""
        text = parser.set_config_key(text, "daily_videos", str(max(0, int(daily_videos))))
        text = parser.set_config_key(text, "daily_budget", f"{max(0, int(daily_budget_min))}m")
        text = parser.set_config_key(text, "rest_day", (rest_day or "").strip().lower())
        oc = (on_complete or "keep").strip().lower()
        if oc not in C.ON_COMPLETE_VALUES:
            oc = "keep"
        text = parser.set_config_key(text, "on_complete", oc)
        fsutil.atomic_write(ctx.paths.config, text)
        ctx = _build_ctx(files_dir, allow_network=False)
        if ctx.bookmarks:
            scheduler.ensure_today(ctx)
            _regen_unchecked(ctx)
        ctx.commit()
        return _serialize(ctx, "Saved settings")


def update_ytdlp(files_dir: str) -> str:
    """Download latest pure-Python yt-dlp wheel from PyPI into writable override dir."""
    _ensure_env(files_dir)
    root = Path(files_dir)
    override = root / "ytdlp_override"
    tmp_dir = root / "ytdlp_override.tmp"
    try:
        req = urllib.request.Request(
            "https://pypi.org/pypi/yt-dlp/json",
            headers={"User-Agent": "yt-thing-android/1.0"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
        version = meta["info"]["version"]
        whl_url = None
        for f in meta.get("urls", []):
            if f.get("packagetype") == "bdist_wheel" and f.get("url", "").endswith(".whl"):
                whl_url = f["url"]
                break
        if not whl_url:
            return _err("No wheel found on PyPI")

        whl_req = urllib.request.Request(whl_url, headers={"User-Agent": "yt-thing-android/1.0"})
        with urllib.request.urlopen(whl_req, timeout=45) as resp:
            data = resp.read()

        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for name in zf.namelist():
                if name.startswith("yt_dlp/") and not name.endswith("/"):
                    zf.extract(name, tmp_dir)

        if override.exists():
            shutil.rmtree(override)
        tmp_dir.rename(override)

        if str(override) not in sys.path:
            sys.path.insert(0, str(override))
        for k in [m for m in sys.modules if m == "yt_dlp" or m.startswith("yt_dlp.")]:
            del sys.modules[k]

        return json.dumps({"ok": True, "version": _ytdlp_version(), "message": f"Updated YouTube fetcher to {version}"})
    except Exception as e:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        return _err(f"Update failed: {e}")
