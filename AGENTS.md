# AGENTS.md

`yt-thing`: a daily YouTube watch-list generator. Python CLI (`yt.py`, `ytlib/`) with an Android front end in `android/`.

## Docs

| File | Purpose | Authority |
| :--- | :--- | :--- |
| [SPEC.md](./SPEC.md) | What `yt` does: files, settings, scheduling, commands, exit codes | **Source of truth** |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Modules, data models, storage, boundaries | Technical design |
| [README.md](./README.md) | User guide: quickstart, adding playlists, commands | Summary |
| [PLAN.md](./PLAN.md) | Goal, user needs, status, next steps | Roadmap |
| [CHANGELOG.md](./CHANGELOG.md) | What changed, for users | History |

Keep documentation in these five root files. Do not add scratch notes or subdirectory docs.

## Rules

1. **SPEC first.** Change behavior only with a matching SPEC change in the same commit. Do not add flags, settings, or syntax that SPEC does not list.
2. **Fail loudly on input.** Bad values, unknown keys, and unparseable links produce a warning that names the file and entry. Never silently ignore them.
3. **One pipeline.** Scheduling, chunking, caps, due pacing, skip, more, easy, and regen share `scheduler.py` and `actions.py`. No hooks that bypass them.
4. **Offline tests.** Every automated test uses `FakeSource` and fixtures, with `--date` and `--dry` where needed. No network calls in tests.
5. **Safe writes.** Write through `fsutil.atomic_write`. Never touch hand-written lines in the watchlog. Keep `.bak` files.
6. **Short names are fine; unclear ones are not.** `bm`, `vid`, `ctx` are acceptable where they read clearly. Prefer a name that says what the value is over one that says how it is shaped in code.
7. **Run the tests after each change:** `python3 -m unittest discover -s tests`.
8. **Android shares the engine.** `android/app/build.gradle` reads `ytlib/` from the repo root through Chaquopy. Do not copy `ytlib/` into `android/`.

## Android (`android/`)

- Stack: AGP 8.4.2, Kotlin 1.9.24, Compose BOM 2024.06.00, Chaquopy 17.2.0 (Python 3.14).
- Bridge: `android/app/src/main/python/app_bridge.py`. Currently targets the pre-TOML files and must be updated.
- UI: `android/app/src/main/java/com/ytthing/app/MainActivity.kt`.
- Build: `cd android && JAVA_HOME=/usr/lib/jvm/java-17-openjdk ANDROID_HOME="$HOME/Android/Sdk" ./gradlew assembleDebug --no-daemon --console=plain`.
