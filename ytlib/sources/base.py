"""Source interface for playlist and video fetching."""
from __future__ import annotations
from typing import Protocol


class Source(Protocol):
    pause: float

    def playlist(self, pid: str) -> dict: ...
    def video(self, vid: str) -> dict: ...
