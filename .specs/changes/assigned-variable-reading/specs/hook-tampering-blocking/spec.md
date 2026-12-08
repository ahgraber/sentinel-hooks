# Delta for hook-tampering-blocking

## ADDED Requirements

### Requirement: APlainAssignmentIsJudgedByItsUses

A plain assignment, a command that only assigns literal text to variables and runs no program, SHALL NOT keep a Bash command from being recognized under `UnrecognizedCommandsAreGated`, and the text of its value SHALL NOT gate the command, where every other segment of the command is recognized and the assignment is not one of the three kinds below.

Serves: a-read-through-a-variable-proceeds, a-variable-reads-as-its-value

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
