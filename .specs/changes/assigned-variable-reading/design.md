# Design: assigned-variable-reading

## Context

- `shell_words.py` reads a command in two steps.
  `_split_words` turns the text into tokens: it removes quotes, and it keeps each expansion as written and marks the token as holding one.
  `_lex` walks the tokens, follows control operators and compound commands, and gives each word a kind.
  A token that holds an expansion becomes an unresolvable word.
- The one expansion the lexer resolves today is a leading `$HOME`, which `_split_words` replaces with the home the hook runs under.
- `bash_commands.read` builds a `Reading` from the lexed segments, and `block-hook-tampering.py` judges each segment: a recognized read, a recognized run, or unrecognized.
  An unrecognized segment gates the command when its text names a guarded location.
  A segment that only assigns is unrecognized, and `Reading.stopping_syntax` names "an environment assignment" for any command that holds one.
- `block-sensitive-paths.py` and `block-leaks.py` judge the lexed words, so a word the lexer resolves reaches them resolved.
- `block-sensitive-paths.py` excuses a read of a placeholder dotenv file, such as `.env.example`, only in a segment that `bash_commands.read_only` recognizes as a read.
  Where it refuses such a read for the command's form, it states the reason `Reading.stopping_syntax` returns.
- Every agent runs the same Python hooks.
  The Pi extension starts them as processes, so the lexer has one implementation.
- `program-semantics-table` plans a rule, `ShellStateChangesEndAdmission`, that ends recognition after any segment that only assigns.
  It is not in the code on `main`: `PATH=<dir>; cat <guarded file>` proceeds today.

## Decisions

### Decision: SettledByOneScanOfTheTokens

**Chosen:** before `_lex` walks the tokens, one scan decides which names can be settled.
The scan counts the words of the shape `NAME=`, `NAME+=`, or `NAME[…]=` for each name, wherever they stand, and it looks for a word that sets a variable out of sight.
A name is a candidate when the command holds one such word for it, of the shape `NAME=`.
No name is a candidate when the command holds any of these, as a word anywhere:

- `eval`, `source`, `.`, `trap`, `function`, or a `name()` definition;
- `export`, `declare`, `typeset`, `local`, `readonly`, `unset`, `read`, `mapfile`, `readarray`, `getopts`, `let`, `coproc`, `set`, `shopt`, or `printf` with a `-v` word;
- an arithmetic command or expansion, or a `${…}` expansion that assigns (`=` or `:=`);
- an assignment to one of bash's own variables.

The name after `for` or `select` is not a candidate.

During the walk, `_lex` settles a candidate when it ends a segment that holds only resolved assignment words, outside every compound command, not piped, not in the background, and not after `&&` or `||`.
From that point a reference to the name can be resolved.

**Rationale:** the scan reads words, not structure, so it is wrong only toward leaving a variable unresolved: an operand named `read` stops every resolution in its command, and the command is judged as it is today.
The walk already knows the compound commands open around a segment and the operator before it, so the "bash always runs it" condition needs no new tracking.
A use before the assignment is unresolved because the name is not yet settled when the walk reaches it.

**Alternatives considered:**

- A tracker of possible values through `&&`, `||`, loops, and subshells, as `_Directories` tracks directories: it resolves more commands, and it repeats control-flow logic that is the hardest part of the lexer to keep equal to bash.
  The strict rule covers the form agents write.
- Resolving in `_split_words`, as `$HOME` is: the splitter does not know the segments, so it cannot tell an assignment bash always runs from one it may skip.

### Decision: ATokenRecordsItsReferences

**Chosen:** `_split_words` records, for each token, the references it holds: for each `$NAME` and `${NAME}`, the place in the token's value, the name, and whether it stands inside double quotes.
It also records whether the token holds any other expansion.
`_lex` resolves a token when it holds references and no other expansion, it stands as an operand or a redirection target, and every name is settled to a value that meets the conditions of `shell-lexing` `AVariableTheCommandSetsIsResolved`.
The resolved token carries the value in place of each reference and no longer counts as holding an expansion, so the existing steps then apply to it: pathname expansion of a pattern written in the word, the kind of the word, and the relative-path rule.
A value taken from a reference inside double quotes that holds a pattern character is marked as a literal glob, as quoted text is today.

**Rationale:** bash expands a parameter before it expands a pathname pattern, so `$SK/*.md` is the pattern `<value>/*.md`, and the lexer's pattern step already reads that.
A reference in command position stays unresolved because bash does not read a reserved word, an alias, or an assignment from an expanded word, and the kinds the lexer gives would have to model that.

**Alternatives considered:**

- A second lex of the command text with each value written in: it changes the text the lexer reads, so quoting inside a value would be read again as syntax.

### Decision: BashsOwnVariablesAreAListWithPrefixes

**Chosen:** `shell_words.py` holds the names bash itself acts on: the variables its manual lists under "Bourne Shell Variables" and "Bash Variables", and every name that begins with `BASH_`, `COMP_`, `READLINE_`, `LC_`, or `HIST`.
A test runs each installed bash with an empty environment, lists the variables it sets, and fails on a name the list does not hold.

**Rationale:** the lexer needs the list, because an assignment to `IFS` changes how every value splits, and the classifier needs it, because `PATH` and `EXECIGNORE` choose which binary a name runs.
The harness shell is pinned to bash (`session-tool-checks`), so bash's releases bound the list.
The prefixes cover the families bash adds to.

**Alternatives considered:**

- A list of the few names with a known effect on a read (`PATH`, `IFS`, `GLOBIGNORE`, `EXECIGNORE`, `CDPATH`, `POSIXLY_CORRECT`): it misses the name whose effect nobody traced, which is the objection `program-semantics-table` recorded on 2026-10-17.

### Decision: ExportedNamesComeFromTheHooksEnvironment

**Chosen:** an assignment to a name in `os.environ` of the hook process ends recognition.
`harness_commands.py` reads the same environment for `SessionsWithoutTheHooksAreRefused`.

**Rationale:** bash passes a plain assignment to a program only when the name is already exported, and the hook process and the harness shell start from the harness's environment.
This replaces a list of each program's hidden inputs, which `program-semantics-table` builds as its catalog.

**Alternatives considered:**

- No test on the environment: `GREP_OPTIONS=<options>; grep …` would be a recognized read where the session exports `GREP_OPTIONS`.
- A list of hidden inputs for each admitted utility: it is the catalog, written early.

### Decision: AnAssignmentSegmentRunsNoProgram

**Chosen:** `SegmentReading` records a fact about a segment that holds only plain assignments: each name the segment assigns, and how far the assignment reaches.
The reach is one of three:

- the name stays in the shell, so no program receives the value;
- the name is one of bash's own variables, so bash itself acts on the value;
- the hook's environment holds the name, so bash passes the value to every later program.

The reading states no verdict.
`block-hook-tampering.py` decides from the fact.
It judges last a segment whose every name stays in the shell: where every other segment is recognized, the segment adds nothing to the command's class; where one is not, its words are judged as an unrecognized segment's are, by their text.
A segment with a name of either other reach ends recognition.
`Reading.stopping_syntax` names an assignment only when the assignment is what stopped recognition, and then says which reach: an assignment to one of bash's own variables, or to a name the session exports.
`block-sensitive-paths.py` puts the same reason in its refusal of a placeholder dotenv read (`block_placeholder_form`), so that refusal's text changes with it.
An assignment with an unresolvable value, an assignment before a program, and `export NAME=value` are read as they are today.

**Rationale:** a gate's reason tells the agent what to rewrite (`GateResponse`).
A command gated for an unknown program must not name the assignment beside it.
The block class is judged before recognition, for every segment, so a block location in a value still refuses the command.
The reach of an assignment is the same for every hook, and what follows from it is each hook's policy, so the shared reading holds the reach and the tamper hook holds the conclusion.
`program-semantics-table` plans a mark for each segment that changes the shell's state for later segments (its task 5.9), and it can read this fact where a verdict-shaped mark would have to be replaced.

**Alternatives considered:**

- A mark for "a segment of plain assignments that ends no recognition": it stores the tamper hook's conclusion in the reading every hook shares, and a second hook that reads it takes that conclusion with it.

- Never counting an assignment's value as a mention: `SK=<guarded>; <unknown program>` would proceed.
  Bash does not pass `SK` to the program unless the shell exports it, so this is safe where the limits in Risks do not apply, and it is not safe where they do.

## Architecture

```text
command text
   |
   v
_split_words        tokens; each token records its $NAME and ${NAME} references
   |
   v
scan of the tokens  candidates: names assigned once, with nothing that sets a variable out of sight
   |
   v
_lex walk           settles a candidate at a top-level assignment bash always runs;
   |                resolves a later operand or redirection target that refers to it
   v
segments of words   resolved words are path candidates, options, or patterns, as if written out
   |
   +--> block-sensitive-paths.py, block-leaks.py   judge the words
   |
   +--> bash_commands.read     records, for an assignment-only segment, each name and its reach
           |
           +--> block-hook-tampering.py   a segment whose names stay in the shell adds nothing
           |                              where every other segment is recognized
           +--> block-sensitive-paths.py  states the stopping reason in a placeholder refusal
```

## Risks

- **The hook's environment differs from the shell's.**
  A name that a start-up file exports, and that the harness does not hold, is not seen as exported.
  Task group 1 measures the difference for each agent before the classifier relies on it, and records the result here.
  If the two differ for an agent, the fallback is to treat the names that agent's shell exports beyond the hook's as unknown, which ends recognition for an assignment on that agent.
- **A shell with `allexport` set.**
  Every assignment is exported.
  A hidden input can then change what an admitted utility prints.
  Task 4.6 checks, for each admitted utility, whether an environment name can supply an option that writes a file or runs a program.
- **A resolution bash does not make.**
  The property test in task 2.7 runs bash on generated commands and compares the words each program receives with the words the lexer resolved.
- **Tests that state the replaced behavior.**
  Tests that expect a gate on a read through a variable, or the reason "an environment assignment", state what this change replaces.
  Task 4.1 lists them for the user's approval before any is edited.
- **`user_guide/asks-and-refusals.qmd` has uncommitted edits on `main`** from `trust-store-reads`.
  This change edits the same file in its own worktree, so the two merge when both land.
