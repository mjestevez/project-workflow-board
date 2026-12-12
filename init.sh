#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"
python_bin="${PYTHON:-python3}"
if [[ -z "${PYTHON:-}" ]] && ! "$python_bin" --version >/dev/null 2>&1; then
    python_bin=python
fi
workflow="${FEATURE_FLOW_DIR:-../project-workflow-skills/plugins/project-workflow/skills/feature-flow}"

if [[ ! -f "$workflow/assets/workflow.json" ]]; then
    printf '%s\n' 'Configura FEATURE_FLOW_DIR con la carpeta de la skill feature-flow compatible.' >&2
    exit 1
fi

status=0
"$python_bin" -B scripts/test-feature-board.py "$workflow" || status=$?
"$python_bin" -B scripts/test-board-server.py "$workflow" || status=$?
exit "$status"
