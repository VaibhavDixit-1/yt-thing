"""CLI QOL commands (add, set, pause, rm, config, check), onboarding, and standalone build."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["YT_FAKE_SOURCE"] = str(ROOT / "tests" / "fixtures" / "fake.json")

import build as bundler  # noqa: E402
from ytlib.cli import build as build_ctx, dispatch, main  # noqa: E402

GUITAR = 'url = "https://www.youtube.com/playlist?list=PLGUITAR"\n'


class CliQolTests(unittest.TestCase):
    def setUp(self):
        self.data_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def _playlists(self):
        return (self.data_dir / "playlists.toml").read_text(encoding="utf-8")

    def _write_playlists(self, text):
        (self.data_dir / "playlists.toml").write_text(text, encoding="utf-8")

    def _run(self, date, *args, interactive=False, answers=None):
        buf = []
        ans_iter = iter(answers or [])

        def ask(prompt):
            buf.append(prompt)
            return next(ans_iter, "")

        if not interactive:
            code = main(
                ["--data-dir", str(self.data_dir), "--source", "fake", "--no-prompt", "--date", date, *args],
                out=buf.append,
                ask_fn=ask,
            )
            return code, "\n".join(buf)

        flags = {
            "dry": False, "date": date, "data_dir": str(self.data_dir),
            "no_prompt": False, "source": "fake", "seed": "1", "verbose": False, "help": False,
        }
        ctx = build_ctx(flags, out=buf.append, ask_fn=ask)
        ctx.interactive = True
        ok = dispatch(ctx, list(args) if args else ["run"])
        ctx.commit()
        ctx.flush_messages()
        return (0 if ok else 2), "\n".join(buf)

    def test_add_set_pause_unpause_rm_from_cli(self):
        code, out = self._run("2026-12-15", "add", "https://www.youtube.com/playlist?list=PLGUITAR", "Guitar", "2/day")
        self.assertEqual(code, 0)
        self.assertIn("added to Guitar: Guitar course", out)
        self.assertIn("ordered · 2/day", out)
        self.assertIn('area = "Guitar"', self._playlists())

        code, out = self._run("2026-12-15", "set", "Guitar", "shuffle", "45m")
        self.assertEqual(code, 0)
        self.assertIn("shuffle · ~45m/day", out)
        self.assertNotIn("daily = 2", self._playlists())

        self._run("2026-12-15", "pause", "Guitar")
        self.assertIn("paused = true", self._playlists())

        self._run("2026-12-15", "unpause", "Guitar")
        self.assertNotIn("paused", self._playlists())

        self._run("2026-12-15", "rm", "Guitar")
        self.assertNotIn("PLGUITAR", self._playlists())

    def test_pasted_unconfigured_link_prompts_and_explains(self):
        self._write_playlists("[[playlist]]\n" + GUITAR)
        code, out = self._run("2026-12-15", interactive=True, answers=["2/day shuffle"])
        self.assertEqual(code, 0)
        self.assertIn("New playlist: Guitar course", out)
        self.assertIn("understood as: ordered · 1/day (default)", out)
        self.assertIn("saved: Guitar course -> shuffle · 2/day", out)
        text = self._playlists()
        self.assertIn("daily = 2", text)
        self.assertIn('mode = "shuffle"', text)

    def test_check_and_config_cli(self):
        code, out = self._run("2026-12-15", "config", "daily_minutes", "2h")
        self.assertEqual(code, 0)
        self.assertIn("set daily_minutes: 2h", out)
        self.assertIn("daily_minutes = 120", (self.data_dir / "config.toml").read_text(encoding="utf-8"))

        self._write_playlists("[[playlist]]\n" + GUITAR + "bogus_tok = true\n")
        code, out = self._run("2026-12-15", "check")
        self.assertEqual(code, 2)
        self.assertIn("unknown setting 'bogus_tok'", out)

        self._write_playlists("[[playlist]]\n" + GUITAR + "daily = 2\n")
        code, out = self._run("2026-12-15", "check")
        self.assertEqual(code, 0)
        self.assertIn("OK (0 warnings)", out)
        self.assertIn("ordered · 2/day", out)

    def test_bad_config_value_is_loud(self):
        (self.data_dir / "config.toml").write_text('daily_videos = "lots"\n', encoding="utf-8")
        code, out = self._run("2026-12-15", "check")
        self.assertEqual(code, 2)
        self.assertIn("daily_videos: invalid whole number 'lots'", out)

    def test_toml_syntax_error_stops_with_message(self):
        self._write_playlists("[[playlist]\nurl = \n")
        buf = []
        with self.assertRaises(SystemExit) as cm:
            main(
                ["--data-dir", str(self.data_dir), "--source", "fake", "--no-prompt", "--date", "2026-12-15", "check"],
                out=buf.append,
            )
        self.assertEqual(cm.exception.code, 2)
        msg = "\n".join(buf)
        self.assertIn("yt:", msg)
        self.assertIn("playlists.toml", msg)
        self.assertIn("line 1", msg)

    def test_standalone_bundle_runs(self):
        dist = bundler.build()
        self.assertTrue(dist.exists())
        self._write_playlists("[[playlist]]\n" + GUITAR + "daily = 2\n")
        res = subprocess.run(
            [sys.executable, str(dist), "--data-dir", str(self.data_dir), "--source", "fake", "--no-prompt", "--date", "2026-12-15"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("Intro", res.stdout)
        self.assertIn("Open chords", res.stdout)


if __name__ == "__main__":
    unittest.main()
