# Delta for hook-tampering-blocking

## MODIFIED Requirements

### Requirement: SessionsWithoutTheHooksAreRefused

> Previously: any assignment of a named variable was refused, whatever its value; the removal of a variable was not judged; and `XDG_CONFIG_HOME` was not named.

The system SHALL refuse a Bash command that starts a supported harness's session with its hooks or plugins switched off, with a plugin loaded in place of an installed one, or with a configuration location other than the one the intercepting session reads.

Serves: my-policy-cannot-weaken-sentinel, a-nested-session-keeps-my-configuration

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
