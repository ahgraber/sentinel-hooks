# git-baseline-drift

## Purpose

A repository can move under an agent during a session, through a commit, branch switch, or rebase the agent did not make, and the agent then works from a picture of the code that is no longer true.
These requirements cover recording the session's starting point, warning when it moves, and keeping the check out of the agent's way when it fails.

## Requirements

### Requirement: BaselineCapture

At the start of each agent turn, the hook SHALL record the current HEAD commit as the session baseline when the working directory is within a git repository.

#### Scenario: GitRepository

- **GIVEN** a UserPromptSubmit event fires and the session working directory is within a git repository
- **WHEN** the init stage runs
- **THEN** the session baseline is the current HEAD

#### Scenario: NonGitDirectory

- **GIVEN** a UserPromptSubmit event fires and the session working directory is not within a git repository
- **WHEN** the init stage runs
- **THEN** no baseline is recorded, and the hook exits 0 with no output

### Requirement: DriftWarning

Before any call to a tool in the declared `mutating` group, the hook SHALL inject model-visible context describing the HEAD displacement when and only when the current HEAD commit differs from the session baseline.
An agent whose hook runner returns context with the result of the call, as Pi's does, delivers it after that call runs and before the model's next response.
An agent whose hooks reach the model only before a model call, as Antigravity's do, delivers it before each model call while HEAD differs, whatever tool the model calls next.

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

### Requirement: DriftWarningPersistence

The hook SHALL inject a drift warning before each qualifying tool call for as long as the current HEAD differs from the session baseline; the warning SHALL NOT be suppressed after its first occurrence.

#### Scenario: RepeatedWarning

- **GIVEN** the session baseline records HEAD=A and the current HEAD has moved to HEAD=B by an external actor
- **WHEN** two consecutive qualifying tool calls execute without an intervening Bash command
- **THEN** the drift warning is injected before both tool calls

#### Scenario: WarningClearedAfterBash

- **GIVEN** the session baseline records HEAD=A and the current HEAD is HEAD=B
- **WHEN** a Bash command executes (advancing the baseline to B) and a qualifying tool call then executes
- **THEN** no drift warning is injected before the subsequent qualifying tool call

### Requirement: BaselineAdvancement

After any agent-run Bash command completes, the session baseline SHALL reflect the current HEAD commit.

#### Scenario: BashAdvancesBaseline

- **GIVEN** a Bash tool call completes in a session whose working directory is within a git repository
- **WHEN** the update stage runs
- **THEN** the session baseline is the current HEAD

### Requirement: BaselineScoping

The session baseline SHALL be scoped to a single session within a single worktree; baseline state SHALL NOT be shared across different sessions or across different worktrees of the same repository.

#### Scenario: SameSession

- **GIVEN** a single agent session is active
- **WHEN** the init, check, and update stages run within that session
- **THEN** the check and update stages see the baseline that session recorded

#### Scenario: ConcurrentSessions

- **GIVEN** two agent sessions with different session IDs are active in the same worktree simultaneously
- **WHEN** each session's init stage writes its baseline
- **THEN** neither session's baseline is affected by the other's

#### Scenario: ConcurrentWorktrees

- **GIVEN** two git worktrees of the same repository each have an active agent session
- **WHEN** each session's init stage writes its baseline
- **THEN** neither session's baseline is affected by the other's

### Requirement: SessionIdSafety

Whatever characters the session ID holds, the hook SHALL record the session's baseline inside its worktree's git directory.
The hook SHALL NOT create or overwrite any file outside that directory.

#### Scenario: AlphanumericId

- **GIVEN** a session ID consisting only of alphanumeric characters and dashes
- **WHEN** the init stage runs
- **THEN** the baseline is recorded, distinct from every other session's baseline

#### Scenario: SpecialCharId

- **GIVEN** a session ID containing characters outside the alphanumeric-and-dash set
- **WHEN** the init stage runs
- **THEN** the baseline is recorded within the worktree's git directory, and no file outside it is created or overwritten

### Requirement: FailSilent

The hook SHALL exit 0 and emit no output when the working directory is not a git repository, when no baseline is recorded for the session, or when any internal error occurs.

#### Scenario: NonGitDirectory

- **GIVEN** the hook runs and the working directory is not within a git repository
- **WHEN** any stage executes
- **THEN** the hook exits 0 with no stdout or stderr output

#### Scenario: NoBaseline

- **GIVEN** the check or update stage runs and no baseline is recorded for the current session
- **WHEN** the stage executes
- **THEN** the hook exits 0 with no stdout or stderr output

#### Scenario: InternalError

- **GIVEN** an unhandled exception occurs during hook execution
- **WHEN** the exception propagates to the outermost handler
- **THEN** the hook exits 0 with no stdout or stderr output
