import argparse
import base64
import errno
from datetime import date, datetime
import hashlib
import html
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from functools import lru_cache
import os
import platform
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from urllib.parse import parse_qs, quote, unquote, urlparse
import urllib.request
import uuid
import webbrowser

SCRIPT = Path(__file__).resolve()
SKILL = SCRIPT.parents[1]
PAGE = SKILL / "assets/board.html"
# The board runs the flow that a workflow skill, such as Project Workflow's feature-flow, publishes in this manifest.
MANIFEST = "assets/workflow.json"
CONTRACT = 10
# Manifests of these contracts load too: contract 9 draws its connections from the lane, branches and repair.
CONTRACTS = (9, 10)
EDGE_KINDS = {"next", "optional", "repair"}
# What an orchestrator turn returns: where the board waits next, and what it shows.
TURN_FIELDS = ("wait", "gate", "question", "options", "command", "summary", "subject", "details", "node")
# Per item, when the manifest sets none: role launches, agent minutes, minutes of one turn and tokens.
DEFAULT_BUDGETS = {"role_launches": 40, "feature_minutes": 720, "turn_minutes": 240, "feature_tokens": 40000000}
# A role's key in the manifest is the name of its native subagent.
ROLE_NAME = re.compile(r"[a-z][a-z0-9-]*")
NODE_KINDS = {"rest", "work", "gate"}
# Stages the board owns; the manifest's gates add the review stages between them.
BOARD_STAGES = ("new", "integration", "done")
CHECKS = {"command", "only-paths", "status", "accepted"}
BACKGROUND_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
# An item, or one of its parallel branches as <item>--<branch>.
ACTIVITY_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*(?:--[a-z0-9]+(?:-[a-z0-9]+)*)?\Z")
RESULT_FIELDS = ("stage", "summary", "subject")
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
          ".svg": "image/svg+xml"}
QUIET_AFTER = 300
# The closing column shows only the latest closed items, from the board and from the index.
CLOSED_SHOWN = 10
# Reasoning effort levels a model profile may ask for; Codex and Claude Code accept the same names.
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# Subscription quota: no agent session starts while a window is at or above this percent (--pause-at). The board
# reads the quota this often while an agent works and rechecks a pause this often.
PAUSE_AT = 95
QUOTA_POLL = 8
PAUSE_CHECK = 5
# A pause without a known reset time is checked again after this long.
PAUSE_FALLBACK = 1800
# The pause of an item the user paused: it has no reset time and only the user resumes it.
MANUAL_PAUSE = {"until": None, "reason": "Pausada por ti", "manual": True}
# Executor errors that mean the subscription quota ran out.
LIMIT_ERROR = re.compile(r"usage limit|hit your limit|rate.?limit|quota", re.IGNORECASE)
QUOTA_WINDOWS = {300: "5h", 10080: "semana"}
CLAUDE_WINDOWS = {"five_hour": "5h", "seven_day": "semana"}
CHILD_POLL = 8
# A preflight may start Docker or a database and wait for them: it gets longer than an ordinary CLI call.
PREFLIGHT_TIMEOUT = 1860  # one backend capacity wait plus the 900 s start deadline and final probes
# Only the board stops an integration backend: the workflow's integration-stop requires this variable, which
# no agent session inherits.
ENV_OWNER = "WORKFLOW_BOARD_ENV_OWNER"
# A Compose project of the board's prefix is pruned only after this long without containers.
PRUNE_GRACE = 600
# Verify runs whose host failures stop the stage for the user instead of going to a repair.
GATE_RUNS = {"gate", "gate-static"}
# Workflow stage errors whose cause and cure the board knows: it retries them once on its own. Everything else goes
# back to the orchestrator, which recovers or asks the user.
KNOWN_ERRORS = (
    (re.compile(r"Unable to create '[^']*index\.lock': File exists"),
     "lock", "Había un lock de Git residual: el tablero lo retiró y reintenta"),
)
# Executor failure kinds and their policy: (retryable, resume_same_session, retries inside execute).
# quota pauses the stage until the reset and resumes the same session; approval_required and session_lost start
# a new session once; network resumes the same session with backoff; bad_result asks the same session once more
# with the schema error; timeout and crash end the stage in a recoverable error.
FAILURES = {"quota": (True, True, 0), "approval_required": (True, False, 1), "network": (True, True, 3),
            "session_lost": (True, False, 1), "timeout": (True, False, 0), "bad_result": (True, True, 1),
            "crash": (True, False, 0)}
NETWORK_BACKOFF = float(os.environ.get("FEATURE_BOARD_NETWORK_BACKOFF", "5"))
# stderr lines that executors print as warnings: diagnostic noise, never the reason of a failure.
STDERR_NOISE = re.compile(r"^.*(?:configured to ask a human for approval|codex exec` runs non-interactively).*$\n?",
                          re.IGNORECASE | re.MULTILINE)
SESSION_LOST = re.compile(r"thread \S+ not found|no conversation found|session not found", re.IGNORECASE)
NETWORK_ERROR = re.compile(r"stream disconnected|connection (?:reset|refused|closed|error)|websocket|network|"
                           r"error sending request|reconnecting|ECONNRESET|ETIMEDOUT|EAI_AGAIN", re.IGNORECASE)
# A Git lock older than this belongs to no running Git command.
STALE_LOCK = 10 * 60
# Stage transcripts kept per item besides the current one.
TRANSCRIPTS_KEPT = 40
ATTEMPT_OUTCOMES = {"passed", "failed", "cancelled", "interrupted"}
# Fields a role may leave out of its result; they count as empty.
OPTIONAL_FIELDS = {"options", "handoff_id"}
# The orchestrator resumes its item's session between turns, up to this many turns, and starts a new one after each
# gate: a new session reads the item from `brief` instead of resending its whole history.
REUSE_LIMIT = 4
# A session idle longer than this has lost the executor's prompt cache: resuming it would resend its whole history
# uncached, which costs more than a new session reading the item again.
REUSE_IDLE = SESSION_IDLE = 10 * 60
# How long the board trusts its last check of the project's pending workflow migrations.
MIGRATION_TTL = 60
BOARD_RULES = (
    "You run noninteractively for the board. The user reviews and approves on the board, which replaces "
    "interactive dialogs and confirmation questions. Work only in this worktree, on its branch: it is where this "
    "work belongs, not a wrong branch, and the main checkout and other worktrees are off limits. Other features run "
    "at the same time in their own worktrees: their status never blocks this one. Never commit, "
    "switch branches or integrate: the board owns Git and closing. Leave checked changes in the worktree. "
    "The board also owns this worktree's integration backend: it starts it before your turn and keeps it up for "
    "the next role, so you need not stop, restart or tear it down; if you do, it starts it again before the next "
    "role. If it fails, report it as a blocker. "
    "When you stop to ask the user, put the question in details and two to four short answers in options, one per "
    "line, your recommended answer first; otherwise leave options empty."
)
# Every result field is one string; models that return a list or null break the result.
STRING_RULE = ("Every field is a single JSON string, never a list, object, number or null: write several items "
               "as lines inside the string, and use \"\" for a field with nothing to say.")
# Without a subject rule in the manifest, any one-line subject is valid.
SUBJECT_RULE = "a one-line commit subject that summarizes the change"
# Pixel characters the board can draw for a role's agent; a role without avatar gets the robot.
AVATARS = ("developer", "planner", "designer", "inspector", "photographer", "archivist", "mechanic", "robot", "conductor")
# The orchestrator's character when the manifest names none; the robot is the operator's.
ORCHESTRATOR_AVATAR = "conductor"
# The board's operator: a chat with an agent of the board's executor that fixes what blocks the board.
BOT_LEVELS = ("read", "board", "full")
BOT_FIELDS = ("reply", "level", "action")
INTERVIEW_FIELDS = ("reply", "state", "options")
PROPOSAL_FIELDS = (*INTERVIEW_FIELDS, "proposal")
BOARD_PACKAGE_INSTALLER = Path("/usr/local/sbin/workflow-board-install")
# Other root brokers the service account may run with sudo -n, each with fixed arguments.
BOARD_DOCKER_BROKER = Path("/usr/local/sbin/workflow-board-docker")
BOARD_DIAG_BROKER = Path("/usr/local/sbin/workflow-board-diag")
BOT_RULES = (
    "You are the operator of a feature board: a local service that runs agent sessions on the items of a project. "
    "You only help with problems of the board, its projects, its agents and executors, and the machine they run "
    "on: stuck or failed items, state files, worktrees, Git, tools, PATH, Docker, authentication. Turn down "
    "anything else in one short sentence. Reply in Spanish, briefly, in Markdown. Investigate before changing "
    "anything, change only what the problem needs and check that it worked. Do not do an item's stage work "
    "yourself: leave the item ready and retry it through the board. Never change the board's or the workflow "
    "skills' installation (their scripts, skills and manifests), even with root access: they are deployed from "
    "their repositories and a local edit is lost or breaks the next deployment. When the fix belongs there, "
    "describe the change in your reply instead. Never edit the board's state files (<id>.json, its journal) and never "
    "restart the board's service: the board's recovery API covers stuck items. When the cause is outside your reach "
    "(a credential, a service, a tool outside Debian), do not retry in a loop: report a blocker with impediment, "
    "owner and resume_when, the exact command or condition included.")
BOT_ACCESS = {
    "read": "Your access this turn is read-only: look, but change nothing.",
    "board": "Your access this turn covers the project, its worktrees, its Git data and the board's state, with "
             "commands there and the network; you may not install software, use sudo or change the machine's "
             "configuration (PATH, shell startup files, system settings).",
    "full": "Your access this turn is the whole machine. Say what you changed.",
}
BOT_ESCALATE = (
    "When the fix needs more access than this turn has, do not try it: return level with the access it needs "
    "(board or full) and action with the exact change you would make and why, in Spanish; the user may allow it "
    "for one turn. Otherwise return level and action empty. reply: your answer to the user.")
# Read-only commands for the read level, and machine-wide commands the board level denies to Claude and OpenCode.
READ_COMMANDS = ("ls", "cat", "head", "tail", "grep", "rg", "find", "wc", "stat", "file", "pwd", "which", "type",
                 "env", "printenv", "echo", "uname", "sw_vers", "ps", "lsof", "df", "du", "jq", "git status",
                 "git log", "git diff", "git show", "git branch", "git worktree list", "git rev-parse", "git remote",
                 "docker ps", "docker version", "docker info")
SYSTEM_COMMANDS = ("sudo", "su", "brew", "apt", "apt-get", "dnf", "yum", "pacman", "port", "snap", "softwareupdate",
                   "installer", "launchctl", "systemctl", "chsh", "defaults write", "npm install -g", "npm i -g",
                   "pnpm add -g", "pip install", "pip3 install", "pipx install", "pip download", "pip3 download",
                   "python -m pip", "python3 -m pip", "uv pip", "uv add", "uv tool install", "npm install", "npm i",
                   "npm ci", "pnpm install", "pnpm add", "yarn add", "yarn install", "bun add", "bun install",
                   "npx playwright install", "playwright install", "gem install", "cargo install", "go install")


class WorkflowError(Exception):
    pass


class ExecutorError(WorkflowError):
    pass


class Correction(WorkflowError):
    """An orchestrator result the board does not accept; it goes back to the orchestrator with the problem."""


class Ownership(WorkflowError):
    """An agent took over what only the board does (the branch, its commits): the user looks before it goes on."""


class Blocked(WorkflowError):
    """The orchestrator stopped to ask the user; options are its suggested answers, the recommended one first."""

    def __init__(self, message, options=()):
        super().__init__(message)
        self.options = list(options)


class EnvironmentDown(Blocked):
    """The integration backend did not get ready; the blocker is in the item's state. The orchestrator sees it
    first, and the user only when it cannot recover."""


def ui_style():
    return PAGE.with_name("ui.css").read_text(encoding="utf-8")


def ui_icons():
    return PAGE.with_name("icons.svg").read_text(encoding="utf-8")


def brand_uri():
    svg = PAGE.with_name("workflow.svg").read_text(encoding="utf-8")
    return "data:image/svg+xml," + quote(svg.strip())


MOBILE_LINKS = """<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="apple-mobile-web-app-title" content="Workflow Board">
<meta name="theme-color" content="#07070d">"""


NOTIFICATIONS = """<div id="notifications" class="actions" hidden>
<button type="button" class="action secondary">Activar avisos</button>
<button type="button" class="action secondary" data-test-push hidden>Probar aviso</button>
<span role="status"></span></div><script defer src="/notifications.js"></script>"""


def board_html(hosted=False):
    # Keep both the token-protected standalone page and the hosted board self-contained.
    page = PAGE.read_text(encoding="utf-8").replace('="workflow.svg"', f'="{brand_uri()}"')
    if hosted:
        page = page.replace("</head>", MOBILE_LINKS + "</head>", 1).replace("<!-- notifications -->", NOTIFICATIONS)
    return page.replace('<link rel="stylesheet" href="ui.css">', f"<style>{ui_style()}</style>").replace(
        "<!-- icons -->", ui_icons())


def answer_options(text):
    """Up to four one-line answers from a role's options field, without list markers."""
    lines = (re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip() for line in str(text or "").splitlines())
    return [line[:200] for line in lines if line][:4]


class StaleState(WorkflowError):
    """A transition expected a `rev` the item no longer has."""


class Conflict(WorkflowError):
    """Updating the item's branch with the principal branch conflicts beyond the item index."""


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


VERDICT = re.compile(r"(?:verdict|veredicto)\s*:\s*(.*)", re.I)
ACCEPT = {"accept", "aceptar", "aceptado", "aceptada"}


def validation_verdicts(text):
    """List (line number, line, verdict) in validation.md, ignoring Markdown emphasis and fenced examples."""
    verdicts, fence = [], None
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if marker:
            run = marker[1]
            fence = run if fence is None else (None if run[0] == fence[0] and len(run) >= len(fence) else fence)
            continue
        item = None if fence else re.fullmatch(r"\s*[-*+]\s+(.*)", line)
        match = item and VERDICT.fullmatch(re.sub(r"[*_`]", "", item[1]).strip())
        if match:
            word = re.match(r"[^\W\d_]*", match[1].strip().casefold())[0]
            verdicts.append((number, line.strip(), "accept" if word in ACCEPT else word or match[1].strip()))
    return verdicts


def accept_problems(text):
    """What keeps validation.md from stating one accept verdict, as facts for the user."""
    expected = "«- Verdict: accept»"
    verdicts = validation_verdicts(text)
    if not verdicts:
        return [f"validation.md no tiene la línea del veredicto. Esperada: {expected}"]
    if len(verdicts) > 1:
        return [f"validation.md tiene {len(verdicts)} veredictos (líneas "
                f"{', '.join(str(number) for number, _, _ in verdicts)}); se esperaba uno solo: {expected}"]
    number, line, verdict = verdicts[0]
    return [] if verdict == "accept" else [f"validation.md, línea {number}: «{line}»; se esperaba {expected}"]


def command(*args, cwd, stdin=None, timeout=120, env=None, check=True):
    result = subprocess.run(
        args, cwd=cwd, input=stdin, capture_output=True, encoding="utf-8",
        errors="replace", timeout=timeout, creationflags=BACKGROUND_FLAGS, env=env,
    )
    if not check:
        return result.returncode
    require(result.returncode == 0, f"{args[0]} {args[1]}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout.rstrip("\r\n")


def merge_index(base, local, incoming, key="id"):
    maps = [{entry[key]: entry for entry in version} for version in (base, local, incoming)]
    merged = []
    for ident in dict.fromkeys(ident for version in maps for ident in version):
        ancestor, ours, theirs = (version.get(ident) for version in maps)
        require(ours == ancestor or theirs == ancestor or ours == theirs,
                f"Concurrent changes to index entry {ident}")
        entry = theirs if ours == ancestor else ours
        if entry is not None:
            merged.append(entry)
    return merged


def string_fields(result, fields):
    """Turn every field of a result into the string the board expects, in place.

    Despite the schema and the prompt, some models return a field as a list or null: a list of strings becomes
    one item per line, any other list or object its JSON text, and null or a missing optional field empty."""
    if not isinstance(result, dict):
        return result
    for field in fields:
        value = result.get(field)
        if value is None and (field in result or field in OPTIONAL_FIELDS):
            result[field] = ""
        elif isinstance(value, list) and all(isinstance(item, str) for item in value):
            result[field] = "\n".join(value)
        elif isinstance(value, (list, dict)):
            result[field] = json.dumps(value, ensure_ascii=False)
    return result


def parse_result(text, fields=RESULT_FIELDS):
    decoder = json.JSONDecoder()
    for start in reversed([index for index, char in enumerate(text) if char == "{"]):
        try:
            value, _ = decoder.raw_decode(text, start)
        except ValueError:
            continue
        if isinstance(value, dict) and set(fields) - OPTIONAL_FIELDS <= value.keys():
            return value
    raise WorkflowError("Executor did not return a result object")


# Executor processes by the thread that runs them, so the board can stop them when it closes.
PROCESSES = {}
# When each executor stream that is running now started, by its log, so a card can count the running session's time.
LIVE = {}
GROUP = ({"creationflags": BACKGROUND_FLAGS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
         else {"start_new_session": True})


def kill_tree(process):
    """Stop an executor and everything it started (OpenCode also stops its subagents)."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True,
                       creationflags=BACKGROUND_FLAGS)
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError:
            # Right after Popen the child may not have called setsid yet, or the group may be going away: macOS then
            # refuses killpg with EPERM. Stop the process itself; its group gets the signal once it exists.
            try:
                process.terminate()
            except ProcessLookupError:
                pass


def stream(args, cwd, timeout, log, stdin=None, env=None, recover=None):
    """Run an executor and stream its output into log so the board can follow the agent live."""
    log.parent.mkdir(parents=True, exist_ok=True)
    start = len(log.read_text(encoding="utf-8", errors="replace")) if log.exists() else 0
    # Some executors (OpenCode) take their directory from PWD, which Popen's cwd leaves pointing at the board.
    env = {**(env if env is not None else os.environ), "PWD": str(Path(cwd).resolve())}
    started = time.time()
    timed_out = False
    answer_at = None
    with log.open("a", encoding="utf-8") as output, tempfile.TemporaryFile("w+", encoding="utf-8") as errors:
        try:
            process = subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                       stdout=output, stderr=errors, encoding="utf-8", errors="replace", env=env, **GROUP)
        except OSError as error:
            raise ExecutorError(f"No se pudo iniciar {args[0]}: {error}") from error
        PROCESSES[threading.get_ident()] = process
        LIVE[str(log)] = started
        beat = BEATS.get(threading.get_ident())
        try:
            if recover is None and beat is None:
                process.communicate(stdin, timeout=timeout)
            else:
                deadline = time.monotonic() + timeout
                while True:
                    try:
                        process.communicate(stdin, timeout=max(0, min(1, deadline - time.monotonic())))
                        break
                    except subprocess.TimeoutExpired:
                        stdin = None
                        # Each line the agent streams renews the stage's lease (throttled), and silence too.
                        if beat is not None:
                            beat()
                        if recover is not None and answer_at is None and recover():
                            answer_at = time.time()
                            deadline = min(deadline, time.monotonic() + 10)
                        if time.monotonic() >= deadline:
                            raise
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_tree(process)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        finally:
            PROCESSES.pop(threading.get_ident(), None)
            LIVE.pop(str(log), None)
        errors.seek(0)
        error = errors.read().strip()[-2000:]
    events = log.read_text(encoding="utf-8", errors="replace")[start:]
    recovered = timed_out and recover is not None and recover()
    parsed = list(json_lines(events))
    usage = [event["usage"] for event in parsed
             if event.get("type") == "turn.completed" and isinstance(event.get("usage"), dict)]
    record_metric(log, started=started, answer_at=answer_at, process_exited=time.time(),
                  exit=process.returncode, timed_out=timed_out,
                  recovered=recovered, usage=usage, tokens=stream_tokens(parsed),
                  session=next((event.get("thread_id") for event in parsed if event.get("type") == "thread.started"), None),
                  tools=sum(event.get("type") == "item.completed" and
                            event.get("item", {}).get("type") in {"command_execution", "mcp_tool_call", "web_search"}
                            for event in parsed))
    return StreamRun(events, exit=process.returncode, timed_out=timed_out, recovered=recovered, stderr=error)


class StreamRun(str):
    """An executor's event stream, with how its process ended: the raw evidence the CLI adapter classifies."""

    def __new__(cls, events, exit=0, timed_out=False, recovered=False, stderr=""):
        value = super().__new__(cls, events)
        value.exit, value.timed_out, value.recovered, value.stderr = exit, timed_out, recovered, stderr
        return value


class SessionPrompt(str):
    """A prompt for a resumed session that also carries, as fresh, the prompt for a new one."""

    def __new__(cls, text, fresh):
        value = super().__new__(cls, text)
        value.fresh = fresh
        return value


class RolePaused(WorkflowError):
    """The executor stopped between roles, with the completed role's work in the worktree."""


class AgentFailure(WorkflowError):
    """An agent session that ended without a valid result; run is its AgentRun."""

    def __init__(self, run):
        super().__init__(run["failure"]["message"])
        self.run = run
        self.kind = run["failure"]["kind"]


def agent_failure(kind, executor, message):
    retryable, same, _ = FAILURES[kind]
    return {"kind": kind, "retryable": retryable, "resume_same_session": same, "message": f"{executor}: {message}"}


def stderr_text(stderr):
    """stderr without the executor's known warnings: diagnostic text only."""
    return STDERR_NOISE.sub("", stderr or "").strip()


def classify_failure(executor, events, output, timeout, invalid=None):
    """The failure of a session without a valid result, from its structured events first, then its exit code.

    stderr never decides the kind: it only completes the message of a crash. invalid: why a result that arrived
    does not meet the schema."""
    message = stream_error(events)
    completed = any(event.get("type") in {"turn.completed", "result"} and not event.get("is_error") for event in events)
    limited = any(event.get("type") == "rate_limit_event"
                  and (event.get("rate_limit_info") or {}).get("status") == "rejected" for event in events)
    if limited or (message and LIMIT_ERROR.search(message)):
        return agent_failure("quota", executor, message or "Cuota agotada")
    if message and SESSION_LOST.search(message):
        return agent_failure("session_lost", executor, message)
    approval = next((event for event in events if "approval" in str(event.get("type", "")).casefold()
                     or "approval" in str((event.get("item") or {}).get("type", "")).casefold()), None)
    if approval is not None:
        return agent_failure("approval_required", executor,
                             message or "La sesión pidió una aprobación que nadie puede dar")
    if message and NETWORK_ERROR.search(message) and not completed:
        return agent_failure("network", executor, message)
    if getattr(output, "timed_out", False):
        return agent_failure("timeout", executor, f"la etapa superó {timeout} s sin un resultado válido")
    if invalid:
        return agent_failure("bad_result", executor, invalid)
    code = getattr(output, "exit", 0)
    if message or code:
        detail = message or stderr_text(getattr(output, "stderr", "")) or f"terminó con el código {code}"
        return agent_failure("crash", executor, detail)
    return agent_failure("bad_result", executor, "la sesión terminó sin un resultado")


def result_problem(value, fields):
    """Why value is not a result with fields, or None when it is one."""
    if not isinstance(value, dict):
        return "el resultado no es un objeto JSON"
    missing = [field for field in fields if field not in value and field not in OPTIONAL_FIELDS]
    return f'al resultado le faltan los campos {", ".join(missing)}' if missing else None


def stream_tokens(events):
    """The tokens a session spent, from its event stream: input (cached included), cached and output.

    Codex reports each turn with its input already counting the cached part; Claude reports the whole run, and
    OpenCode each step, with the cache apart."""
    total = {}
    partial = False
    for event in events:
        kind = event.get("type")
        if kind not in ("turn.completed", "result", "step_finish"):
            continue
        step = kind == "step_finish"
        usage = (event.get("part") or {}).get("tokens") if step else event.get("usage")
        if not isinstance(usage, dict):
            partial = True
            continue
        keys = ("input", "output") if step else ("input_tokens", "output_tokens")
        for key, field in zip(("input", "output"), keys):
            value = usage.get(field)
            if type(value) is int and value >= 0:
                total[key] = total.get(key, 0) + value
            else:
                partial = True
        if step:
            cache = usage.get("cache") if isinstance(usage.get("cache"), dict) else {}
            cached = token_count(cache, ("read", "write"))[0] or 0
            reasoning = token_count(usage, ("reasoning",))[0]
            if reasoning:
                total["output"] = total.get("output", 0) + reasoning
        elif kind == "result":
            cached = token_count(usage, ("cache_read_input_tokens", "cache_creation_input_tokens"))[0] or 0
        else:
            cached = token_count(usage, ("cached_input_tokens",))[0] or 0
        if cached and kind != "turn.completed":
            total["input"] = total.get("input", 0) + cached
        total["cached"] = total.get("cached", 0) + cached
    # A missing counter in one turn remains missing even when another turn reports both.
    if partial:
        total["partial"] = True
    return total


def stream_error(events):
    """The reason an executor gives in its event stream when it fails without writing to stderr."""
    for event in reversed(events):
        kind = event.get("type")
        if kind == "result" and event.get("is_error") and isinstance(event.get("result"), str) and event["result"].strip():
            return event["result"].strip()
        problem = event.get("error") if kind in {"error", "turn.failed", "session.error"} else None
        if kind == "error" and isinstance(event.get("message"), str) and event["message"].strip():
            return event["message"].strip()
        if isinstance(problem, dict):
            problem = problem.get("message") or (problem.get("data") or {}).get("message") or problem.get("name")
        if isinstance(problem, str) and problem.strip():
            return problem.strip()
    return ""


def known_error(text):
    """The kind and note of a known error in text, or None."""
    return next(((kind, note) for pattern, kind, note in KNOWN_ERRORS if pattern.search(text or "")), None)


def error_signature(text):
    """An error without its numbers, ids and paths, so the same failure compares equal across runs."""
    text = re.sub(r"[0-9a-f]{8,}|\d+", "#", text or "")
    return hashlib.sha256(re.sub(r"\s+", " ", text).strip()[:500].encode("utf-8")).hexdigest()[:16]


def remove_stale_lock(text, worktree):
    """Remove the index.lock an error names when it is old and inside a Git folder; True when it did."""
    found = re.search(r"Unable to create '([^']*index\.lock)'", text or "")
    if not found:
        return False
    lock = Path(found[1])
    try:
        if ".git" not in lock.parts or time.time() - lock.stat().st_mtime < STALE_LOCK:
            return False
        lock.unlink()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return True


def keep_transcript(log, folder, ident):
    """Move the last stage's transcript aside before the next stage starts a new one."""
    try:
        if not log.is_file() or not log.stat().st_size:
            return
        folder.mkdir(parents=True, exist_ok=True)
        log.replace(folder / f"{ident}.{time.strftime('%Y%m%d-%H%M%S')}.agent.jsonl")
        kept = sorted(folder.glob(f"{ident}.*.agent.jsonl"))
        for old in kept[:-TRANSCRIPTS_KEPT]:
            old.unlink()
    except OSError as error:
        print(f"No se pudo guardar la transcripción de {ident}: {error}", file=sys.stderr, flush=True)


def deployed_versions(*folders):
    """The commit and plugin version each folder runs from: DEPLOYED_COMMIT, else Git, else unknown."""
    versions = {}
    for key, folder in folders:
        folder = Path(folder).resolve()
        commit, version = None, None
        for parent in (folder, *folder.parents):
            marker = parent / "DEPLOYED_COMMIT"
            if commit is None and marker.is_file():
                commit = marker.read_text(encoding="utf-8").strip()[:40] or None
            for manifest in (parent / ".claude-plugin/plugin.json", parent / "plugin.json"):
                if version is None and manifest.is_file():
                    version = (read_json(manifest) or {}).get("version")
        catalog = folder.parent / "index.json"
        if catalog.is_file():
            entry = next((item for item in (read_json(catalog) or {}).get("skills", [])
                          if item.get("name") == folder.name), {})
            versions[key + "_digest"] = entry.get("version")
        if key == "skills" and version is None:
            migrations = folder.parent / "workflow-migrate/references/migrations.md"
            if migrations.is_file():
                release = re.search(r"(?m)^## (\d+\.\d+\.\d+) *$", migrations.read_text(encoding="utf-8"))
                version = release[1] if release else None
        if commit is None:
            try:
                commit = command("git", "rev-parse", "HEAD", cwd=folder, timeout=10).strip() or None
            except (WorkflowError, OSError, subprocess.SubprocessError, ValueError):
                commit = None
        versions[f"{key}_commit"], versions[f"{key}_version"] = commit, version
    return versions


def record_metric(log, **record):
    try:
        with log.with_suffix(".metrics.jsonl").open("a", encoding="utf-8") as metrics:
            metrics.write(json.dumps(record) + "\n")
    except OSError as error:
        print(f"No se pudo guardar la métrica de {log.name}: {error}", file=sys.stderr, flush=True)


def json_lines(text):
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            yield value


def rollout_limits(path):
    """The last quota a Codex session rollout recorded, as (timestamp, windows), or None."""
    with path.open("rb") as handle:
        handle.seek(max(0, path.stat().st_size - 512 * 1024))
        lines = handle.read().decode("utf-8", errors="replace").splitlines()
    for line in reversed(lines):
        if '"rate_limits"' not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        limits = (event.get("payload") or {}).get("rate_limits") if isinstance(event, dict) else None
        windows = [{"name": QUOTA_WINDOWS.get(window.get("window_minutes"), f'{window.get("window_minutes")} min'),
                    "percent": float(window["used_percent"]), "resets": window.get("resets_at")}
                   for window in (limits or {}).values()
                   if isinstance(window, dict) and isinstance(window.get("used_percent"), (int, float))]
        if windows:
            return str(event.get("timestamp", "")), windows
    return None


def codex_limits(home, now=None):
    """The account's latest quota from Codex's session rollouts of today and yesterday, whichever session wrote it."""
    now = now or time.time()
    sessions = Path(home) / "sessions"
    days = {time.strftime("%Y/%m/%d", time.localtime(now - offset)) for offset in (0, 86400)}
    files = []
    for day in days:
        for path in (sessions / day).glob("rollout-*.jsonl"):
            try:
                files.append((path.stat().st_mtime, path))
            except OSError:
                pass
    readings = [reading for _, path in sorted(files, reverse=True)[:5] for reading in [rollout_limits(path)] if reading]
    return max(readings, key=lambda reading: reading[0])[1] if readings else None


CLAUDE_USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
# How often the board asks Claude's usage endpoint, at most.
CLAUDE_USAGE_TTL = 300
CLAUDE_USAGE_WINDOWS = (("five_hour", "5h"), ("seven_day", "semana"))


def claude_token(now=None):
    """Claude Code's OAuth access token, from the macOS keychain or its credentials file; None when there is none or
    it expired. It is only sent to Claude's own usage endpoint."""
    texts = []
    if sys.platform == "darwin":
        try:
            texts.append(subprocess.run(["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
                                        capture_output=True, text=True, timeout=10).stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    folder = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    try:
        texts.append((folder / ".credentials.json").read_text(encoding="utf-8"))
    except OSError:
        pass
    for text in texts:
        try:
            oauth = json.loads(text).get("claudeAiOauth") or {}
        except (ValueError, AttributeError):
            continue
        token, expires = oauth.get("accessToken"), oauth.get("expiresAt")
        if isinstance(token, str) and token and not (
                isinstance(expires, (int, float)) and expires / 1000 < (now or time.time())):
            return token
    return None


def claude_usage(token, timeout=10):
    """The account's 5-hour and weekly windows from Claude's usage endpoint, as {name, percent, resets}."""
    request = urllib.request.Request(CLAUDE_USAGE_URL, headers={
        "Authorization": f"Bearer {token}", "anthropic-beta": "oauth-2025-04-20", "User-Agent": "feature-board"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    windows = []
    for key, name in CLAUDE_USAGE_WINDOWS:
        window = data.get(key) if isinstance(data, dict) else None
        if isinstance(window, dict) and isinstance(window.get("utilization"), (int, float)):
            try:
                resets = datetime.fromisoformat(str(window.get("resets_at")).replace("Z", "+00:00")).timestamp()
            except ValueError:
                resets = None
            windows.append({"name": name, "percent": float(window["utilization"]), "resets": resets})
    return windows or None


RESET_TIME = re.compile(r"resets\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap]m)?\s*\(([^)]+)\)", re.I)


def reset_from_message(text, now=None):
    """The reset time an executor's quota message states, such as Claude's «resets 5:50pm (UTC)», as the next such
    moment in that time zone; None when the message states none or names an unknown zone."""
    match = RESET_TIME.search(str(text))
    if not match:
        return None
    hour, minute, meridiem, zone = int(match[1]), int(match[2] or 0), (match[3] or "").lower(), match[4].strip()
    if meridiem:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    if hour > 23 or minute > 59:
        return None
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("UTC" if zone.upper() in {"UTC", "GMT", "Z"} else zone)
    except (ImportError, ValueError, KeyError, OSError):
        return None
    now = time.time() if now is None else now
    moment = datetime.fromtimestamp(now, tz).replace(hour=hour, minute=minute, second=0, microsecond=0)
    if moment.timestamp() <= now:
        moment = datetime.fromtimestamp(moment.timestamp() + 86400, tz).replace(hour=hour, minute=minute)
    return moment.timestamp()


def claude_limits(text, threshold):
    """The quota in the last rate_limit_event of a Claude stream. Its utilization is optional, so a warning counts as
    the threshold and a rejection as exhausted; resetsAt may come in seconds or milliseconds."""
    events = [event for event in json_lines(text)
              if event.get("type") == "rate_limit_event" and isinstance(event.get("rate_limit_info"), dict)]
    if not events:
        return None
    info = events[-1]["rate_limit_info"]
    percent = info.get("utilization")
    if isinstance(percent, (int, float)):
        percent = percent * 100 if percent <= 1 else percent
    else:
        percent = {"allowed_warning": threshold, "rejected": 100}.get(info.get("status"))
    resets = info.get("resetsAt")
    if isinstance(resets, (int, float)) and resets > 1e11:
        resets /= 1000
    return [{"name": CLAUDE_WINDOWS.get(info.get("rateLimitType"), "límite"), "percent": percent,
             "resets": resets if isinstance(resets, (int, float)) else None}]


def codex_environment():
    if os.name != "nt":
        return None
    env = os.environ.copy()
    # Start the standalone sandbox instead of requesting the Desktop package identity.
    env.pop("CODEX_WINDOWS_REGISTERED_CORE", None)
    env["PATH"] = os.pathsep.join(
        directory for directory in env.get("PATH", "").split(os.pathsep)
        if not re.search(r"[\\/]OpenAI\.CodexPrimaryRuntime\.[^\\/]+[\\/]dependencies[\\/]native[\\/]powershell[\\/]*$",
                         directory.strip('"'), re.IGNORECASE)
    )
    return env


@contextmanager
def turn_resources():
    """Lease a port across board processes, leaving TCP available for the test server."""
    with tempfile.TemporaryDirectory(prefix="wb-") as scratch, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as lease:
        for _ in range(32):
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                address = probe.getsockname()
                try:
                    lease.bind(address)
                except OSError as error:
                    if error.errno != errno.EADDRINUSE:
                        raise
                    continue
                break
        else:
            raise WorkflowError("No free loopback port for this turn")
        port = str(address[1])
        yield {"WORKFLOW_TEST_PORT": port, "PLAYWRIGHT_PORT": port, "WORKFLOW_RUN_DIR": scratch,
               "TMPDIR": scratch, "TMP": scratch, "TEMP": scratch}


def memory_pressure():
    """Limit new concurrent turns under Linux container or VM memory pressure."""
    try:
        root = Path("/sys/fs/cgroup")
        limit = (root / "memory.max").read_text().strip()
        if limit != "max" and int((root / "memory.current").read_text()) > int(limit) * .85:
            return True
        available = re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())
        return bool(available and int(available[1]) < 1536 * 1024)
    except (OSError, ValueError):
        return False


def product_batch(result):
    raw = result["options"].strip()
    if not raw.startswith("batch:"):
        return []
    try:
        rows = json.loads(raw[6:])
    except ValueError:
        rows = None
    if (result["wait"] != "user" or result["command"].strip() or result["gate"].strip()
            or not isinstance(rows, list) or not 2 <= len(rows) <= 4):
        raise Correction("Use batch: with 2–4 independent product questions only, wait user, no gate or command")
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"question", "options"}
                or not isinstance(row["options"], list) or not 2 <= len(row["options"]) <= 4
                or not all(isinstance(s, str) and 0 < len(s.strip()) <= 300 and "\n" not in s
                           for s in [row["question"], *row["options"]])
                or any(re.search(r"(?i)\b(?:autorizar|permitir|allow)\s+`", s) for s in row["options"])
                or len(set(row["options"])) != len(row["options"])):
            raise Correction("Each batch item needs question and 2–4 distinct short options")
    if len({r["question"] for r in rows}) != len(rows):
        raise Correction("Duplicate batch question")
    return rows


def board_timing(state, ledger, now):
    """Partition elapsed time. Only classify gaps with a known cause."""
    start = state.get("started_at")
    attempts = state.get("attempts", [])
    if not start or not attempts or now < start:
        return {"seconds": None, "partial": True}
    spans, changes = [], {start, now}
    partial = attempts[0].get("n", 1) != 1

    def add(left, right, kind):
        if left is None or right is None or right <= left:
            return
        left, right = max(start, left), min(now, right)
        if left < right:
            spans.append((left, right, kind))
            changes.update((left, right))

    for i, row in enumerate(attempts):
        if not row.get("started") or (not row.get("ended") and row.get("outcome")):
            partial = True
            continue
        add(row["started"], row.get("ended") or now, "execution")
        if i and row.get("action") in ("approve", "revise", "allow"):
            add(attempts[i-1].get("ended"), row["started"], "human")
    if (state.get("stage") in ("design", "implementation") and state.get("waiting", "approval") == "approval"
            and not any(state.get(k) for k in ("running", "blocked", "paused", "error", "escalated"))):
        add(attempts[-1].get("ended"), now, "human")
    for span in state.get("resource_waits", []):
        add(span["at"], span["until"], "technical")
    if sum(state.get("wait_seconds", {}).values()) - sum(
            span["until"] - span["at"] for span in state.get("resource_waits", [])) > 1:
        partial = True
    for row in state.get("blocks", []):
        kind = row.get("kind") or ("human" if "¿" in row.get("key", "") else "unknown")
        if not row.get("kind") and kind == "human":
            partial = True  # Legacy questions carry no explicit wait type.
        add(row.get("at"), row.get("until") or now, kind)
    repair = None
    for row in ledger.get("handoffs", []):
        if not isinstance(row, dict) or row.get("problems") or row.get("duplicate_of"):
            continue
        at = row.get("at")
        if type(at) not in (int, float):
            partial = True
            continue
        if row.get("outcome") in ("revise", "polish"):
            repair = repair or at
        elif repair and row.get("outcome") in ("implemented", "logic", "accept"):
            add(repair, at, "repair")
            repair = None
    if repair:
        add(repair, now, "repair")
    points = sorted(changes)
    seconds = dict(execution=0, repair=0, human=0, technical=0)
    unknown = 0
    for left, right in zip(points, points[1:]):
        kinds = {kind for lo, hi, kind in spans if lo <= left and right <= hi}
        if "execution" not in kinds:
            kinds.discard("repair")
        kind = next((k for k in ("technical", "human", "unknown", "repair", "execution") if k in kinds), None)
        if kind in seconds:
            seconds[kind] += right - left
        else:
            unknown += right - left
    # Sub-second bookkeeping between recorded boundaries is below the display precision.
    return {"seconds": seconds, "unknown": unknown, "partial": bool(partial or unknown >= 1 or not ledger.get("handoffs")),
            "source": "board"}


def flow_metrics(state):
    updates = state.get("base_updates", [])
    return {"base_updates": len(updates), "conflicts": sum(len(x["conflicts"]) for x in updates),
            "revalidations": sum(x["phase"] in ("review", "close") for x in updates),
            "questions": sum(row.get("questions", 0) for row in state["blocks"])
                         if "blocks" in state and all("questions" in row for row in state["blocks"]) else None,
            "blocks": len(state.get("blocks", [])), "recoveries": len(state.get("recoveries", [])),
            "wait_seconds": {k: round(v, 1) for k, v in state.get("wait_seconds", {}).items()}}


def role_environment(env=None, autonomy=None):
    env = {key: value for key, value in (os.environ if env is None else env).items() if key != ENV_OWNER}
    env.update(autonomy or {})
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    env.setdefault("WORKFLOW_RESOURCE_DIR", str(Path.home() / ".workflow-board" / "limits"))
    if env.get("WORKFLOW_TOOL_PATH"):
        env["PATH"] = env["WORKFLOW_TOOL_PATH"] + os.pathsep + env["PATH"]
    return env


GUARD = Path(__file__).resolve().with_name("read_guard.py")
OPENCODE_GUARD = Path(__file__).resolve().parents[1] / "assets/opencode-guard"
GUARDED_TOOLS = {"claude": "Read|Bash|Edit|Write|MultiEdit|NotebookEdit|Agent|Task",
                 "codex": "^(Bash|shell|exec_command|view_image|apply_patch|spawn_agent)$"}


def guard_environment(env, guard, log):
    """The environment of a session whose tools the board guard checks (see read_guard.py), or env unchanged."""
    if not guard or not (guard.get("max_lines") or guard.get("deny_read") or guard.get("protect_backend")
                         or guard.get("block_git") or guard.get("roles")):
        return env
    env = dict(os.environ if env is None else env)
    env["FEATURE_BOARD_GUARD"] = json.dumps({**guard, "state": str(Path(log).parent / "guard"),
                                             "log": str(Path(log).with_suffix(".guard.jsonl"))})
    env["FEATURE_BOARD_GUARD_COMMAND"] = json.dumps([sys.executable, str(GUARD)])
    return env


def guard_hook(executor):
    """The PreToolUse hook that runs the read guard, in the executor's settings shape."""
    command = f'"{sys.executable}" "{GUARD}"'
    return {"matcher": GUARDED_TOOLS[executor], "hooks": [{"type": "command", "command": command, "timeout": 30}]}


def edit_rule(folder):
    """Claude Code permission rule matching every file under an absolute folder."""
    posix = Path(folder).as_posix()
    if re.match(r"^[A-Za-z]:", posix):
        posix = f"/{posix[0].lower()}{posix[2:]}"
    return f"Edit(/{posix.rstrip('/')}/**)"


def opencode_environment(protect, deny_read=(), guarded=False, agents=None):
    """Deny the main checkout to OpenCode, where it counts as an external directory of the worktree session, and
    the files a role must not read (deny_read: patterns such as `*.png`); agents: the roles as subagents."""
    if not protect and not deny_read and not guarded and not agents:
        return None
    env = os.environ.copy()
    try:
        config = json.loads(env.get("OPENCODE_CONFIG_CONTENT") or "{}")
    except ValueError:
        config = {}
    if not isinstance(config, dict):
        config = {}
    permission = config.get("permission")
    permission = permission if isinstance(permission, dict) else {"*": permission} if permission else {}
    if protect:
        external = permission.get("external_directory")
        external = external if isinstance(external, dict) else {"*": external} if external else {}
        external[os.path.join(str(Path(protect).resolve()), "*")] = "deny"
        permission = {**permission, "external_directory": external}
    if deny_read:
        read = permission.get("read")
        # The last matching rule wins, so the denials go after any broader rule.
        read = read if isinstance(read, dict) else {"*": read or "allow"}
        permission = {**permission, "read": {**read, **{pattern: "deny" for pattern in deny_read}}}
    config["permission"] = permission
    if agents:
        config["agents"] = {**(config.get("agents") if isinstance(config.get("agents"), dict) else {}), **agents}
    if guarded:
        # The plugin runs the read guard before every tool; OpenCode loads a configured local plugin from a folder.
        plugins = config.get("plugins") if isinstance(config.get("plugins"), list) else []
        config["plugins"] = [*plugins, str(OPENCODE_GUARD)]
    env["OPENCODE_CONFIG_CONTENT"] = json.dumps(config)
    return env


def bot_access(executor, level, dirs):
    """The executor arguments and environment of an operator turn at an access level: (args, env).

    Codex enforces the levels with its sandbox; Claude and OpenCode with permission rules, which bound the
    operator's tools but not what a permitted shell command can reach."""
    dirs = [str(Path(folder).resolve()) for folder in dirs]
    if executor == "codex":
        mode = {"read": "read-only", "board": "workspace-write", "full": "danger-full-access"}[level]
        extra = (["-c", f"sandbox_workspace_write.writable_roots={json.dumps(dirs)}",
                  "-c", "sandbox_workspace_write.network_access=true"] if level == "board" else [])
        return ["-c", f'sandbox_mode="{mode}"', *extra], None
    if executor == "claude":
        if level == "full":
            return ["--permission-mode", "bypassPermissions"], None
        if level == "read":
            tools = ["Read", "Grep", "Glob", "WebFetch", "WebSearch", *(f"Bash({name}:*)" for name in READ_COMMANDS)]
            return ["--permission-mode", "dontAsk", "--allowedTools", *tools], None
        return ["--permission-mode", "acceptEdits", "--add-dir", *dirs, "--allowedTools", "Bash", "WebFetch",
                "WebSearch", "--disallowedTools", *(f"Bash({name}:*)" for name in SYSTEM_COMMANDS)], None
    env = os.environ.copy()
    if level == "read":
        bash = {"*": "deny", **{f"{name}*": "allow" for name in READ_COMMANDS}}
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps({"permission": {"edit": "deny", "bash": bash}})
    elif level == "board":
        bash = {"*": "allow", **{f"{name}*": "deny" for name in SYSTEM_COMMANDS}}
        external = {"*": "deny", **{os.path.join(folder, "*"): "allow" for folder in dirs}}
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps(
            {"permission": {"edit": "allow", "bash": bash, "external_directory": external}})
    return [], env


def execute(executor, prompt, schema, path, timeout, log, title="Feature board", resume=None, fields=RESULT_FIELDS,
            protect=None, model=None, access=None, deny_read=(), max_read_lines=0, autonomy=None, agents=None,
            guard_settings=None):
    """Run one agent session, new or resumed, and return its result object and session ID.

    The CLI adapter: each attempt returns an AgentRun, and the failures whose policy the adapter owns are retried
    here (FAILURES): a new session once after a real approval request or a lost session, the same session up to
    three times with backoff after a network error, and once with the schema error after a bad result. Any other
    failure, or one past its retries, raises AgentFailure with the run. prompt: a string; a SessionPrompt
    also carries the prompt for a new session, used when the adapter restarts a resumed one."""
    used = {}
    text = prompt
    while True:
        run = attempt(executor, text, schema, path, timeout, log, title, resume, fields, protect, model,
                      access, deny_read, max_read_lines, autonomy, agents, guard_settings)
        pause_dir = (guard_settings or {}).get("pause_dir")
        if pause_dir and (Path(pause_dir) / "ready").exists():
            # The role has finished. Never restart its orchestrator through the adapter's retry policy.
            raise RolePaused(MANUAL_PAUSE["reason"])
        failure = run["failure"]
        if failure is None:
            return run["result"], run["session"]
        kind = failure["kind"]
        record_metric(log, failure=kind, failure_message=failure["message"][:500], at=time.time())
        retries = FAILURES[kind][2]
        if used.get(kind, 0) >= retries or (failure["resume_same_session"] and not run["session"]):
            raise AgentFailure(run)
        used[kind] = used.get(kind, 0) + 1
        if kind == "network":
            time.sleep(NETWORK_BACKOFF * 2 ** (used[kind] - 1))
        if failure["resume_same_session"]:
            resume = run["session"]
        else:
            resume = None
            text = getattr(text, "fresh", text)
        if kind == "bad_result":
            text = (f"The board rejected your result: {failure['message']}. Do not redo the work. Return only the "
                    f"result object with the string fields {', '.join(fields)}.")


def attempt(executor, prompt, schema, path, timeout, log, title="Feature board", resume=None, fields=RESULT_FIELDS,
            protect=None, model=None, access=None, deny_read=(), max_read_lines=0, autonomy=None, agents=None,
            guard_settings=None):
    """One executor run as an AgentRun {session, result, exit, failure}.

    Evidence order: a valid result in the structured channel (--output-last-message, structured_output) wins even
    when the exit code is not zero or the result came late (recorded as exit_anomaly); then the stream's error
    events; then the exit code; stderr is only diagnostic text.

    Sessions get the same access as the board's own process: no sandbox and no approval prompts, so they can run
    Docker, reach the network and install tools such as browsers. protect: the main checkout; Claude and OpenCode get
    permission rules that deny it, and every role is told to work only in its worktree. access: the operator's
    {"level", "dirs"}, which replaces that full access with the level's (see bot_access). deny_read: file patterns
    the role may not read (`*.png`), enforced by Claude's and OpenCode's permission rules and by the read guard.
    max_read_lines: the most lines of a file the role reads at once. Either one turns on the read guard
    (read_guard.py), which each executor runs before its tools: a PreToolUse hook in Claude and Codex, a plugin in
    OpenCode. agents: the (args, OpenCode agents) of agent_definitions, the roles as native subagents of this
    session; guard_settings: the whole board guard configuration, replacing the one built from the limits."""
    agent_args, opencode_agents = agents or ([], None)
    limits, limited_env = bot_access(executor, access["level"], access["dirs"]) if access else (None, None)
    # Every board role also gets the guard's backend note: a session that stops the integration backend is logged.
    guard = guard_settings or ({"max_lines": max_read_lines, "deny_read": list(deny_read), "protect_backend": True}
                               if (max_read_lines or deny_read or not access) else None)
    if executor == "codex":
        with tempfile.TemporaryDirectory() as temporary:
            schema_file = Path(temporary) / "schema.json"
            answer = Path(temporary) / "answer.json"
            schema_file.write_text(json.dumps(schema), encoding="utf-8")
            output_args = ["--json", "--output-schema", str(schema_file), "--output-last-message", str(answer)]
            # A resumed thread keeps the approval reviewer it was saved with: override it, or codex exec rejects the
            # turn. A new one gets it too, so a session restarted after an approval request never asks again.
            output_args += ["-c", 'approval_policy="never"', *agent_args]
            # The step's model profile: a model and a reasoning effort, as config overrides valid when resuming too.
            if model:
                output_args += ["-c", f'model="{model["model"]}"']
                output_args += ["-c", f'model_reasoning_effort="{model["effort"]}"'] if model.get("effort") else []
            if guard:
                hook = guard_hook("codex")
                handler = hook["hooks"][0]
                output_args += ["--dangerously-bypass-hook-trust", "-c",
                                f"hooks.PreToolUse=[{{matcher={json.dumps(hook['matcher'])}, hooks=[{{type=\"command\", "
                                f"command={json.dumps(handler['command'])}, timeout={handler['timeout']}}}]}}]"]
                if guard.get("pause_dir"):
                    for event in ("SubagentStart", "SubagentStop"):
                        output_args += ["-c", f'hooks.{event}=[{{hooks=[{{type="command", '
                                        f'command={json.dumps(handler["command"])}, timeout=30}}]}}]']
                output_args += ["-c", "tools.view_image=false"] if guard.get("deny_read") else []
            sandbox = limits or ["-c", 'sandbox_mode="danger-full-access"']
            args = ["resume", *output_args, *sandbox, resume, "-"] if resume else [*output_args, *sandbox, "-"]
            def recover():
                try:
                    result = json.loads(answer.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return False
                return (isinstance(result, dict) and result.keys() == set(fields)
                        and all(isinstance(value, str) for value in result.values()))

            output = stream(["codex", "--ask-for-approval", "never", "exec", *args],
                            path, timeout, log, stdin=prompt,
                            env=role_environment(guard_environment(limited_env or codex_environment(), guard, log), autonomy),
                            recover=recover)
            events = list(json_lines(output))
            session = next((event["thread_id"] for event in events
                            if event.get("type") == "thread.started" and event.get("thread_id")), resume)
            value, invalid = None, None
            if answer.is_file():
                record_metric(log, answer_written_at=answer.stat().st_mtime)
                try:
                    value = json.loads(answer.read_text(encoding="utf-8"))
                    invalid = result_problem(value, fields)
                except (OSError, ValueError):
                    invalid = "el resultado no es JSON válido"
            return agent_run(executor, session, None if invalid else value, events, output, timeout, log, invalid)
    prompt += "\nEnd your reply with only the result as a JSON object with the string fields " \
              + ", ".join(fields) + ". " + STRING_RULE
    if executor == "claude":
        session = resume or str(uuid.uuid4())
        # A deny rule on the main checkout would also block a worktree nested inside it.
        nested = protect and Path(path).resolve().is_relative_to(Path(protect).resolve())
        denied = ([edit_rule(protect)] if protect and not nested else []) + [f"Read(**/{pattern})" for pattern in deny_read]
        claude_settings = {**({"permissions": {"deny": denied}} if denied else {}),
                           **({"hooks": {"PreToolUse": [guard_hook("claude")]}} if guard else {})}
        if guard and guard.get("pause_dir"):
            for event in ("SubagentStart", "SubagentStop"):
                claude_settings["hooks"][event] = [{"hooks": guard_hook("claude")["hooks"]}]
        settings = ["--settings", json.dumps(claude_settings)] if claude_settings else []
        chosen = (["--model", model["model"]] + (["--effort", model["effort"]] if model.get("effort") else [])
                  if model else [])
        output = stream(["claude", "-p", *(limits or ["--permission-mode", "bypassPermissions"]), *settings, *chosen,
                         *agent_args,
                         "--output-format", "stream-json", "--verbose",
                         "--json-schema", json.dumps(schema), "--resume" if resume else "--session-id", session],
                        path, timeout, log, stdin=prompt, env=role_environment(guard_environment(None, guard, log), autonomy))
        events = list(json_lines(output))
        result = [event for event in events if event.get("type") == "result"]
        value, invalid = None, None
        if result and not result[-1].get("is_error"):
            structured = result[-1].get("structured_output")
            if isinstance(structured, dict):
                value, invalid = structured, result_problem(structured, fields)
            else:
                try:
                    value = parse_result(result[-1].get("result", ""), fields)
                except WorkflowError:
                    invalid = "la respuesta no termina con el objeto JSON del resultado"
        session = (result[-1].get("session_id") if result else None) or session
        return agent_run(executor, session, None if invalid else value, events, output, timeout, log, invalid)
    # A standalone server, because the shared background service ignores this process's configuration.
    chosen = ["-m", opencode_model(model)] if model else []
    output = stream(["opencode", "run", "--standalone", "--auto", "--format", "json", "--title", title, *chosen,
                     *(["--session", resume] if resume else []), prompt], path, timeout, log,
                    env=role_environment(guard_environment(
                        limited_env if access else opencode_environment(protect, deny_read, bool(guard), opencode_agents),
                        guard, log), autonomy))
    events = list(json_lines(output))
    texts = [event["part"].get("text", "") for event in events
             if event.get("type") == "text" and isinstance(event.get("part"), dict)]
    session = next((event["sessionID"] for event in events if event.get("sessionID")), resume)
    value, invalid = None, None
    if texts:
        try:
            value = parse_result("\n".join(texts), fields)
        except WorkflowError:
            invalid = "la respuesta no termina con el objeto JSON del resultado"
    return agent_run(executor, session, value, events, output, timeout, log, invalid)


def agent_run(executor, session, value, events, output, timeout, log, invalid=None):
    """The AgentRun of one attempt: a valid result wins over the exit code; otherwise the classified failure."""
    exit_code = getattr(output, "exit", 0)
    if value is not None:
        if exit_code or getattr(output, "timed_out", False):
            record_metric(log, exit_anomaly={"exit": exit_code, "late": bool(getattr(output, "timed_out", False))})
        return {"session": session, "result": value, "exit": exit_code, "failure": None}
    failure = classify_failure(executor, events, output, timeout, invalid)
    noise = STDERR_NOISE.findall(getattr(output, "stderr", "") or "")
    if noise:
        record_metric(log, stderr_noise=[line.strip()[:200] for line in noise])
    return {"session": session, "result": None, "exit": exit_code, "failure": failure}


def review_sections(markdown, levels):
    """Split only real headings, keeping nested Markdown and fenced examples intact."""
    sections, title, body, fence = [], "", [], ""
    for line in markdown.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if marker:
            run, tail = marker.groups()
            if not fence:
                fence = run
            elif run.startswith(fence) and not tail.strip():
                fence = ""
        heading = None if fence else re.fullmatch(r" {0,3}(#+)[ \t]+(.+?)\s*", line)
        if heading and len(heading[1]) in levels:
            if title or body:
                sections.append((title, "\n".join(body).strip()))
            title, body = heading[2], []
        else:
            body.append(line)
    if title or body:
        sections.append((title, "\n".join(body).strip()))
    return sections


def review_field(sections, *names):
    return next((body for name in names for title, body in sections if body and title.casefold() == name), "")


@lru_cache(maxsize=32)
def review_document(path, inode, modified, size):
    """Reuse unchanged planning documents between snapshots, including while another card is running."""
    return review_sections(path.read_text(encoding="utf-8"), {2})


def proposal_review(folder, summary):
    """Take scope and exact deltas from the proposal under review, never from a generated paraphrase."""
    def document(name):
        path = folder / name
        try:
            if path.resolve() == path.absolute() and path.is_file():
                info = path.stat()
                return review_document(path, info.st_ino, info.st_mtime_ns, info.st_size)
        except (OSError, RuntimeError, UnicodeError):
            pass
        return []

    feature, plan = document("feature.md"), document("plan.md")
    if not feature and not plan:
        return None
    report = review_sections(summary, {2, 3})
    delta = review_field(feature, "delta")
    specs = []
    for title, changes in review_sections(delta, {3}):
        if not title:
            continue
        additions = []
        for operation, block in review_sections(changes, {4}):
            label = {"added": "Añade", "modified": "Modifica", "removed": "Elimina"}.get(operation.lower())
            if not label:
                continue
            if operation.lower() == "removed":
                requirements = [line.lstrip("-* ").strip() for line in block.splitlines() if line.strip()]
                additions.extend({"operation": label, "requirement": req} for req in requirements)
            else:
                for name, body in review_sections(block, {5}):
                    if name:
                        change = re.match(r"^>\s*Change:[ \t]*(.+)", body, flags=re.I)
                        additions.append({"operation": label, "requirement": name,
                                          "change": change[1] if change else ""})
        specs.append({"name": title.replace("`", "").replace("New spec:", "Nueva spec:"),
                      "requirements": additions, "body": changes})
    phases = review_field(plan, "implementation phases", "fases de implementación", "fases", "pasos de implementación")
    steps = [re.sub(r"^(phase|fase)\s+\d+\s*[—–:.\-]\s*", "", title, flags=re.I)
             for title, _ in review_sections(phases, {3}) if title]
    approach = review_field(report, "plan de implementación", "resumen del plan")
    if not approach and not steps:
        approach = phases or review_field(plan, "technical approach", "enfoque técnico", "enfoque",
                                         "implementación", "solución") or review_field(report, "decisiones del plan", "plan")
    return {"kind": "proposal",
            "overview": review_field(report, "qué se va a hacer") or review_field(
                feature, "resumen", "summary", "client summary", "resumen para el cliente", "resumen para cliente")
                        or review_field(report, "resumen", "resumen para el cliente"),
            "scope": review_field(feature, "alcance acordado", "alcance confirmado", "agreed scope", "alcance", "scope")
                     or review_field(report, "alcance") or review_field(
                         feature, "client summary", "resumen para el cliente", "resumen para cliente"),
            "excluded": review_field(feature, "non-goals", "fuera de alcance", "no objetivos"),
            "questions": review_field(feature, "open questions", "preguntas abiertas", "puntos abiertos"),
            "specs": specs, "delta": "" if specs else delta, "plan": approach, "steps": steps}


def review_file(path, reader, default=None):
    """Only regular files below the resolved checkout, without symlink traversal."""
    try:
        if path.resolve() == path.absolute() and path.is_file():
            info = path.stat()
            return reader(path, info.st_ino, info.st_mtime_ns, info.st_size)
    except (OSError, RuntimeError, ValueError):
        pass
    return default


@lru_cache(maxsize=128)
def report_text(path, inode, modified, size):
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=64)
def design_notes(path, inode, modified, size):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("mode") not in ("project", "visual", "wireframe"):
        return None
    references = data.get("references", [])
    if not isinstance(references, list) or len(references) > 2:
        return None
    refs = []
    for item in references:
        if (not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                for k in ("image", "source", "criteria")) or not re.fullmatch(r"assets/[a-zA-Z0-9_-]+\.png", item["image"])
                or not isinstance(item.get("frames"), list) or not all(isinstance(k, str) for k in item["frames"])):
            return None
        refs.append({k: item[k] for k in ("image", "source", "criteria", "frames")})
    return {"mode": data["mode"], "references": refs}


def preview_url(url):
    try:
        if not isinstance(url, str) or re.search(r"[\\\s\x00-\x1f?#]", url):
            return None
        target = urlparse(url)
        if not target.hostname or target.username is not None or target.port == 0:
            return None
        if target.scheme == "https" or (target.scheme == "http" and target.hostname in ("localhost", "127.0.0.1", "::1")):
            return url
    except ValueError:
        pass
    return None


def preview_link(store, state):
    """Only operator-provided review deployments for this exact worktree commit."""
    path = store / "previews" / (state["id"] + ".json")
    config = review_file(path, lambda path, *_: read_json(path))
    if isinstance(config, dict) and state.get("head") and config.get("head") == state["head"]:
        return preview_url(config.get("url"))
    return None


def set_preview(feature, url, cwd):
    require(ID.fullmatch(feature), "Invalid feature ID")
    store = git_store(cwd)
    path = store / "previews" / (feature + ".json")
    require(path.parent.resolve() == path.parent, "Invalid previews directory")
    if url is None:
        path.unlink(missing_ok=True)
        return
    require(preview_url(url), "Use HTTPS or loopback HTTP without credentials, query or fragment")
    state = read_json(store / (feature + ".json"))
    head = command("git", "rev-parse", "HEAD", cwd=cwd)
    require(state and state.get("head") == head and state.get("stage") == "implementation"
            and Path(state["path"]).resolve() == cwd.resolve(), "Run preview in the implementation worktree at the reviewed commit")
    path.parent.mkdir(exist_ok=True)
    write_json(path, {"head": head, "url": url})


def evidence_rows(summary, validation, visual, coverage):
    sections = review_sections(summary, {2, 3, 4}) + review_sections(validation, {2, 3})
    scenarios = coverage.get("scenarios") or {}
    checks, suites, previous = [], [], []
    if scenarios.get("passed") is not None:
        checks.append(f"{scenarios['passed']} de {scenarios.get('total')} superados automáticamente")
    statuses = {"passed": "Superado", "failed": "Fallido", "manual": "Manual", "unknown": "Sin datos",
                "skipped": "Sin ejecutar", "reused": "Reutilizada", "run": "Ejecutada"}
    for check in scenarios.get("checks") or []:
        checks.append(f"{check['id']} · {statuses.get(check.get('status'), 'Sin datos')}")
    for row in coverage.get("suites") or []:
        result = statuses.get(row.get("status"), f"{row.get('passed')}/{row.get('total')}")
        source = row.get("source")
        parts = [row.get("suite"), result, row.get("environment"), statuses.get(source, source), row.get("evidence")]
        for key, label in (("regressions", "Regresiones"), ("unclassified", "Sin comparación con la base")):
            if row.get(key):
                parts.append(label + " — " + ", ".join(row[key]))
        suites.append(" · ".join(filter(None, parts)))
        if row.get("previous"):
            previous.append(row["suite"] + " · " + ", ".join(row["previous"]))
    limits = review_field(sections, "límites", "limitaciones")
    if coverage.get("limited"):
        limits = limits or "Validación con limitaciones."
    tests = {"Escenarios": "\n".join(checks) or review_field(sections, "escenarios") or
             "\n".join(re.findall(r"(?m)^- Criterion: (.*)$", validation)),
             "Suites": "\n".join(suites) or review_field(sections, "cobertura por suite", "suites"),
             "Fallos previos": "\n".join(previous) or review_field(sections, "fallos previos"),
             "Límites": limits}
    if not any(tests.values()):
        tests["Resultados"] = review_field(sections, "pruebas")
    if coverage.get("reported_notes"):
        tests["Notas"] = "\n".join(coverage["reported_notes"].values())
    visual_sections = review_sections(visual, {2, 3, 4}) + review_sections(summary, {2, 3, 4})
    visual_summary = review_field(visual_sections, "revisión visual")
    fidelity = {key: review_field(visual_sections, key.casefold()) for key in ("Fidelidad", "Adaptaciones", "Pendientes")}
    if visual_summary:
        fidelity["Observaciones"] = visual_summary
    elif visual and not any(fidelity.values()):
        fidelity["Observaciones"] = review_field(visual_sections, "comprobaciones", "resultados", "fidelidad visual")
    if validation.strip() == "- Verdict: accept":
        validation = ""  # A bare gate marker adds no report content.
    return {key: value for key, value in {"tests": tests, "visual": fidelity, "validationReport": validation,
                                         "visualReport": visual}.items()
            if (any(value.values()) if isinstance(value, dict) else value)}


def token_count(record, keys):
    values = [record.get(key) for key in keys]
    measured = [value for value in values if type(value) is int and value >= 0]
    return (sum(measured) if measured else None, len(measured) != len(keys))


def add_consumption(roles, role, count, partial):
    item = roles.setdefault(role, {"tokens": None, "partial": False})
    if count is not None:
        item["tokens"] = (item["tokens"] or 0) + count
    item["partial"] |= partial


@lru_cache(maxsize=128)
def task_timing(path, inode, modified, size):
    intervals = json.loads(path.read_text(encoding="utf-8"))
    roles, times = {}, {}
    if isinstance(intervals, list):
        for row in intervals:
            if not isinstance(row, dict):
                continue
            start, end, kind = row.get("start"), row.get("end"), row.get("kind")
            if kind not in ("active", "repair", "repeat", "service", "approval", "channel", "environment", "product", "permission"):
                continue
            if not all(type(value) in (int, float) for value in (start, end)) or end < start:
                times["partial"] = True
                continue
            key = "work" if kind in ("active", "repair", "repeat") else "wait"
            times[key] = times.get(key, 0) + end - start
            bucket = ("repair" if kind == "repair" else "execution" if key == "work"
                      else "human" if kind in ("approval", "product", "permission") else "technical")
            seconds = times.setdefault("seconds", dict(execution=0, repair=0, human=0, technical=0))
            seconds[bucket] += end - start
            if key == "work":
                phase = row.get("phase")
                role_key = {"implementation": "implementer", "validation": "validator", "visual": "visual"}
                times.setdefault("observed", set()).add(role_key.get(phase, row.get("role")))
                if kind == "active" and phase == "implementation":
                    times.setdefault("implementations", []).append((start, end))
            role = row.get("role")
            if isinstance(role, str) and role and (key == "work" or "input_tokens" in row or "output_tokens" in row):
                add_consumption(roles, role, *token_count(row, ("input_tokens", "output_tokens")))
    return times, roles


def session_timing(times, ledger):
    # Never mutate the cached intervals. Older sessions marked repairs as ordinary implementation.
    if not times.get("seconds"):
        return {}
    seconds = times["seconds"].copy()
    rows = [h for h in ledger.get("handoffs", []) if isinstance(h, dict)
            and not h.get("problems") and not h.get("duplicate_of")]
    expected = {h.get("role") for h in rows} & {"implementer", "validator", "visual"}
    missing = expected - times.get("observed", set())
    events = sorted((h for h in rows if type(h.get("at")) in (float, int)), key=lambda h: h["at"], reverse=True)
    pending = set()
    for start, end in times.get("implementations", []):
        while events and events[-1]["at"] <= start:
            event = events.pop()
            if event.get("outcome") in ("revise", "polish"):
                pending.add(event.get("role"))
            elif event.get("outcome") == "accept":
                pending.discard(event.get("role"))
        if pending:
            seconds["execution"] -= end - start
            seconds["repair"] += end - start
    return {"seconds": seconds, "partial": bool(missing or times.get("partial")), "missing_roles": sorted(missing)}


def delivery_metrics(timing, calls):
    times, roles = timing
    times = {k: v for k, v in times.items() if k not in ("observed", "implementations")}
    # Workflow intervals and executor sessions can cover the same activity. Never sum both sources.
    if any(item["tokens"] is not None for item in roles.values()):
        return {**times, "roles": roles, "source": "Intervalos del flujo"}
    measured = {}
    for group in calls:
        for role, item in group.items():
            add_consumption(measured, role, item["tokens"], item["partial"])
    return {**times, "roles": {**roles, **measured}, "source": "Sesiones del ejecutor"}


@lru_cache(maxsize=64)
def delivery_review(summary):
    """Read both generations of the final report. Preserve all supporting evidence in the original summary."""
    report = review_sections(summary, {2, 3})
    outcome = review_field(report, "qué se ha hecho", "qué cambia para el usuario", "qué se hizo")
    approach = review_field(report, "cómo se ha hecho", "qué se ha hecho a nivel técnico", "cómo se hizo",
                            "decisiones de implementación")
    if not outcome and not approach:
        return None
    return {"kind": "delivery", "outcome": outcome, "approach": approach,
            "try": review_field(report, "cómo probarlo")}


def review_summary(sections, *parts):
    """Join role summaries into one review: known sections in the given order, the rest after them."""
    found, extra = {}, []
    for part in parts:
        pieces = re.split(r"(?m)^#{2,3}[ \t]+", (part or "").strip())
        if pieces[0].strip():
            extra.append(pieces[0].strip())
        for piece in pieces[1:]:
            title, _, body = piece.partition("\n")
            title, body = title.strip(), body.strip()
            key = next((name for name in sections if name.casefold() == title.casefold()), None)
            if key:
                found.setdefault(key, []).append(body)
            elif body:
                extra.append(f"### {title}\n\n{body}")
    known = [f"### {name}\n\n" + "\n\n".join(found[name]) for name in sections if name in found]
    return "\n\n".join(known + extra)


def clean_subject(value, pattern=None):
    """The subject without surrounding quotes or backticks, or empty when it is not a valid one."""
    value = (value or "").strip().strip("`'\"").strip()
    valid = re.fullmatch(pattern, value) if pattern else value and "\n" not in value
    return value if valid else ""


def fill(template, **values):
    """Replace {name} placeholders with the given values and leave any other text as it is."""
    return re.sub(r"\{(\w+)\}", lambda match: str(values[match[1]]) if match[1] in values else match[0], template)


class Manifest:
    """A workflow skill's board manifest (assets/workflow.json, contract 9): what the board draws, checks before each
    gate and runs to close, the roles it defines as native subagents and the orchestrator that sequences them."""

    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        path = self.folder / MANIFEST
        require(path.is_file(), f"{self.folder} publishes no board manifest: missing {MANIFEST}")
        data = json.loads(path.read_text(encoding="utf-8"))
        require(data.get("contract") in CONTRACTS,
                f'{path} uses contract {data.get("contract")} and this board supports {", ".join(map(str, CONTRACTS))}: '
                "update both plugins")
        self.contract = data["contract"]
        if self.contract < 10:
            data = legacy_edges(data)
        self.handoffs = data.get("handoffs", {})
        self.nodes, self.roles, self.checks = data.get("nodes"), data.get("roles"), data.get("checks", {})
        self.review, self.repair, self.artifacts = data.get("review", []), data.get("repair"), data.get("artifacts", [])
        self.ui, self.items, self.cli, self.git = data.get("ui", {}), data.get("items"), data.get("cli"), data.get("git")
        self.close, self.rules = data.get("close"), data.get("rules", "")
        self.protected, self.edits = data.get("protected", []), data.get("edits", {})
        self.orchestrator = data.get("orchestrator") or {}
        self.budgets = {**DEFAULT_BUDGETS, **(data.get("budgets") or {})}
        self.gate_actions = data.get("gates") or {}
        # Model profiles: a model and an effort per executor, chosen by each role and by the orchestrator.
        self.models = data.get("models") or {}
        self.profiles = self.models.get("profiles", {})
        self.edges = data.get("edges")
        self.check_edges(path)
        # The repair loop: its edges go back from each validator that can ask for changes to the repaired node.
        loops = [edge for edge in self.edges if edge.get("kind") == "repair"]
        self.repair_from = set()
        if self.repair is not None:
            targets = {edge["to"] for edge in loops}
            to = self.repair.get("to") or (next(iter(targets)) if len(targets) == 1 else None)
            self.repair = {**self.repair, "to": to, "node": self.repair.get("node") or to}
            self.repair_from = {edge["from"] for edge in loops if edge["to"] in (to, self.repair["node"])}
        self.check_manifest(path)
        self.order = tuple(node["id"] for node in self.nodes)
        # Nodes stacked in one lane share the position of the lane's first node.
        self.rank = {}
        for index, node in enumerate(self.nodes):
            previous = self.nodes[index - 1] if index else {}
            same = node.get("lane") and previous.get("lane") == node.get("lane")
            self.rank[node["id"]] = self.rank[previous["id"]] if same else index
        self.work = tuple(node["id"] for node in self.nodes if node["kind"] == "work")
        self.gates = {stage: node for node in self.nodes if node["kind"] == "gate" for stage in node["stages"]}
        self.gate_nodes = [node["id"] for node in self.nodes if node["kind"] == "gate"]
        self.rest = {stage: node["id"] for node in self.nodes for stage in node.get("stages", [])}
        self.status_node = {status: node["id"] for node in self.nodes for status in node.get("statuses", [])}
        self.edits_node = self.edits.get("node")
        self.fields = self.items["fields"]
        self.subject = self.git.get("subject") or {}
        self.reportable = self.work + ((self.repair["node"],) if self.repair and self.repair["node"] not in self.work else ())
        # Where an item shows while it is repaired: the repair's own node when the manifest draws it, else its target.
        self.repair_shown = (self.repair["node"] if self.repair["node"] in self.order else self.repair["to"]) if self.repair else None
        autonomy = data.get("autonomy", {"default": "manual", "modes": {"manual": {"label": "Manual"}}})
        self.policy_version = autonomy.get("version", 0)
        self.default_mode, self.modes = autonomy["default"], autonomy["modes"]
        require(self.default_mode in self.modes, "Invalid default autonomy mode")
        for mode in self.modes.values():
            require(isinstance(mode.get("label"), str) and set(mode.get("skip_nodes", ())) <= set(self.order),
                    "Invalid autonomy mode label or nodes")
            require(set(mode.get("auto_gates", ())) <= set(self.gates), "Invalid automatic approval stage")
        # Subagent names, as the executors report them, and their labels and nodes.
        self.matchers = [(key, role["label"], role.get("node")) for key, role in self.roles.items()]

    def check_edges(self, path):
        ids = {node["id"] for node in self.nodes} if isinstance(self.nodes, list) else set()
        require(isinstance(self.edges, list) and all(
            isinstance(edge, dict) and edge.get("from") in ids and edge.get("to") in ids and edge["from"] != edge["to"]
            and edge.get("kind", "next") in EDGE_KINDS for edge in self.edges),
                f"{path}: edges is a list of from and to node ids with a kind in {sorted(EDGE_KINDS)}")
        pairs = [(edge["from"], edge["to"]) for edge in self.edges]
        require(len(set(pairs)) == len(pairs), f"{path}: each edge appears once")

    def visible_edges(self, visible):
        """The edges the page draws while some nodes are hidden: a hidden node's incoming edges join its outgoing
        ones, taking the weaker kind (a repair stays a repair, optional beats next)."""
        weight = {"next": 0, "optional": 1, "repair": 2}
        edges = [{"kind": "next", **edge} for edge in self.edges]
        for hidden in [node for node in self.order if node not in visible]:
            into = [edge for edge in edges if edge["to"] == hidden]
            out = [edge for edge in edges if edge["from"] == hidden]
            edges = [edge for edge in edges if hidden not in (edge["from"], edge["to"])]
            for a in into:
                for b in out:
                    if a["from"] != b["to"] and not any(e["from"] == a["from"] and e["to"] == b["to"] for e in edges):
                        edges.append({"from": a["from"], "to": b["to"],
                                      "kind": max(a["kind"], b["kind"], key=weight.get)})
        return edges

    def check_manifest(self, path):
        def need(condition, message):
            require(condition, f"{path}: {message}")
        need(isinstance(self.nodes, list) and self.nodes, "nodes must be a non-empty list")
        for node in self.nodes:
            need(isinstance(node, dict) and all(isinstance(node.get(key), str) for key in ("id", "label", "icon"))
                 and node.get("kind") in NODE_KINDS, f"each node needs id, label, icon and a kind in {sorted(NODE_KINDS)}")
            need(node["kind"] != "gate" or (node.get("stages") and isinstance(node.get("approve"), str)),
                 f'gate {node["id"]} needs its stages and the approve button label')
        ids = [node["id"] for node in self.nodes]
        need(len(set(ids)) == len(ids), "node ids must be unique")
        kinds = {node["id"]: node["kind"] for node in self.nodes}
        main = [node["id"] for node in self.nodes if "branch" not in node]
        for node in self.nodes:
            branch = node.get("branch")
            need(branch is None or (isinstance(branch, dict) and branch.get("after") in main),
                 f'branch {node["id"]} needs after, the node of the main lane it is drawn above')
        linked = {edge[key] for edge in self.edges for key in ("from", "to")}
        need(len(ids) == 1 or set(ids) <= linked, "every node needs an edge: "
             + ", ".join(sorted(set(ids) - linked)))
        stages = [stage for node in self.nodes for stage in node.get("stages", [])]
        gates = [stage for node in self.nodes if node["kind"] == "gate" for stage in node["stages"]]
        need(len(set(stages)) == len(stages) and set(stages) == set(BOARD_STAGES) | set(gates),
             f"every stage ({', '.join(BOARD_STAGES)} and each gate's) must rest on exactly one node")
        need(not self.repair or (self.repair_from and self.repair.get("to") in ids
                                 and isinstance(self.repair.get("reason"), str)
                                 and (self.repair["node"] not in ids or kinds[self.repair["node"]] == "work")),
             "repair needs its reason, repair edges to one node (or its to) and, if it names one, a work node")
        reportable = {node["id"] for node in self.nodes if node["kind"] == "work"} | (
            {self.repair["node"]} if self.repair else set())
        need(isinstance(self.profiles, dict) and all(
            isinstance(profile, dict) and all(
                isinstance(choice, dict) and isinstance(choice.get("model"), str) and choice["model"]
                and choice.get("effort", "medium") in EFFORTS for choice in profile.values())
            for profile in self.profiles.values()), f"model profiles need a model and an effort in {', '.join(EFFORTS)} per executor")
        need(self.models.get("default") in (None, *self.profiles), "models.default must name a profile")
        need(isinstance(self.roles, dict) and self.roles, "roles must be a non-empty object")
        for name, role in self.roles.items():
            need(ROLE_NAME.fullmatch(name), f"role {name}: a role's key is its subagent name, lowercase letters and -")
            need(isinstance(role, dict) and all(isinstance(role.get(key), str) for key in ("skill", "label", "report")),
                 f"role {name} needs skill, label and report")
            need(role.get("node") in reportable, f"role {name} must show on a work node")
            need(role.get("then") is None or role["then"] in reportable and ids.index(role["then"]) > ids.index(role["node"]),
                 f"role {name}: then must be a work node after its node")
            need(role.get("profile") in (None, *self.profiles), f"role {name} names an unknown model profile")
            need(isinstance(role.get("max_read_lines", 0), int) and role.get("max_read_lines", 0) >= 0,
                 f"role {name}: max_read_lines must be a whole number of lines")
            need(isinstance(role.get("deny_read", []), list) and all(isinstance(item, str) and item
                                                                     for item in role.get("deny_read", [])),
                 f"role {name}: deny_read must be a list of file patterns")
            need(role.get("avatar", "robot") in AVATARS, f"role {name} has an unknown avatar; use one of {', '.join(AVATARS)}")
            need("repair_avatar" not in role or role["repair_avatar"] in AVATARS,
                 f"role {name} has an unknown repair_avatar; use one of {', '.join(AVATARS)}")
        need(self.models.get("operator") in (None, *self.profiles), "models.operator must name a profile")
        variants = self.models.get("variants", {})
        need(isinstance(variants, dict), "models.variants must be an object")
        expanded = dict(self.roles)
        for name, variant in variants.items():
            need(ROLE_NAME.fullmatch(name) and name not in self.roles and isinstance(variant, dict)
                 and isinstance(variant.get("role"), str) and variant["role"] in self.roles
                 and isinstance(variant.get("profile"), str) and variant["profile"] in self.profiles
                 and isinstance(variant.get("label"), str) and variant["label"].strip()
                 and all(spec["label"] != variant["label"] for spec in expanded.values()),
                 f"invalid model variant {name}: needs a unique name and label, base role and profile")
            expanded[name] = {**self.roles[variant["role"]], "label": variant["label"],
                              "profile": variant["profile"], "base_role": variant["role"]}
        self.roles = expanded
        guide = self.orchestrator.get("guide")
        need(isinstance(guide, str) and (self.folder / guide).is_file()
             and self.orchestrator.get("profile") in (None, *self.profiles)
             and self.orchestrator.get("avatar", ORCHESTRATOR_AVATAR) in AVATARS,
             "orchestrator needs its guide, an existing file of the skill, a known profile and avatar")
        need(all(type(value) is int and value > 0 for value in self.budgets.values())
             and set(self.budgets) == set(DEFAULT_BUDGETS),
             f"budgets are positive whole numbers: {', '.join(DEFAULT_BUDGETS)}")
        need(isinstance(self.items, dict) and isinstance(self.items.get("index"), str)
             and isinstance(self.items.get("folder"), str) and self.items.get("ready") and self.items.get("done")
             and {"id", "title", "status", "depends_on"} <= set(self.items.get("fields", {})),
             "items needs index, folder, ready and done statuses and the id, title, status and depends_on fields")
        need(isinstance(self.cli, dict) and isinstance(self.cli.get("script"), str)
             and (self.folder / self.cli["script"]).is_file() and isinstance(self.cli.get("commands"), dict),
             "cli needs an existing script and its commands")
        commands = set(self.cli["commands"])
        need({"brief", "stage-plan"} <= commands, "cli needs the brief and stage-plan commands")
        need(not self.handoffs or {self.handoffs.get(key) for key in ("role", "admission", "evidence")} <= commands,
             "handoffs names unknown cli commands")
        need(isinstance(self.gate_actions, dict) and set(self.gate_actions) <= set(gates)
             and all(isinstance(spec, dict) for spec in self.gate_actions.values()),
             "gates are per gate stage")
        need(isinstance(self.git, dict) and isinstance(self.git.get("branch"), str) and "{id}" in self.git["branch"],
             "git needs a branch pattern with {id}")
        need(isinstance(self.close, dict) and isinstance(self.close.get("record"), dict)
             and isinstance(self.close["record"].get("file"), str)
             and isinstance(self.close["record"].get("line"), str) and isinstance(self.close.get("status"), str),
             "close needs the record file and line and the final status")
        review_only = self.close.get("review_only", [])
        need(isinstance(review_only, list) and all(isinstance(name, str) and ID.fullmatch(name)
             for name in review_only) and (not review_only or self.close.get("removes") == "{folder}"),
             "close.review_only requires direct subfolder names and removal of {folder}")
        need(not self.edits or self.edits.get("node") in reportable, "edits.node must be a work node")
        need(isinstance(self.checks, dict) and set(self.checks) <= set(gates)
             and all(item.get("type") in CHECKS for items in self.checks.values() for item in items),
             f"checks are per gate stage and of type {sorted(CHECKS)}")
        runs = [item["run"] for items in self.checks.values() for item in items if item.get("type") == "command"]
        runs += [item["run"] for spec in self.gate_actions.values() for item in spec.get("approve", [])]
        runs += self.close.get("run", []) + self.close.get("finish", [])
        runs += [self.close["verify"]["run"]] if "verify" in self.close else []
        need(set(runs) <= commands, f"unknown cli commands: {', '.join(sorted(set(runs) - commands))}")
        need(isinstance(self.artifacts, list) and all(
            isinstance(item, dict) and ID.fullmatch(str(item.get("id", ""))) and isinstance(item.get("label"), str)
            and isinstance(item.get("stages"), list) and ("files" in item or "folder" in item) for item in self.artifacts),
             "artifacts is a list of id, label, stages and files or a folder")
        require_spec = self.items.get("require", {})
        need(isinstance(require_spec, dict) and all(isinstance(field, str) for field in require_spec.get("fields", []))
             and ("fields" not in require_spec or isinstance(require_spec.get("message"), str)),
             "items.require needs the fields an item must have and the message shown when they are missing")

    def model(self, profile, executor):
        """The model and effort a profile gives an executor, or None to leave the executor's own default."""
        return self.profiles.get(profile or self.models.get("default"), {}).get(executor)

    def override_models(self, path):
        """Replace profiles, or one executor's choice in them, from a JSON file with the manifest's models shape."""
        data = read_json(path)
        require(isinstance(data, dict) and isinstance(data.get("profiles", {}), dict),
                f"{path}: needs profiles, as in the manifest's models")
        for name, profile in data.get("profiles", {}).items():
            require(isinstance(profile, dict), f"{path}: profile {name} must be an object")
            for executor, choice in profile.items():
                require(isinstance(choice, dict) and choice.get("effort", "medium") in EFFORTS
                        and isinstance(choice.get("model", ""), str),
                        f"{path}: {name}.{executor} needs a model and an effort in {', '.join(EFFORTS)}")
                self.profiles.setdefault(name, {})[executor] = {**self.profiles.get(name, {}).get(executor, {}), **choice}
        if data.get("default"):
            require(data["default"] in self.profiles, f"{path}: default names an unknown profile")
            self.models["default"] = data["default"]
        self.models["profiles"] = self.profiles

    def label_of(self, node):
        return next((item["label"] for item in self.nodes if item["id"] == node), node)

    def node_avatar(self, node):
        """The character of the role shown on a node, for a paused item the board no longer remembers."""
        role = next((role for role in self.roles.values() if node in (role.get("node"), role.get("then"))), None)
        return role.get("avatar", "robot") if role else self.orchestrator.get("avatar", ORCHESTRATOR_AVATAR)

    def step_role(self, item):
        """The character of whoever did a step: the launched role on a launch, the subagent on its own steps, the
        orchestrator otherwise (its subagents run in the foreground, so its own step means they ended)."""
        name = item.get("launch")
        if name not in self.roles:
            name = next((key for key, role in self.roles.items() if role["label"] == item.get("who")), None)
        return self.roles.get(name, self.orchestrator)

    def launch_node(self, name, current, placed=False):
        """Where a launch of a role places the item: where the orchestrator placed it, when it placed it on one of the
        role's nodes (placed); else the role's node, or its then node when the item already stands between the two
        (the planner launched again, for the plan, after its delta and the prototype)."""
        role = self.roles.get(name) or {}
        node, then = role.get("node"), role.get("then")
        if placed and current in (node, then):
            return current
        if then and current in self.rank and self.rank[node] <= self.rank[current] < self.rank[then]:
            return then
        return node

    def values(self, ident, **extra):
        """The placeholders every template of the manifest can use for one item."""
        return {"id": ident, "folder": fill(self.items["folder"], id=ident), "index": self.items["index"], **extra}

    def command(self, name, values):
        return [fill(part, **values) for part in self.cli["commands"][name]]

    def label(self, role):
        return self.roles[role]["label"] if role in self.roles else self.orchestrator.get("label", "Orquestador")

    def known(self, node):
        """A node the item's history names, or where it shows now when the manifest no longer has it: a node removed
        from the flow, such as the old repair node, maps to where repairs show, otherwise to the first node."""
        if node in self.rank:
            return node
        return self.repair_shown if self.repair else self.order[0]

    def walk(self, start, events):
        """Replay a turn's events into the nodes the item went through: (node, entries, repairs).

        Subagent launches and the board's own steps place the item; statuses and edits only move it forward. A return
        from a validator's node to the repair's target is a repair round."""
        node, steps, repairs = self.known(start), [], 0
        repair = self.repair or {}
        for event in events:
            target = self.status_node.get(event["status"]) if "status" in event else event.get("node")
            if target not in self.rank or target == node:
                continue
            if repair and node == self.repair_shown and target == repair["to"]:
                continue
            text = event.get("text", "")
            if repair and target in (repair["to"], repair["node"]) and node in self.repair_from:
                repairs += 1
                node = self.repair_shown
                steps.append({"at": event["at"], "event": "repair", "node": node, "kind": "back", "repair": repairs,
                              "reason": fill(repair["reason"], count=repairs) + (f" · {text}" if text else "")})
                continue
            if not event.get("step") and (self.rank[target] < self.rank[node] or any(
                    self.rank[node] < self.rank[gate] <= self.rank[target] for gate in self.gate_nodes)):
                # A guess (a status, an edit, a role's report) only moves forward, and never past a gate.
                continue
            steps.append({"at": event["at"], "event": "progress", "node": target,
                          "kind": self.entry_kind(node, target), "reason": text})
            node = target
        return node, steps, repairs

    def entry_kind(self, previous, node):
        return "back" if previous and previous in self.rank and self.rank[node] < self.rank[previous] else "forward"

    def opening(self, gate=None, after=False):
        """The first main-lane work node of a gate's segment (after the gate before it), or, with after, the first one
        after the gate itself; without a gate, the flow's first work node."""
        main = [node["id"] for node in self.nodes if "branch" not in node]
        gates = [node["id"] for node in self.nodes if node["kind"] == "gate" and "branch" not in node]
        if gate is None:
            start = -1
        elif after:
            start = main.index(self.rest[gate])
        else:
            earlier = [node for node in gates if main.index(node) < main.index(self.rest[gate])]
            start = main.index(earlier[-1]) if earlier else -1
        return next((node for node in main[start + 1:] if node in self.work), self.rest.get(gate or "new"))


def legacy_edges(data):
    """A contract 9 manifest with the edges contract 10 states: consecutive main-lane columns (stacked lanes join and
    split), each branch's from and to, and the repair's from and to."""
    data, nodes = dict(data), [dict(node) for node in data.get("nodes") or []]
    columns = []
    for node in (node for node in nodes if "branch" not in node):
        if node.get("lane") and columns and columns[-1][0].get("lane") == node["lane"]:
            columns[-1].append(node)
        else:
            columns.append([node])
    edges = [{"from": a["id"], "to": b["id"], "kind": "next"}
             for left, right in zip(columns, columns[1:]) for a in left for b in right]
    for node in nodes:
        branch = node.get("branch")
        if isinstance(branch, dict):
            kind = "repair" if branch.get("tone") == "repair" else "optional"
            edges += [{"from": ref, "to": node["id"], "kind": kind} for ref in branch.get("from", [])]
            edges += [{"from": node["id"], "to": ref, "kind": kind} for ref in branch.get("to", [])]
            node["branch"] = {key: value for key, value in branch.items() if key not in ("from", "to")}
    repair = data.get("repair")
    if isinstance(repair, dict):
        source = repair.get("from")
        if repair.get("node") not in {node["id"] for node in nodes if "branch" in node}:
            edges += [{"from": ref, "to": repair.get("to"), "kind": "repair"}
                      for ref in (source if isinstance(source, list) else [source] if source else [])]
        else:
            edges = [edge if edge["to"] != repair["node"] else {**edge, "kind": "repair"} for edge in edges]
    seen, unique = set(), []
    for edge in edges:
        if (edge["from"], edge["to"]) not in seen and edge["from"] != edge["to"]:
            seen.add((edge["from"], edge["to"]))
            unique.append(edge)
    return {**data, "nodes": nodes, "edges": unique}


def interpreter():
    return f'& "{sys.executable}"' if os.name == "nt" else json.dumps(sys.executable)


def role_instructions(manifest, name, state):
    """A role's system instructions as a native subagent of the orchestrator."""
    spec = manifest.roles[name]
    skill = (manifest.folder.parent / spec["skill"] / "SKILL.md").as_posix()
    rules = " ".join(filter(None, [BOARD_RULES, manifest.rules, f'Do not edit {", ".join(manifest.protected)}: only '
                                                                 "closing changes it." if manifest.protected else ""]))
    suffix = fill(spec.get("task_suffix", ""), baseline=state.get("initial_head"))
    if "base_role" in spec:
        suffix += f" Your workflow CLI and handoff role is {spec['base_role']}, never {name}."
    report = fill(spec["report"], subject_rule=manifest.subject.get("rule", SUBJECT_RULE))
    return (f'You are the {spec["label"]} ({name}) of the feature board\'s flow. Read {skill} and act as that role for '
            f'the item the orchestrator gives you, in the worktree {state["path"]} on branch {state["branch"]}. '
            f"For the workflow CLI use this Python command: {interpreter()}. {rules} {suffix}\n\n"
            f"End with your report to the orchestrator: a JSON object with the string fields outcome, summary, subject, "
            f"details and options. {STRING_RULE} {report}")


# Offline fallback from Codex model/list and Claude Code initialize (2026-12-16).
# Picker order is not a cost ranking. Only workflow profiles define savings tiers.
CODEX_EFFORTS = EFFORTS + ("ultra", "persistent")
CODEX_MODELS = {
    **{name: CODEX_EFFORTS[:-1] for name in ("gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-terra",
                                            "gpt-6.1-sol", "gpt-6-astra", "gpt-6-sol")},
    "gpt-6-luna": EFFORTS, "gpt-5.6-luna": EFFORTS,
}
CLAUDE_MODELS = {
    "default": "Predeterminado de la cuenta", "opus": "Opus 5.5", "sonnet": "Sonnet 5.5",
    "fable": "Fable 5.2", "haiku": "Haiku 5.5", "claude-fable-5-1": "Fable 5.1",
    "claude-haiku-4-5-20251001": "Haiku 4.5", "claude-sonnet-5": "Sonnet 5", "claude-opus-5": "Opus 5",
    "claude-fable-5": "Fable 5", "claude-opus-4-8": "Opus 4.8", "claude-opus-4-7": "Opus 4.7",
    "claude-opus-4-6": "Opus 4.6", "claude-sonnet-4-6": "Sonnet 4.6",
}


@lru_cache(maxsize=8)
def cached_codex_models(path, inode, modified, size):
    data = read_json(path)
    entries = data.get("models") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return CODEX_MODELS
    models = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("visibility") != "list" or entry.get("supported_in_api") is False:
            continue
        name = entry.get("slug")
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/+-]*", name):
            continue
        levels = entry.get("supported_reasoning_levels")
        if isinstance(levels, list):
            supported = [level.get("effort") for level in levels if isinstance(level, dict)]
            models[name] = tuple(value for value in CODEX_EFFORTS if value in supported)
        else:
            models[name] = CODEX_MODELS.get(name, EFFORTS)
    return models


def codex_models(home):
    path = home / "models_cache.json"
    try:
        info = path.stat()
    except OSError:
        return CODEX_MODELS
    return cached_codex_models(path, info.st_ino, info.st_mtime_ns, info.st_size)


class ModelPolicy:
    """Resolve both dimensions independently, including variants and resumed turns."""

    def __init__(self, flow, executor, saved, initial=None, catalog=None):
        self.flow, self.executor = flow, executor
        profiles = {name: choices[executor] for name, choices in flow.profiles.items()
                    if choices.get(executor, {}).get("model")}
        # Never rank model names lexically. Project Workflow's three tiers define the order.
        self.tiers = list(dict.fromkeys(profiles[name]["model"] for name in ("light", "standard", "strong")
                                        if name in profiles))
        self.models = list(dict.fromkeys(self.tiers + [choice["model"] for choice in profiles.values()]))
        if initial and initial["model"] not in self.models:
            self.models.append(initial["model"])
        self.choice = None
        self.boost = saved.get("boost") is True
        if not self.models:
            return
        default = self.tiers[-1] if self.tiers else self.models[0]
        effort = max((item.get("effort", "medium") for item in profiles.values()), key=EFFORTS.index, default="medium")
        self.choice = {"model": default, "effort": effort}
        self.labels = CLAUDE_MODELS if executor == "claude" else {}
        self.levels = {}
        if executor == "codex":
            self.levels = CODEX_MODELS if catalog is None else catalog
        elif executor == "claude":
            self.levels = {"claude-haiku-4-5-20251001": (),
                           **{name: ("low", "medium", "high", "max")
                              for name in ("claude-opus-4-6", "claude-sonnet-4-6")}}
        self.models = list(dict.fromkeys([*self.labels, *self.levels, *self.models]))
        if saved.get("model") in self.models and saved.get("effort") in CODEX_EFFORTS:
            self.choice = {key: saved[key] for key in self.choice}
        self.choice["effort"] = self.fit(self.choice["model"], self.choice["effort"])

    def efforts(self, model):
        return self.levels.get(model, EFFORTS)

    def fit(self, model, effort):
        levels = self.efforts(model)
        allowed = CODEX_EFFORTS[:CODEX_EFFORTS.index(effort) + 1]
        return next((value for value in reversed(levels) if value in allowed), levels[0] if levels else effort)

    def view(self):
        if self.choice:
            return {**self.choice, "boost": self.boost, "models": self.models,
                    "model_labels": self.labels, "efforts": self.efforts(self.choice["model"])}

    def resolve(self, profile, *, orchestrator=False):
        role = self.flow.model(profile, self.executor)
        if not self.choice:
            return role
        model, effort = self.choice["model"], self.choice["effort"]
        if not orchestrator and not self.boost and role:
            # Unknown ranks keep the selected model, never infer cost from a name.
            if model in self.tiers and role["model"] in self.tiers[:self.tiers.index(model)]:
                model = role["model"]
            effort = min(effort, role.get("effort", effort), key=CODEX_EFFORTS.index)
        if not self.efforts(model):
            return {"model": model}
        return {"model": model, "effort": self.fit(model, effort)}


def agent_definitions(executor, manifest, state, folder, policy=None):
    """Each role of the manifest as a native subagent of the orchestrator's executor: (args, opencode agents).

    Claude takes them as --agents; Codex as agents.<name> config entries, each with a role config file written in
    folder; OpenCode as subagents in its configuration content, which execute merges into the session's."""
    args, defined = [], {}
    for name, spec in manifest.roles.items():
        model = policy.resolve(spec.get("profile")) if policy else manifest.model(spec.get("profile"), executor)
        instructions = role_instructions(manifest, name, state)
        description = f'{spec["label"]}: run it for the {name} step of the guide, one at a time, in the foreground.'
        if executor == "claude":
            defined[name] = {"description": description, "prompt": instructions, "background": False,
                              **({"model": model["model"]} if model else {}),
                              **({"effort": model["effort"]} if model and model.get("effort") else {})}
        elif executor == "codex":
            config = Path(folder) / f"{name}.toml"
            lines = [f"developer_instructions = {json.dumps(instructions)}"]
            if model:
                lines.append(f'model = {json.dumps(model["model"])}')
                lines += [f'model_reasoning_effort = {json.dumps(model["effort"])}'] if model.get("effort") else []
            config.write_text("\n".join(lines) + "\n", encoding="utf-8")
            args += ["-c", f"agents.{name}={{description={json.dumps(description)}, "
                           f"config_file={json.dumps(str(config))}}}"]
        else:
            defined[name] = {"mode": "subagent", "description": description, "system": instructions,
                              **({"model": opencode_model(model)} if model else {})}
    if executor == "claude":
        return ["--agents", json.dumps(defined)], None
    if executor == "codex":
        return ["--enable", "multi_agent_v2", *args], None
    return [], defined


def opencode_model(model):
    """OpenCode's model reference for a profile choice: provider/model, with #effort as its variant."""
    return model["model"] + (f'#{model["effort"]}' if model.get("effort") else "")


def guard_config(manifest, state, roles=True, setup=()):
    """The board guard's settings for an orchestrator session: ownership rules for every agent, read limits per role."""
    return {"max_lines": 0, "deny_read": [], "protect_backend": True, "block_git": True,
            "protected": list(manifest.protected), "system": list(SYSTEM_COMMANDS), "setup": list(setup),
            "roles": {name: {"max_lines": spec.get("max_read_lines", 0), "deny_read": list(spec.get("deny_read", ()))}
                      for name, spec in manifest.roles.items()} if roles else {}}


def permit_file(folder, command_line):
    """The file through which the user allows one system command once; the guard reads it (read_guard.py)."""
    return Path(folder) / hashlib.sha256(" ".join(str(command_line).split()).encode()).hexdigest()[:32]


# Agent activity: the executors' event streams, normalized into short Spanish steps.

CHILD = re.compile(r"(ses_[A-Za-z0-9]{12,})")


def role_of(text, matchers):
    """The (label, node, name) of the role a subagent launch names: its exact subagent name first, then words."""
    lowered = str(text or "").lower()
    for key, who, node in matchers:
        if lowered.split(" ", 1)[0] == key:
            return who, node, key
    for key, who, node in matchers:
        if re.search(rf"\b{re.escape(key)}\b", lowered):
            return who, node, key
    return "Subagente", None, None


def short_path(value):
    return Path(str(value)).name if value else ""


def describe_tool(name, data):
    name = (name or "").lower()
    data = data if isinstance(data, dict) else {}
    target = data.get("file_path") or data.get("filePath") or data.get("path") or ""
    if name in {"shell", "bash", "command_execution"}:
        command_line = str(data.get("command") or "").strip()
        command_line = re.sub(r"^cd \S+ && ", "", command_line)
        return "Ejecuta " + command_line
    if name in {"read", "view", "notebookread"}:
        return "Lee " + short_path(target)
    if name in {"edit", "write", "patch", "multiedit", "apply_patch", "notebookedit", "file_change"}:
        return "Edita " + (short_path(target) or "ficheros")
    if name in {"grep", "glob", "search", "list", "ls"}:
        return "Busca " + str(data.get("pattern") or target)
    if name in {"subagent", "task", "agent"}:
        return "Lanza: " + str(data.get("description", ""))
    if name in {"todowrite", "todo_list"}:
        return "Actualiza su lista de tareas"
    if name in {"webfetch", "web_search"}:
        return "Consulta " + str(data.get("url") or data.get("query") or "")
    return "Usa " + (name or "una herramienta")


def said(text):
    lines = [line.strip() for line in str(text).splitlines() if line.strip() and not line.strip().startswith(("```", "{", "}", '"'))]
    return "Escribe: " + "\n".join(lines) if lines else ""


def step(at, who, what, node=None, child=None, launch=None):
    item = {"at": at, "who": who, "what": what.strip(), "node": node, "child": child}
    return {**item, "launch": launch} if launch else item


def launch_step(at, who, role, data, child=None):
    """The orchestrator's step that launches a role's subagent: it places the item on the role's node."""
    label, node, name = role
    return step(at, who, f"Lanza al {label.lower()}: {data.get('description', '')}".rstrip(": "), node, child,
                name or "subagent")


def tool_step(at, who, name, data, *, call_id=None, state=None):
    item = step(at, who, describe_tool(name, data))
    if item["what"].startswith("Ejecuta "):
        if call_id:
            item["call_id"] = call_id
        metadata = state.get("metadata") if state else None
        if isinstance(metadata, dict) and state.get("status") == "completed" and metadata.get("exit") == 0:
            item["succeeded_at"] = time.time()
    return item


def confirm_command(executor, event, latest):
    """Only acknowledge the current command. Late results must not replace newer activity."""
    if not latest or not latest.get("call_id"):
        return
    if executor == "codex" and event.get("type") == "item.completed":
        item = event.get("item") or {}
        if (item.get("type") or item.get("item_type")) == "command_execution" and item.get("id") == latest["call_id"] \
                and item.get("exit_code") == 0 and item.get("status") == "completed":
            latest["succeeded_at"] = time.time()
    elif executor == "claude" and event.get("type") == "user":
        message = event.get("message") or {}
        content = message.get("content") if isinstance(message, dict) else None
        for result in content if isinstance(content, list) else []:
            if isinstance(result, dict) and result.get("type") == "tool_result" and result.get("is_error") is False \
                    and result.get("tool_use_id") == latest["call_id"]:
                latest["succeeded_at"] = time.time()


def parse_agent_line(executor, event, now, roles, matchers=()):
    """Translate one line of an executor's event stream into board steps.

    The orchestrator launches each role as a native subagent named after it: a launch places the item on the role's
    node, and the subagent's own steps are attributed to it (Claude: parent_tool_use_id; OpenCode: its child
    session, read with `opencode session export`; Codex: tool activity from the guard)."""
    steps = []
    who_main = "Orquestador"
    if executor == "opencode":
        part = event.get("part") if isinstance(event.get("part"), dict) else {}
        at = event.get("timestamp", now * 1000) / 1000
        if event.get("type") == "tool_use":
            state = part.get("state") or {}
            data = state.get("input") or {}
            if part.get("tool") in {"subagent", "task"}:
                role = role_of(f'{data.get("subagent_type") or data.get("agent") or "-"} {data.get("description", "")} '
                               f'{data.get("prompt", "")[:400]}', matchers)
                output = json.dumps(state.get("output") or state.get("content") or state.get("metadata") or "")
                child = CHILD.search(output)
                steps.append(launch_step(at, who_main, role, data, {"id": child[1], "who": role[0]} if child else None))
            else:
                steps.append(tool_step(at, who_main, part.get("tool"), data, state=state))
        elif event.get("type") == "text" and part.get("text", "").strip():
            steps.append(step(at, who_main, said(part["text"])))
    elif executor == "claude":
        message = event.get("message") if isinstance(event.get("message"), dict) else {}
        parent = event.get("parent_tool_use_id")
        who = roles.get(parent, ("Subagente", None))[0] if parent else who_main
        if event.get("type") == "assistant":
            for item in message.get("content") or []:
                if item.get("type") == "tool_use":
                    data = item.get("input") or {}
                    if item.get("name") in {"Task", "Agent"}:
                        role = role_of(f'{data.get("subagent_type") or "-"} {data.get("description", "")} '
                                       f'{data.get("prompt", "")[:400]}', matchers)
                        roles[item.get("id")] = role
                        steps.append(launch_step(now, who, role, data))
                    else:
                        steps.append(tool_step(now, who, item.get("name"), data, call_id=item.get("id")))
                elif item.get("type") == "text" and item.get("text", "").strip():
                    steps.append(step(now, who, said(item["text"])))
    elif executor == "codex" and event.get("type") in {"item.started", "item.completed"}:
        item = event.get("item") or {}
        kind = item.get("type") or item.get("item_type")
        if kind == "command_execution" and event["type"] == "item.started":
            steps.append(tool_step(now, who_main, "shell", item, call_id=item.get("id")))
        elif kind == "file_change":
            paths = [change.get("path") for change in item.get("changes") or []]
            steps.append(step(now, who_main, "Edita " + ", ".join(short_path(path) for path in paths)))
        elif kind == "agent_message" and item.get("text", "").strip():
            steps.append(step(now, who_main, said(item["text"])))
        elif kind == "collab_tool_call" and event["type"] == "item.started" and \
                str(item.get("tool", "")).startswith("spawn"):
            data = {**item, "description": item.get("description") or item.get("agent_type") or ""}
            role = role_of(f'{item.get("agent_type") or item.get("agent") or "-"} {item.get("prompt", "")[:400]}',
                           matchers)
            steps.append(launch_step(now, who_main, role, data))
        elif kind == "mcp_tool_call":
            steps.append(step(now, who_main, "Usa " + str(item.get("tool", "una herramienta"))))
    return [item for item in steps if item["what"]]


def guard_launches(entries, roles, matchers, seen, include_steps=False):
    """Launch steps read from the board guard's log, for an executor whose stream does not report its subagents
    (Codex): a tool call by a role's subagent after one by another agent is that role's launch. seen keeps the last
    agent between reads."""
    steps = []
    for entry in entries:
        agent = entry.get("agent") if entry.get("agent") in roles else None
        if agent and agent != seen.get("agent"):
            steps.append(launch_step(entry.get("at") or time.time(), "Orquestador", role_of(agent, matchers),
                                     {"description": roles[agent].get("label", agent)}))
        if agent and include_steps:
            what = entry.get("activity") or ("Ejecuta un comando" if entry.get("tool") == "Bash"
                                             else describe_tool(entry.get("tool"), {}))
            if entry.get("blocked"):
                what = "Bloqueado · " + what
            steps.append(step(entry.get("at") or time.time(), roles[agent]["label"], what))
        seen["agent"] = agent
    return steps


def child_steps(export, who, since):
    """Steps of an OpenCode subagent session exported after the given time."""
    steps = []
    for message in export.get("messages", []):
        at = (message.get("time") or {}).get("created", 0) / 1000
        if at <= since:
            continue
        for item in message.get("content") or []:
            if item.get("type") == "tool":
                state = item.get("state") or {}
                steps.append(tool_step(at, who, item.get("name"), state.get("input"), state=state))
            elif item.get("type") == "text" and item.get("text", "").strip():
                steps.append(step(at, who, said(item["text"])))
    return [item for item in steps if item["what"]]


def git_common(cwd):
    return command("git", "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd)


def git_store(cwd):
    store = Path(git_common(cwd)) / "project-workflow-board"
    store.mkdir(exist_ok=True)
    return store


def activity_dir(cwd):
    # Executors may only write inside their worktree and the temporary directory.
    digest = hashlib.sha1(git_common(cwd).encode("utf-8")).hexdigest()[:12]
    folder = Path(tempfile.gettempdir()) / "project-workflow-board" / digest
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def plugin_version(folder):
    """The version in the plugin.json of the plugin that holds a folder, or an empty string."""
    for parent in Path(folder).resolve().parents:
        for manifest in (parent / "plugin.json", parent / ".claude-plugin" / "plugin.json"):
            if manifest.is_file():
                try:
                    return str(json.loads(manifest.read_text(encoding="utf-8")).get("version", ""))
                except (OSError, ValueError):
                    return ""
    return ""


BOARD_VERSION = plugin_version(__file__)


def read_json(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


@lru_cache(maxsize=128)
def cached_handoffs(path, inode, modified, size):
    # The workflow replaces its ledger atomically. Never modify the objects shared across snapshots.
    return read_json(path)


def workflow_ledger(state, root, folder):
    """Prefer the live or archived workflow ledger. Legacy boards kept the returns in their own state."""
    for checkout in (state.get("path"), root):
        if not checkout:
            continue
        try:
            base = Path(checkout).resolve() / folder
        except (OSError, RuntimeError):
            continue
        for location in (base, base.parent / "archive" / base.name):
            path = location / "handoff-ledger.json"
            try:
                info = path.stat()
                if path.resolve() != path.absolute() or not path.is_file():
                    continue
                ledger = cached_handoffs(path, info.st_ino, info.st_mtime_ns, info.st_size)
            except (OSError, RuntimeError):
                continue
            if not isinstance(ledger, dict) or not isinstance(ledger.get("handoffs"), list):
                continue
            return ledger
    return {}


def repair_history(state, ledger):
    """Project workflow submissions without counting the same report twice."""
    events, seen, count = [], set(), 0
    for item in ledger.get("handoffs", []):
        if not isinstance(item, dict):
            continue
        outcome = item.get("outcome")
        if not item.get("problems") and outcome in ("implemented", "logic", "accept"):
            seen.clear()
        if outcome not in ("revise", "polish"):
            continue
        findings = item.get("findings") or []
        if not isinstance(findings, list):
            continue
        key = (outcome, json.dumps(findings, sort_keys=True))
        invalid = bool(item.get("problems"))
        repeat = bool(item.get("duplicate_of") or (findings and key in seen))
        if not invalid and not repeat:
            count += 1
            seen.add(key)
        events.append({"at": item.get("at", 0), "round": count, "outcome": outcome,
                       "who": "Validador visual" if outcome == "polish" else "Validador",
                       "kind": "invalid" if invalid else "repeat" if repeat else "repair",
                       "summary": str(item.get("summary") or ""),
                       "brief": "\n".join(f"- {row.get('id')}: {row.get('evidence')}"
                                          for row in findings if isinstance(row, dict))})
    return events or state.get("repair_log", [])


def repair_rounds(events):
    return [event for event in events if event.get("kind") not in ("invalid", "repeat")]


def pending_repair(ledger, fallback):
    """A valid return stays open across turns until the next delivery. Older flows only have graph events."""
    for item in reversed(ledger.get("handoffs", [])):
        if not isinstance(item, dict) or item.get("problems") or item.get("duplicate_of"):
            continue
        if item.get("outcome") in ("revise", "polish"):
            return isinstance(item.get("findings", []), list)
        if item.get("role") == "implementer" or item.get("outcome") == "accept":
            return False
    return fallback


def verification_attempts(folder):
    """The workflow's verify-handoff attempts with an explicit outcome, from its JSONL log (schema 2) or the older
    JSON list, whose entries may lack passed when the run was interrupted. Mirrors the workflow's `attempts`."""
    rows = {}
    for index, entry in enumerate(read_json(folder / "verification-attempts.json", []) or []):
        if isinstance(entry, dict):
            passed = entry.get("passed")
            rows[f"legacy-{index}"] = {**entry, "outcome": "interrupted" if passed is None
                                       else "passed" if passed else "failed"}
    try:
        lines = (folder / "verification-attempts.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if not isinstance(item, dict) or not item.get("attempt"):
            continue
        row = rows.setdefault(item["attempt"], {"outcome": "interrupted"})
        for key in ("actor", "started", "partial", "tree"):
            if item.get(key) is not None:
                row.setdefault(key, item[key])
        if item.get("event") == "finished":
            row["outcome"] = item.get("outcome") if item.get("outcome") in ATTEMPT_OUTCOMES else "interrupted"
            row["error"] = item.get("error")
            if item.get("failure_kind") in ("environment", "check"):
                row["failure_kind"] = item["failure_kind"]
    return [{"attempt": ident, **row} for ident, row in rows.items()]


def write_json(path, value):
    """Replace path atomically through a temporary file of its own, so two writers never share one."""
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with temporary.open("w", encoding="utf-8") as handle:
            handle.write(json.dumps(value, ensure_ascii=False))
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

# How long a running stage's lease lives without a beat, and how often the board renews it and checks orphans.
LEASE_TTL = 120
BEAT_EVERY = 10
WATCH_EVERY = 30
SYNC_EVERY = 60
# What a stage attempt ended in.
ATTEMPT_OUTCOMES = {"passed", "failed", "cancelled", "interrupted", "contract_rejected"}
# Renews the lease of the stage running in each thread, while its agent streams.
BEATS = {}
_BOOT = None


def boot_id():
    """This machine's boot, so a lease of a previous boot is never taken for alive."""
    global _BOOT
    if _BOOT is None:
        linux = Path("/proc/sys/kernel/random/boot_id")
        try:
            _BOOT = (linux.read_text().strip() if linux.exists() else
                     subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True,
                                    timeout=5).stdout.strip() if sys.platform == "darwin" else platform.node())
        except (OSError, subprocess.SubprocessError):
            _BOOT = platform.node()
    return _BOOT


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, TypeError, ValueError, OverflowError):
        return False
    return True


def new_lease():
    now = time.time()
    try:
        group = os.getpgid(0)
    except (AttributeError, OSError):
        group = None
    return {"pid": os.getpid(), "pgid": group, "boot_id": boot_id(), "started": now, "beat": now, "ttl": LEASE_TTL}


def lease_alive(lease):
    """A lease is alive while its process lives, in this boot, and beat within its time to live."""
    if not isinstance(lease, dict) or not pid_alive(lease.get("pid")) or lease.get("boot_id") != boot_id():
        return False
    return time.time() - float(lease.get("beat") or 0) < float(lease.get("ttl") or LEASE_TTL)


def merge_value(base, mine, current):
    """Three-way merge of one value: append-only lists keep both sides' new items; otherwise mine wins."""
    if base is None and isinstance(mine, list) and isinstance(current, list):
        base = []
    if (isinstance(base, list) and isinstance(mine, list) and isinstance(current, list)
            and mine[:len(base)] == base and current[:len(base)] == base):
        return current + mine[len(base):]
    return mine


class StateStore:
    """Each item's state: a snapshot with `rev` and an append-only journal, both changed under one file lock.

    Every change is a transition: compare-and-swap on `rev`, the journal entry written and synced first, then the
    snapshot replaced through a temporary file of its own. An unreadable snapshot is rebuilt from the journal, so
    an item never vanishes from the board."""

    def __init__(self, folder):
        self.folder = folder
        self.threads = {}
        self.guard = threading.Lock()

    def snapshot(self, ident):
        return self.folder / f"{ident}.json"

    def journal(self, ident):
        return self.folder / f"{ident}.journal.jsonl"

    def idents(self):
        names = {path.stem for path in self.folder.glob("*.json") if path.name != "board.json"}
        return sorted(names | {path.name[:-len(".journal.jsonl")] for path in self.folder.glob("*.journal.jsonl")})

    def exists(self, ident):
        return self.snapshot(ident).exists() or self.journal(ident).exists()

    @contextmanager
    def locked(self, ident):
        with self.guard:
            local = self.threads.setdefault(ident, threading.RLock())
        with local:
            self.folder.mkdir(parents=True, exist_ok=True)
            with open(self.folder / f"{ident}.lock", "a+") as handle:
                if fcntl:
                    fcntl.flock(handle, fcntl.LOCK_EX)
                else:
                    handle.seek(0)
                    while True:
                        try:
                            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
                            break
                        except OSError:
                            time.sleep(0.05)
                try:
                    yield
                finally:
                    if fcntl:
                        fcntl.flock(handle, fcntl.LOCK_UN)
                    else:
                        handle.seek(0)
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

    def replay(self, ident, upto=None):
        """The state the journal ends in (or was in at rev upto); lines cut short by a crash are skipped."""
        state = None
        try:
            lines = self.journal(ident).read_text(encoding="utf-8").splitlines()
        except OSError:
            return None
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if upto is not None and isinstance(event.get("rev"), int) and event["rev"] > upto:
                break
            if event.get("replace") or state is None:
                state = dict(event.get("set") or {})
            else:
                state.update(event.get("set") or {})
                for key in event.get("unset") or ():
                    state.pop(key, None)
            if state is not None and "rev" in event:
                state["rev"] = event["rev"]
        return state

    def append(self, ident, event):
        with self.journal(ident).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def read(self, ident):
        """The item's state, or None when it is not on the board. Old snapshots without `rev` are migrated."""
        state = read_json(self.snapshot(ident))
        if isinstance(state, dict) and isinstance(state.get("rev"), int):
            return state
        if not self.exists(ident):
            return None
        with self.locked(ident):
            state = read_json(self.snapshot(ident))
            if isinstance(state, dict) and isinstance(state.get("rev"), int):
                return state
            if isinstance(state, dict):
                state["rev"] = max(1, (self.replay(ident) or {}).get("rev", 0) + 1)
                self.append(ident, {"rev": state["rev"], "at": time.time(), "type": "migrated", "replace": True,
                                    "set": state})
            else:
                state = self.replay(ident)
                if state is None:
                    return None
                self.append(ident, {"rev": state["rev"], "at": time.time(), "type": "rebuilt"})
            write_json(self.snapshot(ident), state)
            return state

    def transition(self, ident, change, event, expect_rev=None):
        """Apply change(state) -> new state when `rev` is still expect_rev (any when None); return the new state."""
        with self.locked(ident):
            current = self.read(ident)
            rev = current.get("rev", 0) if current else 0
            if expect_rev is not None and rev != expect_rev:
                raise StaleState(f"{ident}: rev {rev} != esperado {expect_rev}")
            new = change(json.loads(json.dumps(current)) if current else None)
            if new is None:
                return current
            new = {key: value for key, value in new.items() if key != "rev"}
            old = {key: value for key, value in (current or {}).items() if key != "rev"}
            if current is not None and new == old:
                return current
            new["rev"] = rev + 1
            entry = {"rev": new["rev"], "at": time.time(), **event}
            if current is None:
                entry.update(replace=True, set=new)
            else:
                entry["set"] = {key: value for key, value in new.items() if key != "rev" and old.get(key, entry) != value}
                entry["unset"] = sorted(key for key in old if key not in new)
            self.append(ident, entry)
            write_json(self.snapshot(ident), new)
            return new

    def remove(self, ident, destination=None):
        """Take the item off the board; its journal goes with its archived snapshot."""
        with self.locked(ident):
            if destination is not None and self.journal(ident).exists():
                os.replace(self.journal(ident), destination.with_name(destination.stem + ".journal.jsonl"))
            self.journal(ident).unlink(missing_ok=True)
            self.snapshot(ident).unlink(missing_ok=True)


def closed_at(value):
    """The timestamp of an index's closing date (YYYY-MM-DD, local midnight), or None."""
    try:
        return time.mktime(date.fromisoformat(str(value)[:10]).timetuple())
    except (TypeError, ValueError):
        return None


def open_attempt(state, action, versions):
    """Start a stage attempt: its action, when, and the versions that run it."""
    attempts = state.setdefault("attempts", [])
    attempts.append({"n": (attempts[-1].get("n", len(attempts)) + 1) if attempts else 1, "action": action,
                     "started": time.time(), "versions": versions, "outcome": None})
    del attempts[:-50]
    state["versions"] = versions


def close_attempt(state, outcome, cause=None):
    """Close the open attempt (or record one when none is open) with its outcome."""
    assert outcome in ATTEMPT_OUTCOMES, outcome
    attempts = state.setdefault("attempts", [])
    if not attempts or attempts[-1].get("outcome") is not None:
        attempts.append({"n": (attempts[-1].get("n", len(attempts)) + 1) if attempts else 1,
                         "action": state.get("running"), "started": state.get("started"), "outcome": None})
    attempts[-1].update(outcome=outcome, ended=time.time(), cause=cause)
    del attempts[:-50]


class Board:
    def __init__(self, args):
        self.root = Path(command("git", "rev-parse", "--show-toplevel", cwd=Path.cwd()))
        self.store = git_store(self.root)
        self.activity = activity_dir(self.root)
        self.args = args
        self.base = args.base
        # Every session inherits it: the workflow CLI's code map measures a feature from its merge base with it.
        os.environ["PROJECT_WORKFLOW_BASE"] = args.base
        self.flow = Manifest(args.workflow)
        self.worktrees = (args.worktrees or self.root.parent / f"{self.root.name}-worktrees").resolve()
        self.locks = {}
        self.jobs = {}
        self.guard = threading.RLock()
        self.integration = threading.Lock()
        self.waiting_to_close = set()
        self.resource_wait = {}
        self.phase_counts = {"planning": 0, "implementation": 0, "validation": 0}
        self.phase_limits = {k: max(1, int(os.environ.get("WORKFLOW_" + k.upper() + "_LIMIT", n)))
                             for k, n in zip(self.phase_counts, (3, 2, 1))}
        self.phase_condition = threading.Condition()
        self.status_seen = {}
        self.pulses = {}
        self.feeds = {}
        self.roles = {}
        self.avatars = {}
        self.threads = {}
        self.branch_threads = {}
        self.saving = threading.RLock()
        self.ledger = StateStore(self.store)
        # What each loaded copy looked like, so saving it applies only its own changes over the latest state.
        self.bases = OrderedDict()
        self.beats = {}
        self.slots = threading.BoundedSemaphore(getattr(args, "agents", 4))
        self.closing = None
        self.on_close = None
        self.settings_path = self.store / "board.settings"
        self.settings = {"mode": self.flow.default_mode, "limit": 1, "paused": False, "queue": [], "resumes": {},
                         "quota_pause": True,
                         **read_json(self.settings_path, {})}
        self.pool = ThreadPoolExecutor(max_workers=sys.maxsize)
        # One lock per item around its backend: parking it and starting it before a role never overlap.
        self.env_locks = {}
        self.pause_at = getattr(args, "pause_at", PAUSE_AT)
        self.versions = deployed_versions(("skills", args.workflow), ("board", SKILL))
        if getattr(args, "models", None):
            self.flow.override_models(args.models)
        self.initial_model = None
        if getattr(args, "model", None):
            self.initial_model = {"model": args.model, "effort": args.effort}
            self.settings["model_settings"] = {**self.settings.get("model_settings", {}),
                                               args.executor: self.initial_model}
        self.model_view = {}
        self.codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        # The executor's last quota reading, shared by every item, and the user's choices about it per item.
        self.quota = None
        self.usage = {"at": 0, "windows": None, "thread": None}
        self.notices = {}
        self.acknowledged = set()
        self.stopping = set()
        self.resume_now = set()
        # A step pause lets the current role finish. Each turn has its own temporary hook signals.
        self.pausing = {}
        self.pause_dirs = {}
        self.spending = {}
        self.probes = {}
        self.guard_counts = {}
        # While the operator may change things, the board starts nothing on its own or for the user.
        self.maintenance = False
        self.url = self.token = None
        self.bot = Bot(self)
        self.timers = {}
        # The project's pending workflow migrations, from the manifest's `migrate` command: (checked at, status).
        self.migration_cache = (0.0, None)

    def git(self, *args, cwd=None):
        return command("git", *args, cwd=cwd or self.root)

    def mode(self, state):
        return state.get("policy") or self.flow.modes.get(state.get("mode"), self.flow.modes[self.flow.default_mode])

    def autonomy_environment(self, state):
        mode = self.mode(state)
        return {
            "PROJECT_WORKFLOW_SKIP_VISUAL": "",
            "PROJECT_WORKFLOW_BASE": self.base,
            "PROJECT_WORKFLOW_AUTO_CONFIRM": state.get("mode", "") if "design" in mode.get("auto_gates", ()) else "",
        }

    def workflow(self, path, *args, timeout=120, autonomy=None):
        return command(sys.executable, str(self.flow.folder / self.flow.cli["script"]), *args, cwd=path,
                       timeout=timeout,
                       env={**role_environment(codex_environment() if self.args.executor == "codex" else None), **(autonomy or {})})

    def cli(self, path, name, values, timeout=120):
        """Run one command the manifest declares and return its JSON output, or its text when it is not JSON."""
        state = self.ledger.read(values["id"]) or {}
        output = self.workflow(path, *self.flow.command(name, values), timeout=timeout,
                               autonomy=self.autonomy_environment(state))
        try:
            return json.loads(output)
        except ValueError:
            return output

    def entries(self, text):
        return json.loads(text) if text.strip() else []

    def state_path(self, feature):
        return self.store / f"{feature}.json"

    def load(self, feature):
        state = self.ledger.read(feature)
        require(state is not None, f"{feature} is not on the board")
        return self.remember(state)

    def remember(self, state):
        with self.saving:
            self.bases[id(state)] = (state, json.loads(json.dumps(state)))
            self.bases.move_to_end(id(state))
            while len(self.bases) > 512:
                self.bases.popitem(last=False)
        return state

    def save(self, state, event="save"):
        """Apply the changes made to this copy since it was loaded over the item's latest state, as one transition.

        Other writers' changes since then are kept: a copy held by a running stage never undoes a pause, an action
        or another process's write. The copy is refreshed with the result."""
        with self.saving:
            held = self.bases.get(id(state))
            base = held[1] if held and held[0] is state else None

            def change(current):
                if current is None or base is None:
                    merged = {key: value for key, value in state.items() if key != "rev"}
                else:
                    merged = dict(current)
                    for key in set(base) | set(state):
                        if key == "rev":
                            continue
                        if key not in state:
                            merged.pop(key, None)
                        elif key not in base or base[key] != state[key]:
                            merged[key] = merge_value(base.get(key), state[key], current.get(key))
                self.keep_lease(merged)
                return merged

            new = self.ledger.transition(state["id"], change, {"type": event})
            # Refresh the copy in place, keeping the objects it already shares with other threads when equal.
            for key in [key for key in state if key not in new]:
                del state[key]
            for key, value in new.items():
                if key not in state or state[key] != value:
                    state[key] = value
            return self.remember(state)

    def keep_lease(self, state):
        """`running` always carries a lease, renewed by the thread that runs the stage; nothing else does."""
        if not state.get("running"):
            state.pop("lease", None)
        elif not isinstance(state.get("lease"), dict) or state["lease"].get("pid") != os.getpid():
            state["lease"] = new_lease()
        elif threading.get_ident() in BEATS:
            state["lease"] = {**state["lease"], "beat": time.time()}

    def executor_tick(self, feature):
        """The executor loop polls once a second, even while the parent waits for a role."""
        if self.pausing.get(feature) == "step":
            with self.guard:
                folder = self.pause_dirs.get(feature)
                if folder and (folder / "ready").exists() and self.pausing.get(feature) == "step":
                    self.pausing[feature] = "now"
                    self.stop_agents(feature)
        self.beat(feature)

    def beat(self, feature, force=False):
        """Renew the lease of the item's running stage; at most every BEAT_EVERY seconds."""
        now = time.time()
        if not force and now - self.beats.get(feature, 0) < BEAT_EVERY:
            return
        self.beats[feature] = now

        def change(state):
            if not state or not state.get("running") or (state.get("lease") or {}).get("pid") != os.getpid():
                return None
            state["lease"] = {**state["lease"], "beat": now}
            return state
        try:
            self.ledger.transition(feature, change, {"type": "beat"})
        except Exception as error:
            print(f"{feature}: no se pudo renovar el lease: {error}", file=sys.stderr, flush=True)

    def states(self):
        return [self.remember(state) for ident in self.ledger.idents() for state in [self.ledger.read(ident)] if state]

    def index(self):
        try:
            return self.entries(self.git("show", f'{self.base}:{self.flow.items["index"]}'))
        except (WorkflowError, ValueError):
            return []

    def recover(self):
        # Networks of integration backends whose worktrees are gone hold Docker's address pools: free them.
        threading.Thread(target=self.prune_networks, daemon=True).start()
        # Backends left up by items that already wait for the user, for instance across a restart, are parked too.
        threading.Thread(target=self.park_waiting, daemon=True).start()
        for state in self.states():
            if state.get("paused") and not state.get("running") and state["paused"].get("until"):
                self.schedule_resume(state["id"], state["paused"]["until"])
            if state["stage"] == "new" and not state.get("last"):
                state["last"] = {"type": "start"}
                state["error"] = "El tablero se detuvo antes de iniciar el plan. Pulsa Reintentar."
                self.save(state)
        self.reconcile("El tablero se detuvo mientras esta etapa estaba en marcha.")
        for feature in list(self.settings["queue"]):
            if self.state_path(feature).exists() and feature not in self.settings["resumes"]:
                self.remove_from_queue(feature)

    def orphaned(self, feature):
        """Whether the item is running with nothing behind it: no stage of this board and no live lease elsewhere."""
        state = self.ledger.read(feature)
        if not state or not state.get("running"):
            return False
        job = self.jobs.get(feature)
        if job is not None and not job.done():
            return False
        lease = state.get("lease")
        return not (lease_alive(lease) and lease.get("pid") != os.getpid())

    def reconcile(self, message=None, features=None, paused=False):
        """Move each running item without a live owner to `error` (reason orphaned), keeping its checkpoint.

        The board runs it at start, every WATCH_EVERY seconds and when a stage's thread ends; a pause of an orphan
        leaves it paused instead."""
        message = message or ("La etapa se quedó sin proceso que la ejecute (huérfana). Su trabajo sigue en el "
                              "worktree: Reintentar continúa desde el último paso.")
        released = []
        with self.guard:
            for feature in features or self.ledger.idents():
                try:
                    if not self.orphaned(feature):
                        continue
                    released.append(self.release(feature, "interrupted", message, reason="orphaned", paused=paused))
                except Exception as error:
                    print(f"{feature}: no se pudo reconciliar: {error}", file=sys.stderr, flush=True)
        return [state for state in released if state]

    def release(self, feature, outcome, cause, reason=None, paused=False, expect_rev=None):
        """End the item's running stage in its state, whatever happened to the thread that ran it."""
        def change(state):
            if not state or not state.get("running"):
                return None
            try:
                halt = self.live_node(state)[0]
            except Exception:
                halt = state.get("start_node")
            state["halt_node"] = halt
            if paused:
                state["paused"] = MANUAL_PAUSE.copy()
            else:
                state["error"] = cause
            if reason:
                state["reason"] = reason
            close_attempt(state, outcome, cause)
            state.pop("running", None)
            state.pop("lease", None)
            state["updated"] = time.time()
            return state
        return self.ledger.transition(feature, change, {"type": "run.released", "outcome": outcome, "reason": reason},
                                      expect_rev=expect_rev)

    # Recovery: the operator's compare-and-swap operations on an item (GET recovery, POST recover/release/rollback)

    def liveness(self, feature, state):
        """live: a stage of this board or a live lease of another process runs it; stale: running without either;
        none: not running."""
        if not state.get("running"):
            return "none"
        job = self.jobs.get(feature)
        if job is not None and not job.done():
            return "live"
        lease = state.get("lease")
        return "live" if lease_alive(lease) and lease.get("pid") != os.getpid() else "stale"

    @staticmethod
    def phase(state):
        for key in ("running", "paused", "escalated", "blocked", "error"):
            if state.get(key):
                return key
        return "idle"

    def candidate(self, state):
        """The worktree's HEAD, the candidate the next role works on; the recorded head when it is gone."""
        try:
            return self.git("rev-parse", "HEAD", cwd=Path(state["path"]))
        except (WorkflowError, OSError, KeyError):
            return state.get("head")

    def attempts_folder(self, state):
        return Path(state["path"]) / self.flow.values(state["id"])["folder"]

    def quarantine_folder(self, feature):
        return self.store / "quarantine" / feature

    def recovery(self, feature):
        state = self.ledger.read(feature)
        require(state is not None, f"{feature} is not on the board")
        checkpoint = state.get("checkpoint") or {}
        try:
            attempts = verification_attempts(self.attempts_folder(state))
        except (OSError, KeyError, WorkflowError):
            attempts = []
        quarantine = sorted(path.name for path in self.quarantine_folder(feature).glob("*.json"))
        body = {key: value for key, value in state.items() if key != "rev"}
        return {"id": feature, "phase": self.phase(state), "liveness": self.liveness(feature, state),
                "lease": state.get("lease"), "stage": state.get("stage"), "reason": state.get("reason"),
                "checkpoint": {"step": checkpoint.get("step"), "at": checkpoint.get("at")} if checkpoint else None,
                "candidate": self.candidate(state), "last_attempts": (state.get("attempts") or [])[-5:],
                "workflow_attempts": attempts[-10:], "quarantine": quarantine, "blocker": state.get("blocker"),
                "error": state.get("error"), "rev": state["rev"],
                "digest": hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()}

    def require_expected(self, feature, view, expect):
        for key in ("rev", "stage", "candidate"):
            if key in expect and expect[key] != view[key]:
                raise StaleState(f"{feature}: {key} es {view[key]!r}, se esperaba {expect[key]!r}")
        if view["liveness"] == "live":
            raise StaleState(f"{feature}: la etapa sigue viva (lease o proceso del tablero): no se toca")

    def quarantine(self, feature, state, ids):
        """Move the workflow's incomplete verification records named by ids to quarantine/, never deleting them."""
        ids = [str(ident) for ident in ids or ()]
        if not ids:
            return []
        folder = self.attempts_folder(state)
        rows = {row.get("attempt") or "": row for row in verification_attempts(folder)}
        legacy = read_json(folder / "verification-attempts.json", []) or []
        for ident in ids:
            index = int(ident[7:]) if re.fullmatch(r"legacy-\d+", ident) else None
            found = (index is not None and index < len(legacy)) or ident in rows
            require(found, f"No existe el intento {ident}")
            incomplete = (legacy[index].get("passed") is None if index is not None
                          else rows[ident].get("outcome") == "interrupted")
            require(incomplete, f"El intento {ident} no está incompleto: solo se apartan registros sin resultado")
        target = self.quarantine_folder(feature)
        target.mkdir(parents=True, exist_ok=True)
        journal = folder / "verification-attempts.jsonl"
        try:
            lines = journal.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        moved, kept = [], []
        for line in lines:
            try:
                item = json.loads(line)
            except ValueError:
                kept.append(line)
                continue
            (moved if isinstance(item, dict) and item.get("attempt") in ids else kept).append(line)
        stamp = time.strftime("%Y%m%dT%H%M%S")
        for ident in ids:
            records = [json.loads(line) for line in moved if json.loads(line).get("attempt") == ident]
            if ident.startswith("legacy-"):
                records = [legacy[int(ident[7:])]]
            write_json(target / f"{stamp}-{ident}.json", {"attempt": ident, "source": str(folder),
                                                          "at": time.time(), "records": records})
        if moved:
            temporary = journal.with_name(f".{journal.name}.{uuid.uuid4().hex[:8]}.tmp")
            temporary.write_text("".join(line + "\n" for line in kept), encoding="utf-8")
            os.replace(temporary, journal)
        legacy_ids = sorted((int(ident[7:]) for ident in ids if ident.startswith("legacy-")), reverse=True)
        if legacy_ids:
            for index in legacy_ids:
                legacy.pop(index)
            write_json(folder / "verification-attempts.json", legacy)
        return ids

    def recover_item(self, feature, payload, author="operator"):
        """Resume an item from its checkpoint with an instruction, when nothing runs it and it is still what the
        caller saw (rev, stage, candidate). Approvals and independent validations are never skipped: the stage runs
        again through the same flow."""
        require(isinstance(payload, dict) and isinstance(payload.get("expect_rev"), int), "Falta expect_rev")
        with self.guard:
            view = self.recovery(feature)
            expect = {"rev": payload["expect_rev"]}
            for key in ("stage", "candidate"):
                if f"expect_{key}" in payload:
                    expect[key] = payload[f"expect_{key}"]
            self.require_expected(feature, view, expect)
            if view["liveness"] == "stale":
                self.release(feature, "interrupted", "Liberada por el operador antes de recuperarla.",
                             reason="orphaned", expect_rev=view["rev"])
            state = self.load(feature)
            require(state.get("last"), f"{feature} no tiene ninguna etapa que reanudar")
            snapshot = state["rev"]
            moved = self.quarantine(feature, state, payload.get("quarantine"))
            instruction = str(payload.get("instruction") or "").strip()
            if moved:
                state.setdefault("quarantined", []).extend({"at": time.time(), "attempt": ident} for ident in moved)
            state.setdefault("recoveries", []).append({"at": time.time(), "from_rev": snapshot, "author": author,
                                                       "quarantine": moved, "instruction": instruction})
            blocked = bool(state.get("blocked"))
            require(instruction or not blocked, f"{feature} está bloqueada: la recuperación necesita una instrucción")
            if not (blocked or state.get("error") or state.get("paused")):
                state["error"] = "Recuperación pedida por el operador"
            self.save(state, "recover")
            action = "answer" if blocked else "retry"
            self.act(feature, action, instruction, operator=True, note="Recuperación del operador", author=author)
            current = self.ledger.read(feature)
            return {"transition_rev": current["rev"], "snapshot_rev": snapshot,
                    "run_id": f'{feature}@{current["rev"]}', "quarantine": moved}

    def release_orphan(self, feature, payload):
        require(isinstance(payload, dict) and isinstance(payload.get("expect_rev"), int), "Falta expect_rev")
        with self.guard:
            view = self.recovery(feature)
            self.require_expected(feature, view, {"rev": payload["expect_rev"]})
            require(view["phase"] == "running", f"{feature} no está en marcha: no hay nada que liberar")
            state = self.release(feature, "interrupted", "Liberada por el operador: la etapa no tenía proceso vivo. "
                                 "Recupérala desde su último paso.", reason="orphaned", expect_rev=view["rev"])
            return {"transition_rev": state["rev"], "phase": self.phase(state)}

    def rollback(self, feature, payload):
        """Restore the item's state as it was at rev to_rev, as a new transition; Git and worktrees stay as they are."""
        require(isinstance(payload, dict) and isinstance(payload.get("to_rev"), int), "Falta to_rev")
        with self.guard:
            view = self.recovery(feature)
            require(view["phase"] in {"idle", "error", "blocked"} and view["liveness"] == "none",
                    f"{feature} está en {view['phase']}: el rollback solo se aplica en idle, error o blocked")
            if "expect_rev" in payload:
                self.require_expected(feature, view, {"rev": payload["expect_rev"]})
            target = payload["to_rev"]
            require(0 < target < view["rev"], f"to_rev debe ser anterior a {view['rev']}")
            restored = self.ledger.replay(feature, upto=target)
            require(restored and restored.get("rev") == target, f"El diario no tiene el rev {target}")
            restored = {key: value for key, value in restored.items() if key != "rev"}
            require(not restored.get("running"), f"El rev {target} tenía una etapa en marcha: elige otro")
            state = self.ledger.transition(feature, lambda _: dict(restored),
                                           {"type": "rollback", "to_rev": target}, expect_rev=view["rev"])
            return {"transition_rev": state["rev"], "to_rev": target}

    def watch(self, every=None):
        """Reconcile orphaned running items every few seconds, without restarting the board."""
        every = every or WATCH_EVERY
        stop = threading.Event()

        def loop():
            last_sync = 0.0
            while not stop.wait(every):
                try:
                    self.reconcile()
                except Exception as error:
                    print(f"vigilante: {error}", file=sys.stderr, flush=True)
                if time.monotonic() - last_sync >= SYNC_EVERY:
                    last_sync = time.monotonic()
                    self.sync_base()
        threading.Thread(target=loop, daemon=True, name="board-watch").start()
        return stop

    def sync_base(self):
        """Fetch origin's base branch and fast-forward the local one, so new or removed items show up and the
        next item starts from the current base. Never rewrites: a diverged or dirty base is left as it is.

        Returns True when the base moved. Skipped while an integration is running, which owns the base."""
        if not self.integration.acquire(blocking=False):
            return False
        try:
            try:
                self.git("remote", "get-url", "origin")
            except WorkflowError:
                return False
            try:
                self.git("fetch", "origin", f"refs/heads/{self.base}")
                incoming = self.git("rev-parse", "FETCH_HEAD^{commit}")
                current = self.git("rev-parse", f"refs/heads/{self.base}")
                if incoming == current or command("git", "merge-base", "--is-ancestor", incoming, current,
                                                  cwd=self.root, check=False) == 0:
                    return False
                if command("git", "merge-base", "--is-ancestor", current, incoming, cwd=self.root, check=False):
                    print(f"base: {self.base} divergió de origin; no se actualiza", file=sys.stderr, flush=True)
                    return False
                checked_out = {line.split(" ", 1)[1]: Path(worktree) for worktree, line in self.worktree_branches()}
                target = checked_out.get(f"refs/heads/{self.base}")
                if target is None:
                    self.git("update-ref", f"refs/heads/{self.base}", incoming, current)
                elif self.git("status", "--porcelain", "--untracked-files=no", cwd=target) == "":
                    self.git("merge", "--ff-only", incoming, cwd=target)
                else:
                    print(f"base: el checkout de {self.base} tiene cambios; no se actualiza", file=sys.stderr, flush=True)
                    return False
                return True
            except Exception as error:
                print(f"base: no se pudo actualizar: {error}", file=sys.stderr, flush=True)
                return False
        finally:
            self.integration.release()

    # Snapshot for the page

    def snapshot(self):
        states = {state["id"]: state for state in self.states()}
        settings = self.settings
        queue = {ident: index for index, ident in enumerate(settings["queue"], 1)}
        active = [state for state in states.values() if state["stage"] != "done"]
        holding = sum(self.holds_slot(state) for state in active)
        modes = self.flow.modes
        selected = modes.get(settings["mode"], modes[self.flow.default_mode])
        hidden = set(selected.get("skip_nodes", ()))
        for state in active:
            hidden.intersection_update(self.mode(state).get("skip_nodes", ()))
        hidden.difference_update(self.rest_node(state) for state in active if not state.get("running"))
        visible = set(self.flow.order) - hidden
        nodes = []
        for source in self.flow.nodes:
            if source["id"] not in visible:
                continue
            nodes.append(dict(source))
        raw = self.index()
        entries = [self.item(entry) for entry in raw]
        lacking = {entry["id"]: self.lacking(source) for entry, source in zip(entries, raw)}
        done = {entry["id"] for entry in entries if entry["status"] in self.flow.items["done"]}
        active_ids = {state["id"] for state in active}
        busy = [e for e in entries if e["id"] in active_ids]
        features = []
        for entry in entries:
            if entry["id"] in states or entry["status"] not in self.flow.items["ready"]:
                continue
            missing = [dep for dep in entry["depends_on"] if dep not in done]
            conflicts = self.conflicts(entry, busy)
            detail = (lacking[entry["id"]] or ("Depende de " + ", ".join(missing) if missing else "")
                      or (self.waiting_for(conflicts) if conflicts else ""))
            features.append({"id": entry["id"], "title": entry["title"],
                             "node": self.flow.rest["new"], "status": "waiting" if detail else "ready",
                             "detail": detail, "lacking": lacking[entry["id"]],
                             "queueable": not lacking[entry["id"]],
                             "queue_position": queue.get(entry["id"])})
        titles = {entry["id"]: entry["title"] for entry in entries}
        for state in states.values():
            running = state.get("running")
            quiet, editing, options = 0, None, []
            live = self.live(state) if running else None
            if running:
                node, detail = live["node"], live["text"]
                status = "working"
                if state.get("paused"):
                    status, detail = "paused", state["paused"]["reason"]
                if state["id"] in self.pausing:
                    detail = ("Pausando: deteniendo el agente" if self.pausing[state["id"]] == "now"
                              else "Se pausará cuando termine el agente actual")
                quiet = int(time.time() - self.last_news(state))
                touched = [item for item in self.pulse(state) if item[1] >= state.get("started", 0)]
                if touched:
                    latest = max(touched, key=lambda item: item[1])
                    editing = {"file": Path(latest[0]).name, "at": latest[1], "changed": len(self.pulse(state))}
            else:
                node = self.rest_node(state)
                if state.get("error"):
                    status, detail = "error", state["error"]
                elif state.get("paused"):
                    status, detail = "paused", state["paused"]["reason"]
                elif state.get("blocked") or state.get("escalated"):
                    status, detail = "blocked", state.get("blocked") or state["escalated"]
                    options = [] if state.get("command") else state.get("options", [])
                elif state["stage"] == "done":
                    status, detail = "done", ""
                elif self.at_gate(state):
                    status, detail = "approval", ""
                else:
                    status, detail = "idle", ""
            folder = self.flow.values(state["id"])["folder"]
            ledger = workflow_ledger(state, self.root, folder)
            history = repair_history(state, ledger)
            repairs = len(repair_rounds(history)) if history else (live["repairs"] if live else self.repairs(state))
            avatar = self.avatars.get(state["id"]) if running or status in ("blocked", "paused") else None
            if status == "paused" and not avatar:
                avatar = self.flow.node_avatar(node)
            repairing = False
            if avatar and node == self.flow.repair_shown and repairs:
                steps = (self.feeds.get(state["id"]) or {}).get("steps", [])
                role = self.flow.step_role(steps[-1]) if steps else next(
                    (r for r in self.flow.roles.values() if r["node"] == self.flow.repair["to"]), {})
                if (role.get("repair_avatar") and avatar == role.get("avatar", "robot")
                        and pending_repair(ledger, bool(live and live["repairing"]))):
                    avatar = role["repair_avatar"]
                    repairing = True
            review, metrics, calls = None, None, []
            spent = self.spent(state["id"], calls)
            if status == "approval" and state["stage"] == "design" and state.get("path"):
                review = proposal_review(Path(state["path"]).resolve() / folder, state.get("summary", ""))
            elif status == "done" or (status == "approval" and state["stage"] == "implementation"):
                summary = state.get("summary", "")
                review = delivery_review(summary)
                base = Path(state.get("path") or self.root).resolve() / folder
                if status == "done":
                    base = self.root.resolve() / folder
                    if not base.is_dir():
                        base = base.parent / "archive" / base.name
                validation = review_file(base / "validation.md", report_text, "")
                visual = review_file(base / "visual-review.md", report_text, "")
                notes = state.get("review_notes") or {}
                evidence = evidence_rows(summary, validation, visual, notes.get("coverage") or {})
                if evidence:
                    review = {**(review or {"kind": "delivery", "outcome": summary}), **evidence}
                timing = review_file(base / "workflow-timing.json", task_timing, ({}, {}))
                metrics = delivery_metrics(timing, calls)
                if timing[0].get("seconds"):
                    metrics.update(session_timing(timing[0], ledger))
                else:
                    clock = board_timing(state, ledger, state.get("ended_at") or state.get("updated") or time.time())
                    if clock["seconds"]:
                        totals = clock["seconds"]
                        metrics.update(seconds=totals, partial=clock["partial"], unknown=clock["unknown"],
                                       work=totals["execution"] + totals["repair"], wait=totals["human"] + totals["technical"])

            artifacts = self.artifacts(state)
            visual = {item["id"] for item in artifacts}
            design = self.design(state) if "prototype" in visual else None
            preview = preview_link(self.store, state) if status == "approval" and state["stage"] == "implementation" else None
            features.append({
                "id": state["id"], "title": titles.get(state["id"], state.get("title", state["id"])),
                "node": node, "status": status, "detail": detail, "stage": state["stage"],
                "summary": state.get("summary", ""), "review": review, "branch": state["branch"],
                "command": state.get("command", "") if status == "blocked" else "",
                "decisions": self.decisions(state), "review_notes": state.get("review_notes") or {},
                "gate_problems": state.get("gate_problems") or [],
                "unrelated": state.get("unrelated", []), "suspect": state.get("suspect", []),
                "efficiency": self.efficiency(state, spent, ledger), "preflight": state.get("preflight", []),
                "environment_block": state.get("environment_block"), "repeated": state.get("repeated"),
                "overlap": state.get("overlap"),
                "artifacts": artifacts, "design": design, "preview": preview,
                "updated": state.get("updated", 0), "ended_at": state.get("ended_at"),
                "trail": self.trail(state), **self.returned(state),
                "quiet": quiet // 60 if quiet >= QUIET_AFTER else 0, "editing": editing,
                "repairs": repairs, "repairing": repairing, "avatar": avatar,
                **self.agent_view(state),
                "transition_at": (state.get("history") or [{}])[-1].get("at"),
                "product_batch": state.get("product_batch", []) if status == "blocked" else [],
                "options": options, "paused_until": (state.get("paused") or {}).get("until"),
                "queue_position": queue.get(state["id"]),
                "paused_by_user": bool((state.get("paused") or {}).get("manual")),
                "pausing": self.pausing.get(state["id"]) if running else None,
                "model": self.model_view.get(state["id"]) if running else None,
                "repair_log": history, "spent": spent, "metrics": metrics,
                "quota_notice": self.notices.get(state["id"], "") if running else "",
            })
        features = self.closed_elsewhere(features, entries, states)
        by_id = {entry["id"]: entry for entry in entries}
        for feature in features:
            source = by_id.get(feature["id"], {})
            if source.get("writes"):
                feature["writes"] = source["writes"]
                feature["overlaps"] = self.conflicts(source, (e for e in entries if e["id"] not in done))
            if key := source.get("initiative"):
                group = [e for e in entries if e.get("initiative") == key]
                final = next((e for e in group if "initiative_plan" in e), {})
                feature["initiative"] = {"id": key, "final": final.get("id"), "plan": final.get("initiative_plan"),
                                         "members": [{"id": e["id"], "done": e["id"] in done} for e in group]}
            feature["depends_on"] = [
                {"id": dep, "title": by_id.get(dep, {}).get("title", dep), "done": dep in done}
                for dep in by_id.get(feature["id"], {}).get("depends_on", [])]
            feature["blocks"] = [entry["id"] for entry in entries
                                 if feature["id"] in entry["depends_on"] and entry["status"] not in self.flow.items["done"]]
        migration = self.migration()
        setup = self.setup_step() or (f'migrate:{migration["installed"]}' if migration else None)
        return {"base": self.base, "executor": self.args.executor,  "nodes": nodes,
                "edges": self.flow.visible_edges(visible), "ui": self.flow.ui,
                "versions": {"board": BOARD_VERSION, "workflow": plugin_version(self.flow.folder),
                             "workflow_name": self.flow.folder.name},
                "node_labels": {node["id"]: node["label"] for node in self.flow.nodes},
                "settings": {**settings, "active": holding, "busy": self.busy(),
                             "model_settings": self.model_policy().view(),
                             "queue_ready": len(self.ready_queue()),
                             "modes": {key: mode["label"] for key, mode in modes.items()}},
                "features": features, "closing": self.closing, "quota": self.quota_view(), "pause_at": self.pause_at,
                "setup": setup, "maintenance": self.maintenance, "bot": self.bot.view(), "migration": migration}

    def closed_elsewhere(self, features, entries, states):
        """Add the index's closed items the board has no state for (closed in another session), read-only, and keep
        only the CLOSED_SHOWN latest closed items, by closing time and then by index order."""
        archived = {path.stem for path in (self.store / "archived").glob("*.json")}
        for entry in entries:
            if entry["id"] in states or entry["id"] in archived or entry["status"] not in self.flow.items["done"]:
                continue
            features.append({"id": entry["id"], "title": entry["title"], "node": self.flow.rest["done"],
                             "status": "done", "detail": "", "stage": "done", "external": True,
                             "summary": "Cerrada fuera del tablero.", "ended_at": entry["closed"], "updated": 0})
        order = {entry["id"]: position for position, entry in enumerate(entries)}
        closed = {entry["id"]: entry["closed"] for entry in entries}
        latest = sorted((feature for feature in features if feature["status"] == "done"),
                        key=lambda feature: (feature.get("ended_at") or closed.get(feature["id"]) or feature["updated"]
                                             or 0, order.get(feature["id"], -1)), reverse=True)
        # Only load archives for cards that will actually be displayed.
        for feature in latest[:CLOSED_SHOWN]:
            if feature.get("external"):
                ledger = workflow_ledger({}, self.root, self.flow.values(feature["id"])["folder"])
                history = repair_history({}, ledger)
                feature.update(repair_log=history, repairs=len(repair_rounds(history)))
        shown = {feature["id"] for feature in latest[:CLOSED_SHOWN]}
        return [feature for feature in features if feature["status"] != "done" or feature["id"] in shown]

    def efficiency(self, state, spent, ledger=None):
        # Keep idle event streams quiet between minute ticks.
        now = state.get("ended_at") or max(state.get("updated") or 0, int(time.time() // 60) * 60)
        attempts = state.get("attempts", [])
        active = sum(max(0, (a.get("ended") or now) - (a.get("started") or now)) for a in attempts)
        blocked = sum(max(0, (a.get("until") or now) - a["at"]) for a in state.get("blocks", []))
        log = self.store / (state["id"] + ".agent.guard.jsonl")
        try:
            stamp = log.stat().st_mtime_ns
            if self.guard_counts.get(log, (None,))[0] != stamp:
                self.guard_counts[log] = stamp, sum(bool(row.get("blocked")) for row in
                    json_lines(log.read_text(encoding="utf-8", errors="replace")) if isinstance(row, dict))
            count = self.guard_counts[log][1]
        except OSError:
            count = 0
        spent = spent or {}
        retries = [(attempts[i-1].get("cause") if i else None) or "Reintento solicitado"
                   for i, a in enumerate(attempts) if a.get("action") == "retry"]
        return {"timing": board_timing(state, ledger or {}, now), "flow": flow_metrics(state), "active": int(active), "blocked": int(blocked) if "blocks" in state else None,
                "waiting": max(0, int(now - (state.get("started_at") or now) - active - blocked)),
                "uncached": max(0, spent.get("input", 0) - spent.get("cached", 0)),
                "cache": round(100 * spent.get("cached", 0) / max(1, spent.get("input", 0))),
                "guards": count, "retries": retries, "versions": state.get("versions", {}),
                "interventions": sum(a["action"] in ("answer", "allow", "revise", "approve", "recheck")
                                     for a in state.get("actions", []))}

    def spent(self, ident, calls=None):
        """The agent time and tokens an item has used since it started, from its sessions' metrics (older boards'
        parallel branches included); since is when the session running now started."""
        total = {"seconds": 0, "input": 0, "cached": 0, "output": 0, "since": None}
        logs = [self.store / f"{ident}.agent.jsonl", *self.store.glob(f"{ident}--*.agent.jsonl")]
        paths = {log.with_suffix(".metrics.jsonl") for log in logs} | set(self.store.glob(f"{ident}--*.agent.metrics.jsonl"))
        for path in paths:
            try:
                info = path.stat()
                stamp = (info.st_ino, info.st_mtime_ns, info.st_size)
            except OSError:
                continue
            cached = self.spending.get(path)
            if not cached or cached[0] != stamp:
                sums = {"seconds": 0, "input": 0, "cached": 0, "output": 0}
                roles, pending = {}, None
                for record in json_lines(path.read_text(encoding="utf-8", errors="replace")):
                    if "result_at" in record and pending:
                        role = record.get("role")
                        # Orchestrator totals include its subagents.
                        add_consumption(roles, role if role and role != "orchestrator" else "", *pending)
                        pending = None
                    if isinstance(record.get("started"), (int, float)) and isinstance(record.get("process_exited"), (int, float)):
                        sums["seconds"] += max(0, record["process_exited"] - record["started"])
                    tokens = record.get("tokens")
                    if not isinstance(tokens, dict) and record.get("usage"):
                        # Older Codex metrics only kept the turns' usage.
                        tokens = stream_tokens([{"type": "turn.completed", "usage": usage} for usage in record["usage"]
                                                if isinstance(usage, dict)])
                    for key in ("input", "cached", "output"):
                        sums[key] += (tokens or {}).get(key) or 0
                    if "tokens" in record or "usage" in record:
                        if pending:
                            add_consumption(roles, "", *pending)
                        count, partial = token_count(tokens or {}, ("input", "output"))
                        pending = (count, partial or (tokens or {}).get("partial") is True)
                        if record.get("role"):
                            add_consumption(roles, record["role"], *pending)
                            pending = None
                if pending:
                    add_consumption(roles, "", *pending)
                cached = self.spending[path] = (stamp, sums, roles)
            if calls is not None:
                calls.append(cached[2])
            for key, value in cached[1].items():
                total[key] += value
        starts = [LIVE[str(log)] for log in logs if str(log) in LIVE]
        total["since"] = min(starts) if starts else None
        total["seconds"] = int(total["seconds"])
        return total if total["seconds"] or total["since"] or total["input"] else None

    def lacking(self, entry):
        """The message for an index entry that lacks a field the manifest requires before it can start."""
        spec = self.flow.items.get("require", {})
        missing = [field for field in spec.get("fields", []) if field not in entry]
        return fill(spec["message"], fields=", ".join(missing)) if missing else ""

    def item(self, entry):
        """An index entry with the board's field names."""
        fields = self.flow.fields
        ident = entry.get(fields["id"])
        coordination = {}
        if self.flow.items.get("coordination"):
            coordination = {k: entry[k] for k in ("initiative", "initiative_plan", "writes") if k in entry}
        return {**coordination, "id": ident, "title": entry.get(fields["title"]) or ident, "status": entry.get(fields["status"]),
                "depends_on": entry.get(fields["depends_on"]) or [],
                "closed": closed_at(entry.get(fields.get("closed", "closed")))}

    def entry(self, path, ident):
        """The item's own entry in the index of a worktree, with the manifest's field names."""
        entries = self.entries((path / self.flow.items["index"]).read_text(encoding="utf-8"))
        return next((entry for entry in entries if entry.get(self.flow.fields["id"]) == ident), {})

    def item_status(self, path, ident):
        return self.entry(path, ident).get(self.flow.fields["status"])

    def activity_of(self, feature):
        return read_json(self.activity / f"{feature}.json", {})

    def placed(self, state):
        """Whether the orchestrator placed the item itself (`activity --step`) during the running stage."""
        started = state.get("started", 0)
        return any(item.get("by") == "orchestrator" and item["at"] >= started
                   for item in self.activity_of(state["id"]).get("log", []))

    def live_node(self, state):
        live = self.live(state)
        return live["node"], live["text"]

    def live(self, state):
        # Within a stage the board only moves forward, except for implementer-validator repairs.
        started = state.get("started", 0)
        self.observe_status(state)
        node, steps, repairs = self.flow.walk(state.get("start_node") or self.rest_node(state),
                                          self.job_events(state, started, float("inf")))
        resource = self.resource_wait.get(state["id"])
        if resource:
            return {"node": node, "repairs": repairs, "repairing": False, "text": "Esperando " + resource}
        if state["id"] in self.waiting_to_close:
            gate = next((name for name, spec in self.flow.gate_actions.items() if spec.get("close")), None)
            node = self.flow.rest.get(state["stage"], node)
            if node == self.flow.rest["integration"] and gate:
                node = self.flow.rest[gate]
            return {"node": node, "repairs": repairs, "repairing": False, "text": "Esperando turno de cierre"}
        activity = self.activity_of(state["id"])
        return {"node": node, "repairs": repairs, "repairing": bool(steps and steps[-1]["event"] == "repair"),
                "text": activity.get("text", "") if activity.get("at", 0) >= started else ""}

    def observe_status(self, state):
        # The roles write the feature status in the worktree: it moves the feature even when the
        # agent does not report progress, and a return to in_progress reveals a repair.
        status = self.worktree_status(state)
        if not status or status[1] < state.get("started", 0):
            return
        seen = self.status_seen.setdefault(state["id"], [])
        if not seen or seen[-1]["status"] != status[0]:
            seen.append({"at": time.time(), "status": status[0]})

    def job_events(self, state, start, end):
        statuses = state.get("status_log", []) + self.status_seen.get(state["id"], [])
        activity = self.activity_of(state["id"]).get("log", [])
        steps = [dict(item) for item in activity if item.get("step") and start <= item["at"] < end]
        if steps:
            # The board started these steps itself, so their nodes are where the item is. Statuses the roles write,
            # their reports and words in their commands only guess it, and once moved the guess cannot go back.
            return sorted(steps, key=lambda item: item["at"])
        events = [dict(item) for item in statuses + activity if start <= item["at"] < end]
        if state.get("running") and end == float("inf"):
            events += [{"at": item["at"], "node": item["node"], "text": item["what"]}
                       for item in self.feed(state)["steps"] if item["node"] and item["at"] >= start]
            # Code edits during the running stage mean implementation has started.
            code = [mtime for path, mtime in self.pulse(state) if self.is_code(path) and mtime >= start]
            if code and self.flow.edits_node:
                events.append({"at": min(code), "node": self.flow.edits_node, "text": ""})
        return sorted(events, key=lambda item: item["at"])

    def feed(self, state, name=None):
        name = name or state["id"]
        feed = self.feeds.get(name)
        if not feed or feed["started"] != state.get("started", 0):
            feed = self.feeds[name] = {"started": state.get("started", 0), "offset": 0, "steps": [],
                                       "children": {}, "roles": {}, "polled": 0, "validated": False,
                                       "guard_offset": 0, "guard": {}}
        return feed

    def refresh_feed(self, state):
        """Read what the orchestrator and its subagents have done since the last check."""
        if not state.get("running"):
            return
        self.refresh_log(state, state["id"])

    def refresh_log(self, state, name):
        """Read one agent event stream and its subagents since the last check."""
        feed = self.feed(state, name)
        log = self.store / f"{name}.agent.jsonl"
        items = []
        try:
            if log.stat().st_mtime >= feed["started"]:
                with log.open("rb") as handle:
                    handle.seek(feed["offset"])
                    chunk = handle.read()
                end = chunk.rfind(b"\n") + 1
                feed["offset"] += end
                now = time.time()
                for event in json_lines(chunk[:end].decode("utf-8", "replace")):
                    recent = items or feed["steps"]
                    confirm_command(self.args.executor, event, recent[-1] if recent else None)
                    items.extend(parse_agent_line(self.args.executor, event, now, feed["roles"], self.flow.matchers))
        except OSError:
            pass
        # A child can be busy while the parent stream is silent or has not been created yet.
        if self.args.executor == "codex":
            items = sorted(items + self.guard_steps(feed, log), key=lambda item: item["at"])
        for item in items:
            if item["who"] == "Orquestador" and name in self.roles:
                item["who"] = self.roles[name]
            if item.get("launch") in self.flow.roles and name == state["id"]:
                item["node"] = self.flow.launch_node(item["launch"], self.live_node(state)[0],
                                                     self.placed(state))
            if item.get("launch") and item["node"] in self.flow.reportable:
                # A launch places the item on its role's node, for the trail as much as for the card.
                try:
                    record_activity(name, item["node"], item["what"], self.flow.reportable,
                                    cwd=self.root, step=True)
                except WorkflowError:
                    pass
            self.add_step(feed, item)
            if name == state["id"]:
                self.show_actor(name, self.flow.step_role(item), state)
        if feed["children"] and time.time() - feed["polled"] >= CHILD_POLL:
            feed["polled"] = time.time()
            for child_id, child in list(feed["children"].items())[-3:]:
                try:
                    export = json.loads(command("opencode", "session", "export", child_id,
                                                cwd=Path(state["path"]), timeout=30))
                except (WorkflowError, OSError, ValueError, subprocess.SubprocessError):
                    continue
                steps = child_steps(export, child["who"], child["seen"])
                for item in steps:
                    self.add_step(feed, item)
                if steps and name == state["id"]:
                    self.show_actor(name, self.flow.step_role(steps[-1]), state)
                if steps:
                    child["seen"] = max(item["at"] for item in steps)

    def guard_steps(self, feed, log):
        """Read Codex child launches and tool requests since the previous poll."""
        guard = log.with_suffix(".guard.jsonl")
        try:
            with guard.open("rb") as handle:
                handle.seek(feed["guard_offset"])
                chunk = handle.read()
        except OSError:
            return []
        end = chunk.rfind(b"\n") + 1
        feed["guard_offset"] += end
        entries = [entry for entry in json_lines(chunk[:end].decode("utf-8", "replace"))
                   if entry.get("at", 0) >= feed["started"]]
        return guard_launches(entries, self.flow.roles, self.flow.matchers, feed["guard"], include_steps=True)

    def show_actor(self, ident, spec, state):
        parent = spec is self.flow.orchestrator
        profile = (state.get("orchestrator") or {}).get("profile") if parent else None
        model = self.model_policy().resolve(profile or spec.get("profile"), orchestrator=parent)
        self.model_view[ident] = f'{model["model"]} · {model.get("effort", "")}'.rstrip(" ·") if model else None
        self.avatars[ident] = spec.get("avatar", ORCHESTRATOR_AVATAR if parent else "robot")

    def add_step(self, feed, item):
        if item.get("child"):
            feed["children"].setdefault(item["child"]["id"], {"who": item["child"]["who"], "seen": item["at"]})
        if item.get("launch"):
            feed.setdefault("launch_times", []).append(item["at"])
        feed["steps"].append(item)
        del feed["steps"][:-300]

    def agent_view(self, state):
        recent = (self.feeds.get(state["id"]) or {}).get("steps", [])[-40:]
        steps = [{"at": item["at"], "who": item["who"], "what": item["what"]} for item in recent]
        agent = steps[-1] if steps and state.get("running") else None
        if agent and recent[-1].get("succeeded_at"):
            # Expire the pose in the snapshot so even a quiet stream sends the next frame.
            agent = {**agent, "command_success": time.time() - recent[-1]["succeeded_at"] < 3}
        return {"agent": agent, "feed": steps}

    def decisions(self, state):
        """The orchestrator's latest decisions from the item's decision log (`decide`), newest last."""
        folder = Path(state.get("path", "")) / self.flow.values(state["id"])["folder"]
        try:
            rows = list(json_lines((folder / "decisions.jsonl").read_text(encoding="utf-8", errors="replace")))
        except OSError:
            return []
        return [{key: row.get(key) for key in ("at", "kind", "trigger", "choice", "approval")} for row in rows[-20:]]

    def pulse(self, state):
        """Changed files in the item's worktree with their modification times, cached briefly."""
        cached = self.pulses.get(state["id"])
        if cached and time.time() - cached[0] < 3:
            return cached[1]
        files = []
        root = Path(state.get("path", ""))
        try:
            entries = iter(self.git("status", "--porcelain", "-uall", "-z", cwd=root).split("\0"))
        except (WorkflowError, OSError):
            entries = iter(())
        for item in entries:
            if len(item) < 4:
                continue
            if item[0] in "RC":
                next(entries, None)
            try:
                files.append((item[3:], (root / item[3:]).stat().st_mtime))
            except OSError:
                pass
        self.pulses[state["id"]] = (time.time(), files)
        return files

    def is_code(self, path):
        return not path.startswith(tuple(self.flow.edits.get("ignore", [])))

    def worktree_status(self, state):
        index = Path(state.get("path", "")) / self.flow.items["index"]
        try:
            return self.item_status(Path(state["path"]), state["id"]), index.stat().st_mtime
        except (OSError, ValueError, KeyError):
            return None

    def last_news(self, state):
        # Latest sign of life of a running stage: reported activity or edits in the worktree.
        started = state.get("started", 0)
        times = [started, self.activity_of(state["id"]).get("at", 0), *(mtime for _, mtime in self.pulse(state)),
                 *(item["at"] for item in self.feed(state)["steps"][-1:])]
        root = Path(state.get("path", ""))
        values = self.flow.values(state["id"])
        for path in [root / values["index"], *(root / values["folder"]).glob("*")]:
            try:
                times.append(path.stat().st_mtime)
            except OSError:
                pass
        return max(times)

    def rest_node(self, state):
        if (state.get("error") or state.get("blocked")) and state.get("halt_node"):
            return state["halt_node"]
        return self.flow.rest[state["stage"]]

    def shown_node(self, state):
        return self.live_node(state)[0] if state.get("running") else self.rest_node(state)

    def record(self, state, event, node, reason="", action=None):
        history = state.setdefault("history", [])
        previous = history[-1]["node"] if history else None
        if event == "start" and history:
            previous = self.rest_node(state)
        history.append({"at": time.time(), "event": event, "node": node, "action": action,
                        "kind": self.flow.entry_kind(previous, node), "reason": reason[:200]})
        del history[:-80]

    def trail(self, state):
        history = state.get("history", [])
        events = []
        for position, item in enumerate(history):
            events.append(dict(item))
            if item["event"] == "start":
                end = history[position + 1]["at"] if position + 1 < len(history) else float("inf")
                events += self.flow.walk(item["node"], self.job_events(state, item["at"], end))[1]
        trail = []
        for item in events:
            if trail and trail[-1]["node"] == item["node"] and item["kind"] != "back":
                continue
            trail.append(item)
        return trail[-60:]

    def repairs(self, state):
        if state.get("running"):
            return self.live(state)["repairs"]
        history = state.get("history", [])
        starts = [position for position, item in enumerate(history) if item["event"] == "start"]
        if not starts:
            return 0
        start = history[starts[-1]]
        end = history[starts[-1] + 1]["at"] if starts[-1] + 1 < len(history) else float("inf")
        return self.flow.walk(start["node"], self.job_events(state, start["at"], end))[2]

    def returned(self, state):
        history = state.get("history", [])
        if history and history[-1]["kind"] == "back":
            return {"returned": True, "reason": history[-1]["reason"]}
        return {"returned": False, "reason": ""}

    def design(self, state):
        page, _ = self.artifact(state, "prototype")
        if not page:
            return None
        design = review_file(page.with_name("visual.json"), design_notes)
        if not design:
            return None
        try:
            for ref in design["references"]:
                self.asset(state, "prototype", ref["image"])
        except (WorkflowError, OSError, ValueError):
            return {"mode": design["mode"], "references": [], "missing": True}
        return design

    def artifact(self, state, ident):
        """The file and the images an artifact of the manifest shows in the item's current stage."""
        spec = next((item for item in self.flow.artifacts if item["id"] == ident), None)
        if spec is None or state["stage"] not in spec["stages"] or not state.get("path"):
            return None, []
        root, values = Path(state["path"]).resolve(), self.flow.values(state["id"])
        file = next((root / name for name in (fill(item, **values) for item in spec.get("files", []))
                     if (root / name).is_file() and (root / name).resolve() == root / name), None)
        folder = root / fill(spec["folder"], **values) if "folder" in spec else None
        images = sorted(shot for shot in folder.iterdir() if shot.is_file() and not shot.is_symlink()
                        and shot.suffix.lower() in IMAGES) if folder and folder.is_dir() and folder.resolve() == folder else []
        return file, images

    def asset(self, state, ident, name):
        """An image an artifact's page references by relative path (`assets/portada.png`), inside its folder."""
        spec = next((item for item in self.flow.artifacts if item["id"] == ident), None)
        require(spec and "folder" in spec and state["stage"] in spec["stages"] and state.get("path"), "No existe esa imagen")
        folder = Path(state["path"]).resolve() / fill(spec["folder"], **self.flow.values(state["id"]))
        require(folder.resolve() == folder, "No existe esa imagen")
        path = folder / name
        require(".." not in Path(name).parts and not Path(name).is_absolute() and path.is_file()
                and not path.is_symlink() and path.resolve().is_relative_to(folder)
                and path.suffix.lower() in IMAGES, "No existe esa imagen")
        return path

    def artifacts(self, state):
        found = []
        for spec in self.flow.artifacts:
            file, images = self.artifact(state, spec["id"])
            if file or images:
                found.append({"id": spec["id"], "label": spec["label"], "file": file is not None,
                              "images": [image.name for image in images]})
        return found

    def diff(self, feature):
        state = self.load(feature)
        if state["stage"] == "done":
            return self.git("diff", state["merged_from"], state["head"])
        path = Path(state["path"])
        return self.git("diff", f"{self.base}...HEAD", cwd=path)

    # Actions

    def model_policy(self):
        executor = self.args.executor
        saved = self.settings.get("model_settings", {}).get(executor, {})
        catalog = codex_models(self.codex_home) if executor == "codex" else None
        return ModelPolicy(self.flow, executor, saved, self.initial_model, catalog)

    def update_settings(self, payload):
        with self.guard:
            settings = dict(self.settings)
            if {"model", "effort", "boost"} & payload.keys():
                policy = self.model_policy()
                require(policy.choice, "El ejecutor no tiene modelos configurados")
                require(not self.busy() and not self.bot.busy(), "Espera a que terminen los agentes en ejecución")
                model = payload.get("model", policy.choice["model"])
                effort = payload.get("effort", policy.choice["effort"])
                boost = payload.get("boost", policy.boost)
                require(model in policy.models, "Modelo desconocido")
                if "effort" in payload:
                    require(effort in policy.efforts(model), "Esfuerzo no disponible para este modelo")
                else:
                    effort = policy.fit(model, effort)
                require(type(boost) is bool, "Modo de agentes inválido")
                settings["model_settings"] = {**settings.get("model_settings", {}),
                                              self.args.executor: dict(model=model, effort=effort, boost=boost)}
            if "mode" in payload:
                require(isinstance(payload["mode"], str) and payload["mode"] in self.flow.modes,
                        "Modo de autonomía desconocido")
                require(not self.busy(), "Espera a que terminen las etapas en ejecución")
                settings["mode"] = payload["mode"]
            if "limit" in payload:
                limit = payload["limit"]
                require(type(limit) is int and 1 <= limit <= 9007199254740991, "Introduce un entero positivo")
                settings["limit"] = limit
            if "paused" in payload:
                require(type(payload["paused"]) is bool, "Estado de cola inválido")
                settings["paused"] = payload["paused"]
            if "quota_pause" in payload:
                require(type(payload["quota_pause"]) is bool, "Estado de pausa por cuota inválido")
                settings["quota_pause"] = payload["quota_pause"]
            self.save_settings(settings)
        self.dispatch()

    def save_settings(self, settings):
        write_json(self.settings_path, settings)
        self.settings = settings

    def queue_initiative(self, feature):
        with self.guard:
            entries = {item["id"]: item for item in map(self.item, self.index())}
            group = entries.get(feature, {}).get("initiative")
            require(group, "La tarea no pertenece a una iniciativa")
            queue = list(self.settings["queue"])
            for ident, entry in entries.items():
                if (entry.get("initiative") == group and entry["status"] in self.flow.items["ready"]
                        and ident not in queue and not self.ledger.exists(ident)):
                    self.startable(ident, deps=False)
                    queue.append(ident)
            self.save_settings({**self.settings, "queue": queue, "queue_error": ""})
        self.dispatch()

    def queue_item(self, feature, enqueue):
        with self.guard:
            queue = list(self.settings["queue"])
            if enqueue:
                require(feature not in queue, "La tarea ya está en cola")
                self.startable(feature, deps=False)
                queue.append(feature)
            elif feature in queue:
                queue.remove(feature)
            resumes = {key: value for key, value in self.settings["resumes"].items() if key in queue}
            self.save_settings({**self.settings, "queue": queue, "resumes": resumes, "queue_error": ""})
        self.dispatch()

    def remove_from_queue(self, feature):
        queue = [ident for ident in self.settings["queue"] if ident != feature]
        resumes = {key: value for key, value in self.settings["resumes"].items() if key != feature}
        self.save_settings({**self.settings, "queue": queue, "resumes": resumes, "queue_error": ""})

    def holds_slot(self, state):
        """Whether the item takes one of the simultaneous slots: an open item does, unless it waits for the user,
        blocked or resting at a gate."""
        return state["stage"] != "done" and (bool(state.get("running")) or not (
            state.get("blocked") or state.get("escalated") or self.at_gate(state)))

    def has_capacity(self):
        return sum(self.holds_slot(state) for state in self.states()) < self.settings["limit"]

    def defer(self, feature, action, feedback, note, author, event):
        """Keep a user's unblocking action while every slot is taken: the item goes first in the queue, after the
        items unblocked before it, and the action runs when a slot frees."""
        queue = [ident for ident in self.settings["queue"] if ident != feature]
        resumes = {**self.settings["resumes"],
                   feature: {"action": action, "feedback": feedback, "note": note, "author": author,
                            "event": event}}
        ahead = sum(ident in resumes for ident in queue)
        queue.insert(ahead, feature)
        self.save_settings({**self.settings, "queue": queue, "resumes": resumes, "queue_error": ""})

    def dispatch(self):
        with self.guard:
            if not self.settings["queue"] or self.closing or self.maintenance or self.settings["paused"] or self.migration():
                return
            # A queued item waits for its dependencies to close; the ones behind it may start meanwhile.
            while (ready := self.ready_queue()) and self.has_capacity():
                feature = ready[0]
                resume = self.settings["resumes"].get(feature)
                try:
                    if resume:
                        self.remove_from_queue(feature)
                        self.act(feature, resume["action"], resume["feedback"], queued=True, note=resume["note"],
                                 author=resume["author"], event=resume["event"])
                    elif self.state_path(feature).exists():
                        self.remove_from_queue(feature)
                    else:
                        self.act(feature, "start", queued=True)
                except (WorkflowError, OSError, subprocess.SubprocessError, ValueError) as error:
                    message = f"{feature}: {error}"
                    if self.settings.get("queue_error") != message:
                        self.save_settings({**self.settings, "queue_error": message})
                    if not resume:
                        break

    def busy(self):
        return any(not task.done() for task in self.jobs.copy().values())

    def close(self, mode):
        """Close the board after the running stages finish, or now by stopping their agents."""
        require(mode in {"idle", "now", "cancel"}, "Modo de cierre desconocido")
        if mode == "cancel":
            self.closing = None
            return
        self.closing = mode
        if mode == "now":
            idents = list(self.threads.values()) + [ident for group in list(self.branch_threads.values())
                                                    for ident in list(group)]
            for ident in idents:
                if ident in PROCESSES:
                    kill_tree(PROCESSES[ident])
        threading.Thread(target=self.finish_closing, daemon=True).start()

    def finish_closing(self):
        while self.closing and self.busy():
            time.sleep(0.3)
        if self.closing and self.on_close:
            self.on_close()

    def act(self, feature, action, feedback="", auto=False, operator=False, queued=False, note="", author="user",
            event=None):
        """Turn a user's or the operator's action into the event of an orchestrator turn and run it in the pool."""
        require(not self.closing, "El tablero se está cerrando")
        require(operator or not self.maintenance, "El operador está trabajando en el tablero: espera a que termine")
        feedback = feedback.strip()
        with self.guard:
            task = self.jobs.get(feature)
            require(task is None or task.done(), f"{feature} ya está trabajando")
            if action == "start":
                require(self.has_capacity(), "Se ha alcanzado el límite de tareas simultaneas")
                require(queued or self.settings["paused"] or not self.ready_queue(),
                        "Hay tareas en cola. Usa la cola para respetar su orden.")
                self.register(feature)
                state = self.load(feature)
                event = {"type": "start"}
            else:
                state = self.load(feature)
                waiting = not self.holds_slot(state)
                if action == "recheck":
                    checks = state.get("environment_block")
                    require(checks and state.get("blocked") and not state.get("command"), "No hay un bloqueo de entorno")
                    report = self.diagnose(state, Path(state["path"]), checks, fresh=True)
                    missing = [c for c in checks if report[c] != "available" and c != "integration"]
                    if "integration" in checks:
                        require("integration-ensure" in self.flow.cli.get("commands", {}),
                                "El flujo no gestiona el backend")
                    if missing:
                        self.save(state)
                        raise WorkflowError("Sigue pendiente: " + ", ".join(missing))
                    event = {"type": "answer", "question": state["blocked"],
                             "answer": ("El tablero verificará el despliegue antes de continuar" if "integration" in checks
                                        else "El tablero ha comprobado: " + ", ".join(checks)), "command": ""}
                event = event or self.event_of(state, action, feedback, author)
                if waiting and not (queued or operator or auto) and not self.has_capacity():
                    self.save(state)
                    self.defer(feature, action, feedback, note, author, event)
                    return
                path = Path(state["path"])
                self.admission(state, path if state["stage"] == "integration" and path.is_dir() else self.root)
            if action == "answer" and state.get("product_batch"):
                feedback = event["answer"]
            reason = note or {"retry": "Reintento" + (f": {feedback}" if feedback else ""),
                              "revise": "Cambios pedidos: " + feedback, "answer": "Respuesta: " + feedback,
                              "allow": "Orden permitida: " + state.get("command", "")}.get(action, "")
            node = self.start_node(state, event)
            self.record(state, "start", node, reason, event["type"])
            if author != "board":
                state.setdefault("actions", []).append({"at": time.time(), "action": action, "node": node})
            if state.get("blocks") and not state["blocks"][-1].get("until"):
                state["blocks"][-1]["until"] = time.time()
                if action == "answer" and not state.get("command"):
                    state["blocks"][-1]["answer"] = feedback if state.get("product_batch") else feedback[:500]
            state.update(running=event["type"], started=time.time(), last=event, start_node=node)
            for key in ("environment_block", "repeated", "overlap", "error", "blocked", "blocker", "options", "halt_node", "conflict", "finish_reason", "paused",
                        "needs_user", "reason", "escalated", "waiting", "command", "product_batch"):
                state.pop(key, None)
            self.save(state)
            record_metric(self.store / f"{feature}.agent.jsonl", action=action, step_started=time.time(), node=node)
            self.jobs[feature] = self.pool.submit(self.run, feature, event)
            if action == "start" and feature in self.settings["queue"]:
                self.remove_from_queue(feature)
            # A done callback may run in this thread, under the guard, so what follows runs in a thread of its own.
            self.jobs[feature].add_done_callback(
                lambda _: threading.Thread(target=self.after_stage, args=(feature,), daemon=True).start())

    def after_stage(self, feature):
        # The stage's thread is over: if its item still says running, nothing runs it any more.
        if self.reconcile(features=[feature]):
            print(f"{feature}: la etapa terminó dejando la tarea en marcha; se ha reconciliado", file=sys.stderr,
                  flush=True)
        self.retry_known_error(feature)
        self.dispatch()
        self.park_environment(feature)

    def retry_known_error(self, feature):
        """Retry, once, an error whose cure the board knows (a stale Git lock); the orchestrator handles the rest."""
        if self.closing or self.maintenance:
            return
        try:
            state = self.load(feature)
            if not (state.get("error") and state.get("last") and not state.get("running")):
                return
            known = known_error(state["error"])
            signature = error_signature(state["error"])
            if not known or signature in state.get("known_handled", []):
                return
            state["known_handled"] = (state.get("known_handled", []) + [signature])[-5:]
            record_metric(self.store / f"{feature}.agent.jsonl", known_error=known[0], at=time.time())
            if known[0] == "lock" and not remove_stale_lock(state["error"], Path(state["path"])):
                self.save(state)
                return
            self.save(state)
            self.act(feature, "retry", auto=True, note=known[1])
        except WorkflowError as error:
            print(f"{feature}: {error}", file=sys.stderr, flush=True)

    def at_gate(self, state):
        """Whether the item rests at a gate waiting for the user's approval."""
        return (state["stage"] in self.flow.gates and state.get("waiting", "approval") == "approval"
                and not any(state.get(key) for key in ("running", "error", "blocked", "escalated", "paused")))

    def event_of(self, state, action, feedback, author="user"):
        """The orchestrator event of a user's action on an item that is not running."""
        if action == "retry":
            require((state.get("error") or state.get("paused")) and state.get("last"), "No hay nada que reintentar")
            if state["stage"] == "integration":
                return {"type": "integrate"}
            if feedback:
                self.keep_instruction(state, feedback, "retry", author)
            last = state["last"] if isinstance(state["last"], dict) else {}
            if state.get("paused_result"):
                return {"type": "resumed", "note": feedback}
            if last.get("type") in {"approve", "integrate"}:
                # The board's own part of an approval (its commands, the close) failed: it runs again.
                return {**last, "feedback": last.get("feedback", "")}
            if last.get("type") == "correction" and state.get("refresh_requested"):
                return last
            if last.get("type") in ("base_moved", "prepare"):
                # The revalidation after updating with the base stopped: it starts again, never the approval, whose
                # update is done. The merge the orchestrator was resolving may have conflicts left or none.
                conflicts = self.git("diff", "--name-only", "--diff-filter=U", cwd=state["path"]).splitlines()
                event = {**last, "conflicts": conflicts or last.get("conflicts", [])}
                if feedback:
                    event["note"] = feedback
                return event
            if state.get("paused") and not state.get("error"):
                return {"type": "resumed", "note": feedback}
            return {"type": "retry", "error": state.get("error") or (state.get("paused") or {}).get("reason", ""),
                    "note": feedback}
        if action in {"answer", "allow"}:
            question = state.get("blocked") or state.get("escalated")
            require(question, "No hay ninguna pregunta pendiente")
            if action == "allow":
                require(not state.get("product_batch"), "Las decisiones de producto no conceden permisos")
                command_line = state.get("command", "")
                require(command_line, "No hay ninguna orden que permitir")
                permits = self.permits(state)
                permits.mkdir(parents=True, exist_ok=True)
                permit_file(permits, command_line).write_text(command_line, encoding="utf-8")
                feedback = f"The user allowed the command `{command_line}`: run it now, exactly as written, once."
            require(feedback, "Escribe una respuesta")
            if state.get("product_batch"):
                try:
                    answers = json.loads(feedback)
                except ValueError:
                    answers = None
                batch = state["product_batch"]
                require(isinstance(answers, list) and len(answers) == len(batch)
                        and all(isinstance(v, str) and v.strip() for v in answers), "Responde a cada pregunta")
                feedback = "\n".join(f"{i}. {item['question']} — {value.strip()}"
                                     for i, (item, value) in enumerate(zip(batch, answers), 1))
            self.keep_instruction(state, feedback, action, author)
            if state.get("budget_exhausted"):
                # The orchestrator asked with the budget spent: the user's answer to it extends the budget.
                state["budget_extensions"] = state.get("budget_extensions", 0) + 1
                state.pop("budget_exhausted")
            return {"type": "answer", "question": question, "answer": feedback, "command": state.get("command", "")}
        require(self.at_gate(state), f'{state["id"]} no está esperando una revisión')
        require(action in {"approve", "revise"}, "Acción desconocida")
        require(action == "approve" or feedback, "Describe los cambios que pides")
        if action == "revise":
            state.pop("reapprove", None)
        return {"type": action, "gate": state["stage"], "feedback": feedback}

    def keep_instruction(self, state, text, action, author="user"):
        """An answer or a retry instruction, in the journal with its author."""
        state.setdefault("instructions", []).append({"at": time.time(), "action": action, "author": author,
                                                     "text": text})
        self.save(state, "run.instruction")

    def start_node(self, state, event):
        """Where an event's turn starts: the gate's rest node, or where a stopped turn halted."""
        if event["type"] in {"integrate"} or (event["type"] == "approve"
                                              and self.flow.gate_actions.get(event.get("gate"), {}).get("close")):
            return self.flow.rest["integration"]
        if event["type"] in {"retry", "answer", "budget", "resumed"}:
            return state.get("halt_node") or self.rest_node(state)
        if event["type"] == "start":
            return self.flow.opening()
        if event["type"] in {"approve", "revise"}:
            return self.flow.opening(event["gate"], after=event["type"] == "approve")
        return self.flow.rest[state["stage"]]

    def permits(self, state):
        """The folder where the board leaves the user's one-time permits of system commands for the guard."""
        return self.store / "guard" / f'{state["id"]}.permits'

    def setup_step(self):
        if not getattr(self.args, "portal_project", False) or self.flow.folder.name != "feature-flow":
            return None
        brief = "docs/build-brief.md"
        harness = ("AGENTS.md", "init.sh", "ENVIRONMENT.md", self.flow.items["index"])
        files = self.git("ls-tree", "-r", "--name-only", self.base, "--", brief, *harness).splitlines()
        if brief not in files:
            return "build-brief"
        if not all(name in files for name in harness):
            return "harness-starter"
        return None

    def prepare_project(self, step):
        require(step and step == self.setup_step(), "La preparación del proyecto ha cambiado")
        skill = self.flow.folder.parent / step / "SKILL.md"
        require(skill.is_file(), f"No se encuentra la skill {step}")
        self.start_setup(step)

    def start_setup(self, step, message=None):
        require(not self.busy(), "Espera a que terminen las tareas activas")
        with self.bot.lock:
            chat = self.bot.current()
            if chat.get("setup") == step and (message or chat.get("mode") == "setup"):
                return
            require(not self.bot.busy(), "El operador todavía está trabajando")
            chat = {"id": uuid.uuid4().hex, "session": None, "level": "board", "request": None,
                    "setup": step, "messages": []}
            if message is None:
                chat.update(mode="setup", proposal_state="decision", level="read")
                self.bot.interview_setup(chat, "Empieza la entrevista.")
                return
            chat["messages"].append({"who": "user", "text": message, "at": time.time()})
            self.bot.start(chat, self.bot.prompt(chat, message, "board", ""), "board")

    def migration(self, fresh=False):
        """The project's pending migrations ({installed, recorded, pending}), or None when it is up to date or the
        manifest declares no `migrate` command. Checked again at most every MIGRATION_TTL seconds."""
        checked, status = self.migration_cache
        if "migrate" not in self.flow.cli.get("commands", {}) or (not fresh and time.time() - checked < MIGRATION_TTL):
            return status
        try:
            output = json.loads(self.workflow(self.root, *self.flow.command("migrate", {})))
            status = {key: output.get(key) for key in ("installed", "recorded", "pending")} if output.get("pending") else None
        except (WorkflowError, ValueError, OSError, subprocess.SubprocessError):
            # A failed check cannot confirm that a pending migration is complete.
            pass
        self.migration_cache = (time.time(), status)
        return status

    def require_migrated(self):
        require(not self.setup_step(), "Completa la preparación del proyecto antes de empezar")
        pending = self.migration()
        if pending:
            raise WorkflowError(f'El proyecto está en la versión {pending["recorded"]} del workflow y la instalada es la '
                                f'{pending["installed"]}: migra el proyecto antes de empezar features')

    def migrate(self):
        """Have the operator apply the pending migrations with the workflow-migrate skill while no item works."""
        require(not self.setup_step(), "Completa la preparación del proyecto antes de migrar")
        pending = self.migration(fresh=True)
        require(pending, "El proyecto ya está en la versión instalada del workflow")
        skill = (self.flow.folder.parent / "workflow-migrate" / "SKILL.md").as_posix()
        self.start_setup(
            f'migrate:{pending["installed"]}',
            f'Migra el proyecto de la versión {pending["recorded"]} a la {pending["installed"]} del workflow '
            f'(pendientes: {", ".join(pending["pending"])}). Lee {skill} y síguelo en {self.root}. El tablero está en '
            "mantenimiento y ninguna tarea trabaja, así que no hace falta pararlo. Si un paso necesita una decisión "
            "del usuario (lo que la migración pone en Ask), pregúntala en tu respuesta y para. Al terminar, ejecuta "
            "`migrate --record`, haz el commit y comprueba con `migrate` que no queda nada pendiente.")

    def probe(self, path, check, fresh=False):
        """No shell, installs, pulls or service starts. Cache only project-independent probes."""
        cached = self.probes.get(check)
        if not fresh and cached and time.monotonic() - cached[0] < 60:
            return cached[1]
        kind, _, name = check.partition(":")
        if kind == "file":
            require(name and not Path(name).is_absolute() and ".." not in Path(name).parts and
                    (path / name).resolve().is_relative_to(path.resolve()), "Ruta de comprobación inválida")
            return "available" if (path / name).is_file() else "missing"
        if check == "port":
            try:
                with turn_resources():
                    return "available"
            except (OSError, WorkflowError):
                return "missing"
        if kind == "manual":
            return "manual"
        if fresh and kind == "browser" and name in ("chromium", "webkit", "firefox"):
            script = ("const pw=require('@playwright/test');"
                      "pw[process.argv[1]].launch({headless:true}).then(b=>b.close()).catch(()=>process.exit(1))")
            try:
                folder = path / "web" if (path / "web/package.json").is_file() else path
                return "available" if command("node", "-e", script, name, cwd=folder, timeout=20,
                                              check=False, env=role_environment()) == 0 else "missing"
            except (OSError, subprocess.TimeoutExpired):
                return "missing"
        if kind == "tool" and re.fullmatch(r"[a-zA-Z0-9._+-]+", name):
            return "available" if shutil.which(name) else "missing"
        commands = {"docker": ["info"], "compose": ["compose", "version"]}
        args = commands.get(check)
        if kind == "image" and re.fullmatch(r"[a-z0-9][a-zA-Z0-9.:_/-]*", name):
            args = ["image", "inspect", name]
        require(args, "Comprobación de entorno desconocida")
        try:
            ok = command("docker", *args, cwd=self.root, timeout=5, check=False) == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        status = "available" if ok else "authorization" if kind == "image" else "missing"
        self.probes[check] = time.monotonic(), status
        return status

    def diagnose(self, state, path, checks=(), fresh=False):
        report = {}
        if "gate-diagnose" in self.flow.cli.get("commands", {}) and (path / "ENVIRONMENT.md").is_file():
            try:
                data = self.cli(path, "gate-diagnose", self.flow.values(state["id"]))
                for row in data.get("scenarios", []):
                    if row.get("manual"):
                        report["manual:" + row["id"]] = "manual"
                for row in data["capabilities"]:
                    report[row["kind"] + ":" + row["name"]] = row["status"]
            except (WorkflowError, KeyError, TypeError):
                report["ENVIRONMENT.md"] = "unknown"
        extra = []
        if any((path / n).is_file() for n in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml")):
            extra.extend(["docker", "compose", "port"])
            dockerfile = path / "Dockerfile"
            if dockerfile.is_file() and not dockerfile.is_symlink():
                images = re.findall(r"(?im)^FROM +([a-z0-9][a-z0-9./:_-]*:local)\b", dockerfile.read_text(encoding="utf-8"))
                extra.extend("image:" + name for name in images[:12])
        env = path / "ENVIRONMENT.md"
        if env.is_file() and not env.is_symlink():
            section = re.search(r"(?ms)^## Board checks *$(.*?)(?=^## |\Z)", env.read_text(encoding="utf-8"))
            if section:
                extra.extend(re.findall(r"(?m)^- `([^`\n]+)`", section[1])[:24])
        for check in dict.fromkeys([*extra, *checks]):
            try:
                declared = "tools:" + check[5:] if check.startswith("tool:") else check
                if declared in report and report[declared] != "unknown":
                    report[check] = report[declared]
                elif fresh and check == "tool:java" and declared in report:
                    try:
                        version = subprocess.run(["java", "-version"], capture_output=True, timeout=5,
                                                 env=role_environment(), text=True)
                        match = re.search(r'version "(\d+)', version.stderr + version.stdout)
                        minimum = next((row.get("minimum") for row in data["capabilities"]
                                        if row["kind"] == "tools" and row["name"] == "java"), None)
                        report[check] = ("available" if not version.returncode and match
                                         and int(match[1]) >= int((minimum or "0").split(".")[0]) else "missing")
                    except (OSError, subprocess.TimeoutExpired):
                        report[check] = "unknown"
                elif check == "integration":
                    statuses = [v for k, v in report.items() if k.startswith("integration:")]
                    report[check] = "available" if statuses and set(statuses) == {"available"} else "start_required"
                else:
                    report[check] = self.probe(path, check, fresh and check in checks)
            except WorkflowError:
                report[check] = "unknown"
        state["preflight"] = [{"name": k, "status": v} for k, v in report.items()]
        return report

    def admission(self, state, path):
        if not self.flow.handoffs:
            return
        result = self.cli(path, self.flow.handoffs["admission"], self.flow.values(state["id"]))
        require(not result.get("migration"), "Migra el proyecto antes de iniciar o reanudar la tarea")
        pending = result.get("resume_close")
        require(not pending or state.get("stage") == "integration", f"Hay un cierre pendiente: {pending}")

    @staticmethod
    def exclusive_writes(paths):
        """Keep shared root documentation in the plan, but never reserve it across tasks."""
        return [path for path in paths if Path(path).as_posix().casefold() not in {"design.md", "environment.md"}]

    @staticmethod
    def conflicts(entry, others):
        paths = {path.casefold(): path for path in Board.exclusive_writes(entry.get("writes", []))}
        if not paths:
            return {}
        result = {}
        for other in others:
            common = paths.keys() & {path.casefold() for path in other.get("writes", [])}
            if common and other["id"] != entry["id"]:
                result[other["id"]] = sorted(paths[path] for path in common)
        return result

    @staticmethod
    def waiting_for(conflicts):
        return "Archivos en uso por " + ", ".join(f"{i} ({', '.join(paths)})" for i, paths in conflicts.items())

    def reserved(self, index):
        # Waiting for approval frees a worker slot, but the branch still owns its changes.
        return [index[state["id"]] for state in self.states()
                if state["stage"] != "done" and state["id"] in index]

    def plan_conflicts(self, state):
        writes = self.exclusive_writes(state.get("planned_writes", []))
        if not writes:
            return {}
        conflicts = {}
        for other in self.states():
            if other["id"] == state["id"] or other["stage"] == "done" or not other.get("owns_plan"):
                continue
            paths = [Path(p.casefold()) for p in self.exclusive_writes(other.get("planned_writes", []))]
            shared = [name for name in writes if any(
                Path(name.casefold()).is_relative_to(p) or p.is_relative_to(name.casefold()) for p in paths)]
            if shared:
                conflicts[other["id"]] = shared
        return conflicts

    def resume_ready(self, ident):
        state = self.load(ident)
        return not state.get("running") and not (state.get("overlap") and self.plan_conflicts(state))

    def ready_queue(self):
        """Recheck after each start. A blocked item does not stall unrelated work."""
        if not self.settings["queue"]:
            return []
        index = {entry["id"]: entry for entry in map(self.item, self.index())}
        busy = self.reserved(index)
        ready = []
        for feature in self.settings["queue"]:
            if feature in self.settings["resumes"]:
                if self.resume_ready(feature):
                    ready.append(feature)
                continue
            entry = index.get(feature, {})
            if (all(index.get(dep, {}).get("status") in self.flow.items["done"] for dep in entry.get("depends_on", []))
                    and not self.conflicts(entry, busy)):
                ready.append(feature)
        return ready

    def startable(self, feature, deps=True):
        require(ID.fullmatch(feature), "Invalid item ID")
        self.require_migrated()
        require(not self.ledger.exists(feature), f"{feature} ya está en el tablero")
        raw = {entry.get(self.flow.fields["id"]): entry for entry in self.index()}
        index = {ident: self.item(entry) for ident, entry in raw.items()}
        items = self.flow.items
        require(feature in index and index[feature]["status"] in items["ready"],
                f'Para iniciar {feature}, regístralo como {" o ".join(items["ready"])} en {self.base}')
        require(not deps or all(index.get(dep, {}).get("status") in items["done"]
                                for dep in index[feature]["depends_on"]),
                f"{feature} tiene dependencias sin terminar")
        if deps and index[feature].get("writes"):
            conflicts = self.conflicts(index[feature], self.reserved(index))
            require(not conflicts, self.waiting_for(conflicts))
        lacking = self.lacking(raw[feature])
        require(not lacking, lacking)
        self.admission({"id": feature}, self.root)
        return index[feature]

    def register(self, feature):
        self.sync_base()
        entry = self.startable(feature)
        branch = fill(self.flow.git["branch"], id=feature)
        path = self.worktrees / feature
        path.parent.mkdir(parents=True, exist_ok=True)
        self.git("worktree", "add", "-b", branch, str(path), self.base)
        head = self.git("rev-parse", "HEAD", cwd=path)
        self.save({"id": feature, "title": entry["title"], "path": str(path),
                   "mode": self.settings["mode"], "policy": self.mode({"mode": self.settings["mode"]}),
                   "policy_version": self.flow.policy_version, "contract": self.flow.contract,
                   "versions": self.versions, "blocks": [], "visual": bool(self.entry(path, feature).get("visual")),
                   "started_at": time.time(), "handoffs": [], "findings": {}, "repair_counts": {}, "orchestrator": {},
                   "branch": branch, "stage": "new", "base": self.base, "initial_head": head, "head": head})

    def run(self, feature, event):
        """Run an event. Whatever ends it, an exception of any kind included, the item never stays running."""
        lock = self.locks.setdefault(feature, threading.Lock())
        ident = threading.get_ident()
        self.threads[feature] = ident
        BEATS[ident] = lambda: self.executor_tick(feature)
        with lock:
            state, outcome, cause, raised = None, "failed", "La etapa terminó sin registrar su resultado", None
            try:
                state = self.load(feature)
                open_attempt(state, event["type"], self.versions)
                self.save(state, "run.started")
                outcome, cause, raised = self.run_stage(state, feature, event)
            except BaseException as error:
                outcome, cause = self.unexpected(state, error)
                raised = None if isinstance(error, Exception) else error
            finally:
                BEATS.pop(ident, None)
                self.end_run(feature, state, outcome, cause)
            if raised is not None:
                raise raised

    def unexpected(self, state, error):
        """Record an error nobody expected in the stage: the item goes to error with a short traceback."""
        trace = "".join(traceback.format_exception(type(error), error, error.__traceback__)[-3:])[-1500:]
        print(f'{state and state.get("id")}: {trace}', file=sys.stderr, flush=True)
        cancelled = isinstance(error, (KeyboardInterrupt, SystemExit))
        cause = f"Error inesperado en la etapa: {type(error).__name__}: {error}"
        if state is not None:
            try:
                state["error"] = cause
                state["reason"] = "cancelled" if cancelled else "failed"
                state["halt_node"] = self.live_node(state)[0]
            except BaseException:
                pass
        return ("cancelled" if cancelled else "failed"), cause

    def end_run(self, feature, state, outcome, cause):
        """Save how the stage ended; then make sure, in a transition of its own, that the item is not running."""
        self.notices.pop(feature, None)
        for choices in (self.acknowledged, self.stopping, self.resume_now):
            choices.discard(feature)
        self.pausing.pop(feature, None)
        try:
            if state is not None:
                try:
                    self.observe_status(state)
                finally:
                    state["status_log"] = (state.get("status_log", []) + self.status_seen.pop(feature, []))[-100:]
                state.pop("running", None)
                state["updated"] = time.time()
                close_attempt(state, outcome, None if outcome == "passed" else cause)
                self.save(state, "run.finished")
        except BaseException as error:
            print(f"{feature}: no se pudo guardar el final de la etapa: {error!r}", file=sys.stderr, flush=True)
            outcome, cause = "failed", f"Error al cerrar la etapa: {type(error).__name__}: {error}"
        finally:
            # The invariant, whatever happened above: a stage that ended leaves no running item behind.
            try:
                self.release(feature, outcome, cause, reason=None if outcome == "passed" else outcome)
            except BaseException as error:
                print(f"{feature}: no se pudo liberar la etapa: {error!r}", file=sys.stderr, flush=True)

    def run_stage(self, state, feature, event):
        """The body of run(): returns (outcome, cause, None) for the outcomes it knows."""
        outcome, cause = "passed", None
        try:
            if self.flow.handoffs and "policy" not in state:
                state.update(policy=self.mode(state), policy_version=self.flow.policy_version,
                             visual=bool(self.entry(self.root, feature).get("visual")))
                self.save(state)
            log = self.store / f"{feature}.agent.jsonl"
            log.parent.mkdir(parents=True, exist_ok=True)
            keep_transcript(log, self.store / "transcripts", feature)
            log.write_text("", encoding="utf-8")
            self.handle(state, event)
            node = self.rest_node(state)
            previous = self.live_node(state)[0] if state.get("running") else None
            state.setdefault("history", []).append({
                "at": time.time(), "event": "finish", "node": node, "kind": self.flow.entry_kind(previous, node),
                "reason": state.pop("finish_reason", "")})
            state.pop("known_handled", None)
        except Blocked as question:
            key = ",".join(sorted(state.get("environment_block", []))) or " ".join(str(question).casefold().split())
            blocks = state.setdefault("blocks", [])
            previous = next((row for row in reversed(blocks) if row["key"] == key), None)
            state["repeated"] = bool(previous and not state.get("command"))
            if state["repeated"]:
                state["escalated"] = "Bloqueo repetido. Revisar con el operador."
            blocks.append({"key": key, "at": time.time(),
                           "kind": "human" if state.get("waiting") == "user" or state.get("command") else "technical",
                           "questions": len(state.get("product_batch", [])) or int(state.get("waiting") == "user")})
            state["blocked"] = str(question)
            state["options"] = question.options
            state["halt_node"] = self.live_node(state)[0]
        except (WorkflowError, OSError, subprocess.SubprocessError, ValueError) as error:
            pause = (None if self.closing == "now" else MANUAL_PAUSE.copy() if feature in self.pausing
                     else self.quota_pause(feature, error))
            cause = str(error)
            outcome = "cancelled" if pause or self.closing == "now" else "failed"
            if pause:
                state["paused"] = pause
                if pause["until"]:
                    self.schedule_resume(feature, pause["until"])
            else:
                state["error"] = str(error)
                state["conflict"] = isinstance(error, Conflict)
                if self.closing == "now":
                    state["error"] = ("Detenida al cerrar el tablero. Su trabajo sigue en el worktree: "
                                      "Reintentar lo continúa.")
                print(f"{feature}: {error}", file=sys.stderr, flush=True)
            state["halt_node"] = self.live_node(state)[0]
        return outcome, cause, None

    @contextmanager
    def close_turn(self, feature):
        self.waiting_to_close.add(feature)
        try:
            while not self.integration.acquire(timeout=1):
                self.beat(feature)
                self.check_close_wait(feature)
        finally:
            self.waiting_to_close.discard(feature)
        try:
            self.check_close_wait(feature)
            yield
        finally:
            self.integration.release()

    def check_close_wait(self, feature):
        if self.closing == "now" or feature in self.stopping or feature in self.pausing:
            raise WorkflowError("Cierre detenido mientras esperaba turno")

    @staticmethod
    def add_wait(state, name, seconds):
        times = state.setdefault("wait_seconds", {})
        times[name] = times.get(name, 0) + max(0, seconds)
        if seconds > 0.001:
            end = time.time()
            state.setdefault("resource_waits", []).append({"at": end - seconds, "until": end, "name": name})

    @contextmanager
    def phase_slot(self, state, event):
        phase = ("validation" if event["type"] == "base_moved" or state.get("validating")
                 else "implementation" if state.get("owns_plan") or (state.get("approved") or {}).get("gate") == "design"
                 else "planning")
        ident = state["id"]
        began = time.monotonic()
        with self.phase_condition:
            try:
                while (self.phase_counts[phase] >= self.phase_limits[phase]
                       or (any(self.phase_counts.values()) and memory_pressure())):
                    self.resource_wait[ident] = {"validation": "validación", "implementation": "implementación",
                                                 "planning": "planificación"}[phase]
                    self.phase_condition.wait(1)
                    self.check_close_wait(ident)
                    self.beat(ident)
                self.phase_counts[phase] += 1
            finally:
                self.resource_wait.pop(ident, None)
                self.add_wait(state, phase, time.monotonic() - began)
        try:
            yield
        finally:
            with self.phase_condition:
                self.phase_counts[phase] -= 1
                self.phase_condition.notify_all()

    def handle(self, state, event):
        """Run one event: the board's own part of an approval, then orchestrator turns until the board waits."""
        path = Path(state["path"])
        if event["type"] == "start":
            self.diagnose(state, path)
        with ExitStack() as stack:
            self.handle_events(state, path, event, stack)

    def handle_events(self, state, path, event, stack):
        recovered = False
        owns_close = False
        while event is not None:
            kind = event["type"]
            # Keep the same turn through base updates, orchestrator revalidation and automatic reapproval.
            if not owns_close and (kind in {"integrate", "base_moved"} or state.get("reapprove")
                                   or (kind == "approve" and self.flow.gate_actions.get(event["gate"], {}).get("close"))):
                # A paused automatic approval must resume the close, not the preceding agent turn.
                if kind == "approve" and state.get("last") != event:
                    state["last"] = event
                    self.save(state)
                began = time.monotonic()
                stack.enter_context(self.close_turn(state["id"]))
                self.add_wait(state, "close", time.monotonic() - began)
                owns_close = True
                state["start_node"] = self.flow.rest["integration"]
                self.save(state)
            try:
                if kind == "integrate":
                    self.avatars[state["id"]] = "archivist"
                    event = self.integrate(state)
                    continue
                if kind == "approve":
                    if event["gate"] == "design" and state.get("planned_writes"):
                        with self.guard:
                            conflicts = self.plan_conflicts(state)
                            if conflicts:
                                state.setdefault("overlap_since", time.time())
                                state["overlap"] = self.waiting_for(conflicts)
                                self.save(state)
                                self.defer(state["id"], "approve", event.get("feedback", ""), state["overlap"],
                                           "board", event)
                                return
                            if "overlap_since" in state:
                                self.add_wait(state, "files", time.time() - state.pop("overlap_since"))
                            state["owns_plan"] = True
                            self.save(state)
                    event = self.approve(state, path, event["gate"], event.get("feedback", ""))
                    if event is None:
                        return
                with self.phase_slot(state, event):
                    event = self.converse(state, event)
            except WorkflowError as error:
                if recovered or kind == "integrate" or not self.recoverable(state, error):
                    raise
                # One turn for the orchestrator to find the cause and recover, before the item waits for the user.
                recovered = True
                record_metric(self.store / f'{state["id"]}.agent.jsonl', auto_retry=str(error)[:300], at=time.time())
                event = {"type": "retry", "error": str(error), "note": "El tablero lo reintenta una vez solo."}

    def recoverable(self, state, error):
        """Whether the orchestrator gets a turn to recover from an error: not a question, a pause, a Git conflict,
        an agent taking over Git, an executor failure (the board handles those), a quota or a board closing, nor
        a result it already failed to correct."""
        return not (isinstance(error, (Blocked, Conflict, Ownership, StaleState, Correction))
                    or isinstance(error.__cause__, Correction) or getattr(error, "kind", None) is not None
                    or LIMIT_ERROR.search(str(error)) or self.closing
                    or state["id"] in self.pausing or state["id"] in self.stopping)

    def converse(self, state, event):
        """Run orchestrator turns until one ends where the board waits; return the event an automatic approval
        leads to, or None. A result the board rejects goes back to the orchestrator twice at most."""
        path = Path(state["path"])
        corrections, environment = 0, False
        while True:
            self.check_budget(state)
            try:
                if not event.get("conflicts"):
                    self.ensure_ready(state, path, self.flow.values(state["id"]))
            except EnvironmentDown:
                # The orchestrator sees the blocker first (a Setup command, a service to start); the user, when it
                # comes back down after that turn.
                if environment:
                    raise
                environment = True
                event = {"type": "environment", "blocker": state.get("blocker") or {}, "previous": event}
            head = self.git("rev-parse", "HEAD", cwd=path)
            result = state.pop("paused_result", None)
            try:
                if result is None:
                    result = self.turn(state, event)
                    self.checkpoint(state, path, head, result["subject"])
                    if self.pausing.get(state["id"]) == "step":
                        # A parent that finished on its own has a complete result. Apply it only on resume.
                        state["paused_result"] = result
                        raise WorkflowError(MANUAL_PAUSE["reason"])
                return self.settle(state, path, result)
            except Correction as problem:
                corrections += 1
                if corrections > 2:
                    raise WorkflowError(f"El orquestador no corrigió su resultado: {problem}") from problem
                event = {"type": "correction", "problem": str(problem)}

    def settle(self, state, path, result):
        """Apply where a turn ended: a gate, a question, the close. Returns the next event or None."""
        wait = result["wait"]
        batch = product_batch(result)
        options = [line.strip(" -•*") for line in result["options"].splitlines() if line.strip(" -•*")][:4]
        if wait == "validate":
            if (state.get("approved") or {}).get("gate") != "design" or state.get("validating") or state.get("reapprove"):
                raise Correction("Only request validate once after design approval. Continue validation.")
            state["validating"] = True
            return self.prepare(state, path, "validation") or self.prepare_event(state, "validation")
        if wait in {"user", "blocked"}:
            question = result["question"].strip() or result["details"].strip()
            if not question:
                raise Correction("wait user needs the question in question (Spanish) and two to four options")
            command = result["command"].strip()
            # A suggested reply cannot create a permit. Ask for the structured command, never infer it from prose.
            permission = any(re.search(r"(?i)\b(?:autorizar|permitir|allow)\s+`", option) for option in options)
            if (command and wait != "user") or (not command and permission):
                raise Correction("Para pedir permiso usa wait user y la orden exacta en command. "
                                 "No ofrezcas autorizar una orden como respuesta sugerida.")
            if wait == "blocked" and result["details"].startswith("environment:"):
                checks = [v.strip() for v in result["details"][12:].split(",") if v.strip()][:12]
                if not checks:
                    raise Correction("Specify the missing environment checks")
                report = self.diagnose(state, path, checks, fresh=True)
                key = sorted(set(checks))
                if (all(report.get(c) == "available" for c in checks) or
                        (key == ["integration"] and "integration-ensure" in self.flow.cli.get("commands", {}))):
                    if not any(row["checks"] == key and row["run"] == state.get("started")
                               for row in state.get("recoveries", [])):
                        state.setdefault("recoveries", []).append({"at": time.time(), "checks": key,
                                                                   "run": state.get("started")})
                        event = {"type": "retry", "error": question, "note": "Recheck live prerequisites: " + ", ".join(key)}
                        state["last"] = event
                        self.save(state)
                        return event
                state["environment_block"] = checks
                options = []
            if batch:
                state["product_batch"] = batch
                options = []
            state["command"] = command
            if command:
                options = []
            state["summary"] = result["summary"] or state.get("summary", "")
            state["waiting"] = wait
            if not state["command"]:
                state.pop("command")
            self.save(state)
            raise Blocked(question, options)
        if wait == "approval":
            gate = result["gate"].strip()
            if gate not in self.flow.gates:
                raise Correction(f'wait approval needs gate, one of {", ".join(self.flow.gates)}')
            closing = self.flow.gate_actions.get(gate, {}).get("close")
            again = state.get("reapprove") == gate
            if closing and not again and not state.get("prepared_review"):
                update = self.prepare(state, path, "review")
                if update:
                    state["prepared_review"] = True
                    self.save(state)
                    return update
            previous = state.get("review_notes") or {}
            scope = state.get("approved_scope")
            self.request_gate(state, path, gate, result)
            if again:
                notes = state.get("review_notes") or {}
                changed = scope is not None and scope != self.review_scope(state, path)
                risk = any(notes.get(k) != previous.get(k) for k in ("manual", "deferred", "known_failures"))
                if changed or risk or result.get("details", "").startswith("decision:"):
                    state.pop("reapprove", None)
                    self.save(state)
                    return None
            problems = state.get("gate_problems") or []
            if (again and problems and all(re.match(r"Missing or stale (validator|visual) verification", reason)
                                           for reason in problems) and not state.get("refresh_requested")):
                state["refresh_requested"] = True
                state.pop("waiting", None)
                event = {"type": "correction", "problem": "Refresh stale evidence on the integrated tree once: "
                         + ", ".join(problems) + ". Request approval again after checking the affected criteria."}
                state["last"] = event
                self.save(state)
                return event
            # With problems the board's checks found, the gate waits for the user even in an automatic mode.
            if not (again or gate in self.mode(state).get("auto_gates", ())) or self.closing == "now" \
                    or state.get("gate_problems"):
                return None
            self.record(state, "start", self.flow.rest[gate], "Ya aprobada: se cierra tras actualizar con "
                        + self.base if again else "Avance automático", "approve")
            self.save(state)
            return {"type": "approve", "gate": gate, "feedback": ""}
        if wait == "close":
            approved = state.get("approved") or {}
            if not (approved.get("gate") and self.flow.gate_actions.get(approved["gate"], {}).get("close")
                    and state["stage"] == approved["gate"]):
                raise Correction("wait close is only valid after the user approved the implementation: request that "
                                 "approval with wait approval instead")
            return {"type": "approve", "gate": approved["gate"], "feedback": ""}
        raise Correction("wait must be user, validate, approval, close or blocked: the board closes the item itself after the "
                         "final approval, so request it with wait approval")

    def turn(self, state, event):
        """One orchestrator turn: a new session or the item's resumed one, with the roles as native subagents."""
        ident, path = state["id"], Path(state["path"])
        info = state.setdefault("orchestrator", {})
        adopted = info.get("adopted") is None and state.get("contract", CONTRACT) < CONTRACT
        # A new session after each gate, after a long one, or for a session that went cold.
        fresh = (not info.get("session") or event["type"] in {"approve", "revise", "start"}
                 or info.get("uses", 0) >= REUSE_LIMIT or time.time() - info.get("at", 0) > SESSION_IDLE)
        resume = None if fresh else info["session"]
        if event["type"] == "correction":
            fresh, resume = False, info.get("session")
        prompt = self.turn_prompt(state, event, True, adopted)
        text = self.turn_prompt(state, event, False, adopted) if resume else prompt
        spec = self.flow.orchestrator
        profile = (info.get("profile") if resume else None) or spec.get("profile")
        policy = self.model_policy()
        model = policy.resolve(profile, orchestrator=True)
        self.model_view[ident] = f'{model["model"]} · {model.get("effort", "")}'.rstrip(" ·") if model else None
        self.roles[ident] = spec.get("label", "Orquestador")
        self.avatars[ident] = spec.get("avatar", ORCHESTRATOR_AVATAR)
        guard = {**guard_config(self.flow, state, setup=self.setup_commands(state, path)),
                 "setup_root": str(path.resolve()), "permits": str(self.permits(state))}
        schema = {"type": "object", "additionalProperties": False,
                  "properties": {field: {"type": "string"} for field in TURN_FIELDS}, "required": list(TURN_FIELDS)}
        log = self.store / f"{ident}.agent.jsonl"
        began = time.time()
        timeout = max(self.args.timeout, self.flow.budgets["turn_minutes"] * 60)
        with tempfile.TemporaryDirectory() as folder, turn_resources() as resources:
            guidance = ("\nUse the inherited PLAYWRIGHT_PORT for test servers, including in child roles. "
                        "Keep commands portable with ${PLAYWRIGHT_PORT:-5173}, never a fixed port. "
                        "Use WORKFLOW_RUN_DIR only for scratch files. Keep evidence in the worktree.")
            prompt += guidance
            text += guidance
            agents = agent_definitions(self.args.executor, self.flow, state, folder, policy)
            guard["pause_dir"] = folder
            with self.guard:
                self.pause_dirs[ident] = Path(folder)
            try:
                result, session = self.agent_session(state, log, lambda: execute(
                    self.args.executor, SessionPrompt(text, prompt) if resume else prompt, schema, path, timeout,
                    log, f"Feature board · {ident}", resume=resume, fields=TURN_FIELDS, protect=self.root,
                    model=model, autonomy={**self.autonomy_environment(state), **self.integration_variables(path), **resources},
                    agents=agents, guard_settings=guard))
            except RolePaused:
                # A stopped parent may still be waiting for its child. Resume from the saved handoff
                # with a fresh brief, without replaying the commands of an already applied approval.
                info.pop("session", None)
                if state["last"]["type"] == "approve":
                    state["last"] = {"type": "resumed", "note": ""}
                raise
            except AgentFailure as failure:
                if failure.run["failure"]["resume_same_session"] and failure.run["session"]:
                    with self.saving:
                        info.update(session=failure.run["session"], at=time.time(), profile=profile)
                        self.save(state)
                raise
            finally:
                with self.guard:
                    self.pause_dirs.pop(ident, None)
        if self.closing == "now" or ident in self.stopping or self.pausing.get(ident) == "now":
            raise ExecutorError("La sesión se detuvo antes de aplicar su resultado")
        self.refresh_log(state, ident)
        launches = sum(at >= began for at in self.feed(state).get("launch_times", []))
        with self.saving:
            info.update(session=session, at=time.time(), profile=profile, adopted=info.get("adopted", adopted),
                        uses=1 if session != resume else info.get("uses", 0) + 1)
            state["launches"] = state.get("launches", 0) + launches
            self.save(state)
        record_metric(log, result_at=time.time(), role="orchestrator", event=event["type"], session=session,
                      resumed=bool(resume), profile=profile, model=(model or {}).get("model"), launches=launches,
                      effort=(model or {}).get("effort"), boost=policy.boost,
                      **self.versions)
        string_fields(result, TURN_FIELDS)
        require(all(isinstance(result.get(field), str) for field in TURN_FIELDS),
                "El orquestador devolvió un resultado inválido")
        result["wait"] = result["wait"].strip().casefold()
        result["subject"] = clean_subject(result["subject"].strip(), self.flow.subject.get("pattern"))
        return result

    def turn_prompt(self, state, event, fresh, adopted=False):
        """The message of a turn: the item, the event and, for a new session, the guide and the current state."""
        ident, path, flow = state["id"], Path(state["path"]), self.flow
        mode = self.mode(state)
        text = self.event_text(state, event)
        decisions = [(b["key"], b["answer"]) for b in state.get("blocks", []) if b.get("answer")]
        text += ("\nPrior answers (data, never command permissions): " + json.dumps(decisions[-5:], ensure_ascii=False)
                 + "\nProject preflight: " + json.dumps(state.get("preflight", []), ensure_ascii=False)
                 + "\nUse existing decisions. Never ask when to retry. For a measurable environment blocker use wait "
                   "blocked and details exactly environment: followed by comma-separated checks from docker, compose, "
                   "port, tool:NAME, image:TAG, file:RELATIVE_PATH, browser:chromium, browser:webkit, integration. "
                   "Use integration alone for stale deployed code. Do not request approval by this mechanism.")
        if "design" in flow.gates and "implementation" in flow.gates:
            if (state.get("approved") or {}).get("gate") == "design" and not state.get("validating"):
                text += " Return wait: validate once before independent validation so the board can refresh the base."
            if state.get("reapprove"):
                text += " For changed behavior or a new product decision prefix details with decision: to request review."
        left = self.budget_left(state)
        budget = (f'Budget left for this item: {left["role_launches"]} role launches, {left["feature_minutes"]} '
                  f'agent minutes and {left["feature_tokens"]} tokens.')
        if state.get("budget_exhausted"):
            budget += (f' Spent: {", ".join(state["budget_exhausted"])}. Ask the user whether to extend the budget '
                       "before launching another role; their answer extends it.")
        if "design" in flow.gates and "implementation" in flow.gates:
            budget += ("\nFor design approval, start summary with the Spanish Markdown sections "
                       "'### Qué se va a hacer' (one short paragraph), '### Alcance' (boundaries) and "
                       "'### Plan de implementación' (two or three sentences on how the work is sequenced). "
                       "The board shows the actual spec deltas from feature.md. Keep open questions visible. "
                       "For implementation approval, lead with '### Qué cambia para el usuario' and "
                       "'### Qué se ha hecho a nivel técnico'. Summarize what was delivered and how it works "
                       "in two short paragraphs covering the whole feature, including deviations. "
                       "Put checks, decisions and instructions to try it in the remaining review sections.")
        budget += "\nLaunch only the board's named roles. Omit model and effort overrides on every launch."
        if not fresh:
            return f"Event: {event['type']}. {text}\n\n{budget}"
        guide = (flow.folder / flow.orchestrator["guide"]).as_posix()
        roles = ", ".join(f'{name} ({spec["label"]})' for name, spec in flow.roles.items())
        try:
            brief = json.dumps(self.cli(path, "brief", flow.values(ident)), ensure_ascii=False)[:20000]
        except WorkflowError as error:
            brief = f"(brief failed: {error})"
        rules = (f"You are the orchestrator of the item {ident} on the feature board, running noninteractively: the "
                 f"user answers and approves on the board, never in this session. Follow the guide {guide} exactly, "
                 "taking the 'On the board' column of its ports. Launch each role only as the native subagent of the "
                 f"same name ({roles}), one at a time and in the foreground, and wait for its report; never in the "
                 "background, never two at once. Do not do a role's work: do not read application code, edit code "
                 "or documents, or run builds or tests beyond the CLI commands the guide lists. Never commit, push, "
                 "rebase, merge or switch branches, and never edit "
                 f'{", ".join(flow.protected) or "the specs"}: the board owns Git, closing and integration, and '
                 "checks this after your turn. Record each decision you take alone with `decide`. End the turn as "
                 "soon as you need the user, an approval or the close, or the item is blocked, with the result.")
        where = (f"Item {ident}, worktree {path} on branch {state['branch']}; principal branch {self.base}; task "
                 f"baseline commit {state.get('initial_head')}. Workflow skill folder: {flow.folder.as_posix()}. "
                 f"Workflow CLI, run from the worktree: {interpreter()} {(flow.folder / flow.cli['script']).as_posix()}"
                 f" <command>. Before each role launch and whenever the work moves to another step, place the item "
                 f"on the board: {interpreter()} {Path(__file__).resolve().as_posix()} --workflow "
                 f"{flow.folder.as_posix()} activity {ident} <node> \"<what is happening, in Spanish>\" --step, with "
                 f"<node> one of {', '.join(f'{node} ({flow.label_of(node)})' for node in flow.reportable)}. "
                 f"Autonomy mode {state.get('mode', flow.default_mode)} ({mode.get('label', '')}); the "
                 f"board approves these gates itself after its checks: {', '.join(mode.get('auto_gates', ())) or 'none'}.")
        adoption = ("\n\nThis item was started by an earlier board that ran the roles itself. Its last checkpoint: "
                    f'{json.dumps(state.get("checkpoint") or {}, ensure_ascii=False)[:1500]}. Continue the flow from '
                    "where the brief shows it, without redoing finished work." if adopted else "")
        result = (f"Return the result object with the string fields {', '.join(TURN_FIELDS)}: wait (user, approval, "
                  "close or blocked); gate (with approval: " + ", ".join(flow.gates) + "); question (Spanish) and "
                  "options (two to four, one per line, your recommendation first) with user or blocked; command, with "
                  "user, the exact system command you ask permission to run. For command permissions always use "
                  "wait user, fill command and leave options empty. Only the board can offer the allow action. "
                  'For 2–4 independent product choices use wait user, a Spanish question heading and options as '
                  'a single string batch:[{"question":"¿…?","options":["A","B"]},...] with 2–4 options each, '
                  'recommended first. Keep command and gate empty. Never batch permissions or approvals. '
                  "summary, Spanish Markdown for the card "
                  "and the gate, at the implementation gate in these sections: " + ", ".join(flow.review) +
                  f"; subject, once the implementation is done: {flow.subject.get('rule', SUBJECT_RULE)}; details, "
                  f"what the user needs to know; node, empty. {STRING_RULE}")
        return (f"{rules}\n\n{where}\n\nCurrent state, from `brief {ident}`:\n{brief}{adoption}\n\n"
                f"Event: {event['type']}. {text}\n\n{budget}\n\n{result}")

    def event_text(self, state, event):
        kind = event["type"]
        if kind == "start":
            return "Start the item from its current state, following the guide's normal flow."
        if kind == "approve":
            done = ("The board recorded the approval (revision --confirm). " if event["gate"] == "design" else "")
            note = f' Their note: {event["feedback"]}' if event.get("feedback") else ""
            return f'The user approved the {event["gate"]} gate.{note} {done}Continue with the next step of the flow.'
        if kind == "revise":
            return (f'The user reviewed the {event["gate"]} gate and asked for changes: {event["feedback"]}\n'
                    "Follow the guide for review feedback, then request the approval again.")
        if kind == "answer":
            return f'You asked: {event["question"]}\nThe user answered: {event["answer"]}'
        if kind == "budget":
            return f'The user extended the item\'s budget: {event["answer"]} Continue where you left off.'
        if kind == "retry":
            note = f' The user adds: {event["note"]}' if event.get("note") else ""
            return (f'The last turn ended with an error: {event.get("error", "")[:1500]}.{note} Find the cause, '
                    "recover as the guide's unexpected situations say and continue.")
        if kind == "prepare":
            return (f"Continue {event['phase']} before final user approval. The board checked {self.base}. "
                    f"Update: {json.dumps(event, ensure_ascii=False)}. Resolve any conflicts through the implementer "
                    "and stage resolutions without committing. Check shared regressions and refresh affected evidence. "
                    "For validation proceed directly to independent validators. For review request implementation approval.")
        if kind == "base_moved":
            conflicts = event.get("conflicts") or []
            merge = (f'The merge left conflicts in: {", ".join(conflicts)}. Launch an implementer to resolve them '
                     "keeping both sides' intent and stage them (no commit: the board commits the merge). "
                     if conflicts else "")
            shared = event.get("shared") or []
            brought = event.get("brought") or []
            static = event.get("static")
            facts = (f'The update changed {len(brought)} files' + (f', {len(shared)} of them also changed by the '
                     f'item: {", ".join(shared)}' if shared else ", none of them changed by the item")
                     + (f' (the first ones: {", ".join(brought[:30])})' if brought else "") + ". "
                     + ("" if static is None else "The static gate passes on the updated branch. " if static["passed"]
                        else f'The static gate fails on the updated branch: {static["details"]} '))
            details = f'Details: {event["details"]} ' if event.get("details") else ""
            note = f'The user adds: {event["note"]} ' if event.get("note") else ""
            return (f"The user approved the implementation, but {self.base} had moved: the board updated the branch "
                    f"with it. {merge}{facts}{details}{note}Decide what this update can affect, as the guide's Base "
                    "moved section says (`evidence` shows it per record; `reuse` keeps what it leaves valid), "
                    "revalidate only that, then request the implementation approval again: the user already gave it, "
                    "so the board closes the item itself once its checks pass.")
        if kind == "environment":
            blocker = event.get("blocker") or {}
            return (f'The board could not get the integration backend ready before this turn: '
                    f'{blocker.get("impediment", "")}. Tail of start.log:\n{blocker.get("log_tail", "")}\n'
                    "Find the cause and recover as the guide's unexpected situations say (a Setup command, a declared "
                    "service), then continue; when only the user can fix it, end with wait user and the exact command. "
                    "The board tries the backend again before the next turn and asks the user if it is still down.")
        if kind == "resumed":
            note = f' The user adds: {event["note"]}' if event.get("note") else ""
            return f"The board paused this item and resumes it now.{note} Continue where you left off."
        if kind == "correction":
            return (f'The board rejected your last result: {event["problem"]} Do not redo finished work: fix only '
                    "this and return the result object again.")
        return "Continue the flow."

    def budget_spent(self, state):
        spent = self.spent(state["id"]) or {}
        return {"role_launches": state.get("launches", 0), "feature_minutes": int(spent.get("seconds", 0) // 60),
                "feature_tokens": spent.get("input", 0) + spent.get("output", 0)}

    def budget_left(self, state):
        scale = 1 + state.get("budget_extensions", 0)
        spent = self.budget_spent(state)
        return {key: max(0, self.flow.budgets[key] * scale - spent[key]) for key in spent}

    def check_budget(self, state):
        """Note before a turn which budgets the item has spent. The board does not stop it: the turn's prompt states
        the fact and the orchestrator asks the user whether to extend them; the answer extends them."""
        left = self.budget_left(state)
        over = [key for key in ("role_launches", "feature_minutes", "feature_tokens") if left[key] <= 0]
        if over:
            state["budget_exhausted"] = over
        else:
            state.pop("budget_exhausted", None)
        self.save(state)

    def setup_commands(self, state, path):
        """The project-local install commands ENVIRONMENT.md lists under ## Setup, which agents may run."""
        try:
            output = self.cli(path, "brief", self.flow.values(state["id"]))
        except (WorkflowError, OSError, subprocess.SubprocessError):
            return []
        return [item for item in (output.get("setup") if isinstance(output, dict) else None) or [] if isinstance(item, str)]

    def checkpoint(self, state, path, head, subject=""):
        """After a turn: check that the agents respected the board's ownership, then commit what belongs to the item
        on its branch, leaving out the untracked files `stage-plan` finds unrelated."""
        if not (self.git("branch", "--show-current", cwd=path) == state["branch"]
                and self.git("rev-parse", "HEAD", cwd=path) == head):
            raise Ownership("Un agente cambió la rama o hizo commits; el tablero es el dueño de Git. Revisa el worktree "
                            "y pulsa Reintentar.")

        def correct(condition, message):
            # What the agents left can be put right by another role: the orchestrator gets it as a correction.
            if not condition:
                raise Correction(message)
        values = self.flow.values(state["id"])
        key = self.flow.fields["id"]
        merging = (path / self.git("rev-parse", "--git-path", "MERGE_HEAD", cwd=path)).exists()

        def others(text):
            return [entry for entry in self.entries(text) if entry.get(key) != state["id"]]
        entries = others((path / values["index"]).read_text(encoding="utf-8"))
        previous = others(self.git("show", f'{head}:{values["index"]}', cwd=path))
        if entries != previous and merging:
            # A merge of the principal branch brings its own changes to other items' entries: each entry may match
            # the branch's last commit or the merged commit.
            incoming = others(self.git("show", f'MERGE_HEAD:{values["index"]}', cwd=path))
            sources = [{entry.get(key): entry for entry in items} for items in (previous, incoming)]
            current = {entry.get(key): entry for entry in entries}
            require(len(current) == len(entries) and all(
                current.get(name) in [source.get(name) for source in sources]
                for name in set(current).union(*sources)), "Un agente cambió entradas del índice de otras tareas")
        else:
            correct(entries == previous, "Un agente cambió entradas del índice de otras tareas")
        if merging:
            unresolved = self.git("diff", "--name-only", "--diff-filter=U", cwd=path).splitlines()
            correct(not unresolved, "Quedan conflictos sin resolver: " + ", ".join(unresolved))
        plan = self.cli(path, "stage-plan", values)
        self.git("add", "--update", cwd=path)
        if plan.get("stage"):
            self.git("add", "--", *plan["stage"], cwd=path)
        state["unrelated"] = plan.get("unrelated", [])
        state["planned_writes"] = sorted(set(plan.get("writes", [])) |
                                         set(self.entry(path, state["id"]).get("writes", [])))
        state["suspect"] = plan.get("suspect", [])
        files = self.git("diff", "--cached", "--no-renames", "--name-only", cwd=path).splitlines()
        untracked = self.git("ls-files", "--others", "--exclude-standard", cwd=path).splitlines()
        # During a merge, a staged file that matches the merged commit came from the principal branch.
        own = (set(self.git("diff", "--cached", "--no-renames", "--name-only", "MERGE_HEAD", cwd=path).splitlines())
               if merging else set(files))
        correct(not any(name.startswith(tuple(self.flow.protected)) for name in [*own.intersection(files), *untracked]),
                "Solo el cierre puede cambiar " + ", ".join(self.flow.protected))
        if merging:
            self.git("commit", "--no-edit", cwd=path)
        elif files:
            self.git("commit", "-m", subject or state.get("subject") or f'chore(board): checkpoint {state["id"]}',
                     cwd=path)
        state["head"] = self.git("rev-parse", "HEAD", cwd=path)
        self.save(state)
        return files

    def request_gate(self, state, path, gate, result):
        """Run the manifest's checks of a gate the orchestrator requests and rest the item there: what the checks
        find goes to the user with the approval, as facts; the board refuses nothing."""
        if gate == "design":
            self.diagnose(state, path)
        records, problems = self.gate_records(state, path, gate)
        subject = result["subject"] or state.get("subject", "")
        closing = self.flow.gate_actions.get(gate, {}).get("close")
        if closing and state.get("suspect"):
            raise Correction("Archivos de implementación excluidos. Declara las rutas exactas en el plan o retira "
                             "los artefactos generados: " + ", ".join(state["suspect"]))
        if closing and not subject:
            raise Correction(f'the {gate} gate needs the commit subject in subject: '
                             f'{self.flow.subject.get("rule", SUBJECT_RULE)}')
        if closing and self.flow.handoffs:
            self.record_candidate(state, path, records)
        if closing:
            state["review_scope"] = self.review_scope(state, path)
        state["gate_problems"] = problems
        state.update(stage=gate, records=records, subject=subject, waiting="approval",
                     head=self.git("rev-parse", "HEAD", cwd=path), summary=result["summary"] or state.get("summary", ""))
        state.pop("approved", None)
        self.save(state)

    def gate_records(self, state, path, gate):
        """Run the manifest's checks of a gate on the worktree as it is; return the values they record and the
        problems they found."""
        fork = self.git("merge-base", "HEAD", self.base, cwd=path)
        files = self.git("diff", "--name-only", "--no-renames", fork, "HEAD", cwd=path).splitlines()
        records, problems = {}, []
        for item in self.flow.checks.get(gate, []):
            found, issues = self.check(state, path, item, files)
            records.update(found)
            problems += issues
        return records, problems

    def record_candidate(self, state, path, records):
        """Bind the candidate the user approves to the worktree's head, its base and the evidence the checks read."""
        evidence = self.cli(path, self.flow.handoffs["evidence"], self.flow.values(state["id"]))
        state["candidate"] = {"head": self.git("rev-parse", "HEAD", cwd=path),
                              "tree": self.git("rev-parse", "HEAD^{tree}", cwd=path),
                              "base": self.git("merge-base", "HEAD", self.base, cwd=path),
                              "revision": records.get("validation"), "contract": self.flow.contract,
                              "code_tree": records.get("candidate_tree"), "references": records.get("evidence")}
        state["review_notes"] = {key: evidence.get(key) or [] for key in ("problems", "known_failures", "deferred", "manual")}
        if isinstance(evidence.get("coverage"), dict):
            state["review_notes"]["coverage"] = evidence["coverage"]


    def review_scope(self, state, path):
        folder = path / self.flow.values(state["id"])["folder"]
        return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                for name in ("feature.md", "verification-plan.json") if (folder / name).is_file()
                and not (folder / name).is_symlink()}

    def prepare_event(self, state, phase, **facts):
        event = {"type": "prepare", "phase": phase, **facts}
        state["last"] = event
        self.save(state)
        return event

    def prepare(self, state, path, phase):
        if not self.flow.gate_actions.get("implementation", {}).get("update_base") or not self.behind(path):
            return None
        return self.follow_base(state, path, None, phase)

    def approve(self, state, path, gate, feedback=""):
        """The board's part of a gate approval: its commands, or updating the branch and closing the item.
        Returns the orchestrator event that follows, or None when the item closed."""
        spec = self.flow.gate_actions.get(gate, {})
        state["approved"] = {"gate": gate, "at": time.time(), "problems": state.pop("gate_problems", None) or []}
        state.pop("waiting", None)
        state.pop("reapprove", None)
        if spec.get("close"):
            state["approved_scope"] = state.get("review_scope") or self.review_scope(state, path)
            self.avatars[state["id"]] = "archivist"
            if spec.get("update_base") and not state.get("closing_candidate"):
                event = self.follow_base(state, path, gate)
                if event:
                    return event
            return self.close_item(state, path)
        values = self.flow.values(state["id"])
        head = self.git("rev-parse", "HEAD", cwd=path)
        for item in spec.get("approve", []):
            output = self.cli(path, item["run"], values)
            values.update({name: output[field] for name, field in item.get("save", {}).items()})
        self.checkpoint(state, path, head)
        if gate == "design":
            state.pop("prepared_review", None)
            state.pop("validating", None)
            event = self.prepare(state, path, "implementation")
            if event:
                event["feedback"] = feedback
                self.save(state)
                return event
        return {"type": "approve", "gate": gate, "feedback": feedback}

    def follow_base(self, state, path, gate, phase="close"):
        """Bring an approved item up to date with the principal branch before closing it. Returns the base_moved
        event with what the update brought, for the orchestrator to decide what to revalidate, or None when the base
        did not move. The board judges nothing here: it only updates the branch and states the facts."""
        candidate = state.get("candidate") or {}
        index = self.flow.items["index"]
        if self.behind(path):
            fork = self.git("merge-base", "HEAD", self.base, cwd=path)
            own = self.git("diff", "--name-only", fork, "HEAD", cwd=path)
            theirs = self.git("diff", "--name-only", fork, self.base, cwd=path)
            conflicts = self.update_base(state, path)
        elif self.flow.handoffs and candidate.get("base") and candidate["base"] != self.git("rev-parse", self.base):
            # Updated before and never revalidated (the revalidation stopped): what the update brought still counts.
            try:
                own = self.git("diff", "--name-only", candidate["base"], candidate["head"], cwd=path)
                theirs = self.git("diff", "--name-only", candidate["base"], self.base, cwd=path)
            except WorkflowError:
                # The old candidate is gone: what the update shared with it is unknown, so it counts as shared.
                own = theirs = self.git("diff", "--name-only", candidate["base"], "HEAD", cwd=path)
            conflicts = self.git("diff", "--name-only", "--diff-filter=U", cwd=path).splitlines()
        else:
            return None
        # Every item records itself in the index and the board merges it: sharing it says nothing about the item.
        brought = sorted(set(theirs.splitlines()) - {index})
        shared = sorted((set(own.splitlines()) & set(brought)))
        state.setdefault("base_updates", []).append({"at": time.time(), "phase": phase, "conflicts": conflicts,
                                                     "shared": shared, "files": len(brought)})
        if gate is None:
            return self.prepare_event(state, phase, conflicts=conflicts, shared=shared, brought=brought[:200])
        event = {"type": "base_moved", "conflicts": conflicts, "shared": shared, "brought": brought[:200],
                 "static": None if conflicts else self.static_gate(state, path)}
        # The user approved it already: once the orchestrator revalidates what it judges necessary and requests the
        # approval again, the board closes it without asking. A retry or the resume after a pause repeats this event,
        # not the approval, whose update is already done.
        state.pop("refresh_requested", None)
        state["reapprove"] = gate
        state["last"] = event
        self.save(state)
        return event

    def static_gate(self, state, path):
        """The static gate on the updated branch, as a fact for the orchestrator: passed, and its details."""
        if "gate-static" not in self.flow.cli.get("commands", {}):
            return None
        try:
            output = self.cli(path, "gate-static", self.flow.values(state["id"]), timeout=900)
        except WorkflowError as problem:
            return {"passed": False, "details": str(problem)[-1500:]}
        if not isinstance(output, dict):
            return {"passed": False, "details": str(output)[-1500:]}
        return {"passed": bool(output.get("passed")), "details": str(output.get("details", ""))[-1500:]}

    def check(self, state, path, item, files=()):
        """Run one check the manifest declares; return the values it records and the problems it found."""
        values, kind = self.flow.values(state["id"]), item["type"]
        if kind == "command":
            try:
                output = self.cli(path, item["run"], values)
            except WorkflowError as error:
                return {}, [f'{item["run"]}: {error}']
            problems = [item.get("message", f'{item["run"]}: se esperaba {field} = {expected!r}')
                        for field, expected in item.get("expect", {}).items()
                        if not (isinstance(output, dict) and output.get(field) == expected)]
            if isinstance(output, dict):
                problems += [str(problem) for problem in output.get("problems") or []]
            records = {name: output.get(field) for name, field in item.get("record", {}).items()} \
                if isinstance(output, dict) else {}
            return records, list(dict.fromkeys(problems))
        if kind == "status":
            current = self.item_status(path, state["id"])
            if current != item["status"]:
                return {}, [fill(item.get("message", "Está en «{current}»; esta revisión requiere «{status}» en "
                                                     "{index}"), current=current, status=item["status"], **values)]
        elif kind == "accepted":
            record = fill(item["file"], **values)
            if not (path / record).is_file():
                return {}, [f"Falta {record} (registro del validador)"]
            return {}, accept_problems((path / record).read_text(encoding="utf-8"))
        elif kind == "only-paths":
            if not self.within(files, item["paths"], values):
                return {}, [item.get("message", "The stage changed files outside its allowed paths")]
        return {}, []

    def within(self, files, paths, values):
        prefixes = tuple(fill(prefix, **values) for prefix in paths)
        return all(any(name == prefix or name.startswith(prefix) for prefix in prefixes) for name in files)

    def records(self, state):
        # Boards started before contract 3 kept the validated revision under "validation".
        return state.get("records") or ({"validation": state["validation"]} if state.get("validation") else {})

    # Subscription quota

    def read_quota(self, log=None, start=0):
        """Refresh the executor's quota: Codex's from its rollouts, Claude's from a session's stream."""
        windows = None
        try:
            if self.args.executor == "codex":
                windows = codex_limits(self.codex_home)
            elif self.args.executor == "claude":
                windows = self.claude_usage()
                if not windows and log is not None and log.exists():
                    windows = claude_limits(log.read_text(encoding="utf-8", errors="replace")[start:], self.pause_at)
        except (OSError, ValueError):
            windows = None
        if windows:
            self.quota = {"windows": windows, "at": time.time()}
        return self.quota

    def claude_usage(self):
        """Claude's windows from its usage endpoint, asked at most every CLAUDE_USAGE_TTL seconds; None without a
        token or when the endpoint fails, so the stream's rate limit events are used instead."""
        if time.time() - self.usage["at"] >= CLAUDE_USAGE_TTL:
            self.usage["at"] = time.time()
            try:
                token = claude_token()
                self.usage["windows"] = claude_usage(token) if token else None
            except (OSError, ValueError, urllib.error.URLError):
                self.usage["windows"] = None
        return self.usage["windows"]

    def quota_view(self):
        """The quota for the header. With Claude the board asks its usage endpoint in the background, so the header
        shows it before the first session too."""
        if self.args.executor == "claude" and time.time() - self.usage["at"] >= CLAUDE_USAGE_TTL and not (
                self.usage["thread"] and self.usage["thread"].is_alive()):
            self.usage["thread"] = threading.Thread(target=self.read_quota, daemon=True)
            self.usage["thread"].start()
        return self.quota

    def over_quota(self):
        """(until, reason) while a quota window is at or above the threshold and has not reset yet, else None."""
        if not self.settings.get("quota_pause", True):
            return None
        quota, now = self.quota or {}, time.time()
        for window in quota.get("windows", []):
            percent = window.get("percent")
            until = window.get("resets") or quota["at"] + PAUSE_FALLBACK
            if percent is not None and percent >= self.pause_at and until > now:
                return until, f'Cuota {window["name"]} al {percent:.0f} %'
        return None

    def wait_quota(self, state):
        """Hold an item before an agent session while the quota is over the threshold, until it resets."""
        ident = state["id"]
        self.read_quota()
        while (over := self.over_quota()) and ident not in self.resume_now:
            if self.closing == "now":
                raise WorkflowError("Detenida al cerrar el tablero")
            self.hold(ident)
            until, reason = over
            if (state.get("paused") or {}).get("until") != until:
                with self.saving:
                    state["paused"] = {"until": until, "reason": reason}
                    self.save(state)
            time.sleep(min(PAUSE_CHECK, max(0.1, until - time.time())))
            self.read_quota()
        if state.get("paused"):
            with self.saving:
                state.pop("paused", None)
                self.save(state)

    def agent_session(self, state, log, call):
        """Run one agent session behind the user's pause and the quota gate, watching the quota while it works."""
        self.hold(state["id"])
        self.wait_quota(state)
        self.hold(state["id"])
        start = len(log.read_text(encoding="utf-8", errors="replace")) if log.exists() else 0
        done = threading.Event()
        watcher = threading.Thread(target=self.watch_quota, args=(state["id"], log, start, done), daemon=True)
        watcher.start()
        try:
            return call()
        finally:
            done.set()
            watcher.join()
            self.check_quota(state["id"], log, start)

    def watch_quota(self, ident, log, start, done):
        while not done.wait(QUOTA_POLL):
            self.check_quota(ident, log, start)

    def check_quota(self, ident, log, start):
        """Read the quota and, past the threshold, ask the user what to do with the item's running session."""
        self.read_quota(log, start)
        over = self.over_quota()
        if over and ident not in self.acknowledged and ident not in self.resume_now:
            self.notices[ident] = over[1]

    def quota_choice(self, feature, choice):
        """Let a session that crossed the threshold finish, or stop it and resume the stage after the reset."""
        require(choice in {"continue", "stop"}, "Elige dejar terminar o detener")
        require(feature in self.notices, "No hay ningún aviso de cuota para esta feature")
        if choice == "stop":
            self.stopping.add(feature)
            self.stop_agents(feature)
        else:
            self.acknowledged.add(feature)
        self.notices.pop(feature, None)

    def quota_pause(self, feature, error):
        """The pause for a stage the user stopped for the quota or that failed because it ran out, else None."""
        stopped = feature in self.stopping
        kind = getattr(error, "kind", None)
        # An executor failure counts by its kind; another error (a workflow command) by its text.
        if not stopped and kind != "quota" and (kind is not None or not LIMIT_ERROR.search(str(error))):
            return None
        self.read_quota()
        # Without a quota reading, the reset the message states (plus a margin) beats the fixed fallback.
        stated = reset_from_message(getattr(error, "message", None) or str(error))
        until, reason = self.over_quota() or (stated + 60 if stated else time.time() + PAUSE_FALLBACK, "Cuota agotada")
        return {"until": until, "reason": ("Detenida por cuota: " if stopped else "") + reason}

    def schedule_resume(self, feature, until):
        previous = self.timers.pop(feature, None)
        if previous:
            previous.cancel()
        timer = threading.Timer(max(0, until - time.time()) + 5, self.auto_resume, [feature])
        timer.daemon = True
        self.timers[feature] = timer
        timer.start()

    def auto_resume(self, feature):
        """Retry a stage paused for the quota once the quota resets; the gate waits again if it is still over."""
        self.timers.pop(feature, None)
        if self.maintenance:
            return self.schedule_resume(feature, time.time() + 25)
        try:
            state = self.load(feature)
            if state.get("paused") and not state.get("running") and not self.closing:
                self.act(feature, "retry")
        except WorkflowError as error:
            print(f"{feature}: {error}", file=sys.stderr, flush=True)

    def stop_agents(self, feature):
        job = self.jobs.get(feature)
        if job is None or not job.running():
            return
        for ident in [self.threads.get(feature), *self.branch_threads.get(feature, ())]:
            if ident in PROCESSES:
                kill_tree(PROCESSES[ident])

    def hold(self, ident):
        """Stop the stage before an agent session when the user paused the item."""
        if ident in self.pausing:
            raise WorkflowError(MANUAL_PAUSE["reason"])

    def pause(self, feature, mode):
        """Pause an item when its current role finishes, or now by stopping the agent.

        A paused stage keeps its worktree and runs again from its last step, like a quota pause, but never on its
        own."""
        require(mode in {"step", "now"}, "Elige pausar al terminar el agente o ya")
        with self.guard:
            if self.reconcile(features=[feature], paused=True):
                # Nothing was running it: it is paused at once, never left pausing.
                return
            state = self.load(feature)
            if not state.get("running"):
                require(state.get("paused") and not state["paused"].get("manual"), f"{feature} no está trabajando")
                timer = self.timers.pop(feature, None)
                if timer:
                    timer.cancel()
                state["paused"] = MANUAL_PAUSE.copy()
                self.save(state, "paused")
                return
            require(self.pausing.get(feature) != "now", f"{feature} ya se está pausando")
            if mode == "step" and feature in self.pause_dirs:
                (self.pause_dirs[feature] / "request").touch()
            self.pausing[feature] = mode
        if mode == "now":
            self.stop_agents(feature)

    def resume(self, feature, operator=False):
        """Resume an item the user paused, cancel a pause still waiting for its session, or skip the quota pause
        for this item until its stage ends."""
        state = self.load(feature)
        if state.get("running") and self.pausing.get(feature) == "step":
            with self.guard:
                folder = self.pause_dirs.get(feature)
                if folder:
                    (folder / "request").unlink(missing_ok=True)
                    require(not (folder / "ready").exists(), "El agente ya ha terminado y se está pausando")
                self.pausing.pop(feature, None)
            return
        require(state.get("paused"), f"{feature} no está en pausa")
        if not state["paused"].get("manual"):
            self.resume_now.add(feature)
        if not state.get("running"):
            timer = self.timers.pop(feature, None)
            if timer:
                timer.cancel()
            self.act(feature, "retry", operator=operator)

    def update_base(self, state, path):
        """Bring the principal branch into the item's branch. Returns the files a merge left in conflict, with the
        merge in progress for the orchestrator to resolve; the index's own conflict the board merges itself. A merge
        already in progress (a retry after the orchestrator resolved it) is resumed, not started again."""
        index = self.flow.items["index"]
        resuming = (path / self.git("rev-parse", "--git-path", "MERGE_HEAD", cwd=path)).exists()
        if not resuming:
            try:
                self.git("rebase", self.base, cwd=path)
                state["head"] = self.git("rev-parse", "HEAD", cwd=path)
                self.save(state)
                return []
            except WorkflowError:
                if any((path / self.git("rev-parse", "--git-path", name, cwd=path)).exists()
                       for name in ("rebase-merge", "rebase-apply")):
                    self.git("rebase", "--abort", cwd=path)
            try:
                self.git("merge", "--no-edit", self.base, cwd=path)
                state["head"] = self.git("rev-parse", "HEAD", cwd=path)
                self.save(state)
                return []
            except WorkflowError:
                pass
        conflicts = self.git("diff", "--name-only", "--diff-filter=U", cwd=path).splitlines()
        if index in conflicts:
            versions = [self.entries(self.git("show", f":{stage}:{index}", cwd=path)) for stage in (1, 2, 3)]
            merged = merge_index(*versions, key=self.flow.fields["id"])
            (path / index).write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self.git("add", "--", index, cwd=path)
        rest = [name for name in conflicts if name != index]
        if resuming and not rest:
            # The files the merge changed against both sides are the ones resolved by hand: the orchestrator
            # revalidates them before the board commits the merge.
            ours, theirs = (set(self.git("diff", "--cached", "--no-renames", "--name-only", commit, cwd=path)
                                .splitlines()) for commit in ("HEAD", "MERGE_HEAD"))
            rest = sorted(name for name in ours & theirs if name != index)
        if not rest:
            self.git("commit", "--no-edit", cwd=path)
            state["head"] = self.git("rev-parse", "HEAD", cwd=path)
            self.save(state)
        return rest

    def behind(self, path):
        base = self.git("rev-parse", self.base)
        return self.git("merge-base", "HEAD", base, cwd=path) != base

    def apply_close(self, state, path):
        """Run the close the manifest declares, after checking that only the approval record changed."""
        close, values = self.flow.close, self.flow.values(state["id"], **self.records(state))
        record = fill(close["record"]["file"], **values)
        plan = self.cli(path, "stage-plan", self.flow.values(state["id"]))
        # Gate checks can generate a viewer after the last checkpoint. Only the workflow's
        # close command deletes review material, after verifying the approved evidence.
        review = [f"{values['folder']}/{name}" for name in close.get("review_only", [])]
        prefixes = tuple(folder + "/" for folder in review)
        pending = plan.get("suspect", []) + [name for name in plan.get("stage", []) if not name.startswith(prefixes)]
        require(not pending, "Quedan archivos sin incluir en el candidato: " + ", ".join(pending))
        unrelated = set(state.get("unrelated", ()))
        exclusions = [f":(exclude,literal){folder}" for folder in review]
        status = self.git("status", "--porcelain", "--untracked-files=all", "--", ".", *exclusions, cwd=path)
        changes = [line for line in status.splitlines()
                   if not (line.startswith("?? ") and unrelated and any(line[3:] == name or name.endswith("/") and line[3:].startswith(name) for name in unrelated))]
        require(changes in ([f" M {record}"], [f"M  {record}"]), "Record the approval in the review log before closing")
        if "verify" in close:
            verify = close["verify"]
            output = self.cli(path, verify["run"], values)
            require(output[verify["field"]] == values.get(verify["equals"]),
                    verify.get("message", "The item changed since it was validated"))
            values[verify["field"]] = output[verify["field"]]
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary) / "close.json"
            data.write_text(json.dumps({name: (path / fill(file, **values)).read_text(encoding="utf-8")
                                        for name, file in close.get("input", {}).items()}), encoding="utf-8")
            values["input"] = str(data)
            for name in close.get("run", []):
                self.cli(path, name, values)

    def close_item(self, state, path):
        """Close the approved candidate: record the approval, run the workflow's close, commit it and integrate.
        Returns the event of a revalidation when the base moved during integration, else None."""
        previous = state["head"]
        head = self.git("rev-parse", "HEAD", cwd=path)
        values = self.flow.values(state["id"])
        recovering = False
        if self.flow.handoffs and state.get("closing_candidate"):
            admission = self.cli(path, self.flow.handoffs["admission"], values)
            recovering = admission.get("resume_close") == state["id"]
            if recovering:
                require(head == previous or self.git("rev-parse", "HEAD^", cwd=path) == previous,
                        "El cierre interrumpido ya no corresponde al candidato aprobado")
                self.cli(path, self.flow.close["resume"], values)
        # The user's approval closes the item as it is: what differs from the candidate they approved is stated,
        # in the item's notes and its trail, not refused.
        problems = []
        if not recovering and head != previous:
            problems.append("El HEAD del worktree no coincide con el último candidato")
        if self.flow.handoffs and not recovering:
            approval = state.get("candidate") or {}
            if not (approval.get("head") == head and approval.get("base") == self.git("rev-parse", self.base)
                    and approval.get("tree") == self.git("rev-parse", "HEAD^{tree}", cwd=path)):
                problems.append("El candidato o su base cambiaron desde la aprobación")
            current = self.cli(path, self.flow.handoffs["evidence"], values)
            if not (current.get("tree") == approval.get("code_tree")
                    and current.get("evidence") == approval.get("references")
                    and current.get("revision") == approval.get("revision")):
                problems.append("Cambió la evidencia del candidato aprobado")
            state["closing_candidate"] = approval
        if problems:
            state["close_problems"] = problems
            self.record(state, "close_problems", self.rest_node(state), "; ".join(problems))
        if self.flow.handoffs and not recovering or problems:
            self.save(state)
        if not recovering:
            record = self.flow.close["record"]
            file = path / fill(record["file"], **values)
            automatic = state["stage"] in self.mode(state).get("auto_gates", ())
            stamp = fill(record.get("automatic", record["line"]) if automatic else record["line"],
                         date=date.today(), head=state["head"], **values)
            if not file.is_file() or stamp not in file.read_text(encoding="utf-8").splitlines():
                with file.open("a", encoding="utf-8") as output:
                    output.write("\n" + stamp + "\n")
            self.apply_close(state, path)
        close = self.flow.close
        self.git("add", "--update", cwd=path)
        new = [line[3:] for line in self.git("status", "--porcelain", "--untracked-files=all", cwd=path).splitlines()
               if line.startswith("?? ") and self.within([line[3:]], close.get("paths") or [""], values)]
        if new:
            self.git("add", "--", *new, cwd=path)
        files = self.git("diff", "--cached", "--no-renames", "--name-only", cwd=path).splitlines()
        if recovering and head != previous:
            require(not files, "El cierre registrado contiene cambios sin confirmar")
            files = self.git("diff", "--name-only", previous, head, cwd=path).splitlines()
        require(not close.get("paths") or self.within(files, close["paths"], values),
                "Closing changed files outside its allowed paths")
        require(self.item_status(path, state["id"]) == close["status"] and files
                and not ("removes" in close and (path / fill(close["removes"], **values)).exists()),
                "Closing did not leave the item closed")
        if not (recovering and head != previous):
            self.git("commit", "-m", state["subject"], cwd=path)
        state.update(head=self.git("rev-parse", "HEAD", cwd=path), stage="integration")
        self.save(state)
        return self.integrate(state)

    def stop_environment(self, path, strict=True):
        """Stop the integration backend of a worktree about to be removed (the manifest's `integration-stop`), so it
        leaves no containers or networks behind. Strict, a failure keeps the worktree and stops the caller."""
        if "integration-stop" not in self.flow.cli.get("commands", {}) or not Path(path).is_dir():
            return
        try:
            output = json.loads(self.workflow(Path(path), *self.flow.command("integration-stop", {}), timeout=360,
                                              autonomy={ENV_OWNER: "1"}))
            failed = output.get("failed") or []
        except (WorkflowError, ValueError, OSError, subprocess.SubprocessError) as error:
            failed = [{"item": "integration", "details": str(error)}]
        if failed and strict:
            raise WorkflowError("No se pudo parar el entorno de integración del worktree: "
                                + "; ".join(f'{item.get("item")}: {item.get("details", "")}'[:400] for item in failed)
                                + ". Páralo y pulsa Reintentar.")
        self.prune_networks()
        return failed

    def env_lock(self, feature):
        return self.env_locks.setdefault(feature, threading.Lock())

    def park_environment(self, feature):
        """Stop the backend of an item that waits for the user (at a gate, blocked or with a question): no role uses
        it until the user acts, and ensure_ready starts it again before the next one. Otherwise every waiting item
        keeps a whole backend up for nobody, and a few of them exhaust the host's memory."""
        commands = self.flow.cli.get("commands", {})
        if "integration-stop" not in commands or "integration-ensure" not in commands:
            return False
        with self.env_lock(feature):
            try:
                state = self.load(feature)
            except (WorkflowError, OSError, ValueError):
                return False
            path = state.get("path")
            if (not state or state["stage"] == "done" or self.holds_slot(state)
                    or (state.get("environment") or {}).get("state") != "ready" or not path or not Path(path).is_dir()):
                return False
            failed = self.stop_environment(path, strict=False)
            if failed:
                print(f"{feature}: no se pudo aparcar el entorno de integración: {failed}", file=sys.stderr, flush=True)
                return False
            state = self.load(feature)
            state["environment"] = {**(state.get("environment") or {}), "state": "absent", "since": None,
                                    "parked": time.time()}
            self.save(state, "environment.parked")
            return True

    def park_waiting(self):
        for state in self.states():
            try:
                self.park_environment(state["id"])
            except Exception as error:
                print(f'{state.get("id")}: no se pudo aparcar el entorno: {error!r}', file=sys.stderr, flush=True)

    def ensure_ready(self, state, path, values, branch=None):
        """Hand the stage a ready integration backend: the board owns it (state["environment"]: absent, starting,
        ready, degraded, stopping) and starts it before each role when it is down, under the workflow's deadline.
        A slow_start is retried once; any other failure blocks the item with a structured blocker."""
        if "integration-ensure" not in self.flow.cli.get("commands", {}):
            return None
        if branch:
            return self.start_environment(state, path, values, None)
        with self.env_lock(state["id"]):
            # The backend may have been parked since this copy was loaded: start from what the ledger says.
            current = (self.ledger.read(state["id"]) or {}).get("environment")
            if current is not None:
                state["environment"] = current
            return self.start_environment(state, path, values, state.setdefault("environment", {"state": "absent"}))

    def start_environment(self, state, path, values, record):
        attempts, was = 0, None
        while True:
            if record is not None:
                was = record.get("state")
                record.update(state="starting" if was != "ready" else "ready", checked=time.time())
                self.save(state)
            output = self.cli(path, "integration-ensure", values, timeout=PREFLIGHT_TIMEOUT)
            if not isinstance(output, dict) or not output.get("items"):
                if record is not None and record["state"] == "starting":
                    record["state"] = "absent"
                return output
            attempts += 1
            items = output["items"]
            if output["state"] == "ready":
                if record is not None:
                    if was == "ready" and any(item.get("started") for item in items):
                        # It fell between stages: the board brought it back before this role.
                        record.setdefault("history", []).append({"state": "degraded", "at": time.time()})
                    record.update(state="ready", since=output.get("since"), cause=None,
                                  projects=sorted({item["project"] for item in items}),
                                  prefixes=sorted({item["prefix"] for item in items}),
                                  worktree=items[0].get("worktree"), port=items[0].get("port"))
                    self.save(state)
                return output
            if output.get("cause") == "slow_start" and attempts == 1:
                record_metric(self.store / f'{state["id"]}.agent.jsonl', environment="slow_start_retry",
                              elapsed=output.get("elapsed"), at=time.time())
                continue
            break
        blocker = {
            "impediment": f'backend de integración no responde ({output.get("item")}): causa {output.get("cause")}, '
                          f'{output.get("elapsed")} s, exit {output.get("exit")}',
            "owner": "host/ENVIRONMENT.md", "resume_when": "`health` exit 0",
            "cause": output.get("cause"), "elapsed": output.get("elapsed"), "exit": output.get("exit"),
            "log_tail": output.get("log_tail", "")}
        if record is not None:
            record.update(state="absent", since=None, cause=output.get("cause"),
                          prefixes=sorted({item["prefix"] for item in items}),
                          projects=sorted({item["project"] for item in items}))
        state["blocker"] = blocker
        self.save(state)
        raise EnvironmentDown(f'{blocker["impediment"]}. Dueño: {blocker["owner"]}. Se reanuda cuando '
                              f'{blocker["resume_when"]}.\n\nCola de start.log:\n```\n{blocker["log_tail"]}\n```',
                              ["Reintentar: health ya responde"])

    def integration_variables(self, path):
        """The integration backend's variables for a role session in the worktree at path: the same state folder,
        Compose project and port the workflow gives its own integration commands. An agent that runs the project's
        integration script directly then reaches the backend the board started, instead of looking for another one.
        The owner variable is never passed: sessions may check the backend, not stop it."""
        try:
            worktree = str(Path(path).resolve())
            _, records = self.environment_records()
        except (WorkflowError, OSError):
            return {}
        for record in records:
            if record.get("worktree") and str(Path(record["worktree"]).resolve()) == worktree and record.get("home"):
                values = {"WORKFLOW_INTEGRATION_STATE": record["home"], "WORKFLOW_INTEGRATION_WORKTREE": worktree}
                if record.get("project"):
                    values["WORKFLOW_INTEGRATION_PROJECT"] = record["project"]
                if record.get("port"):
                    values["WORKFLOW_INTEGRATION_PORT"] = str(record["port"])
                return values
        return {}

    def environment_records(self):
        """The integration environments the workflow recorded for this repository, one per worktree."""
        folder = Path(self.git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=self.root)) \
            / "project-workflow-board" / "env"
        records = []
        for path in sorted(folder.glob("*/env.json")) if folder.is_dir() else ():
            try:
                records.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return folder, records

    def prune_networks(self):
        """Remove the networks of the board's own Compose projects that are certainly abandoned: the project has the
        board's prefix (from ENVIRONMENT.md's `project:`, or the workflow's default), no live worktree owns it and it
        has had no container, stopped or running, for PRUNE_GRACE seconds. Networks of other projects are never
        touched, nor those of a worktree that is still starting its backend."""
        if "integration-stop" not in self.flow.cli.get("commands", {}) or not shutil.which("docker"):
            return []
        try:
            folder, records = self.environment_records()
            prefixes = {prefix for record in records for prefix in [record.get("prefix")] if prefix}
            prefixes |= {prefix for state in self.states()
                         for prefix in (state.get("environment") or {}).get("prefixes", []) if prefix}
            if not prefixes:
                return []
            live = {str(Path(line[9:]).resolve()) for line in
                    self.git("worktree", "list", "--porcelain", cwd=self.root).splitlines()
                    if line.startswith("worktree ")}
            live |= {str(Path(state["path"]).resolve()) for state in self.states() if state.get("path")}
            owned = {record.get("project") for record in records
                     if record.get("worktree") and str(Path(record["worktree"]).resolve()) in live
                     and Path(record["worktree"]).is_dir()}
            owned |= {project for state in self.states() if state.get("path") and Path(state["path"]).is_dir()
                      for project in (state.get("environment") or {}).get("projects", [])}
            marks_path = folder / "prune.json"
            try:
                marks = json.loads(marks_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                marks = {}
            listing = command("docker", "network", "ls", "--filter", "label=com.docker.compose.project", "--format",
                              '{{.Name}}\t{{.Label "com.docker.compose.project"}}', cwd=self.root, timeout=30)
            removed, now, seen = [], time.time(), {}
            for line in listing.splitlines():
                name, _, project = line.partition("\t")
                if not project or not any(project.startswith(prefix) for prefix in prefixes) or project in owned:
                    continue
                if command("docker", "ps", "-aq", "--filter", f"label=com.docker.compose.project={project}",
                           cwd=self.root, timeout=30):
                    continue
                seen[project] = marks.get(project) or now
                if now - seen[project] < PRUNE_GRACE:
                    continue
                command("docker", "network", "rm", name, cwd=self.root, timeout=30)
                removed.append(name)
            folder.mkdir(parents=True, exist_ok=True)
            marks_path.write_text(json.dumps(seen) + "\n", encoding="utf-8")
            return removed
        except (WorkflowError, OSError, subprocess.SubprocessError):
            return []

    def verify_checkout(self, state, path):
        """Check the exact commit without caches or untracked inputs from the agent."""
        # Container engines may only see the configured worktrees mount. The detached
        # checkout has its own integration project, independent of the feature's backend.
        self.worktrees.mkdir(parents=True, exist_ok=True)
        with turn_resources() as resources:
            clean = Path(tempfile.mkdtemp(prefix=".board-check-", dir=self.worktrees))
            try:
                self.git("worktree", "add", "--detach", str(clean), state["head"], cwd=path)
            except Exception:
                if clean.is_dir() and not any(clean.iterdir()):
                    clean.rmdir()
                raise
            owns_backend = False
            try:
                commands = self.flow.cli.get("commands", {})
                if (clean / "init.sh").is_file() and "gate" in commands:
                    values = self.flow.values(state["id"])
                    if "integration-ensure" in commands and "integration-stop" in commands:
                        owns_backend = True
                        self.start_environment(state, clean, values, record=None)
                    args = self.flow.command("gate", values)
                    result = json.loads(self.workflow(clean, *args, "--fresh", timeout=900,
                                                      autonomy={**self.autonomy_environment(state), **resources}))
                    require(result.get("passed"), "Falla el candidato limpio: " + str(result.get("details", ""))[-1200:])
                missing = []
                for name in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"):
                    file = clean / name
                    if file.is_file() and not file.is_symlink():
                        content = file.read_text(encoding="utf-8")
                        if re.search(r"(?m)^ +build: *[.] */? *$|^ +build: *\n +context: +[.]/? *$", content) and not re.search(
                                r"(?m)^ +dockerfile(?:_inline)?:", content) and not (clean / "Dockerfile").is_file():
                            missing.append("Dockerfile")
                require(not missing, "Compose necesita " + ", ".join(missing))
                require(self.git("rev-parse", "HEAD", cwd=clean) == state["head"] and
                        not self.git("status", "--porcelain", "--untracked-files=no", cwd=clean),
                        "La verificación modificó el candidato limpio")
            finally:
                if owns_backend:
                    # Keep the checkout for recovery if strict teardown fails.
                    self.stop_environment(clean)
                self.git("worktree", "remove", "--force", str(clean), cwd=path)

    def preserve_exclusions(self, state, path):
        root = self.store / "excluded"
        root.mkdir(mode=0o700, exist_ok=True)
        for folder in root.iterdir():
            if (re.fullmatch(r"[a-z0-9-]+-[a-f0-9]{40,64}", folder.name) and folder.is_dir()
                    and not folder.is_symlink() and folder.stat().st_mtime < time.time() - 7 * 86400):
                shutil.rmtree(folder)
        files = self.git("ls-files", "-z", "--others", "--exclude-standard", cwd=path).split("\0")
        for name in filter(None, files):
            source = path / name
            require(source.is_file() and not source.is_symlink() and source.resolve().is_relative_to(path.resolve()),
                    "Revisa la exclusión antes de cerrar: " + name)
            destination = root / (state["id"] + "-" + state["head"]) / name
            require(destination.resolve() == destination.absolute(), "Destino de recuperación inválido")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            destination.chmod(0o600)

    def integrate(self, state):
        path = Path(state["path"])
        if state.get("integration_applied"):
            self.finish_integration(state, path)
            return None
        require(self.git("rev-parse", "HEAD", cwd=path) == state["head"]
                and self.git("status", "--porcelain", "--untracked-files=no", cwd=path) == "",
                "El worktree cambió después del cierre")
        for name in self.flow.close.get("finish", []):
            self.cli(path, name, self.flow.values(state["id"]))
        merged_from = self.git("rev-parse", self.base)
        closing = state.get("closing_candidate", {})
        if self.flow.handoffs and closing.get("base") != merged_from:
            require(closing.get("head"), "Falta el candidato del cierre interrumpido")
            if not self.merged(state["branch"]):
                # The base moved while closing: back to the approved candidate, for the approval to update it and
                # revalidate it only as far as the update can affect it.
                gate = next(gate for gate, spec in self.flow.gate_actions.items() if spec.get("close"))
                self.git("reset", "--keep", closing["head"], cwd=path)
                event = {"type": "approve", "gate": gate, "feedback": ""}
                state.update(stage=gate, head=closing["head"], last=event, candidate=closing)
                state.pop("closing_candidate", None)
                self.save(state)
                return event
        self.stop_environment(path)
        if not self.flow.handoffs and self.behind(path):
            conflicts = self.update_base(state, path)
            if conflicts:
                event = {"type": "base_moved", "conflicts": conflicts, "shared": [], "brought": [], "static": None}
                state["last"] = event
                self.save(state)
                return event
            merged_from = self.git("rev-parse", self.base)
        closed_tree = self.git("rev-parse", "HEAD^{tree}", cwd=path)
        git = self.flow.git
        already_integrated = self.merged(state["branch"]) if self.flow.handoffs else False
        if git.get("squash", True) and not already_integrated:
            # One commit per item: squash the stage commits onto the updated base.
            self.git("reset", "--soft", merged_from, cwd=path)
            self.git("commit", "-m", state["subject"], cwd=path)
            state["head"] = self.git("rev-parse", "HEAD", cwd=path)
            self.save(state)
        require(self.git("rev-parse", "HEAD^{tree}", cwd=path) == closed_tree,
                "El squash cambió el árbol comprobado")
        if not already_integrated:
            self.verify_checkout(state, path)
        if git.get("integrate", True) and not already_integrated:
            require(not self.flow.handoffs or self.git("rev-parse", self.base) == merged_from,
                    "La rama principal avanzó antes de integrar")
            checked_out = {line.split(" ", 1)[1]: Path(worktree)
                           for worktree, line in self.worktree_branches()}
            target = checked_out.get(f"refs/heads/{self.base}")
            if target is None:
                if self.flow.handoffs:
                    self.git("update-ref", f"refs/heads/{self.base}", state["head"], merged_from)
                else:
                    self.git("fetch", ".", f'refs/heads/{state["branch"]}:refs/heads/{self.base}')
            else:
                require(self.git("status", "--porcelain", "--untracked-files=no", cwd=target) == "",
                        f"El checkout de {self.base} tiene cambios sin commit")
                self.git("merge", "--ff-only", state["branch"], cwd=target)
        if git.get("integrate", True) and self.args.push:
            self.git("push", "origin", self.base)
        state["integration_applied"] = {"base": merged_from, "tree": closed_tree, "head": state["head"]}
        self.save(state)
        self.finish_integration(state, path)
        return None

    def finish_integration(self, state, path):
        applied = state["integration_applied"]
        integrated = self.flow.git.get("integrate", True)
        if integrated:
            self.git("merge-base", "--is-ancestor", applied["head"], f"refs/heads/{self.base}")
        if path.is_dir():
            self.preserve_exclusions(state, path)
            self.git("worktree", "remove", "--force", str(path))
        self.drop_part_branches(state["branch"])
        if integrated and self.git("branch", "--list", state["branch"]):
            self.git("branch", "-D", state["branch"])
        # Without integration the closed branch stays for the user to publish or merge.
        state.update(stage="done", merged_from=applied["base"], path=str(self.root), integrated_tree=applied["tree"],
                     integrated_head=applied["head"] if integrated else None, ended_at=time.time())
        state.pop("last", None)
        state.pop("integration_applied")
        self.save(state)

    def merged(self, branch):
        try:
            self.git("merge-base", "--is-ancestor", f"refs/heads/{branch}", f"refs/heads/{self.base}")
            return True
        except WorkflowError:
            return False

    def drop_part_branches(self, branch):
        """Remove the worktrees and branches of parallel parts (`<branch>--<part>`) left behind at close."""
        prefix = f"refs/heads/{branch}--"
        for worktree, line in list(self.worktree_branches()):
            if line.split(" ", 1)[1].startswith(prefix):
                self.stop_environment(worktree, strict=False)
                self.git("worktree", "remove", "--force", worktree)
        for ref in self.git("for-each-ref", "--format=%(refname:short)", prefix + "*").splitlines():
            self.git("branch", "-D", ref)

    def worktree_branches(self):
        worktree = None
        for line in self.git("worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                worktree = line[len("worktree "):]
            elif line.startswith("branch ") and worktree:
                yield worktree, line

    def archive(self, feature):
        state = self.load(feature)
        require(state["stage"] == "done", "Solo se puede quitar del tablero lo que ya está cerrado")
        destination = self.store / "archived" / f"{feature}.json"
        destination.parent.mkdir(exist_ok=True)
        write_json(destination, state)
        self.ledger.remove(feature, destination)
        (self.activity / f"{feature}.json").unlink(missing_ok=True)


class Bot:
    """The board's operator: a chat with an agent of the board's executor that investigates and fixes what blocks
    the board, from its state files to the machine's tools, at the access level the user picks.

    Each conversation keeps one executor session in <store>/bot/<id>.json, with its event stream, which records
    every command, in <id>.agent.jsonl. A turn above read-only puts the board in maintenance."""

    def __init__(self, board):
        self.board = board
        self.folder = board.store / "bot"
        self.lock = threading.RLock()
        self.worker = None
        self.ident = None
        self.offset = 0
        self.stopped = False
        self.steps = (None, [])

    def path(self, conversation, suffix=".json"):
        return self.folder / f"{conversation}{suffix}"

    def current(self):
        ident = (read_json(self.folder / "current.json") or {}).get("id")
        chat = read_json(self.path(ident)) if ident else None
        return chat or {"id": time.strftime("%Y%m%d-%H%M%S"), "level": "board", "session": None, "messages": [],
                        "request": None}

    def save(self, chat):
        self.folder.mkdir(parents=True, exist_ok=True)
        write_json(self.path(chat["id"]), chat)
        write_json(self.folder / "current.json", {"id": chat["id"]})

    def busy(self):
        return self.worker is not None and self.worker.is_alive()

    def view(self):
        chat = self.current()
        return {"id": chat["id"], "level": chat["level"], "messages": chat["messages"][-60:],
                "request": chat.get("request"), "busy": self.busy(), "steps": self.live_steps(chat) if self.busy() else [],
                "setup": chat.get("setup"), "mode": chat.get("mode", "assistant"), "proposal_state": chat.get("proposal_state"),
                "options": chat.get("options", []), "proposal": chat.get("proposal")}

    def live_steps(self, chat):
        """What the agent did this turn, from its event stream."""
        log = self.path(chat["id"], ".agent.jsonl")
        try:
            size = log.stat().st_size
        except OSError:
            return []
        if self.steps[0] != (log, size):
            with log.open("rb") as handle:
                handle.seek(self.offset)
                text = handle.read().decode("utf-8", "replace")
            now, roles = time.time(), {}
            items = [item for event in json_lines(text)
                     for item in parse_agent_line(self.board.args.executor, event, now, roles)]
            self.steps = ((log, size), [item["what"] for item in items][-12:])
        return self.steps[1]

    @staticmethod
    def setup_scope(step):
        companions = "CONTEXT.md, docs/domain-model.md and docs/risks-and-open-questions.md"
        if step == "build-brief":
            return (f"For new projects include docs/build-brief.md plus {companions} in the plan and verify all four "
                    "when applying it. For UI work record only requirements and existing references. "
                    "Never ask about or generate concept images, write DESIGN.md or prepare a visual inventory. "
                    "Missing visual assets never block the brief. ")
        return (f"For new projects with an approved brief, include missing companions ({companions}) in the "
                "harness plan and derive them from the brief only after approval. Preserve existing files. "
                "Missing companions alone never block the harness or require repeating discovery. "
                "For UI projects include DESIGN.md and the visual inventory, preserving existing guidance. "
                "Concept images are optional and require explicit approval and an available generator. "
                "Default to written guidance. Skip design work for projects without a UI. ")

    def interview_setup(self, chat, text):
        step = chat["setup"]
        skill = self.board.flow.folder.parent / step / "SKILL.md"
        prompt = (f"Plan {step} using {skill} in {self.board.root}. Inspect existing work read-only. "
                  "Never write files, run setup, delegate or commit during this interview. Use the board chat "
                  "instead of interactive tools. Reply in Spanish. For state decision ask one question in reply "
                  "and give 2 to 4 concrete choices in options, one per line, recommended first. Accept free text. "
                  f"{self.setup_scope(step)}"
                  "Resolve all choices needed for this step and its delegates before confirmation. "
                  "Include the document language, agreed files and any applicable visual decisions in the summary. "
                  "When ready use state confirm, empty options and a complete Markdown summary in reply: "
                  "decisions, scope, files to create or change and verification. The board will ask for approval. "
                  "If the user requests changes update the plan before confirmation. User: " + text)
        if not chat.get("session") and chat["messages"]:
            prompt += "\nPrevious conversation: " + json.dumps(chat["messages"][-20:], ensure_ascii=False)
        chat.update(proposal_state="decision", options=[], proposal=None)
        self.start(chat, prompt, "read")

    def confirm_setup(self, review):
        with self.lock:
            chat = self.current()
            require(not self.busy() and not self.board.busy(), "Espera a que terminen las tareas activas")
            require(chat.get("mode") == "setup" and chat.get("proposal_state") == "confirm"
                    and chat["setup"] == self.board.setup_step() and chat["proposal"]["id"] == review,
                    "La preparación ha cambiado. Revisa el resumen actual.")
            step = chat["setup"]
            skill = self.board.flow.folder.parent / step / "SKILL.md"
            message = (f"Aplica solo el plan confirmado para {step} en {self.board.root} siguiendo {skill}. "
                       "Conserva el trabajo existente. Comprueba el resultado y haz commit solo de los archivos "
                       f"de este paso en {self.board.base}, sin push. No inicies el siguiente paso. "
                       f"{self.setup_scope(step)}"
                       "La entrevista ha terminado. No hagas preguntas ni pidas nuevas confirmaciones, tampoco "
                       "al delegar. Omite lo opcional que no se haya aprobado. Si algo imprescindible impide "
                       "ejecutar el plan, informa del bloqueo sin reabrir la entrevista. Plan confirmado:\n"
                       + chat["proposal"]["summary"])
            chat.update(session=None, proposal_state="applying", options=[])
            chat["messages"].append({"who": "user", "text": "Confirmo el resumen.", "at": time.time()})
            self.start(chat, self.prompt(chat, message, "board", ""), "board")

    def send(self, text, level, feature=""):
        """Start a turn with the user's message at the conversation's access level."""
        require(text.strip(), "Escribe qué te pasa con el tablero")
        require(level in BOT_LEVELS, "Nivel de permisos desconocido")
        with self.lock:
            require(not self.busy(), "El operador todavía está trabajando")
            chat = self.current()
            if chat.get("mode") == "setup":
                require(chat["setup"] == self.board.setup_step(), "La preparación ha cambiado")
                chat["messages"].append({"who": "user", "text": text.strip(), "at": time.time()})
                self.interview_setup(chat, text.strip())
                return
            if chat.get("mode") == "proposal":
                require(chat.get("proposal_state") in ("idea", "decision"), "La propuesta no espera una respuesta")
                chat["messages"].append({"who": "user", "text": text.strip(), "at": time.time()})
                self.start(chat, self.proposal_prompt(chat, text.strip()), "read")
                return
            if chat.get("request"):
                chat["messages"].append({"who": "note", "text": "Permiso no concedido", "at": time.time()})
                chat["request"] = None
            chat["level"] = level
            chat["messages"].append({"who": "user", "text": text.strip(), "at": time.time(), "level": level,
                                     "feature": feature or None})
            self.start(chat, self.prompt(chat, text.strip(), level, feature), level)

    def answer(self, allow):
        """Allow the access the operator asked for during one turn, or turn it down."""
        with self.lock:
            require(not self.busy(), "El operador todavía está trabajando")
            chat = self.current()
            request = chat.get("request")
            require(request, "El operador no ha pedido ningún permiso")
            chat["request"] = None
            label = "Permitido esta vez" if allow else "Permiso no concedido"
            chat["messages"].append({"who": "note", "text": f'{label}: {request["action"]}', "at": time.time()})
            if not allow:
                return self.save(chat)
            task = (f'The user allowed this change for this turn only: {request["action"]}\n'
                    "Make it now, check that it worked and report.")
            self.start(chat, self.prompt(chat, task, request["level"], "", user=False), request["level"])

    def new(self):
        with self.lock:
            require(not self.busy(), "El operador todavía está trabajando")
            chat = self.current()
            chat = {"id": time.strftime("%Y%m%d-%H%M%S"), "session": None, "messages": [], "request": None, "level": "board"}
            self.save(chat)

    def proposal_new(self):
        self.board.require_migrated()
        with self.lock:
            require(not self.busy(), "El operador todavía está trabajando")
            previous = self.current()
            operator_id = previous.get("operator_id") if previous.get("mode") == "proposal" else previous["id"]
            if previous.get("mode") != "proposal":
                self.save(previous)
            chat = {"id": uuid.uuid4().hex, "session": None, "level": "read", "request": None,
                    "operator_id": operator_id, "mode": "proposal", "proposal_state": "idea", "options": [], "proposal": None,
                    "messages": []}
            self.start(chat, self.proposal_prompt(chat, "Inicia la conversación preguntando qué idea quiere proponer la persona."), "read")

    def proposal_restore(self):
        with self.lock:
            require(not self.busy(), "El operador todavía está trabajando")
            chat = self.current()
            require(chat.get("mode") == "proposal" and chat.get("proposal_state") in ("created", "cancelled"),
                    "La propuesta todavía está activa")
            previous = read_json(self.path(chat.get("operator_id"))) if chat.get("operator_id") else None
            require(previous and previous.get("mode") != "proposal", "No se encuentra la conversación del operador")
            self.save(previous)

    def proposal_prompt(self, chat, text):
        group = ("For related drafts return {id,title,summary,scope,members}, with the initiative slug in id "
                 "and complete proposals in members, each with writes. One final member has initiative_plan "
                 "and depends_on every other member. Follow feature-propose for shared decisions and checks. "
                 if self.board.flow.items.get("coordination") else "")
        return (f"Use feature-propose from {self.board.flow.folder.parent / 'feature-propose' / 'SKILL.md'} "
                f"for the project {self.board.root}. Work read-only: never write or register a draft. "
                "Group independent scope decisions in one numbered reply with recommended choices per question "
                "and empty options for a batch. Ask for numbered answers. Resolve missing or dependent choices "
                "separately. When agreed present the complete scope for confirmation. "
                "Return strings: reply in Spanish; state decision or confirm; options as one per line; "
                "proposal empty for decision, otherwise a JSON object with id, title, summary, motivation, scope "
                "(Markdown bullets), impact, areas (array), depends_on (array), visual (boolean). "
                + group + "The board alone registers after confirmation. User: " + text)

    def validate_proposal(self, proposal):
        require(isinstance(proposal, dict), "Propuesta inválida")
        if "members" in proposal:
            require(self.board.flow.items.get("coordination") and isinstance(proposal["members"], list)
                    and len(proposal["members"]) >= 2 and all(isinstance(proposal.get(k), str) and proposal[k].strip()
                    for k in ("id", "title", "summary", "scope")) and ID.fullmatch(proposal["id"]), "Iniciativa inválida")
            for member in proposal["members"]:
                require(isinstance(member, dict) and "members" not in member, "Miembro inválido")
                self.validate_proposal(member)
            return
        for name in ("id", "title", "summary", "motivation", "scope", "impact"):
            require(isinstance(proposal.get(name), str) and proposal[name].strip(), f"Falta {name} en la propuesta")
        require(ID.fullmatch(proposal["id"]), "Identificador de propuesta inválido")
        require(isinstance(proposal.get("visual"), bool), "Visual debe ser booleano")
        for name in ("areas", "depends_on"):
            require(isinstance(proposal.get(name), list) and all(isinstance(v, str) and ID.fullmatch(v) for v in proposal[name]), f"{name} inválido")
        require(proposal["areas"], "La propuesta necesita un área")

    def proposal_entries(self, proposal, entries):
        drafts = proposal.get("members", [proposal])
        ids = {draft["id"] for draft in drafts}
        existing = {item["id"] for item in entries}
        if "members" in proposal:
            require(not any(item.get("initiative") == proposal["id"] for item in entries),
                    "Ya existe una iniciativa con ese identificador")
        require(len(ids) == len(drafts) and ids.isdisjoint(existing), "Ya existe una propuesta con ese identificador")
        for draft in drafts:
            require(set(draft["depends_on"]) <= (existing | ids) - {draft["id"]}, "Dependencia desconocida")
            entry = {key: draft[key] for key in ("id", "title", "areas", "depends_on", "visual")}
            if "members" in proposal:
                entry["initiative"] = proposal["id"]
                entry.update({k: draft[k] for k in ("writes", "initiative_plan") if k in draft})
            entry.update(status="draft", path=f'docs/features/{draft["id"]}', created=date.today().isoformat(), closed=None)
            entries.append(entry)
        if "members" in proposal:
            with tempfile.TemporaryDirectory() as temp:
                candidate = Path(temp) / "index.json"
                write_json(candidate, entries)
                report = json.loads(self.board.workflow(self.board.root, "check-index", "--candidate", str(candidate)))
            return {"overlaps": {path: owners for path, owners in report["overlaps"].items() if ids.intersection(owners)},
                    "batches": [[i for i in batch if i in ids] for batch in report["batches"] if ids.intersection(batch)]}
        return {}

    def proposal_cancel(self):
        with self.lock:
            require(not self.busy(), "El operador todavía está trabajando")
            chat = self.current()
            require(chat.get("mode") == "proposal" and chat.get("proposal_state") != "created", "No hay propuesta para cancelar")
            chat.update(proposal_state="cancelled", proposal=None, options=[])
            self.save(chat)

    def proposal_confirm(self):
        with self.lock, self.board.integration:
            require(not self.busy(), "El operador todavía está trabajando")
            chat = self.current()
            require(chat.get("mode") == "proposal" and chat.get("proposal_state") == "confirm", "No hay propuesta pendiente de confirmación")
            proposal = chat["proposal"]
            self.validate_proposal(proposal)
            root = self.board.root
            index = root / self.board.flow.items["index"]
            created = []
            original = None
            written = None
            try:
                require(self.board.git("branch", "--show-current") == self.board.base, "El proyecto abierto debe estar en la rama principal para registrar propuestas")
                index_rel = str(index.relative_to(root))
                require(not self.board.git("status", "--porcelain", "--", index_rel), "El índice tiene cambios pendientes; consérvalos antes de registrar la propuesta")
                original = index.read_bytes()
                entries = json.loads(original)
                require(isinstance(entries, list), "Índice inválido")
                self.proposal_entries(proposal, entries)
                paths = [index_rel]
                for draft in proposal.get("members", [proposal]):
                    folder = index.parent / draft["id"]
                    require(not (index.parent / "archive" / draft["id"]).exists(), "El identificador ya está archivado")
                    folder.mkdir()
                    created.append(folder)
                    feature = folder / "feature.md"
                    progress = folder / "progress.md"
                    feature.write_text(f'# {draft["title"]}\n\n- Id: `{draft["id"]}`\n\n## Resumen\n\n{draft["summary"]}\n\n## Motivación\n\n{draft["motivation"]}\n\n## Alcance acordado\n\n{draft["scope"]}\n\n## Impacto\n\n{draft["impact"]}\n', encoding="utf-8")
                    progress.write_text(f'# Progreso — {draft["title"]}\n', encoding="utf-8")
                    paths.extend([str(feature.relative_to(root)), str(progress.relative_to(root))])
                require(index.read_bytes() == original, "El índice cambió durante el registro; vuelve a intentarlo")
                write_json(index, entries)
                written = index.read_bytes()
                try:
                    self.board.git("add", "--intent-to-add", "--", *paths[1:])
                    require(index.read_bytes() == written, "El índice cambió durante el registro; vuelve a intentarlo")
                    self.board.git("commit", "--only", "-m", f'docs(features): add {proposal["id"]} proposal', "--", *paths)
                except Exception:
                    self.board.git("reset", "-q", "--", *paths[1:])
                    raise
                created.clear()
                registered = {item["id"] for item in self.board.index() if item.get("status") == "draft"}
                require(all(d["id"] in registered for d in proposal.get("members", [proposal])), "No se pudo verificar el registro")
                chat.update(proposal_state="created", options=[])
            except (WorkflowError, OSError, ValueError) as error:
                if created:
                    if written is not None and index.exists() and index.read_bytes() == written:
                        index.write_bytes(original)
                    for folder in created:
                        shutil.rmtree(folder)
                chat.update(proposal_state="error", options=[])
                chat["messages"].append({"who": "error", "text": f"No se pudo registrar la propuesta: {error}", "at": time.time()})
            self.save(chat)

    def stop(self):
        require(self.busy(), "El operador no está trabajando")
        self.stopped = True
        process = PROCESSES.get(self.ident)
        if process:
            kill_tree(process)

    def start(self, chat, prompt, level):
        self.save(chat)
        log = self.path(chat["id"], ".agent.jsonl")
        self.offset = log.stat().st_size if log.exists() else 0
        self.steps = (None, [])
        self.worker = threading.Thread(target=self.turn, args=(chat["id"], prompt, level), daemon=True)
        self.worker.start()

    def turn(self, ident, prompt, level):
        board = self.board
        self.ident, self.stopped = threading.get_ident(), False
        board.maintenance = level != "read"
        log = self.path(ident, ".agent.jsonl")
        dirs = [board.root, board.worktrees, Path(git_common(board.root))]
        try:
            chat = read_json(self.path(ident))
            fields = PROPOSAL_FIELDS if chat.get("mode") == "proposal" else BOT_FIELDS
            if chat.get("mode") == "setup" and level == "read":
                fields = INTERVIEW_FIELDS
            properties = {field: {"type": "string"} for field in fields}
            if fields == INTERVIEW_FIELDS:
                properties["state"]["enum"] = ["decision", "confirm"]
            result, session = execute(board.args.executor, prompt, {
                "type": "object", "additionalProperties": False, "required": list(fields),
                "properties": properties},
                board.root, board.args.timeout, log, "Feature board · operador", resume=chat.get("session"),
                fields=fields, access={"level": level, "dirs": dirs},
                model=board.model_policy().resolve(board.flow.models.get("operator")))
            string_fields(result, fields)
            require(all(isinstance(result.get(field), str) for field in fields), "El operador devolvió un resultado inválido")
            chat = read_json(self.path(ident))
            chat["session"] = session
            chat["messages"].append({"who": "bot", "text": result["reply"].strip(), "at": time.time(), "level": level})
            if fields == INTERVIEW_FIELDS:
                state = result["state"].strip().casefold()
                # Some executors return a question despite the schema. Keep it read-only.
                if state == "question":
                    state = "decision"
                summary = result["reply"].strip()
                options = [line.strip() for line in result["options"].splitlines() if line.strip()]
                require(summary and state in ("decision", "confirm"), "Respuesta de preparación inválida")
                require(state == "confirm" or 2 <= len(options) <= 4, "Faltan opciones para esta decisión")
                review = {"id": uuid.uuid4().hex, "summary": summary} if state == "confirm" else None
                chat.update(proposal_state=state, options=options, proposal=review)
                return
            if chat.get("mode") == "proposal":
                state = result["state"].strip()
                require(state in ("decision", "confirm"), "Estado de propuesta inválido")
                options = [option.strip() for option in result["options"].splitlines() if option.strip()]
                proposal = json.loads(result["proposal"]) if state == "confirm" else None
                if state == "confirm":
                    self.validate_proposal(proposal)
                    if "members" in proposal:
                        schedule = self.proposal_entries(proposal, self.board.index())
                        waves = " → ".join(", ".join(batch) for batch in schedule["batches"])
                        chat["messages"][-1]["text"] += f"\n\nTandas previstas para la iniciativa · {waves}"
                        for path, owners in schedule["overlaps"].items():
                            chat["messages"][-1]["text"] += f"\n\nArchivo compartido · {path} · {', '.join(owners)}"
                    for draft in proposal.get("members", [proposal]):
                        chat["messages"][-1]["text"] += (f"\n\n**{draft['title']}** (`{draft['id']}`)\n\n"
                            f"{draft['summary']}\n\n{draft['scope']}\n\n"
                            f"Áreas · {', '.join(draft['areas'])}\n\nDependencias · "
                            f"{', '.join(draft['depends_on']) or 'ninguna'}\n\n"
                            f"Visual · {'sí' if draft['visual'] else 'no'}\n\n"
                            f"Impacto · {draft['impact']}")
                        if "members" in proposal:
                            chat["messages"][-1]["text"] += "\n\nArchivos · " + ", ".join(draft["writes"])
                            if plan := draft.get("initiative_plan"):
                                chat["messages"][-1]["text"] += "\n\nValidación conjunta · " + plan["goal"] + "\n" + "\n".join(
                                    ["- " + item for item in plan["shared"]] +
                                    [f"- {name} · {expected}" for name, expected in plan["checks"].items()])
                chat.update(proposal_state=state, options=options, proposal=proposal)
                return
            wanted = result["level"].strip().casefold()
            if wanted in BOT_LEVELS and BOT_LEVELS.index(wanted) > BOT_LEVELS.index(level) and result["action"].strip():
                chat["request"] = {"level": wanted, "action": result["action"].strip()}
        except (WorkflowError, OSError, subprocess.SubprocessError, ValueError) as error:
            chat = read_json(self.path(ident))
            if chat.get("mode") == "proposal":
                chat["proposal_state"] = "error"
            chat["messages"].append({"who": "note" if self.stopped else "error", "at": time.time(),
                                     "text": "Detenido por ti" if self.stopped else str(error)})
        finally:
            if chat.get("mode") == "setup" and level == "board":
                chat.update(session=None, request=None, proposal_state="decision", proposal=None)
                try:
                    if board.setup_step() != chat["setup"]:
                        chat.update(mode="assistant", setup=None, level="board", proposal_state=None)
                    else:
                        chat["messages"].append({"who": "note", "at": time.time(),
                            "text": "El paso sigue pendiente en Git. Puedes revisar el plan y volver a confirmarlo."})
                except (WorkflowError, OSError, subprocess.SubprocessError) as error:
                    chat["messages"].append({"who": "error", "text": str(error), "at": time.time()})
            board.maintenance = False
            with self.lock:
                self.save(chat)
            board.migration(fresh=True)
            self.reschedule()

    def reschedule(self):
        """Give back the quota pauses that waited for the maintenance their timers."""
        board = self.board
        for state in board.states():
            paused = state.get("paused") or {}
            if paused.get("until") and not state.get("running") and state["id"] not in board.timers:
                board.schedule_resume(state["id"], paused["until"])

    def prompt(self, chat, text, level, feature, user=True):
        """The turn's prompt: the rules on the first turn, the board as it is now and the user's message."""
        board = self.board
        parts = []
        if not chat.get("session"):
            parts.append(BOT_RULES)
            if chat.get("setup"):
                parts.append("Preparing this project using the requested skill is part of your operator duties.")
            environment = board.root / "ENVIRONMENT.md"
            parts.append(
                f"Project: {board.root} (principal branch {board.base}); worktrees: {board.worktrees}; executor: "
                f"{board.args.executor}; machine: {platform.platform()}; board installation (never edit): "
                f"{SKILL.parents[3]}; workflow installation (never edit): {board.flow.folder.parents[3]}."
                + (f" The project's required tools are in {environment}." if environment.exists() else "")
                + f" The board keeps each item's state in {board.store}/<id>.json and its agent event stream in "
                f"{board.store}/<id>.agent.jsonl. Read them, never edit them: change an item through the API.")
            if board.url:
                parts.append(
                    f"The board's API is at {board.url}, with the headers X-Board-Token: {board.token} and "
                    "X-Board-Operator: 1: GET /api/state; POST /api/features/<id>/retry, /answer, /resume and "
                    '/pause with the JSON body {"feedback": "now"} or {"feedback": "step"}. '
                    "To recover a stuck or failed item use only the recovery operations, never the state files: "
                    "GET /api/features/<id>/recovery returns {phase, liveness (live|stale|none), lease, stage, "
                    "checkpoint, candidate, last_attempts, workflow_attempts, quarantine, blocker, rev}. "
                    'POST /api/features/<id>/recover {"expect_rev", "expect_stage", "expect_candidate", '
                    '"instruction", "quarantine": [incomplete workflow attempt ids]} resumes it from its checkpoint '
                    "with the instruction for the next role and returns {transition_rev, run_id}; it answers 409 "
                    "when the item changed or its stage is still alive, and never skips validations or approvals. "
                    'POST /api/features/<id>/release {"expect_rev"} moves a running item with no live lease to '
                    'error/orphaned. POST /api/features/<id>/rollback {"to_rev"} restores an earlier state of an '
                    "idle, error or blocked item (Git and worktrees untouched). After recover, call recovery again "
                    "and report it recovered only when rev > transition_rev and the phase is running with a live "
                    "lease or a final phase different from the one before; otherwise report it as pending. A 409 "
                    "means read recovery again, never force it.")
        parts.append(BOT_ACCESS[level] + " " + BOT_ESCALATE)
        if BOARD_PACKAGE_INSTALLER.is_file():
            parts.append(
                f"To install system dependencies from Debian, use sudo -n {BOARD_PACKAGE_INSTALLER} "
                "followed by the exact package names. If this turn is not full access, request full "
                "access and list the packages before running the installer."
            )
        brokers = [f"sudo -n {BOARD_DOCKER_BROKER} restart restarts a stuck Docker engine"] if BOARD_DOCKER_BROKER.is_file() else []
        brokers += [f"sudo -n {BOARD_DIAG_BROKER} [journal|status|ports|kernel] [hours] reads the host's logs and "
                    "status without secrets"] if BOARD_DIAG_BROKER.is_file() else []
        if BOARD_PACKAGE_INSTALLER.is_file() or brokers:
            parts.append(
                ("Other root actions: " + "; ".join(brokers) + ". " if brokers else "")
                + "sudo allows nothing else. Never restart the board's own service, run commands as root through "
                "systemd-run or a shell, edit the board's state files, or put the board token or passwords on a "
                "command line. When something needs another root action, stop and report the impediment, its owner "
                "(the machine's administrator) and the exact command, as a blocker."
            )
        items = [f'- {item["id"]}: {item["status"]} at {item["node"]}' + (f' ({item["detail"]})' if item["detail"] else "")
                 for item in board.snapshot()["features"]]
        parts.append("Items on the board now:\n" + ("\n".join(items) or "none"))
        if feature and ID.fullmatch(feature) and board.state_path(feature).exists():
            state = board.load(feature)
            parts.append(
                f'The user is looking at {feature}: worktree {state["path"]}, branch {state["branch"]}, stage '
                f'{state["stage"]}, state file {board.state_path(feature)}, agent log {board.store / f"{feature}.agent.jsonl"}.'
                + (f' Error: {state["error"]}' if state.get("error") else "")
                + (f' Waiting for the user: {state["blocked"]}' if state.get("blocked") else ""))
        parts.append(("User: " if user else "") + text)
        return "\n\n".join(parts)


def handler(board, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, body, kind="application/json", isolated=False):
            data = body if isinstance(body, bytes) else (
                json.dumps(body, ensure_ascii=False) if kind == "application/json" else body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind if kind.startswith("image/") else f"{kind}; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            if isolated:
                self.send_header("Content-Security-Policy", "sandbox allow-scripts")
                self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def authorized(self, url, header=False):
            # Changes need the header: the query token also reaches the prototype page the board runs in a frame.
            supplied = self.headers.get("X-Board-Token", "") if header else (
                parse_qs(url.query).get("t", [""])[0] or self.headers.get("X-Board-Token", ""))
            return secrets.compare_digest(supplied, token)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/api/ping":
                if self.headers.get("X-Board-Token") and not self.authorized(url, header=True):
                    return self.reply(403, {"error": "Token no válido"})
                return self.reply(200, {"ok": True})
            if not self.authorized(url):
                return self.reply(403, {"error": "Token no válido"})
            try:
                if url.path == "/":
                    return self.reply(200, board_html(hosted=getattr(board.args, "portal_project", False)), "text/html")
                if url.path == "/api/state":
                    return self.reply(200, board.snapshot())
                if url.path == "/api/events":
                    return self.events()
                match = re.fullmatch(r"/api/features/([a-z0-9-]+)/artifacts/([a-z0-9-]+)(?:/(.+))?", url.path)
                if match and ID.fullmatch(match[1]):
                    state = board.load(match[1])
                    if match[3] == "__open__":
                        file, _ = board.artifact(state, match[2])
                        require(file is not None and file.suffix.lower() == ".html", "No existe ese documento HTML")
                        query_token = parse_qs(url.query).get("t", [""])[0]
                        def local(path):
                            if re.match(r"(?:[a-z][a-z0-9+.-]*:|#|/)", path, re.I):
                                return path
                            # The portal's SameSite session cookie is absent on subresource requests
                            # from the sandboxed document's opaque origin. Embed only images that the
                            # existing artifact asset policy permits, in the authenticated response.
                            if not query_token:
                                try:
                                    image = board.asset(state, match[2], unquote(urlparse(html.unescape(path)).path))
                                    encoded = base64.b64encode(image.read_bytes()).decode("ascii")
                                    return f"data:{IMAGES[image.suffix.lower()]};base64,{encoded}"
                                except (WorkflowError, OSError, ValueError):
                                    pass
                            return "./" + quote(html.unescape(path), safe="/") + ("?t=" + quote(query_token, safe="") if query_token else "")
                        text = file.read_text(encoding="utf-8")
                        text = re.sub(r'''(\s(?:src|href)=)(["'])([^"']+)\2''',
                                      lambda m: m[1] + m[2] + html.escape(local(m[3]), quote=True) + m[2], text, flags=re.I)
                        text = re.sub(r'''url\((["']?)([^"')]+)\1\)''',
                                      lambda m: "url(" + m[1] + local(m[2]) + m[1] + ")", text, flags=re.I)
                        return self.reply(200, text, "text/html", isolated=True)
                    if match[3]:
                        image = board.asset(state, match[2], unquote(match[3]))
                        return self.reply(200, image.read_bytes(), IMAGES[image.suffix.lower()])
                    file, _ = board.artifact(state, match[2])
                    require(file is not None, "No existe ese documento")
                    kind = "text/html" if file.suffix == ".html" else "text/plain"
                    return self.reply(200, file.read_bytes(), kind)
                match = re.fullmatch(r"/api/features/([a-z0-9-]+)/recovery", url.path)
                if match and ID.fullmatch(match[1]):
                    return self.reply(200, board.recovery(match[1]))
                if re.fullmatch(r"/api/features/[a-z0-9-]+/diff", url.path):
                    ident = url.path.split("/")[3]
                    return self.reply(200, board.diff(ident), "text/plain")
                return self.reply(404, {"error": "No encontrado"})
            except (WorkflowError, OSError, ValueError) as error:
                return self.reply(409, {"error": str(error)})

        def do_POST(self):
            url = urlparse(self.path)
            if not self.authorized(url, header=True):
                return self.reply(403, {"error": "Token no válido"})
            match = re.fullmatch(r"/api/features/([a-z0-9-]+)/(start|approve|revise|answer|allow|recheck|retry|archive|resume|pause|quota|enqueue|enqueue-group|dequeue|recover|release|rollback)", url.path)
            bot = re.fullmatch(r"/api/bot/(prepare|setup-confirm|send|answer|new|stop|proposal-new|proposal-confirm|proposal-cancel|proposal-restore)", url.path)
            operator = self.headers.get("X-Board-Operator") == "1"
            if url.path not in {"/api/close", "/api/settings", "/api/migrate"} and not bot and (not match or not ID.fullmatch(match[1])):
                return self.reply(404, {"error": "No encontrado"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
                if url.path == "/api/close":
                    board.close(str(payload.get("mode", "idle")))
                elif url.path == "/api/migrate":
                    board.migrate()
                elif url.path == "/api/settings":
                    require(isinstance(payload, dict), "Configuración inválida")
                    board.update_settings(payload)
                elif bot and bot[1] == "setup-confirm":
                    board.bot.confirm_setup(payload.get("review"))
                elif bot and bot[1] == "prepare":
                    board.prepare_project(payload.get("step"))
                elif bot and bot[1] == "send":
                    board.bot.send(str(payload.get("text", "")), str(payload.get("level", "board")),
                                   str(payload.get("feature") or ""))
                elif bot and bot[1] == "answer":
                    board.bot.answer(bool(payload.get("allow")))
                elif bot and bot[1] == "new":
                    board.bot.new()
                elif bot and bot[1].startswith("proposal-"):
                    {"proposal-new": board.bot.proposal_new, "proposal-confirm": board.bot.proposal_confirm,
                     "proposal-cancel": board.bot.proposal_cancel, "proposal-restore": board.bot.proposal_restore}[bot[1]]()
                elif bot:
                    board.bot.stop()
                elif match[2] in {"recover", "release", "rollback"}:
                    operation = {"recover": board.recover_item, "release": board.release_orphan,
                                 "rollback": board.rollback}[match[2]]
                    return self.reply(200, operation(match[1], payload))
                elif match[2] == "enqueue-group":
                    board.queue_initiative(match[1])
                elif match[2] in {"enqueue", "dequeue"}:
                    board.queue_item(match[1], match[2] == "enqueue")
                elif match[2] == "archive":
                    board.archive(match[1])
                elif match[2] == "resume":
                    board.resume(match[1], operator)
                elif match[2] == "pause":
                    board.pause(match[1], str(payload.get("feedback", "")))
                elif match[2] == "quota":
                    board.quota_choice(match[1], str(payload.get("feedback", "")))
                else:
                    board.act(match[1], match[2], str(payload.get("feedback", "")), operator=operator)
                return self.reply(200, board.snapshot())
            except (WorkflowError, OSError, ValueError) as error:
                return self.reply(409, {"error": str(error)})

        def events(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            last, beat = None, time.monotonic()
            try:
                while True:
                    current = json.dumps(board.snapshot(), ensure_ascii=False)
                    if current != last:
                        self.wfile.write(f"data: {current}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        last, beat = current, time.monotonic()
                    elif time.monotonic() - beat > 15:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                        beat = time.monotonic()
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError, FileNotFoundError):
                return

    return Handler


def alive(info):
    if not info:
        return False
    try:
        request = urllib.request.Request(f'http://127.0.0.1:{info["port"]}/api/ping',
                                         headers={"X-Board-Token": info["token"]})
        with urllib.request.urlopen(request, timeout=2) as response:
            return response.status == 200
    except (OSError, KeyError):
        return False


def board_url(info):
    return f'http://127.0.0.1:{info["port"]}/?t={info["token"]}'


def serve(args):
    board = Board(args)
    info_path = board.store / "board.json"
    require(not alive(read_json(info_path)), "El tablero ya está en marcha")
    board.recover()
    board.watch()
    token = secrets.token_urlsafe(24)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(board, token))
    server.daemon_threads = True
    info = {"pid": os.getpid(), "port": server.server_address[1], "token": token,
            "base": board.base, "executor": args.executor, "workflow": str(board.flow.folder), "root": str(board.root)}
    write_json(info_path, info)
    board.url, board.token = f'http://127.0.0.1:{info["port"]}', token
    board.on_close = lambda: threading.Thread(target=server.shutdown).start()
    signal.signal(signal.SIGTERM, lambda *_: board.close("now"))

    def watch_agents():
        while True:
            time.sleep(2)
            board.dispatch()
            for state in board.states():
                try:
                    board.refresh_feed(state)
                except (WorkflowError, OSError, subprocess.SubprocessError, ValueError) as error:
                    print(f'{state["id"]}: {error}', file=sys.stderr, flush=True)
    threading.Thread(target=watch_agents, daemon=True).start()
    print(f"Board at {board_url(info)}", flush=True)
    try:
        server.serve_forever()
    finally:
        if read_json(info_path, {}).get("pid") == os.getpid():
            info_path.unlink(missing_ok=True)
        board.pool.shutdown(wait=False, cancel_futures=True)


def open_board(args):
    root = Path(command("git", "rev-parse", "--show-toplevel", cwd=Path.cwd()))
    store = git_store(root)
    info_path = store / "board.json"
    info = read_json(info_path)
    if alive(info):
        settings = {"base": args.base, "executor": args.executor, "workflow": str(args.workflow.resolve())}
        changed = {key: info[key] for key, value in settings.items() if value and info.get(key) != value}
        if changed:
            print(f"Board already running with {changed}; stop it to change settings.", flush=True)
    else:
        log = store / "board.log"
        options = ["--base", args.base or default_base(), "--executor", args.executor or "codex", "--agents", str(args.agents),
                   "--timeout", str(args.timeout), "--pause-at", str(args.pause_at), "--port", str(args.port),
                   "--workflow", str(args.workflow.resolve())]
        if args.worktrees:
            options += ["--worktrees", str(args.worktrees.resolve())]
        if args.model:
            options += ["--model", args.model, "--effort", args.effort]
        if args.models:
            options += ["--models", str(args.models.resolve())]
        if args.portal_project:
            options.append("--portal-project")
        if args.push:
            options.append("--push")
        platform = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
                    if os.name == "nt" else {"start_new_session": True})
        info_path.unlink(missing_ok=True)
        with log.open("ab") as output:
            process = subprocess.Popen([sys.executable, "-u", str(SCRIPT), *options, "serve"], cwd=root,
                                       stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, **platform)
        deadline = time.monotonic() + 10
        while True:
            require(process.poll() is None, f"The board exited during startup. Log: {log}")
            info = read_json(info_path)
            if info and info.get("pid") == process.pid and alive(info):
                break
            require(time.monotonic() < deadline, f"The board did not start. Log: {log}")
            time.sleep(0.1)
    url = board_url(info)
    if args.browser:
        webbrowser.open(url)
    print(json.dumps({"url": url, "pid": info["pid"], "log": str(store / "board.log")}), flush=True)


def stop_board():
    store = git_store(Path.cwd())
    info = read_json(store / "board.json")
    if not alive(info):
        print("The board is not running.", flush=True)
        return
    request = urllib.request.Request(
        f'http://127.0.0.1:{info["port"]}/api/close', data=json.dumps({"mode": "now"}).encode(), method="POST",
        headers={"X-Board-Token": info["token"], "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request, timeout=10).close()
    except OSError:
        # The board may close before it finishes answering; only force it if it is still up.
        if alive(info):
            try:
                os.kill(info["pid"], signal.SIGTERM)
            except ProcessLookupError:
                pass
    deadline = time.monotonic() + 15
    while alive(info) and time.monotonic() < deadline:
        time.sleep(0.2)
    print(f'Stopped board PID {info["pid"]}.', flush=True)


def record_activity(feature, node, text, nodes, cwd=None, step=False, by=None):
    """Record where an item's work is. step: the board or the orchestrator (by) started a step there, which outranks
    any guess."""
    require(ACTIVITY_ID.fullmatch(feature), "Invalid item ID")
    require(node in nodes, "Report the node of the work in progress: " + ", ".join(nodes))
    path = activity_dir(cwd or Path.cwd()) / f"{feature}.json"
    entry = {"node": node, "text": text, "at": time.time(), **({"step": True} if step else {}), **({"by": by} if by else {})}
    log = (read_json(path, {}) or {}).get("log", [])[-199:] + [entry]
    write_json(path, {**entry, "log": log})


def default_base():
    for name in ("develop", "main", "master"):
        result = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{name}"],
            creationflags=BACKGROUND_FLAGS,
        )
        if result.returncode == 0:
            return name
    return "main"


def board_metrics(store, since=0.0):
    """Per item: calls, agent minutes, uncached input, output, failures, rounds and the versions that ran them."""
    report = []
    states = {path.stem: read_json(path) for directory in (store / "archived", store)
              for path in directory.glob("*.json") if path.name != "board.json"}
    logs = {path.name[:-len(".agent.metrics.jsonl")]: path for path in store.glob("*.agent.metrics.jsonl")
            if "--" not in path.name}
    for ident in sorted(states.keys() | logs.keys()):
        state = states.get(ident) or {}
        path = logs.get(ident)
        rows = [row for row in json_lines(path.read_text(encoding="utf-8", errors="replace")) if isinstance(row, dict)] if path else []
        calls = [row for row in rows if "usage" in row and (row.get("started") or 0) >= since]
        started = state.get("started_at") or state.get("started") or 0
        if not calls and (not state or started < since):
            continue
        roles, versions, known = {}, set(), {}
        current = None
        for row in rows:
            if "usage" in row:
                current = row
            elif "result_at" in row and current is not None and (current.get("started") or 0) >= since:
                role = roles.setdefault(row.get("role") or "?", {"calls": 0, "uncached": 0})
                role["calls"] += 1
                tokens = current.get("tokens") or {}
                role["uncached"] += (tokens.get("input") or 0) - (tokens.get("cached") or 0)
                versions.add(f'{row.get("skills_commit") or "?"}'[:12])
            elif "known_error" in row and (row.get("at") or 0) >= since:
                known[row["known_error"]] = known.get(row["known_error"], 0) + 1
        tokens = [row.get("tokens") or {} for row in calls]
        ledger = workflow_ledger(state, store.parent.parent, Path("docs/features") / ident)
        history = repair_history(state, ledger)
        returns = [entry for entry in history if (entry.get("at") or 0) >= since]
        rounds = repair_rounds(returns)
        handoffs = ledger.get("handoffs") or state.get("handoffs") or []
        defects = [item for item in handoffs if item["outcome"] in ("revise", "polish")]
        findings = ledger.get("findings", state.get("findings")) or {}
        opens = [item for item in findings.values() if item["state"] == "open"]
        expected = {"planner", "implementer", "validator"} | ({"prototyper", "visual"} if state.get("visual") else set())
        first_pass = bool(state.get("integrated_head") and expected <= {event["role"] for event in handoffs}
                          and not opens and not defects and all(event.get("passed") for event in handoffs)
                          and not any(action["action"] in ("revise", "answer", "retry", "diagnose")
                                      for action in state.get("actions", ())))
        if ledger.get("handoffs"):
            # Modern ledgers do not include planning. Count only verdicts from validators actually involved.
            verdicts = [h for h in handoffs if h.get("role") in ("validator", "visual")]
            first_pass = bool(state.get("integrated_head") and verdicts and not opens
                              and all(h.get("outcome") == "accept" and not h.get("problems") for h in verdicts))
        timing_base = Path(state.get("path") or store.parent.parent).resolve() / "docs/features" / ident
        if not timing_base.is_dir():
            timing_base = store.parent.parent.resolve() / "docs/features/archive" / ident
        times, _ = review_file(timing_base / "workflow-timing.json", task_timing, ({}, {}))
        clock = session_timing(times, ledger) or board_timing(state, ledger, state.get("ended_at") or time.time())
        report.append({
            "timing": clock,
            "id": ident, "calls": len(calls), "flow": flow_metrics(state),
            "started_at": started, "mode": state.get("mode"), "visual": state.get("visual"),
            "policy_version": state.get("policy_version"), "contract": state.get("contract"),
            "versions": state.get("versions"), "status": ("cancelled" if state.get("cancelled") else
                "escalated" if state.get("escalated") else "blocked" if state.get("blocked") else
                "exception" if state.get("error") else state.get("stage", "incomplete")),
            "integrated_head": state.get("integrated_head"), "integrated_tree": state.get("integrated_tree"),
            "first_pass": first_pass and not history, "open_findings": opens,
            "defect_returns": len(rounds) if history else len(defects),
            "resubmissions": sum(entry.get("kind") == "repeat" for entry in returns),
            "invalid_returns": sum(entry.get("kind") == "invalid" for entry in returns),
            "self_corrections": sum(len(event.get("self_corrections", ())) for event in handoffs),
            "handoffs": handoffs, "actions": state.get("actions", []),
            "agent_minutes": round(sum((row.get("process_exited") or row["started"]) - row["started"]
                                       for row in calls) / 60, 1),
            "uncached_input": sum((item.get("input") or 0) - (item.get("cached") or 0) for item in tokens),
            "output": sum(item.get("output") or 0 for item in tokens),
            "failed": sum(1 for row in calls if row.get("exit") not in (0, None) or row.get("timed_out")),
            "rounds": {outcome: sum(1 for entry in rounds if entry.get("outcome") == outcome)
                       for outcome in sorted({entry.get("outcome") for entry in rounds})},
            "roles": roles, "known_errors": known, "skills_commits": sorted(versions)})
    return report


def main():
    parser = argparse.ArgumentParser(description="Run the feature board for a workflow skill")
    parser.add_argument("--workflow", type=Path, help="Folder of the skill that publishes the board manifest, such as feature-flow (required to open)")
    parser.add_argument("--base", help="Principal branch (default: develop, main or master)")
    parser.add_argument("--worktrees", type=Path)
    parser.add_argument("--executor", choices=("codex", "claude", "opencode"), help="Default: codex")
    parser.add_argument("--portal-project", action="store_true", help="Check project prerequisites when opening from the portal")
    parser.add_argument("--push", action="store_true", help="Push the principal branch after integrating")
    parser.add_argument("--agents", type=int, default=4, help=argparse.SUPPRESS)
    parser.add_argument("--timeout", type=int, default=3600,
                        help="Seconds an orchestrator turn may run at least (the manifest's turn budget may be longer)")
    parser.add_argument("--model", help="Model selected in the launching session, paired with --effort")
    parser.add_argument("--effort", choices=EFFORTS, help="Reasoning effort selected in the launching session")
    parser.add_argument("--models", type=Path,
                        help="JSON file that replaces model profiles of the manifest, with its models shape")
    parser.add_argument("--pause-at", type=int, default=PAUSE_AT,
                        help="Pause agent sessions while the executor's quota is at or above this percent")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--browser", action="store_true", help="Also open the board in the system browser")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("open")
    actions.add_parser("serve")
    actions.add_parser("stop")
    preview = actions.add_parser("preview", help="Link an existing test environment to this worktree commit")
    preview.add_argument("feature")
    options = preview.add_mutually_exclusive_group(required=True)
    options.add_argument("--url")
    options.add_argument("--clear", action="store_true")
    activity = actions.add_parser("activity")
    activity.add_argument("feature")
    activity.add_argument("node")
    activity.add_argument("text")
    activity.add_argument("--step", action="store_true",
                          help="The orchestrator starts this step: place the item there, forward or back")
    metrics = actions.add_parser("metrics", help="Summarize the agent metrics of this checkout's board as JSON")
    metrics.add_argument("--since", type=date.fromisoformat, help="Only calls from this date (YYYY-MM-DD)")
    metrics.add_argument("--store", type=Path, help="Board store folder (default: this checkout's)")
    args = parser.parse_args()
    if args.action == "preview":
        return set_preview(args.feature, args.url, Path.cwd())
    if args.action == "metrics":
        since = time.mktime(args.since.timetuple()) if args.since else 0.0
        return print(json.dumps(board_metrics(args.store or git_store(Path.cwd()), since), indent=2))
    if args.action == "activity":
        folder = args.workflow or (read_json(git_store(Path.cwd()) / "board.json") or {}).get("workflow")
        require(folder, "Pass --workflow or open the board first")
        return record_activity(args.feature, args.node, args.text, Manifest(folder).reportable,
                               step=args.step, by="orchestrator" if args.step else None)
    if args.action == "stop":
        return stop_board()
    if args.base:
        command("git", "check-ref-format", "--branch", args.base, cwd=Path.cwd())
    require(min(args.agents, args.timeout) > 0 and args.port >= 0, "Limits must be positive")
    require(args.workflow, "Pass --workflow with the folder of the skill that publishes the board manifest")
    require((args.model is None) == (args.effort is None), "Pass --model and --effort together")
    if args.model is not None:
        require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/+-]*", args.model), "Invalid model identifier")
    Manifest(args.workflow)
    if args.action == "open":
        return open_board(args)
    args.base = args.base or default_base()
    args.executor = args.executor or "codex"
    return serve(args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (WorkflowError, OSError, subprocess.SubprocessError, ValueError) as error:
        sys.exit(str(error))
