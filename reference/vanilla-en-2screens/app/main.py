"""The same server as reference/vanilla-en, with the UI from this directory.

The code runs in this module, so STATIC_DIR points to our own static/.
"""

from pathlib import Path

_source = Path(__file__).resolve().parents[2] / "vanilla-en" / "app" / "main.py"
exec(compile(_source.read_text(encoding="utf-8"), str(_source), "exec"))
