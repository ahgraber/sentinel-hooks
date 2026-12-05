# Tasks: unreachable-user-policy

## 1. Loading

- [x] 1.1 In `tests/shared/test_user_policy.py`, add a failing test for each location that cannot be reached: a link to a missing file at the policy's location, a link to a missing directory in place of the directory that holds it, and a regular file in place of that directory.
  Each asserts that `load_user_policy` raises `ManifestError` and that the reason names the path at fault (`UserPolicyAddsDeclarations`: `UserPolicyIsALinkToAMissingFile`, `UserPolicyDirectoryIsALinkToAMissingDirectory`, `UserPolicyDirectoryIsAFile`).
- [x] 1.2 In the same file, add a test that a configuration directory with no `sentinel` directory, and a home with no configuration directory, each load as an empty policy (`NoUserPolicyDirectory`); the test for a `sentinel` directory with no file exists as `test_an_absent_file_declares_nothing` (`NoUserPolicy`).
- [x] 1.3 In `guarded_paths.py`, make `_read_user_policy` raise `ManifestError` for a location that cannot be reached, as `design.md` `AbsentIsDecidedByWhatIsPresent` describes, and update the function's docstring and the docstring of `load_user_policy`.
- [x] 1.4 In `tests/shared/test_user_policy.py`, in `TestAUserPolicyThatDoesNotLoad`, test that `with_user_policy` returns the shipped declarations, no user block path, and a fault that names the policy file, for a link to a missing file; this covers the second read in `_valid_user_block`.
- [x] 1.5 In the same file, add to the locations that cannot be reached a link to a file in place of the `sentinel` directory, whose reason is that it is not a directory, and a link to a missing directory in place of the configuration directory (`ConfigurationDirectoryIsALinkToAMissingDirectory`).
  Make the reason follow `design.md` `AbsentIsDecidedByWhatIsPresent`, and name the path once in it.

## 2. Response in the hooks

- [x] 2.1 In `tests/shared/test_user_policy_hooks.py`, add the class `TestAUserPolicyWhoseLocationCannotBeReached`, because the cases of `TestAUserPolicyThatDoesNotLoad` write a file's text: for each of the three locations a mutating call asks and a read proceeds, and for a link to a missing file a shipped block declaration is still refused, and the response names the user policy file (`UserPolicyLoadFailureIsReported`: `UnreachableUserPolicy`).
- [x] 2.2 In the same class, test that the mutating call is refused under an agent that honors no prompt, and that the reason names the load failure (`UnreachableUserPolicyOnAnAgentThatCannotPrompt`).
- [x] 2.3 Test that `block-sensitive-paths.py` names a policy whose location cannot be reached, in the same class, in one test with `block-hook-tampering.py`.

## 3. Session-start report

- [x] 3.1 In `tests/shared/test_session_tool_checks.py`, test that the report names the user policy file and the path at fault for a link to a missing file, and that it reports nothing about the user policy where the `sentinel` directory does not exist.

## 4. Documentation

- [x] 4.1 In `user_guide/session-start-report.qmd`, under "your policy file does not load", add the two causes (a link whose target is missing, and a file in place of the `sentinel` directory) and the repair for each.
- [x] 4.2 In `user_guide/policy-reference.qmd`, in the file location rules, state when Sentinel treats the policy as absent and when it treats the location as a load failure.
- [x] 4.3 Add an entry under `[Unreleased]`, `Fixed`, in `CHANGELOG.md`, drafted with the `changelog` skill.

## 5. Checks

- [x] 5.1 Run `scripts/apps-test.sh` for `shared`, `claude`, `codex`, `copilot`, and `pi`.
- [x] 5.2 Run the hooks on every changed file, as `AGENTS.md` "Definition of Done" gives the command.
