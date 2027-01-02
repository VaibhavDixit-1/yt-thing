"""End-to-end flow tests on FakeSource. Run: python3 -m unittest discover -s tests"""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["YT_FAKE_SOURCE"] = str(ROOT / "tests" / "fixtures" / "fake.json")
os.environ["YT_SEED"] = "1"

from ytlib.cli import main  # noqa: E402

PLAYLISTS = """[area.Guitar]
mode = "ordered"
daily = 2
target_minutes = 30

[[playlist]]
url = "https://www.youtube.com/playlist?list=PLGUITAR"
area = "Guitar"

[area.GATE]
mode = "shuffle"
target_minutes = 20

[[playlist]]
url = "https://www.youtube.com/watch?v=x1234567&list=PLGATE"
area = "GATE"
title = "Signals"
due = 2026-12-20
"""


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.data_dir = Path(tempfile.mkdtemp())
        self.set_playlists(PLAYLISTS)

    def tearDown(self):
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def set_playlists(self, text):
        (self.data_dir / "playlists.toml").write_text(text, encoding="utf-8")

    def set_config(self, text):
        (self.data_dir / "config.toml").write_text(text, encoding="utf-8")

    def yt(self, date, *args):
        buf = []
        main(
            ["--data-dir", str(self.data_dir), "--source", "fake", "--no-prompt", "--date", date, *args],
            out=buf.append,
        )
        return "\n".join(buf)

    def watchlog(self):
        return (self.data_dir / "2026-yt-watchlog.md").read_text(encoding="utf-8")

    def test_time_logic_and_log(self):
        out = self.yt("2026-12-15")
        self.assertIn("Intro", out)
        self.assertIn("Open chords", out)
        self.assertNotIn("Strumming", out)
        log = self.watchlog()
        self.assertIn("## Week 51", log)
        self.assertIn("### December 15th", log)
        self.assertIn("(https://youtu.be/g0000000001?list=PLGUITAR)", log)
        self.assertIn("watch_videos?video_ids=", log)
        self.assertIn('<!--yt {"v":"g0000000001","s":0,"e":null} -->', log)

    def test_titles_backfilled_into_playlists(self):
        self.yt("2026-12-15")
        text = (self.data_dir / "playlists.toml").read_text(encoding="utf-8")
        self.assertIn('title = "Guitar course"', text)
        self.assertIn("due = 2026-12-20", text)
        self.assertIn('title = "Signals"', text)

    def test_idempotent_same_day(self):
        a = self.yt("2026-12-15")
        b = self.yt("2026-12-15")
        self.assertEqual(a.splitlines()[0], b.splitlines()[0])

    def test_done_undo_and_next_day(self):
        self.yt("2026-12-15")
        out = self.yt("2026-12-15", "done", "1")
        self.assertIn("✓", out)
        self.assertIn("- [x]", self.watchlog())
        out = self.yt("2026-12-15", "undo")
        self.assertIn("undid done", out)
        self.assertNotIn("- [x]", self.watchlog())

        self.yt("2026-12-15", "done", "all")
        out = self.yt("2026-12-16")
        self.assertIn("Strumming", out)
        self.assertNotIn("Intro", out)
        log = self.watchlog()
        self.assertTrue(log.index("December 16th") < log.index("December 15th"))

    def test_cleanup_and_tick_sync(self):
        self.yt("2026-12-15")
        p = self.data_dir / "2026-yt-watchlog.md"
        p.write_text(p.read_text(encoding="utf-8").replace("- [ ] [Intro]", "- [x] [Intro]"), encoding="utf-8")
        out = self.yt("2026-12-15", "list")
        self.assertRegex(out, r"\d ✓ Intro")

        self.yt("2026-12-16")
        log = self.watchlog()
        d15 = log[log.index("December 15th"):]
        self.assertEqual(len(re.findall(r"- \[ \]", d15)), 0)
        self.assertEqual(len(re.findall(r"- \[x\]", d15)), 1)

    def test_prev_year_tick_inside_window_applies_next_year(self):
        (self.data_dir / "2025-yt-watchlog.md").write_text(
            '# 2025 YouTube log\n\n## Week 51\n### December 20th\n'
            '- [x] [Intro](https://youtu.be/g0000000001?list=PLGUITAR) 12m '
            '<!--yt {"v":"g0000000001","s":0,"e":null} -->\n',
            encoding="utf-8",
        )
        out = self.yt("2026-01-05")  # 16 days later: inside the 30-day tick window
        self.assertNotIn("Intro", out)
        self.assertIn("Open chords", out)

    def test_prev_year_tick_outside_window_is_ignored(self):
        (self.data_dir / "2025-yt-watchlog.md").write_text(
            '# 2025 YouTube log\n\n## Week 51\n### December 20th\n'
            '- [x] [Intro](https://youtu.be/g0000000001?list=PLGUITAR) 12m '
            '<!--yt {"v":"g0000000001","s":0,"e":null} -->\n',
            encoding="utf-8",
        )
        out = self.yt("2026-02-15")  # 57 days later: outside the window
        self.assertIn("Intro", out)

    def test_why_before_new_day_generation_does_not_show_old_picks(self):
        self.yt("2026-12-15")
        # New logical day, but `why` runs before `run`: it must not relabel
        # yesterday's stored picks as today's.
        out = self.yt("2026-12-16", "why")
        self.assertNotIn("today:", out)
        self.assertIn("not generated yet", out)

        # Once the day is generated, why reports the new picks normally.
        self.yt("2026-12-16")
        out = self.yt("2026-12-16", "why")
        self.assertIn("today:", out)

    def test_skip_more_and_easy(self):
        # PLSHORT sits in Guitar, like the old markdown test's link before ## GATE:
        # it is held back by daily_videos=2, so skipping Intro promotes T one.
        self.set_playlists(
            PLAYLISTS
            + '\n[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLSHORT"\narea = "Guitar"\ndaily = 1\n'
        )
        self.set_config("daily_videos = 2\n")
        out = self.yt("2026-12-15")
        n = [l for l in out.splitlines() if "Intro" in l][0].split()[0]
        out = self.yt("2026-12-15", "skip", n)
        self.assertIn("skipped", out)
        self.assertIn("T one", out)

        out = self.yt("2026-12-15", "more", "guitar")
        self.assertIn("Open chords", out)
        out = self.yt("2026-12-15", "easy")
        # T one was promoted and T two is the shortest unwatched video left.
        self.assertIn("T two", out)
        self.assertIn("manual: easy", out)

    def test_chunks_long_video(self):
        self.set_playlists(
            '[area.Guitar]\nmode = "ordered"\ntarget_minutes = 30\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLGUITAR"\narea = "Guitar"\nfrom = 4\n'
        )
        out = self.yt("2026-12-15")
        self.assertIn("part 1/", out)
        self.assertIn("0:00–30:00", out)
        self.assertIn("[25%]", self.watchlog())
        self.yt("2026-12-15", "done", "1")
        out = self.yt("2026-12-16")
        self.assertIn("part 2/", out)
        self.assertIn("30:00–1:00:00", out)
        self.assertIn("t=1800", self.watchlog())
        self.assertNotIn("Outro", out)

    def test_celebration_and_archive(self):
        self.set_playlists(
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLSHORT"\n'
            'area = "Misc"\ndaily = 2\non_complete = "archive"\n'
        )
        self.yt("2026-12-15")
        out = self.yt("2026-12-15", "done", "all")
        self.assertIn("finished: 2 videos", out)
        self.assertIn("✦ Finished: Tiny", self.watchlog())
        text = (self.data_dir / "playlists.toml").read_text(encoding="utf-8")
        self.assertIn("paused = true", text)

    def test_rest_day_and_offline_and_dry(self):
        self.set_config('rest_day = "sun"\n')
        out = self.yt("2026-12-20")
        self.assertIn("rest day", out)

        self.set_config("")
        self.yt("2026-12-15")
        os.environ["YT_FAKE_SOURCE"] = str(ROOT / "tests" / "fixtures" / "fake_fail.json")
        try:
            out = self.yt("2026-12-15", "refresh")
            self.assertIn("offline: using cache", out)
        finally:
            os.environ["YT_FAKE_SOURCE"] = str(ROOT / "tests" / "fixtures" / "fake.json")

        dry_dir = Path(tempfile.mkdtemp())
        try:
            (dry_dir / "playlists.toml").write_text(PLAYLISTS, encoding="utf-8")
            buf = []
            main(["--data-dir", str(dry_dir), "--source", "fake", "--no-prompt", "--date", "2026-12-15", "--dry"], out=buf.append)
            self.assertIn("dry run", "\n".join(buf))
            self.assertFalse((dry_dir / "2026-yt-watchlog.md").exists())
            self.assertFalse((dry_dir / "state.json").exists())
        finally:
            shutil.rmtree(dry_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
