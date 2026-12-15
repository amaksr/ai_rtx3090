"""Helpers shared by the scripts."""

import os
from pathlib import Path


def path_variants(path: Path) -> list[str]:
    """A path as it can appear in logs: JSON-escaped, plain and with forward slashes."""
    plain = str(path)
    variants = [plain.replace("\\", "\\\\"), plain, plain.replace("\\", "/")]
    # Git Bash spells C:\Users as /c/Users.
    if len(plain) > 2 and plain[1] == ":":
        variants.append("/" + plain[0].lower() + plain[2:].replace("\\", "/"))
    return variants


def scrub_home(log_path: Path) -> None:
    """Replace the home folder in the log with ~ so logs can be published.

    The Strata API key, if set, is replaced too: the agent's shell can see it.
    """
    text = log_path.read_text(encoding="utf-8", errors="replace")
    for variant in path_variants(Path.home()):
        text = text.replace(variant, "~")
    key = os.environ.get("STRATA_API_KEY")
    if key:
        text = text.replace(key, "***")
    log_path.write_text(text, encoding="utf-8")
