# Delta for plugin-distribution

## MODIFIED Requirements

### Requirement: EachSupportedHarnessInstallsSentinel

> Previously: the requirement named Claude Code, Codex, Copilot in VS Code, Copilot CLI, and Pi, and not Antigravity.

The repository SHALL be installable as the Sentinel plugin by Claude Code, Codex, Copilot in VS Code, Copilot CLI, Pi, and Antigravity, each through that harness's own install mechanism, with no step outside it other than installing the programs `session-tool-checks` requires.

Serves: guardrails-in-antigravity

A step outside the harness is a step a user can skip, and a skipped step leaves an agent with no guardrails and no sign of it.
A missing required program is reported at session start, so skipping that step has a sign.

#### Scenario: ClaudeCodeInstall

- **GIVEN** the repository added as a Claude Code marketplace
- **WHEN** the user installs Sentinel from it
- **THEN** Claude Code installs the plugin and lists its hooks

#### Scenario: CodexInstall

- **GIVEN** the repository added as a Codex marketplace
- **WHEN** the user installs Sentinel from it
- **THEN** Codex installs the plugin and lists its hooks

#### Scenario: VSCodeInstall

- **GIVEN** the repository added as a VS Code agent plugin marketplace
- **WHEN** the user installs Sentinel from it
- **THEN** VS Code installs the plugin and lists its hooks

#### Scenario: CopilotCliInstall

- **GIVEN** the repository added as a Copilot CLI marketplace
- **WHEN** the user installs Sentinel from it
- **THEN** Copilot CLI installs the plugin and runs its hooks

#### Scenario: PiInstall

- **GIVEN** the repository's git URL
- **WHEN** the user installs it as a Pi package
- **THEN** Pi loads the Sentinel hook runner extension

#### Scenario: AntigravityInstall

- **GIVEN** the command the user guide gives for Antigravity
- **WHEN** the user runs it
- **THEN** Antigravity installs the plugin, lists its hooks, and runs them in the next session

### Requirement: EachHarnessRunsOnlyItsOwnRegistration

> Previously: the requirement had no case for a registration at a location that another harness can read by default.

A harness that installs Sentinel SHALL run the hooks in the registration written for that harness, and SHALL NOT run a hook from a registration the plugin holds for another harness.

Serves: guardrails-in-antigravity

The harnesses name their events and tools differently.
A registration written for one harness matches no tool in another, or matches the wrong tools, and both leave a gap.
Copilot in VS Code and Copilot CLI run one hook runtime with one event vocabulary, so one registration is written for both.
Antigravity reads its registration only from a file at the root of the plugin, a location some harnesses read by default for a plugin in another format.

#### Scenario: OwnRegistrationRuns

- **GIVEN** Sentinel installed in any supported harness
- **WHEN** a session in that harness raises an event its registration names
- **THEN** the hooks that registration declares for the event run, and no hook from another harness's registration runs

#### Scenario: AntigravityRegistrationInAnotherHarness

- **GIVEN** Sentinel installed in a supported harness other than Antigravity
- **WHEN** a session in that harness makes a tool call
- **THEN** no hook from Antigravity's registration runs
