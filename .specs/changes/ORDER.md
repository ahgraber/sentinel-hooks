# Change order

Last reviewed: 2026-12-11 (`antigravity-support` proposed)

This file lists the active changes whose order matters, and why.
Refer to a change by its directory name, never by its position in a list.
Update this file when a change is proposed, archived, or reordered.

## Sequence

| Change                              | Starts after                                                   |
| ----------------------------------- | -------------------------------------------------------------- |
| `program-semantics-table`           | (none)                                                         |
| `antigravity-support`               | (none)                                                         |
| `go-rewrite`                        | `program-semantics-table` synced, `antigravity-support` synced |
| `recursive-credential-read-refusal` | `go-rewrite` synced                                            |
| `script-content-judging`            | `go-rewrite` synced                                            |
| `user-policy-widening`              | `go-rewrite` synced                                            |
| `single-command-rule-engine`        | `go-rewrite` synced                                            |
| `windows-support`                   | `go-rewrite` synced                                            |
| `codex-session-start-errors`        | `go-rewrite` synced                                            |
| `pi-subagent-enforcement`           | `go-rewrite` synced                                            |

## Rationale

### `go-rewrite`

- **After `program-semantics-table` (capability):** the Go program reads the catalog, the admitted-reads list, and the verdict cases that `program-semantics-table` produces, and ports its argument walker.
  The verdicts recorded for that change are the reference the Go program is held to.
- **After `antigravity-support` (rework):** the user decided on 2026-12-10 that `antigravity-support` is applied in Python first and that `go-rewrite` covers Antigravity.
  The Go program ports the Antigravity adapter with the others; in the other order `go-rewrite` removes the hooks that adapter calls.
- `go-rewrite` also needs the protection `path-directory-guarding` gives a user-owned directory on `PATH`, for the directory that holds the installed program.
  Whether `path-directory-guarding` lands first or becomes part of `go-rewrite` is an open question in the `go-rewrite` proposal, so no gate is recorded.

### Changes after `go-rewrite`

The user decided on 2026-12-09 that every other active change is done in Go.

- **After `go-rewrite` (rework):** each change adds code to the hooks, and `go-rewrite` replaces the hooks.
  In the other order the code is written in Python and written again in Go; the spec text, data files, and verdict cases carry over in either order.
- `single-command-rule-engine`, `script-content-judging`, and `windows-support` also become smaller: one program with one reading of each command replaces the two rule engines, the library reads whole script files, and the Bash, `jq`, and `perl` prerequisites are gone.
- `codex-session-start-errors` shares the session-start check with `go-rewrite`, which changes what that check reports.

### `recursive-credential-read-refusal`

- **After `program-semantics-table`, through `go-rewrite` (rework):** the catalog holds the recursive readers as rows, so this change adds rows.

### `script-content-judging`

- **After `program-semantics-table`, through `go-rewrite` (capability):** the catalog says which word each interpreter runs as a script.

## Shared code

These changes edit the same code and share no requirement.
The change that lands second builds on what the first left.

- The privilege-escalation rule: `program-semantics-table` owns it, and `single-command-rule-engine` does not add its own.

## Not scheduled

| Change                          | Starts when                                                          |
| ------------------------------- | -------------------------------------------------------------------- |
| `sensitive-path-word-narrowing` | `go-rewrite` is archived, and the evidence its proposal names exists |
| `formal-verification`           | the behavior it checks is implemented in Go                          |

## Independent

- `path-directory-guarding`
