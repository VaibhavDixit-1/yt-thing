# Architecture (`ARCHITECTURE.md`)

Technical design and refined directory layout for `yt` v2. Prioritizes explicit dataflow, minimal indirection, and zero external dependencies beyond Python stdlib and `yt-dlp`.

---

## 1. Refined Repository Tree

Consolidating the split `yt/` + `yt-scheduler/` prototype into a clean root package:

```text
yt-thing/
├── AGENTS.md               # Agent rules and doc map
├── README.md               # User overview, quickstart, cheatsheet
├── SPEC.md                 # Authoritative behavioral specification
├── ARCHITECTURE.md         # This file: tree, models, pipeline, boundaries
├── PLAN.md                 # Refactor plan, test matrix, deferred scope
├── pyproject.toml          # PEP 621 package metadata, yt CLI entry point, pytest config
├── yt.py                   # Thin executable entry point (calls ytlib.cli.main)
├── build.py                # Bundles ytlib/ into single standalone executable dist/yt.py
├── ytlib/
│   ├── __init__.py
│   ├── constants.py        # All defaults, paths, symbols, format strings, messages
│   ├── models.py           # Pure dataclasses: Config, Bookmark, Entry, Pick, Slot, DayPlan
│   ├── timeutil.py         # Duration, clock, date, weekday, effective_day helpers
│   ├── fsutil.py           # Atomic write (temp + os.replace) with .bak rotation
│   ├── urls.py             # YouTube URL parsing, validation, canonical formatting
│   ├── parser.py           # Unified config.md & yt-bookmarks.md parser + normalizer/writer
│   ├── state.py            # state.json load/save/migrate + undo history
│   ├── sources/
│   │   ├── __init__.py
│   │   ├── base.py         # Source protocol (playlist, video)
│   │   ├── ytdlp.py        # yt-dlp Python API / CLI fallback + flat extraction
│   │   └── fake.py         # Deterministic JSON fixture source for offline tests
│   ├── library.py          # Cache freshness, offline fallback, candidate resolution
│   ├── scheduler.py        # Explicit 4-stage pipeline (filter -> budget -> allocate -> order)
│   ├── log.py              # Reverse-chronological markdown watchlog reader/writer/sync
│   ├── actions.py          # Shared state mutations (done, skip, more, easy, undo, complete)
│   ├── ui.py               # Terminal rendering, progress bars, plain-English explanations
│   ├── commands.py         # All CLI commands (run, check, why, status, add, set, config, ...)
│   └── cli.py              # Flag parsing, Context wiring, tick sync, prompt loop
├── android/                # Native Android APK wrapper (Jetpack Compose + Chaquopy)
│   ├── build.gradle        # AGP 8.4.2, Kotlin 1.9.24, Chaquopy 17.2.0
│   ├── settings.gradle
│   └── app/
│       ├── build.gradle    # Pulls ../../ytlib via chaquopy.sourceSets (no duplicate ytlib)
│       └── src/main/
│           ├── AndroidManifest.xml
│           ├── java/com/ytthing/app/MainActivity.kt  # Compose UI + ACTION_SEND share receiver
│           └── python/app_bridge.py                  # Thread-safe JSON bridge to ytlib
└── tests/
    ├── fixtures/
    │   ├── fake.json
    │   └── fake_fail.json
    ├── test_parser.py      # Unified syntax, loud errors, URL normalization
    ├── test_scheduler.py   # Interaction tests: due+caps, chunks+shuffle, rotation, regen
    ├── test_flow.py        # End-to-end CLI, watchlog sync, undo, offline fallback
    └── test_cli_qol.py     # CLI QOL commands, pasted-link onboarding, standalone bundle
```

### Why This Structure Replaces v1
The v1 prototype scattered 37 files across `core/`, `addons/` (14 micro-files), `picks/`, `formats/`, and `commands/`, wired via dynamic `@stage` / `@hook` / `@token` decorators with numeric priorities. That caused:
- **Blind feature interactions**: `due`, `caps`, `chunks`, `rotation`, `warmup`, `easy`, and `regen` could not see or respect each other's invariants.
- **Hidden load-order dependencies**: Switching off or editing one add-on silently broke assumptions in another.

In v2, `scheduler.py` is one readable module (~200 lines) with explicit function calls and shared state invariants.

---

## 2. Core Data Flow

```text
config.md + yt-bookmarks.md ──▶ parser.py (loud warnings) ──▶ Config + [Bookmark]
                                                                      │
watchlog.md ──▶ log.py (read_ticks) ──▶ actions.sync_ticks ──▶ State ◀┘
                                                                 │
                                                                 ▼
sources/ (ytdlp | fake) ──▶ library.py (24h cache) ──▶ scheduler.py (4 stages)
                                                                 │
                                                                 ▼
                                                     DayPlan ([Pick])
                                                       ├──▶ ui.py (terminal + links)
                                                       ├──▶ log.py (atomic write)
                                                       └──▶ state.py (atomic save + .bak)
```

---

## 3. Module Responsibilities & Contracts

### `constants.py`
Single source of truth for:
- Path labels (`YT_VOID`, `/storage/emulated/0/Download/space/void`, `~/void`, `control/yt`, `records/{year}/{year}-yt-watchlog.md`).
- Internal fixed tuning constants (`MIN_RATIO = 0.70`, `MAX_RATIO = 1.30`, `DEFAULT_CHUNK = 1800`, `CHUNK_MIN = 600`, `EASY_MAX = 900`, `MAX_LINK_IDS = 25`, `TICK_WINDOW_DAYS = 30`, `HISTORY_MAX = 10`).
- Symbols, log templates, error/info messages.

### `parser.py`
- **Config**: Reads `config.md` (`key: value`), validates types, warns with line number on unknown keys or unparseable values.
- **Bookmarks**: Tracks heading stack for area inheritance (`line > sub-heading > heading > config > defaults`).
  - Parses both `key: value` under headings and inline tokens after links (`key value`, `key: value`, `N/day`, bare `N`, durations, flags).
  - Unrecognized tokens produce `BookmarkWarning(line_no, message)`.
  - `render_bookmarks()` rewrites only lines whose title/URL normalized or that were archived to `## Done`, keeping comments and tokens intact.

### `scheduler.py` (Single Cohesive Pipeline)
Explicitly passes `ScheduleContext(day, config, state, lib, rng)` through four deterministic functions:
1. `filter_active(bookmarks, ctx) -> list[Bookmark]`
2. `build_slots(active, ctx) -> list[Slot]` — resolves `(count_cap, time_target, priority_tier, behind_need)` using one unified pacing rule.
3. `allocate(slots, ctx, remaining_videos, remaining_budget) -> list[Pick]` — 2-pass round-robin allocation calling `pick_candidate` (`ordered` head or `shuffle` resume-first) and `shape_pick` (automatic chunking + anti-crumb).
4. `order_picks(picks) -> list[Pick]` — groups by playlist priority, hoisting the group with the shortest first pick to index `0` (warm-up).

Both daily generation and `regen` call the exact same `schedule_day(..., existing_picks)` function, so `regen` automatically subtracts already `done` and `skipped` picks from `daily_videos`, `daily_budget`, and per-slot counts/time!

### `actions.py`
Shared transactional mutations used by both CLI commands and watchlog tick sync:
- `apply_done(ctx, pick)` -> updates `watched` / `resume` / `chunks` / `applied`, checks playlist completion (`keep` / `archive` / `loop`), pushes undo snapshot.
- `apply_skip(ctx, index)` -> marks skipped for today, records `skipped_ids`, optionally promotes 1 fitting pick from a held-back same-area slot.
- `apply_more(ctx, bm, n)` / `apply_easy(ctx)` -> calls `scheduler.shape_pick` directly so manual additions honor `resume`, `taken_ids`, and chunking.
- `undo(ctx)` -> pops from `state.history` (max 10) and restores exact pre-mutation state.

---

## 4. `state.json` Schema (v2, backwards-compatible with v1)

```json
{
  "schema": 2,
  "watched": { "VIDEO_ID": "2026-12-15" },
  "resume": { "VIDEO_ID": 1800 },
  "chunks": { "VIDEO_ID": 1 },
  "cache": {
    "PLAYLIST_ID": {
      "fetched": "2026-12-15T08:00:00",
      "title": "Guitar course",
      "skipped": 0,
      "entries": [{ "id": "...", "t": "...", "d": 720 }]
    }
  },
  "snooze": { "PLAYLIST_ID": "2026-12-20" },
  "last_served": { "PLAYLIST_ID": "2026-12-15" },
  "last_served_area": { "Guitar": "2026-12-15" },
  "started": { "PLAYLIST_ID": "2026-12-10" },
  "finished": { "PLAYLIST_ID": "2026-12-15" },
  "applied": { "VIDEO_ID@0": "2026-12-15" },
  "skipped": { "date": "2026-12-15", "ids": [] },
  "today": { "date": "2026-12-15", "items": [], "celebrations": [] },
  "history": []
}
```
- Unknown keys are preserved across versions.
- `applied` entries older than 60 days are pruned on save.
- `entries` with `d == -1` mark unavailable/private videos hidden from candidate selection.

---

## 5. External Boundaries

### `yt-dlp` (`sources/ytdlp.py`)
- Prefers importing `yt_dlp` Python API; falls back to `yt-dlp` subprocess if not importable.
- Playlist fetch uses flat extraction (`extract_flat="in_playlist"` / `--flat-playlist --dump-single-json`) to get `(id, title, duration)` in one network call.
- Private/deleted/live entries (`[Private video]`, `[Deleted video]`, `is_live`, `needs_auth`) are filtered and counted in `skipped`.
- Missing durations (`0` / `None`) are resolved lazily via single-video extraction only when that entry is reached.

### Platform & Launchers
- **Android (Termux)**: Requires Termux + Termux:Widget (same F-Droid signature), `termux-setup-storage`, `python`, `yt-dlp`. Opens links via `termux-open-url` (fallback `am start`).
- **Linux**: Opens links via `xdg-open` (fallback `webbrowser.open`).
