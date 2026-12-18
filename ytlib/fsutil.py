"""Atomic file I/O and path resolution."""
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
    """Write via temp file + os.replace. Keeps one backup of old content."""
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


def resolve_void(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get(C.VOID_ENV)
    if env:
        return Path(env).expanduser()
    android = Path(C.VOID_ANDROID)
    if android.exists():
        return android
    return Path(C.VOID_LINUX).expanduser()


class Paths:
    def __init__(self, void: Path, flat: bool = False):
        self.void = void
        if flat or any((void / f).exists() for f in (C.BOOKMARKS_FILE, C.CONFIG_FILE, C.STATE_FILE)):
            self.control = void
        else:
            self.control = void / C.CONTROL_DIR
        self.config = self.control / C.CONFIG_FILE
        self.bookmarks = self.control / C.BOOKMARKS_FILE
        self.bookmarks_bak = self.control / C.BOOKMARKS_BAK
        self.state = self.control / C.STATE_FILE
        self.state_bak = self.control / C.STATE_BAK

    def log(self, year: int) -> Path:
        return self.control / C.LOG_FILE.format(year=year)
