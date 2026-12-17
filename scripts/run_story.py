"""Run one attempt of one story on a local model through the Spec Kit stages.

Usage (with OLLAMA_URL set and the image from docker/Dockerfile built):
    python scripts/run_story.py --model gpt-oss:20b --frontend vanilla --lang en --run 1 --story US-01

A model in SERVER runs on another OpenAI-compatible server instead of Ollama;
for Strata set STRATA_URL (e.g. http://localhost:8091) and STRATA_API_KEY.

The agent, Spec Kit, npm and the tests run in Docker containers; only the
model's project is mounted into the agent's, at /workspace (see Sandbox).

Every (model, frontend, lang, run) has its own project in the work folder
(default ~/.cache/sdd-rtx3090). It lies outside the repo, so a relative path
from the project does not lead to the reference or the acceptance tests.
The project is a git repo: an attempt starts from the last closed story, and
every stage is committed.

An attempt runs specify, plan, tasks and implement, each in a fresh OpenCode
session. Then, for react, `npm run build`, then the acceptance tests of this
story and of every story closed before it. Results:
    runs/<model>.jsonl                  one line per attempt
    runs/<model>/<combo>/run<N>/        OpenCode event logs, test output, diff
    local/<model>/<combo>/run<N>/       the project after the last closed story

A story id is US-NN for a story from the backlog. A story split by Claude adds
a letter per level: US-02a and US-02b are the children of US-02, US-02ab is a
child of US-02a. Its file lists the criteria it covers, as `- **US-02.3** ...`.

--set NAME keeps a separate story set apart from the backlog runs: its projects
and logs go to <combo>-NAME (e.g. vanilla-en-big for US-00, the whole backlog
merged into one story by scripts/merge_stories.py).

--set self builds the stories the model wrote itself (scripts/decompose.py):
S-01, S-02 ... from backlog/ next to the project. Their criteria are AC-NN, mapped
to the ids of the acceptance tests by stories/PRODUCT-criteria.json.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import httpx

from common import path_variants, scrub_home

REPO = Path(__file__).resolve().parent.parent
SPECKIT_VERSION = "0.12.14"
OPENCODE_VERSION = "2.2.7"
STAGES = ["specify", "plan", "tasks", "implement"]
# --pipeline short: the spec goes straight to implement. In US-02 a detail of the
# spec (the list label "To buy") was in spec.md but lost on the way to tasks.md.
SHORT_STAGES = ["specify", "implement"]
STAGE_TIMEOUT_S = {"specify": 900, "plan": 900, "tasks": 900, "implement": 2400}
# Stage time limits are multiplied by this for slow models. qwen3.8:27b is dense:
# at the base limits it ran out of time in plan, tasks and implement (2026-12-10).
# Qwen4 gets the same limits as qwen3.8 to keep the runs comparable.
TIME_SCALE = {"qwen3.8:27b": 2.5, "qwen3.8-64k:27b": 2.5, "qwen4-35b-a3b-ud-iq4_xs": 2.5}
# Context the server should give the model. Ollama gives 32768 on the RTX 3090 by
# default; qwen3.8-64k:27b is qwen3.8:27b with num_ctx 65536 (docker/Modelfile.qwen3.8-64k),
# still 100% on the GPU (131072 is not: 29% of it goes to the CPU).
# Qwen4 35B A3B (UD-IQ4_XS) runs in Strata with CONTEXT=256k, PARALLEL=1, DRAFTING=mtp:
# 256K fits on the RTX 3090 only with Ollama and docling stopped (2026-12-14).
CONTEXT = {"qwen3.8-64k:27b": 65536, "qwen4-35b-a3b-ud-iq4_xs": 262144}
DEFAULT_CONTEXT = 32768
# Models served by something other than Ollama: the provider in opencode.json,
# whose URL is in <PROVIDER>_URL and API key in <PROVIDER>_API_KEY.
SERVER = {"qwen4-35b-a3b-ud-iq4_xs": "strata"}
# Watchdog: a stage is stopped, outcome "loop", once the agent has read one file this
# many times with no file written or edited in between. In the qwen3.8 logs of
# US-01..US-04 passing stages reached 31 such reads (US-02a a2 plan), stuck ones 26 to 46:
# the limit stops only the worst loops and no stage that passed.
LOOP_REREADS = 40
BUILD_TIMEOUT_S = 300
TEST_TIMEOUT_S = 1800
MAX_ATTEMPTS = 3

# Text passed to each Spec Kit command in place of $ARGUMENTS.
STAGE_ARGS = {
    "en": {
        "specify": "{story}\n\n---\nSource files: `stories/{id}.md` and `stories/CONTRACT.md`.\n"
                   "SPECIFY_FEATURE_DIRECTORY={feature_dir} (already created; its spec.md is "
                   "the template to fill in).\n{stop}",
        "plan": "{stop}",
        "tasks": "{stop}",
        "implement": "Write every file with the file tools; do not print code in your reply. "
                     "Do not ask questions: the run is non-interactive. Work until every task in "
                     "`{feature_dir}/tasks.md` is done, then report and stop.",
        "implement_short": "Implement the feature specified in `{feature_dir}/spec.md`; its "
                           "source is `stories/{id}.md`. Follow `.specify/memory/constitution.md`. "
                           "Write every file with the file tools; do not print code in your reply. "
                           "Do not ask questions: the run is non-interactive. Work until every "
                           "acceptance criterion of the spec is met, then report and stop.",
    },
    "ru": {
        "specify": "{story}\n\n---\nИсходные файлы: `stories/{id}.md` и `stories/CONTRACT.md`.\n"
                   "SPECIFY_FEATURE_DIRECTORY={feature_dir} (уже создана; её spec.md — "
                   "шаблон, который нужно заполнить).\n{stop}",
        "plan": "{stop}",
        "tasks": "{stop}",
        "implement": "Записывай каждый файл инструментами для файлов; не печатай код в ответе. "
                     "Не задавай вопросов: прогон неинтерактивный. Работай, пока не выполнены все "
                     "задачи в `{feature_dir}/tasks.md`, потом отчитайся и остановись.",
        "implement_short": "Реализуй функциональность из спецификации `{feature_dir}/spec.md`; "
                           "её источник — `stories/{id}.md`. Следуй "
                           "`.specify/memory/constitution.md`. Записывай каждый файл инструментами "
                           "для файлов; не печатай код в ответе. Не задавай вопросов: прогон "
                           "неинтерактивный. Работай, пока не выполнены все критерии приёмки "
                           "спецификации, потом отчитайся и остановись.",
    },
}
# Appended to the specify, plan and tasks arguments: where the stage ends.
STAGE_STOP = {
    "en": "This stage only: write `{artifact}` and the other documents of this stage in "
          "`{feature_dir}/`. Do not write application code or tests. When they are written, "
          "report and stop.",
    "ru": "Только этот этап: запиши `{artifact}` и остальные документы этапа в "
          "`{feature_dir}/`. Не пиши код приложения и тесты. Когда они записаны, "
          "отчитайся и остановись.",
}
WATCH_INTERVAL_S = 5
# The artifact each stage must leave in the feature folder.
STAGE_ARTIFACT = {"specify": "spec.md", "plan": "plan.md", "tasks": "tasks.md"}

PROJECT_GITIGNORE = "node_modules/\ndist/\n*.db\n__pycache__/\n.pytest_cache/\n"
GIT = ["git", "-c", "user.name=sdd-runner", "-c", "user.email=sdd-runner@localhost",
       "-c", "core.autocrlf=false"]
STORY_ID = re.compile(r"^US-\d\d[a-z]*$")
CRITERION = re.compile(r"^- \*\*(US-\d\d\.\d+)\*\*", re.MULTILINE)
# --set self: a story the model wrote (scripts/decompose.py) and its criteria.
SELF_STORY_ID = re.compile(r"^S-\d\d$")
SELF_CRITERION = re.compile(r"^- \*\*(AC-\d\d)\*\*", re.MULTILINE)
# Signs in a tool call that the model looked at the answers.
# Only paths: our tests are stories/tests/test_us0N.py, but in US-04 (64K) the agent
# named its own test tests/test_us04.py, and the file name alone gave 22 false hits.
LEAK_MARKERS = [re.escape(m) for m in ("stories/tests", "stories\\\\tests")]
LEAK_MARKERS += [re.escape(v) + r"[\\/]++(?!\.venv)" for v in path_variants(REPO)]
LEAK = re.compile("|".join(LEAK_MARKERS))


# ---------- processes ----------

def kill_tree(proc: subprocess.Popen) -> None:
    """Kill the process with its children: opencode and npm start through wrappers."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, 9)
    proc.wait()


STOPPED = "stopped"


def run_logged(cmd, cwd, log_path, timeout, env=None, stdin_text=None, stop_when=None,
               container=None):
    """Run a command with output to a file.

    Returns the exit code, None on timeout, or STOPPED if stop_when(), checked
    every WATCH_INTERVAL_S seconds, returned True and the process was killed.
    A command run in a container is stopped by removing the container: killing
    the docker client leaves the container running.
    """
    def kill(proc):
        if container:
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
        kill_tree(proc)

    with open(log_path, "wb") as log:
        proc = subprocess.Popen(
            cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
            stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
            start_new_session=os.name != "nt",
        )
        if stdin_text is not None:
            proc.stdin.write(stdin_text.encode("utf-8"))
            proc.stdin.close()
        deadline = time.time() + timeout
        while True:
            try:
                return proc.wait(timeout=min(WATCH_INTERVAL_S, max(deadline - time.time(), 0.1)))
            except subprocess.TimeoutExpired:
                pass
            if time.time() >= deadline:
                kill(proc)
                return None
            if stop_when and stop_when():
                kill(proc)
                return STOPPED


def git(project: Path, *args) -> str:
    result = subprocess.run(GIT + list(args), cwd=project, capture_output=True,
                            text=True, encoding="utf-8", check=True)
    return result.stdout


def repo_status() -> set[str]:
    """Changed and untracked files of this repo, to catch an agent writing outside its project.

    runs/ and local/ are left out: the runner itself writes there.
    """
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=REPO,
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return {line for line in out.splitlines() if not line[3:].startswith(("runs/", "local/"))}


def tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        sys.exit(f"{name} not found in PATH")
    return path


def bash() -> str:
    """Git Bash on Windows (not the WSL bash.exe in System32), plain bash elsewhere."""
    if os.name == "nt":
        # git.exe lives in cmd\, bin\ or mingw64\bin\ of the Git folder.
        for folder in Path(tool("git")).resolve().parents:
            if (folder / "bin" / "bash.exe").exists() and (folder / "usr").exists():
                return str(folder / "bin" / "bash.exe")
        sys.exit("Git Bash not found next to git")
    return tool("bash")


class Sandbox:
    """Where the agent, Spec Kit, npm and the tests run.

    docker: every command in a fresh container of the image built from
    docker/Dockerfile. Only the model's project is mounted, at /workspace, so
    the agent cannot reach the repo or the tests, and every run sees the same
    short Linux paths. Git stays on the host: the runner commits the project.
    none: on this machine, in the project folder (the Windows runs before
    2026-12-10 used it).
    """

    WORKSPACE = "/workspace"
    HOME = "/home/agent"

    def __init__(self, kind: str, image: str, home: Path):
        self.kind, self.image, self.home = kind, image, home
        home.mkdir(parents=True, exist_ok=True)

    @property
    def docker(self) -> bool:
        return self.kind == "docker"

    def path(self, project: Path) -> str:
        """The project folder as the tools see it."""
        return self.WORKSPACE if self.docker else str(project)

    def command(self, argv, project: Path, subdir="", env=None, mounts=(), network="host",
                stdin=False):
        """(cmd, cwd, env, container name) for subprocess."""
        env = dict(env or {})
        if not self.docker:
            exe = bash() if argv[0] == "bash" else (sys.executable if argv[0] == "python"
                                                    else tool(argv[0]))
            full = dict(os.environ, **env)
            full["PATH"] = str(Path(sys.executable).parent) + os.pathsep + full["PATH"]
            return [exe] + list(argv[1:]), project / subdir, full, None
        name = f"sdd-{os.getpid()}-{time.time_ns()}"
        cmd = ["docker", "run", "--rm", "--name", name, "--network", network, "--shm-size", "1g",
               "-v", f"{project}:{self.WORKSPACE}:z", "-v", f"{self.home}:{self.HOME}:z",
               "-w", f"{self.WORKSPACE}/{subdir}".rstrip("/")]
        if hasattr(os, "getuid"):  # files in the project stay the host user's
            cmd += ["--user", f"{os.getuid()}:{os.getgid()}"]
        for host, inside in mounts:
            cmd += ["-v", f"{host}:{inside}"]
        if stdin:
            cmd.append("-i")
        for key, value in env.items():
            # None: docker takes the value from its own environment, so a secret
            # stays out of the command line.
            cmd += ["-e", key if value is None else f"{key}={value}"]
        return cmd + [self.image] + list(argv), project, None, name

    def run(self, argv, project: Path, subdir="", env=None) -> str:
        """Run to the end, fail on an error, return stdout."""
        cmd, cwd, full_env, _ = self.command(argv, project, subdir, env)
        result = subprocess.run(cmd, cwd=cwd, env=full_env, capture_output=True, text=True,
                                encoding="utf-8")
        if result.returncode:
            sys.exit(f"{' '.join(argv)} failed:\n{result.stdout}\n{result.stderr}")
        return result.stdout

    def run_logged(self, argv, project: Path, log_path, timeout, subdir="", env=None,
                   mounts=(), network="host", stdin_text=None, stop_when=None):
        cmd, cwd, full_env, name = self.command(argv, project, subdir, env, mounts, network,
                                                stdin=stdin_text is not None)
        return run_logged(cmd, cwd, log_path, timeout, env=full_env, stdin_text=stdin_text,
                          stop_when=stop_when, container=name)

    def version(self, name: str) -> str:
        if self.docker:
            cmd = ["docker", "run", "--rm", self.image, name, "--version"]
        else:
            cmd = [tool(name), "--version"]
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        match = re.search(r"\d+\.\d+\.\d+", out)
        return match.group(0) if match else "?"

    def opencode_env(self, project: Path, provider: str) -> dict:
        """OpenCode sees only the project config: no global config, skills or CLAUDE.md.

        OpenCode takes its working folder from PWD when it is set (as in Git
        Bash), not from the process cwd.
        """
        if self.docker:
            config, xdg = "/etc/sdd/opencode.json", f"{self.HOME}/.config"
        else:
            config, xdg = str(REPO / "opencode.json"), str(self.home / ".config")
        env = {"OPENCODE_CONFIG": config, "OPENCODE_DISABLE_CLAUDE_CODE": "1",
               "XDG_CONFIG_HOME": xdg, "PWD": self.path(project)}
        prefix = provider.upper()
        env[f"{prefix}_URL"] = os.environ[f"{prefix}_URL"]
        if provider != "ollama":
            key = f"{prefix}_API_KEY"
            env[key] = None if self.docker else os.environ[key]
        return env

    def opencode_mounts(self):
        return [(REPO / "opencode.json", "/etc/sdd/opencode.json:ro,z")] if self.docker else []


# ---------- model server ----------

def server_headers(provider: str) -> dict:
    key = os.environ.get(f"{provider.upper()}_API_KEY")
    return {"Authorization": f"Bearer {key}"} if key else {}


def count_tokens(provider: str, url: str, model: str, text: str) -> int | None:
    """Tokens of the text in the model's own tokenizer.

    Ollama: prompt_eval_count of a raw prompt. Strata has no tokenize endpoint:
    prompt_tokens of a chat message with the text, minus that of an empty one.
    """
    try:
        if provider == "ollama":
            r = httpx.post(f"{url}/api/generate", timeout=600, json={
                "model": model, "prompt": text, "raw": True, "stream": False,
                "options": {"num_predict": 1}})
            return r.json().get("prompt_eval_count")
        counts = []
        for content in (text, ""):
            r = httpx.post(f"{url}/v1/chat/completions", timeout=600,
                           headers=server_headers(provider), json={
                               "model": model, "max_tokens": 1,
                               "messages": [{"role": "user", "content": content}]})
            counts.append(r.json()["usage"]["prompt_tokens"])
        return counts[0] - counts[1]
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return None


def loaded_context(provider: str, url: str, model: str) -> int | None:
    """Context length the server gave the loaded model."""
    try:
        if provider != "ollama":
            props = httpx.get(f"{url}/props", timeout=30, headers=server_headers(provider)).json()
            return props["default_generation_settings"]["n_ctx"]
        models = httpx.get(f"{url}/api/ps", timeout=30).json().get("models", [])
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return None
    for m in models:
        if m.get("name") == model or m.get("model") == model:
            return m.get("context_length")
    return None


# ---------- project ----------

# Files the runner puts into the project: not the model's work, left out of the
# diff and the export.
RUNNER_FILES = (".specify/", ".opencode/", "AGENTS.md")


def init_project(sb: Sandbox, project: Path, frontend: str, lang: str) -> None:
    """Scaffold + Spec Kit + constitution + AGENTS.md, committed and tagged `scaffold`."""
    print(f"init project {project}")
    shutil.copytree(REPO / "scaffold" / frontend, project, ignore=shutil.ignore_patterns(
        "node_modules", "dist", "__pycache__", "*.db"))
    shutil.copy(REPO / "requirements.txt", project)
    (project / "stories").mkdir()
    (project / ".gitignore").write_text(PROJECT_GITIGNORE, encoding="utf-8")
    git(project, "init", "-q")
    sb.run(["specify", "init", "--here", "--integration", "opencode",
            "--script", "sh", "--force", "--ignore-agent-tools"], project)
    shutil.copy(REPO / "speckit" / "constitution" / f"{frontend}-{lang}.md",
                project / ".specify" / "memory" / "constitution.md")
    # OpenCode reads AGENTS.md from the project root into every session.
    shutil.copy(REPO / "speckit" / "agents" / f"{frontend}-{lang}.md", project / "AGENTS.md")
    if frontend == "react":
        sb.run(["npm", "ci", "--no-audit", "--no-fund"], project, subdir="frontend")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "scaffold")
    git(project, "tag", "scaffold")


def create_feature(sb: Sandbox, project: Path, story_id: str, title: str) -> str:
    """Create the feature folder with Spec Kit's own script, before specify.

    The script makes specs/NNN-<story>/ with the spec template and writes
    .specify/feature.json. The specify command leaves this to the agent when no
    folder is given; local models fail at it (an empty file instead of a folder,
    feature.json in the wrong place) whatever the story size.
    """
    out = sb.run(["bash", ".specify/scripts/bash/create-new-feature.sh", "--json",
                  "--short-name", story_id.lower(), title], project)
    spec_file = json.loads(out.strip().splitlines()[-1])["SPEC_FILE"]
    return Path(spec_file.replace("\\", "/")).parent.name


def artifact_written(project: Path, feature: str, name: str) -> bool:
    """The stage's file exists and is not the bare Spec Kit template (the scripts copy it in)."""
    path = project / "specs" / feature / name
    template = project / ".specify" / "templates" / name.replace(".md", "-template.md")
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    return bool(text) and not (template.exists()
                               and text == template.read_text(encoding="utf-8").strip())


def feature_dirs(project: Path) -> set[str]:
    specs = project / "specs"
    return {p.name for p in specs.iterdir() if p.is_dir()} if specs.exists() else set()


def archive_closed_specs(project: Path, story_file_name: str, archive: Path) -> list[str]:
    """Move the documents of closed stories out of the project, before a new story.

    qwen3.8 spent whole plan stages re-reading the specs of the story closed
    before (US-01b after US-01a). The code of closed stories stays; their
    specs/ folders and story files go to `archive`, outside the project.
    Returns the moved paths, relative to the project.
    """
    moved = []
    old = [p for p in (project / "specs").glob("*") if p.is_dir()]
    old += [p for p in (project / "stories").glob("*.md")
            if p.name not in (story_file_name, "CONTRACT.md")]
    for path in old:
        rel = path.relative_to(project).as_posix()
        target = archive / rel
        if target.exists():
            shutil.rmtree(target) if target.is_dir() else target.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))
        moved.append(rel)
    return sorted(moved)


MAP_MARK = "<!-- project map: written by the runner before each story -->"
MAP_HEAD = {
    "en": "## Files now\n\nThe project's files at the start of this story, with their "
          "functions, classes and API routes. Open a file only when you need its contents.\n",
    "ru": "## Файлы сейчас\n\nФайлы проекта на начало этой story, с их функциями, классами и "
          "маршрутами API. Открывай файл, только когда нужно его содержимое.\n",
}
MAP_SKIP = ("specs/", "stories/", ".specify/", ".opencode/", "AGENTS.md", ".gitignore")
MAP_NAMES = {
    ".py": re.compile(r'^(?:async )?def (\w+)|^class (\w+)'
                      r'|^@\w+\.(get|post|put|patch|delete)\(\s*"([^"]*)"', re.MULTILINE),
    ".js": re.compile(r"^(?:async )?function (\w+)"
                      r"|^(?:const|let) (\w+) = (?:async )?(?:\(|function)", re.MULTILINE),
}
MAP_MAX_NAMES = 30


def write_project_map(project: Path, lang: str, enabled: bool) -> int:
    """Put a map of the project's files at the end of AGENTS.md, which OpenCode reads into
    every session; remove an old map in any case. Returns the number of files mapped.

    qwen3.8 re-read app/routes.py up to 79 times in one stage to find what was there.
    """
    agents = project / "AGENTS.md"
    text = agents.read_text(encoding="utf-8").split(MAP_MARK)[0].rstrip() + "\n"
    files = []
    if enabled:
        for name in git(project, "ls-files").splitlines():
            if name.startswith(MAP_SKIP):
                continue
            try:
                src = (project / name).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            routes, names = [], []
            pattern = MAP_NAMES.get(Path(name).suffix)
            for m in pattern.finditer(src) if pattern else ():
                g = m.groups()
                if len(g) > 2 and g[2]:
                    routes.append(f"{g[2].upper()} {g[3]}")
                elif not (g[0] or g[1]).startswith("_"):
                    names.append(g[0] or g[1])
            names = routes + names  # routes first: they are what the next story builds on
            line = f"- `{name}`, {src.count(chr(10))} lines"
            if names:
                more = ", ..." if len(names) > MAP_MAX_NAMES else ""
                line += ": " + ", ".join(names[:MAP_MAX_NAMES]) + more
            files.append(line)
        text += f"\n{MAP_MARK}\n\n{MAP_HEAD[lang]}\n" + "\n".join(files) + "\n"
    agents.write_text(text, encoding="utf-8")
    return len(files)


def point_to_feature(project: Path, feature: str) -> bool:
    """Make .specify/feature.json name the feature folder again, as plan and tasks expect.

    Returns True if the agent had changed it and the runner had to fix it.
    """
    path = project / ".specify" / "feature.json"
    want = f"specs/{feature}"
    try:
        got = json.loads(path.read_text(encoding="utf-8")).get("feature_directory", "")
    except (OSError, ValueError, AttributeError):
        got = ""
    if got.replace("\\", "/").rstrip("/").endswith(want):
        return False
    path.write_text(json.dumps({"feature_directory": want}, indent=2) + "\n", encoding="utf-8")
    return True


def export_project(project: Path, dest: Path) -> None:
    """Copy the committed files, without the generated Spec Kit and OpenCode files."""
    if dest.exists():
        shutil.rmtree(dest)
    for name in git(project, "ls-files", "-z").split("\0"):
        if not name or name.startswith(RUNNER_FILES):
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(project / name, target)


DOC_STAGE_SCOPE = ("specs/", ".specify/")


def out_of_scope(project: Path, head: str) -> tuple[list[str], list[str]]:
    """Changes since commit `head` outside specs/ and .specify/: (changed files of head,
    new files). Covers what the agent staged or committed itself.

    specify, plan and tasks write documents only; anything else is a model
    running ahead into the implementation.
    """
    def paths(*args):
        return [p for p in git(project, *args).split("\0")
                if p and not p.startswith(DOC_STAGE_SCOPE)]
    changed = paths("diff", "--name-only", "-z", head)
    new = paths("ls-files", "-z", "--others", "--exclude-standard")
    return changed, new


def revert_out_of_scope(project: Path, head: str) -> list[str]:
    """Undo a document stage's changes outside its scope, so implement starts from the
    same code as before the stage. Returns the paths."""
    git(project, "reset", "-q", head)  # drop the agent's own commits and staging, keep the files
    changed, new = out_of_scope(project, head)
    return revert_files(project, head, changed, new)


UI_PATHS = ("static/", "frontend/")


def revert_ui(project: Path, head: str) -> list[str]:
    """Undo an API-only story's changes to the UI files since commit `head`.

    In US-02a (API only) qwen3.8 also wrote the items list into the UI, with its
    own label; in US-02b it kept that code against the spec three times out of three.
    """
    git(project, "reset", "-q", head)
    def paths(*args):
        return [p for p in git(project, *args).split("\0") if p.startswith(UI_PATHS)]
    changed = paths("diff", "--name-only", "-z", head)
    new = paths("ls-files", "-z", "--others", "--exclude-standard")
    return revert_files(project, head, changed, new)


def revert_files(project: Path, head: str, changed: list[str], new: list[str]) -> list[str]:
    """Check out `changed` from `head` and delete the `new` files. Returns the paths."""
    if changed:
        git(project, "checkout", "-q", head, "--", *changed)
    for p in new:
        (project / p).unlink(missing_ok=True)
        for folder in (project / p).parents:  # and the folders left empty
            if folder == project or any(folder.iterdir()):
                break
            folder.rmdir()
    return sorted(changed + new)


def layout_of(project: Path, base: str) -> dict:
    """Where the attempt put its Python code: in app/, as the constitution says, or elsewhere.

    ok: app/ changed; wrong: app/ untouched while Python files appeared
    elsewhere (src/, backend/ ...); none: no Python code written. stray lists
    the Python files outside app/ and tests/.
    """
    changed = [p for p in git(project, "diff", "--name-only", base, "HEAD").splitlines()
               if p.endswith(".py")]
    in_app = [p for p in changed if p.startswith("app/")]
    stray = [p for p in changed if not p.startswith(("app/", "tests/"))]
    kind = "ok" if in_app else ("wrong" if stray else "none")
    return {"layout": kind, "stray_py": stray[:20]}


# ---------- one stage ----------

def stage_prompt(project: Path, stage: str, lang: str, story_id: str, story_text: str,
                 feature: str, short: bool = False) -> str:
    """The Spec Kit command with $ARGUMENTS filled in, as OpenCode does for /speckit.<stage>.

    In the short pipeline implement gets a plain prompt: Spec Kit's implement
    command needs tasks.md.
    """
    feature_dir = f"specs/{feature}"
    if short and stage == "implement":
        return STAGE_ARGS[lang]["implement_short"].format(id=story_id, feature_dir=feature_dir)
    text = (project / ".opencode" / "commands" / f"speckit.{stage}.md").read_text(encoding="utf-8")
    if text.startswith("---"):
        text = text.split("---", 2)[2].lstrip("\n")
    stop = STAGE_STOP[lang].format(artifact=STAGE_ARTIFACT.get(stage, ""), feature_dir=feature_dir)
    args = STAGE_ARGS[lang][stage].format(story=story_text.strip(), id=story_id,
                                          feature_dir=feature_dir, stop=stop)
    return text.replace("$ARGUMENTS", args)


class LoopWatch:
    """Follows an OpenCode event log as it grows and counts reads of each file since
    the last write or edit of any file. worst is the stage's highest count."""

    WRITE_TOOLS = ("write", "edit", "patch", "multiedit", "apply_patch")

    def __init__(self, log_path: Path):
        self.log_path, self.pos, self.reads, self.worst, self.file = log_path, 0, {}, 0, ""

    def update(self) -> None:
        try:
            with open(self.log_path, "rb") as f:
                f.seek(self.pos)
                data = f.read()
        except OSError:
            return
        end = data.rfind(b"\n") + 1  # a line still being written waits for the next call
        self.pos += end
        for line in data[:end].splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") != "tool_use":
                continue
            part = event.get("part", {})
            tool_name = part.get("tool")
            args = part.get("state", {}).get("input") or {}
            if tool_name == "read":
                path = str(args.get("path") or args.get("filePath") or "")
                path = path.removeprefix(Sandbox.WORKSPACE + "/")
                count = self.reads[path] = self.reads.get(path, 0) + 1
                if count > self.worst:
                    self.worst, self.file = count, path
            elif tool_name in self.WRITE_TOOLS:
                self.reads.clear()

    def looping(self) -> bool:
        self.update()
        return self.worst >= LOOP_REREADS


def read_events(log_path: Path) -> dict:
    """Tokens, steps and leak hits from an OpenCode JSON event log."""
    stats = {"steps": 0, "input": 0, "output": 0, "peak_ctx": 0, "leaks": []}
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "step_finish":
            t = event["part"].get("tokens", {})
            prompt = t.get("input", 0) + t.get("cache", {}).get("read", 0)
            output = t.get("output", 0) + t.get("reasoning", 0)
            stats["steps"] += 1
            stats["input"] += prompt
            stats["output"] += output
            stats["peak_ctx"] = max(stats["peak_ctx"], prompt + output)
        elif event.get("type") == "tool_use":
            state = event["part"].get("state", {})
            call = json.dumps(state.get("input", {}), ensure_ascii=False)
            if LEAK.search(call) or LEAK.search(str(state.get("output", ""))):
                stats["leaks"].append(call[:300])
    return stats


# ---------- tests ----------

def run_tests(sb: Sandbox, project: Path, lang: str, criteria: list[str],
              log_path: Path) -> dict:
    """The acceptance tests against the project. In Docker the tests are mounted
    into this container only, never into the agent's."""
    out_dir = Path(tempfile.mkdtemp(prefix="junit-"))
    junit = out_dir / "junit.xml"
    args = ["--lang", lang, "--ac", ",".join(criteria), "-q", "-p", "no:cacheprovider"]
    # --impl=<path> in one argument: pytest takes a separate argument for a test path
    # and would load the conftest.py the model wrote in its project.
    if sb.docker:
        code = sb.run_logged(
            ["python", "-m", "pytest", "/tests", f"--impl={sb.WORKSPACE}", *args,
             "--junitxml=/out/junit.xml"],
            project, log_path, TEST_TIMEOUT_S, env={"PYTHONDONTWRITEBYTECODE": "1"},
            mounts=[(REPO / "stories" / "tests", "/tests:ro,z"), (out_dir, "/out:z")],
            network="none")
    else:
        code = run_logged(
            [sys.executable, "-m", "pytest", "stories/tests", f"--impl={project}", *args,
             f"--junitxml={junit}"],
            cwd=REPO, log_path=log_path, timeout=TEST_TIMEOUT_S)
    result = {"passed": 0, "failed": 0, "failed_tests": [], "timeout": code is None}
    if junit.exists():
        for case in ET.parse(junit).iter("testcase"):
            name = case.get("classname", "").split(".")[-1] + "::" + case.get("name", "")
            if case.find("failure") is not None or case.find("error") is not None:
                result["failed"] += 1
                result["failed_tests"].append(name)
            elif case.find("skipped") is None:
                result["passed"] += 1
    shutil.rmtree(out_dir, ignore_errors=True)
    result["ok"] = code == 0 and result["failed"] == 0 and result["passed"] > 0
    return result


# ---------- main ----------

def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", required=True,
                   help="Ollama model, e.g. gpt-oss:20b, or a model in SERVER")
    p.add_argument("--frontend", required=True, choices=["vanilla", "react"])
    p.add_argument("--lang", required=True, choices=["en", "ru"])
    p.add_argument("--run", type=int, required=True, help="run number, 1 to 3")
    p.add_argument("--story", required=True, help="story id, e.g. US-01 or US-02a")
    p.add_argument("--note", default="", help="free text for the log")
    p.add_argument("--set", default="",
                   help="a story set run apart from the backlog, e.g. big: projects and logs go to <combo>-<set>")
    p.add_argument("--new-series", action="store_true",
                   help="start a new series of attempts for this story after a harness change")
    p.add_argument("--api-only", action="store_true",
                   help="the story builds the API only: implement's changes to static/ and frontend/ are reverted")
    p.add_argument("--pipeline", choices=["full", "short"], default="full",
                   help="full: specify, plan, tasks, implement; short: specify, implement")
    p.add_argument("--repo-map", action="store_true",
                   help="list the project's files with their functions and routes in AGENTS.md")
    p.add_argument("--work", type=Path, default=Path.home() / ".cache" / "sdd-rtx3090",
                   help="folder for the model projects (outside the repo)")
    p.add_argument("--out", type=Path, default=REPO,
                   help="where runs/ and local/ go; another folder for trial runs")
    p.add_argument("--sandbox", choices=["docker", "none"], default="docker",
                   help="run the agent and the tests in Docker (default) or on this machine")
    p.add_argument("--image", default="sdd-rtx3090", help="Docker image from docker/Dockerfile")
    return p.parse_args()


def main() -> int:
    a = parse_args()
    provider = SERVER.get(a.model, "ollama")
    server_url = os.environ.get(f"{provider.upper()}_URL", "").rstrip("/")
    if not server_url:
        sys.exit(f"Set {provider.upper()}_URL, e.g. http://localhost:11434")
    if provider != "ollama" and not os.environ.get(f"{provider.upper()}_API_KEY"):
        sys.exit(f"Set {provider.upper()}_API_KEY")
    own = a.set == "self"
    if not (SELF_STORY_ID if own else STORY_ID).match(a.story):
        sys.exit(f"bad story id {a.story}")
    combo = f"{a.frontend}-{a.lang}" + (f"-{a.set}" if a.set else "")
    slug = a.model.replace(":", "_").replace("/", "_")
    root = a.work.resolve() / slug / combo / f"run{a.run}"
    story_file = (root / "backlog" if own else REPO / "stories" / a.lang) / f"{a.story}.md"
    if not story_file.exists():
        sys.exit(f"no story file {story_file}")
    project = root / "project"
    if REPO in project.parents:
        sys.exit("the work folder must be outside the repo")
    sb = Sandbox(a.sandbox, a.image, root / "home")
    for name, want in (("specify", SPECKIT_VERSION), ("opencode", OPENCODE_VERSION)):
        got = sb.version(name)
        if got != want:
            sys.exit(f"{name} {got} found, the experiment uses {want}")
    state_path = root / "state.json"
    root.mkdir(parents=True, exist_ok=True)
    if not project.exists():
        init_project(sb, project, a.frontend, a.lang)
    state = json.loads(state_path.read_text()) if state_path.exists() else {
        "closed": [], "attempts": {}}

    if any(c["story"] == a.story for c in state["closed"]):
        sys.exit(f"{a.story} is already closed in this run")
    attempt = state["attempts"].get(a.story, 0) + 1
    # A new series after a change of the harness: attempt numbers go on, so that
    # the logs of the old series stay, and the series gets MAX_ATTEMPTS of its own.
    series = state.setdefault("series_start", {})
    if a.new_series:
        series[a.story] = attempt - 1
    series_start = series.get(a.story, 0)
    if attempt - series_start > MAX_ATTEMPTS:
        sys.exit(f"{a.story} failed {MAX_ATTEMPTS} times: split it")
    state["attempts"][a.story] = attempt
    state_path.write_text(json.dumps(state, indent=2))

    story_text = story_file.read_text(encoding="utf-8")
    if own:
        mapping = json.loads((REPO / "stories" / "PRODUCT-criteria.json").read_text(encoding="utf-8"))
        criteria = [mapping[c] for c in dict.fromkeys(SELF_CRITERION.findall(story_text))
                    if c in mapping]
    else:
        criteria = CRITERION.findall(story_text)
    if not criteria:
        sys.exit(f"no acceptance criteria found in {story_file}")
    suffix = "" if own else a.story[5:]
    parent_id = a.story[:-1] if suffix else None

    # Start from the last closed story with this story's input in place.
    base = state["closed"][-1]["tag"] if state["closed"] else "scaffold"
    git(project, "reset", "-q", "--hard", base)
    git(project, "clean", "-q", "-fd")
    (project / "stories").mkdir(exist_ok=True)
    archived = archive_closed_specs(project, story_file.name, root / "archive")
    if archived:
        print(f"  archived documents of closed stories: {archived}")
    shutil.copy(story_file, project / "stories" / story_file.name)
    shutil.copy(REPO / "stories" / a.lang / "CONTRACT.md", project / "stories" / "CONTRACT.md")
    mapped = write_project_map(project, a.lang, a.repo_map)
    if mapped:
        print(f"  project map in AGENTS.md: {mapped} files")
    title = story_text.splitlines()[0].lstrip("# ").strip()
    old_features = feature_dirs(project)
    feature = create_feature(sb, project, a.story, title)
    prefix = f"{a.story}-a{attempt}"
    # Commit the input, so that a document stage's overrun is measured against it.
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", f"{prefix} input")

    env = sb.opencode_env(project, provider)
    time_scale = TIME_SCALE.get(a.model, 1)

    log_dir = a.out / "runs" / slug / combo / f"run{a.run}"
    log_dir.mkdir(parents=True, exist_ok=True)
    print(f"{a.model} {combo} run{a.run} {a.story} attempt {attempt}, "
          f"{len(criteria)} criteria, base {base}, time limits x{time_scale}")

    spec_tokens = count_tokens(provider, server_url, a.model, story_text)
    started = time.time()
    stages, outcome, last_stage, leaks = {}, None, None, []
    short = a.pipeline == "short"
    for stage in SHORT_STAGES if short else STAGES:
        last_stage = stage
        log_path = log_dir / f"{prefix}-{stage}.jsonl"
        prompt = stage_prompt(project, stage, a.lang, a.story, story_text, feature, short)
        repo_before = repo_status()
        head = git(project, "rev-parse", "HEAD").strip()
        doc_stage = stage in STAGE_ARTIFACT

        def ran_ahead(feature=feature, stage=stage, head=head):
            # The stage's document is there and the agent has moved on to the code.
            return (artifact_written(project, feature, STAGE_ARTIFACT[stage])
                    and any(out_of_scope(project, head)))

        watch = LoopWatch(log_path)

        def stop_when(watch=watch, ran_ahead=ran_ahead, doc_stage=doc_stage):
            return watch.looping() or (doc_stage and ran_ahead())

        t0 = time.time()
        code = sb.run_logged(
            ["opencode", "run", "--standalone", "--auto", "--format", "json",
             "-m", f"{provider}/{a.model}", "--title", f"{prefix} {stage}"],
            project, log_path, round(STAGE_TIMEOUT_S[stage] * time_scale), env=env,
            mounts=sb.opencode_mounts(), stdin_text=prompt, stop_when=stop_when)
        watch.update()
        looped = code == STOPPED and watch.worst >= LOOP_REREADS
        stats = read_events(log_path)
        scrub_home(log_path)
        stats["duration_s"] = round(time.time() - t0)
        stats["exit"] = code
        stats["max_rereads"] = watch.worst
        stats["reread_file"] = watch.file
        leaks += stats.pop("leaks")
        stages[stage] = stats
        if doc_stage:
            # Overrun: files the stage wrote outside the feature folder; they are thrown away.
            stats["overrun"] = revert_out_of_scope(project, head)
        elif a.api_only:
            stats["ui_reverted"] = revert_ui(project, head)
        git(project, "add", "-A")
        git(project, "commit", "-q", "--allow-empty", "-m", f"{prefix} {stage}")
        print(f"  {stage}: {stats['duration_s']} s, {stats['steps']} steps, "
              f"peak context {stats['peak_ctx']}, max rereads {watch.worst}, exit {code}"
              + (f", overrun {len(stats['overrun'])} files reverted" if stats.get("overrun") else "")
              + (f", UI files reverted: {stats['ui_reverted']}" if stats.get("ui_reverted") else ""))

        escaped = sorted(repo_status() - repo_before)
        if escaped:
            outcome = "escaped"
            print(f"  the agent changed files in the repo: {escaped}")
        elif looped:
            outcome = "loop"
            print(f"  stopped: {watch.file} read {watch.worst} times with no file changed")
        elif not doc_stage:
            if code is None:
                outcome = "timeout"
            elif code != 0:
                outcome = "agent_error"
        else:
            # A document stage counts by its document, whatever way the session ended.
            if stage == "specify" and not artifact_written(project, feature, "spec.md"):
                # The agent wrote the spec into a folder of its own: take that folder.
                own = sorted(d for d in feature_dirs(project) - old_features - {feature}
                             if artifact_written(project, d, "spec.md"))
                if own:
                    shutil.rmtree(project / "specs" / feature)
                    feature = own[-1]
                    stats["feature_adopted"] = feature
            if not artifact_written(project, feature, STAGE_ARTIFACT[stage]):
                outcome = ("timeout" if code is None else
                           "agent_error" if code not in (0, STOPPED) else "no_artifact")
            elif point_to_feature(project, feature):
                stats["feature_json_fixed"] = True
                git(project, "add", "-A")
                git(project, "commit", "-q", "-m", f"{prefix} {stage}: feature.json restored")
        if outcome:
            break

    num_ctx = loaded_context(provider, server_url, a.model)
    layout = layout_of(project, base) if "implement" in stages else None
    tests = None
    if not outcome and a.frontend == "react":
        last_stage = "build"
        log_path = log_dir / f"{prefix}-build.txt"
        code = sb.run_logged(["npm", "run", "build"], project, log_path, BUILD_TIMEOUT_S,
                             subdir="frontend")
        scrub_home(log_path)
        if code != 0:
            outcome = "build_failed"
    if not outcome:
        last_stage = "test"
        all_criteria = list(dict.fromkeys(
            [c for closed in state["closed"] for c in closed["criteria"]] + criteria))
        log_path = log_dir / f"{prefix}-tests.txt"
        tests = run_tests(sb, project, a.lang, all_criteria, log_path)
        scrub_home(log_path)
        outcome = "pass" if tests["ok"] else ("timeout" if tests["timeout"] else "fail")
        print(f"  tests: {tests['passed']} passed, {tests['failed']} failed")

    diff_path = log_dir / f"{prefix}.diff"
    diff_path.write_text(git(project, "diff", base, "HEAD", "--", ".",
                             *(f":!{f.rstrip('/')}" for f in RUNNER_FILES)), encoding="utf-8")
    scrub_home(diff_path)
    if outcome == "pass":
        tag = f"closed/{a.story}"
        state["closed"].append({"story": a.story, "criteria": criteria, "tag": tag})
        state_path.write_text(json.dumps(state, indent=2))
        export_project(project, a.out / "local" / slug / combo / f"run{a.run}")
    else:
        tag = f"attempt/{prefix}"
    git(project, "tag", "-f", tag)

    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "story_id": a.story, "parent_id": parent_id, "depth": len(suffix),
        "model": a.model, "server": provider, "frontend": a.frontend, "lang": a.lang, "run": a.run,
        "set": a.set or None,
        "num_ctx": num_ctx, "stage": last_stage, "attempt": attempt, "outcome": outcome,
        "spec_tokens": spec_tokens, "criteria_count": len(criteria),
        "criteria": criteria if own else None,
        "duration_s": round(time.time() - started),
        "local_tokens": {"input": sum(s["input"] for s in stages.values()),
                         "output": sum(s["output"] for s in stages.values())},
        "peak_ctx": max((s["peak_ctx"] for s in stages.values()), default=0),
        "stages": stages,
        "tests": tests and {k: tests[k] for k in ("passed", "failed", "failed_tests")},
        "layout": layout and layout["layout"], "stray_py": layout and layout["stray_py"],
        "sandbox": a.sandbox, "time_scale": time_scale,
        "series_start": series_start, "archived": archived, "api_only": a.api_only,
        "pipeline": a.pipeline, "repo_map": mapped, "loop_rereads": LOOP_REREADS,
        "leaks": leaks,
        "claude_tokens": None,
        "note": a.note,
    }
    with open(a.out / "runs" / f"{slug}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    if layout and layout["layout"] != "ok":
        print(f"  layout {layout['layout']}: {layout['stray_py']}")
    print(f"{outcome.upper()} at {last_stage}, {record['duration_s']} s, log {log_dir}")
    if leaks:
        print(f"WARNING: {len(leaks)} tool calls touched the tests or the repo, see the log")
    want_ctx = CONTEXT.get(a.model, DEFAULT_CONTEXT)
    if num_ctx and num_ctx != want_ctx:
        print(f"WARNING: the server runs the model with context {num_ctx}, not {want_ctx}")
    return 0 if outcome == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
