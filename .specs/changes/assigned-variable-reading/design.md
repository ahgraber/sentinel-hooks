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

### Decision: SettledByAFirstReading

**Chosen:** the lexer reads a command that holds a reference twice.
The first reading resolves no reference.
From its tokens and segments, one function names the candidates: the names the command refers to and assigns in exactly one word of the shape `NAME=`, with no `NAME+=` or loop header for the same name.
No name is a candidate when the command holds any of these:

- a segment whose program is `eval`, `source`, `.`, `trap`, `shopt`, `export`, `declare`, `typeset`, `local`, `readonly`, `unset`, `read`, `mapfile`, `readarray`, `getopts`, `let`, `set`, `wait`, `compgen`, or `enable`, with or without `command` or `builtin` before it;
- a `printf` whose first operand is an option, holds an expansion the first reading does not follow, or holds a `%n` conversion: `-v NAME` stores the output in a variable, `%n` stores a count in one, and an expansion may supply either;
- a `test` or `[` with a `-v` operand, since `test -v NAME[…]` evaluates the subscript;
- a segment whose program is named by an expansion, which may name any of those;
- a function definition, or `coproc`;
- an arithmetic command, a conditional expression, an arithmetic expansion, or a `${…}` expansion that assigns or holds a subscript or a substring offset, each of which bash evaluates as arithmetic;
- an assignment word with a subscript or an array value, `NAME[…]=` or `NAME=(…)`, since bash evaluates each subscript as arithmetic, which can assign another name;
- an indirect expansion, `${!NAME}`, which reads the name its value holds, subscript included;
- a redirection that stores its descriptor in a variable (`{name}>file`);
- an assignment, or a loop header, that names one of bash's own variables.

The second reading settles a candidate when it ends a segment that holds only assignment words with literal values, outside every compound command, after `;` or at the start, and before `;` or `&&`.
The segment may assign other names beside the candidate, as in `A=/a B=/b; cat $A`.
From that point a reference to the name can be resolved.

The function that finds a segment's program leaves out every redirection, wherever it stands, so `>/dev/null read SK` and `command >/dev/null read SK` are read as `read`.
The same function tells the lexer that a segment runs `cd`, so `>/dev/null cd sub` changes the directory of the segments after it.
A test runs `compgen -b` in each installed bash and fails on a builtin that is in neither list: the builtins above, or the ones the test names as setting no variable.

**Rationale:** the first reading already says which word of each segment is the program, so an operand named `read` or `.` (as in `cp $SK/x .`) stops nothing, and a program named `read` stops every resolution, wherever it stands.
A check of the tokens alone cannot tell the two apart.
The rule is wrong only toward leaving a variable unresolved, and the command is then judged as it is today.
The walk already knows the compound commands open around a segment and the operators beside it, so the "bash always runs it" condition needs no new tracking.
A use before the assignment is unresolved because the name is not yet settled when the walk reaches it.
A command with no reference, or with no candidate, is read once.

**Alternatives considered:**

- One scan of the tokens for the words that set a variable out of sight: `.` and `read` are common operands, so the scan stopped resolution in ordinary commands.
- Resolving during one reading and withdrawing a value when a later word sets a variable out of sight: a loop body runs its later words before its earlier ones on the next pass, so the reading would need the whole command first.
- A tracker of possible values through `&&`, `||`, loops, and subshells, as `_Directories` tracks directories: it resolves more commands, and it repeats control-flow logic that is the hardest part of the lexer to keep equal to bash.
  The strict rule covers the form agents write.
- Resolving in `_split_words`, as `$HOME` is: the splitter does not know the segments, so it cannot tell an assignment bash always runs from one it may skip.

### Decision: ATokenRecordsItsReferences

**Chosen:** `_split_words` records, for each token, the references it holds: for each `$NAME` and `${NAME}`, the place in the token's value, the name, and whether it stands inside double quotes.
It also records whether the token holds any other expansion.
Before it reads a name after `$`, it removes each line continuation in or after the name, because bash joins the lines first: `$T\⏎S` names `TS`, and `$HOME\⏎X` names `HOMEX`.
`_lex` resolves a token when it holds references and no other expansion, it stands as an operand or a redirection target, and every name is settled to a value that meets the conditions of `shell-lexing` `AVariableTheCommandSetsIsResolved`.
The resolved token carries the value in place of each reference and no longer counts as holding an expansion, so the existing steps then apply to it: pathname expansion of a pattern written in the word, the kind of the word, and the relative-path rule.
A value that holds a pattern character is marked as a literal glob, as quoted text is today.
A value that reaches the word outside double quotes is refused where it holds white space, a pattern character, or a backslash.
A tilde in an assignment's value is expanded by the rule for a word: only where nothing before the first `/` is quoted, so `D=~"/docs"` assigns `~/docs` as written.
A tilde after a `:` is left unresolved where a quote or an escape stands before it in the value, since the lexer does not record whether that `:` is quoted, and bash expands no tilde after a quoted `:`.
Where every reference is settled and the existing steps still cannot resolve the word, as for a brace expansion beside a reference, the unresolvable word carries the values, so a path hook sees the paths they name.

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

**Measured on 2026-12-07, Claude Code, sandbox on:** the Bash tool's shell exports 35 names that a hook's environment does not hold.

- Proxy settings (22): `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `FTP_PROXY`, `GRPC_PROXY`, the lowercase form of each, `RSYNC_PROXY`, `DOCKER_HTTP_PROXY`, `DOCKER_HTTPS_PROXY`, five `CLOUDSDK_PROXY_*` names, and `SRT_SSH_PROXY_COMMAND`.
- Git (8): `GIT_SSH_COMMAND`, `GIT_EDITOR`, `GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT`, and two each of `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>`.
- Others (5): `JAVA_TOOL_OPTIONS`, `SANDBOX_RUNTIME`, `CLAUDE_CODE_EXECPATH`, `CLAUDE_CODE_TMPDIR`, `CLAUDE_TMPDIR`.

The hook holds 7 names the shell does not export: `CLAUDE_PROJECT_DIR`, `COLUMNS`, `LINES`, `UV`, `UV_RUN_RECURSION_DEPTH`, `VIRTUAL_ENV`, and `_`.
A session with the sandbox off, Codex, Copilot, and Pi are not measured; the user chose on 2026-12-08 to skip them.

### Decision: NamesProgramsReadAsSettingsAreAList

**Chosen:** `bash_commands.py` holds names that programs read as settings, and an assignment to one has the reach `setting`, whether or not the hook's environment holds the name: `PERL5OPT`, `PERL5LIB`, `JAVA_TOOL_OPTIONS`, `NODE_OPTIONS`, `RUBYOPT`, `RUBYLIB`, a name that begins with `LD_`, `DYLD_`, `GIT_`, or `PYTHON`, and a name that ends with `_PROXY` or `_proxy`.
The tamper hook ends recognition for it as it does for an exported name.
Decided with the user on 2026-12-07.
The Node, Ruby, and Python names were added on 2026-12-08, with the user: the tamper hook recognizes a script run through one of those interpreters, and each reads these names when it starts.

**Rationale:** the measurement above shows that the hook's environment does not hold every name the shell exports, and a shell with `allexport` set exports every assignment.
The list holds the inputs known to run code (`PERL5OPT` and `PERL5LIB` for `shasum`, and the dynamic loader's names) and the measured names by their pattern.
`SANDBOX_RUNTIME` and the three `CLAUDE_` directory names are left out: no pattern covers them without covering names an agent uses for its own values.

**Alternatives considered:**

- Recording the 35 names as a limit and adding no list: no admitted read utility reads one of them today, and a utility admitted later could.
- Ending recognition for every name in capitals: it needs no list, and `SK=<dir>; cat $SK/file` would ask again.

### Decision: AnAssignmentSegmentRunsNoProgram

**Chosen:** `SegmentReading` records a fact about a segment that holds only plain assignments: each name the segment assigns, and how far the assignment reaches.
The reach is one of four:

- the name stays in the shell, so no program receives the value;
- the name is one of bash's own variables, so bash itself acts on the value;
- the hook's environment holds the name, so bash passes the value to every later program;
- the name is one that programs read as a setting, which a shell may export out of the hook's sight.

The reading states no verdict.
`block-hook-tampering.py` decides from the fact.
It judges last a segment whose every name stays in the shell: where every other segment is recognized, the segment adds nothing to the command's class; where one is not, its words are judged as an unrecognized segment's are, by their text.
A segment with a name of any other reach ends recognition for every segment of the command, before it and after it.
`Reading.stopping_syntax` names an assignment only when the assignment is what stopped recognition, and then says which reach: an assignment to one of bash's own variables, to a name the session exports, or to a name programs read as a setting.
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
_lex walk           first reading: no reference resolved
   |
   v
_settleable         candidates: names assigned once, with nothing that sets a variable out of sight
   |
   v
_lex walk           second reading, where there is a candidate: settles it at a top-level assignment
   |                bash always runs; resolves a later operand or redirection target that refers to it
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

## Hidden inputs of the admitted read utilities

An exported name reaches a program.
This table records, for each utility in `READ_ONLY_UTILITIES`, whether an environment name can supply an option, or code, that writes a file or runs a program.
It matters where a plain assignment is exported without the hook seeing it: a shell with `allexport` set, or a name a start-up file exports that the hook's environment does not hold.

| Utility                                            | Environment input                                                                 | Can it write a file or run a program?                                                                                                        | Source                                                                                                                          |
| -------------------------------------------------- | --------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `shasum`                                           | `PERL5OPT`, `PERL5LIB`                                                            | Yes. `shasum` is a Perl script, and `PERL5OPT=-M<module>` loads a module, which is code.                                                     | Probe on 2026-12-07: `/usr/bin/shasum` starts with `#!/usr/bin/perl`, and `PERL5OPT=-M<absent module>` made it fail in `BEGIN`. |
| `grep`, `egrep`, `fgrep`                           | `GREP_OPTIONS` (BSD grep 2.6.0)                                                   | No. The options change what is read and printed; none writes a file or runs a program.                                                       | Probe on 2026-12-07: `GREP_OPTIONS=-c /usr/bin/grep` counted. GNU grep and ugrep ignore the name.                               |
| `rg`                                               | `RIPGREP_CONFIG_PATH`                                                             | Not as admitted. The file can supply `--pre <command>`, and `rg` is admitted only with `--no-config` first, which stops the file being read. | `REQUIRED_FIRST_OPTION` in `bash_commands.py`.                                                                                  |
| `file`                                             | `MAGIC`                                                                           | No. It names the magic file to read.                                                                                                         | Not verified in this session; from the `file` manual.                                                                           |
| `ls`, `du`, `sort`, `column`, `jq`, and the others | display and locale names (`LS_COLORS`, `BLOCKSIZE`, `COLUMNS`, `JQ_COLORS`, `TZ`) | No.                                                                                                                                          | Not verified in this session; no manual pages are readable in the sandbox.                                                      |
| every utility                                      | the dynamic loader's names (`LD_PRELOAD`, `DYLD_INSERT_LIBRARIES`)                | Yes, for a binary the system does not protect: the loader runs code from the library named.                                                  | Not verified in this session.                                                                                                   |

Two rows answer yes.
`BASH_ENV` and `BASH_FUNC_*` are covered: every name that begins with `BASH_` is one of bash's own variables.

## Risks

- **The hook's environment differs from the shell's.**
  A name that a start-up file exports, and that the harness does not hold, is not seen as exported.
  Task group 1 measured the difference on Claude Code with the sandbox on; the two differ, and `NamesProgramsReadAsSettingsAreAList` covers the measured names by their pattern.
  Codex, Copilot, Pi, and Claude Code with the sandbox off are not measured, so a name one of those shells exports beyond its hook's environment, and outside the list, is not seen as exported.
- **A shell with `allexport` set.**
  Every assignment is exported.
  A hidden input can then change what an admitted utility prints.
  The table above answers, for each admitted utility, whether an environment name can supply an option that writes a file or runs a program: `shasum` and the dynamic loader can.
- **A resolution bash does not make.**
  The property test in task 2.7 runs bash on generated commands and compares the words each program receives with the words the lexer resolved.
- **Tests that state the replaced behavior.**
  No existing test did: on 2026-12-07 the five suites passed with the hook changes in place and no test edited.
- **`user_guide/asks-and-refusals.qmd` has uncommitted edits on `main`** from `trust-store-reads`.
  This change edits the same file in its own worktree, so the two merge when both land.
