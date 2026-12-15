# Spec: hook-interface

## Purpose

Hooks run under several agents that read their answers differently, so an answer one agent misreads can let through a call the hook meant to stop.
These requirements cover what a hook receives, how it answers, what a refusal tells the agent, how a failure is handled by the damage it could allow, and how adapters carry and decode those answers.

## Requirements

### Requirement: StdinContract

The system SHALL read a JSON object from stdin containing at minimum `tool_name` (string) and `tool_input` (object).

#### Scenario: WellFormedInput

- **GIVEN** a hook is invoked by Claude Code
- **WHEN** the hook reads stdin
- **THEN** it receives a JSON object with `tool_name` and `tool_input` fields

#### Scenario: MalformedInput

- **GIVEN** a hook is invoked with missing or unparsable JSON on stdin
- **WHEN** the hook attempts to parse input
- **THEN** the hook applies `ErrorHandlingByDamagePotential`: if the hook only handles sensitive tools (`Bash`, `Write`, `Edit`), it exits 2 (fail-closed); if the hook handles read-only tools or all tools, it exits 0 (fail-open)

Note: a hook that handles multiple tool types (e.g., `Bash|Write|Edit` or all tools) cannot determine the tool name from malformed input.
Such hooks SHALL exit 0 on parse failure, since failing closed would block read-only tools.
Hooks that exclusively handle sensitive tools (e.g., `dangerous-bash-blocking` which only handles `Bash`) SHALL exit 2 on parse failure.

### Requirement: ExitCodes

The system SHALL express its outcome as one of four decisions:

- **Allow** — the tool call proceeds, with nothing reported.
- **Warn** — the tool call proceeds, and the reason is made visible.
- **Block** — the tool call is refused.
- **Ask** — the user is prompted to decide.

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

### Requirement: AgentIdentification

The system SHALL determine which agent invoked it.
Every hook SHALL identify the same agent for the same invocation.

Identification SHALL NOT require an addition to each agent's hook registration.
A registration is enforcement configuration, so every entry added to it is another place a rename can silently drop protection.

Hooks are deployed into a directory belonging to the invoking agent, so the invocation path is sufficient wherever it applies.
Two cases it does not cover, and which the same answer SHALL account for:

- **A hook reached through an adapter.**
  One agent dispatches to these scripts from outside its own hook directory.
  It SHALL name itself instead.
- **A payload that identifies its sender.**
  One agent sends a field no other sends.
  Hooks relied on this before identification was shared, and it remains the more direct evidence where it is present.

Where these disagree, the invocation path SHALL decide, because it reflects how the hook was deployed rather than what the caller claimed.

Where the agent cannot be established, the system SHALL treat it as one that supports neither warning nor prompting.
Both degrade safely: a warning becomes silence, and a prompt becomes a refusal.

#### Scenario: AgentCannotBeEstablished

- **GIVEN** a hook reaches a decision that needs a prompt
- **WHEN** the invoking agent cannot be identified
- **THEN** the tool call is refused rather than allowed unprompted

### Requirement: ExplanationContract

Every block or ask response SHALL include an explanation that contains:

1. **What the operation does** — a plain-language description of the matched command's or path's purpose and effect (e.g., "reads your SSH private key into Claude's context", "pipes your AWS credentials to a remote host")
2. **Why it is dangerous or suspicious** — the specific security risk this operation poses (e.g., "a private key in context can be incorporated into a subsequent command or network call without further confirmation", "credential files piped to remote hosts expose authentication material to third parties")

For `ask` responses, the explanation addresses the user only, except where an adapter may refuse the `Ask`: there it also carries the instruction section, per `AskAnAdapterMayRefuse`.

For `block` responses (exit 2), the stderr message SHALL contain two sections:

**Section 1 — Human explanation** (as above): addressed to the user, states what the operation would have done and why it was stopped.

**Section 2 — AI instruction block**: a delimited section addressed to the AI, in whichever of the two forms `BlockAIGuidance` selects for that refusal.

The AI instruction block SHALL begin with the exact delimiter `---` on its own line, followed by `AI INSTRUCTIONS:` on the next line.

The explanation SHALL be written for the user, not for the hook implementer.
It SHALL NOT be a raw regex pattern or an internal rule identifier.
It SHALL name the specific file or command where possible, not a generic category.

#### Scenario: AskExplanation

- **GIVEN** a hook exits 0 with `permissionDecision: "ask"`
- **WHEN** the user reads the dialog reason
- **THEN** they understand (a) what operation Claude is attempting, (b) what specific file or command is involved, and (c) what harm could result if the operation proceeds unchecked (e.g., credentials entering context, data reaching a remote host)

#### Scenario: BlockExplanation

- **GIVEN** a hook exits 2
- **WHEN** the user reads the stderr output
- **THEN** they understand both what the command would have done and why it was stopped, including the specific downstream risk; additionally, the AI receives the instruction `BlockAIGuidance` selects for that refusal

#### Scenario: Allow

- **GIVEN** no blocking or ask condition is matched
- **WHEN** the hook finishes evaluation
- **THEN** the hook exits 0 with no stdout output

#### Scenario: Block

- **GIVEN** a hard-block condition is matched
- **WHEN** the hook finishes evaluation
- **THEN** the hook exits 2 and writes a human-readable reason to stderr

#### Scenario: Ask

- **GIVEN** a confirmation-required condition is matched
- **WHEN** the hook finishes evaluation
- **THEN** the hook exits 0 and writes the ask JSON to stdout; Claude Code presents a permission dialog to the user

### Requirement: BlockAIGuidance

Every block response (exit 2) SHALL include a structured AI instruction section appended after the human explanation.

The section SHALL take one of three forms, and SHALL NOT combine them.
What the block message offers the agent SHALL decide which form: commands the hook accepts, the restatement of relative paths as absolute paths, or nothing.

A block whose message offers nothing SHALL use the stop form.
It directs the AI to abandon the operation rather than rewrite it, and to give the user what they need to decide whether to run it themselves.

```text
---
AI INSTRUCTIONS:
You have been blocked from performing this operation. Do NOT attempt to find alternative commands, equivalent steps, or workarounds that achieve the same result through a different path.

Stop and report the following to the user immediately:
1. Your current task — what you were working on
2. Your intended step — what you were trying to do and why
3. What was blocked — the specific action blocked and the reason given above
4. How the user can help — describe exactly what command or steps the user could run manually to complete this on your behalf, and explain why they might or might not want to proceed
```

A block whose message names commands the hook accepts SHALL use the retry form.
The hook matched no rule against the operation itself; it refused a command the classifier could not check.
The listed commands are the ones it can check, so forbidding them would contradict the same message, which lists the commands that work and then bars them.

The retry form SHALL state why the call stopped and point to the list by the words that introduce it.

The retry form is shared by every hook that refuses a command its classifier could not check, so it SHALL state nothing that holds for one hook alone.
What a write would need differs by hook: the tamper hook puts a write to its user, and the sensitive-path hook refuses one.
Each hook's own explanation SHALL say what happens to a write.

```text
---
AI INSTRUCTIONS:
The classifier stopped this call because the command does not match any form it can check. Reading this path is allowed with the commands listed above.

If one of the commands listed above under "Recognized reads use" does what you need, run that instead.

If none of them does, stop and report the following to the user:
1. Your current task — what you were working on
2. Your intended step — what you were trying to do and why
3. What was blocked — the specific action blocked and the reason given above
4. How the user can help — describe exactly what command or steps the user could run manually to complete this on your behalf, and explain why they might or might not want to proceed
```

A block whose classifier stopped only on relative paths in a directory the hook cannot determine SHALL use the absolute-path form.
The stop is on the paths, not on what the command does: the same command with every path absolute is one the classifier can judge.
The form SHALL direct the agent to restate every relative path as an absolute path and run the command again.

```text
---
AI INSTRUCTIONS:
This call names a relative path in a directory the hook cannot determine, so it could not check which file the path reaches. Restate every relative path in the command as an absolute path and run the command again; the restated command is checked in full.

If the restated command is refused too, stop and report the following to the user:
1. Your current task — what you were working on
2. Your intended step — what you were trying to do and why
3. What was blocked — the specific action blocked and the reason given above
4. How the user can help — describe exactly what command or steps the user could run manually to complete this on your behalf, and explain why they might or might not want to proceed
```

The four reporting points SHALL be identical in every form.
Each requests the same account of the same stopped call, so any difference between them is drift.

The retry form is no more permissive than the stop form.
Every command the hook accepts reads.
None writes, and none runs a program the command leaves unnamed.
An AI that intended to write therefore reaches the same four-point report by either route.

The absolute-path form is no more permissive than the stop form.
The restated command is judged in full, so a write it makes meets the gate it would have met had the agent written it absolutely the first time.

Where the agent's adapter, rather than the hook, turns an `Ask` into a refusal, the `Ask` SHALL carry the instruction section in its reason.
The hook cannot know whether that adapter will show the prompt, and a refusal the adapter builds from the reason is otherwise a refusal without the section.

#### Scenario: AskAnAdapterMayRefuse

- **GIVEN** a hook reaches `Ask` for an agent whose adapter decides per call whether a prompt can be shown
- **WHEN** the adapter refuses the call, because no prompt can be shown or the user declines it
- **THEN** the reason the AI receives carries the instruction section

#### Scenario: BlockMessageFormat

- **GIVEN** a hook exits 2 with a message naming no command the hook accepts
- **WHEN** the block message is written to stderr
- **THEN** it contains a human explanation section followed by a `---` delimiter, `AI INSTRUCTIONS:` header, a prohibition on workaround-seeking, and the four-point reporting directive

#### Scenario: RetryMessageFormat

- **GIVEN** a hook exits 2 with a message naming commands the hook accepts
- **WHEN** the block message is written to stderr
- **THEN** it contains a human explanation section followed by a `---` delimiter, `AI INSTRUCTIONS:` header, an instruction to run the command again in one of the named forms, and the four-point reporting directive for the case where none serves

#### Scenario: AbsolutePathMessageFormat

- **GIVEN** a hook exits 2 because its classifier stopped only on relative paths in a directory it cannot determine
- **WHEN** the block message is written to stderr
- **THEN** it contains a human explanation section followed by a `---` delimiter, `AI INSTRUCTIONS:` header, an instruction to restate every relative path absolutely and run the command again, and the four-point reporting directive for the case where the restated command is refused

#### Scenario: AIDoesNotSeekWorkaround

- **GIVEN** the AI receives a block response carrying the stop form
- **WHEN** the AI processes the tool result
- **THEN** the instruction directs it not to attempt alternative commands, equivalent operations, or any other substitutes for the blocked action

#### Scenario: AIRunsAnAcceptedCommand

- **GIVEN** the AI receives a block response carrying the retry form
- **WHEN** the AI processes the tool result
- **THEN** it may run the same operation as one of the commands the message named, and is not directed against doing so

#### Scenario: ACredentialBlockUsesTheStopForm

- **GIVEN** a block response for a location in the block class
- **WHEN** the block message is written to stderr
- **THEN** it carries the stop form, whether or not the hook could read the command

#### Scenario: AIReportsToUser

- **GIVEN** the AI receives a block response with an AI instruction section
- **WHEN** the AI presents the block to the user
- **THEN** the instruction directs its response to include: (1) what ongoing task it was performing, (2) what step it intended to take, (3) what was blocked and why, and (4) what the user could do manually and why they might want to

### Requirement: ErrorHandlingByDamagePotential

The system SHALL handle internal errors differently based on the damage potential of the tool being evaluated.

**Sensitive tools** (`Bash`, `Write`, `Edit`, `apply_patch`) — tools that can modify state, destroy data, or transmit information.
On internal error, the hook SHALL reach a decision no more permissive than `Ask`.
An unhandled crash in a hook guarding a destructive tool must not silently allow the operation.

A hook whose subject is a class of path rather than a class of command MAY reach `Ask` rather than `Block`.
Such a hook runs on every call to a sensitive tool, most of which reach nothing it guards, so a fault that recurs would refuse every mutation the agent attempts with no route left for the user to say otherwise.
`Ask` grants nothing the full encoding would not: where the agent cannot show a prompt it degrades to the same refusal.
A hook that refuses a named class of command SHALL reach `Block` on an error judging one call.
When such a hook cannot load the rules it judges by, it SHALL reach `Ask`: that fault recurs on every call it judges, which is the ground on which a path hook reaches `Ask`.

**Read-only tools** (`Read`, `Glob`, `Grep`) — tools that cannot modify state.
On internal error, the hook SHALL reach a `Warn` decision: the tool proceeds and the reason is reported where the agent can report it.
Blocking a read on a hook crash is unnecessarily disruptive.

A hook registered for both SHALL choose the direction by the tool named in the payload rather than by its registration.
Where the payload does not name a tool — it did not parse, or naming the tool was itself the step that failed — the read-only direction applies, because a hook covering reads cannot refuse what it cannot identify.

If any step fails, including the step that identifies the invoking agent, the hook SHALL still reach the decision this requirement assigns to a failure.

This guarantee is conditional.
It holds only for errors the hook reaches and handles.

A failure that prevents the hook from running at all — an interpreter that cannot start, a script that is absent or unreadable — produces an outcome the agent encodes, not the hook.
At least one agent refuses the tool call on any such failure.
The stated fail-open posture therefore does not hold uniformly for startup failures, and SHALL NOT be represented as if it did.

A surface that runs several hooks in one process SHALL treat a hook that ends in an error it did not handle as a hook that gave no answer, and SHALL NOT read it as `Allow`.
Run alone, that hook would have exited with a status its agent refuses or reports; bundled, its failure is the surface's to encode.

#### Scenario: InternalErrorOnSensitiveTool

- **GIVEN** an unhandled error occurs inside the hook
- **WHEN** the tool being evaluated is `Bash`, `Write`, `Edit`, or `apply_patch`
- **THEN** the hook reaches `Ask` or `Block`, never `Allow`

#### Scenario: InternalErrorWhereNoPromptCanBeShown

- **GIVEN** an unhandled error occurs inside a hook judging a sensitive tool
- **WHEN** the invoking agent cannot express `Ask` for that tool
- **THEN** the hook reaches `Block`

#### Scenario: CommandHookCannotLoadItsRules

- **GIVEN** a hook that refuses a named class of command cannot load the rules it judges by
- **WHEN** a call to a sensitive tool it judges is intercepted
- **THEN** the hook reaches `Ask`, degrading to `Block` where the agent cannot express `Ask`

#### Scenario: InternalErrorOnReadOnlyTool

- **GIVEN** an unhandled error occurs inside the hook
- **WHEN** the tool being evaluated is `Read`, `Glob`, or `Grep`
- **THEN** the hook reaches `Warn` (fail-open — the tool proceeds, and the reason is reported where the agent can report it)

#### Scenario: InternalErrorBeforeTheToolIsNamed

- **GIVEN** a hook registered for both sensitive and read-only tools
- **WHEN** it fails before the payload names a tool
- **THEN** it reaches `Warn`

#### Scenario: HookFailsInsideASharedProcess

- **GIVEN** a surface that runs several hooks in one process, and one of them raises an error it does not handle
- **WHEN** a tool call is intercepted
- **THEN** the surface does not allow the call on that hook's account

#### Scenario: HookCannotStart

- **GIVEN** a hook is registered but cannot be executed
- **WHEN** a tool call is intercepted
- **THEN** the outcome is determined by the invoking agent, and may be either allow or deny depending on the agent

### Requirement: NoSideEffects

A hook SHALL NOT, while judging a tool call, modify the state it is judging, spawn background processes, or make network calls.

Reading is unrestricted.
A hook that cannot read its own declarations cannot judge anything, and concealment is not the boundary these hooks defend.

Interpreter-managed derived data, such as a bytecode cache, is not a modification of that state and SHALL NOT be treated as one.
Suppressing it does not defend the guarded surface: the interpreter loads an existing cache entry whether or not the current process is permitted to write one, so a planted entry executes either way, and what prevents that is the directory's write protection at the permission, sandbox, and tamper layers.

This binds a hook at invocation.
It does not bind test or tooling code that imports the same modules outside the tool-call path.
Read as a blanket prohibition on writing to disk, the requirement is applied wherever the mechanism appears rather than where the boundary is at stake, and cost is spent where no protection is bought.

#### Scenario: HookDoesNotAlterWhatItJudges

- **GIVEN** a hook is judging a tool call
- **WHEN** it reaches its decision
- **THEN** the paths and payload it judged are unchanged, and no process or connection outlives it

#### Scenario: InterpreterDerivedData

- **GIVEN** a hook or a test imports a hook module
- **WHEN** the interpreter caches bytecode beside that module
- **THEN** this requirement is not violated

### Requirement: ToolNameFiltering

The system SHALL exit 0 immediately when invoked for a tool name the hook does not handle.

### Requirement: OutcomesAreDecodedInFull

A surface that consumes a hook's outcome SHALL decode the whole encoding that `ExitCodes` defines for the invoking agent, and SHALL NOT infer a decision from the exit status alone.

`Allow` and `Ask` share an exit status, and only the hook's standard output separates them.
A consumer that reads the status alone therefore turns every `Ask` into an `Allow`, which is the one degradation direction `ExitCodes` forbids, and it does so silently: the user is never prompted, and nothing records that a prompt was due.

Where a surface runs more than one hook for a single tool call, it SHALL run every hook rather than stop at the first that does not allow, and it SHALL combine their decisions so that `Block` outranks `Ask` and `Ask` outranks `Allow`.
Stopping early would let an approval of one gate skip the hooks behind it, and a decision that is not the most restrictive of those reached would grant more than some hook allowed.

#### Scenario: AskIsNotReadAsAllow

- **GIVEN** a hook that reaches `Ask` for an agent that can express it
- **WHEN** a consuming surface decodes the outcome
- **THEN** it reaches `Ask`, and does not treat the exit status it shares with `Allow` as an allow

#### Scenario: BlockOutranksAsk

- **GIVEN** one hook reaching `Ask` and another reaching `Block` for the same tool call
- **WHEN** the surface combines them
- **THEN** the tool call is refused

#### Scenario: EveryHookRunsAfterAnAsk

- **GIVEN** a hook that reaches `Ask` for a tool call
- **WHEN** the surface continues through the remaining hooks
- **THEN** each of them judges the same call, and a refusal from any of them still decides it

### Requirement: AdaptedInvocationsCarryTheAgentName

An agent that reaches these hooks through an adapter SHALL name itself to them, and the name it gives SHALL be one the shared implementation recognizes.

`AgentIdentification` resolves an agent from the invocation path, which holds only where the hook runs from that agent's own directory.
An adapter dispatches from outside it, so the path names nothing and the agent falls back to the one that supports neither warning nor prompting.
An unrecognized name degrades the same way as no name at all, so a misspelled or undeclared agent silently loses the prompt it was entitled to and refuses instead.

#### Scenario: AdapterNamesARecognizedAgent

- **GIVEN** a hook invoked through an adapter
- **WHEN** the hook resolves the invoking agent
- **THEN** it resolves the agent the adapter named, and applies that agent's encoding

#### Scenario: AdapterNamesNothingOrSomethingUnknown

- **GIVEN** a hook invoked through an adapter that names no agent, or names one the shared implementation does not recognize
- **WHEN** the hook reaches a decision that needs a prompt
- **THEN** the tool call is refused rather than allowed unprompted
