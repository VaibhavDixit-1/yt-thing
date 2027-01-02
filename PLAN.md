# PLAN

## Goal

Open `yt`, see what to watch today from my playlists, and watch it. No choosing, no backlog, no guilt, and nothing to maintain beyond pasting links.

## What the user needs

Ordered by what the goal depends on.

1. **Add a playlist in one step.** Paste a link, with an optional area and pace. Works from the CLI and from the phone's share sheet.
2. **Get today's list without thinking.** Paced by budget and count, with due dates respected, long videos split, and a quick item first.
3. **Mark progress in the place I already look.** Checkboxes in the watchlog, and `done` or `skip` at the prompt. Ticks are picked up on the next run.
4. **Trust the list.** `check` and `why` explain any schedule or any absence, in plain language. Warnings name the exact entry.
5. **Keep working offline.** Cached playlist data, with a clear "offline" note.
6. **Recover from mistakes.** `undo`, `reset`, `pause`, `snooze`, and `rm` (with a confirmation).
7. **Run on Linux and Android from the same data.** One data folder, one engine.

## Gap review against the user needs (2027-01-02)

`python3 -m unittest discover -s tests` is green: 41 tests, all offline via `FakeSource` and fixtures.

| # | Need | State | Gap and action |
| :--- | :--- | :--- | :--- |
| 1 | Add a playlist in one step (CLI + share sheet) | CLI done; phone broken | CLI `add`/prompts/loud validation work. The Android share intent and UI exist, but `app_bridge.py` still imports the deleted parser and old `Paths(flat=True)`/`YT_VOID`; rewrite it onto the TOML engine. **Rest (large).** |
| 2 | Today's list without thinking | Done, tested | Scheduler, due pacing, chunking, rotation, and the skip-promotion path are correct. This pass: footer now shows the cap reason; SPEC clarified same-area-only promotion and the `easy` fallback. **Optional decision:** cross-area fallback after a skip (see below). |
| 3 | Mark progress where I already look | Done | Watchlog markers + tick sync + prompt all work. Minor edge gaps in cross-day chunk ticks and undo (below). **Rest (small).** |
| 4 | Trust the list (`check`, `why`, named warnings) | Improved this pass | Fixed `why` showing yesterday's picks before the day is generated; TOML errors now name the file and exit 2; footer carries the cap reason. **Rest:** `check` still builds the network source first, so a missing `yt-dlp` can force exit 2. |
| 5 | Keep working offline | Done | Cache + fallback + notes + consecutive-error circuit breaker. SPEC wording aligned to the implemented "three consecutive errors" rule. |
| 6 | Recover from mistakes | Mostly done | `undo`/`reset`/`pause`/`snooze`/`rm` work. `undo` across `regen` and rotation-timestamp rollback are imperfect (below). **Rest (small).** |
| 7 | Linux + Android from one data folder | Linux done; Android broken | `fsutil` resolution and the shared `ytlib`/Chaquopy source set are right; the bridge migration is the blocker (same as #1). |

### Decided this pass

- **`test_skip_more_and_easy`: the test was wrong, not the behavior.** The TOML migration dropped `area = "Guitar"` from `PLSHORT`; the old Markdown fixture placed that link under the Guitar heading. Same-area skip promotion (SPEC §8) then had no filler. Restored the area, and strengthened the vacuous `easy` assertion to check the added `T two` line. Recorded in SPEC §12 and CHANGELOG.
- **Footer vs `why`.** Footer keeps totals plus cap-held count/reason; filter reasons live in `why`. This matches the existing scheduler test and keeps the footer glanceable.
- **Dead names/symbols.** Removed `Library.titles_map` and `Bookmark.orig_url` (both unread). Kept `Bookmark.canon` (Android bridge reads it) and `timeutil.parse_clock` (yt-dlp source uses it). Renamed cryptic locals: `dl`→`days_left`, `wd`→`weekday`, `wk`/`dy`→`week`/`day`, `fn`→`start`, `hb`→`held_by_key`, `pa`→`play_all`, and `w,t`→`watched,total`. Kept `bm`, `vid`, `ctx`, `dur`, `pct` where scope makes them clear (AGENTS rule 6).

### Performance pass (2027-01-02)

Measured before changing anything (synthetic 60 playlists × 400 videos = 24,000 entries, `state.json` 1,795 KiB, 97 KiB previous-year watchlog; `FakeSource`, so no network in the harness):

- **Where time went.** Warm first-run-of-day: in-process 63 ms/run — `state.json` load+save ≈25 ms, scheduler generation ≈18 ms (candidate/entry list rebuilds the bulk), interpreter/startup the rest. `state.json` was read twice per run (load + atomic-save compare, 3.6 MB read at this scale) and written once (1.8 MB). The watchlog was read 4×/run (~99 KiB/run, mostly the previous-year file). Cold cache: 60 fetch calls/run; with the real source that is network time plus a 1 s pause between fetches. The `yt_dlp` import alone measured 206 ms and ran on every invocation.
- **Changed (no behavior change).** Deferred `yt_dlp` import to first fetch; one candidates/due-pace computation per playlist in `build_slots`; `Library.first_candidate` for ordered picks (unit-tested equivalent to `candidates()[0]` under `from`/`reverse`/hidden/watched); previous-year watchlog skipped outside the tick window; area progress computed once. Entry-list memoization was measured and reverted (regressed warm generation 63→81 ms/run from GC retention).
- **After.** Warm generation 54 ms/run in-process (scheduler 10.9 ms/run); cold (fake fetches) 56 vs 68 ms/run in-process; watchlog reads 4→3 per run and ~99→2.4 KiB/run at benchmark scale. Real-source warm subprocess: 91 ms median, with no `yt_dlp` import unless fetching (previously +206 ms every run). Fake-source subprocess medians were unchanged within noise because interpreter startup dominates them.
- **Not changed, needs your call (would alter SPEC behavior).** Parallel fetches would break §9's "three consecutive errors, then stop" semantics (error counting and note ordering assume sequential fetches). Splitting the playlist cache out of `state.json` would change the §2 file layout. Removing the 1 s fetch pause changes network pacing. All three were left alone.

### Remaining for the user (not done)

1. **Android bridge + UI migration (top item, blocks needs 1 and 7).** Rewrite `app_bridge.py` against `cli.build`/`Ctx` with `--data-dir`-style `Paths(data_dir)`, `config.toml`/`playlists.toml`, and the current command/state APIs; update any Kotlin strings that mention the old Markdown files or `YT_VOID`; then run the Gradle build in AGENTS.md.
2. **Cross-area skip fallback — product call.** Today a skip only promotes another playlist in the same area; if none fits, the slot stays empty. If you would rather always refill to the cap, add a second global pass over other held-back playlists after the same-area pass, with a test. SPEC §8 currently says same-area only.
3. **Undo robustness.** Clear or repair history on `regen` (indices are rebuilt), and snapshot/restore `last_served`/`last_picked`/`last_served_area` for `more`/`easy` undo so a reverted pick does not affect rotation.
4. **`check` should not depend on the network source.** Build/validate files without constructing `YtDlpSource`, or route the source warning separately so missing `yt-dlp` cannot turn a clean `check` into exit 2.
5. **Cross-day chunk ticks.** A checked chunk line synced on a later day advances `resume` but not `chunks`, so the displayed part number can drift; increment the chunk counter in the `pick is None` branch.
6. **`state.json` schema 3 rename — optional.** The current keys are already clear; only do the planned rename with a one-time conversion if a concrete naming problem is agreed.
7. **`DESIGN.md` vs the five-doc rule.** A sixth root doc was staged before this pass; decide whether to keep it as the Android UI design reference or fold it into the five docs. It was left untouched.

## Next steps

1. Android bridge and UI strings → TOML + `--data-dir`; verify the share-sheet add end to end.
2. Pick the skip-promotion fallback decision (item 2 above).
3. Harden `undo` around `regen` and rotation timestamps.
4. Decide the `check`/source boundary and the optional state-key rename.

## Deferred

- Chapter-based chunk boundaries.
- Multi-day planning.
- A desktop GUI.
- Plugin hooks. Features share one pipeline instead.
