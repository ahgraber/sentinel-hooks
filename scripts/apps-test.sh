#!/usr/bin/env bash

set -euo pipefail

source "$(dirname -- "${BASH_SOURCE[0]}")/lib/common.sh"

usage() {
  cat << 'USAGE'
Usage: apps-test.sh <shared|claude|codex|copilot|pi|antigravity>

Run one agent app configuration test suite.

Targets:
  shared   Run the tests for the hook modules every agent shares
  claude   Run the Claude hook tests
  codex    Run the Codex hook tests
  copilot  Run the Copilot hook-adapter tests
  antigravity  Run the Antigravity hook-adapter tests
  pi       Run the Pi hook dispatcher, registration, and hooks-extension tests
USAGE
}

# The test tools are pinned in this project's lock; `--locked` fails a stale lock
# rather than resolving new versions. Four workers, not one per core, leave the
# machine usable for other work during a run.
run_pytest() {
  uv run --project "${REPO_ROOT}" --locked pytest -q -n 4 "$@"
}

run_python_suite() {
  local app="${1}"

  echo "==> Testing ${app}"
  run_pytest "${REPO_ROOT}/tests/${app}"
}

run_pi_suite() {
  echo "==> Testing pi"
  run_pytest "${REPO_ROOT}/tests/pi"
  # Quoted so node expands the glob, which it matches against every test file.
  node --test "${REPO_ROOT}/tests/pi/*.test.mjs"
}

main() {
  handle_help "${1:-}"

  if (($# != 1)); then
    usage >&2
    die "expected exactly one app test target"
  fi

  cd "${REPO_ROOT}"

  case "${1}" in
    shared | claude | codex | copilot | antigravity)
      require_cmd uv
      run_python_suite "${1}"
      ;;
    pi)
      require_cmd uv
      require_cmd node
      run_pi_suite
      ;;
    *)
      usage >&2
      die "unknown app test target: ${1}"
      ;;
  esac
}

main "$@"
