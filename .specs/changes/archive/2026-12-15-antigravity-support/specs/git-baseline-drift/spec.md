# Delta for git-baseline-drift

## MODIFIED Requirements

### Requirement: DriftWarning

> Previously: the only agent the requirement excepted was Pi, whose hook runner delivers the warning with the result of the call; `ReadDoesNotQualify` applied to every agent.

Before any call to a tool in the declared `mutating` group, the hook SHALL inject model-visible context describing the HEAD displacement when and only when the current HEAD commit differs from the session baseline.
An agent whose hook runner returns context with the result of the call, as Pi's does, delivers it after that call runs and before the model's next response.
An agent whose hooks reach the model only before a model call, as Antigravity's do, delivers it before each model call while HEAD differs, whatever tool the model calls next.

Serves: guardrails-in-antigravity

Antigravity gives the model no message from a `PreToolUse` answer that allows a call, and runs `PreInvocation` before each model call of a turn.
The hook cannot know which tool the model will call next, so a read can follow the warning.
HEAD that moves after the model chose a call and before that call runs is reported before the next model call, as Pi reports it after the call.

#### Scenario: NoDrift

- **GIVEN** a qualifying tool call is about to execute
- **WHEN** the check stage runs and the current HEAD matches the session baseline
- **THEN** the hook exits 0 with no output

#### Scenario: DriftDetected

- **GIVEN** a qualifying tool call is about to execute
- **WHEN** the check stage runs and the current HEAD differs from the session baseline
- **THEN** the hook exits 0 and writes JSON to stdout injecting model context that includes the abbreviated SHA before and after the move and the current branch name

#### Scenario: ReadDoesNotQualify

- **GIVEN** a session of an agent other than Antigravity, and the current HEAD differs from the session baseline
- **WHEN** the agent makes a call to a tool outside the `mutating` group, such as a read
- **THEN** no drift warning is injected before that call

#### Scenario: DriftBeforeTheNextModelCall

- **GIVEN** an Antigravity session whose HEAD moved after the turn's first model call
- **WHEN** Antigravity runs `PreInvocation` before the turn's next model call
- **THEN** the drift warning reaches the model as a `systemMessage` step, and the baseline stays at the turn's first HEAD
