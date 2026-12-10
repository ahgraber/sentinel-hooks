# Change order

Last reviewed: 2026-12-10 (`trust-store-reads` archived)

This file lists the active changes whose order matters, and why.
Refer to a change by its directory name, never by its position in a list.
Update this file when a change is proposed, archived, or reordered.

## Sequence

| Change                              | Starts after                     |
| ----------------------------------- | -------------------------------- |
| `program-semantics-table`           | (none)                           |
| `recursive-credential-read-refusal` | `program-semantics-table` synced |
| `script-content-judging`            | `program-semantics-table` synced |

## Rationale

### `recursive-credential-read-refusal`

- **After `program-semantics-table` (rework):** the catalog holds the recursive readers as rows, so this change adds rows.
  In the other order it adds a fourth per-program table to `bash_commands.py`, and `program-semantics-table` moves that table afterward.

### `script-content-judging`

- **After `program-semantics-table` (capability):** the catalog says which word each interpreter runs as a script.

## Shared code

These changes edit the same code and share no requirement.
The change that lands second builds on what the first left.

- The program-reading helpers in `bash_commands.py`: `single-command-rule-engine` and `program-semantics-table`.
  `program-semantics-table` owns the privilege-escalation rule, and `single-command-rule-engine` does not add its own.

## Not scheduled

| Change                          | Starts when                                                                       |
| ------------------------------- | --------------------------------------------------------------------------------- |
| `sensitive-path-word-narrowing` | `program-semantics-table` is archived, and the evidence its proposal names exists |
| `formal-verification`           | the behavior it checks is implemented                                             |

## Independent

- `single-command-rule-engine`
- `codex-session-start-errors`
- `pi-subagent-enforcement`
- `path-directory-guarding`
- `windows-support`
- `user-policy-widening`
