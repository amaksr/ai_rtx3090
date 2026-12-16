"""Run the tests the model wrote itself, for every attempt in a model's log.

Spec Kit has the model write tests for each user story; the acceptance tests of
the experiment never count them. This script measures them, after the fact, for
every attempt whose code is still tagged in the model's project
(attempt/<story>-a<N> or closed/<story>):

    own        the model's tests against the model's code at the end of the attempt
    ids        the criteria ids (US-02.3) the tests mention, against the criteria
               of the story and of the stories closed before it
    white_box  the tests import the model's modules (app.db, app.main): most do,
               to point the app at a temporary database

The tests run with the home folder the agent had in that run: qwen3.8-64k's
conftest.py drops PLAYWRIGHT_BROWSERS_PATH and uses the browser it installed
into that home during its session.

The model's tests cannot be run against the reference: most import app.db,
which the scaffold has and the reference (one module, app/main.py) does not.

A failed attempt is a natural mutant: the acceptance tests found a real bug in
it, and `own` shows whether the model's tests found it too.

Results: runs/model-tests/<model>.jsonl, one line per attempt, and the pytest
output next to the attempt's logs, <prefix>-own-tests.txt.
It runs on the machine with the model projects, with the Docker image of
run_story.py, and needs no model server:

    python scripts/model_tests.py --model qwen4-35b-a3b-ud-iq4_xs [--jobs 4]
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import scrub_home  # noqa: E402
from run_story import CRITERION, REPO, Sandbox, git  # noqa: E402

TEST_TIMEOUT_S = 900
BUILD_TIMEOUT_S = 300
CRITERION_ID = re.compile(r"US-\d\d\.\d+")
SUBJECT = re.compile(r"^(US-\d\d[a-z]*)-a(\d+) ")
# Where the model's own tests may not be: our files, Spec Kit's and the frontend.
NOT_TESTS = {"node_modules", "dist", ".specify", ".opencode", "specs", "stories", "frontend",
             "__pycache__", ".git"}
WHITE_BOX = re.compile(r"^\s*(from app[\w.]* import|import app\b)", re.MULTILINE)


def split_combo(combo: str) -> tuple[str, str]:
    frontend, lang = combo.split("-")[:2]
    return frontend, lang


def test_files(root: Path) -> list[str]:
    found = []
    for path in root.rglob("*.py"):
        rel = path.relative_to(root)
        if NOT_TESTS & set(rel.parts[:-1]):
            continue
        if path.name.startswith("test_") or path.name.endswith("_test.py"):
            found.append(rel.as_posix())
    return sorted(found)


def junit_counts(path: Path) -> dict | None:
    if not path.exists():
        return None
    counts = {"passed": 0, "failed": 0, "errors": 0, "skipped": 0, "failed_tests": []}
    for case in ET.parse(path).iter("testcase"):
        name = case.get("classname", "").split(".")[-1] + "::" + case.get("name", "")
        if case.find("failure") is not None:
            counts["failed"] += 1
            counts["failed_tests"].append(name)
        elif case.find("error") is not None:
            counts["errors"] += 1
            counts["failed_tests"].append(name)
        elif case.find("skipped") is not None:
            counts["skipped"] += 1
        else:
            counts["passed"] += 1
    return counts


def run_pytest(sb: Sandbox, folder: Path, files: list[str], log_path: Path) -> dict:
    """pytest once per folder of test files: tests/ and tests/ui/ with a conftest.py
    each clash in one run (both import as `conftest`)."""
    groups: dict[str, list[str]] = {}
    for f in files:
        groups.setdefault(str(Path(f).parent.as_posix()), []).append(f)
    total = {"passed": 0, "failed": 0, "errors": 0, "skipped": 0, "failed_tests": [],
             "timeout": False, "collection_error": False}
    logs = []
    for group, group_files in sorted(groups.items()):
        out = Path(tempfile.mkdtemp(prefix="junit-", dir=folder.parent))
        part_log = out / "pytest.txt"
        code = sb.run_logged(
            ["python", "-m", "pytest", *group_files, "-q", "-p", "no:cacheprovider",
             "--junitxml=/out/junit.xml"],
            folder, part_log, TEST_TIMEOUT_S, env={"PYTHONDONTWRITEBYTECODE": "1"},
            mounts=[(out, "/out:z")], network="none")
        logs.append(f"===== pytest {group} (exit {code})\n"
                    + part_log.read_text(encoding="utf-8", errors="replace"))
        counts = junit_counts(out / "junit.xml")
        shutil.rmtree(out, ignore_errors=True)
        total["timeout"] |= code is None
        if counts is None or code in (2, 3, 4):  # interrupted, internal or usage error
            total["collection_error"] = True
        for key in ("passed", "failed", "errors", "skipped"):
            total[key] += (counts or {}).get(key, 0)
        total["failed_tests"] += (counts or {}).get("failed_tests", [])
    log_path.write_text("\n".join(logs), encoding="utf-8")
    scrub_home(log_path)
    total["ok"] = (not total["timeout"] and not total["collection_error"]
                   and total["failed"] == 0 and total["errors"] == 0 and total["passed"] > 0)
    return total


def build_frontend(sb: Sandbox, folder: Path, node_modules: Path, log_path: Path) -> bool:
    """npm run build with the project's node_modules (hard links: same packages, frozen lock)."""
    subprocess.run(["cp", "-al", str(node_modules), str(folder / "frontend" / "node_modules")],
                   check=True)
    code = sb.run_logged(["npm", "run", "build"], folder, log_path, BUILD_TIMEOUT_S,
                         subdir="frontend")
    shutil.rmtree(folder / "frontend" / "node_modules", ignore_errors=True)
    return code == 0


def records_with_criteria(log: Path) -> list[dict]:
    """The model's attempts, each with the criteria its acceptance run covered."""
    records, closed = [], {}
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        combo = f"{r['frontend']}-{r['lang']}" + (f"-{r['set']}" if r.get("set") else "")
        story_file = REPO / "stories" / r["lang"] / f"{r['story_id']}.md"
        own = CRITERION.findall(story_file.read_text(encoding="utf-8"))
        before = closed.setdefault((combo, r["run"]), [])
        r["combo"], r["story_criteria"], r["all_criteria"] = combo, own, before + own
        if r["outcome"] == "pass":
            before.extend(own)
        records.append(r)
    return records


def tagged_attempts(project: Path) -> dict:
    """(story, attempt) -> tag, from the subject of the commit each tag points to."""
    found = {}
    for tag in git(project, "tag").split():
        if tag == "scaffold":
            continue
        match = SUBJECT.match(git(project, "log", "-1", "--format=%s", tag))
        if match:
            found[(match.group(1), int(match.group(2)))] = tag
    return found


def check_attempt(sb: Sandbox, r: dict, project: Path, tag: str, tmp: Path, slug: str) -> dict:
    frontend, _ = split_combo(r["combo"])
    prefix = f"{r['story_id']}-a{r['attempt']}"
    log_dir = REPO / "runs" / slug / r["combo"] / f"run{r['run']}"
    work = Path(tempfile.mkdtemp(prefix=f"{r['combo']}-run{r['run']}-{prefix}-", dir=tmp))
    code_dir = work / "code"
    code_dir.mkdir()
    archive = subprocess.run(["git", "-C", str(project), "archive", tag],
                             capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(code_dir)], input=archive, check=True)

    result = {"model": r["model"], "combo": r["combo"], "run": r["run"],
              "story_id": r["story_id"], "attempt": r["attempt"], "tag": tag,
              "acceptance": r["outcome"], "acceptance_stage": r["stage"],
              "acceptance_failed": (r.get("tests") or {}).get("failed")}
    files = test_files(code_dir)
    result["test_files"] = files
    text = "\n".join((code_dir / f).read_text(encoding="utf-8", errors="replace") for f in files)
    mentioned = set(CRITERION_ID.findall(text))
    result["ids_story"] = sorted(mentioned & set(r["story_criteria"]))
    result["ids_all"] = sorted(mentioned & set(r["all_criteria"]))
    result["n_story_criteria"] = len(r["story_criteria"])
    result["n_all_criteria"] = len(r["all_criteria"])
    result["white_box"] = bool(WHITE_BOX.search(text))
    if not files:
        result["own"] = None
        shutil.rmtree(work, ignore_errors=True)
        return result

    if frontend == "react":
        result["own_build_ok"] = build_frontend(
            sb, code_dir, project / "frontend" / "node_modules", work / "build.txt")
    result["own"] = run_pytest(sb, code_dir, files, log_dir / f"{prefix}-own-tests.txt")

    shutil.rmtree(work, ignore_errors=True)
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", required=True)
    p.add_argument("--work", type=Path, default=Path.home() / ".cache" / "sdd-rtx3090")
    p.add_argument("--image", default="sdd-rtx3090")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--combo", default="", help="only this combo, e.g. vanilla-en-big")
    a = p.parse_args()

    slug = a.model.replace(":", "_").replace("/", "_")
    tmp = a.work.resolve() / "_model_tests" / slug
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)

    jobs, tags = [], {}
    for r in records_with_criteria(REPO / "runs" / f"{slug}.jsonl"):
        if a.combo and r["combo"] != a.combo:
            continue
        project = a.work.resolve() / slug / r["combo"] / f"run{r['run']}" / "project"
        if not project.exists():
            print(f"skip {r['combo']} run{r['run']} {r['story_id']}-a{r['attempt']}: no project")
            continue
        if project not in tags:
            tags[project] = tagged_attempts(project)
        tag = tags[project].get((r["story_id"], r["attempt"]))
        if not tag:
            print(f"skip {r['combo']} run{r['run']} {r['story_id']}-a{r['attempt']}: no tag")
            continue
        jobs.append((r, project, tag))

    def one(job):
        r, project, tag = job
        res = check_attempt(Sandbox("docker", a.image, project.parent / "home"),
                            r, project, tag, tmp, slug)
        own = res["own"]
        print(f"{res['combo']} run{res['run']} {res['story_id']}-a{res['attempt']} "
              f"acceptance {res['acceptance']}: "
              + ("no tests" if own is None else
                 f"own {own['passed']}/{own['passed'] + own['failed'] + own['errors']}"
                 + (" collection error" if own["collection_error"] else "")
                 + (" timeout" if own["timeout"] else "")
                 + f", ids {len(res['ids_story'])}/{res['n_story_criteria']}"), flush=True)
        return res

    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(one, jobs))

    out = REPO / "runs" / "model-tests" / f"{slug}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for res in results:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
    print(f"{len(results)} attempts, {out.relative_to(REPO)}")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
