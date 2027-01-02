"""Unit tests: URLs, time helpers, config.toml, playlists.toml, and schedule words."""
import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from types import SimpleNamespace

from ytlib import config, playlists, timeutil as T, urls  # noqa: E402
from ytlib.library import Library  # noqa: E402
from ytlib.models import Bookmark, Config  # noqa: E402
from ytlib.sources.ytdlp import YtDlpSource  # noqa: E402


class TestYtDlpSourceLazy(unittest.TestCase):
    def test_construction_defers_yt_dlp_import(self):
        try:
            source = YtDlpSource()
        except RuntimeError:
            self.skipTest("yt-dlp not available in this environment")
        # Construction checks availability only; the ~0.2s import waits for a fetch.
        self.assertIsNone(source._mod)
        self.assertFalse(source._mod_loaded)


class TestFirstCandidate(unittest.TestCase):
    def _lib(self, **bm_kw):
        entries = [
            {"id": "a", "t": "A", "d": -1},
            {"id": "b", "t": "B", "d": 10},
            {"id": "c", "t": "C", "d": 20},
            {"id": "d", "t": "D", "d": 30},
        ]
        state = SimpleNamespace(
            cache={"PLx": {"entries": entries, "fetched": "", "title": "", "skipped": 1}},
            watched={"c"},
            resume={},
        )
        lib = Library(SimpleNamespace(state=state))
        bm = Bookmark(
            key="PLx", kind="playlist", title="", area="", tag="", line_no=0, canon="", tokens_raw="",
            **bm_kw,
        )
        return lib, bm

    def test_matches_candidates_first(self):
        for kw in ({}, {"from_n": 2}, {"reverse": True}, {"reverse": True, "from_n": 2}):
            lib, bm = self._lib(**kw)
            expect = [e.id for e in lib.candidates(bm) if e.id != "b"]
            got = lib.first_candidate(bm, {"b"})
            self.assertEqual(got.id if got else None, expect[0] if expect else None)

    def test_hidden_and_from_counting(self):
        lib, bm = self._lib(from_n=2)
        # hidden "a" dropped first; from=2 then skips "b"; "c" is watched.
        self.assertEqual(lib.first_candidate(bm, set()).id, "d")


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


class TestConfig(unittest.TestCase):
    def test_typed_values_load(self):
        cfg, values, warns = config.load(
            'daily_videos = 4\ndaily_minutes = 60\nrest_day = "sun"\nauto_open = true\n'
        )
        self.assertEqual(warns, [])
        self.assertEqual(cfg.daily_videos, 4)
        self.assertEqual(cfg.daily_budget, 3600)
        self.assertEqual(cfg.rest_day, "sun")
        self.assertTrue(cfg.auto_open)

    def test_loud_warnings(self):
        _, _, warns = config.load('unknown_knob = 1\nrest_day = "funday"\ndaily_videos = "lots"\n')
        self.assertEqual(len(warns), 3)
        self.assertIn("unknown setting 'unknown_knob'", warns[0])
        self.assertIn("rest_day", warns[1])
        self.assertIn("daily_videos", warns[2])

    def test_set_value_converts_and_keeps_order(self):
        text = config.set_value(None, "daily_minutes", "2h")
        self.assertIn("daily_minutes = 120", text)
        self.assertLess(text.index("daily_videos"), text.index("daily_minutes"))
        with self.assertRaises(ValueError):
            config.set_value(None, "daily_minutes", "soon")


class TestPlaylists(unittest.TestCase):
    def build(self, text):
        return playlists.build(playlists.load_raw(text), Config())

    def test_area_defaults_and_entry_overrides(self):
        bms, warns = self.build(
            '[area.College]\ntarget_minutes = 45\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLone"\narea = "College"\n'
            'due = 2027-01-15\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLtwo"\narea = "College"\n'
            'daily = 2\nmode = "shuffle"\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLthree"\narea = "College"\n'
            'days = ["mon", "wed"]\nfrom = 3\nreverse = true\n'
        )
        self.assertEqual(warns, [])
        self.assertEqual(len(bms), 3)
        self.assertEqual(bms[0].due, dt.date(2027, 1, 15))
        self.assertEqual(bms[0].target, 2700)
        self.assertEqual(bms[1].daily, 2)
        self.assertEqual(bms[1].mode, "shuffle")
        self.assertEqual(bms[1].target, 2700)  # inherited from [area.College]
        self.assertEqual(bms[2].days, ["mon", "wed"])
        self.assertEqual(bms[2].from_n, 3)
        self.assertTrue(bms[2].reverse)

    def test_loud_warnings_name_the_entry(self):
        bms, warns = self.build(
            '[area.Misc]\nbogus = 1\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLone"\n'
            'due = "2027-99-99"\nfrobnicate = true\n\n'
            '[[playlist]]\nurl = "https://vimeo.com/1"\n'
        )
        self.assertEqual(len(bms), 1)
        joined = "\n".join(warns)
        self.assertIn("[area.Misc]: unknown setting 'bogus'", joined)
        self.assertIn("playlist #1: invalid date '2027-99-99'", joined)
        self.assertIn("playlist #1: unknown setting 'frobnicate'", joined)
        self.assertIn("playlist #2", joined)

    def test_duplicates_are_skipped(self):
        bms, warns = self.build(
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLx"\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLx"\n'
        )
        self.assertEqual(len(bms), 1)
        self.assertIn("duplicate of playlist #1", warns[0])

    def test_dump_round_trip(self):
        raw = playlists.load_raw(
            '[area.Guitar]\ndaily = 2\n\n'
            '[[playlist]]\nurl = "https://www.youtube.com/playlist?list=PLg"\n'
            'area = "Guitar"\ntitle = "Say \\"hi\\""\ndue = 2027-02-01\npaused = true\n'
        )
        again = playlists.load_raw(playlists.dump(raw))
        self.assertEqual(again.areas, raw.areas)
        self.assertEqual(again.playlists, raw.playlists)

    def test_schedule_words(self):
        changes, warns = playlists.parse_words(["2/day", "shuffle", "30m", "due", "2027-01-15", "days", "mon,wed"])
        self.assertEqual(warns, [])
        self.assertEqual(changes["daily"], 2)
        self.assertEqual(changes["mode"], "shuffle")
        self.assertEqual(changes["target_minutes"], 30)
        self.assertEqual(changes["due"], dt.date(2027, 1, 15))
        self.assertEqual(changes["days"], ["mon", "wed"])

        changes, warns = playlists.parse_words(["target=1h", "from=4", "pause", "on_complete=archive"])
        self.assertEqual(warns, [])
        self.assertEqual(changes["target_minutes"], 60)
        self.assertEqual(changes["from"], 4)
        self.assertTrue(changes["paused"])
        self.assertEqual(changes["on_complete"], "archive")

        _, warns = playlists.parse_words(["bogus_tok", "daily=many"])
        self.assertEqual(len(warns), 2)


if __name__ == "__main__":
    unittest.main()
