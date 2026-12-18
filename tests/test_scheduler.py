"""Feature interaction tests for the cohesive 4-stage scheduler."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ytlib.cli import main  # noqa: E402


class SchedulerInteractions(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.void = self.tmp / "void"
        (self.void / "control" / "yt").mkdir(parents=True)
        self.fixture = self.tmp / "fixture.json"
        self._write_fixture(
            {
                "playlists": {
                    "PLA": {
                        "title": "Course A",
                        "skipped": 0,
                        "entries": [
                            {"id": "a1", "title": "A1", "dur": 600},
                            {"id": "a2", "title": "A2", "dur": 600},
                            {"id": "a3", "title": "A3", "dur": 600},
                            {"id": "a4", "title": "A4", "dur": 600},
                        ],
                    },
                    "PLB": {
                        "title": "Course B",
                        "skipped": 0,
                        "entries": [
                            {"id": "b1", "title": "B1", "dur": 900},
                            {"id": "b2", "title": "B2", "dur": 900},
                        ],
                    },
                    "PLL": {
                        "title": "Long Shuffle",
                        "skipped": 0,
                        "entries": [
                            {"id": "l1", "title": "Long 1", "dur": 5400},
                            {"id": "l2", "title": "Short 2", "dur": 300},
                        ],
                    },
                },
                "videos": {},
                "fail": [],
            }
        )
        os.environ["YT_FAKE_SOURCE"] = str(self.fixture)
        os.environ["YT_SEED"] = "1"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_fixture(self, data):
        self.fixture.write_text(json.dumps(data), encoding="utf-8")

    def _yt(self, date, *args):
        buf = []
        code = main(
            ["--void", str(self.void), "--source", "fake", "--no-prompt", "--date", date, *args],
            out=buf.append,
        )
        return code, "\n".join(buf)

    def test_target_not_blocked_by_hidden_daily_one(self):
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Study\n- https://www.youtube.com/playlist?list=PLA 30m\n",
            encoding="utf-8",
        )
        _, out = self._yt("2026-12-15")
        # 30m target with 10m videos picks 3 videos (30m), NOT 1!
        self.assertIn("A1", out)
        self.assertIn("A2", out)
        self.assertIn("A3", out)
        self.assertNotIn("A4", out)

    def test_due_with_colon_and_area_breadth_rotation(self):
        (self.void / "control" / "yt" / "config.md").write_text(
            "daily_videos: 2\ndaily_budget: 90m\n",
            encoding="utf-8",
        )
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Study\n"
            "- https://www.youtube.com/playlist?list=PLA 2/day\n"
            "- https://www.youtube.com/playlist?list=PLB 2/day\n",
            encoding="utf-8",
        )
        _, day1 = self._yt("2026-12-15")
        # Fair 2-pass round-robin: A1 and B1 (1 each), rather than A1+A2 starving PLB!
        self.assertIn("A1", day1)
        self.assertIn("B1", day1)
        self.assertNotIn("A2", day1)

    def test_due_date_paces_multi_video_automatically(self):
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Exam\n"
            "daily: 1\n"
            "- https://www.youtube.com/playlist?list=PLA due: 2026-12-16\n",
            encoding="utf-8",
        )
        # 40m left over 2 days (Dec 15, Dec 16) -> needs 20m/day -> 2 videos, ignoring inherited daily: 1!
        _, out = self._yt("2026-12-15")
        self.assertIn("A1", out)
        self.assertIn("A2", out)

    def test_shuffle_finishes_in_progress_chunk_first(self):
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Mix\n- https://www.youtube.com/playlist?list=PLL shuffle 30m\n",
            encoding="utf-8",
        )
        # Seed a resume point on l1 (Long 1, 90m -> 30m watched so far)
        state_path = self.void / "control" / "yt" / "state.json"
        state_path.write_text(
            json.dumps({"schema": 2, "resume": {"l1": 1800}, "chunks": {"l1": 1}}),
            encoding="utf-8",
        )
        _, out = self._yt("2026-12-15")
        self.assertIn("Long 1", out)
        self.assertIn("part 2/", out)

    def test_regen_respects_already_done_items_in_budget(self):
        (self.void / "control" / "yt" / "config.md").write_text(
            "daily_videos: 2\ndaily_budget: 60m\n",
            encoding="utf-8",
        )
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Study\n"
            "- https://www.youtube.com/playlist?list=PLA 2/day\n"
            "- https://www.youtube.com/playlist?list=PLB 1/day\n",
            encoding="utf-8",
        )
        self._yt("2026-12-15")
        self._yt("2026-12-15", "done", "1")
        _, out = self._yt("2026-12-15", "regen")
        # 1 already done today -> daily_videos=2 only allows 1 more item on regen
        active_lines = [l for l in out.splitlines() if l[:1].isdigit() and ("A" in l or "B" in l)]
        self.assertEqual(len(active_lines), 2)


if __name__ == "__main__":
    unittest.main()
