# Design: unreachable-user-policy

## Context

`guarded_paths.py` reads the user policy in `_read_user_policy`.
That function returns an empty document on `FileNotFoundError` and on `NotADirectoryError`, and raises `ManifestError` on any other failure.
The operating system raises `FileNotFoundError` for a link whose target is missing, at the file or at a directory above it, and `NotADirectoryError` for a path beneath a regular file.

Three callers reach the function:

- `load_user_policy`, which `with_user_policy` and the session-start check call.
- `_valid_user_block`, which `with_user_policy` calls after a failure, to keep a block table that is valid on its own.
- `block-sensitive-paths.py`, through `with_user_policy`.

Each caller already handles `ManifestError`.
`with_user_policy` turns it into the fault text that `PathPolicy.user_policy_error` carries, and `block-hook-tampering.py` then asks on a call to a mutating tool, or refuses it where the agent honors no prompt.

## Decisions

### Decision: AbsentIsDecidedByWhatIsPresent

**Chosen:** after the open fails with `FileNotFoundError` or `NotADirectoryError`, the loader walks from the policy's location toward the root and stops at the first path for which `os.path.lexists` is true.
The policy is absent when that path is a directory, by `os.path.isdir`, which follows links.
In every other case the loader raises `ManifestError`.
The reason names that path and says either that it is a link whose target is missing, or that it is not a directory.

**Rationale:** the first path that is present is the only one that says why the file was not found.
A directory there means the rest of the path was never created, which is the state of a user who wrote no policy.
A link with no target, or a file, means that something is in the way of a location that a user or a tool set up.
The check runs only after a failed open, so a policy that loads, and a session with no policy, do one extra directory lookup at most.

**Alternatives considered:**

- Test the policy's own path with `os.path.islink`: this finds a link at the file and misses a link at the directory that holds it, which a deployment that links the whole directory produces.
- Treat every `FileNotFoundError` as a failure: this reports a missing policy to every user who wrote none, which `UserPolicyAddsDeclarations` forbids.
- Resolve the path with `Path.resolve(strict=True)` and compare: the error it raises does not say which part of the path is at fault, so the report could not name it.

### Decision: TheResponseIsTheExistingLoadFailure

**Chosen:** a location that cannot be reached raises the same `ManifestError` as a policy that does not parse.
No hook and no report gains a branch for it.

**Rationale:** the user decided on 2026-12-05 that the response is an `Ask` on each call to a mutating tool, and a refusal where the agent honors no prompt.
That is the response `UserPolicyLoadFailureIsReported` already specifies, and one route through the hooks keeps the two failures from diverging.

**Alternatives considered:**

- Report at session start and let calls proceed: Codex and Copilot may not show the report, and the declared locations stay unprotected until the user sees it.
  The user declined this on 2026-12-05.

## Architecture

```text
_read_user_policy(path)
  open(path) ok ............................ parse, as today
  FileNotFoundError / NotADirectoryError
    first present path, from `path` upward
      a directory .......................... {}            (absent, no report)
      a link with no target ................ ManifestError (target is missing)
      anything else ........................ ManifestError (not a directory)
  other OSError, parse error ............... ManifestError, as today

ManifestError -> with_user_policy -> PathPolicy.user_policy_error
                                       -> block-hook-tampering.py: Ask, or refuse
                                       -> block-sensitive-paths.py: notice
              -> session-policy-checks.py: session-start report
```

## Risks

- **A user repairs the link from inside an agent that refuses every mutating call**: the refusal and the report both say to repair the file outside the agent, as they do for a policy that does not parse, and the user guide gives the commands.
- **A link that is replaced between the failed open and the check**: the check reads the state after the failure, so it can report a location that has just become reachable.
  The next tool call loads the policy again, so the wrong answer lasts one call.
- **`_valid_user_block` reads the file a second time after a failure**: for a location that cannot be reached the second read raises the same error, and the function returns no block paths, which is correct because no table can be read.
