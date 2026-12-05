# Proposal: unreachable-user-policy

## Intent

Sentinel reads the user policy from `sentinel/guarded-paths.toml` in the user's configuration directory.
Where it finds no file, it loads an empty policy and reports nothing, because most users write none.
A link whose target is missing gives the same result, so a policy that a user set up and then lost drops every declaration with no report.
A user who links the file from a dotfiles repository reaches this state by a checkout of a revision without the file, or by the removal of a worktree.

A probe on 2026-12-05 confirmed three cases that load as an empty policy with no report: a link to a missing file at the policy's location, a link to a missing directory in place of the directory that holds it, and a regular file in place of that directory.
This change makes each of them a policy that fails to load.

## User Stories

### Story: a-lost-policy-is-not-silent

As the operator of four agents who deploys my policy as a link, I want Sentinel to treat a policy location it cannot reach as a broken policy, so that I learn that my declarations are not in force before an agent reaches a location they protected.

North star: "Degradation never grants more than the full encoding would."

### Story: no-policy-stays-quiet

As a user who wrote no policy, I want Sentinel to stay silent about the user policy, so that I get no report and no prompt about a file I never created.

North star: "Ordinary, recoverable work proceeds without friction."

## Scope

**In scope:**

- `guarded-path-declarations` `UserPolicyAddsDeclarations`: what an absent user policy is, and that a location which cannot be reached fails to load.
- `guarded-path-declarations` `UserPolicyLoadFailureIsReported`: a location that cannot be reached is one of the ways a user policy fails to load, with the response that requirement already gives.
- The reason in the report, which says what is wrong with the location.
- User guide: the cause and the repair, in the section on a policy file that does not load.
- A changelog entry.

**Out of scope:**

- A regular policy file that a user deleted.
  Nothing is left at the location, so Sentinel cannot tell it from a policy that was never written.
- A link to a directory that exists and holds no policy file, at the `sentinel` directory or above it.
  A link to a directory does not show that a policy file was in it.
- A path that a declaration names and that does not exist.
  A declaration protects a location whether or not anything is there.
- The shipped manifest, which already fails to load when it is missing.
- How a deployment places the file: a link, a copy, or a store path.

## Approach

The loader decides between "absent" and "cannot be reached" only after it fails to open the file, so a policy that loads costs nothing more.
It walks from the policy's location toward the root and stops at the first path where something is present.
The policy is absent when that path is a directory.
The load fails when that path is a link whose target is missing, or is anything else that is not a directory.

Every reader of the user policy already handles a load failure: the two path hooks, the policy object, and the session-start check.
No reader changes.

## Resolved Questions

- 2026-12-05 The response to a location that cannot be reached: the response `UserPolicyLoadFailureIsReported` gives, an `Ask` on each call to a gated tool and a refusal where the agent honors no prompt, and not a report alone.
  Decided with the user.
- 2026-12-05 A regular file in place of the directory that holds the policy is in scope, with the two link cases.
  Decided with the user.
- 2026-12-05 A link whose target is missing counts at every directory on the way to the policy, and not only at the `sentinel` directory, so a user with no policy and such a link above it gets the load failure.
  Sentinel cannot tell whether a policy was beyond the link.
  Decided with the user.
- 2026-12-05 A `sentinel` directory that is a link to a directory with no policy file in it stays an absent policy, and is out of scope.
  Decided with the user.
