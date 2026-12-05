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
The reason names that path.
It says that the path is a symbolic link whose target is missing where `os.path.exists` is false for it, and that the path is not a directory in every other case, which includes a link to a file.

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

### Decision: EveryDirectoryOnTheWayCounts

**Problem:** a review of the first implementation named two cases the proposal had not decided.
In the first, a user wrote no policy, and the configuration directory or a directory above it is a link whose target is missing, or is a file.
The load fails, so that user gets a prompt on each mutating call.
In the second, the `sentinel` directory is a link to a directory that exists, and the policy file in it is gone.
The policy loads as empty with no report.

**Chosen:** the first case stays a load failure, and the second stays an absent policy.
A link whose target is missing, or a file, counts at every directory on the way to the policy, and not only at the `sentinel` directory.
A link to a directory that exists and holds no policy file does not count.

**Rationale:** the user decided both on 2026-12-05, after a review named each case.
Beyond a link whose target is missing Sentinel cannot tell whether a policy was written, and a silent loss of declarations costs more than prompts on a machine whose configuration directory is already broken.
A link to a directory that exists does not show that a policy file was in it, and a user who links a whole configuration directory and wrote no policy is common.

**Alternatives considered:**

- Stop the walk at the `sentinel` directory: a user whose configuration directory is a link into a checkout loses the policy with no report when that link breaks.
- Fail the load where the `sentinel` directory is a link and holds no policy file: this reports a user who linked the directory and wrote no policy.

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

## Spec Changes

- **Change:** guarded-path-declarations: add the scenario `ConfigurationDirectoryIsALinkToAMissingDirectory` to `UserPolicyAddsDeclarations`, for a link to a missing directory in place of the user's configuration directory.
  **Source:** the requirement `UserPolicyAddsDeclarations`, which says that a location cannot be reached when "a directory on the way to it" is a link whose target is missing, and the decision `EveryDirectoryOnTheWayCounts`.
  **Rationale:** the requirement covers every directory on the way to the policy, and its other scenarios show only the policy file and the `sentinel` directory, so a reader could take the rule to stop there.
  **Approved by user:** 2026-12-05
