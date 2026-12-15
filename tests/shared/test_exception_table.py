"""Every declared exception is validated and matched through one table of surfaces."""

from __future__ import annotations

from guarded_paths import MANIFEST_PATH, Exceptions, ManifestError, PathPolicy, load_manifest
import pytest

NAME_HEURISTIC = "sensitive-path-name-heuristic"
PLACEHOLDER = "sensitive-path-dotenv-placeholder"


def _record(surface: str, pattern: str) -> dict:
    return {"surface": surface, "pattern": pattern, "reason": "a test exception"}


def test_each_declared_surface_has_a_matcher(tmp_path):
    renderer = tmp_path / "render-secrets.sh"
    renderer.touch()
    exceptions = Exceptions.from_manifest(
        {"exceptions": [_record(NAME_HEURISTIC, str(renderer)), _record(PLACEHOLDER, ".env.example")]}
    )
    assert exceptions[NAME_HEURISTIC].matches_hop(str(renderer))
    assert not exceptions[NAME_HEURISTIC].matches_hop(str(tmp_path / "other-secrets.sh"))
    assert exceptions[PLACEHOLDER].matches_hop(str(tmp_path / ".ENV.example"))
    assert not exceptions[PLACEHOLDER].matches_hop(str(tmp_path / ".env"))


def test_an_invalid_placeholder_fails_without_a_path_policy():
    with pytest.raises(ManifestError, match=r"apps/\.env\.example"):
        Exceptions.from_manifest({"exceptions": [_record(PLACEHOLDER, "apps/.env.example")]})


def test_an_unknown_surface_fails():
    record = _record("no-such-surface", "anything")
    with pytest.raises(ManifestError, match="unknown exception surface"):
        Exceptions.from_manifest({"exceptions": [record]})
    manifest = load_manifest(MANIFEST_PATH)
    manifest["exceptions"].append(record)
    with pytest.raises(ManifestError, match="unknown exception surface"):
        PathPolicy(manifest)
