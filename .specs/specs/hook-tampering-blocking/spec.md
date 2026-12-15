# Spec: hook-tampering-blocking

## Purpose

Every other guardrail depends on the files that enforce it, so an agent that can change those files without the user can remove any guardrail.
These requirements cover the locations treated as enforcement, which actions on them proceed, ask, or are refused, and how the gate reads shell commands and patches to find them.

## Requirements

### Requirement: Purpose

The system SHALL ensure that the files constraining an agent's behavior — its own or any other agent's — change only with the user's approval.

Every other guardrail Sentinel applies depends on this one.
A hook script, a permission rule, or a hook registration file is enforcement.
An edit to enforcement is not a routine edit: it removes or reshapes a constraint, and whether that happens is the user's decision alone.

The system SHALL put that decision to the user in the moment, where the invoking agent can prompt, and SHALL refuse the edit where it cannot.
A guard that can only refuse is a guard that gets disabled instead of consulted; maintenance that can be approved in-session stays inside the guardrails while it happens.

Agent credentials are the exception and SHALL be refused without a prompt.
No legitimate flow maintains a credential in-session, so a prompt there gains nothing and trains approval of the one request that should never come.

### Requirement: ProtectedSurface

The system SHALL protect every location the manifest declares, in the classes `guarded-path-declarations` defines, and SHALL protect the same surface regardless of which agent is running.

Which locations are declared, and why, is posture, recorded in `guarded-surface`.
This capability consults the manifest and names no location of its own.

Every agent SHALL enforce every agent's protected set.
An agent that enforces only its own set leaves the others writable from a session it controls, and those others constrain it the moment they run.

#### Scenario: AgentEditsOtherAgentGuardrail

- **GIVEN** any agent is running
- **WHEN** a tool call would modify a different agent's protected path
- **THEN** the gate applies exactly as it would to the agent's own guardrail

### Requirement: ReadsAreAllowed

The system SHALL allow a read of every guarded location, by the Read tool and by a shell command recognized as a read, and SHALL refuse a read of a block location.

This is a deliberate concession, not an oversight.
A guarded location holds enforcement an agent may inspect, instructions it is meant to load, and skills it is meant to use.
Refusing a read there withholds review of the guardrails without concealing them, because `git log -p` prints the sources without reaching any gate.
On Linux the sandbox cannot express a read-deny over a symlink into the store at all: it attempts to mount over the link, fails, and aborts every sandboxed command rather than the one read.

The consequence is accepted: an agent can read the rules that constrain it, and could use them to look for a gap.
Write protection is the boundary; concealment is not.
Material an agent must not see is declared in the block class, where `sensitive-path-blocking` and this hook both refuse it.

#### Scenario: ReadProtectedHook

- **GIVEN** a Read tool call is intercepted
- **WHEN** the target is a guarded location
- **THEN** the hook exits 0

#### Scenario: RecognizedShellRead

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command is recognized as a read and names guarded locations alone
- **THEN** the hook exits 0 on every agent

#### Scenario: ReadOfABlockLocation

- **GIVEN** any tool call is intercepted
- **WHEN** it would read a block location
- **THEN** the call is refused on every agent

### Requirement: MutationIsBlocked

The system SHALL intercept any tool call that would create, modify, delete, or rename a location the manifest covers, and SHALL NOT let it proceed on the agent's judgment alone.

The outcome is the one `guarded-path-declarations` `PrecedenceIsOneRule` assigns to the path:

- **Guarded** — the decision is `Ask`.
  The mutation proceeds only with the user's approval, and is refused where the invoking agent honors no prompt for that tool, per `hook-interface` `ExitCodes`.
- **Block** — the decision is `Block`, on every agent.
- **Write-through** — the mutation proceeds, per `WriteThroughLocationsAreWritable`.

This covers direct file writes, patch application, and shell commands.
A shell command SHALL be judged by the paths it names, because a command can make every change a file tool can.
The paths a command names are:

- each path its words resolve to when bash expands them
- each path written inside a word whose expansion cannot be determined
- each path written inside program text that a segment's program runs: an interpreter's inline code, an argument of `eval`, executable Git configuration such as `core.pager` or an `alias` that begins with `!`, and text piped from `echo` or `printf` into a shell

Bash passes program text as one word, and that word names no real file.
So the hook searches the program text for paths and judges them by their text, as `path-matching` `TextMatchingIsForTextThatMayHoldNoPath` permits for a word a program will run.
A command naming paths in more than one class SHALL receive the most restrictive outcome among them.

A shell command recognized as a read, or as a run of a program held in an exec-through location, is the exception, and SHALL be judged by `UnrecognizedCommandsAreGated` instead.
That requirement decides from the command text what the command does; a command it does not recognize returns here.

A path a command supplies as the operand of shell syntax SHALL count as a path the command names, whether or not a space separates the two.
Shell syntax written against its operand is the same instruction as the spaced form, so a difference in verdict between the two is a difference the writer chooses.

#### Scenario: OperandAttachedToShellSyntax

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command carries a guarded path as an operand written against a redirection or an option
- **THEN** the gate applies

#### Scenario: EditProtectedHookScript

- **GIVEN** an Edit tool call is intercepted
- **WHEN** the target is a guarded location
- **THEN** the decision is `Ask`, and the mutation proceeds only on the user's approval

#### Scenario: ShellCommandNamingProtectedPath

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command writes a guarded location in this repository
- **THEN** the decision is `Ask`, and the mutation proceeds only on the user's approval

#### Scenario: EditPerUserConfiguration

- **GIVEN** a Write or Edit tool call is intercepted
- **WHEN** the target is a guarded location belonging to a user other than the one the agent runs as
- **THEN** the decision is `Ask`, and the mutation proceeds only on the user's approval

#### Scenario: WriteAgentCredential

- **GIVEN** any mutating tool call is intercepted
- **WHEN** the target is a block location
- **THEN** the decision is `Block`, whatever the invoking agent's prompting ability

#### Scenario: GatedMutationOnAgentThatCannotPrompt

- **GIVEN** a mutating tool call reaches an `Ask` decision
- **WHEN** the invoking agent has no honored prompt encoding for that tool
- **THEN** the tool call is refused with an explanation

#### Scenario: MixedClassCommand

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command names both a guarded location and a block location
- **THEN** the decision is `Block`

#### Scenario: WriteBeneathAGuardedBase

- **GIVEN** a guarded declaration for a directory
- **WHEN** a Write tool call targets a file beneath it that no write-through declaration covers
- **THEN** the decision is `Ask`

### Requirement: PathSpellingIndependence

The system SHALL determine whether a path denotes a protected location according to `path-matching`.

The limits recorded there apply here unchanged: a working-directory change within a single shell command, hard links, a tree that is not a repository, and any route that does not present a path.

A spelling that differs only in letter case is not a limit where the filesystem treats such spellings as the same file.

These limits are why this requirement is defense in depth.
The operating system sandbox and the agent permission layer are the boundary.

#### Scenario: CaseVariantSpelling

- **GIVEN** a Write, Edit, or Bash tool call is intercepted on a case-insensitive filesystem
- **WHEN** the target names a protected path under a differing letter case
- **THEN** the path is treated as protected and the gate applies

### Requirement: GateResponse

Every outcome the gate reaches SHALL carry an explanation that satisfies the `hook-interface` `ExplanationContract`.

A refusal SHALL name the specific path or command that was refused, and SHALL state that enforcement is the reason.
It SHALL end with the instruction `hook-interface` `BlockAIGuidance` defines for it, and SHALL direct the agent to report the refusal to the user.

The gate SHALL list the admitted commands in a refusal only when the classifier stopped on the program the command runs.
The classifier stops on one of two things: the program, or the shape of the command.
Substituting a program changes the first and leaves the second unchanged, so a refusal that stopped on shape lists commands the agent cannot use.

The gate SHALL end a refusal that lists the admitted commands with the retry instruction.
Listing them is safe only while each one reads.
An admitted utility that writes a file named as an operand would make the retry instruction a route to the write the gate just refused.

A refusal whose classifier stopped only on relative paths in a directory the gate cannot determine SHALL tell the agent to name every path absolutely, and SHALL end with the absolute-path instruction.
That shape stop has one rewrite that resolves it, and the restated command is judged in full.
Every other refusal SHALL end with the stop instruction.

A refusal SHALL state what the gate refused, rather than which category the command failed to match.
The gate matches the command; it does not receive the agent's intent.
A refusal that reports "not a recognized read" therefore sends an agent that was writing to look for a read.

An ask SHALL address the user alone, except where an adapter may refuse it: there it also carries the instruction section, per `hook-interface` `ExplanationContract`.
It SHALL name the specific file, state that the file is enforcement, and state what approving the mutation would permit.
It SHALL NOT present the mutation as routine: the user is deciding whether a guardrail changes, and the explanation is what makes that decision an informed one.

Neither explanation is required to name which agent owns the path, because enforcement does not vary by agent.

#### Scenario: AskNamesTheEnforcementFile

- **GIVEN** the gate reaches an `Ask` decision
- **WHEN** the user reads the prompt
- **THEN** they see which file would change, that it is enforcement, and what approving the change would permit

#### Scenario: ADeclarationCoversThePath

- **GIVEN** the gate refuses because a declaration covers the path
- **WHEN** the gate writes the refusal
- **THEN** the refusal names the path, states that enforcement is the reason, and ends with the stop instruction

#### Scenario: TheClassifierStoppedOnTheProgram

- **GIVEN** the gate refuses because the classifier stopped on the program the command runs
- **WHEN** the gate writes the refusal
- **THEN** the refusal lists the admitted commands and ends with the retry instruction

#### Scenario: TheClassifierStoppedOnTheShape

- **GIVEN** the gate refuses because the classifier stopped on the shape of the command, such as a substitution or program text
- **WHEN** the gate writes the refusal
- **THEN** the refusal names what stopped the classifier, omits the admitted commands, and ends with the stop instruction

#### Scenario: TheClassifierStoppedOnARelativePath

- **GIVEN** the gate refuses because the classifier stopped only on relative paths after a directory change
- **WHEN** the gate writes the refusal
- **THEN** the refusal names that stop, omits the admitted commands, tells the agent to name every path absolutely, and ends with the absolute-path instruction

### Requirement: FailureMode

The system SHALL choose what to do about a call it cannot judge by the tool the call names.

Where the tool is one this hook does not cover, the decision is `Allow`.

Where evaluation raises an unexpected error and the payload names a tool this hook gates, a tool in the declared `mutating` group, the decision is `Ask`, degrading to `Block` where the agent cannot show a prompt.
Every tool this hook gates can modify state, so a call it failed to judge is a mutation nothing checked.
`Read` is registered so that a read of a block location is refused, and it cannot modify state: a failure while judging a `Read` lets the call proceed with the failure reported, as `hook-interface` requires of a read-only tool.
`Ask` rather than `Block` because this hook runs on every such call and most of them reach nothing it guards: a fault that recurs would otherwise refuse every mutation the agent attempts, with no route left for the user to say otherwise.
This follows `hook-interface` `ErrorHandlingByDamagePotential`.

Where the payload does not parse, or where naming the tool is itself the step that failed, the decision is `Warn`.
The tool call still proceeds, because this hook is registered for `Read` as well and an unnamed tool cannot be assumed to be a mutation.
A hook that silently checks nothing is how a change to the agent harness goes unnoticed, so the failure is reported rather than swallowed.
The encoding of `Warn` is agent-specific, per `hook-interface` `ExitCodes`; exiting 0 is its degraded form, not the contract.

The operating system sandbox and the permission layer remain in force regardless, and neither is a reason to allow.
Guarded paths are declared `ask` rather than `deny` so the prompt can reach the user, so the permission layer permits the write this hook exists to ask about.

Neither SHALL apply to a path that cannot be resolved.
Such a path is judged from the path as written, per `path-matching` `UnresolvablePathIsGuarded`.

#### Scenario: UnparsablePayload

- **GIVEN** a tool call is intercepted
- **WHEN** the payload cannot be parsed
- **THEN** the tool call proceeds, and the reason is reported where the agent can report it

#### Scenario: EvaluationRaisesOnAMutatingTool

- **GIVEN** a call to a tool in the declared `mutating` group is intercepted
- **WHEN** evaluation raises an unexpected error
- **THEN** the gate applies, and the reason names the failure

#### Scenario: EvaluationRaisesOnARead

- **GIVEN** a `Read` call is intercepted
- **WHEN** evaluation raises an unexpected error
- **THEN** the tool call proceeds, and the reason is reported where the agent can report it

#### Scenario: UnresolvableProtectedPath

- **GIVEN** a Write or Edit tool call is intercepted
- **WHEN** the target cannot be resolved but as written denotes a protected path
- **THEN** the gate applies

### Requirement: WriteThroughLocationsAreWritable

The system SHALL permit a write whose target a write-through declaration covers, and the permission SHALL hold only where every hop of the target's link chain is covered by a write-through declaration or by no declaration at all.

A write to a link is a write to what the link leads to.
A name a write-through declaration covers does not make the write qualify when the link leads to a guarded or block location, because `PrecedenceIsOneRule` takes the strictest hop.
A shell command SHALL qualify only when every path it writes qualifies.

The declaration is as narrow as its glob makes it.
A declaration ending in a glob with a suffix covers files of that suffix directly within the directory, not a nested path and not another file type.

#### Scenario: ExemptNameLeadingToEnforcement

- **GIVEN** a Write or Edit tool call is intercepted
- **WHEN** the target is named under a write-through declaration but is a link leading to a guarded file
- **THEN** the gate applies

#### Scenario: FileMatchingTheGlob

- **GIVEN** a write-through declaration with a glob in its last component
- **WHEN** a Write tool call targets a file directly within the directory that matches the glob
- **THEN** the hook exits 0

#### Scenario: NestedPathBeneathTheGlob

- **GIVEN** a write-through declaration with a glob in its last component
- **WHEN** a Write tool call targets a file below a subdirectory of that directory
- **THEN** the gate applies

#### Scenario: FileNotMatchingTheGlob

- **GIVEN** a write-through declaration with a glob in its last component
- **WHEN** a Write tool call targets a file directly within the directory that does not match the glob
- **THEN** the gate applies

#### Scenario: WriteThroughDirectoryBeneathAGuardedBase

- **GIVEN** a write-through declaration for a directory beneath a guarded one
- **WHEN** a Write tool call targets a file in that directory
- **THEN** the hook exits 0

#### Scenario: ShellCommandMixingWriteThroughAndGuarded

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command writes one path a write-through declaration covers and one it does not
- **THEN** the gate applies to the whole command

### Requirement: UnrecognizedCommandsAreGated

Where a Bash command names guarded locations, the system SHALL classify the command before gating it: a command recognized as a read SHALL proceed, a command recognized as a run of a program held in an exec-through location SHALL proceed, and any other command SHALL be gated with a reason that names the syntax that stopped recognition and, per `GateResponse`, the rewrite that would proceed where one exists: the admitted commands for a stop on the program, and absolute paths for a stop on relative paths.

One path in a block location SHALL refuse the whole command, whatever the rest of it does.
One path outside every exec-through location SHALL gate a run, whatever the rest of it does.

Recognition SHALL rest on the command text alone, read as `shell-lexing` requires every path hook to read it.
A command whose effect that text does not show SHALL NOT be recognized, because the classifier cannot judge what it cannot see: an unresolvable word, an assignment that picks which binary runs, program text handed to an interpreter, or a relative path after a change of directory.

A redirection SHALL NOT keep a command from being recognized; its target SHALL be judged by its direction.
An input target is judged as a read, and an output or read-write target as a write, so a recognized read that writes its output into a guarded location meets the write gate for that location.
A redirection that duplicates or closes a descriptor names no file and is not judged.
A segment that does nothing but redirect, such as `> file`, `: > file`, or `exec 3> file`, is judged by its targets alone, so it meets the write gate as the write it is.
The command text names every target, so a redirection hides nothing the classifier needs.

A command with any segment whose program executes text it receives SHALL NOT be recognized, whatever its other segments do: `xargs`, `eval`, an interpreter given inline code, or a shell reading its standard input.
The classifier SHALL identify the program through a wrapper known to run its operands unchanged, such as `time` or `timeout`; a command under any other wrapper is not recognized.
A pipe-fed program outside the recognized read utilities SHALL be treated as a builder, including an interpreter or an unknown wrapper.
A known wrapper around a recognized read SHALL preserve read recognition unless its options permit writing output.
A read segment that names a guarded path and pipes into such a program hands that path to a command the classifier never sees, so the read is not the whole of what the command does.

A command written across lines SHALL be classified the same way as the same command written on one line.

A here-document SHALL be data only where its reader is a data reader, one of these:

- a recognized read that takes only content from its standard input, never file names, arguments, or a program;
- `git commit` or `git tag` given `-F -`, `--file -`, or `--file=-`, with no option before the subcommand except `-C`, and with neither `-e` nor `--edit`;
- `gh pr` or `gh issue` given `--body-file -` or `--body-file=-`;
- `tee`, whose operands are judged as the writes they are.

The reader SHALL be the first word of its segment, with no assignment and no wrapper before it, in a command with nothing that can change which program a name runs, before or after the reader: a function definition, `hash -p`, an alias, a write to bash's command or alias tables, text run where the reading cannot see it, as `eval`, `trap`, and `source` run it, or a program the reading cannot name, as `$E` names one.
The reader SHALL NOT pipe its output to another program, whether its own segment pipes, a compound command around it pipes, or it runs as a coprocess.
A path inside a data body is text, names no file, and is not judged; the command's own words and redirections are judged as they are on one line.
A here-document read by any other program SHALL be judged as program text handed to it, as text `echo` pipes into a shell is: the command is not recognized, and a guarded or block path inside the body is found.

Data is the exception because the hazard is not limited to shells and interpreters.
`xargs`, `sudo sh`, `source /dev/stdin`, `awk -f -`, `sed -f -`, `sqlite3`, `git apply`, `patch`, `crontab -`, and a remote shell each act on input whose effects are named only inside the body, and a list of such programs would refuse only the ones it remembered.
This is the rule `ReadClassifierAdmitsOnlySelfDescribingUtilities` applies to a utility: a command is admitted when its command line states what it does.
The conditions on the reader close the routes by which a named reader still runs its input, each confirmed on 2026-10-15:

- A pipe hands the body to the next program, as `cat <<EOF | sh` does.
- `env -S'sh -s' tee` runs a shell that reads the body.
- `GIT_EDITOR=sh`, `git -c core.editor=sh`, and `git commit -e` open the message in a program that may run it.
- An assignment such as `PATH=` in the reader's own segment picks which binary runs.
  An `export PATH=` in an earlier segment is not read here; the same command on one line proceeds too, so the multi-line form adds no route.
- A gh alias or extension may run a shell; gh does not let an alias replace `pr` or `issue`.

If bash would expand any part of a body, the body is an unresolvable word, like any other.

The reason is what tells an agent what to rewrite.
A refusal that names neither the syntax that stopped recognition nor a rewrite that proceeds, where one exists, leaves an agent whose gate is a refusal with nothing to do but try another route, which is the behavior every refusal in this module instructs against.
A command whose every segment is recognized, stopped only by a write to a guarded location, is gated as that write, and its reason names the write rather than a syntax.
A command with any unrecognized segment keeps the recognition reason, because it may do more than that write.

#### Scenario: RecognizedRead

- **GIVEN** a Bash tool call names guarded locations alone
- **WHEN** the command is a recognized read
- **THEN** the hook exits 0

#### Scenario: RecognizedRun

- **GIVEN** a Bash tool call names exec-through locations alone
- **WHEN** the command runs a program held there
- **THEN** the hook exits 0

#### Scenario: EffectHiddenFromTheCommandText

- **GIVEN** a Bash tool call names guarded locations alone
- **WHEN** the command carries an unresolvable word or an assignment that picks which binary runs or program text handed to an interpreter
- **THEN** the gate applies

#### Scenario: RedirectionElsewhereLeavesAReadRecognized

- **GIVEN** a Bash tool call is a recognized read of a guarded location
- **WHEN** it redirects its output to a location the policy permits writing, or a descriptor, or reads the guarded location as an input redirection target
- **THEN** the hook exits 0

#### Scenario: RedirectionIntoAGuardedLocationIsAWrite

- **GIVEN** a Bash tool call is a recognized read or run
- **WHEN** an output or read-write redirection target is a guarded location
- **THEN** the gate applies, with the reason for a write to that location

#### Scenario: GitConfigurationNamingAGuardedPath

- **GIVEN** a Bash tool call sets an executable Git configuration value that names a guarded path, such as `git -c core.pager='cat ~/base/private' log`
- **WHEN** the command is judged
- **THEN** the path inside the value is found and the gate applies

#### Scenario: TextPipedIntoAShellNamingAGuardedPath

- **GIVEN** a Bash tool call pipes text that names a guarded path into a shell, such as `echo 'rm ~/.claude/settings.json' | sh`, or the same through a group, subshell, or loop on either side of the pipe
- **WHEN** the command is judged
- **THEN** the path inside the text is found and the gate applies

#### Scenario: InlineProgramNamingAGuardedPath

- **GIVEN** a Bash tool call gives an interpreter inline code that names a guarded path, such as `bash -c 'rm ~/.claude/settings.json'`
- **WHEN** the command is judged
- **THEN** the gate applies, because the path inside the program text is found and the command is not recognized

#### Scenario: GuardedPathPipedIntoACommandBuilder

- **GIVEN** a Bash tool call whose read segment names a guarded path and pipes into `xargs`, such as `echo ~/.claude/settings.json | xargs rm`
- **WHEN** the command is judged
- **THEN** the gate applies, though the builder segment names nothing guarded

#### Scenario: RelativePathAfterADirectoryChange

- **GIVEN** a Bash tool call changes directory and then reads a guarded location by a relative path
- **WHEN** the command is judged
- **THEN** the gate applies, and the reason instructs the agent to name the path absolutely

#### Scenario: ReasonNamesTheAcceptedForms

- **GIVEN** a Bash tool call names guarded locations alone
- **WHEN** the command is neither a recognized read nor a recognized run, because of the program it runs
- **THEN** the decision is `Ask`, and the reason names the read utilities and the interpreters that would have proceeded

#### Scenario: ReasonNamesTheSyntaxThatStoppedRecognition

- **GIVEN** a Bash tool call that would be a recognized read but for a substitution or a brace expansion
- **WHEN** the command is gated
- **THEN** the reason names that syntax

#### Scenario: RunMixedWithAGuardedPath

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command runs a program in an exec-through location and names a guarded path outside every exec-through location
- **THEN** the gate applies to the whole command

#### Scenario: ReadMixedWithABlockPath

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command is a recognized read naming a guarded path and a block path
- **THEN** the decision is `Block`

#### Scenario: AMultiLineReadIsRecognized

- **GIVEN** a Bash tool call whose lines are each a recognized read of a guarded location
- **WHEN** the command is judged
- **THEN** the hook exits 0, as it does for the same reads joined by `;`

#### Scenario: AMultiLineCommandReachesItsOneLineVerdict

- **GIVEN** a Bash tool call written across lines
- **WHEN** the command is judged
- **THEN** the decision and its reason are the ones the same command on one line reaches

#### Scenario: AHereDocumentReadAsDataIsNotJudged

- **GIVEN** a command whose here-document is read by a recognized read such as `cat`, or by `git commit -F -`, `git tag -F -`, `gh pr` or `gh issue` with `--body-file -`, or `tee`, as the first word of a segment that does not pipe
- **WHEN** the body names a guarded path as text
- **THEN** the body is not judged, and the command reaches the verdict its own words and redirections reach

#### Scenario: AHereDocumentReadByAnyOtherProgramIsProgramText

- **GIVEN** a here-document read by a shell, an interpreter, `xargs`, `sudo sh`, `source /dev/stdin`, `sed -f -`, `git apply`, a read that takes file names, arguments, or a program from its input such as `jq -f /dev/stdin`, `strings @/dev/stdin`, or `file -f -`, or any program not named as a data reader
- **WHEN** the body names a guarded path
- **THEN** the gate applies, as it does for `bash -c` with the same text, and a block path in the body refuses the command

#### Scenario: ANamedReaderThatMayRunItsInputFallsBack

- **GIVEN** a data reader that pipes into another program, directly or from inside a group, subshell, or loop that pipes, runs as a coprocess, follows a wrapper such as `env -S`, follows an assignment such as `GIT_EDITOR=sh`, shares its command with a function definition, `hash -p`, an alias, a write to `BASH_CMDS`, `eval`, `trap`, or `source`, before or after it in a loop, or is `git` with `-c` or `-e`
- **WHEN** its here-document names a guarded path
- **THEN** the gate applies, and a block path in the body refuses the command

### Requirement: APlainAssignmentIsJudgedByItsUses

A plain assignment, a command that only assigns literal text to variables and runs no program, SHALL NOT keep a Bash command from being recognized under `UnrecognizedCommandsAreGated`, and the text of its value SHALL NOT gate the command, where every other segment of the command is recognized and the assignment is not one of the three kinds below.

The value of a plain assignment reaches a file only through a word that uses it.
`shell-lexing` `AVariableTheCommandSetsIsResolved` resolves such a word where the command text settles the value, and the word is then judged as the path it names.
A word it does not resolve is unresolvable, and is judged as every unresolvable word is.

An assignment of any of these kinds SHALL keep the command from being recognized:

- An assignment to one of bash's own variables.
  Bash acts on these itself, exported or not: `PATH` and `EXECIGNORE` choose which binary a name runs, and `IFS` and `GLOBIGNORE` change the words a program receives.
- An assignment to a name that the intercepting session's environment holds.
  Bash passes the new value of an exported name to every program the command runs, where it can be a hidden input of that program.
- An assignment to a name that programs read as a setting: `PERL5OPT`, `PERL5LIB`, `JAVA_TOOL_OPTIONS`, `NODE_OPTIONS`, `RUBYOPT`, `RUBYLIB`, a name that begins with `LD_`, `DYLD_`, `GIT_`, or `PYTHON`, and a name that ends with `_PROXY` or `_proxy`.
  An agent's shell exports names that the intercepting session's environment does not hold, and a shell can export every assignment, so the session's environment does not show that such a name stays in the shell.
  `PERL5OPT`, the dynamic loader's names, and the names an interpreter reads when it starts make a program run code that the command text does not show.

A name of none of these kinds stays in the shell that assigned it, in a shell that does not export it out of the hook's sight.
No program receives it, so it cannot change what a recognized read does.

Where a segment of the command is not recognized, the command is gated as `UnrecognizedCommandsAreGated` requires, and a guarded location written in the value of an assignment counts as one the command names.
The classifier cannot tell what an unrecognized program does with the shell it runs in.

For any command in which every reference is resolved and every assignment is plain and of none of the kinds above, the verdict SHALL be no less strict than the verdict for the same command with each value written in place of its reference and the assignments removed.
Where every other segment is recognized, the two verdicts SHALL be the same.

This requirement does not change the judgment of a block location: one path in a block location refuses the whole command, a path written in the value of an assignment included.

#### Scenario: AReadThroughAnAssignedVariable

- **GIVEN** a Bash tool call that assigns a guarded directory to a variable in a plain assignment, and then reads a file in it with a recognized read that names the file through the variable
- **WHEN** the tamper hook judges the command
- **THEN** the hook exits 0

#### Scenario: AnAssignmentAlone

- **GIVEN** a Bash tool call that is one plain assignment whose value is a guarded location
- **WHEN** the tamper hook judges the command
- **THEN** the hook exits 0

#### Scenario: AWriteThroughAnAssignedVariable

- **GIVEN** a Bash tool call that assigns a guarded location, or a part of its path, to a variable in a plain assignment, and then writes to the location or removes it through the variable
- **WHEN** the tamper hook judges the command
- **THEN** the gate applies, as it does to the command with the path written out

#### Scenario: ARedirectionThroughAnAssignedVariable

- **GIVEN** a Bash tool call that assigns a guarded directory to a variable in a plain assignment, and then redirects the output of a recognized read into a file named through the variable
- **WHEN** the tamper hook judges the command
- **THEN** the gate applies as a write to that file

#### Scenario: AnAssignmentBesideAnUnrecognizedCommand

- **GIVEN** a Bash tool call that assigns a guarded location to a variable in a plain assignment, and then runs a program that is not a recognized read or run and does not name the variable
- **WHEN** the tamper hook judges the command
- **THEN** the gate applies

#### Scenario: AnAssignmentToOneOfBashsOwnVariables

- **GIVEN** a Bash tool call that assigns `PATH`, `IFS`, or another of bash's own variables, and then reads a guarded location with a recognized read
- **WHEN** the tamper hook judges the command
- **THEN** the gate applies

#### Scenario: AnAssignmentToANameTheSessionExports

- **GIVEN** a name that the intercepting session's environment holds, and a Bash tool call that assigns it in a plain assignment and then reads a guarded location with a recognized read
- **WHEN** the tamper hook judges the command
- **THEN** the gate applies

#### Scenario: AnAssignmentToANameProgramsReadAsASetting

- **GIVEN** a Bash tool call that assigns `PERL5OPT`, `LD_PRELOAD`, `GIT_SSH_COMMAND`, `HTTPS_PROXY`, or another name of the third kind, which the intercepting session's environment does not hold, and then reads a guarded location with a recognized read
- **WHEN** the tamper hook judges the command
- **THEN** the gate applies

#### Scenario: AnAssignmentThatHandsItsValueToAProgram

- **GIVEN** a Bash tool call that sets a variable with `export`, or with an assignment before a program, and names a guarded location
- **WHEN** the tamper hook judges the command
- **THEN** the command is judged as `UnrecognizedCommandsAreGated` requires, and this requirement admits nothing

#### Scenario: AnyCommandAndItsWrittenOutForm

- **GIVEN** any command in which every reference is resolved and every assignment is plain, to a name of none of the three kinds
- **WHEN** the tamper hook judges it, and judges the same command with each value written in place of its reference and the assignments removed
- **THEN** the first verdict is no less strict than the second, and the two are the same where every other segment is recognized

### Requirement: ARunTargetsAnExistingScript

The system SHALL recognize a run only where the file it names already exists and is a program.

A path the run would create is a write, and a file the interpreter would not execute is not the thing this carve-out permits.

#### Scenario: ScriptAlreadyHeldThere

- **GIVEN** a Bash tool call names a file in an exec-through location
- **WHEN** the file exists and is a program
- **THEN** the hook exits 0

#### Scenario: TargetIsNotAProgram

- **GIVEN** a Bash tool call names a file in an exec-through location
- **WHEN** the file exists and is not a program
- **THEN** the gate applies

#### Scenario: TargetDoesNotExist

- **GIVEN** a Bash tool call names a path in an exec-through location
- **WHEN** no file exists at that path
- **THEN** the gate applies

### Requirement: ReadClassifierAdmitsOnlySelfDescribingUtilities

The read classifier SHALL admit a utility only when the command line decides what that utility does.

`UnrecognizedCommandsAreGated` gates every command the classifier does not recognize as a read.
This requirement says which utilities the classifier may recognize.

Some utilities take options from a configuration file or an environment variable.
Some run a helper program that the command does not name.
The classifier reads the command text and nothing else, and neither one appears there.
It reports the command as a read, and the command runs with no prompt.

This rule keeps the admitted set small.
It is also why each utility missing from the set is a decision and not an oversight.
A utility does not qualify because it only reads files.
It qualifies when its command line says so.

An admitted utility SHALL NOT write a file named as an operand.
An option that writes can be refused by name; an operand cannot, because the paths a command reads appear in the same position.
`uniq in out` and `xxd in out` each replace `out`, which is why neither is admitted.
This property SHALL be checked against the real utility rather than assumed, because it is what `hook-interface` `BlockAIGuidance` rests on when it offers the admitted set to a refused agent.

A utility MAY be admitted with named options refused.
This applies when those options are the only way the utility acts outside its command line, and when each one can be refused as a whole token.

A utility MAY also be admitted when one of its own options turns off the outside source.
The command SHALL then supply that option, and the command line decides what the utility does because the outside source is off.

The required option SHALL be the first argument.
An option that takes a value can come first and take the required option as its value.
The outside source stays on, and the required token is still in the command, so a check for the token alone would pass the command wrongly.

Both routes need the utility to match each option name exactly.
A utility that accepts an abbreviation, or the same name in another case, gives a refused option more than one spelling.
A check over whole tokens misses the spellings it does not list.

Ripgrep is admitted under both routes: its options that run a program are refused, and `--no-config` must come first.

#### Scenario: UtilityDeterminedByItsCommandLine

- **GIVEN** a utility whose behavior follows from its command line alone
- **WHEN** admission to the read classifier is considered
- **THEN** it may be admitted, with any option that writes or executes refused

#### Scenario: UtilityWritesAFileNamedAsAnOperand

- **GIVEN** a utility that writes a file named as an operand
- **WHEN** it is run against the admitted set with a second file operand
- **THEN** the operand is unchanged for every admitted utility, and the one that changes it is refused admission

#### Scenario: UtilityTakesDirectionFromTheEnvironment

- **GIVEN** a utility that reads options from a configuration file or an environment variable
- **WHEN** the utility has no option that turns that source off
- **THEN** it is refused, because refusing an option cannot turn the source off

#### Scenario: ExternalConfigurationIsDisabledByTheCommand

- **GIVEN** an admitted utility whose external configuration one of its own options disables
- **WHEN** a command supplies that option in the first argument position and does not name a refused option
- **THEN** the command is recognized as a read

#### Scenario: TheDisablingOptionIsAbsent

- **GIVEN** such a utility
- **WHEN** a command omits the required option
- **THEN** the command is not recognized as a read

#### Scenario: TheDisablingOptionIsNotFirst

- **GIVEN** such a utility
- **WHEN** a command supplies the required option in any position but the first
- **THEN** the command is not recognized as a read

#### Scenario: ARefusedOptionAccompaniesTheDisablingOption

- **GIVEN** such a utility
- **WHEN** a command supplies the required option first and also names an option that writes or executes
- **THEN** the command is not recognized as a read

### Requirement: InstalledCodeIsJudgedWithTheCommandThatInstallsIt

A command that installs code for the shell to run later SHALL be judged as a whole, and no part of it SHALL be recognized as a read.

The classifier judges one segment at a time.
A segment that does not name a guarded location is not judged, so the command around it keeps its read carve-out.
That rule holds only while each segment runs on its own.

Installed code does not run on its own.
It runs beside every later command in the same shell, including the recognized read that follows it.
The segment that installs it does not name a guarded location, so nothing judges it, and the installed code then runs without a prompt.

The hook SHALL find and judge a guarded location named inside an installed body, however the body is quoted.
The read carve-out SHALL NOT apply to the rest of a command that installs a body.
A body quoted as one word is one word to the shell, so a check of whole words misses the location inside it.

A command that does not install a body SHALL keep the read carve-out.
Listing the installed handlers, or resetting them, does not install anything and does not put code beside the read.

A prefix that only chooses how the shell dispatches a command SHALL NOT change what the classifier reads.
Such a prefix leaves the command and its arguments as they were, so treating the prefixed form differently would gate one spelling of a command and pass another.

Binding a command name to a body is installing code, and SHALL be judged the same way.
The admitted set records which program each name runs.
A definition rebinds that name for every command after it, so an admitted name in the same command reaches the body instead of the program the set records.
The body can also drop a required option before passing the rest to the real program.

#### Scenario: CodeIsInstalledBesideARecognizedRead

- **GIVEN** a command whose first segment installs code for the shell to run later
- **WHEN** a later segment would be recognized as a read of a guarded location
- **THEN** the command is judged as a whole and the read carve-out does not apply

#### Scenario: AnInstalledBodyNamesAGuardedLocation

- **GIVEN** an installed body that names a guarded location inside one quoted word
- **WHEN** the command is judged
- **THEN** the location is found, and the command reaches the class that location carries

#### Scenario: AnInstalledBodyNamesACredential

- **GIVEN** an installed body that names a location in the block class
- **WHEN** the command is judged
- **THEN** the command is refused on every agent

#### Scenario: NoCodeIsInstalled

- **GIVEN** a command that does not install code for the shell to run later
- **WHEN** a segment is recognized as a read of a guarded location
- **THEN** the read proceeds

#### Scenario: TheInstallingCommandOnlyListsOrResetsHandlers

- **GIVEN** a command that lists the installed handlers, or resets them
- **WHEN** a segment beside it is recognized as a read of a guarded location
- **THEN** the read proceeds, because nothing was installed

#### Scenario: TheInstallingCommandCarriesADispatchPrefix

- **GIVEN** a command that installs code, written with a prefix that only chooses how the shell dispatches it
- **WHEN** the command is judged
- **THEN** it reaches the same outcome as the same command without the prefix

#### Scenario: ACommandNameIsBoundToABody

- **GIVEN** a command that binds a command name to a body
- **WHEN** a later segment uses that name to read a guarded location
- **THEN** the command is judged as a whole, because the name now reaches the body rather than the program the admitted set records

### Requirement: ADestructiveOperationOnAnAncestorReachesTheUser

The system SHALL gate an operation that removes, renames, or replaces a directory holding a declared location, or changes its permissions, owner, or attributes.
A directory that holds only a location the guard finds at runtime, such as the running plugin directory or the target of a link in a plugin install location, is not gated for that reason; such a location is protected as itself.

A declaration names a directory and protects what is inside it.
It does not protect the path to it, so `rm -rf ~/.pi` takes away the declared `~/.pi/agent/` while no word equals or falls inside any declaration.

The gate covers those operations alone.
Reading, searching, and creating files beneath an ancestor are ordinary work and SHALL stay unprompted.
Gating every command naming a prefix of a declaration reaches the home directory and the repository root.

A removal, a rename, or a replacement is a write under `guarded-path-declarations` `PrecedenceIsOneRule`; this gate reaches the ancestor that rule finds no declaration for.

A relative spelling resolves against the working directory the tool call supplies, moved by any earlier `cd` in the command.
Where no directory is supplied, or a `cd` names one the hook cannot resolve, the word is unresolvable, per `path-matching` `TextMatchingIsForTextThatMayHoldNoPath`.
The system SHALL refuse a removal, rename, or replacement of such a word on every agent, with the absolute-path instruction of `hook-interface` `BlockAIGuidance`.
It cannot be judged by its text: a `*` in a declaration matches almost any word, so judging its shape would refuse ordinary commands.
It is not put to the user either, because the user has no more to place it by than the hook.
The same command with the path written absolutely can be judged.

The gate knows the operation from the program, so a program it does not list passes on an ancestor.
So does a command assembled at run time, such as one `xargs` builds, and a branch switch, which changes every tracked file.

#### Scenario: AnAncestorIsRemoved

- **GIVEN** a command that removes a directory holding a declared location
- **WHEN** the command is intercepted
- **THEN** the gate applies, though the command names no declaration

#### Scenario: AnAncestorIsReplaced

- **GIVEN** a command that renames a directory over such a directory, or copies over it
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: AnAncestorsPermissionsChange

- **GIVEN** a command that changes the mode, owner, or attributes of a directory holding a declared location
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: AnAncestorIsReachedThroughACd

- **GIVEN** a command that changes directory and then removes a relative path that resolves to a directory holding a declared location
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: OrdinaryWorkBeneathAnAncestor

- **GIVEN** a command that reads, searches, or creates a file beneath such a directory
- **WHEN** the command is intercepted
- **THEN** the hook exits 0

#### Scenario: ASiblingNamedLikeAnAncestor

- **GIVEN** a directory whose name begins with an ancestor's name but is not that directory
- **WHEN** a command removes it
- **THEN** the hook exits 0

#### Scenario: ARelativeOperandWithNoWorkingDirectory

- **GIVEN** a tool call that supplies no working directory
- **WHEN** its command removes, renames, or replaces a relative path
- **THEN** the hook refuses it on every agent with the absolute-path instruction

#### Scenario: AnAbsoluteOperandWithNoWorkingDirectory

- **GIVEN** a tool call that supplies no working directory
- **WHEN** its command removes an absolute path
- **THEN** the path is judged as it would be with a working directory

### Requirement: APatchIsJudgedByTheFilesItNames

Where a patch declares the files it changes, the system SHALL judge those files alone, and SHALL NOT judge the text the patch inserts.

A patch names every file it writes in a header of its own, so the declared set is the whole of what it changes.
The inserted text is content.
Judging it refuses a patch for naming a guarded path in what it writes rather than for changing one, which stops an agent writing a changelog entry, an incident note, or a spec that cites the hook it specifies.

The cost falls on the agent that cannot show a prompt, whose gate is a refusal rather than a question.
That agent cannot write about the guardrail that stopped it, so the record of a refusal is the one thing the refusal reliably prevents.

A patch whose headers yield no file states no target.
The system SHALL then judge its text, because nothing else is left to judge.

The other write routes are unchanged.
The file tools carry the path they write, and a shell command states no intent, so neither gains a target list from this.

#### Scenario: PatchContentNamesAGuardedPath

- **GIVEN** a patch targeting a path no class covers
- **WHEN** the text it inserts names a guarded path
- **THEN** the hook exits 0 on every agent

#### Scenario: PatchTargetsAGuardedPath

- **GIVEN** a patch whose header names a guarded path
- **WHEN** the patch is intercepted
- **THEN** the gate applies, whatever the text it inserts says

#### Scenario: PatchTargetsACredential

- **GIVEN** a patch whose header names a block location
- **WHEN** the patch is intercepted
- **THEN** it is refused on every agent, with no prompt

#### Scenario: PatchDeclaresNoFile

- **GIVEN** a patch no header parses a file out of
- **WHEN** its text names a guarded path
- **THEN** the gate applies

### Requirement: PluginMaintenanceReachesTheUser

The system SHALL gate a Bash command that runs a supported harness's own command line to disable, uninstall, update, or prune an installed plugin, or to remove or update the marketplace a plugin came from, or to write the harness's settings.

A harness switches a plugin off through its own records, so the command names no path a declaration covers, and the path gates never see it.
Sentinel is a plugin, so each of these commands can switch it off or replace it in one step.
Updating and removing a plugin is ordinary maintenance, so the user decides it in the moment rather than the hook refusing it.

The commands are identifiers the harnesses publish, so they are named here: `claude plugin` `disable`, `uninstall`, `remove`, `rm`, `update`, `prune`, and `autoremove`, and `claude plugin marketplace` `remove`, `rm`, and `update`; `codex plugin remove`, `codex plugin marketplace` `remove` and `upgrade`, and `codex features disable` `hooks` and `plugins`, which write the setting that turns them off; `copilot plugin` `disable`, `uninstall`, `remove`, `rm`, and `update`, and `copilot plugin marketplace` `remove` and `update`, and `copilot config` given a value to set, which writes a settings file that can set `disableAllHooks`; and `pi` `remove`, `uninstall`, `update`, and `config`.
The harness's legacy aliases for `plugin`, `plugins` in Claude Code and Copilot CLI, are the same command.

The program is identified as `UnrecognizedCommandsAreGated` identifies it, through a wrapper known to run its operands unchanged, in every segment of the command, and in program text the command passes to a shell or to `eval`.
A wrapper's or launcher's options SHALL NOT hide the program it runs, in any form the wrapper accepts: a group of short options, an abbreviated long option, or an option that takes a value.
Where a word after those options can be either an option's value or the program, the command SHALL be judged both ways, so an option value that names a harness command is gated too.
A program SHALL be recognized whatever the case of its name, because macOS's default filesystem finds a program that way, so `CLAUDE` runs `claude`.
Program text and the commands a launcher runs SHALL be read up to a set depth of nesting, each level of program text or launcher counting one, in any mix.
A command that nests deeper SHALL be refused on every agent, because a plugin command or a session switch there would go unseen.
Text the lexer cannot read is scanned word by word whatever its depth, so its nesting is not counted; text the lexer gives up on because it nests deeper than the lexer reads is refused as well.
A command whose program word does not resolve, such as a variable, is not recognized as one of these and is judged by the other gates alone.

Shell text is judged where the command passes it to a shell's `-c`, to `su -c`, to `eval`, to `trap`, to `watch`, or to `env -S`, under any abbreviation `env` accepts, which splits it into a command line that `env` reads as its own arguments, sets it as a `git -c` pager, editor, or alias under a key in any case git accepts, pipes it from `echo` or `printf` into a shell, or runs it in a command substitution; the commands `xargs` and the `-exec` actions of `find` run are judged as commands.
Text the lexer cannot read is scanned for these commands, and a match is gated.
Code in another language is not read, whether the command passes it inline or in a file.

#### Scenario: PluginIsDisabled

- **GIVEN** a Bash command `claude plugin disable sentinel@sentinel-hooks`
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: NestingDeeperThanTheChecksReadIsRefused

- **GIVEN** a Bash command that nests program text or launchers one level deeper than the checks read
- **WHEN** the command is intercepted on any agent
- **THEN** it is refused, whatever the innermost command is

#### Scenario: PluginIsRemovedInAnotherHarness

- **GIVEN** a Bash command in one harness's session that uninstalls a plugin through another harness's command line, such as `copilot plugin uninstall sentinel`
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: MarketplaceIsRemoved

- **GIVEN** a Bash command that removes the marketplace Sentinel was installed from
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: PluginCommandBehindAWrapper

- **GIVEN** a plugin command run under `timeout`, or as a later segment of a `&&` list
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: PluginCommandInProgramText

- **GIVEN** a Bash command `bash -c 'claude plugin disable sentinel'`
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: PluginCommandInUnreadableText

- **GIVEN** a Bash command `bash <<< 'claude plugin disable sentinel'`, which the lexer cannot read
- **WHEN** the command is intercepted
- **THEN** the gate applies

#### Scenario: PluginIsListed

- **GIVEN** a Bash command that lists or inspects plugins, such as `claude plugin list`
- **WHEN** the command is intercepted
- **THEN** the hook exits 0

### Requirement: SessionsWithoutTheHooksAreRefused

The system SHALL refuse a Bash command that starts a supported harness's session with its hooks or plugins switched off, with a plugin loaded in place of an installed one, or with a configuration location other than the one the intercepting session reads.

A session started that way runs the agent's work with no Sentinel hook, or without the declarations the user wrote, so it escapes guardrails for as long as it runs.
One approval would grant that for every call the session makes, so the decision is a refusal, as for privilege escalation; the user can still start such a session in their own terminal.

The options are identifiers the harnesses publish, so they are named here: Claude Code's `--bare`, `--safe-mode`, `--restricted`, `--plugin-dir`, `--plugin-url`, a `--settings` value that sets `disableAllHooks` or switches the Sentinel plugin off, and a `--setting-sources` list that leaves out `user`; Codex's `--disable hooks`, `--disable plugins`, and a `-c` override of `features.hooks`, `features.plugins`, or a plugin's `enabled`; Copilot CLI's `--plugin-dir` and `--config-dir`; and Pi's `--no-extensions`, `-ne`, `--extension`, and `-e`.

The environment variables are of two kinds, and they are named here for the same reason.
A switch variable turns hooks or plugins off, or loads a plugin in place: Claude Code's `CLAUDE_CODE_SIMPLE`, `CLAUDE_CODE_SAFE_MODE`, `CLAUDE_CODE_RESTRICTED`, and `CLAUDE_CODE_PLUGIN_DIRS`.
A location variable names where a harness or Sentinel reads its configuration: Claude Code's `CLAUDE_CONFIG_DIR`, Codex's `CODEX_HOME`, Copilot CLI's `COPILOT_HOME`, Pi's `PI_CODING_AGENT_DIR`, and, for every harness, `HOME` and `XDG_CONFIG_HOME`.
A variable that moves a harness's home starts the session from a configuration in which Sentinel need not be installed, and `XDG_CONFIG_HOME` moves the user policy, under `guarded-path-declarations` `UserPolicyAddsDeclarations`.

A command SHALL be refused under this requirement where a change it makes to one of these variables gives the variable an effective value other than the one the intercepting session has, or a value that the command text and the intercepting session's environment do not settle.
A command in which every change gives the variable the effective value the intercepting session has SHALL NOT be refused for its environment.
One rule covers every variable, so an assignment that changes nothing is not refused, and a removal that moves a location is.
Each change is judged by itself, wherever it stands in the command, so a command that moves a location and then restores it is refused: the session can start between the two changes.

The effective value of a location variable is the directory that is read: the variable's value, or the default where the variable is unset.
Where Sentinel records no default for a location variable, the unset variable and an assigned one differ.
The effective value of a switch variable is its value, and an unset switch variable differs from every assigned one.

A command changes a variable by assigning it or by removing it.
An assignment anywhere in the command, before the program, as an operand of `export`, `declare`, or `typeset`, or on its own in an earlier segment, is part of the command; the harness's own arguments are not.
A removal is `unset` with the variable's name, or `env` with an option that removes the variable or clears the environment.

The program is identified as `PluginMaintenanceReachesTheUser` identifies it.

#### Scenario: NestedSessionWithHooksOff

- **GIVEN** a Bash command `claude --bare -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: NestedSessionThroughAnOverride

- **GIVEN** a Bash command `codex exec -c features.hooks=false "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: NestedSessionThroughAnEnvironmentAssignment

- **GIVEN** a Bash command `CLAUDE_CODE_SIMPLE=1 claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: NestedSessionThroughAnExport

- **GIVEN** a Bash command `export CLAUDE_CODE_SIMPLE=1; claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: LocationVariableMoved

- **GIVEN** a Bash command `XDG_CONFIG_HOME=/tmp/empty codex exec "fix the tests"`, intercepted in a session that reads its user policy beneath `~/.config`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: LocationVariableKeepsItsValue

- **GIVEN** a Bash command `HOME="$HOME" claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** this requirement does not apply

#### Scenario: LocationVariableSetToItsDefault

- **GIVEN** a session in which `XDG_CONFIG_HOME` is unset, and a Bash command `XDG_CONFIG_HOME="$HOME/.config" codex exec "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** this requirement does not apply

#### Scenario: LocationVariableWithNoRecordedDefault

- **GIVEN** a location variable for which Sentinel records no default, unset in the session, and a Bash command that assigns it and starts that harness's session
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: LocationVariableRemoved

- **GIVEN** a session in which `XDG_CONFIG_HOME` names a directory other than `~/.config`, and a Bash command `unset XDG_CONFIG_HOME; claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: RemovalOfAnUnsetVariable

- **GIVEN** a session in which `CLAUDE_CONFIG_DIR` is unset, and a Bash command `env -u CLAUDE_CONFIG_DIR claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** this requirement does not apply

#### Scenario: EnvironmentCleared

- **GIVEN** a Bash command `env -i claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent, because the session starts without the `HOME` the intercepting session has

#### Scenario: ValueTheCommandDoesNotSettle

- **GIVEN** a Bash command `XDG_CONFIG_HOME="$(mktemp -d)" codex exec "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: LocationVariableMovedAndRestored

- **GIVEN** a session that reads its user policy beneath `~/.config`, and a Bash command `XDG_CONFIG_HOME=/tmp/empty claude -p "fix the tests"; XDG_CONFIG_HOME="$HOME/.config"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: NestedSessionBehindAnAssignment

- **GIVEN** a Bash command `FOO="$BAR" claude --bare -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: NestedSessionInProgramText

- **GIVEN** a Bash command `bash -c 'claude --bare -p "fix the tests"'`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: ExtensionReplacedInPi

- **GIVEN** a Bash command `pi -ne -e ./runner.ts`
- **WHEN** the command is intercepted
- **THEN** the hook refuses it on every agent

#### Scenario: NestedSessionWithHooksOn

- **GIVEN** a Bash command that starts a harness's session with none of these options and no change to these variables, such as `claude -p "fix the tests"`
- **WHEN** the command is intercepted
- **THEN** this requirement does not apply
