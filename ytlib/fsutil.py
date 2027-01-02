"""Atomic file I/O and locating the user's data folder."""
from __future__ import annotations

import os
from pathlib import Path

from . import constants as C


def read_text(path: Path | str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def atomic_write(path: Path | str, text: str, backup: Path | str | None = None, dry: bool = False) -> bool:
    """Write via temp file + os.replace. Keeps one backup of the old content."""
    if dry:
        return False
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    old = read_text(p)
    if old == text:
        return False
    if backup and old is not None:
        try:
            Path(backup).write_text(old, encoding="utf-8")
        except OSError:
            pass
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        p.write_text(text, encoding="utf-8")
        try:
            tmp.unlink()
        except OSError:
            pass
    return True


def resolve_data_dir(explicit: str | None = None) -> Path:
    """First match wins: --data-dir, YT_DATA_DIR, the Android folder if present, else ~/void."""
    if explicit:
        return Path(explicit).expanduser()
    from_env = os.environ.get(C.DATA_DIR_ENV)
    if from_env:
        return Path(from_env).expanduser()
    android = Path(C.ANDROID_DATA_DIR)
    if android.exists():
        return android
    return Path(C.LINUX_DATA_DIR).expanduser()


class Paths:
    """Every file yt reads or writes, all directly inside the data folder."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.config = data_dir / C.CONFIG_FILE
        self.playlists = data_dir / C.PLAYLISTS_FILE
        self.playlists_bak = data_dir / C.PLAYLISTS_BAK
        self.state = data_dir / C.STATE_FILE
        self.state_bak = data_dir / C.STATE_BAK

    def watchlog(self, year: int) -> Path:
        return self.data_dir / C.WATCHLOG_FILE.format(year=year)
