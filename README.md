# yt-thing (Android)

Minimal Android GUI wrapper around `ytlib` using Chaquopy + Jetpack Compose (`#131313` charcoal theme).

## Features
- **Today**: Daily scheduled video queue, **Play All**, **Watch** (opens YouTube), **Done**, **Skip**, **+ Easy**, **Undo**, **Rebuild**.
- **Playlists**: Add via URL or Share directly from the YouTube app, set daily pace (`1/day`, `Videos/day`, `Minutes/day`), **Due Date** picker, shuffle, reverse, pause/resume, `+1 Today`.
- **Settings**: Daily video/minute caps, rest day, and in-app **Update YouTube fetcher** (`yt-dlp` PyPI wheel updater without rebuilding the APK).

## Build APK via GitHub Actions
1. Create a new GitHub repository and push `/home/ovid/projects/yt-android`:
   ```bash
   git init
   git add .
   git commit -m "Initial yt-thing Android app"
   git branch -M main
   git remote add origin <YOUR_GITHUB_REPO_URL>
   git push -u origin main
   ```
2. Open the **Actions** tab on GitHub, click the latest **Build APK** run, and download the **`yt-thing-debug-apk`** artifact (`app-debug.apk`).
3. Send `app-debug.apk` to the phone and tap to install.
