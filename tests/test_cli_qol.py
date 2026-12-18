"""Tests for CLI QOL commands (add, set, pause, rm, config, check), onboarding, and standalone build."""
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


class CliQolTests(unittest.TestCase):
    def setUp(self):
        self.void = Path(tempfile.mkdtemp())
        (self.void / "control" / "yt").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.void, ignore_errors=True)

    def _run(self, date, *args, interactive=False, answers=None):
        buf = []
        ans_iter = iter(answers or [])

        def ask(prompt):
            buf.append(prompt)
            return next(ans_iter, "")

        if not interactive:
            code = main(
                ["--void", str(self.void), "--source", "fake", "--no-prompt", "--date", date, *args],
                out=buf.append,
                ask_fn=ask,
            )
            return code, "\n".join(buf)

        # Simulate interactive TTY flow via build_ctx + dispatch
        flags = {
            "dry": False, "date": date, "void": str(self.void),
            "no_prompt": False, "source": "fake", "seed": "1", "verbose": False, "help": False,
        }
        ctx = build_ctx(flags, out=buf.append, ask_fn=ask)
        ctx.interactive = True
        cmd = list(args) if args else ["run"]
        ok = dispatch(ctx, cmd)
        ctx.commit()
        ctx.flush_messages()
        return (0 if ok else 2), "\n".join(buf)

    def test_add_set_pause_unpause_rm_from_cli(self):
        code, out = self._run("2026-12-15", "add", "https://www.youtube.com/playlist?list=PLGUITAR", "Guitar", "2/day")
        self.assertEqual(code, 0)
        self.assertIn("added to Guitar: Guitar course", out)
        self.assertIn("ordered · 2/day", out)

        code, out = self._run("2026-12-15", "set", "Guitar", "shuffle", "45m")
        self.assertEqual(code, 0)
        self.assertIn("shuffle · ~45m/day", out)

        self._run("2026-12-15", "pause", "Guitar")
        btext = (self.void / "control" / "yt" / "yt-bookmarks.md").read_text(encoding="utf-8")
        self.assertIn("pause", btext)

        self._run("2026-12-15", "unpause", "Guitar")
        btext = (self.void / "control" / "yt" / "yt-bookmarks.md").read_text(encoding="utf-8")
        self.assertNotIn("pause", btext)

        self._run("2026-12-15", "rm", "Guitar")
        btext = (self.void / "control" / "yt" / "yt-bookmarks.md").read_text(encoding="utf-8")
        self.assertNotIn("PLGUITAR", btext)

    def test_pasted_unconfigured_link_prompts_and_explains(self):
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Inbox\n- https://www.youtube.com/playlist?list=PLGUITAR\n",
            encoding="utf-8",
        )
        code, out = self._run("2026-12-15", interactive=True, answers=["2/day shuffle"])
        self.assertEqual(code, 0)
        self.assertIn("New bookmark: Guitar course", out)
        self.assertIn("understood as: ordered · 1/day (default)", out)
        self.assertIn("saved: Guitar course -> shuffle · 2/day", out)
        btext = (self.void / "control" / "yt" / "yt-bookmarks.md").read_text(encoding="utf-8")
        self.assertIn("2/day shuffle", btext)

    def test_check_and_config_cli(self):
        code, out = self._run("2026-12-15", "config", "daily_budget", "2h")
        self.assertEqual(code, 0)
        self.assertIn("set daily_budget: 2h", out)

        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Guitar\n- https://www.youtube.com/playlist?list=PLGUITAR bogus_tok\n",
            encoding="utf-8",
        )
        code, out = self._run("2026-12-15", "check")
        self.assertEqual(code, 2)
        self.assertIn("unknown token 'bogus_tok'", out)

        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Guitar\n- https://www.youtube.com/playlist?list=PLGUITAR 2/day\n",
            encoding="utf-8",
        )
        code, out = self._run("2026-12-15", "check")
        self.assertEqual(code, 0)
        self.assertIn("OK (0 warnings)", out)
        self.assertIn("ordered · 2/day", out)

    def test_legacy_v1_config_note_and_prune(self):
        (self.void / "control" / "yt" / "config.md").write_text(
            "daily_total: 4\ntarget_total: 2h\nmin: 70%\nmax: 130%\nchunk_min: 10m\nboost_cap: 2x\n"
            "bars: unicode\nfeatures: all\n",
            encoding="utf-8",
        )
        code, out = self._run("2026-12-15", "check")
        self.assertEqual(code, 0)
        self.assertIn("retired v1 setting", out)
        self.assertNotIn("unknown setting 'min'", out)

        code, out = self._run("2026-12-15", "config", "prune")
        self.assertEqual(code, 0)
        self.assertIn("pruned", out)
        pruned = (self.void / "control" / "yt" / "config.md").read_text(encoding="utf-8")
        self.assertIn("daily_videos: 4", pruned)
        self.assertIn("daily_budget: 2h", pruned)
        self.assertNotIn("boost_cap:", pruned)

    def test_standalone_bundle_runs(self):
        dist = bundler.build()
        self.assertTrue(dist.exists())
        (self.void / "control" / "yt" / "yt-bookmarks.md").write_text(
            "## Guitar\n- https://www.youtube.com/playlist?list=PLGUITAR 2/day\n",
            encoding="utf-8",
        )
        res = subprocess.run(
            [sys.executable, str(dist), "--void", str(self.void), "--source", "fake", "--no-prompt", "--date", "2026-12-15"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("Intro", res.stdout)
        self.assertIn("Open chords", res.stdout)


if __name__ == "__main__":
    unittest.main()
