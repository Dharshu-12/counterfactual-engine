"""Run with:  python -m pytest tests -q   (pip install pytest first)"""
import glob
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


def test_home_runs():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not at.exception


def test_every_page_runs():
    for f in sorted(glob.glob(str(ROOT / "pages" / "*.py"))):
        at = AppTest.from_file(f, default_timeout=30).run()
        assert not at.exception, f
