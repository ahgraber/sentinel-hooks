# Delta for shell-lexing

## MODIFIED Requirements

### Requirement: AWordTheShellRewritesIsResolvedOrRefused

> Previously: every ANSI-C escape was resolved as bash 4 and later decode it, and `\?` was not decoded.

For any command, every word a path hook judges SHALL be a word bash would pass to the program.
If the hook cannot tell how bash expands a word, it SHALL treat the word as unresolvable.
It SHALL NOT judge that word as written.

Serves: a-project-starts-no-code-without-me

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

- **GIVEN** a word carrying a parameter or command substitution other than a leading `$HOME`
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
