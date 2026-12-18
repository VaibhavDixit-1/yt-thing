# AGENTS.md

Daily YouTube scheduler (called `yt-thing`) for Linux (CLI / `yt.py` script), and Android (native Jetpack Compose APK via Chaquopy). Reduces decision fatigue by turning tracked playlists into a small, backlog-free daily watch list.

## Documentation Map

| File                                 | Purpose                                                                | Authority           |
| :----------------------------------- | :--------------------------------------------------------------------- | :------------------ |
| [README.md](./README.md)             | Overview, quickstart, syntax cheatsheet, commands                      | Summary             |
| [SPEC.md](./SPEC.md)                 | Exact behavior, syntax, scheduling rules, URLs, CLI, edge cases        | **Source of truth** |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Refined module tree, data models, pipeline, storage, `yt-dlp` boundary | Technical design    |
| [PLAN.md](./PLAN.md)                 | Refactor & implementation phases, test plan, deferred ideas            | Execution roadmap   |

## Working Rules

1. **Behavior first**: `SPEC.md` is the source of truth for what `yt` does. Do not invent undocumented flags, settings, or syntax.
2. **Low-friction bias**: Every change must make starting easier or behavior more predictable. Reject hidden knobs, silent fallbacks on invalid user input, and dual-syntax quirks.
3. **Explicit feature interactions**: Never reintroduce an invisible hook/stage-priority plugin bag where features cannot see each other. All scheduling, chunking, budget caps, `due` boosts, `skip`, `more`, `easy`, and `regen` must share the single pipeline and invariants defined in `SPEC.md` and `ARCHITECTURE.md`.
4. **Loud config/bookmark validation**: Invalid tokens, bad dates, or malformed settings must always emit a clear line-numbered warning (and fail `yt check` cleanly) rather than being silently ignored.
5. **Offline-first testing**: All automated tests run against fixture data (`FakeSource`, `--dry`, `--date`) with zero network calls. Run the test suite after every change.
6. **Atomic state & vault safety**: Never corrupt `yt-bookmarks.md`, `state.json`, or the watchlog. Always write via temp file + atomic rename, keep `.bak` backups on state/bookmark rewrites, and preserve hand-written log notes.
7. **Single source of truth for docs**: Keep documentation in these five root `.md` files only. Do not create duplicate notes, scratch `.md` files, or subdirectory docs.
8. **Single `ytlib` core**: `android/app/build.gradle` pulls `ytlib/` directly from the repo root via Chaquopy `sourceSets`. Never copy `ytlib/` into `android/app/src/main/python/`.

## Android App (`android/`)

- **Stack**: AGP 8.4.2, Kotlin 1.9.24, Compose BOM `2024.06.00`, Chaquopy 17.2.0 (Python 3.14, `yt-dlp`, `certifi`, `arm64-v8a` + `x86_64` only).
- **Bridge**: `android/app/src/main/python/app_bridge.py` wraps `ytlib` with a thread-safe JSON API (`_LOCK`), `filesDir` storage, `certifi` SSL, and an in-app `yt-dlp` PyPI wheel updater.
- **UI**: `android/app/src/main/java/com/ytthing/app/MainActivity.kt` (single-file Compose UI; only `material-icons-core` is included).
- **Offline bridge check**: `PYTHONPATH=.:android/app/src/main/python python3 -c "..."` with `sources.get_source` mocked.
- **APK build**: Run `cd android && JAVA_HOME=/usr/lib/jvm/java-17-openjdk ANDROID_HOME="$HOME/Android/Sdk" ./gradlew assembleDebug --no-daemon --console=plain` (output: `android/app/build/outputs/apk/debug/app-debug.apk`).
