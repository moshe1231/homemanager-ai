#!/usr/bin/env bash
# Disposable Hermes contract harness. No network or production state is mounted.
# Code/runtime mounts are read-only; HOME and HERMES_HOME are temporary synthetic data.
# Usage: scripts/hermes_contract.sh [bl104|bl105|bl106|all]
# New evidence ONLY: .ci-artifacts/hermes-contract/run.*/ (never spikes/results).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WHAT="${1-all}"
if (( $# > 1 )); then
  echo "usage: $0 [bl104|bl105|bl106|all]" >&2
  exit 2
fi
case "$WHAT" in
  bl104|bl105|bl106|all) ;;
  *) echo "unknown target $WHAT" >&2; exit 2 ;;
esac
HERMES_SRC="${HHM_HERMES_SRC:-$HOME/.hermes/hermes-agent}"

PY_RT="${HHM_PY_RT:-}"
if [[ -z "$PY_RT" ]]; then
  shopt -s nullglob
  runtimes=("$HOME"/.hermes/tools/python-3.14.*/)
  (( ${#runtimes[@]} > 0 )) || { echo "Hermes runtime not found" >&2; exit 2; }
  PY_RT="${runtimes[0]%/}"
fi
VENV="${HHM_HERMES_VENV:-}"
if [[ -z "$VENV" ]]; then
  VENV="$("$PY_RT/bin/python3" -B -I -c '
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from pm.environments import committed_venv
print(committed_venv(Path(sys.argv[1]).resolve()))' "$HERMES_SRC")"
fi
[[ -x "$PY_RT/bin/python3" && -x "$VENV/bin/python" ]] || { echo "Hermes runtime not found" >&2; exit 2; }

RESULTS_ROOT="${HHM_RESULTS_ROOT:-$ROOT/.ci-artifacts/hermes-contract}"
mkdir -p "$RESULTS_ROOT"
RESULTS="$(mktemp -d "$RESULTS_ROOT/run.XXXXXXXXXXXX")"
RESULTS="$(cd "$RESULTS" && pwd)"
RUN_ID="${RESULTS##*/}"
WORK="$(mktemp -d -p "${TMPDIR:?set TMPDIR to a disposable scratch directory}" hhm-harness.XXXXXXXXXXXX)"
cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT
mkdir -p "$WORK/work"
printf 'run_id: %s\nresults_dir: %s\n' "$RUN_ID" "$RESULTS"

run() {
  local script="$1"
  docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,exec,size=256m \
    -v "$PY_RT:$PY_RT:ro" -v "$VENV:$VENV:ro" -v "$HERMES_SRC:/opt/hermes:ro" \
    -v "$ROOT/spikes/hermes_harness:/opt/spike:ro" -v "$WORK/work:/work" \
    -e HOME=/work/home -e HERMES_HOME=/work/home/.hermes -e HHM_WORK=/work \
    -e "HHM_RUN_ID=$RUN_ID" -e "HHM_TARGET=$WHAT" \
    -e HHM_HOST_HERMES_HOME_FORBIDDEN="$HOME/.hermes" \
    -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/opt/hermes -e HERMES_DISABLE_LAZY_INSTALLS=1 \
    -e TMPDIR=/tmp -e TZ=UTC -w /opt/hermes \
    debian:bookworm-slim "$VENV/bin/python" "/opt/spike/$script" \
    >"$RESULTS/${script%.py}.log" 2>&1
}

case "$WHAT" in
  bl105) run bl105_yolo.py; run bl105_dispatcher.py; names=(bl105.json bl105_dispatcher.json) ;;
  bl104|bl106) run bl104_bl106_gateway.py; names=(bl104_bl106.json) ;;
  all) run bl105_yolo.py; run bl105_dispatcher.py; run bl104_bl106_gateway.py
       names=(bl105.json bl105_dispatcher.json bl104_bl106.json) ;;
  *) echo "unknown target $WHAT" >&2; exit 2 ;;
esac
python3 "$ROOT/spikes/hermes_harness/result_contract.py" --check-only "$WORK/work/out" "$RUN_ID" "$WHAT"
for name in "${names[@]}"; do
  [[ -f "$WORK/work/out/$name" ]] || { echo "missing result: $name" >&2; exit 1; }
  cp "$WORK/work/out/$name" "$RESULTS/$name"
done
python3 "$ROOT/spikes/hermes_harness/result_contract.py" "$RESULTS" "$RUN_ID" "$WHAT"
printf 'results: %s\n' "$RESULTS"
