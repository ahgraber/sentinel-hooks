# Design: program-semantics-table

## Context

- The shared hooks run as one short Python process per tool call, on four agents.
  `block-hook-tampering.py`, `block-sensitive-paths.py`, `block-leaks.py`, and `block-destructive-ops.py` read every Bash command, and each harness's registration under `plugins/sentinel/harnesses/` already names all four.
  The design adds no hook and changes no registration.
- Sentinel is a plugin that each harness installs as a copy, and every hook runs from the installed copy (`plugin-distribution` `HooksRunFromTheInstalledPlugin`).
  The plugin directory holds every file its hooks read (`ThePluginIsSelfContained`), and `tests/shared/test_plugin_self_contained.py` holds a copy outside any checkout to the checkout's verdicts.
  A new data file therefore ships with a release and is present wherever the module that reads it is.
  A copy changes only when the harness installs a new version, or when something edits the copy in place, which the enforcement floor asks about.
- The repository's checks are the five test suites (`scripts/apps-test.sh`) and the hooks in `.pre-commit-config.yaml`.
  The repository has no other build or check step.
- `hook-interface` `ErrorHandlingByDamagePotential` sends `block-destructive-ops.py`, a hook that refuses a named class of command, to `Block` on an error judging a call, and the path hooks to `Ask`.
- `shell_words.py` lexes a command into segments of typed words with the directories each segment may run in.
  It reads `command` and `builtin` in `command_position`, to find the program that a `cd` belongs to; it holds no other program's grammar.
- `bash_commands.py` holds today's per-program knowledge and three public shapes that hooks consume:
  - `read(command, cwd) -> Reading`, with one `SegmentReading` per segment (`read_only`, `destroyed`, `programs`, `builder`, `rebinds_command`, `run_targets`, `anchored`) and `stopping_syntax()`, which names why recognition stopped.
    The tamper hook and the sensitive-path hook build their refusal reasons from it.
  - `nesting(reading, cwd) -> Nesting`, which reads through program text and launchers to depth 4 (`NESTING_LIMIT`) and returns `invocations`, `unread` commands judged word by word, and `past_limit` text.
    The tamper hook, the leak hook, and `harness_commands.py` judge from it.
  - `possible_commands(segment)`, which returns every word that may start the wrapped command, for the hooks that refuse on a match.
    It exists because the wrapper readers misread option values.
    This design replaces the knowledge behind those shapes with the catalog and keeps the module as the place hooks call.
- `hook-interface` `NoSideEffects` binds a hook while it judges a tool call; the session-start check is not judging one.
- The pilot rows, verification reports, and one macOS host inventory are outside the repository, in the maintainer's scratch directory `._scratch/program-semantics-pilot/` of the main checkout; they seed the audit and are not shipped.
  The tasks that use them copy what they need into the repository.
- Claude Code's shell defines `find` and `grep` as functions that run binaries built into `claude`; the hooks treat those as the harness's own and do not judge their identity.

## Decisions

The decisions are ordered by build dependency: the catalog format, then the loader, then the walker and its reading, then each consumer.

### Decision: OneTomlFilePerProgram

**Chosen:** `plugins/sentinel/hooks/programs/<name>.toml`, one file per program keyed by base name, plus `programs/_aliases.toml` mapping other base names to entries.
The schema is the tree in `draft-table.md`, with the changes recorded there from the pilot and the review: effect sets, `implicit-effects`, typed `hidden-inputs`, per-implementation `parser` overrides, `values` counts, `terminators`, `default-subcommand`, `config-key-effects`, and a `verification` table per implementation (`sources`, `verified-by`, `date`, `effect-under = 0`).
No `long-prefixes` field: an abbreviation is an unlisted option, and the walker does not interpret it.

**Rationale:** a hook loads only the files a command reaches; the ten pilot rows parse in 6.6 ms together, so one file for several hundred programs would cost up to about 230 ms in each hook process.
One file per program makes an invalid entry disable one program, and lets audit workers write in parallel without touching one file.
TOML stays reviewable in a diff, which a security artifact needs.

**Alternatives considered:**

- One file: whole-catalog parse cost on every call, and one parse error disables every program.
- SQLite: as fast, but a binary file in review, and a generated database lags its source between builds.
- A build step that splits one source file: it adds a step between the source and the plugin a harness installs, and the repository has no build step today.

### Decision: LoaderValidatesWhatACommandReaches

**Chosen:** a module `program_catalog.py` with one public lookup, `entry(name) -> Entry | InvalidEntry | None`, that reads the file from disk on each call, validates it against the schema, follows `_aliases.toml` and shared grammars with a cycle check, and returns an `InvalidEntry` value (name, defect) instead of raising.
`validate_all() -> list[InvalidEntry]` serves the session check and the repository's checks.
No cache outlives the process.

**Rationale:** reading from disk per process judges the installed copy as it is, which `AnInvalidEntryDisablesOnlyItsProgram` requires: an entry damaged or repaired in the copy is seen on the next call.
Errors as values keep `shell-lexing` `EveryCommandReachesAVerdict`: no exception decides a verdict.

**Alternatives considered:**

- Load and validate everything at import: correct, but pays the whole-catalog cost on every call.
- A validity cache file: needs its own freshness rule and a writer, and a hook judging a call may not write it.

### Decision: TheReadingContainsItsOwnFaults

**Chosen:** `bash_commands.read` catches every exception raised while it loads an entry or walks a segment, records the fault on that segment as the reason its recognition ended, and returns the reading; it raises only for faults outside the reading, such as a missing module.
`program_catalog` validates each entry's field types before the walker sees it, so a wrong type is an `InvalidEntry`, not an exception.
Data files are located beside the module that reads them, as `guarded_paths.py` locates `guarded-paths.toml`, never from the hook script's path or the working directory.

**Rationale:** the privilege refusal puts the walker inside `block-destructive-ops.py`, which reaches `Block` on an error; an uncaught walker fault on a common command would refuse it on every agent.
An ended recognition leaves each hook's rule for incomplete readings in force, which is conservative where it matters and silent elsewhere.
Locating data beside the module makes each installed copy read its own catalog, so two harnesses on different plugin versions each judge by the catalog that shipped with their hooks.

**Alternatives considered:**

- Let faults propagate to each hook's error handling: turns a walker bug into a `Block` on every Bash call it occurs on in the privilege hook.
- Locate data from the working directory or a user directory: a session in a checkout of Sentinel would read the checkout's catalog, not the installed one, against `HooksRunFromTheInstalledPlugin`.

### Decision: TheReadingGrowsFromTheExistingShapes

**Chosen:** the walker fills the shapes hooks already consume; it does not add a second reading beside them.

- `SegmentReading` gains `effects`, `complete`, and `stopped_at`.
  `read_only`, `destroyed`, `programs`, `builder`, `rebinds_command`, and `run_targets` become values computed from the effects and the admitted list, with the same meaning, so a consumer moves field by field and the verdict cases show each move.
  A field is removed when its last consumer reads effects.
- `Reading.stopping_syntax()` stays the one place that names why recognition stopped, and gains the reasons the walker adds: an unlisted option, an invalid entry, and a state change in an earlier segment.
- `nesting()` keeps its result, `invocations`, `unread`, and `past_limit`, built from the walker's nested readings.
  The stop rule's possible programs take the place of `possible_commands`: each is an invocation marked `possible`.
  `unread_commands`, the word-by-word scan of text that has no reading, stays as it is, because it reads no program's grammar.
- `NESTING_LIMIT` stays 4 and is the walker's nesting bound.

**Rationale:** three hooks and `harness_commands.py` read these shapes today, and their refusal reasons are built from `stopping_syntax()`.
A second reading beside the first would leave two answers to "what does this command run" in one module, which is the fault this change removes.
Keeping the field meanings lets `ConsumersMoveOneAtATime` hold: each consumer's move changes only where a value comes from.

**Alternatives considered:**

- A new `Reading` type and a new entry point beside the existing ones: every consumer moves at once or the module holds both, and the two can disagree while both exist.
- Replace `nesting()` with a walk each hook writes over effects: four hooks then repeat the same traversal.

### Decision: AGetoptWalkerWithNoGuessing

**Chosen:** `bash_commands.read(command, cwd)` returns a `Reading` built by a walker over the lexer's segments and the catalog:

- Assignments and redirection targets stay in the reading; redirections resolve in the outer shell's directory.
- The program is looked up by base name, then alias; the spelling is kept for the read exemption.
- Options follow the entry's parser rules: clusters letter by letter, a value letter taking the rest of the cluster or the next word, attached `--opt=value`, `--`, numeric options, single-dash long options, and dashless clusters with value letters consuming following words in order.
  Options stop at the first operand where `options-before-operands` holds for the implementation.
- An unlisted option, an unresolvable word, an `opaque` value, a missing or invalid entry, or the nesting bound (4) ends the reading.
- Each implementation the entry covers is read separately.
  An option the entry tags for other implementations only is a documented rejection, and that implementation contributes nothing; any other failure makes the reading incomplete.
  The reading is the union of the accepting implementations.
- A `command` operand is read again from the top with the context the wrapper sets; `shell-text` is lexed with `shell_words` in that context; `code` is kept as text with its language.
- A launcher that generates arguments yields a nested reading of its shown words, marked as built at run time, with unknown generated words and the child's directory.

**Rationale:** these are the forms agents write in ordinary work; refusing them would gate routine commands.
Abbreviations are not interpreted, because whether a program accepts them varies by program and by subcommand (git's global options do not; its subcommands do), and the stop rule already handles every case where an abbreviation could hide danger.

**Alternatives considered:**

- Interpret unique prefixes per program: more facts to audit per program, and a wrong fact is a silent miss.
- A dedicated refusal of abbreviations: adds friction only to commands with no risk (`git log --oneli`); rejected by the user on 2026-10-17 under "response matches risk".

### Decision: ReadingIsASetOfEffectsWithContext

**Chosen:** `Reading` holds, per segment, a list of `Effect(kind, target, context, program, spelling, certainty)`, where `kind` is one of the schema's effects, `target` is a resolved path, a path pattern, a word, or text, `context` carries the resolving directory (or unknown), the expanding shell (outer or nested), the environment changes in force (assignments, replaced environment, `PATH` changed), and `certainty` is `known` or `possible`.
A segment also records `complete` and where it stopped.

**Rationale:** each hook judges the effects its policy covers, so no effect is dropped for being less severe, and the context lets a write resolve in the child's directory while a redirection resolves in the outer shell's.

**Alternatives considered:**

- One most-severe effect per word: loses the target another hook needs (`sed -i -e p <file>`).

### Decision: ALoadIsAReadThatDoesNotReachOutput

**Chosen:** the schema has the effect `path-load` beside `path-read`.
`path-load` types a file the program reads for its own use and does not copy to its output, as a certificate bundle given to `curl --cacert`.
`path-read` stays the type for every other read, and is the type the audit gives when it cannot show that no option prints the file.
Every consumer that judges a read judges a load the same way, with one exception: `block-sensitive-paths.py` lets a command name a trust store that the user can change when the reading is complete and each word that names the trust store carries `path-load` and no other effect.
The user decided the exception on 2026-12-06: allow when the catalog shows that only the tool reads the file and the tool only reads it, so the contents do not pass into the agent's context.

**Rationale:** a hook cannot tell from `path-read` whether the file's contents reach the agent, and the exception rests on that fact alone.
A separate effect keeps the fact in the row, where the audit checks it against the program's documentation, and keeps the default for an unaudited read on the refusing side.

**Alternatives considered:**

- A list of excused programs and options in the hook: holds program grammar outside the catalog.
- A field on a `path-read` word that says its contents stay out of the output: a consumer that ignores the field reads the row the same, but a row written without the field would read as silent on the point, where a separate type makes the audit choose.

### Decision: OneStopRule

**Chosen:** when a segment's reading stops, these yield `possible` effects, each with every path the segment names as a possible target:

- the program whose reading stopped;

- every later word that names a cataloged program by base name;

- every name a command-string wrapper would split out of a later word, taken as the union of three readings of that word, so no one grammar's miss is final:

  - the wrapper's own documented grammar, where its entry names one: `env -S` (`split-string`) decodes quotes, `\_` as a separator, the other backslash escapes, and `${NAME}` as unknown, per the GNU and FreeBSD manuals;
  - the word lexed with `shell_words` as Bash text;
  - the word cut into maximal runs of characters a program name can hold, splitting at every quote, backslash, whitespace, and other separator.

  `env -S "'doas' id"` yields `doas` from the first two readings, and `env -S 'doas\_id'` yields `doas` from the first and third.
  A decode error in the first reading leaves the other two.

A program with a valid entry yields the effects anywhere in its grammar.
A program whose entry is invalid yields the effects it had before the catalog, from a table held in `bash_commands.py` apart from the catalog and seeded from today's sets (`_OPERAND_EXTRACTORS`, the sensitive-path write forms, the privilege tools, and the store commands).
Refusing and gating hooks judge `possible` effects as they judge `known` ones; read admission rejects any incomplete segment.

**Rationale:** one rule covers `env -S '<cmd>'`, an abbreviated option, an invalid wrapper entry, and nesting beyond the bound, for privilege, destroy, write, and store checks alike.
It fires only where a dangerous program appears after the stop, so it adds no friction elsewhere.

**Alternatives considered:**

- Per-hook fallbacks: three separate rules, and the review found one that missed `env --chd /x rm -rf <ancestor>`.
- Later words only: the final review found that it loses the stopped program, so an invalid `chmod` entry would drop today's ancestor gate on `chmod 000 <ancestor>`.
- Whitespace splitting alone: misses `'doas'` inside `env -S "'doas' id"`, which `env -S` unquotes before it runs the name.
- Bash lexing alone: reads `env -S 'doas\_id'` as one word `doas_id`, where `env -S` takes `\_` as a separator and runs `doas id` (final review, N1, confirmed with a harmless probe).
- A global gate on every incomplete reading: the user rejected it on 2026-10-16; most incomplete readings come from `$VAR` operands in ordinary work.

### Decision: ShellStateChangesEndAdmission

**Chosen:** a segment that changes the shell's state for later segments ends read and run recognition for every later segment of the same shell.
The class is defined by builtin, not by variable: a segment that is only an assignment, and `export`, `declare`, `typeset`, `local`, `readonly`, `unset`, `set`, `shopt`, `enable`, `hash`, `alias`, `source`, `.`, `eval`, `read`, `printf -v`, `mapfile`, `readarray`, and a function definition.
`cd`, `pushd`, and `popd` are not in the class; the lexer follows them as directory changes.
The class takes in what `rebinds_command` marks today (a function definition, `hash -p`, `alias`, `enable`, a write to `BASH_CMDS` or `BASH_ALIASES`, `eval`, and `trap`), so one mark serves both rules.
The here-document rule keeps its wider reach: a name-binding segment anywhere in the command, before or after the reader, makes every here-document program text, because a loop can run a later segment before the reader's next pass.
A state change that binds no name, such as `export NAME=value`, ends recognition only for the segments after it.
A here-document reader is one of those segments: after a state change its body is program text, as the user decided on 2026-12-06.
An exception for here-documents was the alternative; it keeps a command such as `export FOO=1` followed by `cat <<EOF` unprompted when the body names a guarded path, and leaves a reader that `PATH` has replaced free to run the body.
A command whose segments are not read or run recognized is judged by the gates as today: it is asked about when it names a guarded location and proceeds when it does not.
Reads under a launcher (`uv run`, `direnv exec`, `docker run`, and the rest) are never admitted, because only the wrappers `read-admission.toml` lists are transparent, so no launcher list is kept.

**Rationale:** the probe on 2026-10-17 found `source <file>; cat <guarded>`, `PATH=<dir>; cat <guarded>`, `export NAME=value; <reader> <guarded>`, `hash -p <path> cat; cat <guarded>`, and `enable -f <file> cat; cat <guarded>` each admitted as a read today, because each segment is judged alone.
A rule keyed on `PATH` or on named variables misses the forms it does not list (round-3 review, D2 and D3); a rule keyed on the builtin class does not need to know which name changed.
It only withholds admission, so a command that names nothing guarded proceeds as before, and `source .venv/bin/activate && pytest` is unaffected.

**Alternatives considered:**

- A rule keyed on `PATH` and a list of launchers: the round-3 review found five forms outside it.
- An allowlist of `PATH`-changing commands with every other one refused on every agent: refuses ordinary builds where no grant is at stake; kept as the fallback if the builtin class proves hard to hold complete.
- Resolving bare names through `PATH` in the hook: the hook cannot see the shell's `PATH`, its functions, or a program an earlier segment places.

### Decision: ReadAdmissionIsAPolicyFile

**Chosen:** `plugins/sentinel/hooks/read-admission.toml` lists each admitted utility with `refuse` (options), `neutralize` (options that turn off hidden inputs), `require-first` (the option that must come first), and the transparent wrappers with `env`'s condition.
A test checks each entry against its catalog entry: every effect beyond reading a file and a plain value belongs to a refused option, and every hidden input of kind `supplies-options`, `runs`, or `names-files` is neutralized or reachable only through a refused option.
The file lists the trusted directories: `/usr/bin` and `/bin`, and, for a platform that keeps its system programs elsewhere, that platform's own directories, as `/run/current-system/sw/bin` on NixOS.
The file also lists what the here-document rule of `UnrecognizedCommandsAreGated` names: the data readers, which take only content from standard input, and the record sinks, each as a program, a subcommand, and the option and value that make it a sink, as `git commit` with `-F -`.
The walker reads the sink's words, so `_git_record_sink` and the `gh` and `tee` forms beside it are entries, not code.
An entry for a program with subcommands, as `git` needs, names the admitted subcommands, and each takes the same `refuse`, `neutralize`, and `require-first` fields.
The `git` entry admits `diff`, `show`, `log`, `blame`, `grep`, and `status`, refuses `-c`, `--config-env`, and every option the catalog states as running a program or writing a file, and declares Git's configuration as a hidden input that does not bar admission, with the reason the requirement gives.
That declaration is a field of the entry, so the test that binds the list to the catalog passes for a declared input and fails for one nobody declared.

**Rationale:** admission is policy and stays reviewable apart from the catalog's facts; the test binds the two so neither admits on its own.
The trusted directories are the ones only root can change; a bare name keeps today's treatment, and the `PATH` hijack it allows is recorded as a limit for `path-directory-guarding`.

**Alternatives considered:**

- Admit every program the catalog shows as read-only: makes catalog accuracy the only barrier to an unprompted command; rejected by the user on 2026-10-16.

### Decision: ConsumersMoveOneAtATime

**Chosen:** each consumer moves onto the reading in its own task group, judged against the verdict cases recorded before the move:

- `block-hook-tampering.py`: read recognition from the reading and `read-admission.toml`; the ancestor gate from delete, write, and permission effects, `known` and `possible`, refusing on every agent where the ancestor holds an enforcement-floor location and asking otherwise.
- `block-sensitive-paths.py`: write targets from the reading's write, delete, and permission effects, combined with today's by-name forms, which stay; `READ_CMDS` and the broad read check stay unchanged.
- `block-leaks.py`: store commands from the reading; its word-by-word recognizer stays as the fallback for an incomplete reading or an invalid `op` or `kubectl` entry.
  That recognizer is `_unread_store_read` over `unread_commands`: every word that names a store program starts a possible command, and the subcommand words count wherever they fall after it.
  It reads no wrapper and needs no copy of the wrapper readers, so it does not depend on the walker or the catalog.
- `block-destructive-ops.py`: a privilege check over the reading, `known` and `possible`, apart from its pattern table; `block-dangerous-bash.sh` keeps its text match.
- `harness_commands.py`: the harness runs from `nesting()` as today; what `env` and `unset` remove comes from the reading's environment context, not from its own `env` option reader.
- `session-policy-checks.py`: `validate_all()` and the uncataloged report.

**Rationale:** the store refusal and the privilege refusal keep a path that does not depend on the catalog being right, so a bad entry cannot remove a refusal that exists today; one consumer at a time keeps each verdict change attributable.

**Alternatives considered:**

- Retire the leak hook's own recognizer: S1 of the review showed the raw-text fallback alone misses `kubectl get pods,secrets` and ANSI-C spellings.
- Give the leak hook its own copies of `invoked`, `program_text`, `watch_script`, and `launched_arguments` as the fallback: it keeps a second set of wrapper readers alive, with the misreads this change removes, where the word-by-word scan already covers a command the reading cannot split.
- A new privilege hook: needs a new entry in each harness's registration, and a Codex user must run the hook installer again to get it.

### Decision: TheAncestorGateRefusesOnTheFloor

**Chosen:** removing, renaming, or replacing a directory that holds an enforcement-floor location is refused on every agent, with a reason that tells the user to run the command in their own terminal; a directory holding only guarded locations is asked about, with a reason naming the declared locations it would remove.
Editing a single file on the floor stays an ask.

The floor refusal has a backstop that does not use the catalog: a segment invoking `rm`, `rmdir`, `mv`, `shred`, `trash`, `unlink`, or `find` with `-delete` or an execution action, by base name and through any wrapper the text shows, that names a path enclosing a floor location, is refused whatever the reading holds.
An operand that cannot be resolved and could enclose a floor location is refused.

**Rationale:** each harness runs its hooks from the copy installed beneath a floor location such as `~/.claude/plugins/`, so removing a directory above it turns the guardrails off for that harness, and removing the home directory's agent directories turns them off for every harness.
An ask is what alert fatigue lets through; a refusal leaves the user able to do it as a deliberate act outside the agent.
An edit beneath a guarded location is recoverable, which is why that class asks everywhere else, so its ancestor asks too, under "response matches risk".
The backstop keeps the module's strongest refusal independent of the catalog, as the store and privilege fallbacks are, so a valid but wrong `rm` entry cannot drop it.

The refusal closes the direct removal of an installed copy only.
A harness's own uninstall command is judged by `harness_commands.py`, not here.
A branch switch or `git reset --hard` in a copy installed from git, as Pi installs it, empties the copy, and the command text cannot show a commit's contents; this is a recorded limit.

**Alternatives considered:**

- Keep the ask everywhere: one approved prompt disables a harness's hooks.
- A filesystem flag such as `chflags uchg`: the agent runs as the user and can clear it; it would also stop the branch-switch case, so it stays open as a defense the user may opt into.
- A session-start check that the installed copy is present: the check runs from that copy, so it does not run once the copy is gone.

### Decision: UncatalogedProgramsAreWarnedAtUse

**Chosen:** a hook that reads a Bash command and finds an uncataloged program, or an invalid entry, on an allowed call emits a warning on agents that show one (Claude Code and Pi); `session-policy-checks.py` prints one line at session start with the count of names on `PATH` that have no entry and the path of a file listing them, written under `$XDG_STATE_HOME/sentinel/`.

**Rationale:** the warning reaches the user where the gap is used; the session line reaches Codex and Copilot, which show no warning on a tool call.

**Alternatives considered:**

- Warn about every uncataloged name at session start: on the maintainer's Mac `PATH` holds about 2,500 names, so a list would be noise.

## Architecture

```text
command text
    │
    ▼
shell_words.lex ──► segments of typed words + directories
    │
    ▼
bash_commands.read ──► walker ◄── program_catalog.entry(name)
    │                     │            │
    │                     │            └── programs/*.toml, _aliases.toml (beside the module)
    ▼                     ▼
Reading: per segment, effects (kind, target, context, program, spelling, certainty),
         complete / stopped-at, nested readings
    │
    ├──► block-hook-tampering.py   read admission (read-admission.toml), ancestor gate (floor: refuse)
    ├──► block-sensitive-paths.py  write targets ∪ by-name forms; broad read check unchanged
    ├──► block-leaks.py            store commands; word-by-word fallback recognizer
    ├──► block-destructive-ops.py  privilege refusal (known and possible)
    └──► session-policy-checks.py  validate_all(), uncataloged count and list file
```

## Risks

- **Rows that are valid but wrong.**
  Every hook agrees on a wrong reading.
  Mitigation: the verification record per implementation, the read-admission test, the store and privilege fallbacks that do not use the catalog, the by-name write forms, and `NoRecognitionIsLostInTheMove` over the recorded verdict cases.
- **Audit cost and staleness.**
  Several hundred rows at about 80k haiku tokens each, and rows drift as tools release.
  Mitigation: the first batch covers the programs the hooks recognize today and the tools agents run most; a new option ends the reading, so drift produces gates, not passes; a cross-validation test compares option spellings with each installed binary's `--help`.
- **More asks from the stop rule.**
  An incomplete reading that names a destroyer gates on ancestors.
  Mitigation: the rule fires only when a cataloged program with that effect follows the stop; the floor refusal and named-location reasons keep the asks that matter distinct.
- **`PATH` hijack of bare names across tool calls.**
  On the maintainer's Mac twelve user-owned directories precede `/usr/bin` on `PATH`, and Claude Code's sandbox lets the agent write at least `~/.cargo/bin`.
  A program placed there in one tool call answers to an admitted name in a later one, and nothing in this change sees that: neither command changes the shell's state.
  `ShellStateChangesEndAdmission` closes only the same-command forms.
  Mitigation: `path-directory-guarding` gates a hand-placed binary when the command names the directory; a program that writes there from its own code remains outside every command-text hook, and only the sandbox's write list can close it.
- **An import failure in a Bash-reading hook.**
  If `bash_commands.py` or `program_catalog.py` cannot be imported, `block-destructive-ops.py` fails at startup, which at least one agent encodes as a refusal of every Bash call; today that hook imports neither.
  Mitigation: a test that imports each hook module from a copy of the plugin directory outside any checkout, beside the existing self-containment tests, so a missing module or data file fails the suite before a release.
- **A wrong or stale entry stays until a release.**
  A user runs the catalog their installed copy shipped with, and cannot correct an entry short of editing that copy.
  Mitigation: a stale entry produces asks, not passes; the cross-validation test runs before each release; the session report names the uncataloged programs a user can report.
- **Per-process load cost.**
  Unmeasured for the full walker.
  Mitigation: a benchmark task measures the full hook path on the verdict cases before the consumers move, against today's timing.

## Spec Changes

- **Change:** `secret-access-blocking` `RefuseUserOnlyCredentialStores`: a subcommand's options before the subcommand, whatever options they are, do not hide the read, and the scenario `StoreReadWithAnOptionBeforeItsSubcommand` is added.
  **Source:** `standalone-plugin-distribution`, which syncs first, and its verification of 2026-11-25.
  **Rationale:** a MODIFIED block holds the complete requirement, so this delta carries the text the earlier sync adds.
  **Approved by user:** 2026-11-25

- **Change:** `hook-tampering-blocking` `UnrecognizedCommandsAreGated`: the requirement carries the multi-line rule, the here-document rules, and the scenarios `AMultiLineReadIsRecognized`, `AMultiLineCommandReachesItsOneLineVerdict`, `AHereDocumentReadAsDataIsNotJudged`, `AHereDocumentReadByAnyOtherProgramIsProgramText`, and `ANamedReaderThatMayRunItsInputFallsBack`; `TextPipedIntoAShellNamingAGuardedPath` and `ReasonNamesTheSyntaxThatStoppedRecognition` take the baseline's wording.
  **Source:** rebase onto `multi-line-command-lexing`, synced 2026-12-05.
  **Rationale:** the delta was written before that sync, and syncing it unchanged would delete the here-document rules.
  **Approved by user:** 2026-12-06

- **Change:** `hook-tampering-blocking` `UnrecognizedCommandsAreGated`: the note on `export PATH=` in an earlier segment says the reader after it is not recognized, where the baseline says that command proceeds.
  **Source:** the two changes' edits conflict here; the shell-state rule of this change, decided with the user on 2026-10-17, gates a read after a state change.
  **Rationale:** the baseline sentence describes the behavior this change's rule ends, so the merged requirement cannot hold both.
  This is a requirement change, and it gives up one behavior: a here-document read by a data reader after `export NAME=value` in the same command is judged as program text, where today it is data.
  The decision is recorded in `ShellStateChangesEndAdmission`.
  **Approved by user:** 2026-12-06

- **Change:** `shell-lexing` `EveryWordHasAKind`: the kinds include here-document, with its definition, and the command is the first word of a segment that runs a program.
  **Source:** rebase onto `multi-line-command-lexing`, synced 2026-12-05.
  **Rationale:** as above.
  **Approved by user:** 2026-12-06

- **Change:** `hook-tampering-blocking` `ADestructiveOperationOnAnAncestorReachesTheUser`: the requirement carries the sentence on a directory that holds only a location the guard finds at runtime.
  **Source:** rebase onto `standalone-plugin-distribution`, synced 2026-11-27.
  **Rationale:** the delta dropped a sentence that sync added.
  **Approved by user:** 2026-12-06

- **Change:** `hook-tampering-blocking` `ADestructiveOperationOnAnAncestorReachesTheUser`: the reason for the floor refusal, its limit, and the example in `AnAncestorOfTheFloorIsRemoved` describe an installed copy of the plugin beneath a floor location such as `~/.claude/plugins/`.
  **Source:** `plugin-distribution` `HooksRunFromTheInstalledPlugin` and `guarded-surface` `InstalledEnforcementIsInTheFloor`.
  **Rationale:** the refusal is unchanged; its stated reason named a deployment the baseline does not describe.
  The reworded reason is narrower in one respect: removing one harness's directory turns off that harness's guardrails, not every harness's.
  **Approved by user:** 2026-12-06

- **Change:** `hook-tampering-blocking` `ReadClassifierAdmitsOnlySelfDescribingUtilities`: `git` is admitted for `diff`, `show`, `log`, `blame`, `grep`, and `status`; a program Git's configuration names does not bar admission; a command line that chooses a program or writes a file is not a read; scenarios `AGitReadOfAGuardedFile`, `AGitReadThatChoosesAProgram`, `AGitReadThatWritesAFile`, and `AGitSubcommandThatChangesTheWorkTree` are added.
  **Source:** the user's decision of 2026-12-06 that `git` reads are handled in this change as any other program.
  **Rationale:** `git diff -- <guarded file>` is asked about today, while `git diff` with no path shows the same content and runs the same configured programs without a prompt.
  The list of subcommands and the rule on configured programs are the implementer's reading of that decision.
  **Approved by user:** 2026-12-06

- **Change:** `hook-tampering-blocking` `ReadClassifierAdmitsOnlySelfDescribingUtilities`, `dangerous-bash-blocking` `BlockPrivilegeEscalation`, and `program-catalog` `WrappersAreReadThrough`: a trusted directory is stated as a rule with `/usr/bin` and `/bin` as examples, a package store is described by what makes it untrusted, and path examples use standard Linux paths.
  **Source:** the user's decision of 2026-12-06 on platform wording.
  **Rationale:** the rule reads the same on any system, and a platform that differs is covered by it.
  **Approved by user:** 2026-12-06

- **Change:** `program-catalog` `TheCatalogIsCheckedAgainstItsUsers`, its scenarios, and `AProgramRecognizedBeforeTheMove`: the catalog is validated by the repository's checks.
  **Source:** the user's decision of 2026-12-06.
  **Rationale:** the requirement named a check mechanism the repository does not have.
  **Approved by user:** 2026-12-06
