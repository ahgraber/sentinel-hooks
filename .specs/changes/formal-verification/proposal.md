# Proposal: formal-verification

Status: stub.
It has no delta specs, design, or tasks.

## Intent

Several Sentinel requirements are universal claims: a rule holds for every path, every command, or every policy file.
The tests sample those claims, and a defect can sit in a combination no test generated.
A wrong verdict in these rules opens a protected location or lets a session run without its guardrails.

This change applies formal verification to Sentinel wherever a requirement is such a claim, with the `formal-verification` skill.
It runs after the behavior is implemented, as a way to find defects in what exists, and each defect it finds is fixed.
It does not gate any other change.

## User Stories

### Story: universal-claims-are-checked-for-every-case

As the operator of four agents, I want the rules Sentinel states for every case to be checked for every case, so that a defect in a rare combination is found by a proof attempt and not by an agent.

North star: "Degradation never grants more than the full encoding would"; a rule with a hole grants more than it states.

## Scope

**In scope:**

- A survey of the baseline specs that names each requirement worth a model or a proof, and the reason.
- A model or a proof for each requirement the survey selects, against the implemented behavior.
- A fix, or a recorded limit, for each defect found.

**Candidates the survey starts from:**

- `guarded-path-declarations` `PrecedenceIsOneRule`, `EquivalentPoliciesReachEqualVerdicts`, and `EnforcementIsNeverCarvedOut`: the verdict for every path and operation.
- `guarded-path-declarations` `UserPolicyNeverWeakensAVerdict`, which `user-policy` adds.
- `hook-tampering-blocking` `SessionsWithoutTheHooksAreRefused`: the environment a nested session gets, for every sequence of assignments and removals.
- `path-matching` `SpellingIndependence`: one verdict for every spelling of a path.

**Out of scope:**

- A formal check as a condition for starting or finishing another change.
- Claims whose only oracle is a real program, such as how `bash` reads a command; differential tests cover those.

## Open Questions

- Which tool each model uses.
- Whether a model checks the rule the specs state, the Python code, or both.
- Whether each defect is fixed in this change or in a change of its own.
