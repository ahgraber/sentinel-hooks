"""A read through a chain of links proceeds only where every hop is a declared trust store no one here can change."""

from __future__ import annotations

import itertools
import os
from pathlib import Path
import shutil
import tempfile

import guarded_paths
from guarded_paths import Exceptions
from hermetic import load_hook
from hypothesis import example, given, settings, strategies as st
import pytest

SURFACE = "sensitive-path-trust-store"
WILDCARD = "/**/site-packages/certifi/cacert.pem"
HOOK = load_hook("block-sensitive-paths")

# Where a hop sits decides which declaration covers it: its own literal path, the
# `certifi` wildcard, or none.
PLACEMENTS = {
    "literal": ("literal", "hop.pem"),
    "wildcard": ("site-packages/certifi", "cacert.pem"),
    "undeclared": ("plain", "hop.pem"),
}

# Each hop is a placement, whether the user can write its directory, and whether the user owns it;
# the last hop is the file itself. A test cannot create a file another user owns, so the owner is
# read through `guarded_paths.owner_id`, which reports root for each hop the user does not own.
HOP = st.tuples(st.sampled_from(sorted(PLACEMENTS)), st.booleans(), st.booleans())

pytestmark = pytest.mark.skipif(os.geteuid() == 0, reason="every file is changeable for the root user")


def _build(root: Path, chain: list[tuple[str, bool, bool]]) -> list[Path]:
    """Create the chain under `root`, first hop first, and return each hop's path."""
    paths = []
    for index, (placement, _, _) in enumerate(chain):
        directory, name = PLACEMENTS[placement]
        paths.append(root / f"hop{index}" / directory / name)
    for path in paths:
        path.parent.mkdir(parents=True)
    paths[-1].write_text("-----BEGIN CERTIFICATE-----\n")
    for link, target in itertools.pairwise(paths):
        link.symlink_to(target)
    for path, (_, writable, _) in zip(paths, chain, strict=True):
        if not writable:
            path.parent.chmod(0o555)
    if not chain[-1][1]:
        paths[-1].chmod(0o444)
    return paths


@given(chain=st.lists(HOP, min_size=1, max_size=4))
@example(chain=[("literal", False, False)])  # a file, no link
@example(chain=[("literal", False, True)])  # a read-only file the user owns
@example(chain=[("literal", False, False), ("undeclared", False, False)])  # a declared link repointed elsewhere
@example(chain=[("literal", False, False), ("wildcard", False, False)])  # a declared link to a declared file
@example(chain=[("literal", False, False), ("literal", True, False), ("wildcard", False, False)])  # one writable hop
@example(chain=[("literal", False, True), ("wildcard", False, False)])  # a link the user owns
@example(
    chain=[
        ("wildcard", False, False),
        ("literal", False, False),
        ("wildcard", False, False),
        ("literal", False, False),
    ]
)  # `**` and literal
@settings(max_examples=100, deadline=None)
def test_a_read_proceeds_only_through_declared_hops_no_one_can_change(chain):
    """Validates: TrustStoreReadIsExcusedOnlyByDeclaration, over generated link chains."""
    root = Path(tempfile.mkdtemp()).resolve()
    owner_id = guarded_paths.owner_id
    try:
        paths = _build(root, chain)
        owned = {str(path) for path, (_, _, mine) in zip(paths, chain, strict=True) if mine}
        guarded_paths.owner_id = lambda path: os.geteuid() if path in owned else 0
        patterns = [str(path) for path, (placement, _, _) in zip(paths, chain, strict=True) if placement == "literal"]
        HOOK.TRUST_STORES = Exceptions.from_manifest(
            {
                "exceptions": [
                    {"surface": SURFACE, "pattern": pattern, "reason": "a test bundle"}
                    for pattern in [*patterns, WILDCARD]
                ]
            }
        )[SURFACE]
        readable = all(placement != "undeclared" and not writable and not mine for placement, writable, mine in chain)
        assert HOOK.should_block(str(paths[0]), None, reading=True) is not readable, chain
    finally:
        guarded_paths.owner_id = owner_id
        for directory, _, _ in os.walk(root):
            os.chmod(directory, 0o755)
        shutil.rmtree(root)
