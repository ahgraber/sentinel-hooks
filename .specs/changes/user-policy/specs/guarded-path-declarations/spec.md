# Delta for guarded-path-declarations

## ADDED Requirements

### Requirement: UserPolicyAddsDeclarations

Sentinel SHALL read one user policy, the file `sentinel/guarded-paths.toml` in the user's configuration directory, and every declaration in it SHALL apply in every supported harness exactly as a declaration of the same class in the shipped manifest applies.

Serves: my-own-locations-are-protected, my-policy-cannot-weaken-sentinel

The user's configuration directory is the value of `XDG_CONFIG_HOME` where that value is an absolute path, and `~/.config` otherwise.
The location and the form of the file are what a user writes against, so they are named here.

The user policy SHALL hold only guarded declarations and block declarations, each in the shipped manifest's form.
A user policy that holds any other table or key SHALL fail to load.
Ignoring the entry would hide a misspelled table name, and the user would believe a location is protected when it is not.

An absent user policy SHALL have the effect of an empty one and SHALL NOT be reported, because most users write none.

Sentinel SHALL NOT read a policy from a repository or from the working directory.
An agent can create a file there without a prompt, and a cloned repository arrives with files its author wrote.

#### Scenario: UserBlockDeclaration

- **GIVEN** a user policy that declares a file in the block class, and a shipped manifest that does not declare it
- **WHEN** a tool call reads the file in any supported harness
- **THEN** the call is refused, with no prompt

#### Scenario: UserGuardedDeclaration

- **GIVEN** a user policy that declares a directory guarded, and a shipped manifest that does not declare it
- **WHEN** a tool call writes a file beneath the directory, and another reads one
- **THEN** the write asks and the read proceeds

#### Scenario: NoUserPolicy

- **GIVEN** no file at the user policy's location
- **WHEN** a session starts and tool calls are judged
- **THEN** every verdict is the shipped manifest's, and nothing about the user policy is reported

#### Scenario: ConfigurationDirectoryIsSet

- **GIVEN** `XDG_CONFIG_HOME` set to an absolute path, and a user policy beneath that path
- **WHEN** a tool call is judged
- **THEN** the declarations of that file apply

#### Scenario: ConfigurationDirectoryIsNotAbsolute

- **GIVEN** `XDG_CONFIG_HOME` set to a relative path, and a user policy at `~/.config/sentinel/guarded-paths.toml`
- **WHEN** a tool call is judged
- **THEN** the declarations of the file beneath `~/.config` apply

#### Scenario: TableTheUserPolicyMayNotHold

- **GIVEN** a user policy that holds a write-through table
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the table

#### Scenario: PolicyFileInAProject

- **GIVEN** a file named `sentinel/guarded-paths.toml` in the working directory
- **WHEN** a tool call is judged
- **THEN** no declaration of that file applies

### Requirement: UserPolicyNeverWeakensAVerdict

For every path, every operation, and every user policy that loads, the verdict Sentinel reaches with the user policy SHALL be at least as strict as the verdict it reaches without it.

Serves: my-policy-cannot-weaken-sentinel

Strictness is ordered as `PrecedenceIsOneRule` orders it: a refusal over an `Ask`, and an `Ask` over a call that proceeds.
A user declaration is judged with the shipped declarations under that one rule, so a shipped carve-out that lies closer to a path than a user guarded declaration still decides.

A file that could weaken a verdict would make every route to writing it a route around the shipped policy.

#### Scenario: UserGuardedBeneathAShippedBlock

- **GIVEN** a shipped block declaration for a directory, and a user guarded declaration for a file beneath it
- **WHEN** a tool call reads the file
- **THEN** the call is refused

#### Scenario: UserGuardedBeneathAShippedWriteThrough

- **GIVEN** a shipped write-through declaration for a directory, and a user guarded declaration for a directory beneath it
- **WHEN** a tool call writes a file in the user's directory
- **THEN** the decision is `Ask`

#### Scenario: UserGuardedAboveAShippedWriteThrough

- **GIVEN** a user guarded declaration for a directory, and a shipped write-through declaration for a directory beneath it
- **WHEN** a tool call writes a file in the write-through directory
- **THEN** the call proceeds, as it does without the user policy

#### Scenario: UserGuardedAtAShippedCarveOut

- **GIVEN** a user guarded declaration for exactly the location of a shipped exec-through declaration
- **WHEN** a shell command runs a program held there
- **THEN** the verdict is the one reached without the user policy

#### Scenario: UserBlockInsideTheFloor

- **GIVEN** a user block declaration for a file inside the enforcement floor
- **WHEN** a tool call reads the file
- **THEN** the call is refused

### Requirement: UserPolicyLoadFailureIsReported

Where an implementation cannot load a user policy that exists, every shipped declaration SHALL still apply, a call to a tool the implementation gates SHALL reach the user as an `Ask`, refused where the invoking agent honors no prompt, a call to a tool it is registered for but does not gate SHALL proceed, and the failure SHALL be reported where the invoking agent can report it, naming the user policy file.

Serves: a-broken-policy-file-is-visible

A user policy fails to load when it cannot be read, when it does not parse, or when it holds a table, key, or declaration `UserPolicyAddsDeclarations` does not allow.
The declarations it held are then not in force, so the session has lost protections the user wrote.
The prompt is the pressure to repair the file, as `LoadFailureIsReported` gives for the shipped manifest, and the repair is made outside the agent.

Block declarations that are valid SHALL stay in force when another part of the user policy fails validation.

#### Scenario: UnparsableUserPolicy

- **GIVEN** a user policy that does not parse
- **WHEN** a tool call is intercepted
- **THEN** a mutating call asks and a read proceeds, a path the shipped manifest blocks is still refused, and the report names the user policy file

#### Scenario: UnreadableUserPolicy

- **GIVEN** a user policy that exists and that the hook cannot read
- **WHEN** a mutating tool call is intercepted
- **THEN** the decision is `Ask`, and the report names the user policy file

#### Scenario: ValidBlockTableBesideAnInvalidOne

- **GIVEN** a user policy whose block table is valid and whose guarded table holds a record with no path
- **WHEN** a tool call reads a file the block table declares
- **THEN** the call is refused

#### Scenario: BrokenUserPolicyOnAnAgentThatCannotPrompt

- **GIVEN** a user policy that does not parse
- **WHEN** a mutating tool call is intercepted on an agent that honors no prompt
- **THEN** the call is refused, and the reason names the load failure

### Requirement: GlobForms

A declaration MAY carry `*` in any segment, including the last; it SHALL match any run of characters within that one path segment, including none, and SHALL NOT match a `/`.
A declaration MAY carry one segment that is exactly `**`, before its last segment; that segment SHALL match any number of whole path segments, including none.
No other glob form SHALL be recognized, and a trailing `/` SHALL declare the directory and everything beneath it.
A declaration that carries `**` inside a segment, more than once, as its last segment, or under the working-directory anchor SHALL fail to load.
A directory beneath a `**` segment SHALL count as a directory that holds the declared location only where its last names are the first names the declaration fixes after the `**`.

Serves: a-project-starts-no-code-without-me, my-own-locations-are-protected

A glob in the last segment narrows a declaration to files of one shape directly within a directory.
A directory entry already covers its subtree.
A `**` segment says what a directory entry cannot: one file or directory name at every depth beneath a location, such as `{repo}/**/AGENTS.md`, which a harness loads from whichever directory a session starts in.
A broad name pattern for a credential stays the name heuristic's job in `sensitive-path-blocking`.
Two forms, each a whole rule, keep the question of what a declaration matches answerable by reading it.

Under `PrecedenceIsOneRule`, the distance from a `**` declaration is measured from the deepest location it names at or above the path.

The last sentence of the requirement bounds `hook-tampering-blocking` `ADestructiveOperationOnAnAncestorReachesTheUser`.
With `{repo}/**/.pi/extensions/`, a directory named `.pi` holds a declared location, and a directory named `dist` does not, although a file the declaration covers could be inside it.
Without the bound, every removal and every rename of a directory in a checkout asks.
The cost is a limit: a directory that holds a covered file is removed, or moved into place, without a prompt.

#### Scenario: GlobInADirectoryComponent

- **GIVEN** a declaration with `*` in a directory component
- **WHEN** a path substitutes one segment for it
- **THEN** the path is covered

#### Scenario: GlobInTheLastComponent

- **GIVEN** a declaration with `*` in its last component
- **WHEN** a path matches it directly within the directory
- **THEN** the path is covered, and a path nested one directory deeper is not

#### Scenario: GlobWithinASegment

- **GIVEN** a declaration such as `settings*.json`, with `*` inside a segment
- **WHEN** a path fills the `*` with any characters, or with none
- **THEN** the path is covered

#### Scenario: GlobDoesNotSpanSegments

- **GIVEN** a declaration with `*`
- **WHEN** a path would need `*` to span a separator to match
- **THEN** the path is not covered

#### Scenario: DoubleStarMatchesNoDirectory

- **GIVEN** the declaration `~/base/**/notes.md`
- **WHEN** a tool call writes `~/base/notes.md`
- **THEN** the path is covered

#### Scenario: DoubleStarMatchesSeveralDirectories

- **GIVEN** the declaration `~/base/**/notes.md`
- **WHEN** a tool call writes `~/base/one/two/notes.md`
- **THEN** the path is covered, and `~/base/one/other.md` is not

#### Scenario: DoubleStarDirectoryIsMeasuredFromTheClosestMatch

- **GIVEN** a guarded declaration `~/base/**/kept/` and a write-through declaration `~/base/one/`
- **WHEN** a tool call writes `~/base/one/kept/file`
- **THEN** the decision is `Ask`, because the guarded declaration names a directory one segment above the file

#### Scenario: DoubleStarInAnotherPlace

- **GIVEN** a declaration such as `~/base**/file`, `~/**/one/**/file`, `~/base/**`, or `{session}/**/file`
- **WHEN** the policy that holds it is loaded
- **THEN** the load fails, and the reason names the declaration

#### Scenario: DirectoryNamedAfterADoubleStarIsRemoved

- **GIVEN** the declaration `{repo}/**/.pi/extensions/`
- **WHEN** a shell command renames a directory named `.pi` at any depth in a checkout
- **THEN** the decision is `Ask`

#### Scenario: OtherDirectoryBeneathADoubleStarIsRemoved

- **GIVEN** the declaration `{repo}/**/AGENTS.md`
- **WHEN** a shell command renames a directory of a checkout that no declaration names
- **THEN** the call proceeds

## MODIFIED Requirements

### Requirement: SingleDeclarationSource

> Previously: one manifest declared the whole guarded surface, and no user policy existed.

The system SHALL declare the guarded surface in the shipped manifest and the user policy, and in no other place.
The shipped manifest declares one guarded list and the deltas to it: the enforcement floor, the block class, the exec-through class, the write-through class, and the declared exceptions.
The user policy adds to the guarded list and to the block class, under `UserPolicyAddsDeclarations`.

Serves: my-own-locations-are-protected

A change to either file SHALL change the verdict of every enforcement implementation, with no edit to any implementation.
If a declaration could be written in a place one implementation does not read, one platform or one implementation would eventually miss an update.

Neither file SHALL carry anything that exists only to steer how an implementation matches.
A table that exempts an entry from one matcher, or that lists locations a read may proceed under, encodes the implementation rather than the policy, and an operator reading it cannot tell what was decided.

#### Scenario: AddedPathReachesEveryConsumer

- **GIVEN** a path is added to a manifest class
- **WHEN** any enforcement implementation next judges that path
- **THEN** the path is treated as a member of that class, with no edit to the implementation

#### Scenario: UserDeclarationReachesEveryConsumer

- **GIVEN** a path is added to a class in the user policy
- **WHEN** any enforcement implementation next judges that path
- **THEN** the path is treated as a member of that class, with no edit to the implementation

#### Scenario: OnlyPolicyTablesExist

- **GIVEN** the manifest
- **WHEN** its tables are enumerated
- **THEN** each is one of the guarded list, the enforcement floor, the block class, the exec-through class, the write-through class, or the exceptions

## REMOVED Requirements

### Requirement: OneGlobForm

Removed because: `GlobForms` replaces it, with the `*` form and its four scenarios unchanged and the `**` segment added.
