# Design: user-policy

## Context

- `guarded_paths.py` loads one file, `guarded-paths.toml` beside the module, into a `PathPolicy`.
  Two hooks build a policy, each in its own way.
  `block-hook-tampering.py` calls `load_policy`, which returns an empty policy that carries an `error` when the file does not load; the hook then asks on a mutating call before it judges anything.
  `block-sensitive-paths.py` calls `load_manifest` and builds its own `PathPolicy`, and it also builds a regular expression from the block paths.
- `PrecedenceIsOneRule` decides a hop in this order: block, then the enforcement floor, then the closest declaration.
  Adding a guarded or block declaration to the set therefore cannot weaken a verdict: a block declaration only refuses more, and a guarded declaration changes a verdict only where it is the closest, to an `Ask`.
- `PathPolicy._floor_directories` puts the manifest's directory in the floor by construction, with no manifest entry.
- `session-policy-checks.py` returns when `validate()` raises, before it reads a harness setting.
  `standalone-plugin-distribution` recorded this as a limit on 2026-11-20 and deferred the fix to this change.
- `harness_commands._assigned` refuses a nested session on the name of an assigned variable alone.
  The names are the `environment` list of each `[harness-commands.<harness>]` table in `tool-vocabulary.toml`.
- Commit `b655c65` made every reader skip an assignment whose value does not resolve when it looks for a segment's program, so `FOO="$BAR" claude --bare` names `claude`.
  The fix brings the code into line with baseline `shell-lexing`, and it applies to every hook, not only to the nested-session check.
  This change records it through `NestedSessionBehindAnAssignment` and changes no other requirement for it.
- The hooks run in the harness's process environment.
  The shell that runs a Bash command can hold other values, because a harness can start that shell from the user's profile.
- Claude Code, Copilot CLI, VS Code, and Pi install a plugin by copying it, and run no Sentinel code at install.
- The Pi extension runs the Python hooks and does not read the manifest, so this change does not touch `extensions/pi/`.

## Decisions

### Decision: TheUserPolicyIsOneFileInTheManifestsForm

**Chosen:** the user policy is `sentinel/guarded-paths.toml` under `XDG_CONFIG_HOME` where that is an absolute path, and under `~/.config` otherwise.
It holds `[[guarded.paths]]` and `[[block.paths]]` records with the `path` and `reason` keys of the shipped manifest.
A `description` key in either table is allowed, as in the shipped manifest; every other table or key is a load failure.
Decided with the user on 2026-11-28 (location) and 2026-11-29 (tables).

**Rationale:** one record form means one loader, one validator, and one set of path rules, `{repo}/` and `*` included.
The same file name in both places tells a reader that the two files are read the same way.
A location outside the plugin survives a plugin update, and a location outside every repository is one that only the user writes.

**Alternatives considered:**

- A file inside the plugin directory: a plugin update replaces it.
- A file in the project or repository: an agent creates it with no prompt, and a cloned repository brings its own.
- A directory of drop-in files: no recorded need, and each file is one more that can fail to load.
- An `[enforcement-floor]` table: no recorded need; a later change can add it without breaking a file.

### Decision: UserDeclarationsJoinTheShippedListsBeforeJudging

**Chosen:** one function in `guarded_paths.py` reads both files, appends the user's guarded records to the shipped guarded list and the user's block records to the shipped block list, and returns the merged manifest.
`load_policy` and `block-sensitive-paths.py` both take their manifest from that function, so the user's declarations reach the `PathPolicy` of each hook and the block-path expression of `block-sensitive-paths.py`.
`PathPolicy` judges the merged lists as it judges the shipped ones.

**Rationale:** `PrecedenceIsOneRule` already makes the merged set at least as strict as the shipped set, as Context states, so `UserPolicyNeverWeakensAVerdict` holds with no second rule.
A user declaration then behaves exactly as a shipped one does, which is one behavior to document.

**Alternatives considered:**

- Judge each file alone and take the stricter verdict: a user guarded declaration above a shipped write-through directory would then make that directory ask, so restating a shipped guarded location in the user policy would change shipped behavior.
  It also builds two policies on every hook call.

**Known limits:** a user block declaration at exactly the location of a shipped carve-out is a conflict under `ConflictingDeclarationsAreReported`, so it is reported at each session start.
The block wins at run time, as that requirement states.
The report names both declarations and not the file each is in; the user wrote one of them and can tell which.

### Decision: AUserPolicyFailureKeepsTheShippedPolicy

**Chosen:** the loader validates the user policy apart from the shipped manifest.
When the user policy fails, the loader keeps the shipped declarations, adds the user's block table where that table alone is valid, and reports the failure in a field of its own, apart from the `error` a shipped-manifest failure sets.
An absent file is not a failure; a file that exists and cannot be read is.

Each hook judges the call first when only the user policy failed.
A refusal stays a refusal, an `Ask` stays an `Ask` with the failure added to its reason, and a mutating call that would proceed asks instead, with the failure as the reason.
`block-hook-tampering.py` cannot use its existing `error` route for this, because that route asks before it judges, and a write to a shipped block declaration would then ask where it must be refused.

**Rationale:** `UserPolicyLoadFailureIsReported` requires that every shipped declaration still applies, so the hook has to reach its verdict before it reports the failure.
Keeping the shipped declarations is the difference from a shipped-manifest failure, where no declarations remain.

**Alternatives considered:**

- Report at session start only, and run with the shipped policy: one notice, which Copilot CLI does not show at all, and then a session without the user's declarations.
- Ignore the invalid records and keep the valid guarded ones: a misspelled key would drop one location with no pressure to repair it.

### Decision: TheUserPolicyLocationIsInTheFloorByConstruction

**Chosen:** `PathPolicy._floor_directories` adds the directory of the user policy, as it adds the manifest's directory.
The directory is in the floor whether or not it exists.

**Rationale:** the location depends on `XDG_CONFIG_HOME`, so a shipped manifest entry cannot name it.
The floor's rules then apply with no new rule: a write asks, no grant applies, a read proceeds, and the removal of a directory above it asks.

**Known limits:**

- When `XDG_CONFIG_HOME` is set, `~/.config/sentinel/` is not in the floor, because no session with that environment reads it.
- The removal of a directory above the user policy asks only where the user policy lies beneath the home.
  The ancestor check reads declarations in `~/` and `{repo}/` form, so with `XDG_CONFIG_HOME=/opt/config`, `rm -r /opt/config` is not gated; `rm -r /opt/config/sentinel` is.
- For the same reason, a user declaration written as an absolute path, such as `/opt/vault/`, is not protected against the removal of a directory above it.
  The guide tells the user to write a location beneath the home in `~/` form.

### Decision: TheSessionCheckCollectsEachLoadFailure

**Chosen:** `session-policy-checks.py` records the load failure of each policy file as a report line and continues to the harness settings.
It keeps its exit status for a load failure, and prints the settings findings before it exits.
`user_guide/session-start-report.qmd` gains the user policy's line.

**Rationale:** the two checks read different files.
`PolicyLoadFailureDoesNotStopTheReport` ends the limit `standalone-plugin-distribution` recorded on 2026-11-20.

**Known limits:** Codex shows "Hook failed" and the exit status for a session-start hook that exits 1 or 2, and none of the hook's text (probe, codex-cli 0.171.0, 2026-11-30).
A Codex user with a policy file that does not load therefore sees no reason at session start.
The first mutating call is refused with the file named.
The same limit holds for each error the session check reports by exit 2: a missing `uv`, `jq`, or `perl`, and a shipped manifest that does not load.
Claude Code 2.1.330, Copilot CLI 1.0.117, and Pi show the text (same probe; `tests/pi/extension.test.mjs` for Pi).
The user chose on 2026-11-30 to record the limit here and to change the Codex route for every session-start error in a separate change.

### Decision: NestedSessionVariablesAreComparedByEffectiveValue

**Chosen:** `tool-vocabulary.toml` replaces each harness's `environment` list with two: `switch-variables`, and `location-variables`, a table from a variable's name to its default directory or to an empty string for no recorded default.
`XDG_CONFIG_HOME` is a location variable of every harness, with the default `~/.config`.
`CODEX_HOME`, `COPILOT_HOME`, and `PI_CODING_AGENT_DIR` have the defaults `~/.codex`, `~/.copilot`, and `~/.pi/agent`.
On 2026-11-29 each of those harnesses listed the same state with its variable unset and with it set to the default (`evidence/home-variable-default-probes.txt`).
That probe compares lists and does not show a hook running.
`evidence/home-variable-default-probe.sh` therefore installs Sentinel into an isolated home and starts one session of each harness with the variable unset and one with it set to the default.
On 2026-11-29 a Sentinel hook refused `sudo -n true` in both sessions of Codex, of Copilot CLI, and of Pi.
`CLAUDE_CONFIG_DIR` has no default: with it set to `~/.claude`, Claude Code 2.1.330 reads its state file at `~/.claude/.claude.json` and not at `~/.claude.json`, so the session starts without the user's login state, MCP servers, and project settings (same evidence file).
`HOME` has no default.

`harness_commands` judges each change a command makes to a named variable, by itself:

- An assignment whose value is literal text, `~`, or a reference to a variable resolves against the hook's environment.
  A reference to a variable the command changes is unsettled, unless the variable is one of the harness's own: a change to one of those is judged too, so its value still holds wherever the command is not refused.
- Any other value, and an append with `+=`, is unsettled.
- `unset NAME`, `env -u NAME`, and `env --unset=NAME` remove the variable; `env -i`, `env -`, and `env --ignore-environment` remove every variable.

It refuses where one change is unsettled, or gives an effective value that differs from the hook's own.
Two location values are equal when `guarded_paths.spellings` gives them a common spelling.
Decided with the user on 2026-11-29.

The order of the changes does not count.
The hook reads a command's words and nested program text without the position of each harness run among them, so it cannot tell whether `XDG_CONFIG_HOME=/tmp/x claude -p x; XDG_CONFIG_HOME="$HOME/.config"` restores the variable before or after the session starts.
A rule that took the last change would let that command through.

The program is found behind an assignment whose value holds an expansion.
`shell-lexing` already says that the command is the first word of a segment that is not an assignment, and the lexer gives that word the kind `command`.
The lexer gives the assignment itself the kind `unresolvable`, and each reader that looks for a segment's program skipped only the kind `assignment`, so it took `FOO="$BAR"` as the program.
`FOO="$BAR" claude --bare -p x`, `FOO="$BAR" claude plugin disable sentinel`, and `FOO="$BAR" op read op://vault/item/field` passed every hook, alone and inside `bash -c` or `find -exec`.
The lexer now marks such a word as an assignment before the command word, and every reader skips a marked word: `command_position`, `invocation`, `possible_commands`, `invoked`, and the check that a here-document reader has no assignment before it.
The mark does not change the word's kind, so a check that refuses an unresolvable word still refuses it.

A comparison of 660 commands behind five such assignments, before and after the correction, found 25 stricter verdicts and 5 weaker.
The 5 are one command, `FOO="$BAR" echo start` followed on the next line by a `cat` of a placeholder dotenv file.
Before the correction the lexer took the assignment as a program it could not name, so it no longer knew the directory and refused every relative path on a later line.
An assignment does not change the directory, the same command with `FOO=1` was allowed, and an assignment to `HOME` or `CDPATH` still leaves the directory unknown.

**Rationale:** one comparison covers the equal assignment the old rule refused and the removal it did not judge, for every variable.
A default is evidence about a harness, so it is data beside the variable's name, and a variable with no recorded default keeps the old behavior for an assignment.

**Alternatives considered:**

- Keep the name-only rule and add `XDG_CONFIG_HOME` to it: `export XDG_CONFIG_HOME="$HOME/.config"; claude -p x` is refused, and `unset XDG_CONFIG_HOME; claude -p x` is not judged.
- A value comparison for `XDG_CONFIG_HOME` alone: a rule for one variable that the others have the same reason to need.
- Record `~/.claude` as the default of `CLAUDE_CONFIG_DIR`: the probe shows that Claude Code reads another state file when the variable is set.

**Known limits:**

- A variable set in the user's shell profile and not in the harness is not seen.
  Example: `~/.zshrc` sets `XDG_CONFIG_HOME=~/dotfiles/config`, and the user starts VS Code from the Dock, so VS Code does not have the variable.
  Sentinel in that VS Code session reads `~/.config/sentinel/guarded-paths.toml`.
  The agent runs `claude -p x` in a terminal that did read `~/.zshrc`, and the nested session reads `~/dotfiles/config/sentinel/guarded-paths.toml`.
  The command changes no variable, so it is not refused, and the two sessions use different user policies.
- A removal by a program other than `unset` and `env` is not judged.
- A command that moves a variable and restores it before the session starts is refused, as is one that does so after.
- An assignment inside quoted program text is also read as part of the outer word, with its variables not replaced.
  `bash -c 'XDG_CONFIG_HOME="$HOME/.config" claude -p x'` is therefore refused, although it changes nothing.
- `FOO="$BAR" sudo rm x` is allowed, as `FOO=1 sudo rm x`, `/usr/bin/sudo rm x`, and `env sudo rm x` are.
  The shell hook's `sudo` and `su` rule matches text at the start of a command and reads no words; `program-semantics-table` replaces that rule.
- `CLAUDE_CONFIG_DIR=~/.claude claude -p x` is refused in a session that has the variable unset, because that session would start with another state file.

### Decision: TheTemplateShipsInThePluginAndTheGuide

**Chosen:** `plugins/sentinel/guarded-paths.template.toml` is a user policy with both tables empty and each form explained in comments.
`user_guide/` gains a page on the user policy that shows the template's text and the commands that create the directory and the file.
A test loads the template as a user policy, and a test holds the guide's copy equal to the file.
Decided with the user on 2026-11-29.

**Rationale:** an absent file already means no declarations, so the template serves discovery only, and documentation serves that on every install route.

**Alternatives considered:**

- Create the file at session start: a hook would write a file on every user's machine, and Sentinel writes nothing outside its plugin today.
- A command that creates and checks the file: a new public contract with no `PATH` entry on any harness; a provisioning command is a change of its own.

### Decision: ProjectStartUpFilesAreShippedDeclarations

**Chosen:** the shipped manifest declares the project files a harness loads when a session starts, and no code changes.
A file that starts a program or loads code is an enforcement-floor declaration under both `{repo}/**/` and `{session}/`.
An instruction file, an agent definition directory, and a command directory are guarded declarations under `{repo}/**/`.
A skills directory is an exec-through declaration under `{repo}/**/`, as a skills root in an agent home is, so a write asks and a run of a script it holds proceeds.
Decided with the user on 2026-12-01: each entry applies at every depth of a checkout, by `ADoubleStarSegmentMatchesAnyDepth`.
The project settings and hook files that the floor already declared take the same two forms, `{repo}/**/` and `{session}/`, so that one rule holds for every project file a harness loads.
`evidence/project-start-up-files.md` holds the list and the source of each entry.
Decided with the user on 2026-11-30: each of these files asks by default, instruction files included.

**Rationale:** no harness asks again after a project file changes, so a file an agent writes after the trust decision loads at the next start with no prompt.
The harness that loads a file need not be the harness whose session wrote it, so the declarations are in the one manifest every harness reads.
`InstructionTextIsGuarded` already makes an instruction edit in an agent home ask, for the reason that holds in a project.

**Alternatives considered:**

- Ask only for the files that start a program, and leave instruction files to the user policy: the user chose an ask by default on 2026-11-30.
- Declare the whole of `.claude/`, `.codex/`, `.pi/`, and `.agents/` in a checkout guarded: a harness also keeps working state there, such as worktrees and sessions, and each write to it would ask.
- Let a guarded declaration use `{session}/`: `EnforcementIsNeverCarvedOut` allows that anchor to the floor only, and `{repo}/` covers a checkout from any working directory.

**Known limits:**

- A guarded or exec-through declaration under `{repo}/` covers a Git checkout or a Jujutsu workspace only.
  An instruction file in a directory that is not one does not ask.
  The user chose this bound on 2026-12-01: outside a repository, Sentinel holds the floor and asks for no other project file.
  `repo_root_of` reads a `.jj` entry as it reads `.git`, so the session check's `{project}/` directories also start at the root of a Jujutsu workspace.
- Codex shows no prompt, so a Codex session cannot change any of these files, and Copilot refuses for a tool it cannot prompt for.
  This repository's own `AGENTS.md` and `.agents/skills/` ask on each edit.
  The user policy cannot open them, because it adds protection only; the user chose on 2026-11-30 to specify a way to widen a shipped protection in a separate change.
- A script that a hook registration names at a path of the project's choice has no declaration.
- The sentence of `EnforcementIsNeverCarvedOut` that lists what the declared floor covers does not name the files that start a program; `ProjectStartUpFilesAreInTheFloor` adds them.

### Decision: ADoubleStarSegmentMatchesAnyDepth

**Chosen:** a declaration may hold one segment that is exactly `**`, before its last segment, and it matches any number of directories, including none.
The form works under `~/`, under `{repo}/`, and in an absolute path, in every class of the shipped manifest and in the user policy.
It does not work under `{session}/`, and any other use of `**` is a load failure.
No other data file reads the form: `configuration-floor.toml` names settings files in a notation of its own, and the `exceptions` patterns are file names.
`GlobForms` replaces the baseline `OneGlobForm`, which recognized `*` alone.
Decided with the user on 2026-12-01.

**Rationale:** a harness loads an instruction file, a skills directory, and an MCP server list from the directory a session starts in, and Claude Code and Codex also load them from directories below it.
A declaration at the root of a checkout left `packages/api/AGENTS.md` and `packages/api/.mcp.json` without an ask.
`OneGlobForm` gave two reasons for one form: a directory entry covers its subtree, and a broad name pattern is the credential name rules' job.
Neither covers one file name at many depths that is not a credential.

A directory beneath the `**` is a directory that holds the declared location only where its last names are the first names the declaration fixes after the `**`.
The user chose this on 2026-12-01 over an ask on every directory removal in a checkout, which Codex would refuse, and over a walk of the directory on each `rm` and `mv`.

**Alternatives considered:**

- A list of file names beneath a path: it cannot name a directory at any depth, such as `.claude/skills/`, without one more key, and it adds a record shape to the manifest and the user policy.
- A `**` in any place and any number of times: one whole segment keeps a declaration readable, and no shipped entry needs more.
- A `**` under `{session}/`: that anchor already stands for the working directory and every directory above it, so the pair would name every directory on the disk.

**Known limits:**

- A directory that holds a covered file is removed, or moved into place, without a prompt, unless a declaration names that directory.
  An agent can write `AGENTS.md` in a directory outside every checkout and move that directory into a checkout.
- The matcher finds the directories of a `~/**/` floor tree one level deep when it lists the files of the floor.
  The verdict for a path in such a tree does not depend on that list, no shipped entry has that form, and the user policy cannot add to the floor.

### Decision: PathKeywordsUseBraces

**Chosen:** each keyword in a path of `guarded-paths.toml`, the user policy, and `configuration-floor.toml` is written in braces, and each name has one meaning.
`{repo}/` is the root of the Git checkout that holds the path.
`{session}/` is the session's working directory and every directory above it.
`{project}/` is each directory from the root of the checkout down to the session's working directory.
`{agent}/` is the home of one harness.
`~/` stays the user's home.
The user chose braces for every keyword on 2026-12-01.

**Rationale:** the two files used `<repo>/` and `<project>/` in one and `{home}` and `{project}` in the other.
`<project>` and `{project}` named different sets of directories, and `{home}` read as the user's home.
The user policy makes `{repo}/` a form a user writes, so the notation is settled before the first release.

**Alternatives considered:**

- Angle brackets for every keyword: text in angle brackets can be read as a tag where a message is shown as Markdown.
- One meaning for `project` in both files: the floor would lose the directories above a session that runs outside a checkout, and the session check would read settings files the harness does not read.
- `{cwd}` for the session's directories: the name reads as one directory, and the keyword also covers every directory above it.

Each keyword is one word, as the user chose on 2026-12-01.
The user policy accepts `~/` and `{repo}/` only.

### Decision: AnEscapeBashVersionsDecodeDifferentlyCarriesBothReadings

**Chosen:** the lexer decodes each ANSI-C quote twice, as bash 3.2 does and as bash 4 and later do.
Where the two results differ, the word is unresolvable, its value is the word bash 4 and later pass, and its paths hold both words.
A here-document delimiter that decodes two ways has no reading.
The escapes that differ are `\u`, `\U`, `\c?`, `\c` before an escaped backslash, and a `\c` that ends the quote.
The user approved the change to `AWordTheShellRewritesIsResolvedOrRefused` on 2026-12-01.

**Rationale:** macOS ships bash 3.2 as `/bin/bash`, and the hook cannot tell which bash runs the command.
The requirement already makes a word unresolvable where the hook cannot tell how bash expands it.
A path hook judges every path of an unresolvable word, so neither reading hides a protected file.

**Alternatives considered:**

- Judge the word as written only: bash 4 and later read `$'.\u0065nv'` as `.env`, and the written text does not hold that name, so the read would proceed.
- Keep one reading and record the other as a limit: an agent that runs macOS `/bin/bash` would pass a program a name the hook did not judge.
- Warn at session start when the shell is older than bash 4: only Claude Code states its shell to the hook.

### Decision: EachRequirementNamesTheStoryItDelivers

**Chosen:** the `Serves:` line of two requirements names another story than the proposal commit gave it.
`SessionsWithoutTheHooksAreRefused` serves `a-nested-session-keeps-my-configuration`.
`UserPolicyIsInTheFloor` serves `my-own-locations-are-protected`.
Neither edit changes behavior.
The user approved both on 2026-12-01.

**Rationale:** `SessionsWithoutTheHooksAreRefused` states the story `a-nested-session-keeps-my-configuration` as a rule, and no other requirement served that story.
`UserPolicyIsInTheFloor` asks before an agent writes the user policy, so an agent cannot remove a protection the user wrote, which is what `my-own-locations-are-protected` asks.
Neither requirement limits what the policy file may hold, which is what `my-policy-cannot-weaken-sentinel` asks, and `UserPolicyIsInTheFloor` does not report a file that fails to load.

**Alternatives considered:**

- Keep the stories the proposal commit named: `a-nested-session-keeps-my-configuration` would have no requirement, and two requirements would name stories they do not deliver.
- Name both the old and the new stories: the line would still claim a story the requirement does not deliver.

## Architecture

```text
plugins/sentinel/hooks/guarded-paths.toml        $XDG_CONFIG_HOME/sentinel/guarded-paths.toml
  guarded, enforcement-floor, block,               guarded, block only
  exec-through, write-through, exceptions          absent: no declarations
            |                                                  |
            |                              validate apart; failure -> error names the file,
            |                              valid block table kept
            +-------------------------+------------------------+
                                      v
                      one PathPolicy (PrecedenceIsOneRule)
                      floor += the user policy's directory
                                      |
              +-----------------------+------------------------+
              v                                                v
   path hooks: verdicts;                        session-policy-checks.py:
   error -> gated call asks                     each load failure, then harness settings

tool-vocabulary.toml [harness-commands.*]
  switch-variables, location-variables (name -> default)
              v
   harness_commands: value the nested session gets  vs  the hook's environment
              v
   differs or unsettled -> refuse
```

## Risks

- **A mistake in the user policy makes every mutating call ask in every agent**: the prompt and the session-start report name the file; the guide says how to repair it.
- **Harnesses started with different environments read different user policies**: a harness started from the Dock does not inherit a shell's `XDG_CONFIG_HOME`.
  The guide tells a user who sets the variable to set it for every harness, or to leave it unset.
- **A harness setting gives the hooks another `XDG_CONFIG_HOME`**: Claude Code's settings can set environment variables for a session.
  Each settings file that can do so is in the enforcement floor, so the write asks.
- **The property test misses a weakening**: the generator covers each class of both files and each precedence case the requirement's scenarios name; the argument in Context does not depend on the test.
- **`program-semantics-table` moves the harness command table**: whichever change lands second builds on the first; `ORDER.md` records it.
- **One more file read on every hook call**: `standalone-plugin-distribution` measured 26 ms for a hook call that writes; a task measures the call again with a user policy present.
  On 2026-11-29, one `Write` call to `block-hook-tampering.py`, started as a new Python process, took a median of 93 ms and 96 ms with no user policy and 100 ms with a user policy of 20 declarations, over two sets of 40 calls.
  The user policy adds 4 to 8 ms to a call.

## Spec Changes

- **Change:** path-matching: add scenario `JujutsuWorkspaceColocatedWithGit` to `ARepositoryIsAGitOrJujutsuCheckout`.
  **Source:** upstream: the user's decision on 2026-12-01 to support a Jujutsu workspace colocated with Git, and the requirement's own text, "with or without `.git` beside it" **Rationale:** no scenario put both markers in one directory.
  **Approved by user:** 2026-12-01
- **Change:** shell-lexing: `AWordTheShellRewritesIsResolvedOrRefused` reads a word that holds an ANSI-C escape bash versions decode differently as unresolvable, with the word each version passes among its paths; add scenario `AnEscapeThatBashVersionsDecodeDifferentlyIsUnresolvable`.
  **Source:** upstream: the requirement's first sentences, which make a word unresolvable where the hook cannot tell how bash expands it **Rationale:** the test suite ran with bash 3.2 first on `PATH` and showed four escapes that it decodes another way than bash 4 and later; an agent that runs macOS `/bin/bash` then passes a program a name the hook did not judge.
  A word judged only as written would hide `$'.\u0065nv'` from bash 4 and later, which read it as `.env`, so the word carries both readings.
  A comparison of both readings with a real bash of each version, over 14,762 quote bodies, also showed that every bash reads `\?` as `?`; the decoder now does.
  In a locale that is not UTF-8, bash 4 and later write a code point they cannot encode as an escape of their own; the word is unresolvable there too, and that third spelling is not among its paths.
  The requirement serves no story of this change more closely than `a-project-starts-no-code-without-me`; the user asked for the fix in this change.
  **Approved by user:** 2026-12-01
- **Change:** hook-tampering-blocking: `SessionsWithoutTheHooksAreRefused` judges each change to a variable by itself, and not the value the session ends with; add scenario `LocationVariableMovedAndRestored`.
  **Source:** agent choice **Rationale:** a session can start between a change that moves a location and a later change that restores it, so the value the command ends with does not say what the session read.
  **Approved by user:** 2026-11-29
- **Change:** hook-tampering-blocking: add scenario `NestedSessionBehindAnAssignment` to `SessionsWithoutTheHooksAreRefused`.
  **Source:** upstream: the requirement's first sentence, which refuses every command that starts a session with its hooks off **Rationale:** an assignment before the program does not change which program runs.
  **Approved by user:** 2026-11-29

## Verification Overrides

- **Finding:** `PolicyLoadFailureDoesNotStopTheReport`: Codex users see none of the report on a load failure (verify run 2026-12-01-132648-7ecfd2c, WARNING).
  **Stage:** verify **Reason:** Codex shows "Hook failed" and no text for a session-start hook that exits 1 or 2, for every error the session check reports, so the route cannot be changed for this requirement alone.
  The first mutating call is refused with the file named.
  The user chose on 2026-11-30 to record the limit and to change the Codex route in a separate change.
  **Constraints:** the report keeps its content and its exit status on every agent; no test of the report is removed or loosened for Codex.
  **Follow-up task:** 10.1 Propose a change that shows a Codex user the text of each error the session check reports.
  **Approved by:** user **Recorded:** 2026-12-01
