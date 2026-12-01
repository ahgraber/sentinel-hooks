# Proposal: user-policy-widening

Status: stub.
This change does not start until `user-policy` is synced.
It has no delta specs, design, or tasks.

## Intent

Sentinel asks before a write to a project file that a harness loads when a session starts: an instruction file such as `AGENTS.md`, an agent definition, a command, or a skill.
`user-policy` added those asks on 2026-11-30.
In a repository whose work is to write those files, each edit asks, and Codex refuses each edit because it cannot show the prompt.
The Sentinel repository is one: an edit to its `AGENTS.md` or to a file in `.agents/skills/` asks.

The user policy that `user-policy` adds can only add protection.
`guarded-path-declarations` `UserPolicyNeverWeakensAVerdict` forbids a user declaration that makes any verdict weaker, and the proposal of `user-policy` puts `exec-through`, `write-through`, `exceptions`, and the removal of a shipped declaration out of scope.
A user therefore has no way to say that such an edit is ordinary work in one repository.

This change adds that way.
The user decided on 2026-11-30 that it is a change of its own.

## User Stories

### Story: my-own-repository-is-ordinary-work

As the operator of four agents who writes skills and instruction files in a repository of my own, I want to name a location where an ask that Sentinel ships does not apply, so that an edit there proceeds in every agent, Codex included.

North star: "Ordinary, recoverable work proceeds without friction".

### Story: only-i-can-widen

As the operator of four agents, I want a widening to take effect only from a declaration I made on my machine, so that neither an agent nor a cloned repository can give itself a permission.

North star: "no layer offers a way around another".

## Scope

**In scope:**

- A declaration on the user's machine that removes the ask from a location that a shipped guarded declaration covers.
- `guarded-path-declarations` `UserPolicyNeverWeakensAVerdict`: the limit on what a user declaration may weaken, which today is nothing.
- The session-start report: each widening in force.

**Out of scope:**

- A widening that a file inside a repository declares.
  An agent can create a file in the project without a prompt, and a cloned repository arrives with files its author wrote.
- A widening of the block class.
- A widening of the enforcement floor.
  `guarded-path-declarations` `EnforcementIsNeverCarvedOut` forbids it, so the project files that start a program, such as `.mcp.json`, keep their ask.

## Dependencies

- `user-policy`: this change modifies `UserPolicyNeverWeakensAVerdict`, which that change adds, and uses its policy file and loader.

## Open Questions

- Whether a widening is a `write-through` table in the user policy file or a file of its own.
- Whether a widening may use `{repo}/`, which names the location in every checkout, a cloned one included, or must name one checkout by its path.
- Whether a widening is tied to the shipped declaration it removes, or is any location that no block or floor declaration covers.
- What the property test and the formal check of `UserPolicyNeverWeakensAVerdict` state once a user declaration can weaken a verdict.
