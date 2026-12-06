# Tasks: program-semantics-table

Paths are relative to the repository root.
`hooks/` means `plugins/sentinel/hooks/`, and `tests/` means `tests/shared/`, unless a task says otherwise.

## 1. Record the verdicts before anything moves

- [ ] 1.1 Write `tests/program-reading-cases.json`: every probe form in `proposal.md` and the review findings, each with the program, effects, completeness, and per-hook verdict expected after the change; mark each case that fails today as expected-to-fail.
  Run each form against the code at `HEAD` first, and record a form the hooks already judge correctly as a passing case, not as expected-to-fail.
- [ ] 1.2 Add `tests/test_program_reading_cases.py`, which runs every case against today's hooks and fails if an expected-to-fail case passes or any other case fails.
- [ ] 1.3 Capture today's verdict for every case in `guarded-path-cases.json`, `sensitive-path-cases.json`, and `program-reading-cases.json` on every hook into `tests/pre-catalog-verdicts.json`, with a script that regenerates it from a named commit.
- [ ] 1.4 List the approved loosenings in `tests/approved-loosenings.json`, one case each: a read under `nice`, `caffeinate`, and `env`, an admitted utility spelled with a trusted-directory path, and each admitted `git` read.
  List spec corrections apart in `tests/spec-corrections.json`, each with the baseline requirement it restores.
  `bash -e <existing exec-through script>` is a correction only if the verdicts recorded in 1.3 show it gated today; if it already proceeds, record it as a passing case.
  Add no loosening without a dated approval in the proposal's Resolved Questions; a looser verdict found later that no baseline requirement supports goes to the user first.
- [ ] 1.4a Add `bash -e <existing exec-through script>` and `python3 -e <code>` to `tests/program-reading-cases.json` with today's verdicts, so the effect of correcting their parse is visible.
- [ ] 1.4b Add the here-document cases to `tests/program-reading-cases.json`: each data reader and each record sink of `UnrecognizedCommandsAreGated`, and each route by which a named reader still runs its input, with today's verdicts.
- [ ] 1.4c Add the `git` read cases to `tests/program-reading-cases.json` with today's verdicts: `git diff -- <guarded file>`, `git diff -- <dir>/`, a bare `git diff`, `git show HEAD:<path>`, `git log`, `git grep`, and `git blame` on a guarded file, and each with `-c core.pager=<cmd>`, `-c diff.external=<cmd>`, and `GIT_EXTERNAL_DIFF=<cmd>`.
- [ ] 1.4d Add the trust-store cases to `tests/program-reading-cases.json`, after `trust-store-reads` is committed: a recognized read of a declared trust store proceeds; any program that names a trust store the user cannot change proceeds; an unrecognized command on a trust store the user can change is refused in the retry form; a recognized write is refused.
  Record today's verdict for `curl --cacert <bundle>`, `uv pip install --cert <bundle>`, and `openssl x509 -in <bundle>` on a trust store the user can change.
- [ ] 1.4e Run the lexer experiment: write an adapter from `shfmt --to-json` (mvdan/sh, one pinned version) to the lexer's segments, and run it, the lexer, and `ShellProbe` over `tests/corpus/mvdan-sh-inputs.json` and generated commands; record each input where the three disagree and which one Bash supports.
- [ ] 1.4f If 1.4e finds a lexer defect the present tests miss, keep the adapter as a test that holds the lexer to `shfmt` on those input classes, skipped where `shfmt` is absent, and fix each defect; if it finds none, record the result in `design.md` and add no test.
- [ ] 1.5 Benchmark the full hook path of the four Bash-reading hooks over the verdict cases on today's code and record the timings in `tests/benchmarks/pre-catalog.json`.

## 2. Inventory the programs agents run

- [ ] 2.1 Add `scripts/program-inventory.py` from the pilot's `inventory.py` (in the main checkout's `._scratch/program-semantics-pilot/`), under the repository's script conventions, with a `just` recipe, extended to record shell functions and aliases the agent's shell defines.
- [ ] 2.2 Run the inventory for each harness on each platform available, and commit the results under `.specs/changes/program-semantics-table/inventory/`; record each harness and platform that was not run.
- [ ] 2.3 Write the declared coverage list `hooks/programs/_coverage.toml`: today's recognized programs (destroyers, writers, store commands, privilege tools, admitted readers, data readers, record sinks, wrappers, interpreters, launchers, and the builtins that bind a name or change the shell's state) and the privilege tools, wrappers, launchers, interpreters, and shells this change names, adding each wrapper, launcher, and shell in Tracekit's tables that the list lacks (`draft-table.md`, Prior art).

## 3. Catalog schema and loader

- [ ] 3.1 Write `hooks/programs/SCHEMA.md` from `draft-table.md`, with the changes from the pilot and the review, as the reference audit workers and reviewers read.
- [ ] 3.2 Implement `hooks/program_catalog.py`: `entry(name)` returning an entry, an `InvalidEntry`, or `None`, reading from disk per call, following `_aliases.toml` and shared grammars with a cycle check; and `validate_all()`.
  Locate `programs/` beside the module.
- [ ] 3.3 Test the loader: a valid entry; a file that does not parse; an undefined field or effect; a duplicate name across entries; a duplicate option spelling for one implementation; an alias to a missing entry; a shared-grammar cycle; a missing verification record; a `long-prefixes` field, which the validator rejects; an entry repaired between two calls (`AnInvalidEntryDisablesOnlyItsProgram`, `TheCatalogIsCheckedAgainstItsUsers`).
- [ ] 3.4 Test that an invalid `tar` entry leaves `cat` readable and makes `gtar` invalid (`OneEntryIsInvalid`, `AnAliasReachesAnInvalidEntry`).

## 4. First audit batch

- [ ] 4.1 Write the second audit brief from the pilot's `BRIEF.md` with the verifiers' recommended changes: ask what each subcommand does with no operands, name the operand positions a retype affects, check `-h` against the option string, build the environment-variable list line by line, record per-implementation parser probes, run `--version` first, and record sources and the verification result in each entry.
- [ ] 4.2 Audit every program in `_coverage.toml` that today's hooks recognize, with haiku workers and one sonnet verification pass per batch; correct every `effect-under` finding before the entry is committed.
- [ ] 4.3 Audit `uv`, `uvx`, `ruff`, `pre-commit`, `git`, `gh`, `op`, `kubectl`, and the privilege tools `sudo`, `su`, `doas`, `pkexec`, `run0`, `runuser`, `setpriv`, `chroot`, `systemd-run`, and macOS `osascript`.
- [ ] 4.3a For the programs with large option sets (`git`, `gh`, `kubectl`, `docker`, `curl`), generate option arity from the program's own source or help output, as Tracekit does, and seed wrapper and subcommand rows from `bash-classify`; each seeded row still gets its verification pass.
- [ ] 4.4 Add `tests/test_catalog_coverage.py`: every program in `_coverage.toml` has a valid entry, and every program and refused option in `tests/pre-catalog-verdicts.json` sources is stated (`NoRecognitionIsLostInTheMove`, `AProgramRecognizedBeforeTheMove`).

## 5. The walker

- [ ] 5.1 Add the `Effect` and context types to `bash_commands.py`, and add `effects`, `complete`, and `stopped_at` to `SegmentReading`, leaving every existing field and its consumers as they are (`design.md`, `TheReadingGrowsFromTheExistingShapes`).
- [ ] 5.1a Make `bash_commands.read` contain its own faults: an exception raised while loading an entry or walking a segment ends that segment's recognition and is recorded as its reason; test `AnEntryOfTheWrongShape`, `AFaultWhileWalking` with an injected fault, and `ArbitraryCommandText` as a property test over random command text (`ReadingACommandNeverFails`).
- [ ] 5.2 Implement option parsing over an entry: clusters, value letters, attached values, `--`, numeric options, single-dash long options, dashless clusters, and `options-before-operands` per implementation.
- [ ] 5.3 Test option parsing against the catalog scenarios: `AValueLetterInsideACluster`, `AWordAfterTheEndOfOptions`, `AnUnlistedOption`, `AnAbbreviatedLongOption`.
- [ ] 5.4 Implement per-implementation reading with documented rejection and the union of accepting implementations; test `TwoImplementationsReadOneCommand`, `OneImplementationRejectsTheCommand`, and `OneImplementationIsUnsettled`.
- [ ] 5.5 Implement modes, subcommands, retypes, implicit effects, and effect sets; test `CodeAndAWriteInOneSegment`, `AModeSelectsTheFileDirection`, `AnEffectNoWordNames`, `AnInterpreterGivenNoScript`, and `RepositoryStateIsNotADirectoryChange`.
- [ ] 5.6 Implement nested reading through `command`, `shell-text`, and launchers with context (directory, expanding shell, environment) and the nesting bound `NESTING_LIMIT`; test `WrappersInAnyOrder`, `APathSpelledProgram`, `ShellTextInsideAWrapper`, `NestingBeyondTheBound`, `AGlobExpandedBeforeADirectoryChange`, `AGlobExpandedInsideANestedShell`, `AnOuterRedirectionBesideAChildOperand`, `ALauncherOfACommand`, `AnUncatalogedChildOfAnInstaller`, and `ProgramTextWithoutAFile`.
- [ ] 5.7 Implement launchers that generate arguments; test `ALauncherBuildsItsArguments`, `AKnownChildBeforeGeneratedWords`, `AReplacementInsideAnArgument` with a replacement holding `..`, `AChildRunInTheDirectoryItFinds`, and `AFixedTargetBesideGeneratedWords`.
- [ ] 5.8 Seed the table of pre-catalog effects in `bash_commands.py`, held apart from the catalog, from `_OPERAND_EXTRACTORS`, the sensitive-path write forms, the privilege tools, and the store commands; test `AnInvalidEntryForAProgramRecognizedToday`.
- [ ] 5.8a Implement the `env -S` split-string decoder from the GNU and FreeBSD manuals (quotes, `\_`, the other escapes, `${NAME}` as unknown), in place of `_env_split` and `_env_split_text`, and test it against a harmless argument recorder (`/usr/bin/env -S '/bin/echo …'`) for each escape, never running a privilege tool.
- [ ] 5.8b Implement the stop rule with `possible` effects for the stopped program, later named programs, and names split out of command strings as the union of the wrapper's own grammar, Bash lexing, and program-name runs; test `AnExpansionInTheOperands`, `AnUnsplitCommandLine`, `EffectsFoundBeforeTheEnd`, `TheStoppedProgramItself`, `AQuotedNameInAnUnsplitCommandLine`, `ADangerousProgramAfterTheStop`, and `AProgramWithNoEntry`.
- [ ] 5.8c Build `nesting()` from the walker's nested readings, with each possible program of the stop rule as an invocation, and confirm over the verdict cases that every invocation `possible_commands` yields today is still yielded.
- [ ] 5.9 Mark each segment that changes the shell's state for later segments: a segment that is only an assignment, and the builtins `export`, `declare`, `typeset`, `local`, `readonly`, `unset`, `set`, `shopt`, `enable`, `hash`, `alias`, `source`, `.`, `eval`, `read`, `printf -v`, `mapfile`, `readarray`, and a function definition; test each form, and test that `cd` is not marked.
  Compute `rebinds_command` from the same mark, and keep the here-document rule's reach over the whole command.
- [ ] 5.10 Test that the `option` kind no longer decides a removed file (`shell-lexing` `AnOperandSpelledLikeAnOption`).
- [ ] 5.11 Compute `programs` and `builder` from the reading's `shell-text`, `code`, and `command` effects, in place of `own_program_text`, `_shell_code`, `_inline_code`, `_su_code`, `_privileged_shell`, and `reads_stdin_program`; the verdict cases hold.
- [ ] 5.12 Benchmark the walker over the verdict cases and compare with `tests/benchmarks/pre-catalog.json`.

## 6. Read admission

- [ ] 6.1 Write `hooks/read-admission.toml` from `READ_ONLY_UTILITIES`, `WRITE_OPTIONS`, `REQUIRED_FIRST_OPTION`, `RESPONSE_FILE_UTILITIES`, the `jq` module check, and `READ_WRAPPERS`, adding `nice`, `caffeinate`, and `env` with its condition, and the trusted directories.
- [ ] 6.1a Add the data readers and the record sinks to `read-admission.toml` from `DATA_READERS` and `_keeps_here_document_as_data`: `git commit` and `git tag` with `-F -`, `gh pr` and `gh issue` with `--body-file -`, and `tee`.
- [ ] 6.1b Add the `git` entry to `read-admission.toml`: the subcommands `diff`, `show`, `log`, `blame`, `grep`, and `status`, the refused options, and Git's configuration declared as a hidden input that does not bar admission; test `AGitReadOfAGuardedFile`, `AGitReadThatChoosesAProgram`, `AGitReadThatWritesAFile`, and `AGitSubcommandThatChangesTheWorkTree`.
- [ ] 6.2 Add `tests/test_read_admission_against_catalog.py`: every effect beyond a read and a plain value belongs to a refused option, and every hidden input that supplies options, runs a program, or names files is neutralized (`TheCatalogShowsAnUncoveredEffect`, `AHiddenInputThatChangesOnlyPresentation`, `ARefusedOptionRecognizedBeforeTheMove`).
- [ ] 6.3 Keep the test that runs each admitted utility against a second file operand (`UtilityWritesAFileNamedAsAnOperand`).

## 7. Tamper hook

- [ ] 7.1 Move read recognition in `block-hook-tampering.py` onto the reading and `read-admission.toml`, including the spelling rule for utilities and wrappers and the rule that a shell-state change ends read and run recognition for every later segment.
- [ ] 7.1a Move the here-document reader test onto the reading and the admitted list's data readers and record sinks, in place of `_git_record_sink` and `_keeps_here_document_as_data`; the here-document cases of 1.4b hold, except the read after a state change that the approved spec change gates.
- [ ] 7.2 Test the `UnrecognizedCommandsAreGated` scenarios, old and new: `ATransparentWrapperKeepsAReadARead`, `AWrapperThatWritesEndsTheRead`, `AnAssignmentNamesAHiddenInput`, `AnAssignmentLoadsCode`, `AReadThroughNestedWrappers`, `AStateChangeBeforeARead`, `AStateChangeAfterARead`, and `AWrapperAtAnUntrustedPath`.
- [ ] 7.3 Test the `ReadClassifierAdmitsOnlySelfDescribingUtilities` scenarios, old and new: `ARefusedOptionUnderAnotherSpelling`, `AUtilityAtAnUntrustedPath`, `AUtilityAtATrustedPath`, and `AUtilityDirectlyInTheStore`.
- [ ] 7.4 Move the ancestor gate onto delete, write, and permission effects, `known` and `possible`, and refuse on every agent where the ancestor holds an enforcement-floor location.
- [ ] 7.4a Add the floor backstop that does not read the catalog: `rm`, `rmdir`, `mv`, `shred`, `trash`, `unlink`, and `find` with `-delete` or an execution action, by base name through any wrapper the text shows, naming a path that encloses a floor location, are refused; an unresolved operand that could enclose one is refused.
- [ ] 7.5 Test the `ADestructiveOperationOnAnAncestorReachesTheUser` scenarios, old and new: `AnAncestorRemovedThroughWrappers`, `AnAncestorAfterTheEndOfOptions`, `AnAncestorWithAnInvalidEntry`, `AnAncestorWithAnUnlistedOption`, `AnAncestorBehindAWrapperTheReadingStoppedAt`, `AnAncestorRemovedByAnUncatalogedProgram`, `AnAncestorOfTheFloorIsRemoved` on each agent's encoding, `AnAncestorOfOnlyGuardedLocations`, `TheFloorWithAWrongCatalogEntry`, `AnUnresolvedOperandThatMayHoldTheFloor`, `AFileOnTheFloorIsEdited`, `AnAncestorWithAnInvalidPermissionEntry`, `AShownTargetOfAGeneratedCommand`, and `ATargetOnlyInTheInput`; and test that a directory holding only a location the guard finds at runtime is not gated for that reason.

## 8. Sensitive-path hook

- [ ] 8.1 Move `_write_words` in `block-sensitive-paths.py` onto the reading's write, delete, and permission effects, keeping the by-name forms beside them, and move `_programs` onto `nesting()`.
- [ ] 8.2 Test `CopyWithATargetDirectoryOption`, `InPlaceEditUnderAWrapper`, the baseline scenarios, and a write target after a stopped reading.
- [ ] 8.3 Test that `BlockBashReadFromZeroAccessPath` verdicts are unchanged over `sensitive-path-cases.json`.
- [ ] 8.3a After `trust-store-reads` is synced, write the delta for `sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration` from the baseline text: the added condition and scenarios for a tool that loads the trust store and for one that prints it; record it in `design.md` "Spec Changes" (approved by the user 2026-12-06).
- [ ] 8.4 Add that condition to `block-sensitive-paths.py`, in the helper that computes what excuses a read: a command that names a trust store the user can change proceeds when the reading is complete and each word that names the trust store carries `path-load` and no other effect.
- [ ] 8.5 Test the condition: `curl --cacert <bundle>` and `uv pip install --cert <bundle>` proceed; `openssl x509 -in <bundle>`, `cat <bundle>`, a second word that names the bundle with another effect, a stopped reading, and a program with no row keep the verdict they have without the condition.

## 9. Leak hook

- [ ] 9.0 Test the leak hook's word-by-word store recognizer against today's store cases with `program_catalog` and `hooks/programs/` absent, so the fallback is shown to depend on neither.
- [ ] 9.1 Move store-command detection in `block-leaks.py` onto the reading, in place of `_subcommand_words` over `nesting().invocations`, keeping the word-by-word recognizer as the fallback for an incomplete reading or an invalid `op` or `kubectl` entry.
- [ ] 9.2 Test the `RefuseUserOnlyCredentialStores` scenarios, old and new: `StoreReadUnderAWrapper`, `GlobalOptionsBeforeTheSubcommand`, `StoreReadWithAnOptionBeforeItsSubcommand`, `StoreCommandWithAnInvalidEntry`, `ResourceListWithAnInvalidEntry`, `DecodedSpellingWithAnInvalidEntry`, and `StoreReadBuiltByALauncher`.

## 10. Privilege refusal

- [ ] 10.1 Add the privilege check to `block-destructive-ops.py` over the reading, `known` and `possible`, separate from its pattern table.
- [ ] 10.2 Test the `BlockPrivilegeEscalation` scenarios: `SudoCommand`, `PrivilegeUnderAWrapper`, `PrivilegeByPath`, `AnotherPrivilegeTool`, `PrivilegeInsideShellText`, `PrivilegeInAnUnsplitCommandLine`, `PrivilegeQuotedInAnUnsplitCommandLine`, `PrivilegeSplitByTheWrappersOwnEscape`, `PrivilegeBehindAnInvalidWrapperEntry`, `PrivilegeBeyondTheNestingBound`, and `ALookup`.
- [ ] 10.3 Test that every command `block-dangerous-bash.sh` refuses today is still refused.

## 10a. Harness commands

- [ ] 10a.1 Move what `env` and `unset` remove in `harness_commands.py` onto the reading's environment context, in place of `_env_removals` and `_CLEARS_THE_ENVIRONMENT`; the harness-command tests and the session-without-hooks refusals hold.

## 10b. Retire the old helpers

- [ ] 10b.1 Confirm that no hook, and no landed form of `single-command-rule-engine`, calls `invocation`, `invoked`, `_strip_privilege`, `possible_commands`, `_env_split`, `_env_value_follows`, `_env_split_text`, `own_program_text`, `_shell_code`, `_inline_code`, `_su_code`, `_privileged_shell`, `launched_arguments`, `watch_script`, `_after_options`, `_operands`, `_option_value`, `_git_record_sink`, or `_OPERAND_EXTRACTORS` in `bash_commands.py`; where the rule engine landed first and still calls one, move that call onto the reading first.
- [ ] 10b.2 Delete the helpers listed in 10b.1 and the per-program option sets beside them from `bash_commands.py`, and run the shared and Pi suites.
- [ ] 10b.3 Test that `shell_words.command_position` reads `command` and `builtin` as their catalog entries state them.

## 11. Reports

- [ ] 11.1 Add catalog validation and the uncataloged count and list file to `session-policy-checks.py`; test `ValidCatalog`, `InvalidCatalogEntry`, `InvalidAliasIndex`, and `UncatalogedProgramsOnThePath`.
- [ ] 11.2 Emit the at-use warning for an uncataloged program or an invalid entry on an allowed call; test `AnUncatalogedProgramOnAWarningAgent`, `AnUncatalogedProgramOnAnAgentWithoutWarnings`, and `AnEntryCorruptedDuringASession` on each agent's encoding.
- [ ] 11.3 Test `AnInvalidEntryInARefusal` on each agent's encoding: the reason of an ask and of a refusal names the invalid entry and its defect, for an invalid wrapper entry and for an invalid child entry, kept apart from the allowed-call warning test.

## 12. Checks and parity

- [ ] 12.1 Put the catalog validation and coverage tests in the shared suite, so `scripts/apps-test.sh shared` fails on an invalid catalog (`AnEntryWithAnUndefinedEffect`, `AnAdmittedProgramWithoutAnEntry`, `SharedGrammarsThatFormACycle`, `AnEntryWithoutAVerificationRecord`).
- [ ] 12.2 Add a cross-validation test, marked `crossvalidation`, that compares each entry's option spellings with the installed binary's `--help` per implementation present on the host.
- [ ] 12.3 Run every verdict table through each agent's adapter (`cross-agent-capability-parity` `VerdictSurfacesAgree`) and the Pi suite.
- [ ] 12.4 Run `tests/pre-catalog-verdicts.json` against the new hooks and confirm every verdict is the recorded one or stricter, except the cases in `tests/approved-loosenings.json` and `tests/spec-corrections.json` (`AVerdictCaseFromBeforeTheMove`, `ASpecCorrection`).
- [ ] 12.5 Mark the expected-to-fail cases in `program-reading-cases.json` as expected to pass, and run the shared and Pi suites.
- [ ] 12.6 Extend `tests/test_plugin_self_contained.py`: in a copy of the plugin directory outside any checkout, each Bash-reading hook imports, finds `programs/` and `read-admission.toml` beside its modules, and reaches the checkout's verdict on the program-reading cases (`plugin-distribution` `ThePluginIsSelfContained`).
- [ ] 12.7 Test that Pi's package and each plugin manifest ship `programs/` and `read-admission.toml`, so no harness installs the hooks without them.

## 13. Remaining audit and documentation

- [ ] 13.1 Audit the rest of the declared coverage in batches, each with its verification pass.
- [ ] 13.2 Update `README.md` and `user_guide/` in the same commits as the behavior they describe: the admitted reads, `git` reads included; the privilege refusal under wrappers; the floor refusal; the uncataloged-program report in `session-start-report.qmd`; and, in `limits.qmd`, the `PATH` limit and that a catalog correction reaches a user with a release.
- [ ] 13.3 State in the repository's contributor guidance that program grammar is declared in `hooks/programs/` and admission in `read-admission.toml`, and draft the `CHANGELOG.md` entries with the `changelog` skill.
