# Behavioral Specification (`SPEC.md`)

Authoritative specification for `yt-thing` / `yt.py`. Everything not listed here is either an internal default in `constants.py` or explicitly out of scope in [PLAN.md](./PLAN.md).

---

## 1. Design Compromises & Automation

To keep `yt-thing` predictable and low-friction:
1. **Compromised (removed from user surface)**:
   - Manual tuning knobs (`min`, `max`, `chunk`, `chunk_min`, `boost_cap`, `easy_max`, `max_link_ids`, `bars`, `area_tags`, `celebrate`, `features`, `log_format`, `source`) are internal constants, not user config keys.
   - `embed` chunk links (`youtube.com/embed/...`) are removed; all chunk links use `?t=START` on `youtu.be`.
   - The `features` add-on matrix is removed; features live in one unified pipeline so they always respect one another.
2. **Automated (runs invisibly)**:
   - Long-video chunking & resume continuation.
   - Deadline pacing (`due`) & priority ordering.
   - Fair rotation across playlists & areas + warm-up lead ordering.
   - URL normalization, missing title backfill, tick sync from the watchlog, and old unchecked todo cleanup.
3. **Strict Rule**: Unknown tokens or invalid values in `config.md` or `yt-bookmarks.md` **never fail silently**—they emit a line-numbered warning on every run and surface clearly in `yt check`.

---

## 2. Paths & Day Boundary

- **Void root resolution** (first match wins): `--void PATH` flag -> `YT_VOID` env var -> `/storage/emulated/0/Download/space/void` (if exists) -> `~/void`.
- **Control files** (`<void>/control/yt/`): `config.md`, `yt-bookmarks.md`, `state.json` (plus `.bak` backups).
- **Watchlog** (`<void>/records/<YYYY>/<YYYY>-yt-watchlog.md`): year follows the effective day.
- **Day boundary**: A logical day begins at `day_start` (default `04:00`). Running at `01:30` counts as the previous calendar day.

---

## 3. Configuration (`config.md`)

`key: value` lines (`//` starts a comment). Unknown keys emit a warning (`config.md line N: unknown setting '...'`).

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `daily_videos` | `6` | Max total videos per day across all playlists (`0` = unlimited). Alias: `daily_total`. |
| `daily_budget` | `90m` | Target total watch time per day (`0` = unlimited). Alias: `target_total`. |
| `day_start` | `04:00` | Hour:minute when the logical day rolls over (`HH:MM`). |
| `rest_day` | *(blank)* | Weekday with nothing scheduled (`mon`..`sun`), or blank for none. |
| `refresh_hours` | `24` | Hours before cached playlist metadata is refetched. |
| `on_complete` | `keep` | Default completion action: `keep`, `archive`, or `loop`. |
| `auto_open` | `off` | `on` opens the play-all/chunk link automatically after generating. |
| `prompt` | `on` | `on` enters the `done>` prompt when attached to a TTY. |

### Internal Fixed Defaults (not exposed as user knobs)
- Slot tolerance: `min_ratio = 0.70`, `max_ratio = 1.30`.
- Default chunk length (when a playlist has no `target` / `due`): `30m`.
- Minimum chunk size / anti-crumb threshold: `10m` (chunks round down to whole minutes; if remaining tail would be `< 10m`, absorb it into the current chunk).
- Easy video max duration: `15m`.
- Max IDs in one `watch_videos` play-all link: `25`.
- Progress bar width: `10` unicode blocks (`█`/`░`, fallback ASCII if non-UTF8).
- Area `#tags` in log: enabled; completion celebration: enabled; undo stack: `10` operations.

---

## 4. Bookmarks File (`yt-bookmarks.md`)

### Structure & Precedence
- Any Markdown heading (`#`..`######`) defines an **area**. Sub-headings inherit their parent area's settings.
- Links above all headings land in area `inbox`.
- `key: value` lines directly under a heading (before its first link) set defaults for that area (`mode`, `daily`, `target`, `days`, `due`, `on_complete`).
- Tokens after a link override area settings for that line only.
- **Precedence**: `line > sub-heading > parent heading > config.md > built-in defaults`.

### Unified Token Syntax
Tokens may appear in **any order** after the link (or `[Title](url)` / bare `url`). Both `key value` and `key: value` forms are accepted (case-insensitive):

| Token | Accepted Forms | Meaning |
| :--- | :--- | :--- |
| Mode | `ordered`, `shuffle`, `mode: ordered`, `mode: shuffle` | Pick next unwatched in order (default) or random unwatched. |
| Count pace | `2`, `2/day`, `daily: 2`, `daily 2` | Max videos per day for this playlist. |
| Time pace | `30m`, `1h`, `1h30m`, `target: 30m`, `target 30m` | Target watch time per day (`m`/`h` unit required). |
| Deadline | `due 2027-01-15`, `due: 2027-01-15`, `by 2027-01-15`, `by: 2027-01-15` | Auto-boost daily budget to finish by `YYYY-MM-DD`. |
| Weekdays | `days mon,wed,fri`, `days: mon,wed,fri` | Run only on these weekdays (`mon`..`sun`). |
| Start offset | `from 4`, `from: 4` | Start at the Nth video; earlier entries count as watched. |
| Flags | `reverse`, `pause` | `reverse` flips playlist order; `pause` skips this line. |
| Completion | `keep`, `archive`, `loop`, `on_complete: archive` | Action when playlist reaches 0 unwatched videos. |

- Trailing `// comment` or `<!-- comment -->` is ignored during parsing and preserved verbatim on rewrite.
- Any unrecognized token emits `line N: unknown token '...'` and is **never** silently eaten without a warning.
- Duplicate playlist/video IDs emit a warning; the first occurrence wins.

---

## 5. YouTube URL Rules

### Accepted Input Forms
Any standard YouTube link (`youtube.com/watch?v=...`, `youtu.be/...`, `youtube.com/playlist?list=...`, `youtube.com/shorts/...`, `music.youtube.com/...`, extra query parameters like `&si=` or `&pp=`).
- If a URL carries a `list=PL...` parameter, it is treated as that **playlist** (unless `list=` is rejected).
- Otherwise if it carries a video ID, it is treated as a **single video**.

### Rejected Links (with line-numbered warning)
- Auto-generated mixes (`list=RD...`), Watch Later (`list=WL`), Liked Videos (`list=LL`).
- Non-YouTube URLs.

### Canonical Output Formats
- Playlist bookmark: `[Title](https://www.youtube.com/playlist?list=PLAYLIST_ID)`
- Single video bookmark: `[Title](https://youtu.be/VIDEO_ID)`
- Video in playlist (log): `https://youtu.be/VIDEO_ID?list=PLAYLIST_ID` (never `&list=` without `?`)
- Chunk link (log & terminal): `https://youtu.be/VIDEO_ID?list=PLAYLIST_ID&t=START` (or `?t=START` for standalone video; `START` in integer seconds).
- Play-all link: `https://www.youtube.com/watch_videos?video_ids=ID1,ID2,...` (uses `youtube.com`, up to `25` whole un-done/un-skipped videos; excludes chunks because `watch_videos` cannot carry `?t=`).

### Automatic Bookmark Normalization
On commit, if a bookmark's URL wasn't canonical or its title was missing/raw-ID/URL, `yt-bookmarks.md` is atomically rewritten (after writing `yt-bookmarks.md.bak`) to `[Escaped Title](canonical_url)` while preserving indentation, list markers, tokens, and trailing comments. Unfetched lines keep their original text until metadata is available.

---

## 6. Tracking & Candidates

- **Tracked**: Every non-paused link in `yt-bookmarks.md`.
- **Entry resolution**:
  1. Start from cached entries (filtering out unavailable/private/live entries with hidden duration).
  2. Apply `reverse` if set.
  3. Slice from `from N` (`entries[N-1:]`; entries before `N` count toward `watched` progress).
  4. Filter out IDs in `state.watched`.
- **Unknown duration**: Entries fetched via flat playlist extraction with missing/`0` duration are resolved via single-video fetch when picked; if unavailable, marked hidden in cache and skipped.
- **Watched scope**: `state.watched` is keyed by `video_id`. Watching a video marks it done in every playlist that contains it.
- **Wake-up**: If a previously `finished` playlist gains new unwatched videos on refresh, its `finished` flag clears automatically and it re-enters scheduling.

---

## 7. Daily Run & Scheduling Pipeline

### Daily Run Sequence
1. Load `config.md`, `yt-bookmarks.md`, `state.json`.
2. **Sync ticks** from the watchlog (`[x]` boxes update `watched` / `resume`).
3. If `state.today.date == effective_day` and `state.today.items` is non-empty, print today's list and stop (use `regen` to rebuild).
4. Otherwise, clean up prior unchecked `yt`-generated todos in the watchlog, refresh stale active playlists, run the **4-stage scheduler**, write log + state, and print list + bars + links.
5. Note: If all active playlists fail to fetch and have no cache, do **not** lock in an empty day—retry on the next run.

### Stage 1: Day & Bookmark Filtering
- If `rest_day` matches today's weekday, schedule nothing and report `"rest day: nothing scheduled"`.
- Exclude a bookmark today if: `pause` is set, `day <= snooze_until`, today's weekday is not in `days`, or no unwatched candidates remain (excluding IDs already picked or skipped today).

### Stage 2: Pacing Resolution (How `daily`, `target`, and `due` Interact)
Each active bookmark resolves to a `Slot` with `(count_cap, time_target)`:
1. **Default** (no `daily`, `target`, or `due` set): `count_cap = 1`, `time_target = None` (uses `default_chunk = 30m` only if video exceeds `39m`).
2. **Count only** (`daily` set, no `target`, no `due`): `count_cap = daily`, `time_target = None` (chunks only if a single video exceeds `39m`, using `30m` chunks).
3. **Time only** (`target` set, no `daily`): `count_cap = None` (no artificial `1`-video limit!), `time_target = target`.
4. **Both `daily` and `target` set**: `count_cap = daily`, `time_target = target` (stops at whichever bound is hit first).
5. **Deadline (`due YYYY-MM-DD`)**:
   - Count scheduled days from today through `due` inclusive (respecting `days` and `rest_day`, minimum `1`).
   - If `due < today`: warn `"overdue: <title> (due <date>), scheduling as normal"` and treat as normal priority + overdue tier.
   - Else: `needed_per_day = remaining_seconds / scheduled_days_left`.
   - `time_target = max(explicit_target or 0, needed_per_day)`.
   - `count_cap = None` (inherited area `daily` never chokes a deadline).
   - If `daily_budget > 0` and `needed_per_day > daily_budget`: flag `behind: needs X/day` (time target capped at `daily_budget` when global budget is active).

### Stage 3: Priority, Fair Allocation & Chunking
Slots are ordered by `(tier, last_served_playlist, last_served_area, bookmark_order)`:
- **Tier 0**: Overdue or `behind` `due` playlists (earliest `due` first).
- **Tier 1**: On-track `due` playlists (earliest `due` first).
- **Tier 2**: Normal playlists (least recently served playlist first, then least recently served area).

**Candidate Picking & Chunking (`shape_pick`)**:
- `ordered`: Always inspect the **first** unwatched candidate (`candidates[0]`). Never skip ahead.
- `shuffle`: If any candidate has an existing `resume > 0`, pick that in-progress video first so chunks are never abandoned; otherwise draw randomly from candidates not in `taken_ids` (retrying up to 3 times if a pick would exceed `slot.max_t` when the slot already has picks).
- **Chunking decision**:
  - Let `budget = slot.time_target or 30m`, `max_t = int(budget * 1.30)`, `room = max_t - slot.total`.
  - If video `remaining = entry.dur - resume <= room` (or `<= 1.3 * 30m` when `time_target is None` and `slot.picks` is empty): serve whole (or final chunk from `resume` to `None`).
  - Else if `slot.picks` is non-empty and `slot.total >= budget * 0.70`: stop adding to this slot for today.
  - Else (video is too long for remaining room): cut a chunk starting at `resume`:
    - `size = max(10m, (slot.time_target - slot.total) if slot.time_target else 30m)`, rounded down to whole minutes (`60s`).
    - If `remaining - size < 10m`, absorb the crumb (`end = None`, plays to end); else `end = resume + size`.
    - Resume point only advances when the chunk is marked `done`.

**Global Cap Respect (2-Pass Round-Robin)**:
Tracks running totals `used_videos` and `used_seconds` against `daily_videos` and `daily_budget` (where `0` means unlimited; time cap allows the `1.30x` single-pick tolerance on Pass 1 only so a single 35m pick isn't blocked by a 30m cap, and strict `daily_budget` on Pass 2):
- **Pass 1 (Breadth — prevent starvation)**: Iterate slots in priority order; each slot may take **1 pick** if adding it fits `daily_videos` and `daily_budget * 1.30` (the very first pick of the day is always allowed if any candidate exists).
- **Pass 2 (Depth — fulfill `daily` / `target` / `due`)**: Iterate slots in priority order; each slot fills remaining room up to its own `count_cap` and `time_target * 0.70` (min threshold) / `1.30` (max threshold), stopping as soon as global `daily_videos` or `daily_budget` is reached.
- Update `state.last_served[bookmark.key]` and `state.last_served_area[bookmark.area]` **only** for slots that received at least 1 pick today.

### Stage 4: Display Ordering (Warm-up)
- Picks are grouped by playlist in priority order.
- **Warm-up**: Identify the playlist group whose first pick is shortest; move that group to position 0 so today starts with the lowest-friction video.
- Display ordering never changes which videos were selected or trimmed.

---

## 8. Watchlog Format & Sync (`YYYY-yt-watchlog.md`)

Reverse chronological (`## Week <ISO>` newest first, `### <Month> <Day><ord>` newest first):

```markdown
# 2026 YouTube log

## Week 51

### December 15th
[▶ 2 videos · 26m](https://www.youtube.com/watch_videos?video_ids=g0000000001,g0000000002)
- [ ] [Intro](https://youtu.be/g0000000001?list=PLGUITAR) 12m #guitar
- [ ] [Open chords](https://youtu.be/g0000000002?list=PLGUITAR) 14m #guitar
- [ ] [Deep dive · 1/4](https://youtu.be/g0000000004?list=PLGUITAR&t=0) 0:00–30:00 [25%] #guitar
- ✦ Finished: Tiny (2 videos, 10m)
```

### Placement, Cleanup & Sync Rules
- **Placement**: Reuse existing week/day headings if present; else insert new week at top (below title/frontmatter) and new day at top of its week. Generated items sit above any hand-written notes under that day.
- **Cleanup (on new day generation only)**: Remove earlier unchecked `- [ ]` lines matching `yt-thing`'s link format and old `▶` play-all lines. Keep all `- [x]` history, `✦ Finished:` lines, and hand-written notes. Remove emptied day/week headings.
- **Sync**: Scanning the last `30` days of the watchlog on every command:
  - A `- [x]` on a whole video marks `state.watched[vid] = today`.
  - A `- [x]` on a chunk moves `state.resume[vid]` forward to the chunk end (never backward).
  - Unchecking `- [x]` in the file is ignored—use `yt undo` to reverse.

---

## 9. CLI & Interactive Behavior

- **Number stability**: Items `1..N` keep their numbers all day. `done` shows `✓`; `skip` shows `-`.
- **Interactive prompt** (`done>`): Bare numbers (`1 3`) run `done 1 3`; `+ NAME [N]` runs `more NAME [N]`; `q` / `quit` / `exit` / empty line exits.
- **Command Interaction Contracts**:
  - `done 1 3 | done all | done first N`: Marks watched/advances chunk resume, triggers `on_complete` when last candidate finishes, pushes undo snapshot, updates log.
  - `skip N`: Marks pick skipped for today (does NOT mark watched; video returns tomorrow). If another active playlist in the same area was held back by global caps and has a candidate fitting the freed budget, promotes 1 pick from it.
  - `more NAME [N]`: Adds `N` picks (default 1) from matching playlist or least-recently-picked playlist in matching area, using the same `shape_pick` logic (honors `resume`, `taken_ids`, and chunking).
  - `easy`: Picks 1 random unwatched video `<= 15m` (or shortest available) from active (`not paused`, `not snoozed`) playlists, respecting `ordered` head-only rule and `resume` points.
  - `undo`: Reverses the last `done`, `skip`, `more`, or `easy` (10 levels), restoring `state` and re-rendering the log.
  - `regen`: Preserves today's `done` and `skipped` picks, clears remaining unchecked picks, and runs the scheduler into the **remaining** `daily_videos` and `daily_budget`.
  - `check`: Offline validation of `config.md` + `yt-bookmarks.md`; prints warnings and a plain-English summary of every playlist's resolved schedule.
  - `why`: Explains today's plan for every bookmark (why picked, why skipped/filtered, or why trimmed by daily cap).
  - `status`: Per-area progress bars, watched/total, remaining time, 14-day pace ETA, due/behind flags, snoozes, paused, finished.
  - `add [URL] [area] [schedule...]`: Adds a normalized link; prompts interactively for URL/area/schedule when omitted on a TTY.
  - `set NAME [tokens...]` (`edit`): Updates scheduling tokens on a bookmark line (prompts interactively if tokens omitted; `clear` resets to defaults).
  - `pause NAME` / `unpause NAME` / `rm NAME` (`remove`): Pauses, unpauses, or removes a bookmark line with `.bak` backup.
  - `config [KEY [VALUE]]`: Views or validates and updates `config.md` settings from the CLI.
  - **New/edited bookmark onboarding**: When `yt-thing` detects a newly pasted bookmark in `yt-bookmarks.md` with no explicit schedule, it prints what it understands (`ordered · 1/day (default)`) and, on a TTY, offers a one-line prompt to configure it before generating today's list. When an existing line's schedule tokens change, it notes the updated plain-English understanding.
  - `snooze NAME DAYS`, `watched URL`, `reset NAME`, `refresh`, `doctor`, `install`, `init`, `list`, `link`, `open`, `go`, `help [CMD]`.

---

## 10. Resilience & Error Handling

- **Fetch failures**: Each playlist fetches independently (`1s` pause between fetches). On error, fall back to cache and notify; after `3` consecutive fetch errors, stop network calls and use caches for the rest of the run.
- **Corrupt `state.json`**: Automatically restore from `state.json.bak` with a warning; if both fail, start fresh with a warning.
- **Unwritable storage**: Report the exact path/error and exit non-zero.
- **Multi-device sync**: Designed for single-device or file-synced `void/`; state writes are atomic (`temp` + `os.replace`).
