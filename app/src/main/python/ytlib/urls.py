"""YouTube URL parsing, validation, and canonical formatting."""
from __future__ import annotations
import re
from dataclasses import dataclass
from urllib.parse import urlparse, parse_qs
from . import constants as C

_ID = re.compile(r"^[A-Za-z0-9_-]{4,}$")


@dataclass
class Ref:
    kind: str   # "playlist" | "video"
    id: str


def parse(url: str) -> Ref:
    """Parse any YouTube link form into a Ref, raising ValueError when invalid."""
    u = urlparse(url.strip())
    host = (u.hostname or "").lower()
    for pre in ("www.", "m.", "music."):
        if host.startswith(pre):
            host = host[len(pre):]
    q = parse_qs(u.query)
    lst = (q.get("list") or [None])[0]
    v = (q.get("v") or [None])[0]
    path = u.path

    def list_ok(x):
        return bool(x) and not x.startswith("RD") and x not in ("WL", "LL")

    if host == "youtu.be":
        vid = path.strip("/").split("/")[0]
    elif host == "youtube.com":
        if path.startswith(("/@", "/channel/", "/c/", "/user/")):
            raise ValueError("channel links are not supported, use a playlist")
        if path == "/playlist":
            vid = None
        elif path == "/watch":
            vid = v
        elif path.startswith(("/shorts/", "/embed/", "/live/", "/v/")):
            parts = path.split("/")
            vid = parts[2] if len(parts) > 2 else None
        else:
            raise ValueError("unrecognised YouTube link")
    else:
        raise ValueError("not a YouTube link")

    if list_ok(lst):
        return Ref("playlist", lst)
    if vid and _ID.match(vid):
        return Ref("video", vid)
    if lst:
        raise ValueError("mixes and private lists (RD, WL, LL) are not supported")
    raise ValueError("no playlist or video id found")


def canonical(ref: Ref) -> str:
    if ref.kind == "playlist":
        return C.URL_PLAYLIST.format(id=ref.id)
    return C.URL_VIDEO.format(id=ref.id)


def video_url(p, start: int | None = None) -> str:
    url = C.URL_VIDEO.format(id=p.vid)
    sep = "?"
    if p.plist:
        url += f"?list={p.plist}"
        sep = "&"
    if start is not None and (start > 0 or p.is_chunk):
        url += f"{sep}t={start}"
    return url


def play_all(items) -> tuple[str, int, int] | None:
    """Return (url, count, total_sec) for whole un-done, un-skipped picks."""
    ids, dur = [], 0
    for p in items:
        if p.done or p.skipped or p.is_chunk:
            continue
        if p.vid not in ids and len(ids) < C.MAX_LINK_IDS:
            ids.append(p.vid)
            dur += p.dur
    if not ids:
        return None
    return C.URL_WATCH_VIDEOS.format(ids=",".join(ids)), len(ids), dur
