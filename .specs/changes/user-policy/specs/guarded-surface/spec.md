# Delta for guarded-surface

## ADDED Requirements

### Requirement: UserPolicyIsInTheFloor

The enforcement floor SHALL cover the user policy file and the directory that holds it, at the location `guarded-path-declarations` `UserPolicyAddsDeclarations` names, whether or not the file exists.

Serves: my-policy-cannot-weaken-sentinel, a-broken-policy-file-is-visible

Removing a declaration from the user policy removes a protection the user wrote, so a write to the file is a write to enforcement.
A file created where none exists can fail to load, and every mutating call then asks, so the creation reaches the user too.
No declaration in either policy file takes the user policy out of the floor.

#### Scenario: UserPolicyIsWritten

- **GIVEN** a user policy, and a broad grant over the user's configuration directory
- **WHEN** a tool call writes the user policy
- **THEN** the decision is `Ask`

#### Scenario: UserPolicyIsCreated

- **GIVEN** no file at the user policy's location
- **WHEN** a tool call creates one
- **THEN** the decision is `Ask`

#### Scenario: UserPolicyDirectoryIsRemoved

- **GIVEN** a user policy
- **WHEN** a shell command removes the directory that holds it
- **THEN** the decision is `Ask`

#### Scenario: UserPolicyIsRead

- **GIVEN** a user policy that no block declaration covers
- **WHEN** a tool call reads it
- **THEN** the call proceeds
