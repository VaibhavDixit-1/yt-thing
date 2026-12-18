"""Offline deterministic source reading JSON fixture from YT_FAKE_SOURCE."""
from __future__ import annotations
import json
import os


class FakeSource:
    pause = 0.0

    def __init__(self):
        with open(os.environ["YT_FAKE_SOURCE"], encoding="utf-8") as f:
            self.data = json.load(f)

    def playlist(self, pid: str) -> dict:
        if pid in self.data.get("fail", []):
            raise RuntimeError("simulated network error")
        return dict(self.data["playlists"][pid])

    def video(self, vid: str) -> dict:
        if vid in self.data.get("fail", []):
            raise RuntimeError("simulated network error")
        v = self.data["videos"][vid]
        return {"title": v["title"], "entries": [{"id": vid, "title": v["title"], "dur": v["dur"]}]}
