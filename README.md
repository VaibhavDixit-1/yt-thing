# yt-thing

A daily YouTube watch list from your playlists. You paste links once. Each day `yt` shows what to watch: paced to your budget, split if a video is long, ordered so the day starts quick, and with deadlines already accounted for. You don't choose anything.

## Quickstart

Needs Python 3.11+ and `yt-dlp` (`pip install yt-dlp`).

```bash
python3 yt.py init        # writes config.toml and playlists.toml into your data folder
# add playlists to playlists.toml, or: python3 yt.py add URL Guitar 2/day
python3 yt.py check       # validates files and explains each schedule
python3 yt.py doctor      # checks yt-dlp, the data folder, and write access
python3 yt.py             # today's list and the done> prompt
```

The data folder is `--data-dir PATH`, or `YT_DATA_DIR`, or the Android download folder when it exists, otherwise `~/void`. Details in [SPEC.md](./SPEC.md#2-files).

## Adding playlists

```bash
yt add https://www.youtube.com/playlist?list=PLxxxx Guitar 2/day
yt add https://youtu.be/abcdefghijk            # a single video
yt set Guitar 30m shuffle
yt set Guitar due 2027-01-15
```

Or edit `playlists.toml` directly:

```toml
[area.Guitar]
daily = 2
target_minutes = 30

[[playlist]]
url = "https://www.youtube.com/playlist?list=PLxxxx"
area = "Guitar"
due = 2027-01-15
```

Schedule words: `2/day`, `30m`, `1h`, `due DATE`, `days mon,wed`, `from 4`, `shuffle`, `reverse`, `pause`, `archive`, `loop`. Full list in [SPEC.md §5](./SPEC.md#5-schedule-words).

## Daily use

- `yt` shows today's list with a progress bar, the time and video totals, a play-all link, and a per-area bar.
- At `done>`: `1 3` marks items 1 and 3 watched. `+ NAME` adds one more pick from a playlist. `s 2` skips item 2 for today. `undo` reverses the last action. `q` quits.
- Everything is also in the Markdown watchlog, `YYYY-yt-watchlog.md`, as checkboxes. Ticking a box in any editor counts when `yt` next runs.
- Long videos are split into parts with time ranges. Each part has its own checkbox.

## Commands

| Command | What it does |
| :--- | :--- |
| `yt` | Today's list (generates it on first run of the day) |
| `done 1 3` / `done all` / `done first N` | Mark watched |
| `skip N` | Skip item N for today; a same-area playlist may fill the slot |
| `more NAME [N]` | Add N picks from a playlist or area |
| `easy` | Add one video of 15 minutes or less |
| `undo` | Reverse the last done, skip, more, or easy |
| `regen` | Rebuild today's unchecked picks |
| `add`, `set`, `pause`, `unpause`, `rm` | Manage playlists |
| `snooze NAME DAYS` | Hide a playlist for a while |
| `watched URL` / `reset NAME` | Mark a video or a playlist watched or unwatched |
| `status` | Progress, time left, ETA, due dates |
| `why` | Why each playlist did or didn't appear today |
| `check` | Validate files and explain schedules |
| `config [KEY [VALUE]]` | View or change settings |
| `init`, `doctor`, `install`, `refresh`, `help` | Setup and maintenance |

Flags: `--dry`, `--date YYYY-MM-DD`, `--data-dir PATH`, `--seed N`, `--no-prompt`, `-v` (`--source fake` is for the offline tests). Full reference in [SPEC.md §8](./SPEC.md#8-commands).

## Settings

`yt config` shows all settings. The main ones: `daily_videos` (6), `daily_minutes` (90), `day_start` (04:00), `rest_day` (none), `on_complete` (keep). Details in [SPEC.md §3](./SPEC.md#3-configtoml).

## Build a single file

`python3 build.py` writes `dist/yt.py`, a self-contained script you can copy to a phone or another machine.

## Android

The Android app in `android/` is a separate front end over the same engine. It is not up to date with the file format changes yet, so do not rely on it until the bridge is updated.
