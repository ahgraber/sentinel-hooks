"""The manifest declares the CA certificate bundles that TLS clients read, and every hop of each present bundle."""

from __future__ import annotations

import os
from pathlib import Path
import re

from guarded_paths import MANIFEST_PATH, Exceptions, ManifestError, expand, load_manifest, spellings
import pytest

SURFACE = "sensitive-path-trust-store"
REPO = Path(__file__).resolve().parents[2]

DECLARED = {
    # Linux
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/ca-bundle.pem",
    "/etc/pki/tls/cacert.pem",
    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
    "/etc/ssl/cert.pem",
    "/etc/pki/tls/cert.pem",
    "/etc/ssl/certs/ca-bundle.crt",
    "/etc/ca-certificates/extracted/tls-ca-bundle.pem",
    # macOS
    "/private/etc/ssl/cert.pem",
    # Homebrew
    "/opt/homebrew/etc/openssl@3/cert.pem",
    "/opt/homebrew/etc/ca-certificates/cert.pem",
    "/usr/local/etc/openssl@3/cert.pem",
    "/usr/local/etc/ca-certificates/cert.pem",
    # Nix system bundle
    "/etc/static/ssl/certs/ca-certificates.crt",
    "/etc/static/ssl/certs/ca-bundle.crt",
    "/private/etc/ssl/certs/ca-certificates.crt",
    "/private/etc/static/ssl/certs/ca-certificates.crt",
    "/run/current-system/sw/etc/ssl/certs/ca-certificates.crt",
    # Nix store and profiles
    "/nix/**/etc/ssl/certs/ca-bundle.crt",
    "/nix/**/etc/ssl/certs/ca-certificates.crt",
    "/nix/store/*-ca-certificates.crt",
    # Nix user profile
    "~/.nix-profile/etc/ssl/certs/ca-bundle.crt",
    "~/.local/state/nix/profiles/*/etc/ssl/certs/ca-bundle.crt",
    # Python
    "/**/site-packages/certifi/cacert.pem",
    "/**/dist-packages/certifi/cacert.pem",
}


def _trust_stores(*patterns: str) -> Exceptions:
    return Exceptions.from_manifest(
        {"exceptions": [{"surface": SURFACE, "pattern": pattern, "reason": "a test bundle"} for pattern in patterns]}
    )


def test_each_trust_store_is_declared():
    """Validates: EachTrustStoreIsDeclared."""
    manifest = load_manifest(MANIFEST_PATH)
    assert {record["pattern"] for record in manifest["exceptions"] if record["surface"] == SURFACE} == DECLARED
    _trust_stores(*DECLARED)


@pytest.mark.parametrize(
    "pattern",
    ["/opt/homebrew/etc/*/cert.pem", "~/certs/*.crt", "/etc/ssl/**/cert.pem", "~/.local/state/*/ca-bundle.crt"],
)
def test_a_wildcard_outside_the_nix_store_or_certifi_is_invalid(pattern):
    """Validates: AWildcardOutsideTheNixStoreOrCertifiIsInvalid."""
    with pytest.raises(ManifestError, match=re.escape(pattern)):
        _trust_stores(pattern)


@pytest.mark.parametrize("pattern", ["/etc/ssl/certs/", "/nix/store/"])
def test_a_trust_store_exception_is_not_a_directory(pattern):
    """Validates: ATrustStoreExceptionIsNotADirectory."""
    with pytest.raises(ManifestError, match="directory"):
        _trust_stores(pattern)


def _present_bundles() -> list[str]:
    literal = [expand(pattern) for pattern in sorted(DECLARED) if "*" not in pattern]
    certifi = [str(path) for path in sorted((REPO / ".venv").glob("lib/*/site-packages/certifi/cacert.pem"))]
    return literal + certifi


@pytest.mark.parametrize("bundle", _present_bundles())
def test_every_hop_of_a_present_bundle_is_declared(bundle):
    """Validates: EveryHopOfAPresentBundleIsDeclared."""
    if not os.path.lexists(bundle):
        pytest.skip(f"{bundle} is not on this machine")
    matcher = Exceptions.from_manifest(load_manifest(MANIFEST_PATH))[SURFACE]
    assert [spelling for spelling in spellings(bundle) if not matcher.matches_hop(spelling)] == []
