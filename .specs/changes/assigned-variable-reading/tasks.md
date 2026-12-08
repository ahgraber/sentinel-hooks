# Tasks: assigned-variable-reading

## 1. Measure the hook's environment

- [x] 1.1 Write a probe hook that prints the sorted names in its environment to a file under `$TMPDIR`, and the steps to register it for one session on each agent; put it in `tmp/`, not in the plugin.
- [x] 1.2 On Claude Code, run the probe and compare its names with the names `export -p` prints in the Bash tool, in a sandboxed session and in a session without the sandbox; record the names each side holds alone.
  The sandboxed session is measured.
  The session without the sandbox is skipped (2026-12-08, decided with the user).
- [ ] 1.3 Give the user the same steps for Codex, Copilot, and Pi, and record each result.
  Skipped (2026-12-08, decided with the user).
- [x] 1.4 Record the results in `design.md` under `ExportedNamesComeFromTheHooksEnvironment`; if a shell exports names its hook does not hold, bring the fallback in Risks to the user before group 4 starts.

## 2. Lexer: resolve a settled reference

- [x] 2.1 Add to `shell_words.py` the set of bash's own variables and its prefixes, with a function that answers whether a name is one.
- [x] 2.2 Test the set against each installed bash: run it with an empty environment, list the variables it sets, and fail on a name the set does not hold.
- [x] 2.3 Record in each token its `$NAME` and `${NAME}` references, each with its place, its name, and whether it is inside double quotes, and whether the token holds any other expansion; test, through the reading of a command that settles the name, unquoted, double-quoted, braced, adjacent-text, and two-reference words, and a single-quoted `$NAME`, which is no reference.
- [x] 2.4 Name the candidates from a first reading of the command; test one assignment, two assignments, `NAME+=`, an array assignment, a loop variable, each word that sets a variable out of sight, an assigning `${…}` expansion, an arithmetic command, an assignment to one of bash's own variables, and an operand that has the name of such a word.
- [x] 2.5 Settle a candidate in `_lex` at a segment of resolved assignment words that bash always runs, and resolve a later operand or redirection target; test every scenario of `AVariableTheCommandSetsIsResolved` by name.
- [x] 2.6 Test that the scenarios of `AWordTheShellRewritesIsResolvedOrRefused` hold as before, with `ASubstitutionIsUnresolvable` over a variable the command does not set.
- [x] 2.7 Extend the differential property test `test_bash_runs_only_the_words_the_lexer_handed`: generate commands with plain assignments and references, and check `BashPassesTheResolvedWord` against bash with each program replaced by a recorder.
  The generator covers a quoted and an unquoted reference, a braced reference beside text, two references in one word, a value with white space, a pattern character, a leading `-`, and a leading `~`, an assignment after `&&` and inside each compound command, a second assignment, a use before the assignment, and a pattern written beside a reference.
- [x] 2.8 Extend `test_expansions_remain_unresolved` so that every other expansion form, and a reference in command position, in an assignment's value, and in a here-document body, stays unresolved.

## 3. Sensitive-path hook: a path through a variable

- [x] 3.1 Add rows to `tests/shared/sensitive-path-cases.json` for `TheVariableHoldsTheWholePath`, `TheVariableHoldsAPartOfTheName`, and `AWriteThroughTheVariable`, and for the forms `BashReadBestEffort` leaves out of scope (`c=cat; $c .env`, `export f=.env; cat "$f"`), each with the verdict it has on every agent.
- [x] 3.2 Add rows for a placeholder dotenv file named through a resolved variable: `F=.env.example; cat $F` has the verdict of `cat .env.example`.
- [x] 3.3 Run the sensitive-path suite and the Pi suite over the table; fix the hook only if a row fails for a reason other than the lexer.

## 4. Tamper hook: a plain assignment

- [x] 4.1 List each existing test whose expectation this change's requirements replace, with the requirement that replaces it, and get the user's approval before editing any of them.
- [x] 4.2 Record in `SegmentReading`, for a segment that holds only plain assignments, each name it assigns and the reach of the assignment: the name stays in the shell, the name is one of bash's own variables, or the hook's environment holds the name; test each reach, a segment that assigns names of two reaches, and that an unresolvable value, an assignment before a program, and `export` record no such fact.
- [x] 4.3 Judge a segment in `block-hook-tampering.py` from the recorded reach, as `AnAssignmentSegmentRunsNoProgram` states; test `AReadThroughAnAssignedVariable`, `AnAssignmentAlone`, `AWriteThroughAnAssignedVariable`, `ARedirectionThroughAnAssignedVariable`, `AnAssignmentBesideAnUnrecognizedCommand`, `AnAssignmentToOneOfBashsOwnVariables`, `AnAssignmentToANameTheSessionExports`, and `AnAssignmentThatHandsItsValueToAProgram`, each on an agent that asks and on one that refuses.
- [x] 4.4 Make `Reading.stopping_syntax` name an assignment only where it stopped recognition, and say which reach; test the reason and the rewrite it offers for each reach, and for an unknown program beside a plain assignment.
  Test the same reasons in the sensitive-path hook's refusal of a placeholder dotenv read (`block_placeholder_form`), which states what `stopping_syntax` returns: a placeholder read beside an assignment to one of bash's own variables, and one beside an unknown program and a plain assignment.
- [x] 4.5 Add a differential property test for `AnyCommandAndItsWrittenOutForm`: generate a command of recognized reads, writes, and unknown programs over guarded and unguarded paths, write it once with plain assignments and references and once with the values written out, and compare the two verdicts: never less strict, and equal where every other segment is recognized.
- [x] 4.6 For each utility in `READ_ONLY_UTILITIES`, record in `design.md` whether an environment name can supply an option that writes a file or runs a program, with the source; bring any such utility to the user.
- [x] 4.7 Add cases to the tamper hook's command tests for the probes in the proposal's Intent and for `PATH=<dir>; cat <guarded file>`, each on an agent that asks and on one that refuses; `tests/shared/guarded-path-cases.json` holds paths, not commands.

## 5. Documents and checks

- [x] 5.1 Update `README.md` and `user_guide/` where they describe a command with a variable, and the limits they list.
- [x] 5.2 Draft the `CHANGELOG.md` entry under `[Unreleased]` with the `changelog` skill: the verdicts that tighten, and the read that proceeds.
- [x] 5.3 Run the full test suite and every hook in `.pre-commit-config.yaml` over the changed files.
