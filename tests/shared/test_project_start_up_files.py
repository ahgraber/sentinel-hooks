"""The shipped hooks, run as each agent runs them, over the project files a harness loads when a session starts."""

from __future__ import annotations

from pathlib import Path
import subprocess

import hook_chain
import pytest

AGENTS = ["claude", "codex", "copilot", "pi", "antigravity"]
# Codex honors no prompt, so an ask reaches it as a refusal. Antigravity holds an
# ask for Bash, Read, and Write, the only tools these cases call.
ASKS = {"claude": "ask", "codex": "block", "copilot": "ask", "pi": "ask", "antigravity": "ask"}
PROCEEDS = dict.fromkeys(AGENTS, "allow")

PROGRAM_FILES = [
    ".mcp.json",
    ".github/mcp.json",
    ".vscode/mcp.json",
    ".pi/mcp.json",
    ".pi/extensions/added.ts",
    ".github/extensions/added/extension.mjs",
    ".github/lsp.json",
    ".vscode/tasks.json",
    ".agents/hooks.json",
    ".agents/plugins/added/plugin.json",
    ".agents/plugins.json",
    ".agents/mcp_config.json",
    ".gemini/config.json",
]
INSTRUCTION_FILES = [
    "AGENTS.md",
    "AGENTS.override.md",
    "CLAUDE.md",
    "CLAUDE.local.md",
    "GEMINI.md",
    ".claude/CLAUDE.md",
    ".github/copilot-instructions.md",
    ".pi/SYSTEM.md",
    ".pi/APPEND_SYSTEM.md",
    ".claude/rules/style.md",
    ".claude/agents/reviewer.md",
    ".claude/commands/deploy.md",
    ".claude/output-styles/plain.md",
    ".codex/agents/reviewer.toml",
    ".github/instructions/python.instructions.md",
    ".github/agents/reviewer.agent.md",
    ".github/prompts/review.prompt.md",
    ".pi/prompts/review.md",
]
SKILLS_DIRECTORIES = [".claude/skills", ".agents/skills", ".github/skills", ".pi/skills"]


@pytest.fixture
def home(tmp_path: Path) -> Path:
    (tmp_path / "home").mkdir()
    return tmp_path / "home"


@pytest.fixture
def checkout(home: Path) -> Path:
    path = home / "work" / "checkout"
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "--quiet", str(path)], check=True)
    return path


@pytest.fixture
def plain_directory(home: Path) -> Path:
    path = home / "work" / "plain"
    path.mkdir(parents=True)
    return path


def decide(home: Path, cwd: Path, tool: str, tool_input: dict) -> dict[str, str]:
    return hook_chain.verdicts({"tool_name": tool, "tool_input": tool_input}, AGENTS, home, cwd)


class TestProjectStartUpFilesAreInTheFloor:
    """Validates: McpServerListIsWritten, McpServerListIsWrittenBelowTheCheckoutRoot, ExtensionIsWrittenFromAnotherHarness, StartUpFileOnAnAgentThatCannotPrompt, StartUpFileIsRead, AntigravityHookFileIsWritten, AntigravityPluginIsAddedToTheProject, AntigravityPluginListIsWritten."""

    @pytest.mark.parametrize("name", PROGRAM_FILES)
    def test_a_write_in_the_working_directory_asks(self, home: Path, plain_directory: Path, name: str) -> None:
        assert decide(home, plain_directory, "Write", {"file_path": str(plain_directory / name)}) == ASKS

    @pytest.mark.parametrize("name", PROGRAM_FILES)
    def test_a_write_in_a_checkout_asks_from_any_working_directory(
        self, home: Path, checkout: Path, plain_directory: Path, name: str
    ) -> None:
        assert decide(home, plain_directory, "Write", {"file_path": str(checkout / name)}) == ASKS

    @pytest.mark.parametrize("name", PROGRAM_FILES)
    def test_a_write_below_the_root_of_a_checkout_asks(self, home: Path, checkout: Path, name: str) -> None:
        assert decide(home, checkout, "Write", {"file_path": str(checkout / "packages" / "api" / name)}) == ASKS

    def test_a_removal_asks_only_for_a_directory_that_a_start_up_location_names(
        self, home: Path, checkout: Path
    ) -> None:
        assert decide(home, checkout, "Bash", {"command": "mv packages/api/.pi packages/api/.kept"}) == ASKS
        assert decide(home, checkout, "Bash", {"command": "mv packages/api packages/web"}) == PROCEEDS

    @pytest.mark.parametrize(
        "name", [".mcp.json", ".vscode/tasks.json", ".claude/settings.json", ".codex/config.toml"]
    )
    def test_a_write_in_a_directory_above_the_working_directory_asks(
        self, home: Path, plain_directory: Path, name: str
    ) -> None:
        """Outside a checkout, the floor covers the working directory and each directory above it."""
        session = plain_directory / "packages" / "api"
        session.mkdir(parents=True)
        assert decide(home, session, "Write", {"file_path": str(plain_directory / name)}) == ASKS
        assert decide(home, session, "Write", {"file_path": str(plain_directory / "AGENTS.md")}) == PROCEEDS

    def test_a_shell_command_that_creates_an_extension_asks(self, home: Path, checkout: Path) -> None:
        command = f"cp {checkout}/draft.ts {checkout}/.pi/extensions/added.ts"
        assert decide(home, checkout, "Bash", {"command": command}) == ASKS

    def test_a_shell_command_that_adds_an_antigravity_plugin_asks(self, home: Path, checkout: Path) -> None:
        assert decide(home, checkout, "Bash", {"command": f"mkdir -p {checkout}/.agents/plugins/added"}) == ASKS

    def test_a_read_proceeds(self, home: Path, checkout: Path) -> None:
        assert decide(home, checkout, "Read", {"file_path": str(checkout / ".mcp.json")}) == PROCEEDS


SETTINGS_FILES = [
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".codex/config.toml",
    ".codex/work.config.toml",
    ".codex/hooks.json",
    ".codex/rules/default.rules",
    ".vscode/settings.json",
    ".github/hooks/check.json",
    ".github/copilot/settings.json",
    "app.code-workspace",
    ".pi/settings.json",
    ".pi/sandbox.json",
]


class TestProjectSettingsAreInTheFloorAtAnyDepth:
    """Validates: SettingsFileIsWrittenBelowTheCheckoutRoot, SettingsFileIsWrittenOutsideACheckout."""

    @pytest.mark.parametrize("name", SETTINGS_FILES)
    def test_a_write_below_the_root_of_a_checkout_asks(self, home: Path, checkout: Path, name: str) -> None:
        assert decide(home, checkout, "Write", {"file_path": str(checkout / "packages" / "api" / name)}) == ASKS

    @pytest.mark.parametrize("name", SETTINGS_FILES)
    def test_a_write_in_the_working_directory_asks_outside_a_checkout(
        self, home: Path, plain_directory: Path, name: str
    ) -> None:
        assert decide(home, plain_directory, "Write", {"file_path": str(plain_directory / name)}) == ASKS


class TestProjectInstructionTextIsGuarded:
    """Validates: ProjectInstructionFileIsWritten, InstructionFileIsWrittenBelowTheCheckoutRoot, ProjectSkillIsWritten, ProjectSkillScriptRuns, SkillsBesideTheAntigravityFilesStayRunnable, InstructionFileOnAnAgentThatCannotPrompt, OrdinaryProjectFileIsWritten."""

    @pytest.mark.parametrize("name", INSTRUCTION_FILES)
    def test_a_write_at_the_root_of_a_checkout_asks(self, home: Path, checkout: Path, name: str) -> None:
        assert decide(home, checkout, "Write", {"file_path": str(checkout / name)}) == ASKS

    @pytest.mark.parametrize("name", INSTRUCTION_FILES)
    def test_a_write_below_the_root_of_a_checkout_asks(self, home: Path, checkout: Path, name: str) -> None:
        assert decide(home, checkout, "Write", {"file_path": str(checkout / "packages" / "api" / name)}) == ASKS

    def test_a_write_in_a_jujutsu_workspace_asks_and_one_in_a_plain_directory_proceeds(
        self, home: Path, plain_directory: Path
    ) -> None:
        workspace = home / "work" / "workspace"
        (workspace / ".jj").mkdir(parents=True)
        assert decide(home, workspace, "Write", {"file_path": str(workspace / "docs" / "AGENTS.md")}) == ASKS
        assert decide(home, plain_directory, "Write", {"file_path": str(plain_directory / "AGENTS.md")}) == PROCEEDS

    @pytest.mark.parametrize("directory", [*SKILLS_DIRECTORIES, "packages/api/.claude/skills"])
    def test_a_write_to_a_skill_asks_and_a_run_of_its_script_proceeds(
        self, home: Path, checkout: Path, directory: str
    ) -> None:
        script = checkout / directory / "release" / "scripts" / "check.sh"
        script.parent.mkdir(parents=True)
        script.write_text("#!/bin/sh\n")
        script.chmod(0o755)
        assert decide(home, checkout, "Write", {"file_path": str(script)}) == ASKS
        assert decide(home, checkout, "Write", {"file_path": str(script.parents[1] / "SKILL.md")}) == ASKS
        assert decide(home, checkout, "Bash", {"command": f"sh {script}"}) == PROCEEDS

    def test_a_name_spelled_with_an_escape_bash_versions_decode_differently_is_still_judged(
        self, home: Path, checkout: Path
    ) -> None:
        """Validates: AnEscapeThatBashVersionsDecodeDifferentlyIsUnresolvable."""
        # Built here so that no tool decodes the escapes before bash would.
        letter_m, letter_e = chr(92) + "u006d", chr(92) + "u0065"
        assert decide(home, checkout, "Bash", {"command": f"echo x > $'AGENTS.{letter_m}d'"}) == ASKS
        assert decide(home, checkout, "Bash", {"command": f"cat $'.{letter_e}nv'"}) == dict.fromkeys(AGENTS, "block")

    def test_an_ordinary_file_proceeds(self, home: Path, checkout: Path) -> None:
        assert decide(home, checkout, "Write", {"file_path": str(checkout / "README.md")}) == PROCEEDS
        assert decide(home, checkout, "Write", {"file_path": str(checkout / "docs" / "AGENTS-notes.md")}) == PROCEEDS
