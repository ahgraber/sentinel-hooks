# Delta for guarded-path-declarations

## MODIFIED Requirements

### Requirement: UserPolicyAddsDeclarations

> Previously: every location where no file could be found counted as an absent user policy, including a link whose target is missing and a location beneath a file.

Sentinel SHALL read one user policy, the file `sentinel/guarded-paths.toml` in the user's configuration directory, and every declaration in it SHALL apply in every supported harness exactly as a declaration of the same class in the shipped manifest applies.

Serves: a-lost-policy-is-not-silent, no-policy-stays-quiet

The user's configuration directory is the value of `XDG_CONFIG_HOME` where that value is an absolute path, and `~/.config` otherwise.
The location and the form of the file are what a user writes against, so they are named here.

The user policy SHALL hold only guarded declarations and block declarations, each in the shipped manifest's form.
A user policy that holds any other table or key SHALL fail to load.
Ignoring the entry would hide a misspelled table name, and the user would believe a location is protected when it is not.

An absent user policy SHALL have the effect of an empty one and SHALL NOT be reported, because most users write none.
A user policy is absent when nothing is at its location, and each directory on the way to that location either is a directory or does not exist.

A user policy whose location cannot be reached SHALL fail to load, as `UserPolicyLoadFailureIsReported` describes.
A location cannot be reached when the file, or a directory on the way to it, is a link whose target is missing, or when a part of the path that must be a directory is not one.
A link at the location shows that a user set a policy up, so a missing target is a lost policy and not an unwritten one.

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

#### Scenario: NoUserPolicyDirectory

- **GIVEN** a configuration directory that holds no `sentinel` directory
- **WHEN** a session starts and tool calls are judged
- **THEN** every verdict is the shipped manifest's, and nothing about the user policy is reported

#### Scenario: UserPolicyIsALinkToAMissingFile

- **GIVEN** a link at the user policy's location, and no file at the link's target
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason says that the link's target is missing

#### Scenario: UserPolicyDirectoryIsALinkToAMissingDirectory

- **GIVEN** a link in place of the directory that holds the user policy, and no directory at the link's target
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the link

#### Scenario: ConfigurationDirectoryIsALinkToAMissingDirectory

- **GIVEN** a link in place of the user's configuration directory, and no directory at the link's target
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the link

#### Scenario: UserPolicyDirectoryIsAFile

- **GIVEN** a regular file in place of the directory that holds the user policy
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the file that is not a directory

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

### Requirement: UserPolicyLoadFailureIsReported

> Previously: the requirement covered a user policy that exists, and a location that could not be reached was treated as no policy.

Where an implementation cannot load a user policy that is not absent, every shipped declaration SHALL still apply, a call to a tool the implementation gates SHALL reach the user as an `Ask`, refused where the invoking agent honors no prompt, a call to a tool it is registered for but does not gate SHALL proceed, and the failure SHALL be reported where the invoking agent can report it, naming the user policy file.

Serves: a-lost-policy-is-not-silent

A user policy fails to load when its location cannot be reached, when it cannot be read, when it does not parse, or when it holds a table, key, or declaration `UserPolicyAddsDeclarations` does not allow.
`UserPolicyAddsDeclarations` says when a user policy is absent and when its location cannot be reached.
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

#### Scenario: UnreachableUserPolicy

- **GIVEN** a link at the user policy's location, and no file at the link's target
- **WHEN** a session starts and tool calls are intercepted
- **THEN** a mutating call asks and a read proceeds, a path the shipped manifest blocks is still refused, and the report names the user policy file

#### Scenario: UnreachableUserPolicyOnAnAgentThatCannotPrompt

- **GIVEN** a link at the user policy's location, and no file at the link's target
- **WHEN** a mutating tool call is intercepted on an agent that honors no prompt
- **THEN** the call is refused, and the reason names the load failure

#### Scenario: ValidBlockTableBesideAnInvalidOne

- **GIVEN** a user policy whose block table is valid and whose guarded table holds a record with no path
- **WHEN** a tool call reads a file the block table declares
- **THEN** the call is refused

#### Scenario: BrokenUserPolicyOnAnAgentThatCannotPrompt

- **GIVEN** a user policy that does not parse
- **WHEN** a mutating tool call is intercepted on an agent that honors no prompt
- **THEN** the call is refused, and the reason names the load failure
