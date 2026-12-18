"""Unit tests for URLs, unified config/bookmark parser, and loud validation."""
import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ytlib import parser, timeutil as T, urls  # noqa: E402


class TestUrls(unittest.TestCase):
    def test_accepted_forms(self):
        self.assertEqual(urls.parse("https://youtu.be/abcdefghijk").kind, "video")
        self.assertEqual(urls.parse("https://www.youtube.com/watch?v=abcdefghijk&list=PLx").id, "PLx")
        self.assertEqual(urls.parse("https://music.youtube.com/playlist?list=PLmusic123").id, "PLmusic123")
        self.assertEqual(urls.parse("https://youtube.com/shorts/abcdefghijk").id, "abcdefghijk")

    def test_rejected_forms(self):
        for bad in (
            "https://www.youtube.com/playlist?list=RDabc",
            "https://www.youtube.com/playlist?list=WL",
            "https://www.youtube.com/playlist?list=LL",
            "https://www.youtube.com/@somechannel",
            "https://vimeo.com/123456",
        ):
            with self.assertRaises(ValueError):
                urls.parse(bad)


class TestTimeUtil(unittest.TestCase):
    def test_durations(self):
        self.assertEqual(T.parse_dur("1h30m"), 5400)
        self.assertIsNone(T.parse_dur("30"))
        self.assertEqual(T.parse_dur("30", bare="m"), 1800)
        self.assertEqual(T.fmt_dur(3900), "1h05m")


class TestParser(unittest.TestCase):
    def test_unified_forgiving_tokens(self):
        cfg, warns, _ = parser.parse_config("daily_total: 4\ntarget_total: 1h\nrest_day: sun\n")
        self.assertEqual(warns, [])
        self.assertEqual(cfg.daily_videos, 4)
        self.assertEqual(cfg.daily_budget, 3600)
        self.assertEqual(cfg.rest_day, "sun")

        bms, bwarns = parser.parse_bookmarks(
            "## College\n"
            "target: 45m\n"
            "- https://www.youtube.com/playlist?list=PLone due: 2027-01-15\n"
            "- https://www.youtube.com/playlist?list=PLtwo by 2027-02-01 2/day shuffle\n"
            "### Sub\n"
            "- https://www.youtube.com/playlist?list=PLthree days: mon,wed from: 3 reverse\n",
            cfg,
        )
        self.assertEqual(bwarns, [])
        self.assertEqual(len(bms), 3)
        self.assertEqual(bms[0].due, dt.date(2027, 1, 15))
        self.assertEqual(bms[0].target, 2700)
        self.assertEqual(bms[1].due, dt.date(2027, 2, 1))
        self.assertEqual(bms[1].daily, 2)
        self.assertEqual(bms[1].mode, "shuffle")
        self.assertEqual(bms[2].target, 2700)  # inherited from ## College
        self.assertEqual(bms[2].days, ["mon", "wed"])
        self.assertEqual(bms[2].from_n, 3)
        self.assertTrue(bms[2].reverse)

    def test_loud_warnings_never_silent(self):
        cfg, cwarns, _ = parser.parse_config("unknown_knob: 123\nrest_day: funday\n")
        self.assertEqual(len(cwarns), 2)
        self.assertIn("line 1", cwarns[0])
        self.assertIn("line 2", cwarns[1])

        _, bwarns = parser.parse_bookmarks(
            "## Area\n"
            "bogus: 1\n"
            "- https://www.youtube.com/playlist?list=PLone due: 2027-99-99 frob\n",
            cfg,
        )
        self.assertEqual(len(bwarns), 3)
        self.assertIn("line 2", bwarns[0])
        self.assertIn("line 3", bwarns[1])
        self.assertIn("line 3", bwarns[2])


if __name__ == "__main__":
    unittest.main()
