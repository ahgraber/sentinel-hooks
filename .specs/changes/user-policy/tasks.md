# Tasks: user-policy

## 1. Test isolation

- [x] 1.1 In `tests/shared/hermetic.py`, make `isolate_test_environment` remove `XDG_CONFIG_HOME` from the test environment, so that no test reads the developer's own user policy; add a case to `tests/shared/test_hermetic_home.py` that fails when the variable is still set.

- [x] 1.2 Make `isolate_test_environment` also remove every switch and location variable that `tool-vocabulary.toml` names, and every variable that points `git` at another repository; add a case for each set to `tests/shared/test_hermetic_home.py`.

- [x] 1.3 Make `tests/pi/shipped-registration.test.mjs` remove the same variables, read from `tests/shared/hermetic.py`, so the Node tests read no user policy of the developer and commit in no repository of the developer.

- [x] 1.4 In `tests/shared/shellprobe.py`, use the first `bash` of version 4 or later, wait for every process a command starts, and start each command in an empty working directory; in `tests/shared/test_mvdan_sh_corpus.py`, name the inputs that loop without end, so any other input that reaches the time limit fails the test.

- [x] 1.5 Start each test of the Claude, Codex, and Copilot suites in the repository root; start the hook with `uv` on both sides of the Copilot adapter comparison; list files Git does not yet track in `test_no_sentinel_file_matches_a_name_pattern`; restore `AI_HOOK_AGENT` after the Pi dispatcher tests.

## 2. Loading the user policy

- [x] 2.1 Add to `guarded_paths.py` a function that returns the user policy's path from an environment mapping and a home directory; test an absolute `XDG_CONFIG_HOME`, a relative one, an empty one, and an unset one in a new `tests/shared/test_user_policy.py` (`UserPolicyAddsDeclarations`: `ConfigurationDirectoryIsSet`, `ConfigurationDirectoryIsNotAbsolute`).
- [x] 2.2 Add a validator for a user policy document that accepts only the `guarded` and `block` tables, with `description` and `paths`, and records with `path` and `reason`; test that a `write-through` table, an `exec-through` table, an `exceptions` array, an `enforcement-floor` table, an unknown table, an unknown key, and a `{session}/` path each fail with a reason that names the entry (`TableTheUserPolicyMayNotHold`).
- [x] 2.3 Add one function that reads both files and returns the merged manifest, and make `load_policy` and `block-sensitive-paths.py` both use it; test that a user block declaration refuses a read, that a user guarded declaration asks on a write and lets a read proceed, and that an absent file leaves every verdict and finding as before (`UserBlockDeclaration`, `UserGuardedDeclaration`, `NoUserPolicy`, `UserDeclarationReachesEveryConsumer`).
- [x] 2.4 Test that a file named `sentinel/guarded-paths.toml` in the working directory adds no declaration (`PolicyFileInAProject`).
- [x] 2.5 Test the five scenarios of `UserPolicyNeverWeakensAVerdict` as example cases in `tests/shared/test_user_policy.py`.
- [x] 2.6 Add `tests/shared/test_user_policy_properties.py`, a differential property test for `UserPolicyNeverWeakensAVerdict`.
  The oracle is the shipped policy alone: for each generated path and each of read, write, and run, the merged policy's verdict is at least as strict.
  The generator makes user guarded and block declarations at, above, and beneath shipped block, floor, guarded, exec-through, and write-through locations, at undeclared locations, with `~/`, `{repo}/`, and `*` forms, and makes paths at and beneath each of them.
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

## 8. Project start-up files

- [x] 8.1 Record in `evidence/project-start-up-files.md` each project file a supported harness loads when a session starts, what the harness asks before it loads the file, and the source.

- [x] 8.2 Add `tests/shared/test_project_start_up_files.py`: for each harness, a write to each file that starts a program asks in the working directory and in a checkout seen from another working directory, a shell command that creates an extension asks, and a read proceeds (`ProjectStartUpFilesAreInTheFloor`, all four scenarios).

- [x] 8.3 In the same file, test that a write to each instruction file, agent definition, and command at the root of a checkout asks, that a write to a skill asks and a run of its script proceeds, and that an ordinary file proceeds (`ProjectInstructionTextIsGuarded`, all five scenarios).

- [x] 8.4 Add the declarations to `guarded-paths.toml`: the floor entries under `{repo}/` and `{session}/`, the guarded entries under `{repo}/`, and the skills directories as exec-through under `{repo}/`.

- [x] 8.5 Add the files to `user_guide/asks-and-refusals.qmd`, the files not covered to `user_guide/limits.qmd`, and the entry to `CHANGELOG.md`.

- [x] 8.6 In `tests/shared/test_path_class_policy.py`, test the `**` segment: it matches no directory and several, a directory declaration is measured from its closest match, any other use of `**` fails to load, a directory beneath it holds the location only by the names the declaration fixes, and text names the location at any depth (`GlobForms`, the six `DoubleStar` and directory scenarios).
  Remove the case that pinned `**` as unrecognized under `OneGlobForm`.

- [x] 8.7 In `tests/shared/test_user_policy.py`, test that a user declaration with `**` applies at any depth and that a misplaced `**` fails the user policy; add `**` segments to the generator of `tests/shared/test_user_policy_properties.py`.

- [x] 8.8 Make `guarded_paths.py` read the `**` segment in the distance check, the ancestor check, and the text fragment, and reject every other use of `**` in the shipped manifest and the user policy.

- [x] 8.9 Change each project start-up entry under `{repo}/` to `{repo}/**/`; in `tests/shared/test_project_start_up_files.py`, test a write to each file below the root of a checkout, a nested skills directory, and a rename of a directory that a start-up location names and of one that none names (`McpServerListIsWrittenBelowTheCheckoutRoot`, `InstructionFileIsWrittenBelowTheCheckoutRoot`).

- [x] 8.10 Add the `**` form to `guarded-paths.template.toml` and `user_guide/user-policy.qmd`, and update `user_guide/asks-and-refusals.qmd`, `user_guide/limits.qmd`, and `evidence/project-start-up-files.md`.

- [x] 8.11 Write every path keyword in braces, with one meaning for each name: `{repo}/` and `{session}/` in `guarded-paths.toml`, `guarded_paths.py`, the template, and the guide, and `{agent}/` in `configuration-floor.toml` and `configuration_floor.py`; update the tests that name a keyword.

- [x] 8.12 Give each project settings and hook file of the floor a `{repo}/**/` entry; in `tests/shared/test_project_start_up_files.py`, test a write to each below the root of a checkout and in a working directory outside a checkout (`ProjectSettingsAreInTheFloorAtAnyDepth`, both scenarios).

- [x] 8.13 Make `repo_root_of` read a `.jj` entry as the root of a repository; test a Jujutsu workspace without `.git` in `tests/shared/test_guarded_paths.py`, and a write to `AGENTS.md` in one and in a plain directory in `tests/shared/test_project_start_up_files.py` (`ARepositoryIsAGitOrJujutsuCheckout`, both scenarios).

- [x] 8.14 In `shell_words.py`, read a word that holds an ANSI-C escape bash versions decode differently as unresolvable, with the word each version passes among its paths, and give a here-document delimiter that holds one no reading; test each such escape in `tests/shared/test_shell_words.py`, both decoders against a real bash of each version in `tests/shared/test_ansi_c_decoding.py`, and a protected file behind one in `tests/shared/test_project_start_up_files.py` (`AnEscapeThatBashVersionsDecodeDifferentlyIsUnresolvable`).

- [x] 8.15 In `block-sensitive-paths.py`, read a `**` segment of a block path as any number of directories; test a block path with `**` and one with `*` through the hook at each depth, under the home and in a copy elsewhere, in `tests/shared/test_user_policy_hooks.py` (`GlobForms`).

- [x] 8.16 Test a here-document delimiter that bash versions decode differently in `tests/shared/test_shell_words.py`, a launcher behind an assignment that does not resolve in `tests/shared/test_tamper_gate.py`, and the session check inside a Git checkout, a Jujutsu workspace, and a plain directory in `tests/shared/test_session_tool_checks.py`.

- [x] 8.17 Test through the hooks: a shipped block path beside a valid user policy in `tests/shared/test_user_policy_hooks.py`; a removed location variable under each agent in the same file (`LocationVariableRemoved`); a shipped start-up entry in a directory above the session's directory in `tests/shared/test_project_start_up_files.py`; and a Jujutsu workspace colocated with Git in `tests/shared/test_guarded_paths.py` (`JujutsuWorkspaceColocatedWithGit`).

## 9. Checks

- [x] 9.1 Measure one hook call that writes, with and without a user policy of 20 declarations, and record both times in `design.md` Risks.
- [x] 9.2 Run the full test suite and every hook in `.pre-commit-config.yaml` on the changed files.

## 10. Follow-up

- [ ] 10.1 Propose a change that shows a Codex user the text of each error the session check reports.
