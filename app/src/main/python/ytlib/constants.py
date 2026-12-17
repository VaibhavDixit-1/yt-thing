"""Single source of truth for paths, defaults, internal tuning constants, and messages."""
from __future__ import annotations

# ====================================================================== PATHS
VOID_ENV = "YT_VOID"
VOID_ANDROID = "/storage/emulated/0/Download/space/void"
VOID_LINUX = "~/void"
CONTROL_DIR = "control/yt"
CONFIG_FILE = "config.md"
BOOKMARKS_FILE = "yt-bookmarks.md"
BOOKMARKS_BAK = "yt-bookmarks.md.bak"
STATE_FILE = "state.json"
STATE_BAK = "state.json.bak"
LOG_DIR = "records/{year}"
LOG_FILE = "{year}-yt-watchlog.md"
ENTRY_SCRIPT = "yt.py"

SHORTCUT_FG = "yt"
SHORTCUT_BG = "yt-go"
SHORTCUT_DIR_TERMUX = "~/.shortcuts"
SHORTCUT_BG_DIR_TERMUX = "~/.shortcuts/tasks"
SHORTCUT_DIR_LINUX = "~/.local/bin"

# ============================================================ CONFIG DEFAULTS
CONFIG_DEFAULTS = {
    "daily_videos": 6,
    "daily_budget": "90m",
    "day_start": "04:00",
    "rest_day": "",
    "refresh_hours": 24,
    "on_complete": "keep",
    "auto_open": "off",
    "prompt": "on",
}

CONFIG_ALIASES = {
    "daily_total": "daily_videos",
    "target_total": "daily_budget",
}

LEGACY_CONFIG_KEYS = (
    "min",
    "max",
    "chunk_min",
    "boost_cap",
    "max_link_ids",
    "chunk_link",
    "bars",
    "area_tags",
    "celebrate",
    "log_format",
    "source",
    "features",
    "easy_max",
)

LEGACY_BOOKMARK_KEYS = ("chunk", "min", "max")

CONFIG_HELP = {
    "daily_videos": "max total videos per day across all playlists (0 = unlimited)",
    "daily_budget": "target total watch time per day, e.g. 90m or 2h (0 = unlimited)",
    "day_start": "time the logical day rolls over (HH:MM); 1am counts as yesterday",
    "rest_day": "weekday with nothing scheduled (mon..sun), blank for none",
    "refresh_hours": "hours before cached playlist data is refetched",
    "on_complete": "when a playlist finishes: keep, archive (under ## Done), or loop",
    "auto_open": "open the play-all/chunk link automatically after generating (on/off)",
    "prompt": "show the interactive done> prompt on a terminal (on/off)",
}

# =================================================== INTERNAL TUNING CONSTANTS
MIN_RATIO = 0.70
MAX_RATIO = 1.30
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
INBOX_AREA = "inbox"

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ON_COMPLETE_VALUES = ("keep", "archive", "loop")
MODE_VALUES = ("ordered", "shuffle")
AREA_KEYS = ("mode", "daily", "target", "days", "due", "on_complete")

PRIVATE_TITLES = ("[Private video]", "[Deleted video]")
PRIVATE_AVAILABILITY = ("private", "needs_auth", "premium_only", "subscriber_only")

# ============================================================ SYMBOLS & FORMATS
SYM_PLAY = "▶"
SYM_DONE = "✓"
SYM_SKIP = "-"
SYM_STAR = "✦"
SYM_DOT = "·"
SYM_RANGE = "–"
BAR_FULL = "█"
BAR_EMPTY = "░"
BAR_FULL_ASCII = "#"
BAR_EMPTY_ASCII = "-"
BAR_WIDTH = 10

URL_VIDEO = "https://youtu.be/{id}"
URL_PLAYLIST = "https://www.youtube.com/playlist?list={id}"
URL_WATCH_VIDEOS = "https://www.youtube.com/watch_videos?video_ids={ids}"

LOG_TITLE = "# {year} YouTube log"
WEEK_HEADING = "## Week {week}"
DAY_HEADING = "### {month} {day}{ord}"
DONE_HEADING = "## Done"
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
LINE_WHOLE = "- [{box}] [{title}]({url}) {dur}{tag}"
LINE_CHUNK = "- [{box}] [{title} · {part}/{parts}]({url}) {a}–{b} [{pct}%]{tag}"
LINE_PLAY = "[▶ {n} {noun} · {dur}]({url})"
LINE_FINISHED = "- ✦ Finished: {title} ({n} videos, {dur})"
ARCHIVE_COMMENT = "<!-- finished {date} -->"
TAG_PREFIX = "#"

PROMPT_TEXT = "done> "
PROMPT_QUIT = ("", "q", "quit", "exit")

# =================================================================== MESSAGES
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
    "no_bookmarks": "no playlists tracked yet. run: python3 yt.py init  (or: yt add URL)",
    "init_exists": "kept existing {path}",
    "init_wrote": "wrote {path}",
    "empty_list": "{title}: no usable videos ({hidden} hidden as private or unavailable)",
    "all_watched": "{title}: all {n} videos watched",
    "fetch_err": "{title}: fetch failed ({err})",
    "refreshed": "{title}: {n} videos, {hidden} hidden",
}
