# Proposal: assigned-variable-reading

Status: draft.

## Intent

The path hooks do not read a variable as its value, so the verdict for a command depends on how the command spells a path.
Probes on 2026-12-07 at `33691e8`, with each command given to the four path hooks as text:

| Command                                    | Verdict                            | Verdict with the value written out |
| ------------------------------------------ | ---------------------------------- | ---------------------------------- |
| `SK=<guarded directory>; cat $SK/SKILL.md` | ask (refused on Codex and Copilot) | proceeds                           |
| `K=~/.ssh/id_ed25519; cat $K`              | proceeds                           | refused                            |
| `K=/srv/app/.env; cat $K`                  | proceeds                           | refused                            |
| `D=~; N=.claude; rm -rf $D/$N`             | proceeds                           | ask                                |
| `A=~/.cl; touch ${A}aude/settings.json`    | proceeds                           | ask                                |

The first row stops ordinary work: an agent that keeps a skill's directory in a variable is asked about each read, and is refused where the agent cannot show a prompt.
The other rows are a limit that `sensitive-path-blocking` `BashReadBestEffort` and `path-matching` `TextMatchingIsForTextThatMayHoldNoPath` record: a hook finds a path behind a variable only when one word holds the whole written form.

Both come from one cause.
The lexer marks every word that holds `$NAME` unresolvable, and the tamper hook treats an assignment segment as a command it cannot read.

## User Stories

### Story: a-variable-reads-as-its-value

As the operator of four agents, I want a command that holds a path in a variable judged as the same command with the path written out, so that a refusal or a prompt does not depend on how the command spells the path.

North star: "a denial from any layer is final"; a refusal that `K=<path>; cat $K` undoes is not final.

### Story: a-read-through-a-variable-proceeds

As a user of an agent, I want a read of a guarded location to proceed when the agent names the location through a variable it set in the same command, so that ordinary work is not stopped by a prompt, or by a refusal on an agent that cannot show one.

North star: "ordinary, recoverable work proceeds without friction".

## Scope

**In scope:**

- `shell-lexing`: a word that holds `$NAME` or `${NAME}` is resolved to the value where the command text settles that value.
  The text settles the value when one plain assignment of literal text sets the name, as a command of its own that bash always runs, before the use.
  A use is resolved in an operand or a redirection target.
- `hook-tampering-blocking`: a plain assignment is not a command the classifier fails to read.
  Its value is judged where a later word uses it.
  A command of recognized reads and such assignments is a recognized read.
- `hook-tampering-blocking`: an assignment ends recognition when the name is one that bash itself acts on, such as `PATH` or `IFS`, or one that the hook's environment holds.
  `PATH=<dir>; cat <guarded file>` proceeds on `main` today and is gated by this rule.
- `hook-tampering-blocking`: an assignment also ends recognition when the name is one that programs read as a setting, such as `PERL5OPT`, `LD_PRELOAD`, `GIT_SSH_COMMAND`, or `HTTPS_PROXY`, whether or not the hook's environment holds it.
- `sensitive-path-blocking`: a zero-access path named through a resolved variable is refused, and the recorded limit on a path behind a variable narrows to the variables this change does not resolve.
- `README.md`, `user_guide/`, and `CHANGELOG.md`, for the verdicts that change.

**Out of scope:**

- A variable the command does not set, other than the leading `$HOME` the lexer resolves today.
- A variable in command position, as in `c=cat; $c file`.
  It stays unresolvable, as `program-semantics-table` also leaves it.
- A name set more than once, set by anything other than a plain assignment (`export`, `declare`, `read`, a loop header, `${NAME:=value}`), or set inside a loop, a subshell, a pipeline, or after `&&` or `||`.
  A command that holds `eval`, `source`, or a function definition resolves no variable.
- A value built from another expansion, as in `B=$A/x`.
- Any expansion form other than `$NAME` and `${NAME}`.
- `export NAME=value` and `NAME=value command`.
  Each hands the value to a program's environment, where a hidden input of the program can read it, and `program-semantics-table` judges those by its catalog.
- `cd <guarded directory> && cat file`, which asks for a separate reason.
- A `for` or `select` loop variable, as in `for f in <a> <b>; do cat "$f"; done`.
  The header states every value, but a word has one value, and the body runs once for each.
  Putting every value into one word list misjudges a program that reads its operands by position: `mv x "$f"` over two values would be read as `mv x <a> <b>`, a write to `<b>` alone.
  A correct reading repeats the body's segments once for each value, which is a second mechanism, and it changes what every hook that counts segments or follows a pipe sees.

## Approach

- The rule for "the text settles the value" is strict on purpose: it may leave a variable unresolved, and it never resolves one to a wrong value.
  An unresolved variable is judged as it is today.
- A resolved word is the word bash passes.
  An unquoted use whose value holds white space or a pattern character is not resolved, because bash splits or expands it.
- The lexer reads the assignments in one pass before it resolves words, so it needs no tracking of control flow beyond what marks a segment as conditional, piped, or inside a compound command.
- The tamper hook's classifier treats a plain assignment segment as a segment that runs no program.
  Its value still counts as a mention of a guarded location when any other segment is unrecognized, so `SK=<guarded>; python3 x.py` asks as it does today.
- Names that end recognition come from two sources, and neither is a list of programs:
  - Bash's own variables, the ones its manual lists as shell variables.
    Bash acts on these whether or not they are exported: `PATH` and `EXECIGNORE` choose the binary, `IFS` and `GLOBIGNORE` change the words.
    The harness shell is pinned to bash, so the list is bounded by bash's releases, and a test compares it with the variables an installed bash reports.
  - The names in the hook's own environment.
    A plain assignment reaches a program only when the name is already exported, and the hook runs in the environment the harness gives its shell.
    `hook-tampering-blocking` `SessionsWithoutTheHooksAreRefused` already compares an assignment with the intercepting session's environment.
- The evidence is differential: for generated commands, the verdict with a variable equals the verdict with the value written out, and bash passes the words the lexer resolved.
  The lexer's property tests already run bash with each program replaced by a recorder.

## Consequences

- Some verdicts tighten: a credential read, a guarded write, or a destructive operation that a variable hid is refused or asked about, as its plain spelling is.
- Some verdicts loosen: a read of a guarded location through a variable proceeds.
  The tamper hook on `main` stops at every assignment; the baseline requirement names only "an assignment that picks which binary runs".
- The lexer is shared, so the change reaches every hook that reads a Bash command through it, on Claude Code, Codex, Copilot, and Pi.
  `bash-command-validator.sh` and the pattern rules of `block-destructive-ops.py` match text and do not change.
- Limits that remain:
  - A name exported by a start-up file the harness does not read into the hook's environment is not seen as exported, and a shell that runs with `allexport` set exports every assignment.
    In either case a plain assignment can set a hidden input of an admitted read utility: the `grep` that macOS ships reads options from `GREP_OPTIONS` (confirmed on 2026-12-07).
    Such an input can change what the utility prints.
    It can make the utility write a file or run a program only through an option, and the design states, for each admitted utility, whether an environment name can supply one.

## Dependencies

- `program-semantics-table` shares no requirement with this change: this change adds `hook-tampering-blocking` `APlainAssignmentIsJudgedByItsUses` and does not modify `UnrecognizedCommandsAreGated`.
  This change lands first.
  That change's delta for `UnrecognizedCommandsAreGated`, from its decision `ShellStateChangesEndAdmission` (2026-10-17), ends recognition after any segment that is only an assignment, which contradicts the requirement this change adds.
  This change keeps that result for bash's own variables and for exported names, and removes it for every other plain assignment, so that change's sentence and decision need the same narrowing.
  That change also replaces the classifier code this change edits.
- `trust-store-reads` edits `block-sensitive-paths.py` and `block-leaks.py`.
  This change edits `shell_words.py`, `bash_commands.py`, and `block-hook-tampering.py`, and shares no requirement with it.

## Open Questions

None.

## Resolved Questions

- 2026-12-07 A plain `NAME=literal` assignment is the committed scope.
  A loop variable is included only if it needs no second mechanism.
  It needs one, so it is out of scope, for the reason Scope gives.
  Decided with the user.

- 2026-12-07 An assignment ends recognition when its name is one of bash's own variables or a name the hook's environment holds, and no other plain assignment does.
  `export NAME=value` is not admitted, because it changes a program's environment.
  Decided with the user.

- 2026-12-07 The change is its own change and lands on `main` before `program-semantics-table`.
  Decided with the user.

- 2026-12-07 A third kind of assignment ends recognition: one to a name on a fixed list of names that programs read as settings.
  A probe of Claude Code showed 35 names that its shell exports and its hooks do not hold, so the hook's environment does not show every exported name.
  Decided with the user.

- 2026-12-08 The hook's environment is not measured on Codex, Copilot, or Pi, or on Claude Code with the sandbox off.
  Decided with the user.

- 2026-12-08 An assignment that follows `&&` is not resolved, so `A=x && B=y && cat $A $B` still gets a question.
  Decided with the user.

- 2026-12-08 After a code review and a verify run, two spec edits.
  `APlainAssignmentIsJudgedByItsUses` states that a plain assignment assigns literal text, which the code and the design already required.
  The names programs read as settings gain `NODE_OPTIONS`, `RUBYOPT`, `RUBYLIB`, and every name that begins with `PYTHON`, because the tamper hook recognizes a script run through those interpreters.
  Decided with the user.
