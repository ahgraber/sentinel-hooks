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

| Surface                             | Matcher                                     | Checks                                                                                                                       |
| ----------------------------------- | ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `sensitive-path-name-heuristic`     | `GuardedLocations`, declarations as written | none beyond a nonempty string                                                                                                |
| `sensitive-path-dotenv-placeholder` | a file-name set, case-folded                | `_PLACEHOLDER_NAME`, as today                                                                                                |
| `sensitive-path-trust-store`        | `GuardedLocations`, declarations as written | no trailing `/`; a `*` only under `/nix/` or `~/.local/state/nix/profiles/`, or in a pattern ending in `/certifi/cacert.pem` |
| `capability-coverage`               | none                                        | none                                                                                                                         |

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

`should_block(path, cwd, *, reading=False)` keeps its keyword, computes the set from the spellings it judges, and passes it through.
It is the only caller that holds both the path and its spellings, and the tests that call it with `reading=True` stay valid.
One helper, `_excused_for_read(read_only, forms)`, computes the set for a read:

- The placeholder surface, where `read_only` is true.
- The trust-store surface, where the trust-store matcher covers every one of `forms` and `user_can_change(forms)` is false, whatever `read_only` is.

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

**Chosen:** `user_can_change(forms)` in `guarded_paths.py` is true where any spelling meets one of these:

- It does not exist, by `os.path.lexists`.
- It holds text the lexer could not resolve.
- `os.access(spelling, os.W_OK)` is true.
- `os.access(<the directory that holds it>, os.W_OK)` is true.
- The hook's effective user owns the spelling itself, by `os.lstat`, or the directory that holds it.
- Its owner cannot be read.

Where the platform has no user IDs, as on Windows, every spelling counts as changeable.

**Rationale:** an in-place edit such as `sed -i` writes a new file and renames it over the old one, which needs write access to the directory and not to the file, so the directory counts.
`os.access` reports the permissions of the user that runs the hook, which is the user that runs the agent's commands.
Write access alone is not enough.
An owner can grant itself write access, so `chmod -R a-w` on a bundle's directory, which the hooks let through, would make a bundle the user owns readable.
And `os.access` answers for the process's sandbox: inside a sandbox it reports a file the user owns outside the writable folders as unwritable.
A probe on 2026-12-09 showed both: `chmod -R a-w <venv>/…/certifi` passes both hooks, and a sandboxed `os.access` reports the user's Homebrew bundle directory as unwritable.
The owner of a file reads the same inside a sandbox.
A spelling that does not exist, or holds `$PWD`, says nothing about the file the command reaches, so the hook cannot show that the file is out of reach.
A probe on 2026-12-06 showed that `export SSL_CERT_FILE=$PWD/.venv/…/certifi/cacert.pem` yields only such spellings; without this rule it would proceed.
The function lives in `guarded_paths.py`, so every hook that asks whether the user can change a path asks it the same way.
`block-leaks` asks it when `program-semantics-table` narrows its exception for a bundle the user can change, and `program-semantics-table`'s trusted program directories and `path-directory-guarding`'s user-changeable `PATH` directories ask the same question.
The user decided the ownership rule on 2026-12-09, a requirement change made during verification.
It refuses the Nix bundles of a single-user Nix install, where the user owns `/nix/store`; NixOS and the macOS installers run Nix as a multi-user install, where root owns it.

**Alternatives considered:**

- Check the file only: `sed -i` succeeds in a writable directory on a file the user cannot write.
- Check write access only: a bundle the user owns and made read-only is readable, and a sandboxed hook reads every file outside its writable folders as unchangeable.
- Check ownership by root alone: permission bits and ACLs also decide who can write, so a root-owned file in a directory the user can write is still in reach.

### Decision: TheTrustStoreExcusalCoversEverySpelling

**Chosen:** `_excused_for_read` adds the trust-store surface only where the trust-store matcher covers every spelling of the path, not only the spelling the extension rule refuses.

**Rationale:** `sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration` lets a read proceed only where every spelling matches a declaration.
A check of each spelling against the extension rule alone lets a declared link reach a file whose name has no `.pem` or `.crt` extension, because no rule refuses that file's spelling.

**Alternatives considered:**

- Excuse each spelling the extension rule refuses where a declaration covers it: the link hole above.

### Decision: TrustStoreWildcardLocations

**Chosen:** a trust-store declaration may hold a `*` under `/nix/`, under `~/.local/state/nix/profiles/`, or in a pattern ending in `/certifi/cacert.pem`.

**Rationale:** the approved list declares `~/.local/state/nix/profiles/*/etc/ssl/certs/ca-bundle.crt`, the hop of a Nix user profile's link chain, and Nix names those profiles (`profile`, `profile-12-link`), so no literal list covers them.
The user can change a file there, so a read proceeds only through the link chain into `/nix/store`, where each hop is declared and none can be changed.
`block-leaks` excuses the path whoever can change it, as it does a `certifi` bundle.
The user decided this on 2026-12-06, a requirement change made during implementation.

**Alternatives considered:**

- Drop the declaration: a read through `~/.nix-profile` stays refused.
- Allow a wildcard in any declaration that ends in a bundle name: it covers paths no tool reads.

### Decision: BlockLeaksExcusesTrustStoresByToken

**Chosen:** `block-leaks.py` loads the shipped manifest with `load_manifest` and builds the trust-store matcher through `Exceptions.from_manifest`.
For each `CRED_PATH_IN_CMD_RE` match, it takes the enclosing token: the word between the nearest whitespace or quote on each side, without a leading prefix that holds no `/` and ends at the first `=` or `@`, and without one `@` after that prefix.
It resolves the token against the payload's `cwd`, and excuses the match where every spelling of the token is covered.
The rule refuses where any match is not excused.
A manifest that fails to load or validate gives no trust-store matcher, so the rule refuses as it does today.

**Rationale:** the regex match ends at the file name, so the matcher needs the whole path.
The prefix rule takes the path from `--cacert=<path>`, `SSL_CERT_FILE=<path>`, `http.sslCAInfo=<path>`, `f=@<path>`, and `-d@<path>`.
A `=` or `@` after a `/` is part of the path, as in `/opt/homebrew/etc/openssl@3/cert.pem`.
Splitting at every `=` or `@` cut that declared path to `3/cert.pem`, so the rule refused it, and cut `/srv/keys@/etc/ssl/cert.pem` to a declared path, so the rule excused a file no declaration covers.
A longer token can only fail to match a declaration, so an error in finding the path refuses the command.
A relative path such as `openssl@3/cert.pem` loses its first directory and is refused.
The user kept `block-leaks`' own extension list on 2026-12-06, so this change excuses trust stores and changes nothing else in the rule.
`block-leaks` excuses a declared trust store whoever can change it: it judges what a command sends to a remote host, not what reaches the agent's context, and `curl --cacert <bundle>` uses the bundle without printing it.
The rule cannot tell a CA option from an upload, so it also excuses `curl -F f=@<bundle>`, `--data-binary @<bundle>`, and `-T <bundle>`.
For a bundle the user can change, an upload to a server that echoes the request puts the bundle's contents in the agent's context, which the user's 2026-12-06 decision on such bundles excludes.
The user accepted this on 2026-12-09, because refusing such a bundle to `block-leaks` would restore the refusal of `curl --cacert <venv bundle>` that this change removes.
The agent must choose to upload the bundle to an echo service before altered contents reach it.
`program-semantics-table` closes the gap: with each word typed by effect, the rule excuses a bundle the user can change only where the word that names it carries `path-load`.

**Alternatives considered:**

- Excuse a bundle the user can change only in a CA option, such as `--cacert`, `SSL_CERT_FILE=`, or `http.sslCAInfo=`: `block-leaks` would keep its own list of program options, which `program-semantics-table` replaces.
- Excuse only a bundle the user cannot change, as a read is: `curl --cacert <venv bundle>` and `--cacert` with a Homebrew bundle are refused again.

The rule's expression matches its boundaries with lookarounds rather than consuming them.
The rule refuses where any match is not excused, so every match must be found; a consumed delimiter hid a second path one space after the first, as in `--cacert <bundle> --key client.pem`.
Whether the expression matches a command at all is unchanged.

### Decision: TheTrustStoreExcusesOnlyTheFileName

**Chosen:** in `block-leaks`, a trust-store declaration excuses only a match of the key-like file name.
A credential directory in the same path is a match of its own, and no declaration excuses it.

**Rationale:** the `certifi` wildcard covers a path at any depth, including under `~/.ssh/`.
`block-sensitive-paths` refuses that path by its credential-directory rule, because the trust-store exception escapes only the extension rule.
This gives `block-leaks` the same shape, so a file the agent cannot read cannot be named to a network command.
The user decided this on 2026-12-06, a requirement change made during implementation.

**Assumption:** every hook that applies the trust-store excusal keeps its own credential-directory rule.
Both hooks do, and `program-semantics-table` and `user-policy-widening` apply the excusal through `block-sensitive-paths`.
A hook that applies the excusal without such a rule would excuse a path in a credential directory.

**Alternatives considered:**

- Excuse the whole path, the credential-directory match included: a network command could upload a file under a bundle's name from `~/.ssh/`.
- Refuse a credential directory inside the trust-store matcher: every consumer is covered by construction, but the matcher needs a third hand-kept copy of the credential-directory list, or a refactor that makes both hooks share one.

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
- **A sandbox denies a write to a file the user owns**: `os.access` reports it unwritable, and ownership still counts it as changeable.
- **A sandbox denies reading a file's owner**: the file counts as changeable, the stricter direction.
- **Tests run as root**: the tests of a file the user cannot change skip where the effective user ID is 0.
- **A test cannot create a file another user owns**: the tests replace `guarded_paths.owner_id` so that root owns the files they create, and one test reads the real owner to show that a read-only file the user owns is refused.
