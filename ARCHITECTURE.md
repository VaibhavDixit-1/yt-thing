# ARCHITECTURE

How the code is laid out and why. Behavior is in [SPEC.md](./SPEC.md).

## 1. Flow

```
argv -> cli.main
  -> cli.build: load config.toml, playlists.toml, state.json, source
  -> actions.sync_ticks: read checked lines from the watchlog
  -> commands.dispatch: run one command
  -> scheduler.ensure_today: generate today's picks if needed
  -> actions: done / skip / more / easy / undo mutate state
  -> cli.Ctx.commit: write watchlog, playlists.toml (archive, titles), state.json
  -> ui.list_lines: print
```

Every command runs against one in-memory `Ctx`. Nothing writes until `commit`, and `--dry` turns every write into a no-op.

## 2. Modules

| Module | Responsibility |
| :--- | :--- |
| `cli.py` | Flags, building `Ctx`, the `done>` prompt, exit codes |
| `commands.py` | One function per command, plus onboarding for new playlists |
| `constants.py` | Paths and file names, config defaults and help text, tuning values, symbols, messages |
| `config.py` | `config.toml`: load, coerce and validate values, write |
| `playlists.py` | `playlists.toml`: load, validate, build `Bookmark`s, dump, parse schedule words |
| `fileformats.py` | TOML read (`tomllib`) and the flat TOML writer |
| `models.py` | Dataclasses: `Config`, `Bookmark`, `Entry`, `Pick`, `Slot`, `DayPlan` |
| `urls.py` | Parse and canonicalize YouTube links; play-all and chunk URLs |
| `timeutil.py` | Durations, clock times, dates, weekdays, logical day |
| `fsutil.py` | Data-folder resolution, `Paths`, atomic writes |
| `state.py` | `state.json`: load with backup fallback, save, history, skipped-today |
| `library.py` | Playlist cache, refresh, offline fallback, candidate lists, progress |
| `scheduler.py` | Daily plan: filter, slots, tiers, allocation, chunking, ordering, footer data |
| `actions.py` | State changes shared by commands and tick sync: done, skip, promote, undo, archive |
| `log.py` | Watchlog writer, cleanup, and tick reader (markers only) |
| `ui.py` | Terminal output: bars, lines, footer, schedule descriptions |
| `sources/` | `yt-dlp` adapter and `FakeSource` for tests |

## 3. Data models

- `Config`: typed settings. `daily_budget` is in seconds.
- `Bookmark`: one playlist or video with its resolved schedule (`mode`, `daily`, `target`, `due`, `days`, `from_n`, `reverse`, `pause`, `on_complete`). `line_no` is the index into the `[[playlist]]` list, so edits can write back to the right entry.
- `Entry`: a candidate video (`id`, `title`, `dur`).
- `Pick`: a planned item. `start` and `end` describe a chunk. `key` is the playlist id.
- `Slot`: one playlist's allocation for the day, with its count cap, time target, and tier.
- `DayPlan`: the day's picks, celebrations, and held-back reasons.

## 4. Storage

- Config and playlists are TOML, read with `tomllib` and written by `fileformats.dumps`. Writes lose comments, so the starter template documents the format.
- `state.json` schema 2. Keys: `watched`, `resume`, `chunks`, `cache`, `snooze`, `last_served`, `last_served_area`, `last_picked`, `started`, `finished`, `applied`, `known_bookmarks`, `history`, `skipped`, `today`.
- Watchlog markers link each generated line to a video and range. This replaces matching on titles.

## 5. Source boundary

`sources` exposes `playlist(id)` and `video(id)`, each returning `title`, `entries` (`id`, `title`, `dur`), and `skipped`. `yt-dlp` is the only real implementation. `FakeSource` reads `tests/fixtures/*.json` and is selected with `--source fake` or `YT_FAKE_SOURCE`.

## 6. Android

`android/` is a Compose front end. `android/app/src/main/python/app_bridge.py` wraps `ytlib` and exposes JSON calls. The build pulls `ytlib/` from the repo root through Chaquopy `sourceSets`, so there is one copy of the engine. The bridge is currently broken against the TOML engine: it imports the deleted `ytlib.parser`, constructs `fsutil.Paths(..., flat=True)` with `paths.control` / `paths.bookmarks`, and points at `YT_VOID`. It needs a rewrite onto `config.toml` / `playlists.toml`, the current `Paths(data_dir)` API, and `--data-dir` resolution before the APK works again.

## 7. Known gaps

- The Android bridge and Compose UI strings still need the TOML / `--data-dir` migration (see §6).
- Naming cleanup is done for the cryptic locals (`dl`, `wd`, `wk`/`dy`, `fn`, `hb`, `pa`). Per AGENTS.md rule 6, `bm`, `vid`, `ctx`, `dur`, and `pct` are kept where their scope makes them clear.
- `state.json` is schema 2. Its keys already describe their values, so the planned schema 3 rename is optional and has no user-facing driver; do it only if a concrete rename is agreed, with a one-time conversion.
- `undo` does not survive a `regen` (indices are rebuilt), and undoing `more`/`easy` does not roll back rotation timestamps.
- `check` constructs the network source before validating files, so a missing `yt-dlp` can influence its exit code.

Performance notes (measured 2027-01-02 on a synthetic 60-playlist × 400-video cache, 1.8 MB `state.json`; see PLAN):

- Warm first-run generation is dominated by `state.json` JSON load/dump (read twice per run: load, then the atomic-save compare) and interpreter startup. Cold runs are dominated by sequential network fetches (one call per stale playlist, with `FETCH_PAUSE` between them), which are unchanged: SPEC §9's consecutive-error cutoff assumes sequential fetching.
- Completed cuts, all behavior-preserving: the `yt_dlp` import is deferred until the first fetch (availability is checked with `find_spec`/binary lookup at construction); `build_slots` computes each playlist's candidates and due pace once and reuses them (`make_slot(cands=...)`, `Slot._pace`); ordered picks use `Library.first_candidate` instead of building the full candidate list; the previous-year watchlog is not opened when no date in it can fall inside the 30-day tick window (`log.read_ticks`); area progress is computed once per area in `ui.list_lines`.
- Entry-list memoization was tried and reverted: retaining every `Entry` for the run cost more in GC pressure than it saved in constructions (warm in-process 63→81 ms/run at benchmark scale, versus 54 ms/run for the cuts above).
