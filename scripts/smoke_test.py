"""Tool-calling check: can a local model create files and run pytest through OpenCode?

Usage (from the activated project venv):
    python scripts/smoke_test.py gpt-oss:20b

Needs the OLLAMA_URL environment variable, e.g. http://localhost:11434.
The OpenCode event log is saved to runs/smoke/. Exit code 0 means the model passed.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROMPT = (
    "Create a file add.py with a function add(a, b) that returns a + b. "
    "Create test_add.py with a pytest test for it. "
    "Then run pytest and tell me the result."
)
TIMEOUT_S = 420


def scrub_home(log_path: Path) -> None:
    """Replace the home folder in the log with ~ so logs can be published."""
    home = str(Path.home())
    text = log_path.read_text(encoding="utf-8")
    # Paths appear both as plain text and JSON-escaped (backslashes doubled).
    for variant in (home.replace("\\", "\\\\"), home, home.replace("\\", "/")):
        text = text.replace(variant, "~")
    log_path.write_text(text, encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    model = sys.argv[1]

    if not os.environ.get("OLLAMA_URL"):
        print("Set OLLAMA_URL, e.g. http://localhost:11434")
        return 2
    opencode = shutil.which("opencode")
    if not opencode:
        print("opencode not found in PATH")
        return 2

    # The agent must see the project venv's python and pytest first.
    env = dict(os.environ)
    env["OPENCODE_CONFIG"] = str(REPO / "opencode.json")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]

    workdir = Path(tempfile.mkdtemp(prefix="smoke-"))
    log_dir = REPO / "runs" / "smoke"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_path = log_dir / f"{stamp}-{model.replace(':', '_')}.jsonl"

    print(f"model:   {model}")
    print(f"workdir: {workdir}")
    start = time.time()
    with open(log_path, "w", encoding="utf-8") as log:
        try:
            subprocess.run(
                [opencode, "run", "--standalone", "--auto", "--format", "json",
                 "-m", f"ollama/{model}", PROMPT],
                cwd=workdir, env=env, stdout=log, stderr=subprocess.STDOUT,
                timeout=TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            print(f"timeout after {TIMEOUT_S} s")
    seconds = round(time.time() - start)
    scrub_home(log_path)

    # Judge by our own pytest run, not by what the model says it did.
    files_ok = (workdir / "add.py").exists() and (workdir / "test_add.py").exists()
    tests_ok = False
    if files_ok:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=workdir, capture_output=True, text=True,
        )
        tests_ok = result.returncode == 0

    passed = files_ok and tests_ok
    print(f"seconds: {seconds}")
    print(f"files:   {'ok' if files_ok else 'missing'}")
    print(f"pytest:  {'green' if tests_ok else 'not green'}")
    print(f"log:     {log_path.relative_to(REPO)}")
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
