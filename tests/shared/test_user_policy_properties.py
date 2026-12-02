"""No user policy weakens a verdict the shipped manifest reaches.

The oracle is the shipped manifest alone. For every generated user policy,
path, and operation, the outcome with the user policy is at least as strict:
a refusal stays a refusal, and an ask becomes at most a refusal.
"""

from __future__ import annotations

import atexit
import os
from pathlib import Path
import shutil
import tempfile

from guarded_paths import PathPolicy, with_user_policy
from hypothesis import given, settings, strategies as st

WORLD = Path(os.path.realpath(tempfile.mkdtemp(prefix="sentinel-user-policy-")))
atexit.register(shutil.rmtree, WORLD, True)
HOME = WORLD / "home"
REPO = WORLD / "repo"
(REPO / ".git").mkdir(parents=True)
HOME.mkdir()
MANIFEST_PATH = WORLD / "plugin" / "hooks" / "guarded-paths.toml"
USER_POLICY = WORLD / "config" / "sentinel" / "guarded-paths.toml"
USER_POLICY.parent.mkdir(parents=True)
MANIFEST_PATH.parent.mkdir(parents=True)

# One location of each class, in each written form a declaration can take.
SHIPPED = {
    "guarded": {"paths": [f"{WORLD}/agent/", "~/tools/"]},
    "enforcement-floor": {"paths": [f"{WORLD}/agent/hooks/"]},
    "block": {"paths": [f"{WORLD}/agent/auth.json", f"{WORLD}/vault/", "~/tools/keys"]},
    "exec-through": {"paths": [f"{WORLD}/agent/skills/", "{repo}/scripts/", "{repo}/**/skills/"]},
    "write-through": {"paths": [f"{WORLD}/agent/memory/", f"{WORLD}/agent/memory/*/notes/", "~/tools/cache/"]},
    "exceptions": [],
}
ALONE = PathPolicy(SHIPPED, home=str(HOME), manifest_path=MANIFEST_PATH)

# Names the shipped declarations use, so a generated declaration lands at, above, and beneath each of them,
# and names they do not use, so one lands where nothing is declared.
NAMES = ["agent", "hooks", "skills", "memory", "vault", "auth.json", "notes", "tools", "keys", "cache", "scripts", "x"]
BASES = {str(WORLD): WORLD, "~": HOME, "{repo}": REPO}
OUTCOME = {"block": 2, "guarded": 1, "exec-through": 0, "write-through": 0, "undeclared": 0}


@st.composite
def declarations(draw: st.DrawFn) -> tuple[str, str]:
    """A user declaration: its class, and a path that may hold `*` components, one `**` segment, and a directory mark."""
    base = draw(st.sampled_from(sorted(BASES)))
    components = draw(st.lists(st.sampled_from([*NAMES, "*"]), min_size=1, max_size=4))
    if draw(st.booleans()):
        components.insert(draw(st.integers(0, len(components) - 1)), "**")
    directory = "/" if draw(st.booleans()) else ""
    return draw(st.sampled_from(["guarded", "block"])), f"{base}/{'/'.join(components)}{directory}"


@st.composite
def judged_paths(draw: st.DrawFn) -> str:
    base = BASES[draw(st.sampled_from(sorted(BASES)))]
    return str(base.joinpath(*draw(st.lists(st.sampled_from(NAMES), min_size=1, max_size=5))))


@given(
    declared=st.lists(declarations(), max_size=6),
    paths=st.lists(judged_paths(), min_size=1, max_size=8),
)
@settings(max_examples=300, deadline=None)
def test_no_user_policy_weakens_a_shipped_verdict(declared: list[tuple[str, str]], paths: list[str]) -> None:
    USER_POLICY.write_text(
        "".join(f'[[{table}.paths]]\npath = "{path}"\nreason = "generated"\n' for table, path in declared)
    )
    manifest, fault = with_user_policy(SHIPPED, USER_POLICY)
    assert fault is None
    merged = PathPolicy(manifest, home=str(HOME), manifest_path=MANIFEST_PATH)
    for path in paths:
        for operation in ("read", "write", "run"):
            before = ALONE.verdict(path, operation)
            after = merged.verdict(path, operation)
            assert OUTCOME[after] >= OUTCOME[before], (declared, path, operation, before, after)
