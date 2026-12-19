#!/usr/bin/env python3
"""Board guard for the feature board's agent sessions: the orchestrator and the role subagents it launches.

Every executor calls it before a tool runs: Claude Code and Codex as a PreToolUse command hook, OpenCode through the
board's plugin. It reads the hook payload on stdin ({"tool_name", "tool_input", "session_id", "cwd", and the
subagent's name as "agent_type" or "agent"}), and blocks a call with exit code 2 and the reason on stderr when it
would:

- read a file the role may not read (`deny_read` patterns, such as `*.png` or `*/feature_list.json`);
- read more than `max_lines` lines of a file at once, with the read tool or with cat, nl, head, tail or sed in a shell;
- read again lines it already read in this session from a file that has not changed since;
- with `block_git`, change the branch or its history (`git commit`, `push`, `reset`, `rebase`, `merge`, `switch`,
  `checkout` of a branch...): the board owns Git;
- with `protected`, edit a file under those folders (`docs/specs/`): only the board's close changes them;
- with `system`, run a system install or command (`sudo`, `brew`, global installs...), or download from the network:
  a fetcher, package manager or interpreter (`curl`, `wget`, `pip`, `npm`, `python`, `node`...) given an address
  that is not local, such as a script that fetches packages from PyPI into a temporary folder. Unless it is one of
  the `setup` commands of ENVIRONMENT.md or the user allowed that exact command once: the board then leaves a permit
  file in `permits`, which the guard consumes.

With `protect_backend` it lets a command that stops or tears down the worktree's integration backend
(`worktree-integration.sh stop`, `docker compose down`, `docker stop`, `integration-stop`) run, and records it in its
log as a fact: the board starts the backend again before the next role.

Its settings come from the FEATURE_BOARD_GUARD environment variable, a JSON object with those keys and
`max_lines`, `deny_read`, `state`, the folder where it remembers each session's reads, and `log`, a JSON Lines file
where it records every call it checks and what it decided. `roles` gives a subagent, by name, its own `max_lines` and
`deny_read`. Anything it cannot parse is allowed: it is a guard on habits and on the board's ownership of Git, not a
sandbox.
"""
import fnmatch
import hashlib
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

READ_TOOLS = {"read", "view", "view_image"}
SHELL_TOOLS = {"bash", "shell", "local_shell", "exec_command"}
WHOLE_FILE = {"cat", "nl", "less", "more", "bat"}
SEPARATORS = {"&&", "||", ";", "|", "&", "\n"}
# Commands that stop the integration backend the board owns.
BACKEND_STOP = re.compile(
    r"(?:^|[\s;&|(/])(?:worktree-integration\.sh\s+(?:stop|down)\b|integration-stop\b|"
    r"docker(?:-compose|\s+compose)\b[^;&|\n]*\s(?:down|stop|kill|rm)\b|docker\s+(?:stop|kill|rm)\b|"
    r"docker\s+(?:container|network)\s+(?:stop|kill|rm|prune)\b)")
BACKEND_NOTE = ("Stopped or tore down the worktree's integration backend; the board starts it again before the next "
                "role.")
REDIRECTS = {">", ">>", "<<", "<<<", "2>", "&>", "<", "1>", "2>>"}
WRITE_TOOLS = {"edit", "write", "multiedit", "patch", "apply_patch", "notebookedit"}
# Git subcommands that move the branch or rewrite its history.
GIT_CHANGES = {"commit", "push", "reset", "rebase", "merge", "switch", "cherry-pick", "revert", "am", "pull",
               "update-ref", "tag", "filter-branch", "worktree"}
GIT_REASON = ("The board owns Git: never commit, push, reset, rebase, merge or switch branches. Leave the changes in "
              "the worktree; the board checks them and commits after your turn.")
# Programs that can fetch from the network when given an address, and the addresses that stay on this host.
FETCHERS = re.compile(r"curl|wget|aria2c|https?|httpie|pip[0-9.]*|pipx|uv|npm|npx|pnpm|yarn|bun|deno|node|"
                      r"python[0-9.]*|ruby|perl|php|gem|cargo|go|git")
REMOTE = re.compile(r"\b(?:https?|ftp)://(?!(?:localhost|127\.\d+\.\d+\.\d+|0\.0\.0\.0|\[::1\])(?:[:/]|$))", re.I)
SYSTEM_REASON = ("`{command}` is a system install, a download or a system command, which needs the user's permission. End your turn with "
                 "wait user, the exact command in command and why it is needed; the board asks the user and, if they "
                 "allow it, lets that exact command run once.")


def normalized(command):
    return " ".join(str(command).split())


def permit_file(folder, command):
    return Path(folder) / hashlib.sha256(normalized(command).encode()).hexdigest()[:32]


def settings():
    try:
        value = json.loads(os.environ.get("FEATURE_BOARD_GUARD") or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def binary(path):
    """Images and other binary files: the line limit does not apply to them."""
    try:
        with open(path, "rb") as handle:
            return b"\0" in handle.read(8192)
    except OSError:
        return False


def line_count(path):
    with open(path, "rb") as handle:
        return sum(1 for _ in handle)


def denied(path, patterns):
    """The first pattern that matches the path or its name, or None."""
    name = path.as_posix()
    return next((pattern for pattern in patterns
                 if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(path.name, pattern)), None)


# How far over the line limit a whole file may be and still be read at once.
WHOLE_FILE_SLACK = 1.2

class Session:
    """The ranges of each file this session already read, with the file's modification time then."""

    def __init__(self, folder, session):
        self.path = Path(folder) / f"{hashlib.sha256(str(session).encode()).hexdigest()[:24]}.json" if folder else None
        try:
            self.reads = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.is_file() else {}
        except (OSError, ValueError):
            self.reads = {}

    def covered(self, path, start, end):
        stamp = path.stat().st_mtime_ns
        return next(((first, last) for first, last, when in self.reads.get(str(path), [])
                     if when == stamp and first <= start and end <= last), None)

    def record(self, path, start, end):
        if not self.path:
            return
        stamp = path.stat().st_mtime_ns
        kept = [item for item in self.reads.get(str(path), []) if item[2] == stamp]
        self.reads[str(path)] = kept + [[start, end, stamp]]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.reads), encoding="utf-8")
        except OSError:
            pass


class Guard:
    def __init__(self, config, session, cwd, agent=None):
        self.config = config
        self.notes = []
        roles = config.get("roles") if isinstance(config.get("roles"), dict) else {}
        # A subagent the board defined gets its role's read limits; the orchestrator and others the top-level ones.
        own = roles.get(agent) if isinstance(roles.get(agent), dict) else config
        self.limit = int(own.get("max_lines") or 0)
        self.patterns = [item for item in own.get("deny_read", []) if isinstance(item, str)]
        self.session = Session(config.get("state"), session)
        self.cwd = Path(cwd or os.getcwd())
        self.pending = []

    def file(self, name, cwd=None):
        path = Path(name).expanduser()
        path = path if path.is_absolute() else (cwd or self.cwd) / path
        return path.resolve() if path.is_file() else None

    def check(self, path, start=1, count=None):
        """The reason to block reading `count` lines of `path` from `start` (None: to the end), or None."""
        pattern = denied(path, self.patterns) if self.patterns else None
        if pattern:
            return (f"This role may not read {path.name} (`{pattern}`): it is not part of its job, or the workflow "
                    "CLI's context already gives the role what it needs from it.")
        if not self.limit or binary(path):
            return None
        try:
            lines = line_count(path)
        except OSError:
            return None
        start = max(1, start)
        end = lines if count is None else min(lines, start + count - 1)
        if end < start:
            # An empty file or a range past its end reads nothing: there is nothing to repeat or to limit.
            return None
        # A whole file a little over the limit reads in one go: two reads of it would cost more than one.
        whole = count is None and start == 1 and lines <= self.limit * WHOLE_FILE_SLACK
        if end - start + 1 > self.limit and not whole:
            return (f"{path.name} has {lines} lines and this reads {end - start + 1} of them at once. Search it first "
                    f"(grep -n or rg) and read only the range you need, at most {self.limit} lines per read.")
        seen = self.session.covered(path, start, end)
        if seen:
            return (f"Lines {seen[0]}-{seen[1]} of {path.name} were already read in this session and the file has not "
                    "changed since: use what you read instead of reading it again.")
        self.pending.append((path, start, end))
        return None

    def read_tool(self, tool_input):
        name = tool_input.get("file_path") or tool_input.get("filePath") or tool_input.get("path")
        path = self.file(name) if isinstance(name, str) else None
        if not path:
            return None
        offset, limit = tool_input.get("offset"), tool_input.get("limit")
        start = int(offset) if isinstance(offset, (int, float)) and offset > 0 else 1
        return self.check(path, start, int(limit) if isinstance(limit, (int, float)) and limit > 0 else None)

    def shell(self, command, workdir=None):
        if isinstance(command, list):
            command = " ".join(command[2:]) if command[:2] in (["bash", "-lc"], ["bash", "-c"], ["sh", "-c"],
                                                                ["zsh", "-lc"]) else shlex.join(command)
        if not isinstance(command, str):
            return None
        try:
            # A here-document is input, not a list of operands of cat. Preserve
            # shell separators after the terminator, including subsequent real reads.
            lines = iter(command.splitlines(keepends=True))
            headers = []
            for line in lines:
                headers.append(line)
                marker = re.search(r"""<<(-?)\s*(['"]?)(\w+)\2\s*$""", line)
                if marker and not line[:marker.start()].endswith("<"):
                    for body in lines:
                        if (body.lstrip("\t") if marker[1] else body).rstrip("\r\n") == marker[3]:
                            break
            lexer = shlex.shlex("".join(headers), posix=True, punctuation_chars=";&|<>\n")
            lexer.whitespace = " \t\r"
            lexer.whitespace_split = True
            tokens = [part for token in lexer for part in
                      (token.replace("\n", " \n ").split(" ") if re.fullmatch(r"[;&|<>\n]+", token) else [token]) if part]
        except ValueError:
            return None
        cwd = self.file_dir(workdir) or self.cwd
        piped = False
        for words, separator in split(tokens):
            if not words:
                piped = separator == "|"
                continue
            if words[0] == "cd" and len(words) > 1:
                cwd = self.file_dir(words[1], cwd) or cwd
            # A command reading from a pipe prints what another produced, and one writing into a pipe is cut by the
            # next (`nl -ba f | sed -n 10,40p`): only a command that prints a file into the session is a read.
            reason = None if piped or separator == "|" else self.simple(words, cwd)
            if reason:
                return reason
            piped = separator == "|"
        return None

    def file_dir(self, name, cwd=None):
        if not isinstance(name, str):
            return None
        path = Path(name).expanduser()
        path = path if path.is_absolute() else (cwd or self.cwd) / path
        return path.resolve() if path.is_dir() else None

    def simple(self, words, cwd):
        """The reason to block one simple command that prints files, or None."""
        program, args = Path(words[0]).name, operands(words[1:])
        if program in WHOLE_FILE:
            files = [path for path in (self.file(arg, cwd) for arg in args if not arg.startswith("-")) if path]
            return next((reason for reason in (self.check(path) for path in files) if reason), None)
        if program in {"head", "tail"}:
            count, names = 10, []
            items = iter(args)
            for arg in items:
                if arg in {"-n", "--lines"}:
                    count = number(next(items, "10"))
                elif re.fullmatch(r"-n?\+?\d+", arg) or arg.startswith("--lines="):
                    count = number(arg.split("=")[-1].lstrip("-n"))
                elif not arg.startswith("-"):
                    names.append(arg)
            for path in filter(None, (self.file(name, cwd) for name in names)):
                lines = line_count(path)
                start = 1 if program == "head" else max(1, lines - count + 1)
                reason = self.check(path, start, count)
                if reason:
                    return reason
            return None
        if program == "sed" and "-n" in args:
            script = next((arg for arg in args if re.fullmatch(r"\d+(,\d+)?p", arg)), None)
            names = [arg for arg in args if not arg.startswith("-") and arg != script]
            if script:
                first, _, last = script[:-1].partition(",")
                start, end = int(first), int(last or first)
                for path in filter(None, (self.file(name, cwd) for name in names)):
                    reason = self.check(path, start, end - start + 1)
                    if reason:
                        return reason
        return None

    def decide(self, tool, tool_input):
        tool = (tool or "").lower()
        if not isinstance(tool_input, dict):
            return None
        if tool in {"agent", "task", "spawn_agent"} and self.config.get("roles"):
            if any(tool_input.get(key) for key in ("model", "effort", "reasoning_effort", "model_reasoning_effort")):
                return "The board sets each role's model and effort. Launch the named role without overrides."
        if tool in READ_TOOLS:
            return self.read_tool(tool_input)
        if tool in WRITE_TOOLS and self.config.get("protected"):
            return self.protected_write(tool_input)
        if tool in SHELL_TOOLS:
            text = tool_input.get("command") or tool_input.get("cmd")
            text = " ".join(text[2:]) if isinstance(text, list) and text[:1] in (["bash"], ["sh"], ["zsh"]) \
                else shlex.join(text) if isinstance(text, list) else text
            if isinstance(text, str):
                reason = self.ownership(text, tool_input.get("workdir"))
                if reason:
                    return reason
        if tool in SHELL_TOOLS:
            return self.shell(tool_input.get("command") or tool_input.get("cmd"), tool_input.get("workdir"))
        return None

    def protected_write(self, tool_input):
        name = tool_input.get("file_path") or tool_input.get("filePath") or tool_input.get("path")
        if not isinstance(name, str):
            return None
        path = Path(name).expanduser()
        path = (path if path.is_absolute() else self.cwd / path).resolve()
        try:
            relative = path.relative_to(self.cwd.resolve()).as_posix()
        except ValueError:
            return None
        folder = next((item for item in self.config["protected"] if relative.startswith(item)), None)
        return (f"Only the board's close changes {folder}: do not edit it." if folder else None)

    def listed_setup(self, text, workdir):
        """Match the entire invocation before splitting it into shell operations."""
        root = Path(self.config.get("setup_root") or self.cwd).resolve()
        cwd = self.file_dir(workdir) if workdir else self.cwd.resolve()
        if cwd is None or not cwd.is_relative_to(root):
            return False
        command = text.strip()
        if cwd != root:
            command = f"cd {shlex.quote(cwd.relative_to(root).as_posix())} && {command}"
        return command in self.config.get("setup", [])

    def ownership(self, text, workdir=None):
        """The reason to block a shell line that would change Git or install on the system. Stopping the backend is
        noted, not blocked."""
        if self.config.get("protect_backend") and BACKEND_STOP.search(text):
            self.notes.append(BACKEND_NOTE)
        try:
            lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|<>")
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            return None
        listed = self.listed_setup(text, workdir)
        system = [normalized(item) for item in self.config.get("system", []) if isinstance(item, str)]
        piped_from_network = False
        for words, separator in split(tokens):
            if not words:
                continue
            words = [word for word in words if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", word)] or words
            program = Path(words[0]).name
            if self.config.get("block_git") and program == "git":
                sub, index = "", 1
                while index < len(words):
                    word = words[index]
                    # Global options before the subcommand; -C, -c and their kind take the next word.
                    if word in {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}:
                        index += 2
                    elif word.startswith("-"):
                        index += 1
                    else:
                        sub = word
                        break
                if sub in GIT_CHANGES or (sub == "checkout" and "--" not in words) or (
                        sub == "branch" and any(flag in words for flag in ("-d", "-D", "-m", "-M", "-f"))):
                    return GIT_REASON
            line = normalized(" ".join(words))
            if program in {"curl", "wget"} and separator == "|":
                piped_from_network = True
                continue
            downloads = bool(system) and FETCHERS.fullmatch(program) and REMOTE.search(line)
            if (piped_from_network and program in {"sh", "bash", "zsh"}) or (system and not listed and (downloads or any(
                    line == item or line.startswith(item + " ") for item in system))):
                if self.permitted(text):
                    return None
                return SYSTEM_REASON.format(command=normalized(text))
        return None

    def permitted(self, text):
        """Whether the user allowed this exact command once; the permit is consumed."""
        folder = self.config.get("permits")
        if not folder or not permit_file(folder, text).is_file():
            return False
        try:
            permit_file(folder, text).unlink()
        except OSError:
            pass
        return True

    def commit(self):
        for path, start, end in self.pending:
            self.session.record(path, start, end)


def split(tokens):
    """Simple commands of a shell line, each with the separator that ends it."""
    words, skip = [], False
    for token in tokens:
        if token in SEPARATORS:
            yield words, token
            words, skip = [], False
        elif skip:
            skip = False
        elif token in REDIRECTS:
            skip = True
        else:
            words.append(token)
    yield words, None


def operands(args):
    return [arg for arg in args if arg]


def number(text):
    match = re.search(r"\d+", text or "")
    return int(match[0]) if match else 10


def activity_file(value):
    """Keep only a source file's basename, never a path, URL or arbitrary argument."""
    if not isinstance(value, str) or "://" in value:
        return ""
    name = Path(value).name
    return name if re.fullmatch(r"[\w.-]{1,90}\.(?:py|js|ts|tsx|vue|html|css|md|swift|java|kt|sh|json|jsonl|yaml|yml|png|jpg|webp|toml|sql|txt|jsx|mjs|go|rs|ktx|kts)", name) else ""


def python_files(source):
    """Report only literal file operands of inline Python, never its source or printed strings."""
    import ast
    try:
        tree = ast.parse(source[:32000])
    except (SyntaxError, ValueError, RecursionError):
        return ""
    names = []
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call) or not call.args:
            continue
        func = call.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
        if name in {"Path", "open"} and isinstance(call.args[0], ast.Constant):
            filename = activity_file(call.args[0].value)
            if filename and filename not in names:
                names.append(filename)
    return ", ".join(names[:3])


def activity(tool, data):
    """Describe a tool request without persisting commands, prompts, search terms or patch contents."""
    tool = str(tool).lower()
    if isinstance(data, str) and tool == "apply_patch":
        data = {"patch": data}
    data = data if isinstance(data, dict) else {}
    target = activity_file(data.get("file_path") or data.get("filePath") or data.get("path"))
    if tool in READ_TOOLS:
        return "Lee " + (target or ("una captura" if tool == "view_image" else "un fichero"))
    if tool in WRITE_TOOLS:
        patch = data.get("patch") or data.get("input") or data.get("patchText") or data.get("command")
        paths = re.findall(r"^\*\*\* (?:Update|Add|Delete) File: (.+)$", patch, re.M) if isinstance(patch, str) else []
        changes = data.get("changes")
        if isinstance(changes, dict):
            paths.extend(changes)
        elif isinstance(changes, list):
            paths.extend(change.get("path") for change in changes if isinstance(change, dict))
        names = list(dict.fromkeys(filter(None, map(activity_file, paths))))
        return "Edita " + (", ".join(names[:3]) or target or "ficheros")
    if tool not in SHELL_TOOLS:
        return "Usa una herramienta"
    command = data.get("command") or data.get("cmd")
    if isinstance(command, list) and all(isinstance(word, str) for word in command):
        command = shlex.join(command)
    if not isinstance(command, str):
        return "Ejecuta un comando"
    try:
        # Unwrap the executor's shell and skip setup such as cd before the actual operation.
        for _ in range(2):
            header, _, body = command.partition("\n")
            heredoc = re.search(r"<<-?\s*['\"]?(\w+)['\"]?\s*$", header)
            lexer = shlex.shlex(header if heredoc else command, posix=True, punctuation_chars=";&|<>")
            lexer.whitespace_split = True
            words = next((w for w, _ in split(lexer) if w and w[0] not in {"cd", "export", "set"}), [])
            while words and re.match(r"^[A-Za-z_]\w*=", words[0]):
                words.pop(0)
            if not words:
                return "Ejecuta un comando"
            exe = Path(words[0]).name
            if exe not in {"sh", "bash", "zsh"} or len(words) < 3 or words[1] not in {"-lc", "-c"}:
                break
            command = words[2]
    except ValueError:
        return "Ejecuta un comando"
    if exe in {"rg", "grep", "find", "ls", "fd"}:
        if exe in {"find", "ls", "fd"} or "--files" in words:
            return "Busca archivos"
        # Only identify a trailing file after a simple pattern, never the pattern itself.
        args = [word for word in words[1:] if not word.startswith("-")]
        target = activity_file(args[-1]) if len(args) > 1 and not any(
            word.startswith("-") and word not in {"-n", "-i", "-l", "-F", "-r", "--"} for word in words[1:]) else ""
        return "Busca en " + (target or "el código")
    if exe in WHOLE_FILE | {"head", "tail", "sed"}:
        names = [name for word in words[2 if exe == "sed" else 1:] if (name := activity_file(word))]
        return "Lee " + (", ".join(names[:3]) or "un fichero")
    if exe == "git" and len(words) > 1 and words[1] in {"diff", "status", "log", "show", "ls-files"}:
        return "Consulta git " + words[1]
    if re.fullmatch(r"python(?:3(?:\.\d+)?)?", exe) or exe in {"bash", "sh", "node", "${VISUAL_PYTHON:-python}"}:
        args = words[1:]
        while args and args[0] in {"-B", "-u", "-I", "-O", "-E", "-s", "-x", "-euo", "pipefail"}:
            args.pop(0)
        script = activity_file(args[0]) if args else ""
        if script == "workflow.py" and len(args) > 1 and args[1] in {
                "context", "gate", "verify-handoff", "check-visual", "check-tests", "check-delta",
                "handoff", "status", "log", "evidence", "revision", "check-role", "close"}:
            return "Ejecuta workflow " + args[1]
        if script == "dump_portal_screens.py":
            return "Ejecuta dump_portal_screens.py para medir y capturar pantallas"
        if script:
            return "Ejecuta " + exe + " " + script
        if args[:1] == ["-m"] and len(args) > 1 and args[1] in {"pytest", "unittest", "compileall", "py_compile", "json.tool"}:
            return "Ejecuta " + exe + " -m " + args[1]
        if not args or args[0] in {"-c", "-", "-e"}:
            source = body.split("\n" + heredoc[1], 1)[0] if heredoc else ""
            if args[:1] == ["-c"] and len(args) > 1:
                source = args[1]
            files = python_files(source) if source and exe.startswith("python") else ""
            return "Ejecuta código en " + exe + (" sobre " + files if files else "")
    if exe in {"apply_patch", "patch"}:
        return "Edita ficheros"
    if any(Path(word).name == "init.sh" or Path(word).name.startswith("test_") or
           word in {"pytest", "unittest", "test", "test:e2e", "integrationTest"} for word in words):
        return "Ejecuta pruebas"
    if exe in {"python", "python3", "node", "gradlew", "npm", "npx", "pnpm", "swift", "bash"}:
        return "Ejecuta " + exe
    return "Ejecuta un comando"


def record(config, payload, reason, notes=()):
    if not config.get("log"):
        return
    entry = {"at": time.time(), "tool": payload.get("tool_name") or payload.get("tool"), "agent": agent_of(payload),
             "blocked": bool(reason), "reason": reason or ""}
    if entry["agent"]:
        entry["activity"] = activity(entry["tool"], payload.get("tool_input") or payload.get("args"))
    if notes:
        entry["notes"] = list(notes)
    try:
        with open(config["log"], "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def agent_of(payload):
    """The subagent that called the tool, as each executor names it; None for the main session."""
    value = next((payload.get(key) for key in ("agent_type", "agent", "agent_name", "subagent_type")
                  if isinstance(payload.get(key), str) and payload.get(key)), None)
    return value


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0
    config = settings()
    event = payload.get("hook_event_name")
    if event in {"SubagentStart", "SubagentStop"}:
        # Roles run one at a time. Claim a pending request atomically, including between two roles.
        if config.get("pause_dir"):
            folder = Path(config["pause_dir"])
            try:
                (folder / "request").replace(folder / "ready")
            except FileNotFoundError:
                pass
            if event == "SubagentStart" and (folder / "ready").exists():
                # Keep the new role from doing work while the board stops its parent.
                for _ in range(100):
                    if not (folder / "ready").exists():
                        break
                    time.sleep(0.1)
        return 0
    agent = agent_of(payload)
    session = payload.get("agent_id") or payload.get("session_id") or payload.get("sessionID") or "default"
    guard = Guard(config, session, payload.get("cwd"), agent)
    try:
        reason = guard.decide(payload.get("tool_name") or payload.get("tool"), payload.get("tool_input") or payload.get("args"))
    except (OSError, ValueError, TypeError):
        return 0
    record(config, payload, reason, guard.notes)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    guard.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
