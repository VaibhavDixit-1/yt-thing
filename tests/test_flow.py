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

BOOKMARKS = """## Guitar
mode: ordered
daily: 2
target: 30m

- https://www.youtube.com/playlist?list=PLGUITAR

## GATE
mode: shuffle
target: 20m

### Signals
- [Signals](https://www.youtube.com/watch?v=x1234567&list=PLGATE) ordered due 2026-12-20
"""


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.void = Path(tempfile.mkdtemp())
        (self.void / "control" / "yt").mkdir(parents=True)
        self.set_bookmarks(BOOKMARKS)

    def tearDown(self):
        shutil.rmtree(self.void, ignore_errors=True)

    def set_bookmarks(self, text):
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(text, encoding="utf-8")

    def set_config(self, text):
        (self.void / "control" / "yt" / "config.md").write_text(text, encoding="utf-8")

    def yt(self, date, *args):
        buf = []
        main(
            ["--void", str(self.void), "--source", "fake", "--no-prompt", "--date", date, *args],
            out=buf.append,
        )
        return "\n".join(buf)

    def log(self):
        return (self.void / "control" / "yt" / "2026-yt-watchlog.md").read_text(encoding="utf-8")

    def test_time_logic_and_log(self):
        out = self.yt("2026-12-15")
        self.assertIn("Intro", out)
        self.assertIn("Open chords", out)
        self.assertNotIn("Strumming", out)
        log = self.log()
        self.assertIn("## Week 51", log)
        self.assertIn("### December 15th", log)
        self.assertIn("(https://youtu.be/g0000000001?list=PLGUITAR)", log)
        self.assertIn("watch_videos?video_ids=", log)

    def test_bookmarks_normalised(self):
        self.yt("2026-12-15")
        text = (self.void / "control" / "yt" / "yt-bookmarks.md").read_text(encoding="utf-8")
        self.assertIn("[Guitar course](https://www.youtube.com/playlist?list=PLGUITAR)", text)
        self.assertIn("[Signals](https://www.youtube.com/playlist?list=PLGATE) ordered due 2026-12-20", text)

    def test_idempotent_same_day(self):
        a = self.yt("2026-12-15")
        b = self.yt("2026-12-15")
        self.assertEqual(a.splitlines()[0], b.splitlines()[0])

    def test_done_undo_and_next_day(self):
        self.yt("2026-12-15")
        out = self.yt("2026-12-15", "done", "1")
        self.assertIn("✓", out)
        self.assertIn("- [x]", self.log())
        out = self.yt("2026-12-15", "undo")
        self.assertIn("undid done", out)
        self.assertNotIn("- [x]", self.log())

        self.yt("2026-12-15", "done", "all")
        out = self.yt("2026-12-16")
        self.assertIn("Strumming", out)
        self.assertNotIn("Intro", out)
        log = self.log()
        self.assertTrue(log.index("December 16th") < log.index("December 15th"))

    def test_cleanup_and_tick_sync(self):
        self.yt("2026-12-15")
        p = self.void / "control" / "yt" / "2026-yt-watchlog.md"
        p.write_text(p.read_text(encoding="utf-8").replace("- [ ] [Intro]", "- [x] [Intro]"), encoding="utf-8")
        out = self.yt("2026-12-15", "list")
        self.assertRegex(out, r"\d ✓ Intro")

        self.yt("2026-12-16")
        log = self.log()
        d15 = log[log.index("December 15th") :]
        self.assertEqual(len(re.findall(r"- \[ \]", d15)), 0)
        self.assertEqual(len(re.findall(r"- \[x\]", d15)), 1)

    def test_skip_more_and_easy(self):
        self.set_bookmarks(BOOKMARKS.replace("## GATE", "- https://www.youtube.com/playlist?list=PLSHORT 1\n\n## GATE"))
        self.set_config("daily_videos: 2\n")
        out = self.yt("2026-12-15")
        # PLSHORT was held back by daily_videos=2; skipping Intro promotes T one!
        n = [l for l in out.splitlines() if "Intro" in l][0].split()[0]
        out = self.yt("2026-12-15", "skip", n)
        self.assertIn("skipped", out)
        self.assertIn("T one", out)

        out = self.yt("2026-12-15", "more", "guitar")
        self.assertIn("Open chords", out)
        out = self.yt("2026-12-15", "easy")
        self.assertIn("Sig", out)

    def test_chunks_long_video(self):
        self.set_bookmarks("## Guitar\nmode: ordered\ntarget: 30m\n\n- https://www.youtube.com/playlist?list=PLGUITAR from 4\n")
        out = self.yt("2026-12-15")
        self.assertIn("part 1/", out)
        self.assertIn("0:00–30:00", out)
        self.assertIn("[25%]", self.log())
        self.yt("2026-12-15", "done", "1")
        out = self.yt("2026-12-16")
        self.assertIn("part 2/", out)
        self.assertIn("30:00–1:00:00", out)
        self.assertIn("t=1800", self.log())
        self.assertNotIn("Outro", out)

    def test_celebration_and_archive(self):
        self.set_bookmarks("## Misc\n- https://www.youtube.com/playlist?list=PLSHORT 2 archive\n")
        self.yt("2026-12-15")
        out = self.yt("2026-12-15", "done", "all")
        self.assertIn("finished: 2 videos", out)
        self.assertIn("✦ Finished: Tiny", self.log())
        btext = (self.void / "control" / "yt" / "yt-bookmarks.md").read_text(encoding="utf-8")
        self.assertIn("## Done", btext)
        self.assertIn("pause", btext)

    def test_rest_day_and_offline_and_dry(self):
        self.set_config("rest_day: sun\n")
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

        void2 = Path(tempfile.mkdtemp())
        try:
            (void2 / "control" / "yt").mkdir(parents=True)
            (void2 / "control" / "yt" / "yt-bookmarks.md").write_text(BOOKMARKS, encoding="utf-8")
            buf = []
            main(["--void", str(void2), "--source", "fake", "--no-prompt", "--date", "2026-12-15", "--dry"], out=buf.append)
            self.assertIn("dry run", "\n".join(buf))
            self.assertFalse((void2 / "control" / "yt" / "2026-yt-watchlog.md").exists())
            self.assertFalse((void2 / "control" / "yt" / "state.json").exists())
        finally:
            shutil.rmtree(void2, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
