# Proposal: user-policy

## Intent

Sentinel ships one path policy, `guarded-paths.toml`, and it declares only locations that exist on every user's machine.
A user cannot declare a location that only their machine holds, such as a file of secret material in their own configuration or a directory of their own on `PATH`.
`standalone-plugin-distribution` removed one such file from the shipped block class on 2026-11-18 and left its protection to "a policy of the user's own, which a later change adds".

This change adds that policy: one file on the user's machine, outside every repository, that adds declarations to the shipped policy.
It also makes the session-start check report harness settings when a policy file fails to load, a fix deferred to this change on 2026-11-19.

## User Stories

### Story: my-own-locations-are-protected

As the operator of four agents, I want to declare files and directories that only my machine holds as blocked or guarded, so that Sentinel protects them in every agent without the plugin naming them for every other user.

North star: "One policy holds for every agent"; every harness reads the same file.

### Story: my-policy-cannot-weaken-sentinel

As the operator of four agents, I want my policy file to be unable to permit anything the shipped policy gates or refuses, so that neither my own mistake nor an edit an agent gets approved can open a protected location.

North star: "no layer offers a way around another".

### Story: a-broken-policy-file-is-visible

As the operator of four agents, I want a policy file that does not load to be reported, together with every harness setting the session check reports, so that I do not work in a session that lost a protection without a notice.

North star: "Degradation never grants more than the full encoding would".

### Story: a-nested-session-keeps-my-configuration

As the operator of four agents, I want a nested agent session refused only where its environment gives it another configuration than mine, so that a session cannot leave my policy behind, and a command that restates my environment proceeds.

North star: "response matches risk"; a nested session with the same configuration is ordinary work.

### Story: a-project-starts-no-code-without-me

As the operator of four agents, I want to be asked before an agent writes a project file that a harness loads when a session starts, so that neither code nor instructions an agent wrote reach my next session without my approval.

North star: "Sentinel refuses credential access, exfiltration, privilege escalation, and persistence"; a file that runs at the next start is persistence.

## Scope

**In scope:**

- `guarded-path-declarations`: a user policy file that adds `guarded` and `block` declarations to the shipped manifest; the rule that no verdict with the file is weaker than the verdict without it; what an absent file, an unreadable file, and a declaration the file may not hold each do.
  A declaration may hold one `**` segment that matches any number of directories, in the shipped manifest and in the user policy.
- `guarded-surface`: the user policy file and its directory are in the enforcement floor.
  The project files a harness loads when a session starts are declared at every depth of a Git checkout: a file that starts a program or loads code is in the floor, and instruction text, agent definitions, commands, and skills are guarded.
- `path-matching`: a directory that holds `.jj` is the root of a repository, as one that holds `.git` is.
- `shell-lexing`: a word that holds an ANSI-C escape bash versions decode differently is unresolvable, and a path hook sees the word each version passes.
- `agent-configuration-floor`: the session-start check reports each policy file that fails to load and still reports the harness settings.
- `hook-tampering-blocking`: one rule for every environment variable `SessionsWithoutTheHooksAreRefused` names, with `XDG_CONFIG_HOME` added to them.
  A nested session is refused where a change the command makes gives a variable another effective value than the intercepting session has, by an assignment or by a removal; an assignment that changes nothing is not refused.
- A commented template of the user policy, shipped in the plugin, that loads as a valid user policy with no declarations.
- README and install guide: where the file is, what it may declare, how to copy the template, and where a load failure is reported.

**Out of scope:**

- A policy file inside a repository.
  An agent can create a file in the project without a prompt, and a cloned repository arrives with files its author wrote.
- A declaration that loosens: `exec-through`, `write-through`, `exceptions`, and the removal of a shipped declaration.
- Other shipped data: `block-destructive-ops-patterns.toml`, `tool-vocabulary.toml`, and `configuration-floor.toml`.
- Windows locations; `windows-support` decides them.
- A file that Sentinel creates on the user's machine, and a command that creates or checks the user policy.
  Four of the five install routes run no Sentinel code, and a command for provisioning Sentinel is a change of its own.
- The declarations `path-directory-guarding` proposes.
  This change gives that change a place for a per-host declaration and does not write any.

## Approach

- The file is `$XDG_CONFIG_HOME/sentinel/guarded-paths.toml`, and `~/.config/sentinel/guarded-paths.toml` when the variable is unset or not an absolute path.
  It has the shipped manifest's record form, `path` and `reason`, in the `[guarded]` and `[block]` tables only.
- An absent file is the normal state and is not reported.
- A table or key the file may not hold is a load failure of the user policy, not an ignored entry.
- The loader adds the user's declarations to the shipped ones and judges the whole set under `PrecedenceIsOneRule`.
  That rule already keeps the set from weakening: block decides first at any distance, the floor decides next, and an added guarded declaration changes a verdict only where it is the closest, to an `Ask`.
  No second rule for combining the two files is needed.
- A differential property test compares the merged policy against the shipped policy over generated paths, operations, and user declarations, and fails on any weaker verdict.
- When the user policy fails to load, the shipped manifest still applies, and a gated call asks, as `LoadFailureIsReported` already requires for the shipped manifest.
- The harness command table records each variable's kind, switch or location, and a default for a location variable where evidence shows the harness reads the default as it reads an unset variable.
  This change records the default of `XDG_CONFIG_HOME`, which Sentinel defines, and the defaults of `CODEX_HOME`, `COPILOT_HOME`, and `PI_CODING_AGENT_DIR`, which a probe on 2026-11-29 supports.
  `CLAUDE_CONFIG_DIR` gets no default, because the same probe shows that Claude Code reads another state file when it is set.
- `session-policy-checks.py` collects each load failure as a warning and continues to the harness settings.
  The `SettingsThatDefeatTheHooksAreReported` verification override recorded 2026-11-20 is then deleted.

## Resolved Questions

- 2026-12-01 `UserPolicyIsInTheFloor` serves `my-own-locations-are-protected`, and not the two stories its line named.
  Decided with the user.

- 2026-12-01 `SessionsWithoutTheHooksAreRefused` serves `a-nested-session-keeps-my-configuration`, and not `my-policy-cannot-weaken-sentinel`.
  Decided with the user.

- 2026-12-01 A word that holds an ANSI-C escape bash 3.2 decodes another way than bash 4 and later is unresolvable, and a path hook sees the word each version passes: `shell-lexing` `AWordTheShellRewritesIsResolvedOrRefused` gains a scenario.
  Decided with the user.

- 2026-12-01 Outside a repository, Sentinel holds the enforcement floor and asks for no other project file; an instruction file there does not ask.
  A repository is a Git checkout or a Jujutsu workspace: `path-matching` gains `ARepositoryIsAGitOrJujutsuCheckout`.
  Decided with the user.

- 2026-12-01 The project settings and hook files of the floor apply at every depth of a Git checkout, as the project start-up files do: `guarded-surface` gains `ProjectSettingsAreInTheFloorAtAnyDepth`.
  Decided with the user.

- 2026-12-01 Every keyword in a declared path is written in braces, in the shipped manifest, the user policy, and `configuration-floor.toml`: `{repo}/` replaces `<repo>/`.
  Decided with the user.

- 2026-12-01 A declaration may hold one `**` segment that matches any number of directories: `guarded-path-declarations` gains `GlobForms` in place of `OneGlobForm`.
  Each project start-up entry applies at every depth of a Git checkout.
  The form is part of this change and not a change of its own.
  Decided with the user.

- 2026-12-01 A removal or a rename of a directory beneath a `**` segment asks only where a declaration names that directory, and Sentinel does not look inside the directory.
  Decided with the user.

- 2026-11-30 The project files a harness loads when a session starts are part of this change: `guarded-surface` gains `ProjectStartUpFilesAreInTheFloor` and `ProjectInstructionTextIsGuarded`.
  A write to each asks by default, instruction files included, and is refused where the agent honors no prompt.
  Decided with the user.

- 2026-11-30 A way to widen a protection Sentinel ships, such as these asks in a repository that develops skills, is a separate change, `user-policy-widening`.
  Decided with the user.

- 2026-11-29 `SessionsWithoutTheHooksAreRefused` judges each change a command makes to a variable by itself, and not the value the command ends with.
  A command that moves a location and restores it is refused, because the session can start between the two changes.
  Decided with the user.

- 2026-11-29 `SessionsWithoutTheHooksAreRefused` judges every variable it names by one rule, the effective value the nested session gets, and has no rule for `XDG_CONFIG_HOME` alone.
  The rule is part of this change and not a change of its own.
  Decided with the user.

- 2026-11-29 The plugin ships a template and its documentation; Sentinel creates no file, and a provisioning command is left to a later change.
  Decided with the user.

- 2026-11-29 `XDG_CONFIG_HOME` joins the variables that `SessionsWithoutTheHooksAreRefused` names, because a nested session started with it set reads no user policy.
  Decided with the user.

- 2026-11-29 The user policy does not add to `[enforcement-floor]` in this change.
  A later change can add the table without breaking a file.
  Decided with the user.

- 2026-11-28 What the user policy may change: it adds protection only and loosens nothing.
  Decided with the user.

- 2026-11-28 Where a policy file may be: on the machine, at an XDG location, and not inside a repository.
  Decided with the user.
