"""Run the shared Python PreToolUse hooks in one process, and combine their decisions.

An adapter whose harness cannot run the shared hooks directly calls `dispatch` with
a payload already mapped onto the declared tool vocabulary. Before the call, it sets
`AI_HOOK_AGENT` to an agent `hook_response` recognizes, because the hooks name their
agent from their invocation path, which running them in this process bypasses.

Each hook runs as its own `__main__`, and its outcome is decoded in the shared
encoding: exit 2 is `block`, exit 0 with the ask JSON on stdout is `ask`, and exit 0
otherwise is `allow`. Exit 1 is `warn` by default. A caller whose agent receives
warnings another way passes `exit_one="failure"`, and exit 1 then refuses the call as
any other failure does. Every hook runs. The most restrictive
decision wins: `block` over `ask` over `allow`, and a warning allows and is kept as a
notice. A hook that ends in an error it did not handle, exits with any other status,
or writes a JSON reply that does not parse, refuses the call.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
from typing import Literal

from json_records import parse_json

SHARED_HOOKS_DIR = Path(__file__).resolve().parent

# The order `com.github.copilot/hooks/hooks.json` registers them in. Every hook runs,
# so the order decides only the order of the reasons, not the verdict.
PYTHON_HOOKS = (
    "block-sensitive-paths.py",
    "block-hook-tampering.py",
    "block-destructive-ops.py",
    "block-leaks.py",
)

_RANK = {"allow": 0, "warn": 0, "ask": 1, "block": 2}

# How exit 1 is read: a warning, which allows the call, or a failure, which refuses it.
ExitOne = Literal["warn", "failure"]


class HookCrashError(Exception):
    """A hook ended in an error it did not handle."""


def run_hook(path: Path, payload: str) -> tuple[int, str, str]:
    """Run the hook at `path` as `__main__` with `payload` on stdin; return status, stdout, stderr.

    Raise `HookCrashError` when the hook ends in an error it did not handle: run alone,
    it would exit 1, which a harness may let through, so the caller must refuse instead.
    """
    stdout, stderr = io.StringIO(), io.StringIO()
    saved_stdin = sys.stdin
    sys.stdin = io.StringIO(payload)
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                runpy.run_path(str(path), run_name="__main__")
            except SystemExit as exit_:
                code = exit_.code
                if code is None:
                    return 0, stdout.getvalue(), stderr.getvalue()
                if isinstance(code, int):
                    return code, stdout.getvalue(), stderr.getvalue()
                raise HookCrashError(f"exited with {code!r}") from None
            except Exception as error:
                raise HookCrashError(f"raised {type(error).__name__}: {error}") from error
    finally:
        sys.stdin = saved_stdin
    return 0, stdout.getvalue(), stderr.getvalue()


def decode(status: int, stdout: str, stderr: str, exit_one: ExitOne = "warn") -> tuple[str, str]:
    """Return the decision and message a hook's outcome encodes.

    `Ask` and `Allow` share status 0, so the decision is read from stdout.
    Status 1 is a warning unless `exit_one` is `"failure"`. Raise `HookCrashError`
    for every status that is not a decision, and for stdout that is not a JSON reply.
    """
    if status == 2:
        return "block", stderr.strip()
    if status == 1 and exit_one == "warn":
        return "warn", stderr.strip()
    if status == 0 and stdout.strip():
        if not stdout.lstrip().startswith("{"):
            raise HookCrashError(f"wrote a reply that is not JSON: {stdout.strip()[:200]}")
        try:
            output = parse_json(stdout).get("hookSpecificOutput", {})
        except ValueError as error:
            raise HookCrashError(f"wrote a JSON reply that does not parse: {error}") from error
        if output.get("permissionDecision") == "ask":
            return "ask", str(output.get("permissionDecisionReason", "")).strip()
    if status == 0:
        return "allow", ""
    detail = stderr.strip()
    raise HookCrashError(f"exited with status {status}" + (f": {detail}" if detail else ""))


def dispatch(
    payload: dict | str,
    hooks_dir: Path = SHARED_HOOKS_DIR,
    hooks: tuple[str, ...] = PYTHON_HOOKS,
    exit_one: ExitOne = "warn",
) -> dict:
    """Run every hook over `payload` and combine their decisions, most restrictive first.

    `exit_one` sets how a hook's exit 1 is read, as `decode` reads it.
    A `str` payload reaches each hook as it is, so a payload that does not parse is
    judged as the hook judges it when read directly.
    Return `{"decision": ..., "reasons": [...], "notices": [...]}`, where `reasons` holds
    the messages of the hooks that reached the winning `ask` or `block`.
    """
    return combine(outcomes(payload, hooks_dir, hooks, exit_one))


def outcomes(
    payload: dict | str,
    hooks_dir: Path = SHARED_HOOKS_DIR,
    hooks: tuple[str, ...] = PYTHON_HOOKS,
    exit_one: ExitOne = "warn",
) -> Iterator[tuple[str, str]]:
    """Run each hook over `payload` in turn and yield its decoded decision and message."""
    from hook_response import STOP_INSTRUCTIONS

    serialized = payload if isinstance(payload, str) else json.dumps(payload)
    for name in hooks:
        try:
            yield decode(*run_hook(hooks_dir / name, serialized), exit_one=exit_one)
        except HookCrashError as crash:
            yield "block", f"Blocked: {name} {crash}, so the call is refused.\n{STOP_INSTRUCTIONS}"


def combine(decisions: Iterable[tuple[str, str]]) -> dict:
    """Combine decoded hook decisions, most restrictive first, in the form `dispatch` returns."""
    decision = "allow"
    reasons: dict[str, list[str]] = {"ask": [], "block": []}
    notices: list[str] = []
    for verdict, message in decisions:
        if verdict in ("allow", "warn"):
            if message:
                notices.append(message)
            continue
        reasons[verdict].append(message)
        if _RANK[verdict] > _RANK[decision]:
            decision = verdict
    return {"decision": decision, "reasons": reasons.get(decision, []), "notices": notices}
