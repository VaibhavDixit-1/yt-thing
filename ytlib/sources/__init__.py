"""Playlist and video metadata sources."""
from .base import Source
from .ytdlp import YtDlpSource
from .fake import FakeSource


def get_source(name: str) -> Source:
    if name == "fake":
        return FakeSource()
    if name == "ytdlp":
        return YtDlpSource()
    raise ValueError(f"unknown source '{name}'")
