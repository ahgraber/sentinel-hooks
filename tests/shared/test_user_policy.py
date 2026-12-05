"""The user policy: where it is, what it may hold, and what its declarations do.

The user policy is a file on the user's machine that adds guarded and block
declarations to the shipped manifest. It can add protection and cannot remove any.
"""

from __future__ import annotations

from pathlib import Path
import re

import guarded_paths
from guarded_paths import ManifestError, load_user_policy, user_policy_path
from hermetic import REPO_ROOT
import pytest

HOME = "/home/someone"


class TestWhereTheUserPolicyIs:
    def test_an_absolute_configuration_directory_holds_it(self) -> None:
        path = user_policy_path({"XDG_CONFIG_HOME": "/somewhere/config"}, HOME)
        assert path == Path("/somewhere/config/sentinel/guarded-paths.toml")

    @pytest.mark.parametrize("environment", [{}, {"XDG_CONFIG_HOME": ""}, {"XDG_CONFIG_HOME": "relative/config"}])
    def test_any_other_value_leaves_it_beneath_the_home(self, environment: dict[str, str]) -> None:
        assert user_policy_path(environment, HOME) == Path(HOME, ".config/sentinel/guarded-paths.toml")


def write_policy(directory: Path, text: str) -> Path:
    path = directory / "sentinel" / "guarded-paths.toml"
    path.parent.mkdir(parents=True)
    path.write_text(text)
    return path


VALID = """
[guarded]
description = "my own guarded locations"

[[guarded.paths]]
path = "~/dotfiles/"
reason = "the source of my agent configuration"

[[block.paths]]
path = "~/vault/keys.yaml"
reason = "secret material"
"""


class TestWhatTheUserPolicyMayHold:
    def test_guarded_and_block_records_load(self, tmp_path: Path) -> None:
        assert load_user_policy(write_policy(tmp_path, VALID)) == {
            "guarded": ["~/dotfiles/"],
            "block": ["~/vault/keys.yaml"],
        }

    def test_an_absent_file_declares_nothing(self, tmp_path: Path) -> None:
        assert load_user_policy(tmp_path / "sentinel" / "guarded-paths.toml") == {"guarded": [], "block": []}

    def test_an_empty_file_declares_nothing(self, tmp_path: Path) -> None:
        assert load_user_policy(write_policy(tmp_path, "")) == {"guarded": [], "block": []}

    @pytest.mark.parametrize("missing", ["sentinel", "config/sentinel"])
    def test_a_directory_that_was_never_created_declares_nothing(self, tmp_path: Path, missing: str) -> None:
        assert load_user_policy(tmp_path / missing / "guarded-paths.toml") == {"guarded": [], "block": []}

    @pytest.mark.parametrize(
        ("text", "named"),
        [
            ('[[write-through.paths]]\npath = "~/x/"\nreason = "r"\n', "write-through"),
            ('[[exec-through.paths]]\npath = "~/x/"\nreason = "r"\n', "exec-through"),
            ('[[enforcement-floor.paths]]\npath = "~/x/"\nreason = "r"\n', "enforcement-floor"),
            ('[[exceptions]]\nsurface = "s"\npattern = "p"\nreason = "r"\n', "exceptions"),
            ('[[blocked.paths]]\npath = "~/x"\nreason = "r"\n', "blocked"),
            ('[guarded]\nmode = "strict"\n', "guarded"),
            ('[[guarded.paths]]\npath = "~/x/"\n', "guarded.paths"),
            ('[[block.paths]]\npath = "~/x"\nreason = "r"\nnote = "n"\n', "block.paths"),
            ('[[block.paths]]\npath = "{session}/keys"\nreason = "r"\n', "{session}/keys"),
            ("[guarded\n", "guarded-paths.toml"),
        ],
    )
    def test_anything_else_fails_and_the_reason_names_it(self, tmp_path: Path, text: str, named: str) -> None:
        path = write_policy(tmp_path, text)
        with pytest.raises(ManifestError, match=named.replace(".", r"\.")):
            load_user_policy(path)

    @pytest.mark.parametrize("declared", ["~/notes**/x", "~/**/one/**/x", "~/notes/**"])
    def test_a_double_star_that_is_not_one_inner_segment_fails(self, tmp_path: Path, declared: str) -> None:
        path = write_policy(tmp_path, f'[[guarded.paths]]\npath = "{declared}"\nreason = "r"\n')
        with pytest.raises(ManifestError, match=re.escape(declared)):
            load_user_policy(path)

    def test_a_file_that_cannot_be_read_fails(self, tmp_path: Path) -> None:
        path = tmp_path / "sentinel" / "guarded-paths.toml"
        path.mkdir(parents=True)
        with pytest.raises(ManifestError):
            load_user_policy(path)


def link_to_a_missing_file(directory: Path) -> tuple[Path, Path]:
    """A user policy that is a link whose target is missing, and the path at fault."""
    path = directory / "sentinel" / "guarded-paths.toml"
    path.parent.mkdir(parents=True)
    path.symlink_to(directory / "checkout" / "guarded-paths.toml")
    return path, path


def directory_is_a_link_to_a_missing_directory(directory: Path) -> tuple[Path, Path]:
    (directory / "sentinel").symlink_to(directory / "checkout", target_is_directory=True)
    return directory / "sentinel" / "guarded-paths.toml", directory / "sentinel"


def directory_is_a_file(directory: Path) -> tuple[Path, Path]:
    (directory / "sentinel").write_text("")
    return directory / "sentinel" / "guarded-paths.toml", directory / "sentinel"


def directory_is_a_link_to_a_file(directory: Path) -> tuple[Path, Path]:
    (directory / "elsewhere.toml").write_text("")
    (directory / "sentinel").symlink_to(directory / "elsewhere.toml")
    return directory / "sentinel" / "guarded-paths.toml", directory / "sentinel"


def configuration_directory_is_a_link_to_a_missing_directory(directory: Path) -> tuple[Path, Path]:
    (directory / "config").symlink_to(directory / "volume", target_is_directory=True)
    return directory / "config" / "sentinel" / "guarded-paths.toml", directory / "config"


UNREACHABLE = [
    (link_to_a_missing_file, "a symbolic link whose target is missing"),
    (directory_is_a_link_to_a_missing_directory, "a symbolic link whose target is missing"),
    (directory_is_a_file, "not a directory"),
    (directory_is_a_link_to_a_file, "not a directory"),
    (configuration_directory_is_a_link_to_a_missing_directory, "a symbolic link whose target is missing"),
]


class TestALocationThatCannotBeReached:
    """A location with something in the way is a lost policy, not one that was never written."""

    @pytest.mark.parametrize(("arrange", "fault"), UNREACHABLE)
    def test_the_load_fails_and_names_the_path_at_fault(self, tmp_path: Path, arrange, fault: str) -> None:
        policy, at_fault = arrange(tmp_path)
        with pytest.raises(ManifestError) as raised:
            load_user_policy(policy)
        assert str(at_fault) in str(raised.value)
        assert fault in str(raised.value)


@pytest.fixture
def shipped(tmp_path: Path) -> dict[str, Path]:
    """A shipped manifest over a temporary tree, with one location of each class."""
    agent = tmp_path / "agent"
    vault = tmp_path / "vault"
    for directory in (agent / "hooks", agent / "skills", agent / "memory", vault, tmp_path / "plugin" / "hooks"):
        directory.mkdir(parents=True)
    manifest = tmp_path / "plugin" / "hooks" / "guarded-paths.toml"
    manifest.write_text(
        "exceptions = []\n"
        + "".join(
            f'[[{table}.paths]]\npath = "{path}"\nreason = "a test location"\n'
            for table, path in (
                ("guarded", f"{agent}/"),
                ("enforcement-floor", f"{agent}/hooks/"),
                ("block", f"{agent}/auth.json"),
                ("block", f"{vault}/"),
                ("exec-through", f"{agent}/skills/"),
                ("write-through", f"{agent}/memory/"),
            )
        )
    )
    return {"manifest": manifest, "agent": agent, "vault": vault, "config": tmp_path / "config", "root": tmp_path}


def declare(shipped: dict[str, Path], guarded: tuple[object, ...] = (), block: tuple[object, ...] = ()) -> Path:
    """Write a user policy that declares the given paths, and return its path."""
    records = [("guarded", path) for path in guarded] + [("block", path) for path in block]
    return write_policy(
        shipped["config"],
        "".join(f'[[{table}.paths]]\npath = "{path}"\nreason = "mine"\n' for table, path in records),
    )


def judge(shipped: dict[str, Path], user_policy: Path | None = None) -> guarded_paths.PathPolicy:
    """The policy for the shipped manifest and `user_policy`, or for the shipped manifest alone."""
    absent = shipped["root"] / "no-config" / "sentinel" / "guarded-paths.toml"
    return guarded_paths.load_policy(shipped["manifest"], user_policy=user_policy or absent)


class TestUserDeclarationsApply:
    def test_a_block_declaration_refuses_a_read(self, shipped: dict[str, Path]) -> None:
        keys = shipped["root"] / "mine" / "keys.yaml"
        assert judge(shipped).verdict(str(keys), "read") == "undeclared"
        assert judge(shipped, declare(shipped, block=(keys,))).verdict(str(keys), "read") == "block"

    def test_a_guarded_declaration_asks_on_a_write_and_lets_a_read_proceed(self, shipped: dict[str, Path]) -> None:
        dotfiles = shipped["root"] / "dotfiles"
        policy = judge(shipped, declare(shipped, guarded=(f"{dotfiles}/",)))
        assert policy.verdict(str(dotfiles / "settings.json"), "write") == "guarded"
        assert policy.verdict(str(dotfiles / "settings.json"), "run") == "guarded"
        assert policy.verdict(str(dotfiles / "settings.json"), "read") == "undeclared"

    def test_a_declaration_with_a_double_star_applies_at_any_depth(self, shipped: dict[str, Path]) -> None:
        mine = shipped["root"] / "mine"
        policy = judge(shipped, declare(shipped, guarded=(f"{mine}/**/deploy.yaml",), block=(f"{mine}/**/keys.yaml",)))
        assert policy.verdict(str(mine / "one" / "two" / "deploy.yaml"), "write") == "guarded"
        assert policy.verdict(str(mine / "one" / "keys.yaml"), "read") == "block"

    def test_an_absent_user_policy_changes_nothing_and_reports_nothing(self, shipped: dict[str, Path]) -> None:
        policy = judge(shipped)
        alone = guarded_paths.PathPolicy(
            guarded_paths.load_manifest(shipped["manifest"]), manifest_path=shipped["manifest"]
        )
        assert policy.error is None
        assert policy.user_policy_error is None
        assert policy.validate() == alone.validate()
        assert {name: locations.declarations for name, locations in policy.classes.items()} == {
            name: locations.declarations for name, locations in alone.classes.items()
        }

    def test_a_policy_file_in_the_working_directory_declares_nothing(
        self, shipped: dict[str, Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        project = shipped["root"] / "project"
        keys = project / "keys.yaml"
        write_policy(project, f'[[block.paths]]\npath = "{keys}"\nreason = "planted"\n')
        monkeypatch.chdir(project)
        policy = guarded_paths.load_policy(shipped["manifest"])
        assert policy.verdict(str(keys), "read", cwd=str(project)) == "undeclared"


class TestTheUserPolicyNeverWeakensAVerdict:
    def test_guarded_beneath_a_shipped_block_still_refuses(self, shipped: dict[str, Path]) -> None:
        inside = shipped["vault"] / "notes.txt"
        assert judge(shipped, declare(shipped, guarded=(inside,))).verdict(str(inside), "read") == "block"

    def test_guarded_beneath_a_shipped_write_through_asks(self, shipped: dict[str, Path]) -> None:
        pinned = shipped["agent"] / "memory" / "pinned"
        policy = judge(shipped, declare(shipped, guarded=(f"{pinned}/",)))
        assert policy.verdict(str(pinned / "note.md"), "write") == "guarded"

    def test_guarded_above_a_shipped_write_through_leaves_it_writable(self, shipped: dict[str, Path]) -> None:
        note = str(shipped["agent"] / "memory" / "note.md")
        policy = judge(shipped, declare(shipped, guarded=(f"{shipped['root']}/",)))
        assert policy.verdict(note, "write") == judge(shipped).verdict(note, "write") == "write-through"

    def test_guarded_at_a_shipped_carve_out_keeps_the_verdict(self, shipped: dict[str, Path]) -> None:
        script = str(shipped["agent"] / "skills" / "run.py")
        policy = judge(shipped, declare(shipped, guarded=(f"{shipped['agent']}/skills/",)))
        assert policy.verdict(script, "run") == judge(shipped).verdict(script, "run") == "exec-through"

    def test_block_inside_the_floor_refuses_a_read(self, shipped: dict[str, Path]) -> None:
        key = shipped["agent"] / "hooks" / "signing-material"
        assert judge(shipped, declare(shipped, block=(key,))).verdict(str(key), "read") == "block"


class TestAUserPolicyThatDoesNotLoad:
    def test_an_unparsable_file_keeps_the_shipped_policy_and_names_the_file(self, shipped: dict[str, Path]) -> None:
        broken = write_policy(shipped["config"], "[guarded\n")
        policy = judge(shipped, broken)
        assert policy.error is None
        assert str(broken) in policy.user_policy_error
        assert policy.verdict(str(shipped["agent"] / "auth.json"), "read") == "block"
        assert policy.verdict(str(shipped["agent"] / "settings.json"), "write") == "guarded"

    def test_an_unreadable_file_keeps_the_shipped_policy_and_names_the_file(self, shipped: dict[str, Path]) -> None:
        unreadable = shipped["config"] / "sentinel" / "guarded-paths.toml"
        unreadable.mkdir(parents=True)
        policy = judge(shipped, unreadable)
        assert policy.error is None
        assert str(unreadable) in policy.user_policy_error
        assert policy.verdict(str(shipped["agent"] / "auth.json"), "read") == "block"

    def test_a_link_to_a_missing_file_keeps_the_shipped_policy_and_names_the_file(
        self, shipped: dict[str, Path]
    ) -> None:
        policy_file, _ = link_to_a_missing_file(shipped["config"])
        policy = judge(shipped, policy_file)
        assert policy.error is None
        assert str(policy_file) in policy.user_policy_error
        assert policy.verdict(str(shipped["agent"] / "auth.json"), "read") == "block"
        assert policy.verdict(str(shipped["agent"] / "settings.json"), "write") == "guarded"

    def test_a_valid_block_table_stays_in_force_beside_an_invalid_guarded_one(self, shipped: dict[str, Path]) -> None:
        keys = shipped["root"] / "mine" / "keys.yaml"
        mixed = write_policy(
            shipped["config"],
            f'[[block.paths]]\npath = "{keys}"\nreason = "mine"\n[[guarded.paths]]\nreason = "no path"\n',
        )
        policy = judge(shipped, mixed)
        assert policy.user_policy_error is not None
        assert policy.verdict(str(keys), "read") == "block"


class TestTheTemplate:
    """The template is the user policy a reader copies, from the plugin or from the guide."""

    TEMPLATE = REPO_ROOT / "plugins" / "sentinel" / "guarded-paths.template.toml"
    GUIDE = REPO_ROOT / "user_guide" / "user-policy.qmd"

    def test_it_loads_as_a_user_policy_with_no_declarations(self, tmp_path: Path) -> None:
        copy = write_policy(tmp_path, self.TEMPLATE.read_text())
        assert load_user_policy(copy) == {"guarded": [], "block": []}

    def test_its_commented_records_load_once_uncommented(self, tmp_path: Path) -> None:
        text = re.sub(r"(?m)^# (?=\[\[|path = |reason = )", "", self.TEMPLATE.read_text())
        assert load_user_policy(write_policy(tmp_path, text)) == {"guarded": ["~/notes/"], "block": ["~/vault/"]}

    def test_the_guide_shows_the_same_text(self) -> None:
        shown = re.search(r"(?s)```toml\n(.*?)```", self.GUIDE.read_text())
        assert shown is not None
        assert shown.group(1) == self.TEMPLATE.read_text()
