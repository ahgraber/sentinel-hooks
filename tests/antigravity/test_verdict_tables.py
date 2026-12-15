"""Antigravity's adapter judged against the shared verdict tables.

Each table input goes through the adapter's mapping as `agy` sends it, under
Antigravity's own tool names, and the table's hook, run alone, must reach the
declared outcome.
"""

from __future__ import annotations

import itertools
import os
import sys
from unittest.mock import patch

from conftest import HOOKS_DIR, REPO_ROOT, load_adapter, tool_call

sys.path.insert(0, str(REPO_ROOT / "tests" / "shared"))
from verdict_conformance import Case, conformance, load_cases, workdir

ANTIGRAVITY_CALLS = {"Write": "write_file", "Read": "read_file", "Bash": "run_command"}


def test_the_adapter_reaches_every_table_outcome(tmp_path) -> None:
    """Validates: SharedTableAgrees on Antigravity, each table's hook run alone through the adapter's mapping."""
    adapter = load_adapter()
    from hook_dispatch import dispatch

    scratch = (tmp_path / str(n) for n in itertools.count())

    def antigravity(case: Case) -> str:
        cwd = workdir(case, next(scratch))
        if case.tool == "Bash":
            args = {"CommandLine": case.target}
        else:
            args = {"Path": case.target, "Content": "x"} if case.tool == "Write" else {"Path": case.target}
        payload = tool_call(ANTIGRAVITY_CALLS[case.tool], args, cwd=cwd)
        with patch.dict(os.environ, {"AI_HOOK_AGENT": "antigravity"}):
            return dispatch(adapter.normalize(payload), HOOKS_DIR, hooks=(case.hook,))["decision"]

    assert conformance(load_cases(), {"antigravity adapter": antigravity}) == []
