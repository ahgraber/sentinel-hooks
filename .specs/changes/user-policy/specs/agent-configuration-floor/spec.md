# Delta for agent-configuration-floor

## ADDED Requirements

### Requirement: PolicyLoadFailureDoesNotStopTheReport

Where the shipped manifest or the user policy fails to load, the session-start report SHALL name each file that failed and SHALL still hold every report `SettingsThatDefeatTheHooksAreReported` requires.

Serves: a-broken-policy-file-is-visible

A session whose path policy is broken needs the settings report most: the user is about to repair a guardrail, and a harness setting that turns the hooks off is the other way the session can be unguarded.
The two checks read different files, so a failure in one says nothing about the other.

#### Scenario: ShippedManifestFailsToLoad

- **GIVEN** a shipped manifest that does not parse, and settings of a supported harness that turn off all hooks
- **WHEN** a session starts in another supported harness
- **THEN** the session-start report names the manifest's load failure, and names the harness, the file, and the setting

#### Scenario: UserPolicyFailsToLoad

- **GIVEN** a user policy that does not parse, and settings of a supported harness that turn off all hooks
- **WHEN** a session starts in another supported harness
- **THEN** the session-start report names the user policy's load failure, and names the harness, the file, and the setting

#### Scenario: BothPolicyFilesFailToLoad

- **GIVEN** a shipped manifest and a user policy that both do not parse
- **WHEN** a session starts
- **THEN** the session-start report names each file's load failure
