# Change order

Last reviewed: 2026-12-01 (`user-policy-widening` stubbed)

This file lists the active changes whose order matters, and why.
Refer to a change by its directory name, never by its position in a list.
Update this file when a change is proposed, archived, or reordered.

## Priority

`user-policy` is the next change to apply.
Cut `plugin-v0.1.0` and `pi-v0.1.0` after it.

## Sequence

| Change                              | Starts after                       |
| ----------------------------------- | ---------------------------------- |
| `user-policy`                       | (none)                             |
| `multi-line-command-lexing`         | (none)                             |
| `single-command-rule-engine`        | `multi-line-command-lexing` synced |
| `user-policy-widening`              | `user-policy` synced               |
| `program-semantics-table`           | `user-policy` applied              |
| `recursive-credential-read-refusal` | `program-semantics-table` synced   |
| `script-content-judging`            | `program-semantics-table` synced   |

## Rationale

### `single-command-rule-engine`

- **After `multi-line-command-lexing` (rework):** with the lexer able to read newline commands, this change reads every command through the lexer and drops its quote-splice rewrite.
  In the other order it keeps the rewrite for newline commands, and `multi-line-command-lexing` retires the rewrite afterward.

### `user-policy-widening`

- **After `user-policy` (capability):** this change modifies `guarded-path-declarations` `UserPolicyNeverWeakensAVerdict`, which `user-policy` adds, and uses its policy file and loader.

### `program-semantics-table`

- **After `user-policy` (rework):** `user-policy` splits each harness's `environment` list in `tool-vocabulary.toml` into two lists, and this change moves that harness command table into its program catalog.
  In the other order `user-policy` splits the list inside the catalog this change built.

### `recursive-credential-read-refusal`

- **After `program-semantics-table` (rework):** the catalog holds the recursive readers as rows, so this change adds rows.
  In the other order it adds a fourth per-program table to `bash_commands.py`, and `program-semantics-table` moves that table afterward.

### `script-content-judging`

- **After `program-semantics-table` (capability):** the catalog says which word each interpreter runs as a script.

## Shared requirements

The change that syncs second copies the requirement again from the synced baseline.

- `hook-tampering-blocking`: `UnrecognizedCommandsAreGated`: `multi-line-command-lexing`, `program-semantics-table`.
- `shell-lexing`: `EveryWordHasAKind`: `multi-line-command-lexing`, `program-semantics-table`.

## Shared code

These changes edit the same code and share no requirement.
The change that lands second builds on what the first left.

- The program-reading helpers in `bash_commands.py`: `single-command-rule-engine` and `program-semantics-table`.
  `program-semantics-table` owns the privilege-escalation rule, and `single-command-rule-engine` does not add its own.
- The readers that find a segment's program in `shell_words.py` and `bash_commands.py`: `user-policy`, `multi-line-command-lexing`, and `program-semantics-table`.
  `user-policy` makes each reader skip an assignment whose value holds an expansion; a reader that a later change adds does the same.

## Not scheduled

| Change                          | Starts when                                                                       |
| ------------------------------- | --------------------------------------------------------------------------------- |
| `sensitive-path-word-narrowing` | `program-semantics-table` is archived, and the evidence its proposal names exists |
| `formal-verification`           | the behavior it checks is implemented                                             |

## Independent

- `pi-subagent-enforcement`
- `path-directory-guarding`
- `windows-support`
