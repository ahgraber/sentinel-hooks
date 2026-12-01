"""Build the temporary world a path case needs, and bind a policy into a hook.

A case that depends on what exists on the machine is a case that passes or fails
for reasons it does not state. Every existence-dependent case builds its world
here instead: a temporary home, a temporary repository, and a substituted
manifest, with `HOME` pinned to the temporary home so a supplied `~` path and a
declaration resolve against the same root.

Every other case runs against the empty home that `isolate_test_environment` sets for the
whole test process, so no case reads the developer's own home.
"""

from __future__ import annotations

import atexit
import functools
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib

REPO_ROOT = next(parent for parent in Path(__file__).resolve().parents if (parent / ".specs").is_dir())
HOOKS_DIR = REPO_ROOT / "plugins" / "sentinel" / "hooks"


def _session_variables() -> set[str]:
    """Every variable a hook compares with the session's own value, apart from `HOME`."""
    tables = tomllib.loads((HOOKS_DIR / "tool-vocabulary.toml").read_text())["harness-commands"]
    return {
        name
        for table in tables.values()
        for name in (*table.get("switch-variables", ()), *table.get("location-variables", {}))
    } - {"HOME"}


# Variables a hook reads that point it at a developer's own harness setup or
# user policy, or that a harness sets in the shell the suite runs from.
HARNESS_VARIABLES = tuple(
    sorted(
        {
            "AI_HOOK_AGENT",
            "CDPATH",
            "CLAUDE_CODE_SHELL",
            "CLAUDE_CONFIG_DIR",
            "CODEX_HOME",
            "COPILOT_HOME",
            "PI_CODING_AGENT_DIR",
            "XDG_CONFIG_HOME",
        }
        | _session_variables()
    )
)
# Variables that point `git` at a repository other than the one in its working
# directory. Git sets them for a hook and for `git rebase --exec`, so a suite run
# from either would otherwise commit and tag in the developer's repository.
# The list is the output of `git rev-parse --local-env-vars`, git 2.54.
GIT_REPOSITORY_VARIABLES = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
)
TEST_HOME_VARIABLE = "SENTINEL_TEST_HOME"


@functools.cache
def isolate_test_environment() -> Path:
    """Give the rest of the test process a new empty `HOME`, no harness variables, and no Git repository variables, once.

    Call it before anything imports `guarded_paths`, which reads `HOME` on import.
    uv keeps its cache and its Pythons where the real home puts them, unless an
    `XDG_` or `UV_` variable already moves them, so a hook run through `uv run`
    downloads nothing.

    A pytest-xdist worker inherits the environment of the process that started
    it and keeps that process's home: a test ID can hold a path under the home,
    and every worker must collect the same IDs.
    """
    inherited = os.environ.get(TEST_HOME_VARIABLE)
    if inherited:
        return Path(inherited)
    for name in (*HARNESS_VARIABLES, *GIT_REPOSITORY_VARIABLES):
        os.environ.pop(name, None)
    real = Path.home()
    if "XDG_CACHE_HOME" not in os.environ:
        os.environ.setdefault("UV_CACHE_DIR", str(real / ".cache" / "uv"))
    if "XDG_DATA_HOME" not in os.environ:
        os.environ.setdefault("UV_PYTHON_INSTALL_DIR", str(real / ".local" / "share" / "uv" / "python"))
    home = Path(tempfile.mkdtemp(prefix="sentinel-test-home-"))
    atexit.register(shutil.rmtree, home, True)
    os.environ["HOME"] = os.environ[TEST_HOME_VARIABLE] = str(home)
    return home


def load_hook(name: str):
    """Import a hook by location; its filename is not a valid identifier."""
    spec = importlib.util.spec_from_file_location(name, HOOKS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    if str(HOOKS_DIR) not in sys.path:
        sys.path.insert(0, str(HOOKS_DIR))
    spec.loader.exec_module(module)
    return module


def build_home(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    """Create an empty temporary home and repository; pin `HOME` to the home.

    The repository holds nothing but its `.git` marker, so a case that lists or
    globs it sees only what the case itself puts there.
    """
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    (repo / ".git").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    return home, repo


def build_world(tmp_path: Path, monkeypatch, hooks_relative: str = "hooks") -> tuple[Path, Path, Path]:
    """Create a temporary home and repository holding a manifest; return the three.

    `hooks_relative` places the manifest inside the repository. The loader walks
    its parent to find the enforcement set, so a case that judges a declared
    hook tree has to put the manifest where that tree can be told from it.
    """
    home, repo = build_home(tmp_path, monkeypatch)
    hooks = repo / hooks_relative
    hooks.mkdir(parents=True)
    manifest = hooks / "guarded-paths.toml"
    manifest.touch()
    return home, repo, manifest


def manifest_floor() -> list[str]:
    """The enforcement floor the repository's manifest declares."""
    import guarded_paths  # importable only after conftest or load_hook puts the hooks directory on sys.path

    return list(guarded_paths.load_manifest()["enforcement-floor"]["paths"])


def policy(world, guarded=(), block=(), run=(), write=(), floor=None, plugins=(), user_policy=None):
    """A policy over `world` declaring the given paths in each class, with no exceptions.

    The floor defaults to the one the repository's manifest declares; `plugins`
    marks floor directories as plugin install locations; `user_policy` is where
    the user policy is, whether or not a file is there.
    """
    import guarded_paths

    home, _, manifest = world
    data = {
        "guarded": {"paths": list(guarded)},
        "enforcement-floor": {
            "paths": manifest_floor() if floor is None else list(floor),
            "plugins": list(plugins),
        },
        "block": {"paths": list(block)},
        "exec-through": {"paths": list(run)},
        "write-through": {"paths": list(write)},
        "exceptions": [],
    }
    return guarded_paths.PathPolicy(data, home=str(home), manifest_path=manifest, user_policy=user_policy)


def install_policy(monkeypatch, hook, policy) -> None:
    """Bind `policy` into the one global a hook reads for the manifest."""
    monkeypatch.setattr(hook, "POLICY", policy, raising=False)


def _quote(value: str) -> str:
    """A TOML basic string. An exception's `reason` is prose and may carry quotes."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    return f'"{escaped}"'


def dump_manifest(data: dict) -> str:
    """Serialize a loaded manifest back to its record form. No stdlib TOML writer exists."""
    lines = []
    for section, value in data.items():
        if section == "exceptions":
            for table in value:
                lines.append("[[exceptions]]")
                lines.extend(f"{key} = {_quote(val)}" for key, val in table.items())
            continue
        lines.append(f"[{section}]")
        for path in value["paths"]:
            lines += [f"[[{section}.paths]]", f"path = {_quote(path)}", 'reason = "test"']
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    # The Node tests read the list here, so one place names the variables every suite runs without.
    print(json.dumps([*HARNESS_VARIABLES, *GIT_REPOSITORY_VARIABLES]))
