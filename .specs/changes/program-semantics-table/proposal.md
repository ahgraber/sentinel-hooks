# Proposal: program-semantics-table

Status: draft.
The schema is settled, with the additions a ten-program pilot audit found on 2026-10-16; the full audit has not started.
The delta specs, design, and tasks were brought up to the code and the baseline specs at `2b9e823` on 2026-12-06.

## Intent

The hooks read a Bash command through the shared lexer, then ask what the program in command position does with its arguments: which words it reads, writes, or deletes, and which words it runs as a command, a script, or inline code.
That knowledge is spread across `bash_commands.py`, `block-sensitive-paths.py`, `block-leaks.py`, `block-hook-tampering.py`, `harness_commands.py`, and `shell_words.py` as separate sets, dicts, and functions, and the copies disagree.

Probes on 2026-10-16, run again on 2026-12-06 at `2b9e823`, found forms the hooks judge wrongly:

- `env sudo rm -rf <dir>`: `invoked` finds `rm`, but `destroyed_operands` finds nothing, because it strips one privilege wrapper and one execution wrapper instead of repeating as `invoked` does.
- `sudo --user root <cmd>`, `sudo -nu root <cmd>`, `doas -a <style> <cmd>`, and `env --chd <dir> <cmd>`: `invoked` returns the option's value as the program.
  Each wrapper table lists only some of the options that take a value, and no walker reads a value letter inside a cluster.
- `caffeinate -ims rm -rf <dir>`: no hook knows that `caffeinate` runs a command, so the destroy is not seen.
- `rm -- -precious`: no destroyed operand, because every word that starts with `-` is read as an option, including words after `--`.
- `python3 -e <text>` is read as inline code, though `python3` has no `-e`; one option set serves every interpreter that is not a shell.
- `node -p <code>` and `deno eval <code>` yield no program text.
- `watch -x <cmd>` is joined as `sh -c` text, though `-x` runs its arguments as argv.
- `cp -t <dest> <src>`: the sensitive-path hook names `<src>` as the destination, because it sets aside every word that starts with `-` and takes the last word.

Each gap has the same cause: the hooks hold a partial, hand-written grammar for each program they know, and none for the rest.

The code shows the same cause in the repairs made so far.
`possible_commands` answers the misread option values by treating every later word as a possible program, for the hooks that refuse on a match.
`_env_split` reads `env -S`, `_shell_code` reads a shell's `-c`, `_git_record_sink` reads `git commit -F -`, and `harness_commands.py` reads `env -u` and `env -i` again with its own option set.
Each repair is one more grammar for one program in one place, and the readings that a match makes looser, the read classifier and the destroy reading, get none of them.

## User Stories

### Story: a-wrapper-read-once-holds-everywhere

As the operator of four agents, I want a command judged the same way through `sudo`, `env`, `caffeinate`, and every other wrapper, whichever hook reads it, so that a destroy or a secret read refused in plain spelling is refused under a wrapper as well.

North star: "a denial from any layer is final"; a denial that `env` in front of `sudo` undoes is not final.
It also serves "response matches risk": privilege escalation is refused whatever wrapper carries it.

### Story: every-argument-has-a-stated-effect

As the maintainer of these guardrails, I want each program's arguments typed as read, write, delete, run, or plain once, as data, so that every hook reads the same effects and a fix reaches all of them.

North star: "the policy is written once"; today the reading beneath the policy is written four times.

### Story: unknown-reads-as-dangerous

As the maintainer, I want a program or argument the catalog cannot read never judged safer than the hooks judge it today, and reported where it is used, so that a missing or stale row is a visible gap and not a silent allowance.

North star: "degradation keeps the user in control"; a row the catalog lacks or cannot read never grants the agent more than a complete row would.

## Scope

**In scope:**

- A program catalog, one file per program under `plugins/sentinel/hooks/programs/`, that types each program's options, operands, and subcommands by effect.
  The schema is in `draft-table.md`.
  The catalog holds no policy: it never says what is refused, asked about, or allowed.
- Coverage: privilege tools, passthrough wrappers, launchers, interpreters and shells, Bash and zsh builtins that run or read, the POSIX utilities, GNU coreutils, findutils, diffutils, and util-linux, the macOS and BSD counterparts, and common tools such as `rg`, `fd`, `jq`, `git`, `curl`, and `kubectl`.
  Privilege tools include `sudo`, `doas`, `su`, `runuser`, `pkexec`, `run0`, `setpriv`, `chroot`, `systemd-run`, and macOS `osascript ... with administrator privileges`.
- An audit that writes the rows from primary sources: man pages and `--help` output for each implementation, and the distribution manual archives for Debian, Ubuntu, Fedora, RHEL, Arch, and BusyBox.
  Fig completion specs (MIT) and Tracekit's wrapper and launcher tables (MIT) seed rows; GTFOBins is a checklist of programs that run commands or touch files, not a copy source.
- One argument walker over the catalog, which replaces every place a hook module reads a program's own arguments.
  In `bash_commands.py` these are the wrapper and privilege readers (`invocation`, `invoked`, `_strip_privilege`, `possible_commands`, and the `env` option helpers), the program-text readers (`own_program_text`, `_shell_code`, `_inline_code`, `_su_code`, `_privileged_shell`, `reads_stdin_program`), the launcher readers (`launched_arguments`, `watch_script`, `_after_options`), the option helpers (`_operands`, `_option_value`), the per-program extractors behind `destroyed_operands`, the name-binding reader `rebinds_command`, and the here-document sink readers (`_git_record_sink` and the `gh` and `tee` forms beside it).
  Outside it these are `_subcommand_words` and the `op` and `kubectl` option sets in `block-leaks.py`, `_env_removals` in `harness_commands.py`, and `_programs` and `_write_words` in `block-sensitive-paths.py`.
  `Nesting` stays as the view the refusing hooks read, and the walker's nested readings and stop rule supply what `_NestingWalk` and `possible_commands` compute today.
  `shell_words.command_position` stays in the lexer, which needs it to follow `cd`; it reads `command` and `builtin` only, and a test holds it to the catalog's entries for both.
- Every reader of the lexer's `option` kind moves to the walker in this change: `bash_commands.py`, `block-hook-tampering.py`, `block-sensitive-paths.py`, and `block-leaks.py`.
  The lexer keeps the kind as a hint; no consumer decides an operand from it.
- The read classifier and the destroy reading move onto catalog effects.
  `WRITE_OPTIONS`, `REQUIRED_FIRST_OPTION`, `RESPONSE_FILE_UTILITIES`, the `jq` module check, `_OPERAND_EXTRACTORS`, and `_write_words` are replaced by catalog lookups; `READ_ONLY_UTILITIES` becomes the admitted list described below, and `DATA_READERS` and the record sinks become entries of that list.
  `block-sensitive-paths.py` `READ_CMDS` stays a policy list: it decides which segments the broad check of `BlockBashReadFromZeroAccessPath` covers, and replacing it with every program whose row reads a file would widen that check to nearly every program.
  The set of utilities admitted as reads stays an explicit list, a policy decision under `ReadClassifierAdmitsOnlySelfDescribingUtilities`.
  Each entry names a program, the options it refuses, and the options that neutralize its hidden inputs, as `--no-config` neutralizes `rg`'s.
  A command is read-only when its program is listed, its invocation finds only `path-read`, `path-load`, and `value` effects, and it carries no refused option.
  A test fails when a listed program's row holds an effect beyond those that no refused option covers, or a hidden input that no neutralizing option covers: a complete row keeps `rg --pre` and `find -exec`, and the list refuses them.
  A catalog error alone therefore never admits a program; the destroy reading and the leak check consume catalog effects directly, where a new row only adds coverage.
- Read admission for `git`: the subcommands that only read, such as `diff`, `show`, `log`, `grep`, and `blame`, are admitted as reads, so `git diff -- <guarded file>` proceeds without a prompt.
  Today the tamper hook asks on it, because `git` is not an admitted reader, while `git diff -- <dir>/`, a bare `git diff`, and `git show HEAD:<path>` show the same content without a prompt.
  The admitted subcommands are `diff`, `show`, `log`, `blame`, `grep`, and `status`.
  A command line that chooses a program or writes a file is not a read: `-c`, `--config-env`, an assignment such as `GIT_EXTERNAL_DIFF=<program>`, `--output`, and `git grep --open-files-in-pager`.
  A program that Git's configuration names, such as an external diff program or a pager, does not bar admission: it runs the same for `git diff` with no path, which is not gated.
- A program spelled with a path reaches the row of its base name, so `/usr/bin/sudo` and `/usr/local/bin/sudo` meet every rule `sudo` meets.
  The read exemption is narrower: it applies to a bare name, or to a path in a trusted system directory: one that only root can change and that holds the system's own programs, such as `/usr/bin` and `/bin`.
  The admitted list names each trusted directory, so a platform that keeps its system programs elsewhere, as NixOS does, is covered by naming that directory.
  A directory the user owns, such as `~/.local/bin` or `~/.cargo/bin`, is not trusted, because the agent runs as the user.
  A bare name is admitted as today and is not resolved: on this Mac `~/.cargo/bin`, which Claude Code's sandbox lets the agent write, precedes `/usr/bin` on `PATH`, so bare `column` can run a program the agent placed.
  That is a limit of every command-text hook; the sandbox's write list is where it can be closed.
  A directory that any package build can add a program to under any name, such as a content-addressed package store, is not trusted, though only root can change it.
  The trusted-directory rule applies to each transparent wrapper as well as to the reader.
  `/project/bin/cat` is not admitted as a read.
- A program the catalog does not list is reported: a warning at each use on agents that can show one, and a count with a report file at session start.
- `block-leaks.py` reads the `op` and `kubectl` subcommands through the catalog and keeps only the store policy.
- `dangerous-bash-blocking` `BlockPrivilegeEscalation` is enforced over the reading: a Python hook that reads every Bash command refuses any command that invokes a program with a privilege effect, at any nesting depth and under any spelling of its path.
  `block-dangerous-bash.sh` keeps its text match as a backstop.
  A lookup such as `command -v sudo` does not invoke `sudo`.
- A verdict table under `tests/shared/`, checked in before code moves, with each probe form above as a failing row.
- An experiment that reads each corpus input with `shfmt --to-json` from mvdan/sh beside the lexer and Bash, and, if it finds disagreements the present tests miss, a test that holds the lexer to it where `shfmt` is installed.
  No hook runs `shfmt`, and no user needs it.
- A repository check that validates the catalog, and cross-validation tests that compare rows against the installed binaries' `--help` output.

**Out of scope:**

- Policy: which subcommands read a secret, which operations ask, which paths are guarded.
  Policy stays in `block-leaks.py`, `guarded-paths.toml`, and `block-destructive-ops-patterns.toml`.
- A command name held in a variable, a `$(…)` substitution, a backtick, an alias, or a shell function.
  The lexer marks these unresolvable, and the walker stops on them.
- The meaning of text inside interpreter code in another language (`python -c`, SQL, `awk` programs beyond `system()` and pipes).
  The catalog marks such text as inline code in its language; rules over it stay with `single-command-rule-engine`.
- A port of the walker to another language.

## Approach

- The schema follows Fig completion specs: a program has options, operands, and subcommands; an option or operand that takes a value has an argument object.
  Fig's parser rules carry over (`options-before-operands`, `long-single-dash`, `requires-separator`, `load-spec`).
  The catalog adds effect types per argument and the parser rules Fig lacks: values that only attach, options that end option parsing, `--`, numeric options, and dashless leading clusters as in `tar xzf`.
  An abbreviated long option is not interpreted; it ends the reading.
- The lexer stays as it is.
  It already hands over words after quote removal and expansion, with redirection targets and leading assignments marked.
  An unresolvable word can stand for any number of words, any of which may be an option, so the walker ends recognition at one, as `UnrecognizedCommandsAreGated` requires today; an unmatched glob stays one literal word, as `AWordTheShellRewritesIsResolvedOrRefused` states.
- A reading is a set of effects, each with its target and its context: the directory it resolves in, the environment it runs with, and the nested command it belongs to.
  No effect is dropped because another is more severe: `sed -i -e p <file>` runs `sed` code and writes `<file>`, and each hook judges the effects its policy covers.
- GNU and BSD spellings live in one row, each option tagged with the implementations that accept it.
  The platform does not decide the implementation: a Mac with GNU tools ahead of the system's on `PATH` runs GNU `rm`, and Claude Code's shell runs a built-in `bfs` for `find`.
  Where implementations disagree, the walker reads the command under each and keeps the union of the effects.
- Launchers that build arguments at run time (`xargs`, `find -exec`, `parallel`) keep the status `_builder` gives them today: the words they run are not on the command line, so the reading records unknown arguments and the directory each child runs in.
- Assignments, leading or given to `env`, stay in the reading; `env --env0-from <file>` replaces the environment, an effect of its own.
- An option the row does not list, a program with no row, and an invalid row each end recognition for that program.
  Each hook then does what it does today with an unrecognized command: the tamper hook gates it when it names guarded locations, and the leak check keeps its text fallback for store commands, so `op read` stays refused if the `op` row is invalid.
- Nested readings through `command`, `shell-text`, and reused specs are bounded in depth, and the bound ends recognition, so no error decides a verdict (`EveryCommandReachesAVerdict`).
- Verdict table first, then the walker, then each consumer, each step judged against the table.

## Consequences

- Two hooks change role.
  `block-destructive-ops.py`, today a pattern table, also refuses privilege escalation over the reading, so it imports the walker and the catalog.
  It reaches `Block` on an error judging a call, under `ErrorHandlingByDamagePotential`, so a walker error would refuse that command on every agent; `ReadingACommandNeverFails` turns every such fault into an ended recognition instead.
  An import failure of the walker or the catalog makes the hook fail at startup, which at least one agent encodes as a refusal of every Bash call.
  `single-command-rule-engine` reworks the same hook, and the change that lands second merges into the other's form of it.
  `session-policy-checks.py`, today a check of the shell pin, the policy files, and the harness settings, also validates the catalog and writes the uncataloged list under `$XDG_STATE_HOME/sentinel/`, its first write; session start judges no tool call, so `NoSideEffects` does not bind it.
- `bash_commands.py`, `block-hook-tampering.py`, `block-sensitive-paths.py`, `block-leaks.py`, and `harness_commands.py` are refactored within their roles.
  `block-dangerous-bash.sh`, the registrations, the Copilot adapter, and Pi's dispatcher do not change; `shell_words.py` changes only if the name-binding and state-change marks move into the lexer's segment.
- No manifest changes.
  The new policy and data files, `programs/` and `read-admission.toml`, sit under `plugins/sentinel/hooks/`.
  `guarded-surface` `InstalledEnforcementIsInTheFloor` puts every installed copy of the plugin, and the copy a harness loads in place, on the enforcement floor, so an agent's edit to the catalog a harness runs asks.
  A checkout that no harness runs is not on the floor: an edit there is ordinary development, and it reaches a user only through review and a release.
- The catalog ships inside the plugin, as `plugin-distribution` `ThePluginIsSelfContained` requires, and each hook reads the catalog of the installed copy it runs from.
  Data files are located relative to the module that reads them, as `guarded-paths.toml` and `tool-vocabulary.toml` are.
  A corrected or added entry reaches a user with the next plugin release, not when it is committed.
  Until then, a tool option newer than the installed catalog ends the reading, so the user sees asks, not passes, and cannot repair the entry themselves short of editing the installed copy, which asks.
  This makes the first audit's coverage, and the release cadence after a tool update, part of how much friction the change adds.
- Moving every reader of the `option` kind changes some verdicts in `guarded-path-cases.json` and `sensitive-path-cases.json`.
  Each changed verdict is reviewed as a behavior change, and the Pi suite runs the same tables.
- The catalog is one TOML file per program under `plugins/sentinel/hooks/programs/`, with an alias index, loaded by a `program_catalog.py` module that `bash_commands` and `session-policy-checks.py` share.
  A hook loads only the rows a command names.
  The ten pilot rows parse in 6.6 ms together; one file for 350 programs at that density would cost up to about 230 ms in every hook process that reads a Bash command.
  SQLite would be as fast but would put a binary file under review, and a build step that generated it would add a step between the source and the plugin a harness installs.
- A hook validates each entry it reaches as the entry is on disk, because an installed copy can be damaged, half updated, or edited after an approved prompt, and the repository's checks see only what a release ships.
  An invalid row disables only its program, which each hook then treats as unrecognized, as it does today.
  A row reached through `aliases` or a reused spec is invalid with it.
  A hook validates only the rows a command reaches, the alias index included, so a broken file a command does not reach changes nothing for that command.
  An invalid alias index disables every program that needs an alias lookup, not the rows found by base name.
  `session-policy-checks.py` reports every invalid row at session start, as it reports manifest defects, for Claude Code, Codex, Copilot, and Pi.
  A refusal or ask on a disabled program names the invalid row, so every agent shows it at the point of use; Claude Code and Pi also show a warning on each call that names it.- A program with no row is judged as the hooks judge an unrecognized command today, so no verdict tightens for lack of a row.
  The warning for an uncataloged program shows on Claude Code and Pi; Codex and Copilot cannot show a warning on a tool call, so they see only the session-start count.
  The first audit batch covers the tools agents run most, including `uv`, `ruff`, and `pre-commit`, so the warnings start few.
- Comparing rows with `--help` output checks option spellings only.
  Effects are checked by the verification pass, by verdict-table rows, and by harmless differential tests that run a program and observe which files it opens.
- Rows go stale as tools add options.
  A new option is unknown, so it is gated or asked about until the row is updated; the cross-validation tests report the drift.
- Fig rows may be copied with attribution.
  GTFOBins is GPL-3.0 and is read, not copied.
  `destructive_command_guard` excludes Anthropic and OpenAI from its license and is not used.

## Dependencies

- `credential-store-handoff` is archived; its tests in `tests/shared/test_invoked_program.py` become verdict-table rows.
- `recursive-credential-read-refusal` applies after this change: its recursive readers become catalog rows instead of a fourth table.
- `single-command-rule-engine` is independent in order but shares `dangerous-bash-blocking`.
  This change owns `BlockPrivilegeEscalation`; that change's proposal records the hand-off, and its remaining command rules may render from the walker.
- `multi-line-command-lexing` is archived.
  It changed `hook-tampering-blocking` `UnrecognizedCommandsAreGated` and `shell-lexing` `EveryWordHasAKind`, which this change also modifies, so both delta requirements were copied again from the synced baseline (`design.md`, Spec Changes).
  Its here-document readers and record sinks are program grammar this change moves into the admitted list.
- `standalone-plugin-distribution` is archived; `hook-tampering-blocking` `ADestructiveOperationOnAnAncestorReachesTheUser` carries its sentence on locations the guard finds at runtime.
- `trust-store-reads` is proposed (commit `b9ca94d` on `main`) and is expected to land first.
  This change extends one requirement it adds, `sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration`, and `ORDER.md` records that.
  It edits `_bash_refusal` in `block-sensitive-paths.py` and the egress path rule in `block-leaks.py`, which this change builds on.
  Its verdicts for a command that names a trust store join this change's verdict cases.
  As that requirement stands, a trust store the user can change is excused for no tool.
  This change adds the one exception: a tool that only loads the trust store (Resolved Questions, 2026-12-06).
  The delta for that requirement is written after `trust-store-reads` is synced, from the baseline text.
- `ORDER.md` lists this change before `recursive-credential-read-refusal` and `script-content-judging`.

## Open Questions

None.

## Resolved Questions

- 2026-12-06 The change is brought up to `main` at `2b9e823` before any code moves: the scope names every program-grammar holder in the hook modules, not only those present on 2026-10-16.
  Decided with the user.

- 2026-12-06 Read admission for `git` is in scope of this change, and `git` is handled as any other program in the catalog: its reading subcommands are admitted, with no separate review step.
  This replaces the deferral of 2026-10-07.
  Decided with the user.

- 2026-12-06 Shell-state changes and here-documents: the rule of 2026-10-17 covers a here-document reader, so after `export`, `source`, or another state change in the same command, a here-document body is judged as program text, not as data.
  This gives up the unprompted run of `export NAME=value` followed by `cat <<EOF` where the body names a guarded or block path.
  Decided with the user.

- 2026-12-06 Trust stores: a command may name a trust store that the user can change when the catalog shows that only the tool reads it and the tool only reads it, so the contents do not reach the agent.
  The catalog gains the effect `path-load` for a file a program reads for its own use and does not copy to its output.
  `curl --cacert <bundle>` and `uv pip install --cert <bundle>` proceed; `openssl x509 -in <bundle>` and `cat <bundle>` are judged as before, because each prints the file.
  The condition extends `sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration`, which `trust-store-reads` adds and which excuses no tool on a trust store the user can change.
  This replaces an answer given earlier the same day, which left the rule out.
  Decided with the user.

- 2026-12-06 Existing tools: the lexer and the catalog stay Sentinel's own.
  mvdan/sh becomes a test oracle for the lexer in this change, if an experiment shows that it finds disagreements with Bash that the present tests miss.
  The catalog is written as planned, and its rows and method draw on other projects where they help: Tracekit's arity tables generated from upstream source, `bash-classify`, and `nah`.
  Decided with the user.

- 2026-12-06 Platform wording: a rule is stated for any Linux or macOS system, with standard paths as its examples, and a platform that differs, as NixOS does, is covered by the rule and not named in it.
  Decided with the user.

- 2026-12-06 The catalog is validated by the repository's checks, the test suites and the pre-commit hooks, and the change describes Sentinel as the plugin each harness installs.
  Decided with the user.

- 2026-10-17 Corrected parses: a verdict that a misparse made stricter than its baseline requirement states is a bug, and the corrected verdict is a spec correction, not a loosening.
  `bash -e <existing exec-through script>` proceeds, as `UnrecognizedCommandsAreGated` already requires for a recognized run of an exec-through program; today's gate comes from reading `-e` as inline code.
  Each spec correction is listed with the requirement it restores, so the regression check does not flag it and a return of the bug fails.
  A verdict change that no baseline requirement supports stays a policy loosening and needs the user's approval.
  Decided with the user.

- 2026-10-16 Scope: the catalog covers privilege tools, passthrough wrappers, launchers, interpreters, readers, and destroyers, audited for exhaustive coverage with a preference for false positives.
  Decided with the user.

- 2026-10-16 Row shape: a Fig-style tree of options, operands, subcommands, and modes, each argument typed by effect, because prior art shows the shape works.
  Decided with the user.

- 2026-10-16 Audit sources: man pages and `--help` per implementation, with Debian, Ubuntu, Fedora, RHEL, Arch, and BusyBox manuals; haiku workers with one sonnet verification pass, after a ten-program pilot.
  Decided with the user.

- 2026-10-16 Read admission: an explicit admitted list, checked against catalog effects by a test; the destroy reading and the leak check consume catalog effects directly.
  Decided with the user.

- 2026-10-16 Invalid rows: an invalid row disables only its program, reported loudly at session start and at each use.
  Decided with the user.

- 2026-10-16 Location: one TOML file per program under `hooks/programs/`, not one file and not SQLite.
  Decided with the user.

- 2026-10-16 Interpreters: an interpreter with no script operand reads its program from standard input.
  Decided with the user.

- 2026-10-16 Transparent wrappers: `time`, `timeout`, `stdbuf`, `setsid`, `nice`, and `caffeinate` keep a read a read; `nohup` does not; `env` does only when its assignments name none of the inner program's hidden inputs.
  Decided with the user.

- 2026-10-16 `watch -x`, `node -p`, and `deno eval` are read in this change.
  Decided with the user.

- 2026-10-16 Read admission, restated after review: each admitted program lists the options it refuses and the options that neutralize its hidden inputs, and the test checks that these cover every effect in its row beyond `path-read` and `value`.
  Decided with the user.

- 2026-10-16 Unreadable programs: a program with no row, an invalid row, or an unknown option is treated by each hook as it treats an unrecognized command today; no global gate on unknown programs is added.
  A program the catalog does not list is reported at each use where the agent can show a warning, and counted at session start.
  Decided with the user.

- 2026-10-16 Path-qualified programs: every rule that detects a danger matches by base name, so `/usr/bin/sudo` and a nix store `sudo` are `sudo`; the read exemption applies only to a bare name or a trusted system directory.
  Decided with the user.
  After review, a path directly in the nix store is not a trusted directory, and the rule covers transparent wrappers too.

- 2026-10-17 Trusted directories are the ones only root can change; user-owned directories such as `~/.nix-profile/bin` and `~/.cargo/bin` are not trusted.
  Bare names are not resolved through `PATH`; the `PATH` hijack is recorded as a limit for the sandbox layer.
  Decided with the user.

- 2026-10-17 Incomplete readings: one rule for every hook that refuses or gates: after the reading stops, every later word naming a cataloged program may run, with every path a possible target.
  Hooks do not rewrite commands, and `env` is not refused as a whole.
  Decided with the user.

- 2026-10-17 Abbreviated long options get no refusal of their own: an abbreviation ends the reading, the stop rule refuses or gates the dangerous cases, and a separate refusal would add friction only to commands with no risk, against "response matches risk".
  The user delegated this decision.

- 2026-10-17 Shell-state changes: a segment that is only an assignment, or a builtin that changes variables, options, builtins, the command hash, aliases, or functions, or that sources or evaluates text, ends read and run recognition for every later segment in the same shell.
  The rule is keyed on the builtin class, not on `PATH`, after the round-3 review found five same-command forms admitted as reads today.
  An allowlist with refusals stays the fallback.
  Decided with the user.

- 2026-10-17 Floor ancestors: removing, renaming, or replacing a directory that holds an enforcement-floor location is refused on every agent, with a base-name backstop that does not read the catalog and a refusal for an unresolved operand; directories holding only guarded locations are asked about.
  A branch switch or reset that empties the hook sources is a recorded limit.
  Decided with the user.

- 2026-10-16 Privilege refusal: this change enforces `BlockPrivilegeEscalation` over the reading, so wrapped and path-qualified privilege tools are refused; `single-command-rule-engine` is told and does not add its own privilege rule.
  Decided with the user.

- 2026-10-16 Sensitive-path words: `BlockBashReadFromZeroAccessPath` keeps judging every word of a reader's segment; the catalog does not narrow it.
  `sensitive-path-word-narrowing` is stubbed to narrow it once evidence shows false negatives stay minimal.
  Decided with the user.

- 2026-10-16 `uv run` is a launcher, and `uvx <name>` reads as the nested command `<name>`, as `draft-table.md` "Decisions" records.
  Decided with the user.
