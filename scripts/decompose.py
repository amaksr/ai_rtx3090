"""The model splits the product into stories itself: the first step of --set self.

Usage (environment as for run_story.py):
    python scripts/decompose.py --model qwen4-35b-a3b-ud-iq4_xs --frontend vanilla --lang en --run 1

The model gets stories/<lang>/PRODUCT.md (all requirements of the backlog, without
our story boundaries, criteria numbered AC-01..AC-39; see make_product.py) and
CONTRACT.md, and in one OpenCode session writes its stories to backlog/S-01.md,
backlog/S-02.md ... in build order, each listing the criteria it covers. How many
stories and how large, it decides.

The split is accepted when every criterion is in some story and every story has
a criterion; up to 3 attempts. Then the stories go to backlog/ next to the
project (outside it) and to the logs, the project goes back to `scaffold`, and
run_story.py --set self --story S-01 ... builds them one by one, as the backlog
stories are built. A story is accepted by the tests of its criteria and of the
stories closed before it, as in the backlog runs; after the last story that is
all 39.
"""

import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import run_story as rs
from common import scrub_home

DECOMPOSE_ID = "S-00"  # the split itself, in the log and the tags
STORY_FILE = re.compile(r"^S-(\d\d)\.md$")
AC = re.compile(r"^- \*\*(AC-\d\d)\*\*", re.MULTILINE)
SCOPE = ("backlog/",)
TIMEOUT_S = rs.STAGE_TIMEOUT_S["specify"]

PROMPT = {
    "en": """You are the product owner. `stories/PRODUCT.md` describes a product to build; `stories/CONTRACT.md` holds the rules for all of it.

Split the product into user stories. They will be built one after another, each in its own Spec Kit pass (specify, plan, tasks, implement), on top of the code of the stories before it. While a story is built, its file and `stories/CONTRACT.md` are all that is shown of the product: put into each story everything needed to build it.

How many stories there are and how large each one is, you decide.

Write each story to its own file, `backlog/S-01.md`, `backlog/S-02.md` and so on, in build order, in this form:

```markdown
# S-01 <short title>

As a <user>, I want <goal>, so that <benefit>.

## API

- <the API requirements this story builds, copied word for word from PRODUCT.md>

## UI

- <the UI requirements this story builds, copied word for word>

## Acceptance criteria

- **AC-01** <the criterion, copied word for word with its id>
```

Leave out a section that a story does not need. Every acceptance criterion of PRODUCT.md goes to exactly one story, under its own id. A story may rely only on the stories before it.

Write only these files: no specs, no code, no tests. Do not change anything in `stories/`. Do not ask questions: the run is non-interactive. When the files are written, report and stop.
""",
    "ru": """Ты — владелец продукта. `stories/PRODUCT.md` описывает продукт, который нужно сделать; `stories/CONTRACT.md` — правила для всего продукта.

Раздели продукт на user stories. Их будут делать одну за другой, каждую в своём проходе Spec Kit (specify, plan, tasks, implement), поверх кода предыдущих stories. Пока делается story, от продукта видны только её файл и `stories/CONTRACT.md`: положи в каждую story всё, что нужно, чтобы её сделать.

Сколько будет stories и насколько большой будет каждая, решаешь ты.

Запиши каждую story в свой файл, `backlog/S-01.md`, `backlog/S-02.md` и так далее, в порядке разработки, в таком виде:

```markdown
# S-01 <короткое название>

Как <пользователь>, я хочу <цель>, чтобы <польза>.

## API

- <требования к API, которые делает эта story, слово в слово из PRODUCT.md>

## Интерфейс

- <требования к интерфейсу, которые делает эта story, слово в слово>

## Критерии приёмки

- **AC-01** <критерий, слово в слово, со своим id>
```

Раздел, который story не нужен, пропусти. Каждый критерий приёмки из PRODUCT.md попадает ровно в одну story, под своим id. Story может опираться только на stories перед ней.

Пиши только эти файлы: никаких спецификаций, кода и тестов. Ничего не меняй в `stories/`. Не задавай вопросов: прогон неинтерактивный. Когда файлы записаны, отчитайся и остановись.
""",
}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", required=True)
    p.add_argument("--frontend", required=True, choices=["vanilla", "react"])
    p.add_argument("--lang", required=True, choices=["en", "ru"])
    p.add_argument("--run", type=int, required=True)
    p.add_argument("--note", default="")
    p.add_argument("--work", type=Path, default=Path.home() / ".cache" / "sdd-rtx3090")
    p.add_argument("--out", type=Path, default=rs.REPO)
    p.add_argument("--sandbox", choices=["docker", "none"], default="docker")
    p.add_argument("--image", default="sdd-rtx3090")
    return p.parse_args()


def check_split(backlog: Path, all_ids: list[str]) -> dict:
    """The stories the model wrote, and what is wrong with the split."""
    stories, bad_files = [], []
    for path in sorted(backlog.glob("*")) if backlog.is_dir() else []:
        m = STORY_FILE.match(path.name)
        if not m or not path.is_file():
            bad_files.append(path.name)
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        first = text.lstrip().splitlines()[0] if text.strip() else ""
        stories.append({"id": f"S-{m.group(1)}", "title": first.lstrip("# ").strip(),
                        "criteria": AC.findall(text), "chars": len(text)})
    seen = [c for s in stories for c in s["criteria"]]
    known = set(all_ids)
    problems = {
        "missing": [c for c in all_ids if c not in seen],
        "unknown": sorted({c for c in seen if c not in known}),
        "duplicated": sorted({c for c in seen if seen.count(c) > 1}),
        "empty": [s["id"] for s in stories if not s["criteria"]],
        "bad_files": bad_files,
    }
    numbers = [int(s["id"][2:]) for s in stories]
    problems["gaps"] = numbers != list(range(1, len(numbers) + 1))
    # Accepted when every criterion is somewhere and every story has one. A criterion
    # in two stories is tested from the first of them on; a gap in the numbers only
    # changes the order. Both are logged.
    ok = bool(stories) and not (problems["missing"] or problems["unknown"] or problems["empty"])
    return {"ok": ok, "stories": stories, **problems}


def main() -> int:
    a = parse_args()
    provider = rs.SERVER.get(a.model, "ollama")
    server_url = os.environ.get(f"{provider.upper()}_URL", "").rstrip("/")
    if not server_url:
        sys.exit(f"Set {provider.upper()}_URL")
    if provider != "ollama" and not os.environ.get(f"{provider.upper()}_API_KEY"):
        sys.exit(f"Set {provider.upper()}_API_KEY")
    combo = f"{a.frontend}-{a.lang}-self"
    slug = a.model.replace(":", "_").replace("/", "_")
    root = a.work.resolve() / slug / combo / f"run{a.run}"
    project = root / "project"
    sb = rs.Sandbox(a.sandbox, a.image, root / "home")
    for name, want in (("specify", rs.SPECKIT_VERSION), ("opencode", rs.OPENCODE_VERSION)):
        got = sb.version(name)
        if got != want:
            sys.exit(f"{name} {got} found, the experiment uses {want}")
    root.mkdir(parents=True, exist_ok=True)
    if not project.exists():
        rs.init_project(sb, project, a.frontend, a.lang)
    state_path = root / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {
        "closed": [], "attempts": {}}
    if state.get("backlog"):
        sys.exit(f"the product is already split in this run: {state['backlog']}")
    attempt = state["attempts"].get(DECOMPOSE_ID, 0) + 1
    if attempt > rs.MAX_ATTEMPTS:
        sys.exit(f"the split failed {rs.MAX_ATTEMPTS} times")
    state["attempts"][DECOMPOSE_ID] = attempt
    state_path.write_text(json.dumps(state, indent=2))

    product = rs.REPO / "stories" / a.lang / "PRODUCT.md"
    product_text = product.read_text(encoding="utf-8")
    mapping = json.loads((rs.REPO / "stories" / "PRODUCT-criteria.json").read_text(encoding="utf-8"))
    all_ids = AC.findall(product_text)
    if all_ids != list(mapping):
        sys.exit("PRODUCT.md and PRODUCT-criteria.json differ: run scripts/make_product.py")

    rs.git(project, "reset", "-q", "--hard", "scaffold")
    rs.git(project, "clean", "-q", "-fd")
    (project / "stories").mkdir(exist_ok=True)
    shutil.copy(product, project / "stories" / "PRODUCT.md")
    shutil.copy(rs.REPO / "stories" / a.lang / "CONTRACT.md", project / "stories" / "CONTRACT.md")
    prefix = f"{DECOMPOSE_ID}-a{attempt}"
    rs.git(project, "add", "-A")
    rs.git(project, "commit", "-q", "-m", f"{prefix} input")
    head = rs.git(project, "rev-parse", "HEAD").strip()

    log_dir = a.out / "runs" / slug / combo / f"run{a.run}"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{prefix}-decompose.jsonl"
    time_scale = rs.TIME_SCALE.get(a.model, 1)
    print(f"{a.model} {combo} run{a.run} split, attempt {attempt}, {len(all_ids)} criteria, "
          f"time limits x{time_scale}")
    spec_tokens = rs.count_tokens(provider, server_url, a.model, product_text)

    repo_before = rs.repo_status()
    watch = rs.LoopWatch(log_path)
    started = time.time()
    code = sb.run_logged(
        ["opencode", "run", "--standalone", "--auto", "--format", "json",
         "-m", f"{provider}/{a.model}", "--title", f"{prefix} decompose"],
        project, log_path, round(TIMEOUT_S * time_scale), env=sb.opencode_env(project, provider),
        mounts=sb.opencode_mounts(), stdin_text=PROMPT[a.lang], stop_when=watch.looping)
    watch.update()
    stats = rs.read_events(log_path)
    scrub_home(log_path)
    stats.update(duration_s=round(time.time() - started), exit=code,
                 max_rereads=watch.worst, reread_file=watch.file)
    leaks = stats.pop("leaks")

    # Anything outside backlog/ is thrown away, as a document stage's overrun.
    rs.git(project, "reset", "-q", head)
    changed = [p for p in rs.git(project, "diff", "--name-only", "-z", head).split("\0")
               if p and not p.startswith(SCOPE)]
    new = [p for p in rs.git(project, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
           if p and not p.startswith(SCOPE)]
    stats["overrun"] = rs.revert_files(project, head, changed, new)
    rs.git(project, "add", "-A")
    rs.git(project, "commit", "-q", "--allow-empty", "-m", f"{prefix} decompose")
    print(f"  decompose: {stats['duration_s']} s, {stats['steps']} steps, peak context "
          f"{stats['peak_ctx']}, max rereads {watch.worst}, exit {code}"
          + (f", overrun {len(stats['overrun'])} files reverted" if stats["overrun"] else ""))

    split = check_split(project / "backlog", all_ids)
    escaped = sorted(rs.repo_status() - repo_before)
    if escaped:
        outcome = "escaped"
    elif code == rs.STOPPED and watch.worst >= rs.LOOP_REREADS:
        outcome = "loop"
    elif split["ok"]:
        outcome = "pass"
    elif not split["stories"]:
        outcome = "timeout" if code is None else "agent_error" if code != 0 else "no_artifact"
    else:
        outcome = "bad_split"

    out_backlog = log_dir / "backlog" if outcome == "pass" else log_dir / f"{prefix}-backlog"
    if (project / "backlog").is_dir():
        if out_backlog.exists():
            shutil.rmtree(out_backlog)
        shutil.copytree(project / "backlog", out_backlog)
    rs.git(project, "tag", "-f", f"decompose/a{attempt}")
    if outcome == "pass":
        target = root / "backlog"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(project / "backlog", target)
        state["backlog"] = [s["id"] for s in split["stories"]]
        state_path.write_text(json.dumps(state, indent=2))
    # The stories start from the scaffold, as in the backlog runs.
    rs.git(project, "reset", "-q", "--hard", "scaffold")
    rs.git(project, "clean", "-q", "-fd")

    for s in split["stories"]:
        s["us_criteria"] = [mapping[c] for c in s["criteria"] if c in mapping]
        if outcome == "pass":
            text = (root / "backlog" / f"{s['id']}.md").read_text(encoding="utf-8")
            s["spec_tokens"] = rs.count_tokens(provider, server_url, a.model, text)
    num_ctx = rs.loaded_context(provider, server_url, a.model)
    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "story_id": DECOMPOSE_ID, "parent_id": None, "depth": 0,
        "model": a.model, "server": provider, "frontend": a.frontend, "lang": a.lang, "run": a.run,
        "set": "self", "num_ctx": num_ctx, "stage": "decompose", "attempt": attempt,
        "outcome": outcome, "spec_tokens": spec_tokens, "criteria_count": len(all_ids),
        "duration_s": stats["duration_s"],
        "local_tokens": {"input": stats["input"], "output": stats["output"]},
        "peak_ctx": stats["peak_ctx"], "stages": {"decompose": stats},
        "split": {k: v for k, v in split.items() if k != "ok"},
        "sandbox": a.sandbox, "time_scale": time_scale, "loop_rereads": rs.LOOP_REREADS,
        "leaks": leaks, "claude_tokens": None, "note": a.note,
    }
    with open(a.out / "runs" / f"{slug}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    for s in split["stories"]:
        print(f"  {s['id']} {s['title']}: {len(s['criteria'])} criteria")
    for k in ("missing", "unknown", "duplicated", "empty", "bad_files"):
        if split[k]:
            print(f"  {k}: {split[k]}")
    print(f"{outcome.upper()}, {len(split['stories'])} stories, {stats['duration_s']} s")
    if leaks:
        print(f"WARNING: {len(leaks)} tool calls touched the tests or the repo, see the log")
    return 0 if outcome == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
