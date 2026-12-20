#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:---quick}" in
  --quick|--full)
    mode=${1:---quick}
    out="local-results-$(date +%Y%m%d-%H%M%S)"
    flags=()
    if [[ $mode == --full ]]; then flags+=(--full); fi
    python3 run.py "${flags[@]}" --out "$out" --jobs "${JOBS:-1}"
    if [[ $mode == --full ]]; then python3 inspect_choices.py "$out"; fi
    python3 report.py "$out"
    printf 'Results: %s\n' "$out" ;;
  --plot-only) python3 report.py results ;;
  *) printf 'Usage: ./run.sh [--quick|--full|--plot-only]\n' >&2; exit 2 ;;
esac
