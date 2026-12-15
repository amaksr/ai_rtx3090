"""Tool-calling check: can a local model create files and run pytest through OpenCode?

Usage (with OLLAMA_URL set, e.g. http://localhost:11434):
    python scripts/smoke_test.py gpt-oss:20b
    python scripts/smoke_test.py gpt-oss:20b --sandbox none   # without Docker

OpenCode runs in the same sandbox as the story runs (see run_story.Sandbox).
The OpenCode event log is saved to runs/smoke/. Exit code 0 means the model passed.
"""

import argparse
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from common import scrub_home
from run_story import REPO, Sandbox

PROMPT = (
    "Create a file add.py with a function add(a, b) that returns a + b. "
    "Create test_add.py with a pytest test for it. "
    "Then run pytest and tell me the result."
)
TIMEOUT_S = 420


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("model")
    p.add_argument("--sandbox", choices=["docker", "none"], default="docker")
    p.add_argument("--image", default="sdd-rtx3090")
    a = p.parse_args()
    if not os.environ.get("OLLAMA_URL"):
        print("Set OLLAMA_URL, e.g. http://localhost:11434")
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="smoke-"))
    workdir = tmp / "project"
    workdir.mkdir()
    sb = Sandbox(a.sandbox, a.image, tmp / "home")
    log_dir = REPO / "runs" / "smoke"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_path = log_dir / f"{stamp}-{a.model.replace(':', '_')}.jsonl"

    print(f"model:   {a.model}")
    print(f"sandbox: {a.sandbox}")
    start = time.time()
    code = sb.run_logged(
        ["opencode", "run", "--standalone", "--auto", "--format", "json",
         "-m", f"ollama/{a.model}", PROMPT],
        workdir, log_path, TIMEOUT_S, env=sb.opencode_env(workdir, "ollama"),
        mounts=sb.opencode_mounts())
    if code is None:
        print(f"timeout after {TIMEOUT_S} s")
    seconds = round(time.time() - start)
    scrub_home(log_path)

    # Judge by our own pytest run, not by what the model says it did.
    files_ok = (workdir / "add.py").exists() and (workdir / "test_add.py").exists()
    tests_ok = False
    if files_ok:
        test_log = tmp / "pytest.txt"
        tests_ok = sb.run_logged(["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                                 workdir, test_log, 120, network="none") == 0

    passed = files_ok and tests_ok
    print(f"seconds: {seconds}")
    print(f"files:   {'ok' if files_ok else 'missing'}")
    print(f"pytest:  {'green' if tests_ok else 'not green'}")
    print(f"log:     {log_path.relative_to(REPO)}")
    print("PASS" if passed else "FAIL")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
