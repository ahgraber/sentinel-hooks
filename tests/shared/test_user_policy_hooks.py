"""The shipped hooks, run as each agent runs them, with a user policy in the home's configuration directory."""

from __future__ import annotations

import io
import json
from pathlib import Path

import guarded_paths
from hermetic import build_world, install_policy, load_hook, policy
import hook_chain
import pytest

AGENTS = ["claude", "codex", "copilot", "pi"]
# Codex honors no prompt, so an ask reaches it as a refusal.
ASKS = {"claude": "ask", "codex": "block", "copilot": "ask", "pi": "ask"}


@pytest.fixture
def home(tmp_path: Path) -> Path:
    (tmp_path / "home").mkdir()
    (tmp_path / "project").mkdir()
    return tmp_path / "home"


def write_user_policy(home: Path, text: str) -> Path:
    path = home / ".config" / "sentinel" / "guarded-paths.toml"
    path.parent.mkdir(parents=True)
    path.write_text(text)
    return path


def decide(home: Path, tool: str, tool_input: dict) -> dict[str, str]:
    return hook_chain.verdicts({"tool_name": tool, "tool_input": tool_input}, AGENTS, home, home.parent / "project")


DECLARED = """
[[block.paths]]
path = "~/vault/keys.yaml"
reason = "secret material of my own"

[[guarded.paths]]
path = "~/dotfiles/"
reason = "the source of my agent configuration"
"""


class TestUserDeclarationsReachEveryAgent:
    """Validates: UserBlockDeclaration, UserGuardedDeclaration, NoUserPolicy."""

    def test_a_read_of_a_block_declaration_is_refused(self, home: Path) -> None:
        write_user_policy(home, DECLARED)
        assert decide(home, "Read", {"file_path": "~/vault/keys.yaml"}) == dict.fromkeys(AGENTS, "block")
        assert decide(home, "Bash", {"command": "cat ~/vault/keys.yaml"}) == dict.fromkeys(AGENTS, "block")

    def test_a_write_beneath_a_guarded_declaration_asks_and_a_read_proceeds(self, home: Path) -> None:
        write_user_policy(home, DECLARED)
        assert decide(home, "Write", {"file_path": "~/dotfiles/settings.json"}) == ASKS
        assert decide(home, "Read", {"file_path": "~/dotfiles/settings.json"}) == dict.fromkeys(AGENTS, "allow")

    def test_the_callers_own_configuration_directory_is_not_read(
        self, home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        write_user_policy(tmp_path / "elsewhere", DECLARED)
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "elsewhere" / ".config"))
        assert decide(home, "Read", {"file_path": "~/vault/keys.yaml"}) == dict.fromkeys(AGENTS, "allow")

    def test_without_a_user_policy_the_same_calls_proceed(self, home: Path) -> None:
        assert decide(home, "Read", {"file_path": "~/vault/keys.yaml"}) == dict.fromkeys(AGENTS, "allow")
        assert decide(home, "Write", {"file_path": "~/dotfiles/settings.json"}) == dict.fromkeys(AGENTS, "allow")


def alone(hook: str, home: Path, tool: str, tool_input: dict, config_home: Path | None = None):
    return hook_chain.run_alone(
        hook, {"tool_name": tool, "tool_input": tool_input}, "claude", home, home.parent / "project", config_home
    )


def asked(result) -> str:
    """Return the reason of the hook's ask."""
    answer = json.loads(result.stdout)["hookSpecificOutput"]
    assert answer["permissionDecision"] == "ask"
    return answer["permissionDecisionReason"]


class TestEachHookReadsTheUserPolicyItself:
    """Validates: UserBlockDeclaration, UserGuardedDeclaration, UnparsableUserPolicy, ConfigurationDirectoryIsSet."""

    @pytest.mark.parametrize("hook", ["block-sensitive-paths.py", "block-hook-tampering.py"])
    def test_a_read_of_a_block_declaration_is_refused(self, home: Path, hook: str) -> None:
        write_user_policy(home, DECLARED)
        assert alone(hook, home, "Read", {"file_path": "~/vault/keys.yaml"}).returncode == 2
        assert alone(hook, home, "Bash", {"command": "cat ~/vault/keys.yaml"}).returncode == 2

    @pytest.mark.parametrize(
        ("path", "refused"),
        [
            ("~/vault/keys/a.txt", True),
            ("~/vault/one/keys/a.txt", True),
            ("~/vault/one/two/keys/a.txt", True),
            ("~/vault/one/other/a.txt", False),
            ("~/ledger/main.db", True),
            ("~/ledger/sub/main.db", False),
            # A copy of the tree in another place, which only the hook's own expression matches.
            ("/mnt/copy/vault/keys/a.txt", True),
            ("/mnt/copy/vault/one/two/keys/a.txt", True),
            ("/mnt/copy/ledger/main.db", True),
            ("/mnt/copy/ledger/sub/main.db", False),
        ],
    )
    def test_a_block_declaration_with_a_glob_is_refused_at_each_depth_it_names(
        self, home: Path, path: str, refused: bool
    ) -> None:
        """Validates: DoubleStarMatchesNoDirectory, DoubleStarMatchesSeveralDirectories, GlobMatchesAnyRunWithinOneSegment."""
        write_user_policy(
            home,
            '[[block.paths]]\npath = "~/vault/**/keys/"\nreason = "mine"\n'
            '[[block.paths]]\npath = "~/ledger/*.db"\nreason = "mine"\n',
        )
        hook = "block-sensitive-paths.py"
        assert (alone(hook, home, "Read", {"file_path": path}).returncode == 2) is refused
        assert (alone(hook, home, "Bash", {"command": f"cat {path}"}).returncode == 2) is refused

    def test_a_shipped_block_path_is_refused_beside_a_user_declaration_that_guards_it(self, home: Path) -> None:
        """Validates: UserGuardedBeneathAShippedBlock, through the hook that refuses a read."""
        write_user_policy(
            home,
            '[[guarded.paths]]\npath = "~/.codex/"\nreason = "mine"\n'
            '[[guarded.paths]]\npath = "~/.codex/auth.json"\nreason = "mine"\n',
        )
        hook = "block-sensitive-paths.py"
        assert alone(hook, home, "Read", {"file_path": "~/.codex/auth.json"}).returncode == 2
        assert alone(hook, home, "Bash", {"command": "cat ~/.codex/auth.json"}).returncode == 2

    @pytest.mark.parametrize("agent", AGENTS)
    def test_a_removed_location_variable_is_refused_under_each_agent(
        self, home: Path, tmp_path: Path, agent: str
    ) -> None:
        """Validates: LocationVariableRemoved."""
        moved = tmp_path / "moved"
        moved.mkdir()

        def run(command: str) -> int:
            payload = {"tool_name": "Bash", "tool_input": {"command": command}}
            return hook_chain.run_alone(
                "block-hook-tampering.py", payload, agent, home, home.parent / "project", moved
            ).returncode

        assert run('unset XDG_CONFIG_HOME; claude -p "fix the tests"') == 2
        assert run('claude -p "fix the tests"') == 0

    def test_a_write_beneath_a_guarded_declaration_asks(self, home: Path) -> None:
        write_user_policy(home, DECLARED)
        asked(alone("block-hook-tampering.py", home, "Write", {"file_path": "~/dotfiles/settings.json"}))

    @pytest.mark.parametrize("hook", ["block-sensitive-paths.py", "block-hook-tampering.py"])
    def test_a_policy_under_a_set_configuration_directory_is_read(self, home: Path, tmp_path: Path, hook: str) -> None:
        config_home = tmp_path / "outside" / "config"
        (config_home / "sentinel").mkdir(parents=True)
        (config_home / "sentinel" / "guarded-paths.toml").write_text(DECLARED)
        assert alone(hook, home, "Read", {"file_path": "~/vault/keys.yaml"}, config_home).returncode == 2

    def test_the_sensitive_path_hook_names_a_policy_that_does_not_load(self, home: Path) -> None:
        broken = write_user_policy(home, "[guarded\n")
        project = home.parent / "project"

        proceeds = alone("block-sensitive-paths.py", home, "Read", {"file_path": str(project / "notes.txt")})
        assert proceeds.returncode == 1
        assert str(broken) in proceeds.stderr

        refused = alone("block-sensitive-paths.py", home, "Read", {"file_path": "~/.codex/auth.json"})
        assert refused.returncode == 2
        assert str(broken) in refused.stderr

        asks = alone("block-sensitive-paths.py", home, "Read", {"file_path": str(project / "api_token.txt")})
        assert str(broken) in asked(asks)


class TestAUserPolicyThatDoesNotLoad:
    """Validates: UnparsableUserPolicy, BrokenUserPolicyOnAnAgentThatCannotPrompt."""

    def test_a_mutating_call_asks_and_a_read_proceeds(self, home: Path) -> None:
        write_user_policy(home, "[guarded\n")
        notes = str(home.parent / "project" / "notes.txt")
        assert decide(home, "Write", {"file_path": notes}) == ASKS
        assert decide(home, "Bash", {"command": f"rm {notes}"}) == ASKS
        assert decide(home, "Read", {"file_path": notes}) == dict.fromkeys(AGENTS, "allow")

    def test_a_shipped_block_declaration_is_still_refused(self, home: Path) -> None:
        write_user_policy(home, "[guarded\n")
        refused = dict.fromkeys(AGENTS, "block")
        assert decide(home, "Read", {"file_path": "~/.codex/auth.json"}) == refused
        assert decide(home, "Write", {"file_path": "~/.codex/auth.json"}) == refused

    def test_a_valid_block_table_is_still_refused(self, home: Path) -> None:
        write_user_policy(
            home,
            '[[block.paths]]\npath = "~/vault/keys.yaml"\nreason = "mine"\n[[guarded.paths]]\nreason = "no path"\n',
        )
        assert decide(home, "Read", {"file_path": "~/vault/keys.yaml"}) == dict.fromkeys(AGENTS, "block")

    @pytest.mark.parametrize(
        ("agent", "tool", "tool_input", "code"),
        [
            ("claude", "Write", {"file_path": "/tmp/notes.txt"}, 0),
            ("codex", "Write", {"file_path": "/tmp/notes.txt"}, 2),
            ("claude", "Write", {"file_path": "~/base/settings.json"}, 0),
            ("claude", "Read", {"file_path": "/tmp/notes.txt"}, 1),
        ],
    )
    def test_the_report_names_the_user_policy_file(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys,
        agent: str,
        tool: str,
        tool_input: dict,
        code: int,
    ) -> None:
        world = build_world(tmp_path, monkeypatch)
        rules = policy(world, guarded=["~/base/"])
        rules.user_policy_error = "user policy /somewhere/sentinel/guarded-paths.toml: it does not parse"
        hook = load_hook("block-hook-tampering")
        install_policy(monkeypatch, hook, rules)
        monkeypatch.setenv("AI_HOOK_AGENT", agent)
        monkeypatch.setattr(hook.sys, "stdin", io.StringIO(json.dumps({"tool_name": tool, "tool_input": tool_input})))
        with pytest.raises(SystemExit) as stopped:
            hook.run()
        result = capsys.readouterr()
        assert stopped.value.code == code
        assert "/somewhere/sentinel/guarded-paths.toml: it does not parse" in result.out + result.err
        if tool != "Read" and agent == "claude":
            assert json.loads(result.out)["hookSpecificOutput"]["permissionDecision"] == "ask"

    def test_the_loaded_policy_carries_the_failure(self, tmp_path: Path) -> None:
        broken = tmp_path / "sentinel" / "guarded-paths.toml"
        broken.parent.mkdir()
        broken.write_text("[guarded\n")
        assert str(broken) in guarded_paths.load_policy(user_policy=broken).user_policy_error


def link_user_policy_to_a_missing_file(home: Path) -> Path:
    path = home / ".config" / "sentinel" / "guarded-paths.toml"
    path.parent.mkdir(parents=True)
    path.symlink_to(home / "checkout" / "guarded-paths.toml")
    return path


def put_in_the_way(home: Path, what: str) -> None:
    """Make the user policy's location one that cannot be reached."""
    directory = home / ".config" / "sentinel"
    directory.parent.mkdir(parents=True, exist_ok=True)
    if what == "a file in place of the directory":
        directory.write_text("")
    elif what == "a link to a missing directory":
        directory.symlink_to(home / "checkout", target_is_directory=True)
    else:
        link_user_policy_to_a_missing_file(home)


class TestAUserPolicyWhoseLocationCannotBeReached:
    """Validates: UnreachableUserPolicy, UnreachableUserPolicyOnAnAgentThatCannotPrompt."""

    @pytest.mark.parametrize(
        "what", ["a link to a missing file", "a link to a missing directory", "a file in place of the directory"]
    )
    def test_a_mutating_call_asks_and_a_read_proceeds(self, home: Path, what: str) -> None:
        put_in_the_way(home, what)
        notes = str(home.parent / "project" / "notes.txt")
        assert decide(home, "Write", {"file_path": notes}) == ASKS
        assert decide(home, "Bash", {"command": f"rm {notes}"}) == ASKS
        assert decide(home, "Read", {"file_path": notes}) == dict.fromkeys(AGENTS, "allow")

    def test_a_shipped_block_declaration_is_still_refused(self, home: Path) -> None:
        link_user_policy_to_a_missing_file(home)
        assert decide(home, "Read", {"file_path": "~/.codex/auth.json"}) == dict.fromkeys(AGENTS, "block")

    @pytest.mark.parametrize("hook", ["block-sensitive-paths.py", "block-hook-tampering.py"])
    def test_each_hook_names_the_user_policy_file_and_the_fault(self, home: Path, hook: str) -> None:
        link = link_user_policy_to_a_missing_file(home)
        notes = str(home.parent / "project" / "notes.txt")
        tool = "Read" if hook == "block-sensitive-paths.py" else "Write"
        result = alone(hook, home, tool, {"file_path": notes})
        report = result.stderr if tool == "Read" else asked(result)
        assert f"user policy {link}" in report
        assert f"{link} is a symbolic link whose target is missing" in report

    def test_the_refusal_where_no_prompt_is_honored_names_the_load_failure(self, home: Path) -> None:
        link = link_user_policy_to_a_missing_file(home)
        notes = str(home.parent / "project" / "notes.txt")
        refused = hook_chain.run_alone(
            "block-hook-tampering.py",
            {"tool_name": "Write", "tool_input": {"file_path": notes}},
            "codex",
            home,
            home.parent / "project",
            None,
        )
        assert refused.returncode == 2
        assert f"user policy {link}" in refused.stderr
        assert "is a symbolic link whose target is missing" in refused.stderr
