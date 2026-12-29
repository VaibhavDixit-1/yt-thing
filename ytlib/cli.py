"""Entry point: flag parsing, context lifecycle, tick sync, and interactive prompt."""
from __future__ import annotations
import datetime as dt
import os
import random
import shlex
import sys
from . import actions
from . import commands
from . import constants as C
from . import fsutil
from . import log
from . import parser
from . import sources
from . import timeutil as T
from .models import DayPlan
from .state import State
from .ui import UI


class _BrokenSource:
    pause = 0.0

    def __init__(self, err: str):
        self.err = err

    def playlist(self, pid: str):
        raise RuntimeError(self.err)

    video = playlist


class Ctx:
    def __init__(
        self,
        paths: fsutil.Paths,
        config,
        state: State,
        source,
        now: dt.datetime,
        day: dt.date,
        rng: random.Random,
        dry: bool = False,
        interactive: bool = False,
        no_prompt: bool = False,
        out=print,
        ask_fn=input,
        verbose: bool = False,
        seed: str | None = None,
    ):
        self.paths = paths
        self.config = config
        self.state = state
        self.source = source
        self.now = now
        self.day = day
        self.rng = rng
        self.seed = seed
        self.dry = dry
        self.interactive = interactive
        self.no_prompt = no_prompt
        self.out = out
        self.ask_fn = ask_fn
        self.verbose = verbose
        self.ui = UI(color=interactive and out is print)

        from .library import Library
        self.lib = Library(self)
        self.today = DayPlan.from_dict(state.data.get("today"))
        self.bookmarks = []
        self.bm_by_key = {}
        self.warnings: list[str] = []
        self.notes: list[str] = []
        self.planned_ids: set[str] = set()
        self.archive_keys: set[str] = set()
        self.log_dirty = False
        self.new_day = False
        self.exit_code = 0

    @property
    def day_iso(self) -> str:
        return self.day.isoformat()

    def can_prompt(self) -> bool:
        return self.interactive and not self.no_prompt

    def ask(self, prompt_text: str) -> str:
        return self.ask_fn(prompt_text)

    def warn(self, msg: str):
        self.warnings.append(msg)

    def note(self, msg: str):
        if msg not in self.notes:
            self.notes.append(msg)

    def debug(self, msg: str):
        if self.verbose:
            self.notes.append("debug: " + msg)

    def say(self, msg: str = ""):
        self.out(msg)

    def set_bookmarks(self, bms):
        self.bookmarks = bms
        self.bm_by_key = {b.key: b for b in bms}

    def reparse_bookmarks(self):
        bms, warns = parser.parse_bookmarks(fsutil.read_text(self.paths.bookmarks), self.config)
        self.set_bookmarks(bms)
        for w in warns:
            if w not in self.warnings:
                self.warnings.append(w)

    def commit(self):
        if self.log_dirty:
            log.write_day(self, self.new_day)
        self.log_dirty = False
        self.new_day = False

        text = fsutil.read_text(self.paths.bookmarks)
        if text is not None and self.bookmarks:
            titles = self.lib.titles_map(self.bookmarks)
            new = parser.render_bookmarks(self.bookmarks, text, titles, self.archive_keys, self.day_iso)
            fsutil.atomic_write(self.paths.bookmarks, new, backup=self.paths.bookmarks_bak, dry=self.dry)
        self.archive_keys.clear()
        if self.bookmarks or self.paths.state.exists():
            self.state.data["today"] = self.today.to_dict()
            self.state.save(self.paths, self.dry)

    def flush_messages(self):
        for w in self.warnings:
            self.out(self.ui.yellow("! " + w))
        for n in self.notes:
            self.out(self.ui.dim(C.SYM_DOT + " " + n))
        if self.dry:
            self.out(self.ui.dim(C.SYM_DOT + " " + C.MSG["dry"]))
        self.warnings, self.notes = [], []


def parse_flags(argv: list[str]) -> tuple[dict, list[str]]:
    flags = {
        "dry": False,
        "date": None,
        "void": None,
        "no_prompt": False,
        "source": None,
        "seed": None,
        "verbose": False,
        "help": False,
    }
    rest, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--dry":
            flags["dry"] = True
        elif a == "--no-prompt":
            flags["no_prompt"] = True
        elif a in ("-v", "--verbose"):
            flags["verbose"] = True
        elif a in ("-h", "--help"):
            flags["help"] = True
        elif a in ("--date", "--void", "--source", "--seed") and i + 1 < len(argv):
            flags[a[2:]] = argv[i + 1]
            i += 1
        else:
            rest.append(a)
        i += 1
    return flags, rest


def build(flags: dict, out=print, ask_fn=input) -> Ctx:
    paths = fsutil.Paths(fsutil.resolve_void(flags["void"]))
    cfg, cfg_warns, cfg_notes = parser.parse_config(fsutil.read_text(paths.config))
    early = list(cfg_warns)

    state = State.load(paths, early.append)
    now = dt.datetime.now()
    if flags["date"]:
        day = T.parse_date(flags["date"])
        if day is None:
            raise SystemExit("bad --date, use YYYY-MM-DD")
        now = dt.datetime.combine(day, dt.time(12, 0))
    else:
        day = T.effective_day(now, cfg.day_start)

    seed = flags["seed"] or os.environ.get("YT_SEED")
    rng = random.Random(int(seed)) if seed else random.Random(day.isoformat())
    interactive = sys.stdin.isatty() and sys.stdout.isatty()

    src_name = flags["source"] or "ytdlp"
    try:
        source = sources.get_source(src_name)
    except Exception as e:
        source = _BrokenSource(str(e))
        early.append(f"source unavailable: {e}")

    ctx = Ctx(
        paths=paths,
        config=cfg,
        state=state,
        source=source,
        now=now,
        day=day,
        rng=rng,
        dry=flags["dry"],
        interactive=interactive,
        no_prompt=flags["no_prompt"],
        out=out,
        ask_fn=ask_fn,
        verbose=flags["verbose"],
        seed=seed,
    )
    ctx.warnings.extend(early)
    for n in cfg_notes:
        ctx.note(n)
    bms, bm_warns = parser.parse_bookmarks(fsutil.read_text(paths.bookmarks), cfg)
    ctx.set_bookmarks(bms)
    ctx.warnings.extend(bm_warns)
    return ctx


def dispatch(ctx: Ctx, parts: list[str]) -> bool:
    raw = parts[0].lower()
    name = commands.ALIASES.get(raw, raw)
    entry = commands.COMMANDS.get(name)
    if entry is None:
        ctx.say(C.MSG["unknown_cmd"].format(cmd=parts[0]))
        return False
    fn = entry[0]
    fn(ctx, parts[1:])
    return True


def prompt_loop(ctx: Ctx):
    while True:
        try:
            line = ctx.ask(C.PROMPT_TEXT).strip()
        except (EOFError, KeyboardInterrupt):
            ctx.say()
            break
        if line.lower() in C.PROMPT_QUIT:
            break
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        if not parts:
            continue
        if all(p.replace(",", "").isdigit() for p in parts):
            parts = ["done"] + parts
        elif parts[0].startswith("+") and len(parts[0]) > 1:
            parts = ["more", parts[0][1:]] + parts[1:]
        dispatch(ctx, parts)
        ctx.commit()
        ctx.flush_messages()


def main(argv: list[str] | None = None, out=print, ask_fn=input) -> int:
    flags, rest = parse_flags(list(sys.argv[1:] if argv is None else argv))
    ctx = build(flags, out=out, ask_fn=ask_fn)
    if flags["help"]:
        cmd = ["help"] + rest
    else:
        cmd = rest if rest else ["run"]

    if cmd[0] not in ("doctor", "install", "help", "check", "init", "config"):
        actions.sync_ticks(ctx)

    ok = dispatch(ctx, cmd)
    if cmd[0] not in ("help", "check", "doctor", "install", "init", "config"):
        ctx.commit()
    ctx.flush_messages()

    if ok and cmd[0] == "run" and ctx.can_prompt() and ctx.config.prompt and ctx.today.items:
        prompt_loop(ctx)

    if not ok:
        return 2
    return ctx.exit_code


def main_exit():
    raise SystemExit(main())
