"""Markdown watchlog: writer, cleanup, and tick reader. Ticks are read from line markers, not titles."""
from __future__ import annotations

import datetime as dt
import itertools
import json
from dataclasses import dataclass
from typing import List

from . import constants as C
from . import fsutil
from . import timeutil as T
from . import urls


@dataclass
class Tick:
    vid: str
    start: int
    end: int | None
    checked: bool


def _esc(title: str) -> str:
    return title.replace("[", "\\[").replace("]", "\\]")


def _payload(line: str) -> dict | None:
    """The machine marker of a generated line, or None for hand-written lines."""
    start = line.find(C.MARK_OPEN)
    end = line.rfind(C.MARK_CLOSE)
    if start < 0 or end < start:
        return None
    try:
        return json.loads(line[start + len(C.MARK_OPEN):end])
    except ValueError:
        return None


def _marker(p, start: int, end: int | None) -> str:
    body = json.dumps({"v": p.vid, "s": start, "e": end}, separators=(",", ":"))
    return f" {C.MARK_OPEN}{body}{C.MARK_CLOSE}"


def is_ours(line: str) -> bool:
    return _payload(line) is not None or line.startswith((C.PLAY_PREFIX, C.FINISHED_PREFIX))


def _is_recent(day: dt.date, head: str, year: int) -> bool:
    """head is 'December 15th'. Days outside the tick window are ignored."""
    month, _, rest = head.partition(" ")
    digits = "".join(itertools.takewhile(str.isdigit, rest))
    try:
        d = dt.date(year, C.MONTHS.index(month) + 1, int(digits))
    except (ValueError, IndexError):
        return True
    return (day - d).days <= C.TICK_WINDOW_DAYS


def read_ticks(ctx) -> List[Tick]:
    out: List[Tick] = []
    years = {ctx.day.year}
    # No date in the previous year can be inside the tick window once the
    # year has turned by more than the window, so skip opening that file.
    if (ctx.day - dt.date(ctx.day.year - 1, 12, 31)).days <= C.TICK_WINDOW_DAYS:
        years.add(ctx.day.year - 1)
    for year in sorted(years):
        text = fsutil.read_text(ctx.paths.watchlog(year))
        if not text:
            continue
        recent = True
        for line in text.splitlines():
            if line.startswith("### "):
                recent = _is_recent(ctx.day, line[4:], year)
                continue
            if not recent or not line.startswith("- [") or len(line) < 4:
                continue
            mark = _payload(line)
            if mark is None or line[3] not in " xX":
                continue
            out.append(Tick(mark["v"], int(mark.get("s", 0)), mark.get("e"), line[3] in "xX"))
    return out


def _render_item(p) -> str:
    box = "x" if p.done else " "
    tag = f" {C.TAG_PREFIX}{p.tag}" if p.tag else ""
    if p.is_chunk:
        pct = round(p.end_s / p.total * 100) if p.total else 100
        line = C.LINE_CHUNK.format(
            box=box,
            title=_esc(p.title),
            part=p.part,
            parts=p.parts,
            url=urls.video_url(p, p.start),
            a=T.fmt_clock(p.start),
            b=T.fmt_clock(p.end_s),
            pct=pct,
            tag=tag,
        )
    else:
        line = C.LINE_WHOLE.format(
            box=box,
            title=_esc(p.title),
            url=urls.video_url(p),
            dur=T.fmt_dur(p.dur),
            tag=tag,
        )
    return line + _marker(p, p.start, p.end)


def _render_block(ctx) -> List[str]:
    lines: List[str] = []
    play_all = urls.play_all(ctx.today.items)
    if play_all:
        url, count, dur = play_all
        noun = "video" if count == 1 else "videos"
        lines.append(C.LINE_PLAY.format(n=count, noun=noun, dur=T.fmt_dur(dur), url=url))
    lines += [_render_item(p) for p in ctx.today.items if not p.skipped]
    for c in ctx.today.celebrations:
        lines.append(C.LINE_FINISHED.format(title=c["title"], n=c["n"], dur=T.fmt_dur(c["dur"])))
    return lines


def _parse_doc(text: str):
    pre, weeks, week, day = [], [], None, None
    for line in text.splitlines():
        if line.startswith("## "):
            week = {"head": line, "pre": [], "days": []}
            weeks.append(week)
            day = None
        elif line.startswith("### ") and week is not None:
            day = {"head": line, "body": []}
            week["days"].append(day)
        elif day is not None:
            day["body"].append(line)
        elif week is not None:
            week["pre"].append(line)
        else:
            pre.append(line)
    return pre, weeks


def _join_doc(pre, weeks) -> str:
    out = list(pre)
    for week in weeks:
        out.append(week["head"])
        out += week["pre"]
        for day in week["days"]:
            out.append(day["head"])
            out += day["body"]
    text = "\n".join(out)
    return text if text.endswith("\n") else text + "\n"


def _blank(lines) -> bool:
    return all(not line.strip() for line in lines)


def _is_unchecked_ours(line: str) -> bool:
    return line.startswith("- [ ]") and _payload(line) is not None


def _cleanup(weeks) -> None:
    for week in weeks:
        for day in week["days"]:
            day["body"] = [
                line for line in day["body"]
                if not (line.startswith(C.PLAY_PREFIX) or _is_unchecked_ours(line))
            ]
        week["days"] = [day for day in week["days"] if not _blank(day["body"])]
    weeks[:] = [week for week in weeks if week["days"] or not _blank(week["pre"])]


def write_day(ctx, new_day: bool) -> None:
    path = ctx.paths.watchlog(ctx.day.year)
    text = fsutil.read_text(path)
    if text is None:
        text = C.LOG_TITLE.format(year=ctx.day.year) + "\n\n"
    pre, weeks = _parse_doc(text)
    while pre and not pre[-1].strip():
        pre.pop()
    pre.append("")
    if new_day:
        _cleanup(weeks)

    week_head = C.WEEK_HEADING.format(week=ctx.day.isocalendar()[1])
    day_head = C.DAY_HEADING.format(
        month=C.MONTHS[ctx.day.month - 1],
        day=ctx.day.day,
        ord=T.ordinal(ctx.day.day)[len(str(ctx.day.day)):],
    )
    block = _render_block(ctx)
    week = next((w for w in weeks if w["head"] == week_head), None)
    day = next((d for d in week["days"] if d["head"] == day_head), None) if week else None
    hand = [line for line in (day["body"] if day else []) if not is_ours(line)]
    while hand and not hand[0].strip():
        hand.pop(0)
    while hand and not hand[-1].strip():
        hand.pop()

    body = block + hand
    if not body and day is None:
        fsutil.atomic_write(path, _join_doc(pre, weeks), dry=ctx.dry)
        return
    if week is None:
        week = {"head": week_head, "pre": [""], "days": []}
        weeks.insert(0, week)
    if day is None:
        day = {"head": day_head, "body": []}
        week["days"].insert(0, day)
    day["body"] = body + [""]
    weeks[:] = [w for w in weeks if w["days"] or not _blank(w["pre"])]
    fsutil.atomic_write(path, _join_doc(pre, weeks), dry=ctx.dry)
