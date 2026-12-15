"""The Antigravity adapter: one answer per hook event, and `deny` for every failure.

Stand-in hooks in a copy of the plugin isolate how outcomes combine and fail; the
other cases run the real shared hooks over payloads in the shape `agy` sends.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import time

from conftest import ask_py, load_adapter, record_py, record_sh, run_adapter, tool_call
import pytest

# A GitHub token in the shape the credential scan detects, split so no scanner reads this file as holding one.
TOKEN = "ghp_" + "R7kq2Lm9Xv4Bn8Tw3Yc6Pd1Hs5Jf0Ga2Ke7Q"


def assert_denied(answer: dict, *needles: str) -> None:
    assert answer["decision"] == "deny", answer
    assert "AI INSTRUCTIONS" in answer["reason"], answer
    for needle in needles:
        assert needle in answer["reason"], answer


class TestCombinedAnswer:
    """Validates: BlockUnderAntigravity, EveryHookJudgesTheToolOfTheCall."""

    def test_every_hook_allowing_is_allow_and_never_auto_approve(self, stand_in_plugin) -> None:
        result = run_adapter("PreToolUse", tool_call("write_file", {"Path": "a.txt"}), adapter=stand_in_plugin())
        assert result.exit_code == 0
        assert result.answer == {"decision": "allow"}
        assert "auto_approve" not in result.stdout

    def test_one_ask_on_a_write_is_a_force_ask_with_its_reason(self, stand_in_plugin) -> None:
        adapter = stand_in_plugin({"block-hook-tampering.py": ask_py("guarded write")})
        result = run_adapter("PreToolUse", tool_call("write_file", {"Path": "a.txt"}), adapter=adapter)
        assert result.answer == {"decision": "force_ask", "reason": "guarded write"}

    def test_a_block_beside_an_ask_is_a_deny(self, stand_in_plugin) -> None:
        adapter = stand_in_plugin(
            {
                "block-hook-tampering.py": ask_py("guarded write"),
                "block-dangerous-bash.sh": "cat > /dev/null\necho 'Blocked: dangerous' >&2\nexit 2\n",
            }
        )
        result = run_adapter("PreToolUse", tool_call("run_command", {"CommandLine": "true"}), adapter=adapter)
        assert result.exit_code == 0
        assert result.answer["decision"] == "deny"
        assert "Blocked: dangerous" in result.answer["reason"]
        assert "guarded write" not in result.answer["reason"]


class TestPayloadMapping:
    """Validates: AdaptedInvocationsCarryTheAgentName, through the real shared hooks."""

    @pytest.mark.parametrize(
        ("name", "args", "decision"),
        [
            pytest.param("read_file", {"Path": ".ssh/id_rsa"}, "deny", id="relative-path-into-a-key-directory"),
            pytest.param("run_command", {"CommandLine": "rm -rf ~"}, "deny", id="destructive-command"),
            pytest.param("write_file", {"Path": "notes.txt", "Content": "hello"}, "allow", id="plain-write"),
        ],
    )
    def test_a_call_gets_the_decision_the_same_claude_code_call_gets(self, name, args, decision) -> None:
        home = Path(os.environ["HOME"])
        result = run_adapter("PreToolUse", tool_call(name, args, cwd=home))
        assert result.answer["decision"] == decision

    def test_a_relative_path_reaches_the_hooks_resolved_against_cwd(self, stand_in_plugin, tmp_path) -> None:
        marker = tmp_path / "tampering-input.json"
        adapter = stand_in_plugin({"block-hook-tampering.py": record_py(marker)})
        run_adapter(
            "PreToolUse", tool_call("write_file", {"Path": "sub/a.txt", "Content": "x"}, cwd="/work"), adapter=adapter
        )
        received = json.loads(marker.read_text())
        assert received["tool_name"] == "Write"
        assert received["tool_input"]["file_path"] == "/work/sub/a.txt"
        assert received["tool_input"]["content"] == "x"
        assert received["session_id"] == "c1"

    def test_an_edit_reaches_the_hooks_as_an_edit_of_the_resolved_path(self, stand_in_plugin, tmp_path) -> None:
        marker = tmp_path / "tampering-input.json"
        adapter = stand_in_plugin({"block-hook-tampering.py": record_py(marker)})
        args = {"Path": "a.txt", "Target": "old", "Replacement": "new"}
        run_adapter("PreToolUse", tool_call("edit_file", args, cwd="/work"), adapter=adapter)
        received = json.loads(marker.read_text())
        assert received["tool_name"] == "Edit"
        mapped = {key: received["tool_input"][key] for key in ("file_path", "old_string", "new_string")}
        assert mapped == {"file_path": "/work/a.txt", "old_string": "old", "new_string": "new"}

    def test_a_command_reaches_the_shell_hooks_as_tool_input_command(self, stand_in_plugin, tmp_path) -> None:
        marker = tmp_path / "shell-input.json"
        adapter = stand_in_plugin({"block-dangerous-bash.sh": record_sh(marker)})
        run_adapter("PreToolUse", tool_call("run_command", {"CommandLine": "echo hi"}), adapter=adapter)
        received = json.loads(marker.read_text())
        assert received["tool_name"] == "Bash"
        assert received["tool_input"]["command"] == "echo hi"


class TestToolsOutsideTheMappings:
    """Validates: AdapterNormalizationIsTotal."""

    def test_an_unlisted_tool_is_refused_without_running_a_hook(self, stand_in_plugin, tmp_path) -> None:
        marker = tmp_path / "ran.json"
        adapter = stand_in_plugin({"block-dangerous-bash.sh": record_sh(marker)})
        result = run_adapter("PreToolUse", tool_call("view_file", {"Path": "a.txt"}), adapter=adapter)
        assert_denied(result.answer, "'view_file'", "tool-vocabulary.toml")
        assert not marker.exists()

    def test_a_passthrough_tool_reaches_the_python_hooks_under_its_own_name(self, stand_in_plugin, tmp_path) -> None:
        """Validates: DeclaredPassthroughToolProceeds. No shell hook runs; the Python hooks scan the call."""
        python_marker = tmp_path / "leaks-input.json"
        shell_marker = tmp_path / "shell-input.json"
        adapter = stand_in_plugin(
            {"block-leaks.py": record_py(python_marker), "block-dangerous-bash.sh": record_sh(shell_marker)}
        )
        result = run_adapter("PreToolUse", tool_call("invoke_subagent", {"Prompt": "hi"}), adapter=adapter)
        assert result.answer == {"decision": "allow"}
        received = json.loads(python_marker.read_text())
        assert (received["tool_name"], received["tool_input"]) == ("invoke_subagent", {"Prompt": "hi"})
        assert not shell_marker.exists()

    @pytest.mark.parametrize(
        ("arguments", "decision"),
        [
            pytest.param({"query": "weather"}, "allow", id="ordinary-arguments"),
            pytest.param({"body": f"token {TOKEN}"}, "deny", id="credential-in-arguments"),
        ],
    )
    def test_an_mcp_call_gets_the_decision_of_the_credential_scan(self, arguments, decision) -> None:
        """Validates: PassthroughToolIsScanned. Antigravity cannot ask on an MCP call, so the scan's ask refuses it."""
        args = {"ServerName": "github", "ToolName": "create_issue", "Arguments": arguments}
        result = run_adapter("PreToolUse", tool_call("call_mcp_tool", args))
        assert result.answer["decision"] == decision


class TestFailures:
    """Validates: CrashUnderAntigravity. Every failure is a deny, never an exit Antigravity passes over."""

    @pytest.mark.parametrize(
        ("hook", "body"),
        [
            pytest.param("block-leaks.py", "raise RuntimeError('broken import')\n", id="python-hook-raises"),
            pytest.param("block-leaks.py", "import sys\nsys.exit(1)\n", id="python-hook-exits-1"),
            pytest.param("bash-command-validator.sh", "cat > /dev/null\nexit 1\n", id="shell-hook-exits-1"),
            pytest.param("block-sensitive-paths.py", "print('{ not json')\n", id="reply-that-does-not-parse"),
            pytest.param("block-dangerous-bash.sh", "cat > /dev/null\necho checked\n", id="reply-that-is-not-json"),
        ],
    )
    def test_a_hook_that_fails_denies_the_call(self, stand_in_plugin, hook, body) -> None:
        adapter = stand_in_plugin({hook: body})
        result = run_adapter("PreToolUse", tool_call("run_command", {"CommandLine": "true"}), adapter=adapter)
        assert result.exit_code == 0
        assert_denied(result.answer, hook.removesuffix(".py").removesuffix(".sh"))

    @pytest.mark.parametrize(
        ("name", "args", "argument"),
        [
            pytest.param("run_command", {}, "CommandLine", id="command-missing"),
            pytest.param("run_command", {"CommandLine": ["rm", "-rf", "~"]}, "CommandLine", id="command-not-a-string"),
            pytest.param("write_file", {"Content": "x"}, "Path", id="path-missing"),
        ],
    )
    def test_a_call_without_the_argument_its_hooks_judge_is_denied(self, name, args, argument) -> None:
        result = run_adapter("PreToolUse", tool_call(name, args))
        assert result.exit_code == 0
        assert_denied(result.answer, repr(name), argument)

    @pytest.mark.parametrize(
        "stdin",
        [
            pytest.param("{ not json", id="not-json"),
            pytest.param(b'{"toolCall": {"name": "run_command", "args": {"CommandLine": "\xff"}}}', id="not-utf-8"),
            pytest.param('{"toolCall": {"name": "run_command", "args": {"CommandLine": NaN}}}', id="nan"),
            pytest.param('{"toolCall": {"name": "run_command", "args": {"CommandLine": Infinity}}}', id="infinity"),
            pytest.param(
                '{"toolCall": {"name": "run_command", "args": {"CommandLine": 1e400}}}', id="outside-a-double"
            ),
        ],
    )
    def test_a_payload_that_does_not_parse_is_denied(self, stdin) -> None:
        """Validates: PayloadThatDoesNotParseReachesTheHook. The hooks read it as it came, and one refuses it."""
        result = run_adapter("PreToolUse", stdin_text=stdin)
        assert result.exit_code == 0
        assert result.answer["decision"] == "deny"

    def test_a_shell_hook_that_cannot_start_denies_the_call(self, stand_in_plugin, tmp_path) -> None:
        """Validates: CrashUnderAntigravity, for a shell hook whose interpreter is not on `PATH`."""
        empty = tmp_path / "empty-path"
        empty.mkdir()
        result = run_adapter(
            "PreToolUse",
            tool_call("run_command", {"CommandLine": "true"}),
            adapter=stand_in_plugin(),
            env={"PATH": str(empty)},
        )
        assert result.exit_code == 0
        assert_denied(result.answer, "block-dangerous-bash.sh could not start")

    def test_an_error_in_the_adapter_itself_denies_the_call(self, stand_in_plugin) -> None:
        """Validates: CrashUnderAntigravity, for a failure outside every hook."""
        adapter = stand_in_plugin()
        (adapter.parents[2] / "hooks" / "tool-vocabulary.toml").write_text("not = [valid\n")
        result = run_adapter("PreToolUse", tool_call("run_command", {"CommandLine": "true"}), adapter=adapter)
        assert result.exit_code == 0
        assert_denied(result.answer, "Sentinel's Antigravity adapter failed")


class TestDeadline:
    """Validates: NoDecisionUnderAntigravity."""

    @pytest.mark.parametrize(
        ("hook", "body"),
        [
            pytest.param("block-leaks.py", "import time\ntime.sleep(30)\n", id="python-hook-hangs"),
            pytest.param("block-dangerous-bash.sh", "cat > /dev/null\nsleep 30\n", id="shell-hook-hangs"),
        ],
    )
    def test_a_hook_that_hangs_is_denied_soon_after_the_deadline(self, stand_in_plugin, hook, body) -> None:
        adapter = stand_in_plugin({hook: body})
        result = run_adapter(
            "PreToolUse",
            tool_call("run_command", {"CommandLine": "true"}),
            adapter=adapter,
            env={"SENTINEL_HOOK_DEADLINE_SECONDS": "2"},
        )
        assert result.exit_code == 0
        assert result.answer["decision"] == "deny"
        # The margin covers interpreter start on a loaded machine; Antigravity waits 30 seconds.
        assert result.seconds < 5

    def test_a_shell_hook_that_hangs_leaves_no_process_behind(self, stand_in_plugin, tmp_path) -> None:
        """Validates: HookDoesNotAlterWhatItJudges. No process the hook started outlives the answer."""
        marker = tmp_path / "child.pid"
        adapter = stand_in_plugin(
            {"block-dangerous-bash.sh": f"cat > /dev/null\nsleep 30 &\necho $! > '{marker}'\nwait\n"}
        )
        result = run_adapter(
            "PreToolUse",
            tool_call("run_command", {"CommandLine": "true"}),
            adapter=adapter,
            env={"SENTINEL_HOOK_DEADLINE_SECONDS": "2"},
        )
        assert result.answer["decision"] == "deny"
        child = int(marker.read_text())
        ends_at = time.monotonic() + 2
        while time.monotonic() < ends_at:
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
        os.kill(child, signal.SIGKILL)
        pytest.fail(f"the hook's child process {child} outlived the adapter")

    def test_the_environment_cannot_lengthen_the_deadline(self, monkeypatch) -> None:
        adapter = load_adapter()
        monkeypatch.setenv("SENTINEL_HOOK_DEADLINE_SECONDS", "600")
        assert adapter.deadline_seconds() == 25


def tool_directory(tmp_path: Path, programs: tuple[str, ...]) -> Path:
    """Return a directory holding the named programs, and a stand-in `gitleaks`."""
    directory = tmp_path / "bin"
    directory.mkdir()
    for program in programs:
        found = subprocess.run(["/usr/bin/which", program], capture_output=True, text=True, check=True)
        (directory / program).symlink_to(found.stdout.strip())
    gitleaks = directory / "gitleaks"
    gitleaks.write_text("#!/bin/sh\nexit 0\n")
    gitleaks.chmod(0o755)
    return directory


class TestSessionStart:
    """Validates: the session-start report reaches the user and the model."""

    def test_a_missing_program_is_sent_to_the_user_and_to_the_model(self, tmp_path) -> None:
        path = tool_directory(tmp_path, ("bash", "uv", "perl"))
        result = run_adapter("SessionStart", {"cwd": str(tmp_path), "conversationId": "c1"}, env={"PATH": str(path)})
        steps = result.answer["injectSteps"]
        assert "jq" in steps[0]["errorMessage"]["userMessage"]
        assert "jq" in steps[1]["systemMessage"]["systemMessage"]

    def test_a_clean_report_sends_nothing(self, tmp_path) -> None:
        path = tool_directory(tmp_path, ("bash", "uv", "jq", "perl"))
        result = run_adapter("SessionStart", {"cwd": str(tmp_path), "conversationId": "c1"}, env={"PATH": str(path)})
        assert result.answer == {}


def git(repo: Path, *args: str) -> str:
    command = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "commit", "-q", "--allow-empty", "-m", "first")
    return repo


class TestGitBaseline:
    """Validates: BaselineCapture, BaselineAdvancement, DriftWarning, through Antigravity's events."""

    def test_a_prompt_records_the_baseline(self, git_repo) -> None:
        result = run_adapter("PreInvocation", {"cwd": str(git_repo), "conversationId": "s1"})
        assert result.answer == {}
        assert (git_repo / ".git" / "agent-baseline-s1").read_text() == git(git_repo, "rev-parse", "HEAD")

    @pytest.mark.parametrize(("name", "advances"), [("run_command", True), ("write_file", False)])
    def test_only_a_shell_command_advances_the_baseline(self, git_repo, name, advances) -> None:
        run_adapter("PreInvocation", {"cwd": str(git_repo), "conversationId": "s1"})
        first = git(git_repo, "rev-parse", "HEAD")
        git(git_repo, "commit", "-q", "--allow-empty", "-m", "second")
        payload = tool_call(name, {"CommandLine": "true", "Path": "a.txt"}, cwd=git_repo, conversation="s1")
        payload["hookEventName"] = "PostToolUse"
        result = run_adapter("PostToolUse", payload)
        assert result.answer == {}
        expected = git(git_repo, "rev-parse", "HEAD") if advances else first
        assert (git_repo / ".git" / "agent-baseline-s1").read_text() == expected

    def test_drift_reaches_the_model_before_its_next_call_in_the_turn(self, git_repo) -> None:
        """Validates: DriftBeforeTheNextModelCall. A later model call keeps the turn's baseline."""
        turn = {"cwd": str(git_repo), "conversationId": "s1"}
        run_adapter("PreInvocation", {**turn, "invocationNum": 0})
        assert run_adapter("PreInvocation", {**turn, "invocationNum": 1}).answer == {}
        git(git_repo, "commit", "-q", "--allow-empty", "-m", "second")

        result = run_adapter("PreInvocation", {**turn, "invocationNum": 2})

        assert result.exit_code == 0
        assert "HEAD" in result.answer["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert (git_repo / ".git" / "agent-baseline-s1").read_text() == git(git_repo, "rev-parse", "HEAD~1")

    def test_the_next_turn_records_a_new_baseline(self, git_repo) -> None:
        turn = {"cwd": str(git_repo), "conversationId": "s1"}
        run_adapter("PreInvocation", {**turn, "invocationNum": 0})
        git(git_repo, "commit", "-q", "--allow-empty", "-m", "second")

        assert run_adapter("PreInvocation", {**turn, "invocationNum": 0}).answer == {}
        assert run_adapter("PreInvocation", {**turn, "invocationNum": 1}).answer == {}
