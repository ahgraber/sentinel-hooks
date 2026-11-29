# Tasks: user-policy

## 1. Test isolation

- [ ] 1.1 In `tests/shared/hermetic.py`, make `isolate_test_environment` remove `XDG_CONFIG_HOME` from the test environment, so that no test reads the developer's own user policy; add a case to `tests/shared/test_hermetic_home.py` that fails when the variable is still set.

## 2. Loading the user policy

- [ ] 2.1 Add to `guarded_paths.py` a function that returns the user policy's path from an environment mapping and a home directory; test an absolute `XDG_CONFIG_HOME`, a relative one, an empty one, and an unset one in a new `tests/shared/test_user_policy.py` (`UserPolicyAddsDeclarations`: `ConfigurationDirectoryIsSet`, `ConfigurationDirectoryIsNotAbsolute`).
- [ ] 2.2 Add a validator for a user policy document that accepts only the `guarded` and `block` tables, with `description` and `paths`, and records with `path` and `reason`; test that a `write-through` table, an `exec-through` table, an `exceptions` array, an `enforcement-floor` table, an unknown table, an unknown key, and a `<project>/` path each fail with a reason that names the entry (`TableTheUserPolicyMayNotHold`).
- [ ] 2.3 Make `load_policy` read the user policy, append its guarded and block records to the shipped lists, and build one `PathPolicy`; test that a user block declaration refuses a read, that a user guarded declaration asks on a write and lets a read proceed, and that an absent file leaves every verdict and finding as before (`UserBlockDeclaration`, `UserGuardedDeclaration`, `NoUserPolicy`, `UserDeclarationReachesEveryConsumer`).
- [ ] 2.4 Test that a file named `sentinel/guarded-paths.toml` in the working directory adds no declaration (`PolicyFileInAProject`).
- [ ] 2.5 Test the five scenarios of `UserPolicyNeverWeakensAVerdict` as example cases in `tests/shared/test_user_policy.py`.
- [ ] 2.6 Add `tests/shared/test_user_policy_properties.py`, a differential property test for `UserPolicyNeverWeakensAVerdict`.
  The oracle is the shipped policy alone: for each generated path and each of read, write, and run, the merged policy's verdict is at least as strict.
  The generator makes user guarded and block declarations at, above, and beneath shipped block, floor, guarded, exec-through, and write-through locations, at undeclared locations, with `~/`, `<repo>/`, and `*` forms, and makes paths at and beneath each of them.
- [ ] 2.7 Make `load_policy` keep the shipped declarations when the user policy fails, add the user's block table where that table alone is valid, and set `error` to a message that names the user policy file; test an unparsable file, a file the process cannot read, and a valid block table beside an invalid guarded table (`UnparsableUserPolicy`, `UnreadableUserPolicy`, `ValidBlockTableBesideAnInvalidOne`).
- [ ] 2.8 Make a conflict or floor finding name the file that holds each declaration; test a user block declaration at the location of a shipped carve-out.

## 3. The user policy in the floor

- [ ] 3.1 Add the user policy's directory to `PathPolicy._floor_directories`, whether or not it exists; in `tests/shared/test_enforcement_floor.py`, test a write to the file under a broad write-through grant, the creation of the file where none exists, the removal of its directory by a shell command, and a read (`UserPolicyIsInTheFloor`, all four scenarios).

## 4. Hook verdicts

- [ ] 4.1 In `tests/shared/test_class_hook_integration.py`, run each path hook with a user policy in a temporary configuration directory, for each supported harness: a read of a user block declaration is refused, and a write beneath a user guarded declaration asks.
- [ ] 4.2 In `tests/shared/test_policy_initialization_failures.py`, run each path hook with an unparsable user policy: a mutating call asks on an agent that prompts and is refused on one that does not, a read proceeds, a shipped block declaration still refuses, and the reason names the user policy file (`UnparsableUserPolicy`, `BrokenUserPolicyOnAnAgentThatCannotPrompt`).

## 5. Session-start report

- [ ] 5.1 Change `session-policy-checks.py` to record each policy file's load failure as a report line and to continue to the harness settings; in `tests/shared/test_configuration_floor.py` or a new session-check test, cover a broken shipped manifest, a broken user policy, and both, each with a harness setting that turns hooks off (`PolicyLoadFailureDoesNotStopTheReport`, all three scenarios).
- [ ] 5.2 Add the user policy's load-failure line to `user_guide/session-start-report.qmd`.

## 6. Nested-session variables

- [ ] 6.1 In `tool-vocabulary.toml`, replace each harness's `environment` list with `switch-variables` and `location-variables`; add `XDG_CONFIG_HOME` with the default `~/.config` to every harness, and the defaults of `CODEX_HOME`, `COPILOT_HOME`, and `PI_CODING_AGENT_DIR`, each with its evidence and date; update `_harness_commands` in `guarded_paths.py` and `tests/shared/test_tool_vocabulary.py`.
- [ ] 6.2 Add to `harness_commands.py` a function that returns, for one variable, the value a command leaves it with: unchanged, a settled value, removed, or unsettled; test literal values, `~`, `$HOME` and `${HOME}`, a reference to a variable the command changed earlier, a command substitution, `+=`, `export`, `declare`, `typeset`, a bare assignment in an earlier segment, `unset`, `env -u`, `env --unset=`, `env -i`, `env -`, and `env --ignore-environment`.
- [ ] 6.3 Replace `_assigned` with a comparison of that value against the hook's environment, by effective value; in `tests/shared/test_tamper_gate.py`, update `_session_switch_commands` for the two lists and add the scenarios `LocationVariableMoved`, `LocationVariableKeepsItsValue`, `LocationVariableSetToItsDefault`, `LocationVariableWithNoRecordedDefault`, `LocationVariableRemoved`, `RemovalOfAnUnsetVariable`, `EnvironmentCleared`, and `ValueTheCommandDoesNotSettle`.
- [ ] 6.4 Add a stateful property test for `SessionsWithoutTheHooksAreRefused`.
  The model is a dictionary for the environment; the generator makes a session environment and a sequence of assignments and removals of the named variables, in every form task 6.2 lists, followed by a harness command.
  The property: the command is refused exactly when the model's final effective value of some named variable differs from the session's, or a generated value is unsettled.
- [ ] 6.5 Ask the user to start one session of Codex, Copilot CLI, and Pi with the home variable set to its default and Sentinel installed, and to make one tool call that a Sentinel hook answers; add each result to `evidence/home-variable-default-probes.txt`.
  Remove the default of a harness whose hook does not answer.

## 7. Template and documentation

- [ ] 7.1 Add `plugins/sentinel/guarded-paths.template.toml` with both tables empty and each form explained in comments; test that it loads as a user policy with no declarations.
- [ ] 7.2 Add a user guide page for the user policy: the location, the two tables, the commands that create the directory and copy the template, what a load failure does and how to repair it, and the advice to leave `XDG_CONFIG_HOME` unset or to set it for every harness; test that the page's copy of the template equals the file.
- [ ] 7.3 Add the user policy to `README.md`, with a link to the guide page.
- [ ] 7.4 Draft the `[Unreleased]` entry in `CHANGELOG.md` with the `changelog` skill: the user policy, the nested-session rule's changed verdicts, and the session-start report's change.

## 8. Checks

- [ ] 8.1 Measure one hook call that writes, with and without a user policy of 20 declarations, and record both times in `design.md` Risks.
- [ ] 8.2 Run the full test suite and every hook in `.pre-commit-config.yaml` on the changed files.
