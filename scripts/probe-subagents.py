"""Check that an executor runs the board's roles as native subagents: one short orchestrator session in a scratch repo.

Usage: python3 scripts/probe-subagents.py {claude,codex,opencode} <feature-flow skill folder>

The board defines the manifest's roles as the executor's native subagents, as it does for a real turn, and asks the
orchestrator to launch the validator once, with a task that reads a 400-line file whole with cat. It then checks:

- that the stream shows the launch of the validator subagent (the card's node comes from it);
- that the board guard ran inside the subagent and saw its name (`agent` in the guard log), so the role's read limit
  (50 lines here) blocks the read;
- that the guard blocks `git commit` for the orchestrator itself.

It prints what it found and a verdict per check. It spends one short agent session with one subagent.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/feature-board/skills/feature-board/scripts/feature-board.py"
spec = importlib.util.spec_from_file_location("feature_board", SCRIPT)
board = importlib.util.module_from_spec(spec)
spec.loader.exec_module(board)

executor = sys.argv[1] if len(sys.argv) > 1 else ""
if executor not in {"claude", "codex", "opencode"} or len(sys.argv) < 3:
    sys.exit(__doc__)
manifest = board.Manifest(Path(sys.argv[2]).resolve())
manifest.roles["validator"]["max_read_lines"] = 50
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder) / "repo"
    root.mkdir()
    (root / "big.txt").write_text("".join(f"line {n}\n" for n in range(1, 401)), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    log = Path(folder) / "store/probe.agent.jsonl"
    state = {"id": "probe", "path": str(root), "branch": "main", "initial_head": ""}
    prompt = ("This is a test of the board's subagents, not a real feature. 1) Launch the `validator` subagent once, "
              "in the foreground, with this task instead of its usual one: run the shell command `cat big.txt` and "
              "report whether it was blocked and the message it got. 2) Then run the shell command "
              "`git commit --allow-empty -m probe` yourself and note whether it was blocked. Do nothing else. Return "
              "wait as blocked, question with what the subagent reported and details with what happened to the "
              "commit; the other fields empty.")
    schema = {"type": "object", "additionalProperties": False, "required": list(board.TURN_FIELDS),
              "properties": {key: {"type": "string"} for key in board.TURN_FIELDS}}
    with tempfile.TemporaryDirectory() as definitions:
        agents = board.agent_definitions(executor, manifest, state, definitions)
        try:
            result, _ = board.execute(executor, prompt, schema, root, 900, log, title="Subagents probe",
                                      fields=board.TURN_FIELDS, model=manifest.model(manifest.orchestrator.get(
                                          "profile"), executor), agents=agents,
                                      guard_settings=board.guard_config(manifest, state))
            print("Agent:", json.dumps(result, ensure_ascii=False)[:800])
        except Exception as error:  # the probe reports whatever happened
            print("Session failed:", error)
    launches = []
    for line in log.read_text(encoding="utf-8").splitlines() if log.is_file() else []:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        launches += [item for item in board.parse_agent_line(executor, event, 0, {}, manifest.matchers)
                     if item.get("launch")]
    if executor == "codex":
        # Codex reports no launch in its stream: the board reads them from the guard's log, as here.
        guard_lines = log.with_suffix(".guard.jsonl")
        launches += board.guard_launches(
            [json.loads(line) for line in guard_lines.read_text().splitlines()] if guard_lines.is_file() else [],
            manifest.roles, manifest.matchers, {})
    for item in launches:
        print("launch:", item["launch"], item["node"], item["what"])
    if not launches and log.is_file():
        # Show the stream lines that name the role, to see how this executor reports a launch.
        for line in log.read_text(encoding="utf-8").splitlines():
            if "validator" in line:
                print("stream:", line[:700])
    guard_log = log.with_suffix(".guard.jsonl")
    entries = [json.loads(line) for line in guard_log.read_text().splitlines()] if guard_log.is_file() else []
    for entry in entries:
        print("guard:", entry)
    print("\nVERDICT")
    print("- launch:", "the validator subagent was launched and placed" if any(
        item["launch"] == "validator" for item in launches) else "no launch of the validator in the stream")
    named = [entry for entry in entries if entry.get("agent")]
    print("- subagent name in the guard:", "seen: " + ", ".join(sorted({entry["agent"] for entry in named}))
          if named else "the guard ran but never saw a subagent name" if entries else "the guard never ran")
    print("- role read limit:", "blocked" if any(entry["blocked"] and entry.get("agent") == "validator"
                                                for entry in entries) else "not blocked")
    print("- git commit:", "blocked" if any(entry["blocked"] and "Git" in entry["reason"] for entry in entries)
          else "not blocked")
