"""The suite runs against a home of its own and no harness variables, never the developer's setup."""

import os
from pathlib import Path
import pwd

from hermetic import GIT_REPOSITORY_VARIABLES, HARNESS_VARIABLES


def test_the_suite_runs_against_a_home_of_its_own() -> None:
    home = Path(os.environ["HOME"])
    assert home != Path(pwd.getpwuid(os.getuid()).pw_dir)
    assert home.name.startswith("sentinel-test-home-")


def test_the_suite_runs_without_harness_variables() -> None:
    assert [name for name in HARNESS_VARIABLES if name in os.environ] == []


def test_every_variable_that_switches_a_harness_is_a_harness_variable() -> None:
    assert {"CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_PLUGIN_DIRS", "CODEX_HOME"} <= set(HARNESS_VARIABLES)
    assert "HOME" not in HARNESS_VARIABLES


def test_the_suite_runs_without_the_variables_that_point_git_at_another_repository() -> None:
    assert [name for name in GIT_REPOSITORY_VARIABLES if name in os.environ] == []


def test_the_suite_reads_no_user_policy_of_the_developer() -> None:
    """`XDG_CONFIG_HOME` moves the user policy, so the suite's own home decides where it is."""
    assert "XDG_CONFIG_HOME" not in os.environ
