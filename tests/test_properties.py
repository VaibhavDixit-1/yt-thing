"""Property tests over random FakeSource fixtures for the daily scheduler."""
import datetime as dt
import json
import os
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ytlib.cli import main  # noqa: E402
from ytlib.state import State  # noqa: E402


class SchedulerProperties(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.void = self.tmp / "void"
        (self.void / "control" / "yt").mkdir(parents=True)
        self.fixture = self.tmp / "fixture.json"
        os.environ["YT_FAKE_SOURCE"] = str(self.fixture)
        os.environ.pop("YT_SEED", None)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _yt(self, date, *args):
        buf = []
        code = main(
            ["--void", str(self.void), "--source", "fake", "--no-prompt", "--date", date, *args],
            out=buf.append,
        )
        return code, "\n".join(buf)

    def _load_today(self):
        st = json.loads((self.void / "control" / "yt" / "state.json").read_text(encoding="utf-8"))
        return st.get("today", {})

    def test_property_caps_and_no_duplicate_ids(self):
        rng = random.Random(42)
        for trial in range(12):
            shutil.rmtree(self.void / "control" / "yt", ignore_errors=True)
            (self.void / "control" / "yt").mkdir(parents=True)

            daily_videos = rng.choice([1, 2, 4, 6])
            daily_budget_min = rng.choice([30, 60, 90])
            (self.void / "control" / "yt" / "config.md").write_text(
                f"daily_videos: {daily_videos}\ndaily_budget: {daily_budget_min}m\n",
                encoding="utf-8",
            )

            playlists = {}
            bm_lines = ["## Random"]
            n_pl = rng.randint(2, 5)
            for p_idx in range(n_pl):
                pid = f"PLR{trial}_{p_idx}"
                entries = [
                    {
                        "id": f"v_{trial}_{p_idx}_{e_idx}",
                        "title": f"Vid {p_idx}-{e_idx}",
                        "dur": rng.choice([300, 600, 900, 1800, 2400, 3600]),
                    }
                    for e_idx in range(rng.randint(2, 6))
                ]
                playlists[pid] = {"title": f"List {p_idx}", "skipped": 0, "entries": entries}
                tok = rng.choice(["", "2/day", "30m", "shuffle", "due 2026-12-22"])
                bm_lines.append(f"- https://www.youtube.com/playlist?list={pid} {tok}".strip())

            self.fixture.write_text(
                json.dumps({"playlists": playlists, "videos": {}, "fail": []}),
                encoding="utf-8",
            )
            (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
                "\n".join(bm_lines) + "\n", encoding="utf-8"
            )

            self._yt("2026-12-15")
            today = self._load_today()
            items = today.get("items", [])

            # Property 1: No duplicate video IDs in a day's plan
            vids = [p["vid"] for p in items]
            self.assertEqual(len(vids), len(set(vids)), f"Duplicate IDs in trial {trial}: {vids}")

            # Property 2: Caps never exceeded beyond first-pick-of-empty-day rule
            self.assertLessEqual(len(items), daily_videos)
            total_dur = sum(p["dur"] for p in items)
            if len(items) > 1:
                self.assertLessEqual(
                    total_dur,
                    daily_budget_min * 60,
                    f"Budget exceeded with >1 item in trial {trial}: {total_dur} > {daily_budget_min*60}",
                )

    def test_property_feasible_due_finishes_on_time(self):
        rng = random.Random(101)
        for trial in range(6):
            shutil.rmtree(self.void / "control" / "yt", ignore_errors=True)
            (self.void / "control" / "yt").mkdir(parents=True)

            (self.void / "control" / "yt" / "config.md").write_text(
                "daily_videos: 6\ndaily_budget: 90m\n",
                encoding="utf-8",
            )
            # Total <= 180m and <= 8 videos over 4 days (Dec 15..18) -> feasible!
            entries = [
                {
                    "id": f"d_{trial}_{i}",
                    "title": f"DueVid {i}",
                    "dur": rng.choice([600, 900, 1200]),
                }
                for i in range(rng.randint(4, 7))
            ]
            self.fixture.write_text(
                json.dumps(
                    {
                        "playlists": {"PLDUE": {"title": "Due Course", "skipped": 0, "entries": entries}},
                        "videos": {},
                        "fail": [],
                    }
                ),
                encoding="utf-8",
            )
            (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
                "## Exam\n- https://www.youtube.com/playlist?list=PLDUE due 2026-12-18\n",
                encoding="utf-8",
            )

            start = dt.date(2026, 12, 15)
            for offset in range(4):
                d = (start + dt.timedelta(days=offset)).isoformat()
                self._yt(d)
                self._yt(d, "done", "all")

            st = json.loads((self.void / "control" / "yt" / "state.json").read_text(encoding="utf-8"))
            watched = set(st.get("watched", {}).keys())
            for e in entries:
                self.assertIn(e["id"], watched, f"Due entry {e['id']} not finished on time in trial {trial}")

    def test_property_every_active_playlist_served_within_k_days(self):
        # 4 active playlists, daily_videos=2 -> every playlist must be served within K=3 days
        (self.void / "control" / "yt" / "config.md").write_text(
            "daily_videos: 2\ndaily_budget: 90m\n",
            encoding="utf-8",
        )
        playlists = {}
        bm_lines = ["## Rotation"]
        for i in range(4):
            pid = f"PLROT{i}"
            playlists[pid] = {
                "title": f"Rot {i}",
                "skipped": 0,
                "entries": [{"id": f"r_{i}_{j}", "title": f"R{i}_{j}", "dur": 600} for j in range(5)],
            }
            bm_lines.append(f"- https://www.youtube.com/playlist?list={pid}")

        self.fixture.write_text(
            json.dumps({"playlists": playlists, "videos": {}, "fail": []}),
            encoding="utf-8",
        )
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "\n".join(bm_lines) + "\n", encoding="utf-8"
        )

        served = set()
        start = dt.date(2026, 12, 15)
        for offset in range(3):
            d = (start + dt.timedelta(days=offset)).isoformat()
            self._yt(d)
            today = self._load_today()
            for p in today.get("items", []):
                served.add(p["key"])
            self._yt(d, "done", "all")

        self.assertEqual(served, set(playlists.keys()))


if __name__ == "__main__":
    unittest.main()
