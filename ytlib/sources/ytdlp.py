"""Playlist source backed by yt-dlp (Python API, falling back to CLI binary)."""
from __future__ import annotations
import importlib.util
import json
import shutil
import subprocess
from .. import constants as C
from ..timeutil import parse_clock


def norm_entries(raw_entries) -> tuple[list[dict], int]:
    out, skipped = [], 0
    for e in raw_entries or []:
        if not e or not e.get("id"):
            skipped += 1
            continue
        title = e.get("title") or ""
        dur = e.get("duration")
        if dur is None and e.get("duration_string"):
            try:
                dur = parse_clock(e["duration_string"])
            except ValueError:
                dur = None
        live = e.get("live_status") in ("is_live", "is_upcoming") or e.get("is_live")
        if (
            title in C.PRIVATE_TITLES
            or live
            or e.get("availability") in C.PRIVATE_AVAILABILITY
        ):
            skipped += 1
            continue
        out.append({"id": e["id"], "title": title, "dur": int(dur) if dur else 0})
    return out, skipped


class YtDlpSource:
    pause = C.FETCH_PAUSE

    def __init__(self):
        # Importing yt_dlp costs ~0.2s, so only check that it is available here
        # (via find_spec / the binary) and import it on the first fetch.
        self._mod = None
        self._mod_loaded = False
        try:
            available = importlib.util.find_spec("yt_dlp") is not None
        except (ImportError, ValueError):
            available = False
        if not available and not shutil.which("yt-dlp"):
            raise RuntimeError("yt-dlp not found: pip install yt-dlp")

    def _youtube_dl(self):
        if not self._mod_loaded:
            self._mod_loaded = True
            try:
                import yt_dlp  # type: ignore
                self._mod = yt_dlp
            except ImportError:
                self._mod = None
        return self._mod

    def _extract(self, url: str, flat: bool) -> dict:
        mod = self._youtube_dl()
        if mod:
            opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "noprogress": True,
                "extract_flat": "in_playlist" if flat else False,
                "ignore_no_formats_error": True,
            }
            with mod.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)
        cmd = ["yt-dlp", "--no-warnings", "--skip-download", "--dump-single-json"]
        cmd += ["--flat-playlist"] if flat else ["--ignore-no-formats-error"]
        res = subprocess.run(cmd + [url], capture_output=True, text=True, timeout=180)
        if res.returncode != 0:
            err = res.stderr.strip().splitlines()[-1] if res.stderr else "yt-dlp failed"
            raise RuntimeError(err)
        return json.loads(res.stdout)

    def playlist(self, pid: str) -> dict:
        info = self._extract(C.URL_PLAYLIST.format(id=pid), flat=True)
        entries, skipped = norm_entries(info.get("entries"))
        return {"title": info.get("title") or pid, "entries": entries, "skipped": skipped}

    def video(self, vid: str) -> dict:
        info = self._extract(C.URL_VIDEO.format(id=vid), flat=False)
        if info.get("duration") is None:
            raise ValueError("video has no duration (live or upcoming)")
        title = info.get("title") or vid
        return {"title": title, "entries": [{"id": vid, "title": title, "dur": int(info["duration"])}]}
