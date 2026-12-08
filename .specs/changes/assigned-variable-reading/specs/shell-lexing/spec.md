# Delta for shell-lexing

## ADDED Requirements

### Requirement: AVariableTheCommandSetsIsResolved

For any command, a word that holds `$NAME` or `${NAME}` SHALL be resolved, with the value in place of the reference, where the command text settles the value of every such reference in the word, and SHALL be unresolvable where it does not.

Serves: a-variable-reads-as-its-value, a-read-through-a-variable-proceeds

The command text settles the value of `NAME` at a use only where all of these hold:

- The command assigns `NAME` once, in a plain assignment: `NAME=value` in a command that runs no program, whose value is literal text after quote removal and tilde expansion.
- Bash always runs that assignment, and runs it before the use.
  An assignment inside a loop, a conditional, a group, a subshell, or a function, in a pipeline, in the background, or after `&&` or `||` may not run, or may run in another shell.
- Nothing in the command sets or changes a variable in a way the words do not show.
  `eval`, `source`, and a function definition run text the reading does not follow.
  `export`, `declare`, `typeset`, `local`, `readonly`, `unset`, `read`, `mapfile`, `readarray`, `getopts`, `let`, `printf -v`, an arithmetic expression, a loop header, and an expansion that assigns, such as `${NAME:=value}`, each set or change a variable by other rules.
- The command assigns none of bash's own variables, the ones bash itself acts on, such as `IFS`, which changes how bash splits every value.
- The value is not empty, and, where the reference is outside double quotes, the value holds no white space and no pattern character.
  Bash drops, splits, or expands such a value, so the program does not receive it as written.

The use SHALL be an operand or a redirection target.
A reference in command position, in the value of an assignment, or in a here-document body is unresolvable, as is every other form of parameter expansion.

The rule is strict in one direction.
It may leave a variable unresolved that bash would expand to a known value, and such a word is judged as every unresolvable word is.
It SHALL NOT resolve a reference to a value other than the one bash substitutes.

A variable the command does not set names a value only the shell holds.
A command that states the value states what the program receives, so the hook judges that.

#### Scenario: AnAssignedVariableIsResolved

- **GIVEN** `SK=/a/b; cat $SK/c.md`, on one line or with a newline in place of the `;`
- **WHEN** a path hook judges the command
- **THEN** the hook judges the operand `/a/b/c.md`

#### Scenario: ABracedReferenceBesideText

- **GIVEN** `A=/a/.cl; touch ${A}aude/settings.json`
- **WHEN** a path hook judges the command
- **THEN** the hook judges the operand `/a/.claude/settings.json`

#### Scenario: TwoVariablesInOneWord

- **GIVEN** `D=/a; N=.claude; rm -rf "$D/$N"`
- **WHEN** a path hook judges the command
- **THEN** the hook judges the operand `/a/.claude`

#### Scenario: ARedirectionTargetIsResolved

- **GIVEN** `D=/a/b; echo x > $D/out`
- **WHEN** a path hook judges the command
- **THEN** the hook judges the redirection target `/a/b/out`

#### Scenario: AVariableTheCommandDoesNotSet

- **GIVEN** `cat $SK/c.md`, with no assignment of `SK` in the command
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: ANameSetTwice

- **GIVEN** `SK=/a; SK=/b; cat $SK/c.md`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: AnAssignmentBashMayNotRun

- **GIVEN** an assignment after `&&` or `||`, inside a loop, a conditional, a group, a subshell, or a function, in a pipeline, or in the background, and a later word that holds a reference to its name
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: AUseBeforeTheAssignment

- **GIVEN** `cat $SK/c.md; SK=/a`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: AnAssignmentBeforeAProgram

- **GIVEN** `SK=/a cat $SK/c.md`, where bash expands the operand before it makes the assignment
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: AVariableSetOutOfSight

- **GIVEN** a command that holds a plain assignment of `SK`, a later reference to it, and any of `eval`, `source`, a function definition, `export`, `declare`, `unset`, `read`, or `${SK:=/b}`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word that holds the reference as unresolvable

#### Scenario: AnAssignmentToOneOfBashsOwnVariables

- **GIVEN** `IFS=/; SK=/a/b; cat $SK`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: AValueBashSplitsOrExpands

- **GIVEN** `SK='/a b'; cat $SK` or `SK='/a/*'; cat $SK`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: AQuotedReferenceKeepsItsValueWhole

- **GIVEN** `SK='/a b'; cat "$SK/c.md"`
- **WHEN** a path hook judges the command
- **THEN** the hook judges the operand `/a b/c.md`

#### Scenario: AVariableInCommandPosition

- **GIVEN** `c=cat; $c /a/b`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word `$c` as unresolvable

#### Scenario: AnotherFormOfExpansion

- **GIVEN** `SK=/a/b; cat ${SK%/*}/c.md`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: BashPassesTheResolvedWord

- **GIVEN** any command in which a word that holds a reference is resolved
- **WHEN** bash runs it with every program replaced by a recorder
- **THEN** the program receives the word the hook judged

## MODIFIED Requirements

### Requirement: AWordTheShellRewritesIsResolvedOrRefused

> Previously: every parameter substitution other than a leading `$HOME` was unresolvable.

For any command, every word a path hook judges SHALL be a word bash would pass to the program.
If the hook cannot tell how bash expands a word, it SHALL treat the word as unresolvable.
It SHALL NOT judge that word as written.

Serves: a-variable-reads-as-its-value

Bash is the reference shell.
The shell builds the words a program receives after the hook has counted them, and where the two readings differ the program receives something the hook never judged.
`{--output=/tmp/out,FILE}`, `${UNSET:---output=/tmp/out} FILE`, `?-output=/tmp/out FILE`, and `$'\x2d\x2doutput=/tmp/out' FILE` each reach a program as the option the same command is gated for when it is written plainly.

Quoting is resolved, ANSI-C quoting included, because what a quoted word stands for follows from the text.
An ANSI-C escape that bash versions decode differently is the exception: a word that holds one is unresolvable, and a path hook sees the word each version passes.
Bash 3.2, which macOS ships as `/bin/bash`, keeps `\u` and `\U` as written and gives `\c?` another character than bash 4 and later do, so the text does not say what the program receives.
Tilde is resolved against the home the hook runs under, and so is `$HOME` or `${HOME}` at the start of a word, which bash expands to the same directory.
After a command assigns `HOME`, both are unresolvable, because the home the hook runs under is no longer the one bash uses.
Pathname expansion is resolved against each directory the segment may run in, and a pattern matching nothing stays as written, which is what bash does with `nullglob` unset.
If a glob character, such as `*` or `?`, is inside quotes or follows a backslash, the word is unresolvable.
Bash reads that character as itself, but the hook would read it as a pattern.
Quotes around other parts of the word do not stop the expansion.

A reference to a variable whose value the command text settles is resolved, as `AVariableTheCommandSetsIsResolved` states.
Every other substitution, and brace expansion, are unresolvable.
Such a substitution names a value the hook's environment does not hold; a brace expansion states its words in text the hook would have to build for itself.
Unresolvable is not a verdict: each hook decides what an unresolvable word means for the command.

A path hook SHALL still see the paths written inside an unresolvable word.
Otherwise, the syntax that stops the hook from judging a word would also hide the paths in it.

#### Scenario: AQuotedWordIsResolved

- **GIVEN** a word in any quoting form, ANSI-C quoting included
- **WHEN** a path hook judges the command
- **THEN** the hook judges the characters the shell would pass

#### Scenario: AnEscapeThatBashVersionsDecodeDifferentlyIsUnresolvable

- **GIVEN** a word in ANSI-C quoting that holds `\u0041`, which bash 3.2 passes as written and bash 4 and later pass as `A`
- **WHEN** a hook reads the command
- **THEN** the word is unresolvable
- **AND** a path hook sees both the word bash 3.2 passes and the word bash 4 and later pass

#### Scenario: APatternIsResolvedByWhatItMatches

- **GIVEN** a word carrying a pathname pattern that matches entries in the supplied working directory
- **WHEN** a path hook judges the command
- **THEN** the hook judges the matched names in its place

#### Scenario: APatternMatchingNothingStaysAsWritten

- **GIVEN** a word carrying a pathname pattern that matches nothing
- **WHEN** a path hook judges the command
- **THEN** the hook judges the word as written, as a pattern rather than a path

#### Scenario: ASubstitutionIsUnresolvable

- **GIVEN** a word carrying a command substitution, or a parameter substitution other than a leading `$HOME` and a reference whose value the command text settles
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: ALeadingHomeReferenceIsResolved

- **GIVEN** a word beginning with `$HOME` or `${HOME}`, quoted or not
- **WHEN** a path hook judges the command
- **THEN** the hook puts the home it runs under in place of the home reference, as it does for a leading `~`

#### Scenario: AHomeAssignmentUnresolvesLaterHomeWords

- **GIVEN** `HOME=/x; cat ~/a` or `export HOME=/x; cat $HOME/a`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the home-relative word as unresolvable

#### Scenario: APatternQuotedOnlyAroundLiteralTextIsResolved

- **GIVEN** `cat ~/.config/"mcp"*`
- **WHEN** a path hook judges the command
- **THEN** the hook judges the pattern by what it matches, as it judges `cat ~/.config/mcp*`

#### Scenario: AQuotedGlobCharacterIsUnresolvable

- **GIVEN** `cat '*'x*`
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: ABraceExpansionIsUnresolvable

- **GIVEN** a word carrying a brace expansion
- **WHEN** a path hook judges the command
- **THEN** the hook treats the word as unresolvable

#### Scenario: APathInsideAnUnresolvableWordIsStillSeen

- **GIVEN** a path written inside a word that is unresolvable
- **WHEN** a path hook judges the command
- **THEN** the hook sees that path

#### Scenario: BashRunsOnlyWordsTheHookJudged

- **GIVEN** any command whose words are all resolvable
- **WHEN** bash runs it with every program replaced by a recorder
- **THEN** every word a program receives is one a path hook judged for that program
