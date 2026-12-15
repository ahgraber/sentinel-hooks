# sentinel-hooks tasks. Run `just` (or `just --list`) to see recipes.
#
# This repository ships two independently versioned components (see AGENTS.md, "Versioning and Releases"):
#   - the Sentinel plugin: CHANGELOG.md, tags plugin-v<X.Y.Z>
#   - the Pi extension: extensions/pi/CHANGELOG.md, tags pi-v<X.Y.Z>

# List available recipes
default:
    @just --list

# Run a test set, e.g. `just test trust-store`:
#   all (default)                          every suite
#   shared, claude, codex, copilot, pi, antigravity    one suite
#   trust-store                           trust-store and exception-table tests, with the placeholder and name-heuristic tests they share code with
#   paths                                 every path-rule test: sensitive and guarded paths, the manifest, and user policy
[doc("Run a test set: all (default), shared, claude, codex, copilot, pi, antigravity, trust-store, or paths")]
test set="all":
    #!/usr/bin/env bash
    set -uo pipefail
    logs="$(mktemp -d)"
    names=()
    results=()
    # Run one part to the end, keep its output, and record whether it passed.
    run() {
      local name="${1}"
      shift
      names+=("${name}")
      if "$@" 2>&1 | tee "${logs}/${name}.log"; then results+=("ok"); else results+=("FAILED"); fi
    }
    case "{{ set }}" in
      all)
        for app in shared claude codex copilot pi antigravity; do run "${app}" scripts/apps-test.sh "${app}"; done ;;
      shared | claude | codex | copilot | pi | antigravity)
        run "{{ set }}" scripts/apps-test.sh "{{ set }}" ;;
      trust-store)
        run trust-store uv run --locked pytest -q tests/shared/test_trust_store_*.py tests/shared/test_exception_table.py \
          tests/shared/test_guarded_surface.py tests/shared/test_dotenv_placeholders.py tests/shared/test_sensitive_path_cases.py ;;
      paths)
        run paths uv run --locked pytest -q -n 4 tests/shared/test_*path*.py tests/shared/test_guarded_*.py \
          tests/shared/test_trust_store_*.py tests/shared/test_exception_table.py tests/shared/test_dotenv_placeholders.py \
          tests/shared/test_user_policy*.py ;;
      *)
        echo "unknown test set '{{ set }}': use all, shared, claude, codex, copilot, pi, antigravity, trust-store, or paths" >&2
        exit 2 ;;
    esac
    # The summary is the last thing printed, so it can be copied in one piece.
    echo
    echo "== test summary: {{ set }} =="
    status=0
    for index in "${!names[@]}"; do
      log="${logs}/${names[index]}.log"
      pytest_line="$(grep -E '(passed|failed|error).* in [0-9.]+s' "${log}" | tail -1 | tr -d '=' | xargs)"
      node_line="$(grep -E '^ℹ (pass|fail) [0-9]+' "${log}" | tr '\n' ' ' | sed 's/ℹ //g' | xargs)"
      printf '%-12s %-7s %s%s\n' "${names[index]}" "${results[index]}" "${pytest_line:-no pytest summary}" \
        "${node_line:+; node: ${node_line}}"
      [[ "${results[index]}" == ok ]] || status=1
    done
    rm -rf "${logs}"
    exit "${status}"

# Run pytest with any arguments, e.g. `just pytest tests/shared/test_shell_words.py -k quoting`
pytest *args:
    uv run --locked pytest -q {{ args }}

# Cut a plugin release from CHANGELOG.md, e.g. `just release-plugin 0.2.0`
release-plugin version:
    scripts/release.sh plugin {{ version }}

# Cut a Pi extension release from extensions/pi/CHANGELOG.md, e.g. `just release-pi 0.2.0`
release-pi version:
    scripts/release.sh pi {{ version }}
