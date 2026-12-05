# Tasks: portable-codex-hook-commands

## 1. The installer's commands

- [ ] 1.1 In `tests/codex/test_codex_install_hooks.py`, let `run_installer` take a home directory and pass it as `HOME`, and add a failing test that two home directories, each with the same version beneath `.codex`, give hook files with the same commands, none of which holds either home directory (`CodexHookCommandsHoldNoHomeDirectory`: `TwoHomeDirectoriesGiveTheSameCommands`).
- [ ] 1.2 Add a failing test that a command written under one home directory runs the stand-in hook beneath a second home directory when `HOME` names the second, and passes the registration's arguments (`CommandRunsTheHookBeneathTheHomeOfTheRunningUser`).
- [ ] 1.3 Add a failing test that the same command, with `HOME` set to a home directory with no copy, exits 2 and prints the installer's command with `~` (`NoCopyBeneathTheHomeOfTheRunningUser`).
- [ ] 1.4 In `install-hooks.py`, write the hook's path and the installer's command as `design.md` `TheHomeIsReadWhenTheCommandRuns` describes, and update the docstrings of `guarded` and `installer_command`.
- [ ] 1.5 Confirm that `test_install_writes_the_registration_from_the_installed_copy` and `test_a_written_entry_refuses_with_the_installer_command_when_its_hook_is_missing` still pass for a copy outside the home directory (`InstalledCopyOutsideTheHomeDirectory`).
- [ ] 1.6 Add a test that an install over entries with the full path of a copy beneath the home directory leaves each hook once and no home directory in any command (`EntriesWithAFullPathAreReplaced`).

## 2. The configuration floor

- [ ] 2.1 In `tests/shared/test_configuration_floor.py`, add a case that a Codex hook state which switches off an entry written with `~` is reported with the hook's file name.

## 3. Documentation

- [ ] 3.1 In `user_guide/install.qmd`, in the Codex steps, say that the hook file can be shared between machines with different home directories, and that each machine needs the same version of Sentinel.
- [ ] 3.2 Add an entry under `[Unreleased]`, `Changed`, in `CHANGELOG.md`, drafted with the `changelog` skill.

## 4. Checks

- [ ] 4.1 Run `scripts/apps-test.sh` for `shared`, `claude`, `codex`, `copilot`, and `pi`.
- [ ] 4.2 Run the hooks on every changed file, as `AGENTS.md` "Definition of Done" gives the command.
