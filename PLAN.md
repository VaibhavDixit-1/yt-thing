# Implementation & Refactor Plan (`PLAN.md`)

Status of the v2 refactor from the unstable `yt/` prototype to the clean design in [SPEC.md](./SPEC.md) and [ARCHITECTURE.md](./ARCHITECTURE.md).

---

## Completed Offline Build (Phases 1–4)

- **Phase 1 — Repository Consolidation**: Removed the fragmented `yt/` + `addons/` prototype and built the cohesive root layout (`yt.py`, `ytlib/`, `build.py`, `tests/`).
- **Phase 2 — Unified Parser & `check`**: Built `parser.py` and `urls.py` accepting `key value`, `key: value`, `N/day`, `by DATE`, and emitting line-numbered warnings on invalid input, plus `yt check`.
- **Phase 3 — Cohesive Scheduler**: Replaced the blind `@stage` hook system with `scheduler.py`:
  - `target` and `due` no longer choked by a hidden `daily=1` default.
  - 2-pass round-robin allocation prevents starvation while respecting `daily_videos` and `daily_budget`.
  - Per-playlist + per-area `last_served` rotation, `shuffle` in-progress chunk continuation, warm-up display ordering, and `regen` remaining-budget accounting.
- **Phase 4 — Sleek CLI, QOL & Tests**: Implemented `add`, `set`, `pause`, `unpause`, `rm`, `config`, interactive onboarding for newly pasted unconfigured links, `build.py` (`dist/yt.py` standalone zipapp), and 23 offline tests (`python3 -m unittest discover -s tests`).
- **Monorepo Merge (Linux CLI + Android APK)**: Merged `android/` into the root repository, removed the duplicated `ytlib/` copy, wired Chaquopy `sourceSets` to consume root `ytlib/` directly, added `pyproject.toml`, and updated `.github/workflows/build.yml` to run Python tests and build the APK from `android/`.

---

## Phase 5: Live Device Verification (Next)

1. Run `python3 yt.py doctor` and `python3 yt.py check` against your real `void/` directory on Linux (CachyOS).
2. Run `python3 yt.py refresh` and `python3 yt.py` against real public/unlisted playlists and inspect `yt-bookmarks.md` normalization + generated `YYYY-yt-watchlog.md`.
3. Deploy either via `python3 yt.py install` (from source) or by copying `dist/yt.py` (built via `python3 build.py`) to Termux and running `python3 yt.py install` to verify `yt` and `yt-go` shortcuts with `termux-open-url`.

---

## Out of Scope / Deferred (Not Built in v2)

Recorded here so they do not creep into v2 core:
- **Chapter snapping** for chunk boundaries (requires per-video chapter fetch).
- **Obsidian per-note playlist properties** (replaces single `yt-bookmarks.md` file).
- **Memento Mori / external task-file log writer** (only `md-checkbox` watchlog in v2).
- **Multi-day / weekly lookahead planning** (`yt` plans today only).
- **TUI / GUI / AI playlist summarization**.
