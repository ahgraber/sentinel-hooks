# Change order

Last reviewed: 2026-12-09 (`assigned-variable-reading` archived)

This file lists the active changes whose order matters, and why.
Refer to a change by its directory name, never by its position in a list.
Update this file when a change is proposed, archived, or reordered.

## Sequence

| Change                              | Starts after                     |
| ----------------------------------- | -------------------------------- |
| `program-semantics-table`           | (none)                           |
| `recursive-credential-read-refusal` | `program-semantics-table` synced |
| `script-content-judging`            | `program-semantics-table` synced |
| `user-policy-widening`              | `trust-store-reads` synced       |

## Rationale

### `recursive-credential-read-refusal`

- **After `program-semantics-table` (rework):** the catalog holds the recursive readers as rows, so this change adds rows.
  In the other order it adds a fourth per-program table to `bash_commands.py`, and `program-semantics-table` moves that table afterward.

### `script-content-judging`

- **After `program-semantics-table` (capability):** the catalog says which word each interpreter runs as a script.

### `user-policy-widening`

- **After `trust-store-reads` (capability):** a user exception is loaded and matched through the exception table that `trust-store-reads` adds to `guarded_paths.py`.

## Shared code

These changes edit the same code and share no requirement.
The change that lands second builds on what the first left.

- The program-reading helpers in `bash_commands.py`: `single-command-rule-engine` and `program-semantics-table`.
  `program-semantics-table` owns the privilege-escalation rule, and `single-command-rule-engine` does not add its own.
- The Bash read judgment in `block-sensitive-paths.py` (`_bash_refusal` and the read-form refusal) and the egress path rule in `block-leaks.py`: `trust-store-reads` and `program-semantics-table`.
  `trust-store-reads` lands first, because it is much smaller.
  `program-semantics-table` keeps its trust-store verdicts in its verdict table, and adds to `sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration` the condition that the catalog shows the tool only reads the trust store and does not pass its contents to its output.
  It also narrows the `block-leaks` exception for a trust store the user can change to a word that carries `path-load`: `trust-store-reads` excuses such a bundle in any word, so an upload such as `curl -F f=@<venv bundle>` passes.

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
- `trust-store-reads`
