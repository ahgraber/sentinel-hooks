#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Report shell-pin warnings, manifest defects, and settings that defeat the hooks at session start."""

import json
import os
from pathlib import Path
import shutil
import sys

from configuration_floor import floor_findings
from guarded_paths import ManifestError, load_policy, load_user_policy, user_policy_path
from hook_response import CLAUDE, CODEX, COPILOT, PI, invoking_agent
from json_records import parse_json

# These agents show the user a session hook's `systemMessage`, and not its standard error on exit 0.
# Pi does so through the extension that runs its hooks.
SYSTEM_MESSAGE_AGENTS = frozenset({CLAUDE, CODEX, PI})
# `COPILOT` names VS Code and Copilot CLI. VS Code shows the user none of a session hook's output and
# gives the model its `additionalContext`, so the model is asked to pass the report on. Copilot CLI
# shows the user nothing on exit 0 and gives the model nothing.
RELAY_REQUEST = (
    "Sentinel's session check found the settings below. Tell the user each warning in full in your next reply."
)


def shell_pin_warnings() -> list[str]:
    """Return one warning when Claude Code's shell pin does not name a bash, else an empty list."""
    pin = os.environ.get("CLAUDE_CODE_SHELL", "")
    executable = shutil.which(pin) if pin else None
    if executable and "bash" in Path(executable).name:
        return []
    return [f"CLAUDE_CODE_SHELL is {pin or 'unset'}. Set it to a bash so tool commands match the Bash lexer."]


_UNTIL_REPAIRED = (
    "Mutating calls will ask for approval until it is repaired, or be refused where the agent cannot prompt."
)


def policy_report() -> tuple[list[str], list[str]]:
    """Return the load failure of each policy file, and the findings of the policy when the manifest loads.

    Each file is reported apart from the other, so a manifest that does not
    load does not hide a user policy that does not load.
    """
    errors = []
    location = user_policy_path()
    try:
        load_user_policy(location)
    except ManifestError as exc:
        errors.append(
            f"the user policy {location} could not be loaded: {exc}. "
            f"Its declarations are not in force. {_UNTIL_REPAIRED}"
        )
    policy = load_policy()
    fault, findings = policy.error, []
    if fault is None:
        try:
            findings = policy.validate()
        except OSError as exc:
            fault = str(exc)
    if fault is not None:
        errors.append(f"guarded-paths.toml could not be loaded: {fault}. {_UNTIL_REPAIRED}")
    return errors, findings


def main() -> int:
    """Read the SessionStart payload from stdin and report each finding by the route the agent shows the user.

    A policy file that does not load does not stop the report of the harness settings.
    """
    try:
        payload = parse_json(sys.stdin.read())
    except (ValueError, OSError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    agent = invoking_agent(payload=payload)
    warnings = shell_pin_warnings() if agent == CLAUDE else []
    errors, findings = policy_report()
    warnings.extend(f"guarded-paths.toml: {finding}" for finding in findings)
    project = payload.get("cwd")
    try:
        warnings.extend(
            floor_findings(Path.home(), Path(project if isinstance(project, str) else os.getcwd()), os.environ)
        )
    except (OSError, ValueError, RecursionError) as exc:
        warnings.append(f"configuration-floor.toml could not be read: {exc}. No harness settings were checked.")
    report = "\n".join(f"Warning: {warning}" for warning in warnings)
    if errors:
        # A policy file that did not load is an error exit. Claude Code, Copilot CLI, and Pi show that
        # exit's standard error; Codex shows only that the hook failed.
        print("\n".join(filter(None, [report, *(f"Error: {error}" for error in errors)])), file=sys.stderr)
        return 2
    if report:
        print(report, file=sys.stderr)
        if agent in SYSTEM_MESSAGE_AGENTS:
            print(json.dumps({"systemMessage": report}))
        elif agent == COPILOT:
            context = {"hookEventName": "SessionStart", "additionalContext": f"{RELAY_REQUEST}\n{report}"}
            print(json.dumps({"hookSpecificOutput": context}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
