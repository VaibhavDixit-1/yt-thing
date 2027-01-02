"""Paths, defaults, tuning constants, symbols, and messages."""
from __future__ import annotations

# ----------------------------------------------------------------- Paths
DATA_DIR_ENV = "YT_DATA_DIR"
ANDROID_DATA_DIR = "/storage/emulated/0/Download/space/void"
LINUX_DATA_DIR = "~/void"
CONFIG_FILE = "config.toml"
PLAYLISTS_FILE = "playlists.toml"
PLAYLISTS_BAK = "playlists.toml.bak"
STATE_FILE = "state.json"
STATE_BAK = "state.json.bak"
WATCHLOG_FILE = "{year}-yt-watchlog.md"
ENTRY_SCRIPT = "yt.py"

SHORTCUT_FG = "yt"
SHORTCUT_BG = "yt-go"
SHORTCUT_DIR_TERMUX = "~/.shortcuts"
SHORTCUT_BG_DIR_TERMUX = "~/.shortcuts/tasks"
SHORTCUT_DIR_LINUX = "~/.local/bin"

# -------------------------------------------------------- config.toml
CONFIG_DEFAULTS = {
    "daily_videos": 6,
    "daily_minutes": 90,
    "day_start": "04:00",
    "rest_day": "",
    "refresh_hours": 24,
    "on_complete": "keep",
    "auto_open": False,
    "prompt": True,
}

CONFIG_HELP = {
    "daily_videos": "max total videos per day across all playlists (0 = unlimited)",
    "daily_minutes": "target total watch time per day in minutes (0 = unlimited)",
    "day_start": "time the logical day rolls over (HH:MM); 1am counts as yesterday",
    "rest_day": "weekday with nothing scheduled (mon..sun), blank for none",
    "refresh_hours": "hours before cached playlist data is refetched",
    "on_complete": "when a playlist finishes: keep, archive (paused), or loop",
    "auto_open": "open the play-all/chunk link automatically after generating",
    "prompt": "show the interactive done> prompt on a terminal",
}

# ------------------------------------------------- playlists.toml keys
INBOX_AREA = "inbox"
AREA_KEYS = ("mode", "daily", "target_minutes", "days", "due", "on_complete")
ENTRY_KEYS = ("url", "title", "area", "paused") + AREA_KEYS + ("from", "reverse")
# Keys `yt set` replaces. `paused` is kept on purpose.
CLEARABLE = AREA_KEYS + ("from", "reverse")

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ON_COMPLETE_VALUES = ("keep", "archive", "loop")
MODE_VALUES = ("ordered", "shuffle")

# ------------------------------------------------ internal tuning
DEFAULT_CHUNK_SEC = 30 * 60
CHUNK_MIN_SEC = 10 * 60
CHUNK_ROUND_SEC = 60
EASY_MAX_SEC = 15 * 60
MAX_LINK_IDS = 25
SHUFFLE_REDRAWS = 3
HISTORY_MAX = 10
APPLIED_KEEP_DAYS = 60
TICK_WINDOW_DAYS = 30
FETCH_PAUSE = 1.0
FETCH_MAX_ERRORS = 3
HIDDEN_DUR = -1

PRIVATE_TITLES = ("[Private video]", "[Deleted video]")
PRIVATE_AVAILABILITY = ("private", "needs_auth", "premium_only", "subscriber_only")

# ------------------------------------------------ symbols & formats
SYM_DONE = "✓"
SYM_SKIP = "-"
SYM_DOT = "·"
SYM_RANGE = "–"
BAR_FULL = "█"
BAR_EMPTY = "░"
BAR_WIDTH = 10

URL_VIDEO = "https://youtu.be/{id}"
URL_PLAYLIST = "https://www.youtube.com/playlist?list={id}"
URL_WATCH_VIDEOS = "https://www.youtube.com/watch_videos?video_ids={ids}"

LOG_TITLE = "# {year} YouTube log"
WEEK_HEADING = "## Week {week}"
DAY_HEADING = "### {month} {day}{ord}"
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
LINE_WHOLE = "- [{box}] [{title}]({url}) {dur}{tag}"
LINE_CHUNK = "- [{box}] [{title} · {part}/{parts}]({url}) {a}–{b} [{pct}%]{tag}"
LINE_PLAY = "[▶ {n} {noun} · {dur}]({url})"
LINE_FINISHED = "- ✦ Finished: {title} ({n} videos, {dur})"
TAG_PREFIX = "#"

# Machine marker at the end of every generated watchlog line: <!--yt {"v":...,"s":...,"e":...} -->
MARK_OPEN = "<!--yt "
MARK_CLOSE = " -->"
PLAY_PREFIX = "[▶ "
FINISHED_PREFIX = "- ✦ Finished:"

PROMPT_TEXT = "done> "
PROMPT_QUIT = ("", "q", "quit", "exit")

# ------------------------------------------------ messages
MSG = {
    "today_head": "TODAY {bar} {pct}%  {done} of {total}",
    "rest_day": "rest day: nothing scheduled",
    "nothing": "nothing to watch today",
    "finished": "{title} {bar} 100%  ✦ finished: {n} videos · {dur} · {days} days",
    "offline": "offline: using cache for {title}",
    "fetch_stop": "{n} fetch errors in a row, using caches only",
    "no_cache": "no data for {title} yet (fetch failed)",
    "overdue": "overdue: {title} (due {due}), scheduling as normal",
    "behind": "behind: {title} needs {need}/day",
    "bad_number": "no item numbered {n}",
    "already_done": "{n} already done or skipped",
    "skipped_item": "skipped {n}: {title}",
    "undone": "undid {op}",
    "nothing_undo": "nothing to undo",
    "no_match": "no playlist matches '{q}'",
    "choose": "several match, pick a number:",
    "need_tty": "several match; run again with a more exact name",
    "more_none": "nothing left to add from {title}",
    "easy_none": "nothing short enough to pick",
    "added_line": "added to {area}: {title}",
    "marked_watched": "marked watched: {title}",
    "reset_done": "reset {title}",
    "snoozed": "{title} hidden until {date}",
    "no_link": "no link: nothing left to watch",
    "unknown_cmd": "unknown command '{cmd}'. run: yt help",
    "usage": "usage: {text}",
    "installed": "wrote {path}",
    "state_corrupt": "state.json unreadable, started fresh (backup: {bak})",
    "state_restored": "state.json unreadable, restored from backup",
    "dry": "dry run: nothing written",
    "no_bookmarks": "no playlists tracked yet. run: yt init  (or: yt add URL)",
    "init_exists": "kept existing {path}",
    "init_wrote": "wrote {path}",
    "empty_list": "{title}: no usable videos ({hidden} hidden as private or unavailable)",
    "all_watched": "{title}: all {n} videos watched",
    "fetch_err": "{title}: fetch failed ({err})",
    "refreshed": "{title}: {n} videos, {hidden} hidden",
}
