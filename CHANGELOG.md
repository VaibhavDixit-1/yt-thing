# Changelog

## Unreleased

### Decisions

- **Skip promotion is same-area only.** `test_flow.test_skip_more_and_easy` was failing because its TOML migration dropped `area = "Guitar"` from `PLSHORT`; in the old Markdown fixture that link sat under the Guitar heading. The behavior already matched SPEC §8, so the test fixture was corrected, not the scheduler. The test's final `easy` assertion was also strengthened: it now checks that `easy` actually adds the shortest remaining video (`T two`) instead of matching the still-listed `Sig one`.
- **Footer vs `why`.** The footer reports totals and cap-held playlists with their cap reason; rest/snooze/pause/weekday filtering is explained by `why`. SPEC §6.7 was clarified to match.

### Changed (breaking)

- Config moved from `config.md` to `config.toml`. Keys are typed: minutes are integers (`daily_minutes = 90`), dates are TOML dates, and lists are arrays.
- Playlists moved from `yt-bookmarks.md` to `playlists.toml`. Areas are `[area.NAME]` tables. Heading inheritance is gone; each playlist names its area.
- Watchlog ticks are read from a machine marker at the end of each line instead of matching titles and ranges.
- The data folder is set with `--data-dir` or `YT_DATA_DIR`. The old `--void` flag and `YT_VOID` variable are gone. Files are directly in the folder; there is no `control/yt` subfolder.
- `yt set` replaces scheduling keys and keeps `paused`. Before, it replaced the whole line.
- Requires Python 3.11 (`tomllib`).

### Removed

- `yt config prune` and the old setting aliases (e.g. `daily_budget`).
- Old v1 syntax such as `daily:` headings and inline tokens in Markdown.
- `ytlib/parser.py`, the old Markdown parser. `tests/test_parser.py` now covers URLs, time helpers, and the TOML config/playlist loaders.
- Unused symbols and fields: `SYM_PLAY`, `SYM_STAR`, ASCII bar constants, the Markdown-only fields on `Bookmark` and `Config`, `Library.titles_map` (never called), and the write-only `Bookmark.orig_url`. `Bookmark.canon` stays because the Android bridge reads it; `timeutil.parse_clock` stays because the yt-dlp source uses it.

### Added

- `config.toml` and `playlists.toml` starter templates from `yt init`.
- Loud, named warnings for unknown keys, bad values, duplicate playlists, and TOML syntax errors.
- `yt set NAME clear` resets scheduling to defaults.
- `days`, `from`, `reverse`, and `on_complete` are settable per playlist from both the file and the CLI.
- The day footer now appends the cap reason, e.g. `1 held back (capped by daily_videos)`.
- Regression test for `why` on a new day before the first `run`.

### Fixed

- Ticks no longer depend on the title text, so renaming a video does not break sync.
- `why` no longer prints the previous day's stored picks as `today:` when run before that day's generation; it reports `not generated yet`.
- A TOML syntax error now names the offending file and exits with code 2, as SPEC §2 and §10 already required (it previously printed the parser message and exited 1).
- The footer's held-back count and the `why` view now agree on which plan they describe.

### Performance (no behavior change)

- `yt-dlp` is no longer imported on runs that fetch nothing. Construction only checks availability (`find_spec`/binary); the ~0.2 s import happens on the first fetch. Warm runs with a fresh cache skip it entirely.
- Daily generation computes each playlist's candidate list and due pace once instead of repeatedly (candidate calls per generation down ~37% at benchmark scale), and ordered picks take the first candidate without building the whole list.
- The previous-year watchlog is not read when none of its dates can be inside the 30-day tick window, and per-area progress bars are computed once per area.
- Measured after: warm first-run generation 63→54 ms/run in-process at a synthetic 60×400-video scale (scheduler 17.6→10.9 ms/run); subprocess timings with the fake source were unchanged within noise (interpreter startup dominates). Cold-cache cost is still sequential network fetches plus the pause between them, kept as-is (see PLAN).

### Known issues / not done

- The Android bridge (`app_bridge.py`, ~600 lines) still targets the deleted Markdown parser and the old `Paths(flat=True)` / `YT_VOID` layout, so the APK's data path is broken until the bridge and UI strings move to `playlists.toml` / `config.toml` and `--data-dir`.
- `undo` after `regen` can address stale item indices; history is not invalidated when the plan is rebuilt.
- `undo` of `more`/`easy` removes the added picks but does not roll back their `last_served` / `last_picked` rotation timestamps.
- `yt check` builds the network source first, so a missing `yt-dlp` can add a source warning and exit 2 even though `check` only validates files.
- The `state.json` key rename / schema 3 conversion from PLAN is not done; the current keys already read clearly, so this is optional cleanup rather than a user-facing gap.
