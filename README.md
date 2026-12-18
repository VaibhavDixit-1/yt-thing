# YT Scheduler (`yt`)

A zero-friction daily YouTube scheduler for Linux, Termux, and Android (APK).
Instead of staring at dozens of playlists and burning out choosing what to watch, `yt` gives you today's exact next videos—chunked if long, paced by deadlines if urgent, logged as markdown checkboxes, and linked into a single play-all URL.

## Design Principles

- **Minimal user surface**: Paste YouTube links under headings. Optionally add a simple pace (`2/day`, `30m`, or `due 2027-01-15`), `shuffle`, or `days mon,wed`. Everything else (chunking long videos, fair rotation, warm-up ordering, backlog cleanup, URL cleanup) happens automatically.
- **One forgiving syntax**: Both `due 2027-01-15` and `due: 2027-01-15` work. Anything unrecognized warns loudly with a line number—never silent failure.
- **No backlog guilt**: Unchecked items from yesterday disappear automatically on the next day. Ordered playlists simply serve the next unwatched video again.
- **Works offline**: Caches playlist metadata locally; runs cleanly without network.

## Quickstart

Requirements: Python 3.10+ and `yt-dlp` (`pip install yt-dlp`).

```bash
python3 yt.py init        # creates config.md and yt-bookmarks.md with starter examples
# Paste YouTube playlist or video URLs into yt-bookmarks.md
python3 yt.py check       # offline check: validates syntax and explains your schedule
python3 yt.py doctor      # checks yt-dlp, void path, and write permissions
python3 yt.py refresh     # fetches playlist metadata
python3 yt.py             # generates today's list and opens the interactive prompt
```

## Bookmarks Syntax (`yt-bookmarks.md`)

Headings define **areas** (sub-headings inherit parent area settings). Settings before the first link apply to the area; tokens after a link override that line.

```markdown
## Guitar
daily: 2

- [Beginner course](https://www.youtube.com/playlist?list=PLxxxxxxxxxxxx)
- [Theory bits](https://www.youtube.com/playlist?list=PLyyyyyyyyyyyy) shuffle 15m due 2027-01-15

## College
target: 45m
days: mon,wed,fri

- https://www.youtube.com/playlist?list=PLzzzzzzzzzzzz reverse
```

Common line modifiers (any order, `key: value` or `key value`):
- `ordered` (default) | `shuffle`
- `2` or `2/day` (videos per day) | `30m` or `1h` (time target per day)
- `due 2027-01-15` or `by 2027-01-15` (auto-paces to finish on time)
- `days mon,wed,fri` (only active on these weekdays)
- `from 4` (start at video #4; #1–#3 count as watched)
- `reverse` (flip newest-first playlists) | `pause` (skip for now)
- `keep` (default) | `archive` | `loop` (what happens on completion)

## Global Config (`config.md`)

Only the essentials live in `config.md`:

```text
daily_videos: 6
daily_budget: 90m
day_start: 04:00
rest_day:
refresh_hours: 24
on_complete: keep
auto_open: off
prompt: on
```

## Commands

| Command | Purpose |
| :--- | :--- |
| `yt` (no args) | Generate or show today's list, bars, play-all link, and `done>` prompt |
| `done 1 3` / `done all` / `done first N` | Mark items watched (at `done>` prompt, bare `1 3` works too) |
| `skip N` | Skip item `N` for today (returns tomorrow) |
| `undo` | Reverse last `done`, `skip`, `more`, or `easy` (up to 10 steps) |
| `more NAME [N]` | Add `N` extra picks (default 1) from playlist or area (`+ NAME` at prompt) |
| `easy` | Add one short (≤15m) unwatched video |
| `snooze NAME DAYS` | Hide a playlist for `N` days |
| `add [URL] [area] [schedule...]` | Add a playlist/video (prompts interactively if args omitted) |
| `set NAME [tokens...]` | Update scheduling options on an existing playlist (`edit` alias) |
| `pause NAME` / `unpause NAME` | Pause or resume a playlist from the CLI |
| `rm NAME` | Remove a playlist/video from `yt-bookmarks.md` (`remove` alias) |
| `config [KEY [VALUE]]` | View or update global settings in `config.md` |
| `watched URL` | Mark any video watched outside today's plan |
| `reset NAME` | Mark a playlist unwatched again |
| `check` | Validate config/bookmarks offline and explain each playlist in plain English |
| `why` | Explain what each playlist did today and why |
| `status` | Progress bars, time left, ETA, due/behind flags, snoozes |
| `list` / `link` / `open` / `go` | Redraw list / print link / open link / generate + open |
| `regen` / `refresh` | Rebuild remaining unchecked picks / refetch playlists now |
| `init` / `doctor` / `install` / `help` | Setup files / diagnostics / Termux & Linux shortcuts / command list |

Global flags: `--dry`, `--date YYYY-MM-DD`, `--void PATH`, `--no-prompt`, `--source NAME`, `-v`, `-h`/`--help`.

## Running & Building

- **From source**: `python3 yt.py` (or `python3 yt.py install` to link `~/.local/bin/yt` or Termux shortcuts to this repo).
- **Editable / package install**: `pip install -e .` (exposes the `yt` command via `pyproject.toml`).
- **Single-file bundle**: `python3 build.py` compiles `ytlib/` into a single self-contained executable `dist/yt.py` (~38 KB) that you can copy anywhere (e.g. to `void/control/yt/yt.py` on Android/Termux) and run with `python3 yt.py` or `python3 yt.py install`.

## Android App (`android/`)

`android/` is a Jetpack Compose + Chaquopy Android wrapper that reuses the same `ytlib/` scheduling engine directly from the repo root.

- **Today**: Daily scheduled video queue, **Play All**, **Watch** (opens YouTube), **Done**, **Skip**, **+ Easy**, **Undo**, and **Rebuild**.
- **Playlists**: Add via URL or Share directly from the YouTube app (`ACTION_SEND`), set daily pace (`1/day`, `Videos/day`, `Minutes/day`), **Due Date** picker, shuffle, reverse, pause/resume, and `+1 Today`.
- **Settings**: Daily video/minute caps, rest day, and in-app **Update YouTube fetcher** (`yt-dlp` PyPI wheel updater without rebuilding the APK).
- **Build APK**: GitHub Actions (`.github/workflows/build.yml`) builds `yt-thing-debug-apk` on push to `main`, or build locally with:
  ```bash
  cd android && ./gradlew assembleDebug --no-daemon --console=plain
  ```
