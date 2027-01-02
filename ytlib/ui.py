"""Terminal rendering, ANSI styling (TTY-only), progress bars, and plain-English explainers."""
from __future__ import annotations
import os
from typing import List
from . import constants as C
from . import scheduler
from . import timeutil as T
from . import urls


class UI:
    def __init__(self, color: bool = False):
        self.color = color and not os.environ.get("NO_COLOR")

    def _s(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color else text

    def bold(self, text: str) -> str:
        return self._s("1", text)

    def dim(self, text: str) -> str:
        return self._s("2", text)

    def green(self, text: str) -> str:
        return self._s("32", text)

    def yellow(self, text: str) -> str:
        return self._s("33", text)

    def cyan(self, text: str) -> str:
        return self._s("36", text)

    def red(self, text: str) -> str:
        return self._s("31", text)

    def bar(self, frac: float, width: int = C.BAR_WIDTH) -> str:
        frac = max(0.0, min(1.0, frac))
        n = int(round(frac * width))
        return "[" + C.BAR_FULL * n + C.BAR_EMPTY * (width - n) + "]"

    def pct(self, frac: float) -> int:
        return int(round(max(0.0, min(1.0, frac)) * 100))

    def label(self, p) -> str:
        if p.is_chunk:
            return (
                f"{p.title} {C.SYM_DOT} part {p.part}/{p.parts} {C.SYM_DOT} "
                f"{T.fmt_clock(p.start)}{C.SYM_RANGE}{T.fmt_clock(p.end_s)} {C.SYM_DOT} {p.area}"
            )
        return f"{p.title} {C.SYM_DOT} {T.fmt_dur(p.dur)} {C.SYM_DOT} {p.area}"

    def area_progress(self, ctx, area: str) -> float:
        w = t = 0
        for bm in ctx.bookmarks:
            if bm.area == area and not bm.pause:
                a, b = ctx.lib.progress(bm)
                w, t = w + a, t + b
        return w / t if t else 0.0

    def list_lines(self, ctx) -> List[str]:
        items = ctx.today.items
        if not items:
            return [C.MSG["nothing"]]
        live = [p for p in items if not p.skipped]
        total = sum(p.dur for p in live)
        done = sum(p.dur for p in live if p.done)
        frac = done / total if total else 0.0
        head = C.MSG["today_head"].format(
            bar=self.bar(frac),
            pct=self.pct(frac),
            done=T.fmt_dur(done),
            total=T.fmt_dur(total),
        )
        out = [self.bold(head)]
        for i, p in enumerate(items, 1):
            if p.done:
                mark = self.green(C.SYM_DONE)
                txt = self.dim(self.label(p))
            elif p.skipped:
                mark = self.dim(C.SYM_SKIP)
                txt = self.dim(self.label(p))
            else:
                mark = " "
                txt = self.label(p)
            reason = f"  {self.dim(p.reason)}" if p.reason else ""
            out.append(f"{self.bold(str(i))} {mark} {txt}{reason}")

        budget_str = (
            f"{T.fmt_dur(total)}/{T.fmt_dur(ctx.config.daily_budget)}"
            if ctx.config.daily_budget > 0
            else T.fmt_dur(total)
        )
        vid_str = (
            f"{len(live)}/{ctx.config.daily_videos} videos"
            if ctx.config.daily_videos > 0
            else f"{len(live)} videos"
        )
        held = ctx.today.held_back
        footer_parts = [budget_str, vid_str]
        if held:
            reasons: list[str] = []
            for h in held:
                reason = h.get("reason") or "held back"
                if reason not in reasons:
                    reasons.append(reason)
            footer_parts.append(f"{len(held)} held back ({', '.join(reasons)})")
        out.append(self.dim(", ".join(footer_parts)))

        areas: List[str] = []
        for p in live:
            if p.area not in areas:
                areas.append(p.area)
        if areas:
            bar_parts = []
            for a in areas:
                frac = self.area_progress(ctx, a)
                bar_parts.append(f"{a} {self.bar(frac)} {self.pct(frac)}%")
            out.append(self.dim("   ".join(bar_parts)))

        for i, p in enumerate(items, 1):
            if p.is_chunk and not p.done and not p.skipped:
                out.append(f"{i} {self.cyan(urls.video_url(p, p.start))}")

        pa = urls.play_all(items)
        if pa:
            out.append(self.cyan(pa[0]))
        return out

    def describe_schedule(self, bm, ctx) -> str:
        """Concise plain-English summary of how yt understands a bookmark's schedule."""
        parts = [bm.mode]
        if bm.due is not None:
            if bm.due < ctx.day:
                parts.append(f"overdue ({bm.due.isoformat()})")
            else:
                days_left, _, need, _ = scheduler.due_pace(bm, ctx)
                remaining = ctx.lib.remaining_sec(bm)
                if remaining > 0:
                    parts.append(f"due {bm.due.isoformat()} (needs ~{T.fmt_dur(need)}/day, {days_left}d left)")
                else:
                    parts.append(f"due {bm.due.isoformat()} ({days_left}d left)")
        elif bm.target is not None and bm.daily is not None:
            parts.append(f"up to {bm.daily}/day & ~{T.fmt_dur(bm.target)}")
        elif bm.target is not None:
            parts.append(f"~{T.fmt_dur(bm.target)}/day")
        elif bm.daily is not None:
            parts.append(f"{bm.daily}/day")
        else:
            parts.append("1/day (default)")

        if bm.days:
            parts.append(f"days: {','.join(bm.days)}")
        if bm.from_n:
            parts.append(f"from #{bm.from_n}")
        if bm.reverse:
            parts.append("reversed")
        if bm.on_complete != ctx.config.on_complete:
            parts.append(f"on_complete: {bm.on_complete}")
        if bm.pause:
            parts.append("paused")
        return f" {C.SYM_DOT} ".join(parts)
