"""Shared fixtures and helpers for the Antigravity adapter tests."""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import ModuleType

import pytest

REPO_ROOT = next(parent for parent in Path(__file__).resolve().parents if (parent / ".specs").is_dir())
PLUGIN_DIR = REPO_ROOT / "plugins" / "sentinel"
HOOKS_DIR = PLUGIN_DIR / "hooks"
ADAPTER_RELATIVE = Path("harnesses") / "antigravity" / "antigravity-hook-adapter.py"
ADAPTER_PATH = PLUGIN_DIR / ADAPTER_RELATIVE

sys.path.append(str(REPO_ROOT / "tests" / "shared"))
from hermetic import isolate_test_environment  # noqa: E402

isolate_test_environment()


@pytest.fixture(autouse=True)
def start_in_the_repository_root(monkeypatch) -> None:
    """Start each test in the repository root, wherever pytest was started."""
    monkeypatch.chdir(REPO_ROOT)


def load_adapter() -> ModuleType:
    """Import the adapter by location; its filename is not a valid identifier."""
    spec = importlib.util.spec_from_file_location("antigravity_hook_adapter", ADAPTER_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def enforcement_hooks() -> tuple[str, ...]:
    """Return the hooks the adapter runs before a tool call: the dispatched Python hooks and its shell hooks."""
    adapter = load_adapter()
    from hook_dispatch import PYTHON_HOOKS  # loading the adapter put the hooks folder on `sys.path`

    return (*PYTHON_HOOKS, *(argv[0] for argv, _group in adapter.SHELL_HOOKS))


@dataclass
class AdapterResult:
    exit_code: int
    stdout: str
    stderr: str
    seconds: float

    @property
    def answer(self) -> dict:
        return json.loads(self.stdout)


def tool_call(name: str, args: dict | None = None, *, cwd: Path | str | None = None, conversation: str = "c1") -> dict:
    """Return an Antigravity `PreToolUse` payload, in the shape `agy` 1.5.28 sends."""
    return {
        "conversationId": conversation,
        "rootConversationId": conversation,
        "cwd": str(cwd if cwd is not None else Path.cwd()),
        "hookEventName": "PreToolUse",
        "toolCall": {"name": name, "args": args or {}},
    }


def run_adapter(
    event: str,
    payload: dict | None = None,
    *,
    stdin_text: str | bytes | None = None,
    adapter: Path = ADAPTER_PATH,
    env: dict | None = None,
) -> AdapterResult:
    """Run the adapter for `event` with `payload` on stdin, as Antigravity does.

    `stdin_text` replaces the payload; `bytes` reach the adapter as they are, so a
    test can send text that is not valid UTF-8.
    """
    stdin = stdin_text if stdin_text is not None else json.dumps(payload or {})
    started = time.monotonic()
    result = subprocess.run(
        [sys.executable, str(adapter), event],
        input=stdin if isinstance(stdin, bytes) else stdin.encode(),
        capture_output=True,
        check=False,
        timeout=60,
        env={**os.environ, **(env or {})},
    )
    stdout, stderr = result.stdout.decode(), result.stderr.decode(errors="replace")
    return AdapterResult(result.returncode, stdout, stderr, time.monotonic() - started)


ALLOW_PY = "import sys\nsys.stdin.read()\nsys.exit(0)\n"
ALLOW_SH = "cat > /dev/null\nexit 0\n"


def ask_py(reason: str) -> str:
    reply = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    return f"import json, sys\nsys.stdin.read()\njson.dump({reply!r}, sys.stdout)\nsys.exit(0)\n"


def record_sh(marker: Path) -> str:
    return f"cat > '{marker}'\nexit 0\n"


def record_py(marker: Path) -> str:
    return f"import pathlib, sys\npathlib.Path({str(marker)!r}).write_text(sys.stdin.read())\n"


@pytest.fixture
def stand_in_plugin(tmp_path: Path):
    """Copy the plugin and replace its enforcement hooks with stand-ins; return the copy's adapter.

    Call it with a mapping from hook name to body. A hook not named allows.
    """

    def build(bodies: dict[str, str] | None = None) -> Path:
        plugin = tmp_path / "sentinel"
        if not plugin.exists():
            shutil.copytree(PLUGIN_DIR, plugin, ignore=shutil.ignore_patterns("__pycache__"))
        for name in enforcement_hooks():
            default = ALLOW_PY if name.endswith(".py") else ALLOW_SH
            (plugin / "hooks" / name).write_text((bodies or {}).get(name, default))
        return plugin / ADAPTER_RELATIVE

    return build
