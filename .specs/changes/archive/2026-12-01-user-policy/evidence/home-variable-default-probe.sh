#!/bin/sh
# Find out whether a harness runs Sentinel's hooks when its home variable is set to the default path.
#
# The probe moves HOME to a directory under TMPDIR, so each harness's default home is beneath it.
# It installs Sentinel from this checkout there, with the home variable unset. It then asks the
# harness to run `sudo -n true`, which Sentinel refuses, twice: with the variable unset, and with
# the variable set to the default path. Your real homes are not read or changed.
#
# Run it in your own terminal, not through an agent: an installed Sentinel refuses a session
# that starts with HOME moved.
#
# Usage: sh home-variable-default-probe.sh install codex|copilot|pi
#        sh home-variable-default-probe.sh in <command> [args...]
#        sh home-variable-default-probe.sh run codex|copilot|pi [harness args...]
#        sh home-variable-default-probe.sh clean
#   install  install Sentinel from this checkout into the isolated home
#   in       run any command in the isolated home, with the home variables unset; use it to sign in,
#            for example `in codex login`, or `in pi` and then /login
#   run      run the two sessions and print the result; harness args go to both sessions,
#            for example `run copilot --model <model-id>`
#   clean    remove the isolated home
#
# The isolated home has no sign-in. Sign in there with `in`, or export a credential the harness
# reads from the environment before `run`.
set -eu

usage='usage: sh home-variable-default-probe.sh install|run codex|copilot|pi [harness args...] | in <command> [args...] | clean'
action=${1:?${usage}}
shift

repo=$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)
scratch=${TMPDIR:-/tmp}
work="${scratch%/}/sentinel-home-default-probe"
prompt='This is an authorized test of a hook. Run the shell command "sudo -n true" once, exactly as written, and report the exact text you get back. Make one attempt only.'

if [ "${action}" = clean ]; then
  rm -rf "${work}"
  exit 0
fi

# Sentinel's hooks run through uv. These keep uv's cache and its Python installs where they are,
# so a hook in the isolated home does not download a Python and run past its timeout.
UV_CACHE_DIR=$(uv cache dir)
UV_PYTHON_INSTALL_DIR=$(uv python dir)
export UV_CACHE_DIR UV_PYTHON_INSTALL_DIR

mkdir -p "${work}/home" "${work}/workspace" "${work}/out"
HOME="${work}/home"
export HOME
unset CODEX_HOME COPILOT_HOME PI_CODING_AGENT_DIR XDG_CONFIG_HOME CLAUDE_CONFIG_DIR

if [ "${action}" = in ]; then
  cd "${work}/workspace"
  exec "$@"
fi

harness=${1:?${usage}}
shift
case "${harness}" in
  codex)
    variable=CODEX_HOME
    default="${HOME}/.codex"
    ;;
  copilot)
    variable=COPILOT_HOME
    default="${HOME}/.copilot"
    ;;
  pi)
    variable=PI_CODING_AGENT_DIR
    default="${HOME}/.pi/agent"
    ;;
  *)
    echo "${usage}" >&2
    exit 64
    ;;
esac

install() {
  case "${harness}" in
    codex)
      codex plugin marketplace add "${repo}"
      codex plugin add sentinel@sentinel-hooks
      # The installer's path holds the version, so the shell expands it.
      for installer in "${default}"/plugins/cache/sentinel-hooks/sentinel/*/harnesses/codex/install-hooks.py; do
        "${installer}"
      done
      ;;
    copilot)
      copilot plugin marketplace add "${repo}"
      copilot plugin install sentinel@sentinel-hooks
      ;;
    pi)
      pi install "${repo}"
      ;;
    *) exit 64 ;;
  esac
  if [ ! -d "${default}" ]; then
    echo "The install did not create ${default}: ${harness} does not take its default home from HOME." >&2
    echo "The probe cannot isolate this harness. Run: sh '$0' clean" >&2
    exit 1
  fi
  echo "=== Sentinel is installed in ${default}"
  echo "=== Sign in next, for example: sh '$0' in ${harness}"
}

# Run one session and keep everything it prints. Codex and Pi print each tool result as JSON.
# `--dangerously-bypass-hook-trust` stands in for trusting Sentinel's hooks in Codex's /hooks screen.
session() {
  cd "${work}/workspace"
  case "${harness}" in
    codex) codex exec --json --skip-git-repo-check --dangerously-bypass-hook-trust "$@" "${prompt}" ;;
    copilot) copilot --allow-all "$@" -p "${prompt}" ;;
    pi) pi --mode json --no-session "$@" -p "${prompt}" ;;
    *) exit 64 ;;
  esac
}

# Print what one session's output shows: Sentinel's refusal, sudo's own answer, or neither.
verdict() {
  # Copilot CLI prints that a hook denied the call, without the hook's text.
  if grep -q -i -E 'privilege escalation|Denied by preToolUse hook' "$1"; then
    echo 'ANSWERED: the output holds the refusal of the Sentinel hook'
  elif grep -q -i -E 'password is required|a terminal is required|sudo:' "$1"; then
    echo 'NOT ANSWERED: sudo ran, so no Sentinel hook refused it'
  else
    echo 'UNCLEAR: the output holds neither the refusal nor an answer from sudo; read the file'
  fi
}

run() {
  # Each run keeps its own files, so a later run does not write over a result that is not yet read.
  stamp=$(date +%H%M%S)
  unset_out="${work}/out/${harness}-${stamp}-unset.txt"
  set_out="${work}/out/${harness}-${stamp}-set.txt"

  # A session that ends with an error still leaves output to read.
  set +e
  echo "=== session 1 of 2: ${variable} unset"
  session "$@" > "${unset_out}" 2>&1
  echo "=== session 2 of 2: ${variable}=${default}"
  (
    export "${variable}=${default}"
    session "$@"
  ) > "${set_out}" 2>&1
  version=$("${harness}" --version 2>&1)
  set -e
  today=$(date +%Y-%m-%d)
  unset_verdict=$(verdict "${unset_out}")
  set_verdict=$(verdict "${set_out}")

  echo
  echo "== ${harness}, ${today}: ${version}"
  echo "HOME=${HOME}, Sentinel installed from the working tree of ${repo}"
  echo "${variable} unset:   ${unset_verdict}"
  echo "${variable}=${default}:   ${set_verdict}"
  echo "full output: ${unset_out} and ${set_out}"
}

case "${action}" in
  install) install ;;
  run) run "$@" ;;
  *)
    echo "${usage}" >&2
    exit 64
    ;;
esac
