"""A declared trust store the user cannot change is readable; a write to one, or a read of one the user can change, is refused."""

from __future__ import annotations

from dataclasses import dataclass
import io
import json
import os
from pathlib import Path

import guarded_paths
from guarded_paths import Exceptions
from hermetic import load_hook
import pytest

SURFACE = "sensitive-path-trust-store"
OWNER_ID = guarded_paths.owner_id


@dataclass(frozen=True)
class World:
    """A hook whose trust-store declarations name paths under a temporary root."""

    hook: object
    root: Path
    system: Path  # declared, unchangeable
    link: Path  # declared link to `system`, unchangeable
    repointed: Path  # declared link to an undeclared key
    dist: Path  # matched by the `dist-packages` wildcard, unchangeable
    venv: Path  # matched by the `site-packages` wildcard, changeable
    in_ssh: Path  # matched by the `site-packages` wildcard inside `.ssh/`, unchangeable
    absent: Path  # declared, never created


def _file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("-----BEGIN CERTIFICATE-----\n")
    return path


@pytest.fixture
def world(tmp_path, monkeypatch):
    if os.geteuid() == 0:
        pytest.skip("every file is changeable for the root user")
    root = tmp_path.resolve()
    system = _file(root / "system/cert.pem")
    link = root / "system/link.pem"
    link.symlink_to(system)
    repointed = root / "system/repointed.pem"
    repointed.symlink_to(_file(root / "keys/server.pem"))
    dist = _file(root / "usr/lib/python3/dist-packages/certifi/cacert.pem")
    venv = _file(root / "venv/lib/python3.12/site-packages/certifi/cacert.pem")
    in_ssh = _file(root / ".ssh/site-packages/certifi/cacert.pem")
    absent = root / "system/absent.pem"
    frozen = [system, dist, in_ssh]
    for path in frozen:
        path.chmod(0o444)
        path.parent.chmod(0o555)
    hook = load_hook("block-sensitive-paths")
    patterns = [
        str(system),
        str(link),
        str(repointed),
        str(absent),
        "/**/dist-packages/certifi/cacert.pem",
        "/**/site-packages/certifi/cacert.pem",
    ]
    exceptions = Exceptions.from_manifest(
        {"exceptions": [{"surface": SURFACE, "pattern": pattern, "reason": "a test bundle"} for pattern in patterns]}
    )
    monkeypatch.setattr(hook, "TRUST_STORES", exceptions[SURFACE])
    # A test cannot create a file another user owns, so root stands in as the owner of every path here.
    monkeypatch.setattr(guarded_paths, "owner_id", lambda path: 0)
    yield World(hook, root, system, link, repointed, dist, venv, in_ssh, absent)
    for path in frozen:
        path.parent.chmod(0o755)
        path.chmod(0o644)


def call(hook, monkeypatch, capsys, tool: str, tool_input: dict, cwd: str) -> tuple[int, str]:
    """Run the hook on one tool call; return its exit status and standard error."""
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd}
    monkeypatch.setattr(hook.sys, "stdin", io.StringIO(json.dumps(payload)))
    with pytest.raises(SystemExit) as stopped:
        hook.main()
    return stopped.value.code, capsys.readouterr().err


def read(world: World, monkeypatch, capsys, path: Path | str) -> tuple[int, str]:
    return call(world.hook, monkeypatch, capsys, "Read", {"file_path": str(path)}, str(world.root))


def test_declared_trust_store_is_readable(world, monkeypatch, capsys):
    """Validates: DeclaredTrustStoreIsReadable."""
    assert read(world, monkeypatch, capsys, world.system) == (0, "")


def test_wildcard_trust_store_the_user_cannot_change_is_readable(world, monkeypatch, capsys):
    """Validates: WildcardTrustStoreTheUserCannotChangeIsReadable."""
    assert read(world, monkeypatch, capsys, world.dist) == (0, "")


def test_trust_store_the_user_can_change_is_refused(world, monkeypatch, capsys):
    """Validates: TrustStoreTheUserCanChangeIsRefused."""
    status, err = read(world, monkeypatch, capsys, world.venv)
    assert status == 2
    assert "Do NOT attempt" in err


def test_a_trust_store_the_user_owns_is_refused_though_no_one_can_write_it(world, monkeypatch, capsys):
    """Validates: TrustStoreTheUserOwnsIsRefusedThoughReadOnly, with the real owner of a read-only file."""
    monkeypatch.setattr(guarded_paths, "owner_id", OWNER_ID)
    assert read(world, monkeypatch, capsys, world.system)[0] == 2


def test_a_trust_store_whose_owner_cannot_be_read_counts_as_changeable(world, monkeypatch, capsys):
    def denied(path: str) -> int:
        raise PermissionError(path)

    monkeypatch.setattr(guarded_paths, "owner_id", denied)
    assert read(world, monkeypatch, capsys, world.system)[0] == 2


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Write", lambda path: {"file_path": path, "content": "x"}),
        ("Edit", lambda path: {"file_path": path, "old_string": "a", "new_string": "b"}),
        (
            "apply_patch",
            lambda path: {"command": f"*** Begin Patch\n*** Update File: {path}\n@@\n-a\n+b\n*** End Patch"},
        ),
    ],
)
def test_trust_store_write_is_refused(world, monkeypatch, capsys, tool, tool_input):
    """Validates: TrustStoreWriteIsRefused."""
    status, _ = call(world.hook, monkeypatch, capsys, tool, tool_input(str(world.system)), str(world.root))
    assert status == 2


def test_link_whose_every_hop_is_declared_is_readable(world, monkeypatch, capsys):
    """Validates: LinkWhoseEveryHopIsDeclaredIsReadable."""
    assert read(world, monkeypatch, capsys, world.link) == (0, "")


def test_repointed_link_is_refused(world, monkeypatch, capsys):
    """Validates: RepointedLinkIsRefused."""
    status, err = read(world, monkeypatch, capsys, world.repointed)
    assert status == 2
    assert "Do NOT attempt" in err


@pytest.mark.parametrize("path", ["~/certs/ca.pem", "/etc/ssl/certs/server.pem"])
def test_undeclared_bundle_is_refused(path, tmp_path, monkeypatch, capsys):
    """Validates: UndeclaredBundleIsRefused, under the shipped declarations."""
    hook = load_hook("block-sensitive-paths")
    status, _ = call(hook, monkeypatch, capsys, "Read", {"file_path": path}, str(tmp_path))
    assert status == 2


def test_trust_store_inside_a_credential_directory_is_refused(world, monkeypatch, capsys):
    """Validates: TrustStoreInsideACredentialDirectoryIsRefused."""
    assert read(world, monkeypatch, capsys, world.in_ssh)[0] == 2


def test_key_in_a_package_directory_is_refused(world, monkeypatch, capsys):
    """Validates: KeyInAPackageDirectoryIsRefused."""
    key = _file(world.venv.parent.parent / "other.pem")
    assert read(world, monkeypatch, capsys, key)[0] == 2


def bash(world: World, monkeypatch, capsys, command: str) -> tuple[int, str]:
    return call(world.hook, monkeypatch, capsys, "Bash", {"command": command}, str(world.root))


@pytest.mark.parametrize(
    "command",
    [
        "cat {store}",
        "uv pip install --cert {store} requests",
        "openssl s_client -CAfile {store} -connect example.com:443",
    ],
)
@pytest.mark.parametrize("store", ["system", "dist"])
def test_any_program_may_name_a_trust_store_the_user_cannot_change(world, monkeypatch, capsys, command, store):
    """Validates: AnyProgramMayNameATrustStoreTheUserCannotChange."""
    assert bash(world, monkeypatch, capsys, command.format(store=getattr(world, store))) == (0, "")


@pytest.mark.parametrize(
    "command", ["cat {store}", "head {store}", "sed -n 1p {store}", "uv pip install --cert {store} requests"]
)
def test_a_shell_command_naming_a_trust_store_the_user_can_change_is_refused(world, monkeypatch, capsys, command):
    """Validates: TrustStoreTheUserCanChangeIsRefused, for a shell command."""
    status, err = bash(world, monkeypatch, capsys, command.format(store=world.venv))
    assert status == 2
    assert "Do NOT attempt" in err


@pytest.mark.parametrize("command", ["echo x > {store}", "cp notes.txt {store}"])
def test_a_write_to_a_trust_store_the_user_cannot_change_is_refused(world, monkeypatch, capsys, command):
    """Validates: RedirectionToATrustStoreTheUserCannotChangeIsRefused, TrustStoreWriteIsRefused."""
    assert bash(world, monkeypatch, capsys, command.format(store=world.system))[0] == 2


def test_an_unresolved_trust_store_path_counts_as_changeable(world, monkeypatch, capsys):
    """Validates: AnUnresolvedTrustStorePathCountsAsChangeable.

    The file the text names exists and is unchangeable; the hook cannot tell that from `$PWD`.
    """
    relative = world.dist.relative_to(world.root)
    assert bash(world, monkeypatch, capsys, f"export SSL_CERT_FILE=$PWD/{relative}")[0] == 2


def test_a_declared_trust_store_that_does_not_exist_is_refused(world, monkeypatch, capsys):
    assert bash(world, monkeypatch, capsys, f"cat {world.absent}")[0] == 2


def test_a_command_the_lexer_cannot_read_gets_no_trust_store_exception(world, monkeypatch, capsys):
    """Validates: AMultiLineCommandReachesItsOneLineVerdict; no exemption applies to an unreadable command."""
    assert bash(world, monkeypatch, capsys, f"cat <(head\nb) {world.system}")[0] == 2
