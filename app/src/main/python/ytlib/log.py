"""Reverse-chronological markdown watchlog reader, writer, cleanup, and tick sync."""
from __future__ import annotations
import datetime as dt
import re
from dataclasses import dataclass
from typing import List
from . import constants as C
from . import fsutil
from . import timeutil as T
from . import urls
from .parser import esc

TODO = re.compile(
    r"^(\s*)- \[([ xX])\] \[((?:\\.|[^\]\\])*)\]\(https://youtu\.be/([A-Za-z0-9_-]+)(?:\?([^)]*))?\)(.*)$"
)
RANGE = re.compile(r"(\d+(?::\d+){1,2})\s*[–-]\s*(\d+(?::\d+){1,2})")
PLAY = re.compile(r"^\[▶ .*\]\(https://www\.youtube\.com/watch_videos\?.*\)\s*$")
FIN = re.compile(r"^- ✦ Finished:")
DAY_HEAD = re.compile(r"^###\s+(\w+)\s+(\d+)")


@dataclass
class Tick:
    vid: str
    start: int
    end: int | None
    checked: bool


def is_ours(line: str) -> bool:
    return bool(TODO.match(line) or PLAY.match(line) or FIN.match(line))


def _parse_doc(text: str):
    pre, weeks, wk, dy = [], [], None, None
    for line in text.splitlines():
        if line.startswith("## "):
            wk = {"head": line, "pre": [], "days": []}
            weeks.append(wk)
            dy = None
        elif line.startswith("### ") and wk is not None:
            dy = {"head": line, "body": []}
            wk["days"].append(dy)
        elif dy is not None:
            dy["body"].append(line)
        elif wk is not None:
            wk["pre"].append(line)
        else:
            pre.append(line)
    return pre, weeks


def _join_doc(pre, weeks) -> str:
    out = list(pre)
    for w in weeks:
        out.append(w["head"])
        out += w["pre"]
        for d in w["days"]:
            out.append(d["head"])
            out += d["body"]
    text = "\n".join(out)
    return text if text.endswith("\n") else text + "\n"


def _blank(lines) -> bool:
    return all(not l.strip() for l in lines)


def _recent(day: dt.date, month: str, day_num: int, year: int) -> bool:
    try:
        d = dt.date(year, C.MONTHS.index(month) + 1, day_num)
    except (ValueError, IndexError):
        return True
    return (day - d).days <= C.TICK_WINDOW_DAYS


def read_ticks(ctx) -> List[Tick]:
    out: List[Tick] = []
    for year in sorted({ctx.day.year, ctx.day.year - 1}):
        text = fsutil.read_text(ctx.paths.log(year))
        if not text:
            continue
        day_ok = True
        for line in text.splitlines():
            h = DAY_HEAD.match(line)
            if h:
                day_ok = _recent(ctx.day, h.group(1), int(h.group(2)), year)
                continue
            m = TODO.match(line)
            if not m or not day_ok:
                continue
            _, box, _, vid, query, rest = m.groups()
            start = 0
            for part in (query or "").split("&"):
                if part.startswith("t="):
                    try:
                        start = int(part[2:].rstrip("s"))
                    except ValueError:
                        pass
            r = RANGE.search(rest)
            end = T.parse_clock(r.group(2)) if r else None
            out.append(Tick(vid, start, end, box in "xX"))
    return out


def _render_item(p) -> str:
    box = "x" if p.done else " "
    tag = f" {C.TAG_PREFIX}{p.tag}" if p.tag else ""
    if p.is_chunk:
        url = urls.video_url(p, p.start)
        pct = round(p.end_s / p.total * 100) if p.total else 100
        return C.LINE_CHUNK.format(
            box=box,
            title=esc(p.title),
            part=p.part,
            parts=p.parts,
            url=url,
            a=T.fmt_clock(p.start),
            b=T.fmt_clock(p.end_s),
            pct=pct,
            tag=tag,
        )
    return C.LINE_WHOLE.format(
        box=box,
        title=esc(p.title),
        url=urls.video_url(p),
        dur=T.fmt_dur(p.dur),
        tag=tag,
    )


def _render_block(ctx) -> List[str]:
    lines: List[str] = []
    pa = urls.play_all(ctx.today.items)
    if pa:
        url, n, dur = pa
        noun = "video" if n == 1 else "videos"
        lines.append(C.LINE_PLAY.format(n=n, noun=noun, dur=T.fmt_dur(dur), url=url))
    lines += [_render_item(p) for p in ctx.today.items if not p.skipped]
    for c in ctx.today.celebrations:
        lines.append(C.LINE_FINISHED.format(title=c["title"], n=c["n"], dur=T.fmt_dur(c["dur"])))
    return lines


def _cleanup(weeks):
    for w in weeks:
        for d in w["days"]:
            d["body"] = [
                l for l in d["body"]
                if not (PLAY.match(l) or ((m := TODO.match(l)) and m.group(2) == " "))
            ]
        w["days"] = [d for d in w["days"] if not _blank(d["body"])]
    weeks[:] = [w for w in weeks if w["days"] or not _blank(w["pre"])]


def write_day(ctx, new_day: bool):
    path = ctx.paths.log(ctx.day.year)
    text = fsutil.read_text(path)
    if text is None:
        text = C.LOG_TITLE.format(year=ctx.day.year) + "\n\n"
    pre, weeks = _parse_doc(text)
    while pre and not pre[-1].strip():
        pre.pop()
    pre.append("")
    if new_day:
        _cleanup(weeks)

    wk_head = C.WEEK_HEADING.format(week=ctx.day.isocalendar()[1])
    day_head = C.DAY_HEADING.format(
        month=C.MONTHS[ctx.day.month - 1],
        day=ctx.day.day,
        ord=T.ordinal(ctx.day.day)[len(str(ctx.day.day)) :],
    )
    block = _render_block(ctx)
    wk = next((w for w in weeks if w["head"] == wk_head), None)
    dy = next((d for d in wk["days"] if d["head"] == day_head), None) if wk else None
    hand = [l for l in (dy["body"] if dy else []) if not is_ours(l)]
    while hand and not hand[0].strip():
        hand.pop(0)
    while hand and not hand[-1].strip():
        hand.pop()

    body = block + hand
    if not body and dy is None:
        fsutil.atomic_write(path, _join_doc(pre, weeks), dry=ctx.dry)
        return
    if wk is None:
        wk = {"head": wk_head, "pre": [""], "days": []}
        weeks.insert(0, wk)
    if dy is None:
        dy = {"head": day_head, "body": []}
        wk["days"].insert(0, dy)
    dy["body"] = body + [""]
    weeks[:] = [w for w in weeks if w["days"] or not _blank(w["pre"])]
    fsutil.atomic_write(path, _join_doc(pre, weeks), dry=ctx.dry)
