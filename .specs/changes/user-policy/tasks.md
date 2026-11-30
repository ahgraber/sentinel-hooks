# Tasks: user-policy

## 1. Test isolation

- [x] 1.1 In `tests/shared/hermetic.py`, make `isolate_test_environment` remove `XDG_CONFIG_HOME` from the test environment, so that no test reads the developer's own user policy; add a case to `tests/shared/test_hermetic_home.py` that fails when the variable is still set.

## 2. Loading the user policy

- [x] 2.1 Add to `guarded_paths.py` a function that returns the user policy's path from an environment mapping and a home directory; test an absolute `XDG_CONFIG_HOME`, a relative one, an empty one, and an unset one in a new `tests/shared/test_user_policy.py` (`UserPolicyAddsDeclarations`: `ConfigurationDirectoryIsSet`, `ConfigurationDirectoryIsNotAbsolute`).
- [x] 2.2 Add a validator for a user policy document that accepts only the `guarded` and `block` tables, with `description` and `paths`, and records with `path` and `reason`; test that a `write-through` table, an `exec-through` table, an `exceptions` array, an `enforcement-floor` table, an unknown table, an unknown key, and a `<project>/` path each fail with a reason that names the entry (`TableTheUserPolicyMayNotHold`).
- [x] 2.3 Add one function that reads both files and returns the merged manifest, and make `load_policy` and `block-sensitive-paths.py` both use it; test that a user block declaration refuses a read, that a user guarded declaration asks on a write and lets a read proceed, and that an absent file leaves every verdict and finding as before (`UserBlockDeclaration`, `UserGuardedDeclaration`, `NoUserPolicy`, `UserDeclarationReachesEveryConsumer`).
- [x] 2.4 Test that a file named `sentinel/guarded-paths.toml` in the working directory adds no declaration (`PolicyFileInAProject`).
- [x] 2.5 Test the five scenarios of `UserPolicyNeverWeakensAVerdict` as example cases in `tests/shared/test_user_policy.py`.
- [x] 2.6 Add `tests/shared/test_user_policy_properties.py`, a differential property test for `UserPolicyNeverWeakensAVerdict`.
  The oracle is the shipped policy alone: for each generated path and each of read, write, and run, the merged policy's verdict is at least as strict.
  The generator makes user guarded and block declarations at, above, and beneath shipped block, floor, guarded, exec-through, and write-through locations, at undeclared locations, with `~/`, `<repo>/`, and `*` forms, and makes paths at and beneath each of them.
- [x] 2.7 Make the loader keep the shipped declarations when the user policy fails, add the user's block table where that table alone is valid, and report the failure in a field of its own that names the user policy file; test an unparsable file, a file the process cannot read, and a valid block table beside an invalid guarded table (`UnparsableUserPolicy`, `UnreadableUserPolicy`, `ValidBlockTableBesideAnInvalidOne`).

## 3. The user policy in the floor

- [x] 3.1 Add the user policy's directory to `PathPolicy._floor_directories`, whether or not it exists; in `tests/shared/test_enforcement_floor.py`, test a write to the file under a broad write-through grant, the creation of the file where none exists, the removal of its directory by a shell command, and a read (`UserPolicyIsInTheFloor`, all four scenarios).

## 4. Hook verdicts

- [x] 4.1 In `tests/shared/test_class_hook_integration.py`, run each path hook with a user policy in a temporary configuration directory, for each supported harness: a read of a user block declaration is refused, and a write beneath a user guarded declaration asks.
- [x] 4.2 Make `block-hook-tampering.py` and `block-sensitive-paths.py` judge a call before they report a user policy failure, so that a refusal stays a refusal and a mutating call that would proceed asks.
- [x] 4.3 In `tests/shared/test_policy_initialization_failures.py`, run each path hook with an unparsable user policy: a mutating call asks on an agent that prompts and is refused on one that does not, a read proceeds, a shipped block declaration still refuses, and the reason names the user policy file (`UnparsableUserPolicy`, `BrokenUserPolicyOnAnAgentThatCannotPrompt`).

## 5. Session-start report

- [x] 5.1 Change `session-policy-checks.py` to record each policy file's load failure as a report line and to continue to the harness settings; in `tests/shared/test_configuration_floor.py` or a new session-check test, cover a broken shipped manifest, a broken user policy, and both, each with a harness setting that turns hooks off (`PolicyLoadFailureDoesNotStopTheReport`, all three scenarios).
- [x] 5.2 Add the user policy's load-failure line to `user_guide/session-start-report.qmd`.

## 6. Nested-session variables

- [x] 6.1 In `tool-vocabulary.toml`, replace each harness's `environment` list with `switch-variables` and `location-variables`; add `XDG_CONFIG_HOME` with the default `~/.config` to every harness, and the defaults of `CODEX_HOME`, `COPILOT_HOME`, and `PI_CODING_AGENT_DIR`, each with its evidence and date; update `_harness_commands` in `guarded_paths.py` and `tests/shared/test_tool_vocabulary.py`.
- [x] 6.2 Add to `harness_commands.py` a function that returns, for one variable, the value a command leaves it with: unchanged, a settled value, removed, or unsettled; test literal values, `~`, `$HOME` and `${HOME}`, a reference to a variable the command changed earlier, a command substitution, `+=`, `export`, `declare`, `typeset`, a bare assignment in an earlier segment, `unset`, `env -u`, `env --unset=`, `env -i`, `env -`, and `env --ignore-environment`.
- [x] 6.3 Replace `_assigned` with a comparison of that value against the hook's environment, by effective value; in `tests/shared/test_tamper_gate.py`, update `_session_switch_commands` for the two lists and add the scenarios `LocationVariableMoved`, `LocationVariableKeepsItsValue`, `LocationVariableSetToItsDefault`, `LocationVariableWithNoRecordedDefault`, `LocationVariableRemoved`, `RemovalOfAnUnsetVariable`, `EnvironmentCleared`, and `ValueTheCommandDoesNotSettle`.
- [x] 6.4 Add a stateful property test for `SessionsWithoutTheHooksAreRefused`.
  The model is a dictionary for the environment; the generator makes a session environment and a sequence of assignments and removals of the named variables, in every form task 6.2 lists, followed by a harness command.
  The property: the command is refused exactly when one generated change gives a named variable an effective value that differs from the session's, or a generated value is unsettled.
- [x] 6.5 Ask the user to run `evidence/home-variable-default-probe.sh` for Codex, Copilot CLI, and Pi: it installs Sentinel into an isolated home and starts one session with the home variable unset and one with it set to its default, each with a tool call that a Sentinel hook refuses; add each result to `evidence/home-variable-default-probes.txt`.
  Remove the default of a harness whose hook does not answer.

## 7. Template and documentation

- [x] 7.1 Add `plugins/sentinel/guarded-paths.template.toml` with both tables empty and each form explained in comments; test that it loads as a user policy with no declarations.
- [x] 7.2 Add a user guide page for the user policy: the location, the two tables, the commands that create the directory and copy the template, what a load failure does and how to repair it, and the advice to leave `XDG_CONFIG_HOME` unset or to set it for every harness; test that the page's copy of the template equals the file.
- [x] 7.3 Add the user policy to `README.md`, with a link to the guide page.
- [x] 7.4 Draft the `[Unreleased]` entry in `CHANGELOG.md` with the `changelog` skill: the user policy, the nested-session rule's changed verdicts, and the session-start report's change.

## 8. Checks

- [x] 8.1 Measure one hook call that writes, with and without a user policy of 20 declarations, and record both times in `design.md` Risks.
- [x] 8.2 Run the full test suite and every hook in `.pre-commit-config.yaml` on the changed files.
