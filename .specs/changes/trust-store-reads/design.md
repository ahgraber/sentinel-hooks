# Design: trust-store-reads

## Context

`block-sensitive-paths.py` judges a path by its spellings: the path as written, the expanded path, each path its links pass through, and the resolved path (`guarded_paths.spellings`).
`is_zero_access(path, reading=...)` judges one spelling, and `should_block` refuses where any spelling is zero-access.

Exceptions to the path rules are spread across four places today:

| Surface                             | Where it is built                                         | How it matches                                                         | What it excuses                                                        |
| ----------------------------------- | --------------------------------------------------------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| `sensitive-path-name-heuristic`     | `NAME_HEURISTIC_EXCEPTIONS` in `block-sensitive-paths.py` | `GuardedLocations.matches_hop`, with each declaration's links resolved | the name heuristic, on a read and a write, and the suggestive-name ask |
| `sensitive-path-dotenv-placeholder` | `DOTENV_PLACEHOLDERS` in `block-sensitive-paths.py`       | the lowercased file name, in a set                                     | the dotenv rule, on a read                                             |
| `capability-coverage`               | read by the capability assessment only                    | none                                                                   | an agent that does not run a hook                                      |
| package-directory exemption         | `exempt_from_name_heuristic` in `guarded_paths.py`        | a fixed regex, not declared in the manifest                            | the name heuristic                                                     |

`EXCEPTION_SURFACES` in `guarded_paths.py` is a set of names.
Each hook filters the manifest's `exceptions` by name and builds its own matcher.
`_validate_manifest_shape` checks the surface names and the placeholder pattern, and only `PathPolicy.__init__` calls it, so a hook that loads the manifest another way gets unvalidated exceptions.

The caller states which exceptions apply with the `reading` flag.
For the `Read` tool it means "this is a read"; for a Bash word it means "the read classifier admits this segment" (`reading=only_reads`).
`_bash_refusal` also calls `is_zero_access(form, reading=True)` to decide whether a refusal is caused by the command's form alone.

`GuardedLocations` resolves each declaration's own link chain when it is built (`resolve_chain=spellings`), and `matches_hop` matches a path against every hop of that chain.
A probe on 2026-12-06 declared a link and pointed it at another file; `matches_hop` then matched the target.
An identity `resolve_chain` matches the declarations as written.
The same probe showed that `/nix/**/…` and `/nix/store/*-…` declarations, matched as written, cover every hop of the nix-darwin and Nix profile chains on the test machine.

`block-leaks.py` matches `CRED_PATH_IN_CMD_RE` against the command text and refuses an egress command that matches.
It does not load the manifest, and its match covers only the file name after the last `/`.

A user policy adds only guarded and block paths today (`with_user_policy`).
`user-policy-widening` will let it declare exceptions through the table this change adds.

## Decisions

### Decision: OneExceptionTable

**Chosen:** `EXCEPTION_SURFACES` in `guarded_paths.py` becomes a mapping from each surface name to a frozen `Surface`:

- `validate(pattern)`: returns the error for a pattern the surface rejects, or `None`.
- `matcher(patterns)`: returns an object whose `matches_hop(spelling)` is truthy where a declaration covers the spelling.

The surfaces are:

| Surface                             | Matcher                                     | Checks                                                                                    |
| ----------------------------------- | ------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `sensitive-path-name-heuristic`     | `GuardedLocations`, declarations as written | none beyond a nonempty string                                                             |
| `sensitive-path-dotenv-placeholder` | a file-name set, case-folded                | `_PLACEHOLDER_NAME`, as today                                                             |
| `sensitive-path-trust-store`        | `GuardedLocations`, declarations as written | no trailing `/`; a `*` only under `/nix/` or in a pattern ending in `/certifi/cacert.pem` |
| `capability-coverage`               | none                                        | none                                                                                      |

`Exceptions.from_manifest(manifest)` validates every record through its surface, raises `ManifestError` naming the pattern on a failure, and returns the matchers by surface.
`_validate_manifest_shape` delegates the exception records to it, so `PathPolicy` and a direct loader validate the same way.

**Rationale:** each surface's matching rule and checks live in one row, so every hook that loads exceptions matches and validates them the same way.
`user-policy-widening` adds user exceptions by loading them through the same table.
A new surface is one row.

**Alternatives considered:**

- A trust-store matcher and `is_trust_store` function beside the existing exceptions: an independent review on 2026-12-06 found that `block-leaks` would load unvalidated exceptions under it, and that the form-only check in `_bash_refusal` would need a new flag set by hand.
  The user chose the table on 2026-12-06.
- A set of surface names with the matcher still built in each hook: it fixes neither defect.

### Decision: ExceptionsAreMatchedAsWritten

**Chosen:** the name-heuristic and trust-store matchers are `GuardedLocations(patterns, resolve_chain=lambda path: (path,))`.
A spelling matches a declaration only where the spelling itself is covered.

**Rationale:** a declared file can sit where the agent writes, such as a Homebrew bundle or a user's script.
Under resolved declarations, an agent that replaces it with a link to a secret reads the secret under the declaration.
Under declarations as written, the secret's spelling must be declared too.
The user decided this for the trust store, and for the name heuristic so that `user-policy-widening` can let a user declare one, on 2026-12-06.

**Alternatives considered:**

- Resolve the declarations, as the name heuristic does today: the probe showed that a rewritten link excuses its target.

### Decision: TheRulesTakeTheExcusedSurfaces

**Chosen:** `is_zero_access(path, *, excused=frozenset())` replaces the `reading` keyword.
`excused` holds the surfaces whose condition holds for this access.
The dotenv rule escapes where the placeholder surface is in `excused` and covers the spelling.
The extension rule escapes where the trust-store surface is in `excused` and covers the spelling.
The name heuristic is excused by its surface on every access, as today, in `is_named_for_secrets` and `ask_reason`.

`should_block(path, cwd, *, excused=frozenset())` passes the set through.
One helper, `_excused_for_read(read_only, forms)`, computes the set for a read:

- The placeholder surface, where `read_only` is true.
- The trust-store surface, where `user_can_change(forms)` is false, whatever `read_only` is.

The callers pass:

- A write, from any tool: the empty set.
- The `Read` tool: `_excused_for_read(True, spellings)`.
- A Bash read word: `_excused_for_read(bash_commands.read_only(segment), forms)`.
- A Bash write word, and a command the lexer cannot read: the empty set.

A refusal is caused by the command's form alone where the word is refused with its own set and is not refused with `_excused_for_read(True, forms)`.
Only the placeholder surface depends on `read_only`, so only a placeholder refusal can be form-only, and `block_placeholder_form` and its text stay as they are.
A trust-store refusal keeps the stop form.

**Rationale:** each surface's condition is computed in one helper, and every rule reads the same set.
The form-only check needs no edit when a surface is added.
`program-semantics-table` changes only `_excused_for_read` when it adds the condition that the catalog shows a tool only reads a trust store and does not print it.

**Alternatives considered:**

- One boolean keyword per surface: each surface adds a parameter and an edit at every call site, and the review found the form-only call site missed.

### Decision: WhetherTheUserCanChangeTheFile

**Chosen:** `user_can_change(forms)` is true where any spelling meets one of these:

- It does not exist, by `os.path.lexists`.
- It holds text the lexer could not resolve.
- `os.access(spelling, os.W_OK)` is true.
- `os.access(os.path.dirname(spelling), os.W_OK)` is true.

**Rationale:** an in-place edit such as `sed -i` writes a new file and renames it over the old one, which needs write access to the directory and not to the file, so the directory counts.
`os.access` reports the permissions of the user that runs the hook, which is the user that runs the agent's commands.
A spelling that does not exist, or holds `$PWD`, says nothing about the file the command reaches, so the hook cannot show that the file is out of reach.
A probe on 2026-12-06 showed that `export SSL_CERT_FILE=$PWD/.venv/…/certifi/cacert.pem` yields only such spellings; without this rule it would proceed.
`program-semantics-table` uses the same criterion for a trusted program directory.

**Alternatives considered:**

- Check the file only: `sed -i` succeeds in a writable directory on a file the user cannot write.
- Check ownership by root: permission bits and ACLs decide who can write, not the owner.

### Decision: BlockLeaksExcusesTrustStoresByToken

**Chosen:** `block-leaks.py` loads the shipped manifest with `load_manifest` and builds the trust-store matcher through `Exceptions.from_manifest`.
For each `CRED_PATH_IN_CMD_RE` match, it takes the enclosing token: the text between the nearest whitespace, quote, `=`, or `@` on each side.
It resolves the token against the payload's `cwd`, and excuses the match where every spelling of the token is covered.
The rule refuses where any match is not excused.
A manifest that fails to load or validate gives no trust-store matcher, so the rule refuses as it does today.

**Rationale:** the regex match ends at the file name, so the matcher needs the whole path.
The delimiters are the ones the regex already treats as boundaries, and they split `--cacert=<path>`, `SSL_CERT_FILE=<path>`, and `http.sslCAInfo=<path>`.
The user kept `block-leaks`' own extension list on 2026-12-06, so this change excuses trust stores and changes nothing else in the rule.
`block-leaks` excuses a declared trust store whoever can change it: it judges what a command sends to a remote host, not what reaches the agent's context, and `curl --cacert <bundle>` uses the bundle without printing it, which the user's rule for bundles the user can change allows.

## Architecture

```text
guarded-paths.toml ── [[exceptions]] (surface, pattern, reason)
        │
        ▼
guarded_paths.py
  EXCEPTION_SURFACES: name → Surface(validate, matcher)
  Exceptions.from_manifest ── validates each record ── matchers by surface
        │                                   │
        ▼                                   ▼
block-sensitive-paths.py               block-leaks.py
  _excused_for_read(read_only, forms)    egress rule: each CRED_PATH match
    placeholder  ⇐ read_only              → enclosing token → trust-store matcher
    trust store  ⇐ not user_can_change    → excused, or refused as today
  Read tool ── _excused_for_read(True, …)
  Bash read word ── _excused_for_read(read_only(segment), …)
  writes, Bash write word, unreadable ── ∅
  form-only (placeholder only) → block_placeholder_form, unchanged
```

## Risks

- **The refactor changes a placeholder or name-heuristic verdict**: the existing tests for both run before and after the table, and the placeholder refusal text is asserted unchanged.
- **A test patches `NAME_HEURISTIC_EXCEPTIONS`** (`tests/shared/test_guarded_surface.py`): the hook keeps that module attribute as the name-heuristic matcher and reads it through `matches_hop`, so the fixture's patch still applies.
- **A platform's link chain has a hop that is not declared**: the read is refused, as it is without this change.
  The hop test runs on each test machine.
- **The agent runs as root**: every file is changeable, so only a recognized read proceeds.
- **A sandbox denies a write that `os.access` reports as allowed**: the file counts as changeable, the stricter direction.
- **Tests run as root**: the tests of a file the user cannot change skip where the effective user ID is 0.
