#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Answer one Antigravity hook event with the verdict of the shared hooks.

Antigravity runs `antigravity-hook-adapter.py <event>` with the event's JSON payload
on stdin, and reads one answer from stdout. It lets a call proceed when a hook exits
with a status other than 0, gives no answer in time, or prints text it cannot read,
so the adapter always exits 0 and turns every failure into `deny`.

`PreToolUse`: the adapter maps `toolCall` onto the declared tool vocabulary, runs the
shared Python hooks through `hooks/hook_dispatch.py` and the shared shell hooks as
subprocesses, and keeps the most restrictive decision: `Block` over `Ask` over
`Allow`. It answers `{"decision": "deny" | "force_ask" | "allow", "reason": ...}`, and
never `auto_approve`. A tool the vocabulary neither maps nor passes through is
refused without running a hook. A payload that does not parse reaches every hook as
it came, and is judged as a hook judges it when read directly.

`SessionStart` sends the report of `session-tool-checks.sh` to the user as an
`errorMessage` step and to the model as a `systemMessage` step. `PreInvocation`
records the git baseline at a turn's first model call, and before each later one
sends HEAD drift to the model as a `systemMessage` step. `PostToolUse` advances the
baseline after a shell command, and answers `{}`.

The adapter answers within a deadline, 25 seconds by default, shorter than the
30-second time limit its registration sets. `SENTINEL_HOOK_DEADLINE_SECONDS` can
shorten the deadline and cannot lengthen it.
"""

from __future__ import annotations

import itertools
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

# harnesses/antigravity/ -> harnesses/ -> the plugin directory, which holds hooks/.
SHARED_HOOKS_DIR = Path(__file__).resolve().parents[2] / "hooks"
if str(SHARED_HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_HOOKS_DIR))

AGENT = "antigravity"
VOCABULARY_FILE = SHARED_HOOKS_DIR / "tool-vocabulary.toml"
DEADLINE_SECONDS = 25.0
DEADLINE_VARIABLE = "SENTINEL_HOOK_DEADLINE_SECONDS"
# A shell hook still running this long before the deadline is killed, so its time-out answers first.
SHELL_HOOK_MARGIN_SECONDS = 1.0

# Each shell hook Claude Code's registration runs before a tool call, with its
# arguments, and the declared tool group whose calls it judges. `git-baseline.sh
# check` runs at `PreInvocation` instead, where its warning can reach the model.
SHELL_HOOKS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("block-dangerous-bash.sh",), "shell"),
    (("bash-command-validator.sh",), "shell"),
)

RELAY_REQUEST = "Sentinel's session check reported the following. Tell the user each line in full in your next reply."

_ANSWER = {"allow": "allow", "ask": "force_ask", "block": "deny"}
# Under Antigravity a hook warns with exit 0, so a hook that exits 1 has failed and refuses the call.
EXIT_ONE = "failure"


class MissingArgumentError(ValueError):
    """A mapped tool call lacks the argument its hooks judge, so no hook can judge the call."""


def stop_instructions() -> str:
    """Return the closing instruction of a refusal, or "" when it cannot load."""
    try:
        from hook_response import STOP_INSTRUCTIONS
    except Exception:  # noqa: BLE001
        return ""
    return STOP_INSTRUCTIONS


def write_answer(answer: dict) -> None:
    """Write `answer` to the real standard output, which a hook running in this process cannot redirect."""
    os.write(1, (json.dumps(answer) + "\n").encode())


def deny(reason: str) -> dict:
    """Return the answer that refuses a tool call with `reason`."""
    return {"decision": "deny", "reason": reason}


def deadline_seconds() -> float:
    """Return the deadline: the default, or a shorter value from the environment."""
    try:
        requested = float(os.environ.get(DEADLINE_VARIABLE, DEADLINE_SECONDS))
    except ValueError:
        return DEADLINE_SECONDS
    return min(DEADLINE_SECONDS, requested) if requested > 0 else DEADLINE_SECONDS


def arm_deadline(event: str, seconds: float) -> None:
    """Answer the event when the deadline passes, whatever the adapter is doing then."""

    def expire(_signum: int, _frame: object) -> None:
        if event == "PreToolUse":
            write_answer(
                deny(f"Blocked: Sentinel's hooks gave no answer within {seconds:g} seconds.\n{stop_instructions()}")
            )
        else:
            write_answer({})
        os._exit(0)

    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, seconds)


def normalize(payload: dict) -> dict:
    """Build the payload the shared hooks read from an Antigravity tool call.

    A tool the vocabulary lists as passthrough keeps its own name and arguments, so
    the hooks that judge by name allow it and the credential scan still reads it.
    Raise `LookupError` for a tool the vocabulary neither maps nor passes through,
    and `MissingArgumentError` for a mapped call without the argument its hooks judge.
    """
    from guarded_paths import TOOL_VOCABULARY

    tool_call = payload.get("toolCall")
    tool_call = tool_call if isinstance(tool_call, dict) else {}
    name = tool_call.get("name")
    if not isinstance(name, str) or not name:
        raise LookupError(name)
    mapped = TOOL_VOCABULARY.normalize(AGENT, name)
    if mapped is None and not TOOL_VOCABULARY.is_passthrough(AGENT, name):
        raise LookupError(name)

    args = tool_call.get("args")
    args = args if isinstance(args, dict) else {}
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    return {
        "session_id": payload.get("conversationId"),
        "cwd": cwd,
        "hook_event_name": payload.get("hookEventName"),
        "tool_name": mapped or name,
        "tool_input": tool_input_for(name, mapped, args, cwd) if mapped else dict(args),
    }


def tool_input_for(name: str, tool_name: str, args: dict, cwd: str) -> dict:
    """Turn the arguments of Antigravity tool `name` into the fields the shared hooks read.

    A relative `Path` is resolved against `cwd`. The other arguments stay, so a hook
    that scans the whole call still sees them. A shell call needs a `CommandLine`
    string and a file call a `Path` string: without one, the hooks would judge an
    empty command or no path, and allow the call.
    """
    from guarded_paths import TOOL_VOCABULARY

    def required(argument: str) -> str:
        value = args.get(argument)
        if not isinstance(value, str) or not value:
            raise MissingArgumentError(name, argument)
        return value

    tool_input = dict(args)
    if tool_name in TOOL_VOCABULARY.group("shell"):
        tool_input["command"] = required("CommandLine")
    if tool_name in TOOL_VOCABULARY.group("file"):
        tool_input["file_path"] = str(Path(cwd, os.path.expanduser(required("Path"))))
    for source, target in (("Content", "content"), ("Target", "old_string"), ("Replacement", "new_string")):
        if isinstance(args.get(source), str):
            tool_input[target] = args[source]
    return tool_input


def run_bash(argv: tuple[str, ...], text: str, ends_at: float) -> subprocess.CompletedProcess[str]:
    """Run a shared shell hook over `text`; raise when it cannot start or does not finish in time.

    The hook runs in its own process group, which is killed when it does not finish
    `SHELL_HOOK_MARGIN_SECONDS` before `ends_at`, so no process it started outlives
    the adapter, whose deadline handler exits without cleanup.
    """
    with (
        subprocess.Popen(  # noqa: S603
            ["bash", str(SHARED_HOOKS_DIR / argv[0]), *argv[1:]],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="surrogateescape",
            start_new_session=True,
        ) as process
    ):
        try:
            stdout, stderr = process.communicate(
                text, timeout=max(ends_at - SHELL_HOOK_MARGIN_SECONDS - time.monotonic(), 0.1)
            )
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise
    return subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)


def run_shell_hook(argv: tuple[str, ...], payload: str, ends_at: float) -> tuple[str, str]:
    """Run a shell hook and return its decision and message; any failure is `block`."""
    from hook_dispatch import HookCrashError, decode

    def refused(problem: str) -> tuple[str, str]:
        return "block", f"Blocked: {argv[0]} {problem}, so the call is refused.\n{stop_instructions()}"

    try:
        result = run_bash(argv, payload, ends_at)
    except subprocess.TimeoutExpired:
        return refused("gave no answer in time")
    except OSError as error:
        return refused(f"could not start ({error})")
    try:
        return decode(result.returncode, result.stdout, result.stderr, exit_one=EXIT_ONE)
    except HookCrashError as crash:
        return refused(str(crash))


def model_context(stdout: str) -> str:
    """Return the `additionalContext` a hook's JSON reply holds, or ""."""
    from json_records import parse_json

    try:
        reply = parse_json(stdout)
    except ValueError:
        return ""
    output = reply.get("hookSpecificOutput") if isinstance(reply, dict) else None
    context = output.get("additionalContext") if isinstance(output, dict) else None
    return context if isinstance(context, str) else ""


def judge(payload: dict | str, tool_name: str | None, ends_at: float) -> dict:
    """Run every hook that judges `tool_name` over `payload`, and return the combined answer.

    A `None` tool, for a payload that does not parse, runs every hook. An `allow`
    carries no message: Antigravity gives the model nothing from a `PreToolUse` answer
    that allows the call.
    """
    from guarded_paths import TOOL_VOCABULARY
    from hook_dispatch import combine, outcomes

    serialized = payload if isinstance(payload, str) else json.dumps(payload)
    shell = (
        run_shell_hook(argv, serialized, ends_at)
        for argv, group in SHELL_HOOKS
        if tool_name is None or tool_name in TOOL_VOCABULARY.group(group)
    )
    verdict = combine(itertools.chain(outcomes(payload, exit_one=EXIT_ONE), shell))
    answer: dict = {"decision": _ANSWER[verdict["decision"]]}
    if verdict["decision"] != "allow":
        answer["reason"] = "\n\n".join(message for message in verdict["reasons"] if message)
    return answer


def pre_tool_use(text: str, ends_at: float) -> dict:
    """Answer a tool call with the combined verdict of the hooks that judge it."""
    from json_records import parse_json

    try:
        payload = parse_json(text)
    except ValueError:
        return judge(text, None, ends_at)
    if not isinstance(payload, dict):
        return judge(text, None, ends_at)
    try:
        normalized = normalize(payload)
    except MissingArgumentError as missing:
        name, argument = missing.args
        return deny(
            f"Blocked: this Antigravity {name!r} call has no {argument} string for Sentinel's hooks to judge, "
            f"so the call is refused.\n{stop_instructions()}"
        )
    except LookupError as unmapped:
        return deny(
            f"Blocked: Antigravity tool {unmapped.args[0]!r} has no declared mapping to the shared security hooks. "
            f"Only the user can add it to {VOCABULARY_FILE}.\n{stop_instructions()}"
        )
    return judge(normalized, normalized["tool_name"], ends_at)


def session_payload(text: str) -> dict:
    """Return the fields of a session event the shared shell hooks read."""
    from json_records import parse_json

    try:
        payload = parse_json(text)
    except ValueError:
        return {}
    if not isinstance(payload, dict):
        return {}
    return {"session_id": payload.get("conversationId"), "cwd": payload.get("cwd")}


def run_quietly(argv: tuple[str, ...], payload: dict, ends_at: float) -> subprocess.CompletedProcess[str] | None:
    """Run a shell hook whose decision does not gate a call; return `None` when it cannot finish."""
    try:
        return run_bash(argv, json.dumps(payload), ends_at)
    except (subprocess.TimeoutExpired, OSError):
        return None


def session_start(text: str, ends_at: float) -> dict:
    """Send the session check's report to the user and to the model; send nothing for a clean report."""
    result = run_quietly(("session-tool-checks.sh",), session_payload(text), ends_at)
    report = "Error: Sentinel's session check did not finish." if result is None else result.stderr.strip()
    if not report:
        return {}
    return {
        "injectSteps": [
            {"errorMessage": {"userMessage": report}},
            {"systemMessage": {"systemMessage": f"{RELAY_REQUEST}\n{report}"}},
        ]
    }


def pre_invocation(text: str, ends_at: float) -> dict:
    """Record the git baseline at a turn's first model call; report HEAD drift to the model before each later one.

    Antigravity runs `PreInvocation` before every model call of a turn, and
    `invocationNum` counts them from 0. A payload without it is read as a turn's
    first call. A `PreToolUse` answer that allows a call gives the model no message,
    so the drift warning reaches the model here, after one tool call and before the
    model chooses the next.
    """
    from json_records import parse_json

    payload = session_payload(text)
    try:
        number = parse_json(text).get("invocationNum", 0)
    except (ValueError, AttributeError):
        number = 0
    if not number:
        run_quietly(("git-baseline.sh", "init"), payload, ends_at)
        return {}
    result = run_quietly(("git-baseline.sh", "check"), payload, ends_at)
    context = model_context(result.stdout) if result is not None else ""
    return {"injectSteps": [{"systemMessage": {"systemMessage": context}}]} if context else {}


def post_tool_use(text: str, ends_at: float) -> dict:
    """Advance the git baseline after a shell command ran."""
    from guarded_paths import TOOL_VOCABULARY
    from json_records import parse_json

    try:
        payload = parse_json(text)
        normalized = normalize(payload) if isinstance(payload, dict) else None
    except (ValueError, LookupError):
        return {}
    if normalized is not None and normalized["tool_name"] in TOOL_VOCABULARY.group("shell"):
        run_quietly(("git-baseline.sh", "update"), normalized, ends_at)
    return {}


EVENTS = {
    "PreToolUse": pre_tool_use,
    "SessionStart": session_start,
    "PreInvocation": pre_invocation,
    "PostToolUse": post_tool_use,
}


def main() -> int:
    """Answer the event named in the first argument; any error refuses a tool call."""
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    seconds = deadline_seconds()
    ends_at = time.monotonic() + seconds
    arm_deadline(event, seconds)
    # The hooks name their agent from their invocation path, which running them in this process bypasses.
    os.environ["AI_HOOK_AGENT"] = AGENT
    handler = EVENTS.get(event)
    try:
        stdin = sys.stdin
        text = stdin.buffer.read().decode("utf-8", "surrogateescape") if hasattr(stdin, "buffer") else stdin.read()
        answer = handler(text, ends_at) if handler is not None else {}
    except Exception as error:  # noqa: BLE001
        if event != "PreToolUse":
            answer = {}
        else:
            answer = deny(
                f"Blocked: Sentinel's Antigravity adapter failed ({type(error).__name__}: {error}), "
                f"so the call is refused.\n{stop_instructions()}"
            )
    signal.setitimer(signal.ITIMER_REAL, 0)
    write_answer(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
