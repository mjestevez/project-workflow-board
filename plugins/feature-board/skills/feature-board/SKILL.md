---
name: feature-board
description: Open the feature board, a local web page that runs work items through the agent roles of a workflow skill such as Project Workflow's feature-flow, with the approvals given on the web. Use when feature-flow or another skill with a board manifest offers the board, or the user asks for the board.
---

# Feature Board

The board is an optional interface for workflow skills, starting with `feature-flow` of the Project Workflow plugin. It runs one orchestrator agent per feature in noninteractive turns of the host's agent CLI, with the workflow's roles as native subagents, shows the features moving through the flow, and collects the user's approvals and answers on the web. It owns commits, closing and integration.

The whole flow comes from the manifest that the skill publishes (`assets/workflow.json` in its folder): the item registry, the skill's CLI, nodes, the orchestrator's guide, roles, budgets, gates, checks, closing and Git policy. New roles appear on the board without changing it. The board needs the folder of that skill; the skill that hands over gives it. For `feature-flow`, if it did not hand over, resolve it from the installed Project Workflow plugin; if Project Workflow is not installed, stop and say the board needs it.

## Review an implementation

The proposal summary starts with the planned work. Expand Más información for project references, implementation details, reports and metrics. The final review shows the outcome, checks and instructions for trying the change when available. Open Prototipo and Capturas in their own tabs. For an existing review deployment, run `feature-board.py preview <id> --url <url>` in the matching implementation worktree. Only register a URL verified for that commit and reachable from the user's browser. Use synthetic data, omit credentials and session tokens, and keep remote deployments behind their own access control. Use `preview <id> --clear` when retiring the environment. This action only registers a link. It never starts a service or publishes the application.

## Open the board

Pass the current session's selected model ID and reasoning effort as `--model <id> --effort <level>` before `open`. Use the host's actual selection, including any session overrides. If the host does not expose a value, ask the user for that value. Do not infer it from the workflow profiles or a previous session. An already running board keeps its live settings.

Follow [feature-board.md](references/feature-board.md). Run [feature-board.py](scripts/feature-board.py) from the target checkout with `--workflow <skill folder>`, the project's principal branch, the agent CLI of the current host as executor and `--push` when the project's push policy pushes after final checks. Show the URL in the host's built-in browser when available, such as the Claude desktop browser pane; otherwise pass `--browser`. Give the user the URL and end the turn: the user starts items on the board, the board dispatches each stage, and the user approves on the web.

On the board the board's own orchestrator drives each feature: do not run roles or orchestrate in this session while the board drives a feature.
