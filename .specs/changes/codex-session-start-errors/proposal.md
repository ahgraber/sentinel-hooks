# Proposal: codex-session-start-errors

Status: stub.
It has no delta specs, design, or tasks.

## Intent

Sentinel's session check reports an error at the start of a session: a missing `uv`, `jq`, or `perl`, a shipped manifest that does not load, and a user policy that does not load.
It reports each error on standard error with exit status 2.

Codex shows "Hook failed" and the exit status for a session-start hook that exits 1 or 2, and none of the hook's text (probe, codex-cli 0.171.0, 2026-11-30).
Claude Code, Copilot CLI, and Pi show the text.
A Codex user with a policy file that does not load therefore sees no reason at session start.
The first call that changes a file is refused with the file named, so the user learns the reason one step late.

`user-policy` recorded this as a known limit and as a verification override of `agent-configuration-floor` `PolicyLoadFailureDoesNotStopTheReport`.
The user decided on 2026-11-30 that the Codex route for every session-start error is a change of its own.

## User Stories

### Story: codex-tells-me-why-the-session-check-failed

As the operator of four agents, I want Codex to show me the text of each error the session check reports, so that I can repair a missing program or a policy file before I start work, as I can in the other agents.

North star: "One policy holds for every agent"; a report the other agents show is shown in Codex too.

## Scope

**In scope:**

- The route by which the session check's error text reaches a Codex user.
- Each error the session check reports by exit status 2.

**Out of scope:**

- The content of the report, and its exit status on the other agents.
- The warnings the session check reports with exit status 0.

## Open Questions

- Which route Codex gives a session-start hook to show text to the user when a check fails.
