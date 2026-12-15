# Delta for hook-interface

## MODIFIED Requirements

### Requirement: ExitCodes

> Previously: the requirement stated the encodings for Claude Code and Copilot, and none for Antigravity.

The system SHALL express its outcome as one of four decisions:

- **Allow** — the tool call proceeds, with nothing reported.
- **Warn** — the tool call proceeds, and the reason is made visible.
- **Block** — the tool call is refused.
- **Ask** — the user is prompted to decide.

Serves: guardrails-in-antigravity

A decision is the shared vocabulary.
Its encoding is not.

Every hook SHALL emit the same encoding for the same decision, tool, and invoking agent.
The explanation it emits SHALL meet `ExplanationContract`.
A hook that encodes its own outcome carries its own copy of the explanation contract and its own view of what each agent understands, and those copies drift.

The system SHALL encode a decision according to the agent that invoked the hook.
The same exit code does not mean the same thing across the agents these hooks serve: one agent treats a non-zero, non-blocking code as "proceed, and show this to the user", and another refuses the tool call on any non-zero exit.
A hook that emits one code for all agents is therefore limited to the codes on which every agent already agrees, which is why `Warn` cannot be expressed today.

Where an agent cannot express `Warn`, the system SHALL degrade it to `Allow`, never to `Block`.
Degrading upward would convert a diagnostic into a refusal, and would refuse every tool call for as long as the condition persisted.

Where an agent cannot express `Ask`, the system SHALL degrade it to `Block`, never to `Allow`.
An ask records that the call must not proceed on the agent's judgment alone; refusing keeps that property where no prompt can be shown.

An agent that accepts the prompt encoding without honoring it SHALL be treated as unable to express `Ask`.
One agent parses the prompt JSON, marks the hook run failed, and lets the tool call proceed.
Emitting the prompt encoding to such an agent converts a gate into an allow, which is the one degradation direction this requirement forbids.

Honoring MAY differ by tool within one agent, so the judgment SHALL be made per tool surface, not per agent alone.
Copilot holds a file edit or a shell command on the prompt and cannot put a file read to the user; the encoding is emitted for the first two and withheld for the third.
Every hook SHALL judge honoring for the tool of the call it answers, so two hooks that reach `Ask` on the same call emit the same encoding.

Under Claude Code the encoding is:

**Allow** — exit 0, no stdout output.
The tool proceeds normally.

**Warn** — exit 1, reason written to stderr.
The tool proceeds and the reason is shown to the user.

**Block** — exit 2, explanation written to stderr.
The tool is hard-blocked with no path to proceeding in the current invocation.

**Ask** — exit 0, JSON written to stdout with `permissionDecision: "ask"`.
Claude Code shows the user a permission dialog (approve once / always allow / deny).
This is the correct mechanism for potentially-dangerous operations where user confirmation is sufficient.

The `ask` JSON output format:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "ask",
    "permissionDecisionReason": "<explanation \u2014 see ExplanationContract>"
  }
}
```

Under Copilot, `Ask` is honored for the tools `[ask] copilot` lists in `tool-vocabulary.toml` (`Bash`, `Write`, `Edit`, and `apply_patch`), as exit 0 with the same `hookSpecificOutput` JSON Claude Code uses; the surface holds the call until the user answers.
For any other tool, `Ask` degrades to `Block`.
Where the surface has no interactive user, the platform itself treats the prompt as a denial, which is the degradation direction this requirement requires.
Established by probe on VS Code 1.141.0 (2026-10-12), and on Copilot CLI 1.0.117 and VS Code 1.147.0 (2026-12-04), where a shell command's ask reached the user under allow-all approvals and the command did not run.

Under Antigravity, every decision is exit 0 with one JSON object on stdout whose `decision` field carries it, and whose `reason` field carries the explanation:

**Allow** — `"allow"`.
The call goes on to Antigravity's other hooks and its own permission settings; the system SHALL NOT answer `"auto_approve"`, which would approve the call past those settings.

**Warn** — degrades to `Allow`, so a hook reaches it with exit 0, as for every agent that cannot express `Warn`.

**Block** — `"deny"`.

**Ask** — `"force_ask"`, for the tools `[ask] antigravity` lists in `tool-vocabulary.toml`; for any other tool, `Ask` degrades to `Block`.
Antigravity's `"ask"` is not emitted: a user's approval of one call for the session answers a later `"ask"` with no question, and `"force_ask"` puts each call to the user.

Antigravity lets a call proceed when a hook exits with a status other than 0, gives no answer within its time limit, prints text that is not JSON, or prints a `decision` it does not know.
So under Antigravity, a hook that reaches no decision for a call, because it cannot start, does not finish, or exits with a status other than 0 or 2, SHALL be encoded as `"deny"`, and the encoded answer SHALL reach Antigravity within the hook's time limit.
A hook reaches every decision under Antigravity with exit 0 or 2, so any other status is a failure, not a `Warn`.
The failed hook may have been the one that refuses the call, so the call is refused rather than put to the user, as Copilot and Pi refuse a call whose hook gave no answer.
Established by probe on `agy` 1.5.28 (2026-12-10), where `"force_ask"` reached the user after a session-wide approval and in the `auto` mode, and refused the call with no user present.

#### Scenario: WarnOnAgentThatSupportsIt

- **GIVEN** a hook reaches a `Warn` decision
- **WHEN** the invoking agent can report a reason without refusing the tool call
- **THEN** the tool call proceeds and the reason is shown to the user

#### Scenario: WarnOnAgentThatDoesNot

- **GIVEN** a hook reaches a `Warn` decision
- **WHEN** the invoking agent has no encoding that both proceeds and reports
- **THEN** the tool call proceeds and nothing is reported

#### Scenario: AskOnAgentThatPrompts

- **GIVEN** a hook reaches an `Ask` decision
- **WHEN** the invoking agent can put a per-call decision to the user
- **THEN** the prompt encoding is emitted, and the tool call proceeds only on the user's approval

#### Scenario: AskOnAgentThatCannotPrompt

- **GIVEN** a hook reaches an `Ask` decision
- **WHEN** the invoking agent has no honored prompt encoding
- **THEN** the tool call is refused with an explanation, exactly as a `Block` would be

#### Scenario: EveryHookJudgesTheToolOfTheCall

- **GIVEN** two hooks that each reach an `Ask` decision on the same shell command
- **WHEN** the invoking agent honors the prompt encoding for the shell tool
- **THEN** both hooks emit the prompt encoding

#### Scenario: AskEncodingWithheldWhereUnhonoured

- **GIVEN** a hook reaches an `Ask` decision
- **WHEN** the invoking agent parses the prompt encoding but lets the tool call proceed on it
- **THEN** the refusal encoding is emitted instead, and the prompt JSON is never written

#### Scenario: BlockUnderAntigravity

- **GIVEN** a hook reaches `Block` on an Antigravity call
- **WHEN** the decision is encoded
- **THEN** Antigravity receives exit 0 with `"decision": "deny"` and the explanation, and the call does not run

#### Scenario: AllowUnderAntigravity

- **GIVEN** every hook reaches `Allow` on an Antigravity call that Antigravity's own permission settings put to the user
- **WHEN** the decisions are encoded
- **THEN** Antigravity receives `"decision": "allow"`, and the user is still asked

#### Scenario: AskUnderAntigravityAfterASessionApproval

- **GIVEN** the user approved an earlier write in this Antigravity session for the rest of the session
- **WHEN** a hook reaches `Ask` on a later write
- **THEN** the user is asked about the later write, and it runs only on the user's approval

#### Scenario: NoDecisionUnderAntigravity

- **GIVEN** a hook that cannot start, or does not finish, on an Antigravity call to a tool it judges
- **WHEN** Antigravity waits for the answer
- **THEN** Antigravity receives `"decision": "deny"` within the hook's time limit, and the call does not run

#### Scenario: CrashUnderAntigravity

- **GIVEN** a hook that ends with exit 1 from an error it did not handle, on an Antigravity call to a tool it judges, whether the tool reads or writes
- **WHEN** Antigravity waits for the answer
- **THEN** Antigravity receives `"decision": "deny"`, and the call does not run
