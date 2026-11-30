"""A nested session is refused where the command gives a harness variable another effective value than the session has.

One rule covers every variable. An assignment or a removal that changes
nothing is not refused, and one that the command text does not settle is.
"""

from __future__ import annotations

import os

import bash_commands
import harness_commands
from hypothesis import given, settings, strategies as st
import pytest

HOME = os.environ["HOME"]
ELSEWHERE = "/somewhere/else/config"
# Variables this module sets for a case; no case may leak one into the next.
VARIABLES = ("XDG_CONFIG_HOME", "CODEX_HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SIMPLE", "SETTLED", "UNDEFINED")


@pytest.fixture(autouse=True)
def session(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """A session with none of the variables set, which a case changes through the fixture."""
    for name in VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def switch(command: str) -> str | None:
    reading = bash_commands.read(command, "/work")
    return harness_commands.session_switch(bash_commands.nesting(reading, "/work"), "/work")


class TestAnAssignment:
    @pytest.mark.parametrize(
        "command",
        [
            'HOME="$HOME" claude -p x',
            f"HOME={HOME} claude -p x",
            'XDG_CONFIG_HOME="$HOME/.config" codex exec x',
            'XDG_CONFIG_HOME="${HOME}/.config" codex exec x',
            "XDG_CONFIG_HOME=~/.config codex exec x",
            'export XDG_CONFIG_HOME="$HOME/.config"; claude -p x',
            'env XDG_CONFIG_HOME="$HOME/.config" claude -p x',
            "CODEX_HOME=~/.codex codex exec x",
            "COPILOT_HOME=~/.copilot copilot -p x",
            "PI_CODING_AGENT_DIR=~/.pi/agent pi -p x",
            # A variable of another harness does not move this one.
            "CODEX_HOME=/tmp/x claude -p x",
            # No harness runs, so no session starts.
            "XDG_CONFIG_HOME=/tmp/x ls",
        ],
    )
    def test_one_that_changes_nothing_is_not_refused(self, command: str) -> None:
        assert switch(command) is None

    @pytest.mark.parametrize(
        "command",
        [
            "XDG_CONFIG_HOME=/tmp/empty codex exec x",
            'XDG_CONFIG_HOME="$HOME/elsewhere" codex exec x',
            "XDG_CONFIG_HOME= claude -p x",
            "CODEX_HOME=/tmp/x codex exec x",
            "HOME=/tmp/h claude -p x",
            "CLAUDE_CONFIG_DIR=~/.claude claude -p x",
            "CLAUDE_CODE_SIMPLE=1 claude -p x",
            "CLAUDE_CODE_SIMPLE=0 claude -p x",
            "bash -c 'XDG_CONFIG_HOME=/tmp/x claude -p x'",
        ],
    )
    def test_one_that_gives_another_value_is_refused(self, command: str) -> None:
        assert switch(command) is not None

    @pytest.mark.parametrize(
        "command",
        [
            'XDG_CONFIG_HOME="$(mktemp -d)" codex exec x',
            "XDG_CONFIG_HOME=`mktemp -d` codex exec x",
            'XDG_CONFIG_HOME="$UNDEFINED/.config" codex exec x',
            "XDG_CONFIG_HOME+=/x codex exec x",
            'SETTLED="$HOME/.config"; XDG_CONFIG_HOME="$SETTLED" codex exec x',
            'XDG_CONFIG_HOME="${HOME:-/tmp}/.config" codex exec x',
            "XDG_CONFIG_HOME=~other/.config codex exec x",
        ],
    )
    def test_one_the_command_does_not_settle_is_refused(self, command: str) -> None:
        assert switch(command) is not None

    def test_a_switch_variable_restated_with_the_value_the_session_has_is_not_refused(
        self, session: pytest.MonkeyPatch
    ) -> None:
        session.setenv("CLAUDE_CODE_SIMPLE", "0")
        assert switch("CLAUDE_CODE_SIMPLE=0 claude -p x") is None
        assert switch("CLAUDE_CODE_SIMPLE=1 claude -p x") is not None

    def test_a_reference_to_a_variable_the_session_holds_is_settled(self, session: pytest.MonkeyPatch) -> None:
        session.setenv("SETTLED", f"{HOME}/.config")
        assert switch('XDG_CONFIG_HOME="$SETTLED" codex exec x') is None

    def test_a_location_restated_while_the_session_has_it_set_is_not_refused(
        self, session: pytest.MonkeyPatch
    ) -> None:
        session.setenv("XDG_CONFIG_HOME", ELSEWHERE)
        assert switch(f"XDG_CONFIG_HOME={ELSEWHERE} claude -p x") is None
        assert switch('XDG_CONFIG_HOME="$XDG_CONFIG_HOME" claude -p x') is None
        assert switch('XDG_CONFIG_HOME="$HOME/.config" claude -p x') is not None


REMOVALS = [
    "unset XDG_CONFIG_HOME; claude -p x",
    "unset -v XDG_CONFIG_HOME; claude -p x",
    "env -u XDG_CONFIG_HOME claude -p x",
    "env -uXDG_CONFIG_HOME claude -p x",
    "env --unset=XDG_CONFIG_HOME claude -p x",
    "env --unset XDG_CONFIG_HOME claude -p x",
    "env -C /tmp -u XDG_CONFIG_HOME claude -p x",
]


class TestARemoval:
    @pytest.mark.parametrize("command", REMOVALS)
    def test_one_that_moves_a_location_is_refused(self, session: pytest.MonkeyPatch, command: str) -> None:
        """Validates: LocationVariableRemoved."""
        session.setenv("XDG_CONFIG_HOME", ELSEWHERE)
        assert switch(command) is not None

    @pytest.mark.parametrize("command", REMOVALS)
    def test_one_of_an_unset_variable_is_not_refused(self, command: str) -> None:
        """Validates: RemovalOfAnUnsetVariable."""
        assert switch(command) is None

    @pytest.mark.parametrize("command", REMOVALS)
    def test_one_of_a_variable_set_to_its_default_is_not_refused(
        self, session: pytest.MonkeyPatch, command: str
    ) -> None:
        session.setenv("XDG_CONFIG_HOME", f"{HOME}/.config")
        assert switch(command) is None

    @pytest.mark.parametrize(
        "command",
        ["env -i claude -p x", "env - claude -p x", "env --ignore-environment claude -p x", "env -iu X claude"],
    )
    def test_clearing_the_environment_is_refused(self, command: str) -> None:
        """Validates: EnvironmentCleared. The session has `HOME`, and no default is recorded for it."""
        assert switch(command) is not None

    def test_a_removed_switch_variable_the_session_does_not_have_is_not_refused(self) -> None:
        assert switch("unset CLAUDE_CODE_SIMPLE; claude -p x") is None


class TestAHarnessBehindAnAssignment:
    @pytest.mark.parametrize(
        "command",
        [
            'FOO="$BAR" claude --bare -p x',
            "FOO=$(true) claude --bare -p x",
            "FOO=\"$BAR\" bash -c 'claude --bare -p x'",
            'FOO="$BAR" find . -name a -exec claude --bare \\;',
        ],
    )
    def test_an_assignment_that_holds_a_variable_does_not_hide_a_session_switch(self, command: str) -> None:
        assert switch(command) == "--bare"

    def test_an_assignment_that_holds_a_variable_does_not_hide_plugin_maintenance(self) -> None:
        reading = bash_commands.read('FOO="$BAR" claude plugin disable sentinel', "/work")
        found = bash_commands.nesting(reading, "/work")
        assert harness_commands.plugin_maintenance(found) == "claude plugin disable"


# One step of a generated command: an assignment or a removal of one variable, and the value it gives.
LOCATIONS = {"default": f"{HOME}/.config", "elsewhere": ELSEWHERE, "unset": None}
ASSIGNMENT_FORMS = [
    "XDG_CONFIG_HOME={value}",
    "export XDG_CONFIG_HOME={value}",
    "declare -x XDG_CONFIG_HOME={value}",
    "typeset -x XDG_CONFIG_HOME={value}",
]
REMOVAL_FORMS = ["unset XDG_CONFIG_HOME", "env -u XDG_CONFIG_HOME true", "env --unset=XDG_CONFIG_HOME true"]
UNSETTLED_FORMS = ['XDG_CONFIG_HOME="$(mktemp -d)"', "XDG_CONFIG_HOME+=/x", 'XDG_CONFIG_HOME="$UNDEFINED"']


@st.composite
def steps(draw: st.DrawFn) -> tuple[str, str]:
    """A change in command text, and what it leaves the variable with: a location name or `unsettled`."""
    kind = draw(st.sampled_from(["assign", "remove", "unsettled"]))
    if kind == "remove":
        return draw(st.sampled_from(REMOVAL_FORMS)), "unset"
    if kind == "unsettled":
        return draw(st.sampled_from(UNSETTLED_FORMS)), "unsettled"
    location = draw(st.sampled_from(["default", "elsewhere"]))
    return draw(st.sampled_from(ASSIGNMENT_FORMS)).format(value=LOCATIONS[location]), location


@given(
    session_location=st.sampled_from(sorted(LOCATIONS)),
    changes=st.lists(steps(), max_size=4),
    harness=st.sampled_from(["claude -p x", "codex exec x", "copilot -p x", "pi -p x"]),
)
@settings(max_examples=300, deadline=None)
def test_a_command_is_refused_exactly_when_a_change_gives_another_location(
    session_location: str, changes: list[tuple[str, str]], harness: str
) -> None:
    """A model of the rule: the directory the user policy is read from, with the variable unset reading the default.

    Each change is judged by itself, so the model refuses when any one of them
    gives another directory than the session reads, or is not settled.
    """
    saved = os.environ.get("XDG_CONFIG_HOME")
    try:
        if LOCATIONS[session_location] is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = LOCATIONS[session_location]
        read = LOCATIONS[session_location] or LOCATIONS["default"]
        expected = any(
            result == "unsettled" or (LOCATIONS[result] or LOCATIONS["default"]) != read for _, result in changes
        )
        command = "; ".join([*(text for text, _ in changes), harness])
        assert (switch(command) is not None) is expected, command
    finally:
        if saved is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = saved
