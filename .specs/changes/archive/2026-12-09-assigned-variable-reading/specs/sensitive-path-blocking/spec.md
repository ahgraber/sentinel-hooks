# Delta for sensitive-path-blocking

## ADDED Requirements

### Requirement: APathThroughAnAssignedVariableIsJudgedAsWritten

A Bash command that names a zero-access path through a variable SHALL be refused where `shell-lexing` `AVariableTheCommandSetsIsResolved` resolves the word and the same command with the path written out is refused.

Serves: a-variable-reads-as-its-value

A refusal that a variable undoes depends on how the command spells the path, not on what the command reads or writes.
The hook judges the resolved word, so the path is found whether the variable holds the whole path, a directory above it, or a part of a name.

#### Scenario: TheVariableHoldsTheWholePath

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command assigns a zero-access path to a variable in a plain assignment and reads it with a recognized read command (e.g. `K=/srv/app/.env; cat $K`)
- **THEN** the hook exits 2

#### Scenario: TheVariableHoldsAPartOfTheName

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the path is zero-access only after the value takes the place of the reference (e.g. `A=/srv/app/.e; cat ${A}nv`)
- **THEN** the hook exits 2

#### Scenario: AWriteThroughTheVariable

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command assigns a zero-access path to a variable in a plain assignment and redirects output into it (e.g. `K=/srv/app/.env; echo x > $K`)
- **THEN** the hook exits 2

## MODIFIED Requirements

### Requirement: BashReadBestEffort

> Previously: every word hidden behind a variable was out of scope, the operand of `f=.env; cat "$f"` included.

Bash read blocking is fail-safe but not a boundary: some ways of reading a file need real shell evaluation that command-text parsing cannot do.

Serves: a-variable-reads-as-its-value

The following are OUT OF SCOPE and SHALL NOT be relied upon:

- Interpreters that open the file in code (`python -c`, `node -e`, `perl`, `ruby`)
- Words hidden behind a variable that `shell-lexing` `AVariableTheCommandSetsIsResolved` does not resolve: the command word (`c=cat; $c .env`), and an operand whose variable the command does not set, sets more than once, or sets other than in a plain assignment that bash always runs (`export f=.env; cat "$f"`)
- Wrappers whose child is a nested command string (`bash -c '...'`, `eval`, backticks) or where the secret and the reader land in different pipeline segments (`echo .env | xargs cat`)
- Symlink indirection (`ln -s <secret> link`, then reading `link`)
- A recursive read of a directory holding a secret (`grep -r x ~`, `rg --hidden x ~`, `tar -c ~`, `cp -r ~/.config dest`), which reaches the files beneath the directory without naming them
- A read utility named in another case and run by a program the hooks do not unwrap, one that takes the command it runs as its arguments

For these forms, three other layers are the boundary: the OS sandbox's denies, the network egress allowlist, and `secret-access-blocking`.
The user configures the sandbox and the egress allowlist, and Sentinel neither sets nor checks them, so on an agent whose sandbox does not deny a secret, these forms reach it.

#### Scenario: RecursiveReadOfADeclaredCredential

- **GIVEN** a directory holding a file the block class declares
- **WHEN** a Bash command reads the directory recursively
- **THEN** the hooks do not refuse it
