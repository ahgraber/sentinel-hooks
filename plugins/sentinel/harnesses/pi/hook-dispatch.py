#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Run the shared Python PreToolUse hooks for Pi, in one process over one payload.

Pi's hook runner passes Pi's own tool names and input. The dispatcher maps them
onto the declared tool vocabulary, runs the hooks through `hooks/hook_dispatch.py`,
and answers the runner the way a single hook does: exit 2 with the reasons on stderr
to refuse, the ask JSON on stdout to ask, exit 1 with notices on stderr to warn,
or exit 0 to allow.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

# harnesses/pi/ -> harnesses/ -> the plugin directory, which holds hooks/.
SHARED_HOOKS_DIR = Path(__file__).resolve().parents[2] / "hooks"
if str(SHARED_HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_HOOKS_DIR))


def refuse(message: str) -> int:
    """Refuse the call with the stop form, even when the instruction text cannot load."""
    try:
        from hook_response import STOP_INSTRUCTIONS
    except Exception:  # noqa: BLE001
        STOP_INSTRUCTIONS = ""  # noqa: N806
    sys.stderr.write(f"{message}\n{STOP_INSTRUCTIONS}\n")
    return 2


try:
    from hook_dispatch import dispatch
    from json_records import parse_json
except Exception as error:  # noqa: BLE001
    # An uncaught import error exits 1, which the runner lets through.
    raise SystemExit(
        refuse(
            f"Blocked: the Pi hook dispatcher could not load ({type(error).__name__}: {error}), so the call is refused."
        )
    ) from None


def normalize(payload: dict) -> dict:
    """Map Pi's tool name and input onto the declared vocabulary.

    Return a passthrough tool's payload unchanged, so the hooks that judge by name
    allow it and the credential scan still reads it. Raise `LookupError` for a tool
    the declaration neither maps nor passes through.
    """
    from guarded_paths import TOOL_VOCABULARY

    tool_name = payload.get("tool_name")
    if not isinstance(tool_name, str) or not tool_name:
        raise LookupError(tool_name)
    mapped = TOOL_VOCABULARY.normalize("pi", tool_name)
    if mapped is None:
        if TOOL_VOCABULARY.is_passthrough("pi", tool_name):
            return payload
        raise LookupError(tool_name)

    tool_input = dict(payload.get("tool_input") or {})
    path = tool_input.get("path")
    if mapped in TOOL_VOCABULARY.group("file") and isinstance(path, str) and path:
        # Pi resolves a relative `path` against the session's working directory.
        cwd = payload.get("cwd") or os.getcwd()
        tool_input["file_path"] = str(Path(cwd, os.path.expanduser(path)))
    return {**payload, "tool_name": mapped, "tool_input": tool_input}


def answer(verdict: dict) -> int:
    """Write `verdict` in the hook contract and return the exit status."""
    if verdict["decision"] == "block":
        sys.stderr.write("\n\n".join(verdict["reasons"]) + "\n")
        return 2
    if verdict["decision"] == "ask":
        reply = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": "\n\n".join(verdict["reasons"]),
            }
        }
        sys.stdout.write(json.dumps(reply))
        return 0
    if verdict["notices"]:
        sys.stderr.write("\n\n".join(verdict["notices"]) + "\n")
        return 1
    return 0


def main() -> int:
    """Read the runner's payload from stdin and answer it in the hook contract.

    Any error here ends in exit 2: the runner lets exit 1 through, and a call the
    hooks could not judge must not run.
    """
    # The hooks infer the agent from their invocation path, which running them in
    # this process bypasses.
    os.environ["AI_HOOK_AGENT"] = "pi"
    try:
        payload = parse_json(sys.stdin.read())
        try:
            normalized = normalize(payload)
        except LookupError as unmapped:
            return refuse(
                f"Blocked: Pi tool {unmapped.args[0]!r} has no declared mapping to the shared security hooks."
            )
        return answer(dispatch(normalized))
    except Exception as error:  # noqa: BLE001
        return refuse(
            f"Blocked: the Pi hook dispatcher failed ({type(error).__name__}: {error}), so the call is refused."
        )


if __name__ == "__main__":
    raise SystemExit(main())
