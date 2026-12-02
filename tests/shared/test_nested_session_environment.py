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


HARNESSES = {"claude": "claude -p x", "codex": "codex exec x", "copilot": "copilot -p x", "pi": "pi -p x"}
# Each variable a generated command changes: the harnesses that read it, what it amounts to
# unset, and two values a session or a command gives it. `CLAUDE_CODE_SIMPLE` is a switch.
GENERATED = {
    "XDG_CONFIG_HOME": (frozenset(HARNESSES), f"{HOME}/.config", (f"{HOME}/.config", ELSEWHERE)),
    "CODEX_HOME": (frozenset({"codex"}), f"{HOME}/.codex", (f"{HOME}/.codex", ELSEWHERE)),
    "CLAUDE_CONFIG_DIR": (frozenset({"claude"}), None, (f"{HOME}/.claude", ELSEWHERE)),
    "CLAUDE_CODE_SIMPLE": (frozenset({"claude"}), None, ("0", "1")),
    "HOME": (frozenset(HARNESSES), None, (HOME, "/somewhere/else/home")),
}
ASSIGNMENT_FORMS = [
    "{name}={value}",
    "export {name}={value}",
    "declare -x {name}={value}",
    "typeset -x {name}={value}",
]
REMOVAL_FORMS = ["unset {name}", "env -u {name} true", "env --unset={name} true"]
UNSETTLED_FORMS = ['{name}="$(mktemp -d)"', "{name}+=/x", '{name}="$UNDEFINED"']
UNSETTLED = object()


@st.composite
def steps(draw: st.DrawFn) -> tuple[str, str, object]:
    """A change in command text, its variable, and the value it gives: text, `None` for unset, or `UNSETTLED`."""
    name = draw(st.sampled_from(sorted(GENERATED)))
    kind = draw(st.sampled_from(["assign", "remove", "unsettled"]))
    if kind == "remove":
        return draw(st.sampled_from(REMOVAL_FORMS)).format(name=name), name, None
    if kind == "unsettled":
        return draw(st.sampled_from(UNSETTLED_FORMS)).format(name=name), name, UNSETTLED
    value = draw(st.sampled_from(GENERATED[name][2]))
    return draw(st.sampled_from(ASSIGNMENT_FORMS)).format(name=name, value=value), name, value


def amounts_to(name: str, value: str | None) -> str | None:
    return GENERATED[name][1] if value is None else value


@given(
    # The session always has `HOME`, with the value the hooks read at import.
    held=st.fixed_dictionaries(
        {name: st.sampled_from([None, *values]) for name, (_, _, values) in GENERATED.items() if name != "HOME"}
    ),
    changes=st.lists(steps(), max_size=4),
    harness=st.sampled_from(sorted(HARNESSES)),
)
@settings(max_examples=300, deadline=None)
def test_a_command_is_refused_exactly_when_a_change_gives_another_value(
    held: dict[str, str | None], changes: list[tuple[str, str, object]], harness: str
) -> None:
    """A model of the rule: what each variable amounts to, where an unset one amounts to its recorded default.

    Each change is judged by itself, and only for a harness that reads its
    variable, so the model refuses when any one of them gives another value
    than the session has, or is not settled.
    """
    saved = {name: os.environ.get(name) for name in held}
    try:
        for name, value in held.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        session = {**held, "HOME": HOME}
        expected = any(
            harness in GENERATED[name][0]
            and (value is UNSETTLED or amounts_to(name, value) != amounts_to(name, session[name]))
            for _, name, value in changes
        )
        command = "; ".join([*(text for text, _, _ in changes), HARNESSES[harness]])
        assert (switch(command) is not None) is expected, command
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
