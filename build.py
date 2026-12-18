#!/usr/bin/env python3
"""Bundle ytlib into a single standalone executable Python file: dist/yt.py."""
from __future__ import annotations
import shutil
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist" / "yt.py"


def build() -> Path:
    DIST.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        shutil.copytree(
            ROOT / "ytlib",
            stage / "ytlib",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        (stage / "__main__.py").write_text(
            "from ytlib.cli import main\nraise SystemExit(main())\n",
            encoding="utf-8",
        )
        zipapp.create_archive(stage, target=DIST, interpreter="/usr/bin/env python3", compressed=True)
    DIST.chmod(0o755)
    return DIST


if __name__ == "__main__":
    out = build()
    print(f"built {out} ({out.stat().st_size} bytes)")
