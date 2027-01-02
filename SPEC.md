# SPEC

Source of truth for what `yt` does. If code and this file disagree, fix one of them in the same change.

## 1. Goal

Show today's watch list from your playlists, already paced, without you choosing anything. Nothing builds up as guilt: unchecked items from yesterday are dropped, and each day is computed fresh from what is still unwatched.

## 2. Files

All files live in one data folder. Resolution order: `--data-dir PATH`, `YT_DATA_DIR`, the Android folder (`/storage/emulated/0/Download/space/void`) if it exists, otherwise `~/void`.

| File | Written by | Purpose |
| :--- | :--- | :--- |
| `config.toml` | `init`, `config` | Global settings |
| `playlists.toml` | `init`, `add`, `set`, `pause`, `unpause`, `rm`, and automatic title and archive updates | Tracked playlists and per-area defaults |
| `state.json` | every run | Watched, resume, cache, and history. Backup: `state.json.bak` |
| `playlists.toml.bak` | every change to `playlists.toml` | Previous version |
| `YYYY-yt-watchlog.md` | every run | Markdown checklist for the day. Hand-written lines are kept |

All writes go to a temp file and then an atomic rename. Corrupt `state.json` falls back to the backup. A TOML syntax error stops the run with the file name and line, and exit code 2.

## 3. `config.toml`

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `daily_videos` | `6` | Maximum videos per day across all playlists. `0` = unlimited |
| `daily_minutes` | `90` | Target watch time per day in minutes. `0` = unlimited. Accepts `2h` on the CLI |
| `day_start` | `"04:00"` | When the logical day rolls over. Earlier times count as the previous day |
| `rest_day` | `""` | Weekday with nothing scheduled (`mon`..`sun`), or blank |
| `refresh_hours` | `24` | Age before cached playlist data is refetched |
| `on_complete` | `"keep"` | Default when a playlist finishes: `keep`, `archive` (paused), or `loop` (reset) |
| `auto_open` | `false` | Open the play-all link after generating |
| `prompt` | `true` | Show the `done>` prompt in a terminal |

Unknown keys and bad values are warnings with the key name. The run still works with defaults for the bad key.

## 4. `playlists.toml`

```toml
[area.Guitar]            # defaults for every playlist in this area
mode = "ordered"
daily = 2
target_minutes = 30

[[playlist]]
url = "https://www.youtube.com/playlist?list=PLxxxx"
title = "Beginner course"    # filled in automatically when missing
area = "Guitar"
due = 2027-01-15
days = ["mon", "wed", "fri"]
from = 4                     # start at video #4; #1 to #3 count as watched
reverse = false
paused = false
on_complete = "loop"
```

Entry keys: `url` (required), `title`, `area` (default `inbox`), `paused`, `mode`, `daily`, `target_minutes`, `days`, `due`, `on_complete`, `from`, `reverse`.
Area keys: `mode`, `daily`, `target_minutes`, `days`, `due`, `on_complete`.

Resolution for each setting: playlist entry, then area table, then `config.toml`, then built-in default. Built-in defaults: `mode = "ordered"`, no count or time target, no due date, every day allowed.

Rules:
- Links accept `youtu.be`, `youtube.com/watch`, `/shorts/`, `/embed/`, `/live/`, `music.youtube.com`, and `/playlist?list=`. Mixes (`RD…`), Watch Later (`WL`), Liked (`LL`), and channel pages are rejected with a reason.
- A duplicate playlist or video id is skipped with a warning. The first occurrence wins.
- An entry with an invalid URL or value is skipped, with a warning that names the playlist number.
- Unknown keys are warnings, and the entry is still used.
- `yt set` replaces the scheduling keys (`mode`, `daily`, `target_minutes`, `days`, `due`, `on_complete`, `from`, `reverse`) and keeps `paused`. `set NAME clear` removes them all.

## 5. Schedule words

Used by `add`, `set`, and the interactive prompts. Both `key=value` and `key value` work where a value is needed.

| Word | Sets |
| :--- | :--- |
| `2/day` or `2` | `daily = 2` |
| `30m`, `1h`, `1h30m` | `target_minutes` (whole minutes, at least 1) |
| `due 2027-01-15` or `by 2027-01-15` | `due` |
| `days mon,wed,fri` | `days` |
| `from 4` | `from` |
| `shuffle` / `ordered` | `mode` |
| `keep` / `archive` / `loop` | `on_complete` |
| `reverse` | `reverse = true` |
| `pause` / `unpause` | `paused` |
| `clear` | resets scheduling to defaults (`set` only) |

Any other word is an error that names the word. Nothing is silently ignored.

## 6. Daily scheduling

For each run on a logical day (`day_start` applied):

1. **Filter.** Drop paused playlists, snoozed playlists, playlists not active on this weekday, and everything on the rest day.
2. **Candidates.** For each playlist, the unwatched videos after `from`. In `reverse` mode the order is flipped. Hidden and private entries are skipped.
3. **Slots and tiers.**
   - Tier 0: overdue due dates, or due dates that can't be met at the current pace. Allocated first.
   - Tier 1: due dates that are on track. Allocated next. Pace = remaining time ÷ days left (one day of slack, minimum one day).
   - Tier 2: everything else, with its own `daily` and `target_minutes`.
4. **Allocate.** Three passes under `daily_videos` and `daily_minutes`:
   - A: tiers 0 and 1 fill their own targets first.
   - B: tier 2 gets one pick each, in rotation order, so no playlist starves.
   - C: tier 2 gets its remaining count or time.
   Rotation order: least recently served playlist first, then area.
5. **Chunking.** A video longer than the slot budget is split into parts. Each part is a range with `start` and `end`. The part size is rounded down to whole minutes and is at least 10 minutes. A tail shorter than 10 minutes is merged into the previous part. The first pick of an empty slot may exceed the budget when that avoids a short crumb (a 40-minute video is served whole when the budget is 30 minutes).
6. **Order.** Picks are grouped by playlist. Within each tier, the group with the shortest first item comes first, so the day starts with something quick.
7. **Footer.** Shows total time against budget, videos against cap, and how many playlists got no pick because a cap stopped allocation, with the cap reason in parentheses (`capped by daily_videos`, `capped by daily_budget`). A playlist that received some picks but not its full target is not counted here. Playlists filtered out before allocation (`rest day`, `snoozed`, `paused`, `days filter`) are not counted either; `why` gives the reason for every playlist.

`shuffle` picks a random unwatched video per slot. The random seed is the date plus the playlist id, so the same day always gives the same picks. `--seed` or `YT_SEED` overrides it.

A playlist with no schedule keys gets one video per day.

## 7. Watchlog

`YYYY-yt-watchlog.md`, one file per year. Sections: year title, `## Week N`, `### Month Day`.

- The first run of a day writes a `[▶ N videos · dur](…)` play-all link, then the items.
- A whole video: `- [ ] [Title](https://youtu.be/ID?list=PL…) 12m #tag <!--yt {"v":"ID","s":0,"e":null} -->`.
- A chunk: `- [ ] [Title · 2/4](…&t=1800) 30:00–1:00:00 [50%] #tag <!--yt {"v":"ID","s":1800,"e":3600} -->`.
- `<!--yt {…} -->` is the machine marker. Sync reads only lines that start with `- [` and contain a marker. Hand-written lines are never changed.
- On the first run of a new day, unchecked generated lines and the old play-all link are removed. Checked lines and hand-written lines stay.
- A checked line marks a whole video watched. A checked chunk advances the resume point. Unchecking has no effect; use `undo`.
- Only days within 30 days are read for sync, so old files are not rescanned.

## 8. Commands

Every command is available at the `done>` prompt without `yt`. Bare numbers mean `done`, `+ NAME` means `more`, and `s N` means `skip`.

**Daily**
- `run` (default): generate or show today's list, show the footer, and open the prompt.
- `list`, `link`, `open`, `go`: redraw, print the play-all link, open it, or generate and open.
- `done N…` / `done all` / `done first N`: mark picks watched. A chunk advances its resume point.
- `skip N`: drop an item for today. It is not offered again today. A same-area playlist with nothing today may be promoted into the freed slot. Promotion is same-area only: a playlist from another area is never pulled into the slot, so area balance and the caps stand; if no same-area playlist fits, the slot stays empty.
- `more NAME [N]`: add picks from a playlist or area. Ignores caps for the day but still avoids duplicates. For an area with several playlists it picks the one least recently picked.
- `easy`: add one video of 15 minutes or less. For an ordered playlist only its next unwatched video is considered, so it never jumps ahead in a course; when no candidate is short, the shortest available one is added.
- `regen`: rebuild the unchecked picks, keeping done and skipped ones.
- `undo`: reverse the last `done`, `skip`, `more`, or `easy`. Up to 10 steps.

`more` and `easy` are explicit requests, so they can add from a playlist that is off-day by `days` or the `rest_day` filter; they still skip paused and snoozed playlists and avoid duplicates.

**Library**
- `add [URL] [area] [schedule…]`: add a playlist or video. Without arguments, prompts for the URL, area, and schedule.
- `set NAME [schedule…]` / `set NAME clear`: replace scheduling for one playlist. Prompts if no words are given.
- `pause NAME`, `unpause NAME`, `rm NAME` (asks first on a terminal).
- `snooze NAME DAYS`: hide a playlist for N days.
- `watched URL`: mark one video watched, for example one seen outside yt.
- `reset NAME`: mark a playlist unwatched again and clear its resume points.
- `refresh`: refetch all active playlists now.

**Inspect**
- `check`: validate both TOML files and show each playlist's schedule in plain English. Exit 2 if any warning.
- `why`: for each playlist, why it did or did not appear today. It does not generate the list; before the first `run` of a day it says `not generated yet` and never relabels a previous day's stored picks as today's.
- `status`: progress bar, time left, ETA, due dates, and overdue or behind flags.

**Setup**
- `init`: write starter `config.toml` and `playlists.toml`. Never overwrites.
- `config [KEY [VALUE]]`: show or change a setting.
- `doctor`: data folder, file presence, write access, `yt-dlp` availability, and cache state.
- `install`: write launcher shortcuts (Linux `~/.local/bin/yt`; Termux `~/.shortcuts`).
- `help [COMMAND]`.

Global flags: `--data-dir PATH`, `--date YYYY-MM-DD`, `--source NAME`, `--seed N`, `--no-prompt`, `--dry` (writes nothing), `-v`, `-h`.

## 9. Playlist data and offline use

- Playlist metadata is cached in `state.json` with a fetch time and the list of videos.
- A cache older than `refresh_hours` is refetched on the next run that needs it.
- If a fetch fails, the cached copy is used and the footer says `offline: using cache for …`.
- After three consecutive fetch errors in one run, no more fetches are attempted in that run. A successful fetch resets the error count.
- Fetches happen one at a time, with a short pause between them.
- A playlist with no cache and a failed fetch is skipped with a note.
- Private and unavailable videos are counted as hidden and never scheduled.

## 10. Validation and exit codes

- Exit 0: success.
- Exit 2: a warning in `check`, an unknown command, or a TOML syntax error.
- Warnings always name the file and the entry (`playlists.toml playlist #3: invalid date '2027-99-99'`).

## 11. Out of scope

- Chapter-based chunk boundaries.
- Multi-day or weekly planning. `yt` plans today only.
- Editing inside the Android UI beyond the features listed in the README.
- A TUI or GUI on desktop.

## 12. Decision notes

Settled interpretations where the tests and the wording could otherwise disagree.

- **Skip promotion stays inside the skipped item's area.** The filler must be another playlist in the same area that got no pick today. The `test_skip_more_and_easy` failure was a bad TOML migration: the old Markdown fixture placed `PLSHORT` under the Guitar heading, while the TOML copy omitted `area` (so it defaulted to `inbox`). The code matched this section; the fixture was corrected to `area = "Guitar"`.
- **The footer summarizes caps; `why` explains filters.** The footer shows totals and cap-held count/reason. Rest-day, snoozed, paused, and weekday-filtered playlists are explained by `why`, not counted as cap-held.
- **`easy` prefers a short next item but always adds something when the pool is non-empty.** When every next candidate is over 15 minutes it adds the shortest one rather than failing.
