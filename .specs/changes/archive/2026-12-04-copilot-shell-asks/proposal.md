# Proposal: copilot-shell-asks

## Intent

On 2026-10-12 the user chose to let Copilot ask on `Bash`, after a live check on VS Code 1.141.0 (`2026-10-13-security-posture-alignment`, design decision on Copilot's escalation surface).
`block-hook-tampering.py` and `block-sensitive-paths.py` judge ask support for the tool of the call.
`block-destructive-ops.py` and `block-leaks.py` judge it with no tool, which under Copilot means every tool, so they refuse each call they would ask about.
A Copilot user is refused `git reset --hard` where a Claude Code or Pi user is asked, against "One policy holds for every agent".

Probes on 2026-12-04 show both Copilot surfaces hold a shell command on a hook's ask: Copilot CLI 1.0.117 in manual and allow-all modes, and VS Code 1.147.0 under manual and allow-all approvals (`evidence/copilot-shell-ask-probes.md`).

The baseline `hook-interface` `ExitCodes` text still recorded the 2026-08-27 observation that the shell tool ignores the ask, which the 2026-10-12 decision superseded.

## User Stories

### Story: copilot-asks-where-other-agents-ask

As a Copilot user, I want Sentinel to ask me before a destructive command with a legitimate use or a call that carries a credential, as it does in Claude Code and Pi, so that I can approve work I intend instead of running it outside the agent.

North star: "One policy holds for every agent"; "Degradation never grants more than the full encoding would."

## Scope

**In scope:**

- `block-destructive-ops.py` and `block-leaks.py` judge ask support for the tool of the call.
- The `ExitCodes` text on Copilot, and a scenario that every hook judges the tool of the call.
- The user guide's statements about which actions Copilot asks about.

**Out of scope:**

- Copilot builds older than VS Code 1.141.0, which the 2026-10-12 decision already accepted.
- A configuration-floor finding for an old VS Code build.
