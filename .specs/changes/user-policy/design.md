# Design: user-policy

## Context

- `guarded_paths.py` loads one file, `guarded-paths.toml` beside the module, into a `PathPolicy`.
  `load_policy` returns an empty policy that carries an `error` when the file does not load, and each hook reads that field to ask on a gated call.
- `PrecedenceIsOneRule` decides a hop in this order: block, then the enforcement floor, then the closest declaration.
  Adding a guarded or block declaration to the set therefore cannot weaken a verdict: a block declaration only refuses more, and a guarded declaration changes a verdict only where it is the closest, to an `Ask`.
- `PathPolicy._floor_directories` puts the manifest's directory in the floor by construction, with no manifest entry.
- `session-policy-checks.py` returns when `validate()` raises, before it reads a harness setting.
  `standalone-plugin-distribution` recorded this as a limit on 2026-11-20 and deferred the fix to this change.
- `harness_commands._assigned` refuses a nested session on the name of an assigned variable alone.
  The names are the `environment` list of each `[harness-commands.<harness>]` table in `tool-vocabulary.toml`.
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

**Rationale:** one record form means one loader, one validator, and one set of path rules, `<repo>/` and `*` included.
The same file name in both places tells a reader that the two files are read the same way.
A location outside the plugin survives a plugin update, and a location outside every repository is one that only the user writes.

**Alternatives considered:**

- A file inside the plugin directory: a plugin update replaces it.
- A file in the project or repository: an agent creates it with no prompt, and a cloned repository brings its own.
- A directory of drop-in files: no recorded need, and each file is one more that can fail to load.
- An `[enforcement-floor]` table: no recorded need; a later change can add it without breaking a file.

### Decision: UserDeclarationsJoinTheShippedListsBeforeJudging

**Chosen:** the loader appends the user's guarded records to the shipped guarded list and the user's block records to the shipped block list, and builds one `PathPolicy` from the result.
`PathPolicy` and every hook stay as they are.

**Rationale:** `PrecedenceIsOneRule` already makes the merged set at least as strict as the shipped set, as Context states, so `UserPolicyNeverWeakensAVerdict` holds with no second rule.
A user declaration then behaves exactly as a shipped one does, which is one behavior to document.

**Alternatives considered:**

- Judge each file alone and take the stricter verdict: a user guarded declaration above a shipped write-through directory would then make that directory ask, so restating a shipped guarded location in the user policy would change shipped behavior.
  It also builds two policies on every hook call.

**Known limits:** a user block declaration at exactly the location of a shipped carve-out is a conflict under `ConflictingDeclarationsAreReported`, so it is reported at each session start.
The block wins at run time, as that requirement states.
The report names the file each declaration is in.

### Decision: AUserPolicyFailureKeepsTheShippedPolicy

**Chosen:** the loader validates the user policy apart from the shipped manifest.
When the user policy fails, the loader builds the `PathPolicy` from the shipped declarations, adds the user's block table where that table alone is valid, and sets `error` to a message that names the user policy file.
The hooks read `error` as they do today, so a gated call asks.
An absent file is not a failure; a file that exists and cannot be read is.

**Rationale:** the existing `error` field is the one route by which a hook learns of a load failure, and the user policy uses it unchanged.
Keeping the shipped declarations is the difference from a shipped-manifest failure, where no declarations remain.

**Alternatives considered:**

- Report at session start only, and run with the shipped policy: one notice, which Copilot CLI does not show at all, and then a session without the user's declarations.
- Ignore the invalid records and keep the valid guarded ones: a misspelled key would drop one location with no pressure to repair it.

### Decision: TheUserPolicyLocationIsInTheFloorByConstruction

**Chosen:** `PathPolicy._floor_directories` adds the directory of the user policy, as it adds the manifest's directory.
The directory is in the floor whether or not it exists.

**Rationale:** the location depends on `XDG_CONFIG_HOME`, so a shipped manifest entry cannot name it.
The floor's rules then apply with no new rule: a write asks, no grant applies, a read proceeds, and the removal of a directory above it asks.

**Known limits:** when `XDG_CONFIG_HOME` is set, `~/.config/sentinel/` is not in the floor, because no session with that environment reads it.

### Decision: TheSessionCheckCollectsEachLoadFailure

**Chosen:** `session-policy-checks.py` records the load failure of each policy file as a report line and continues to the harness settings.
It keeps its exit status for a load failure, and prints the settings findings before it exits.
`user_guide/session-start-report.qmd` gains the user policy's line.

**Rationale:** the two checks read different files.
`PolicyLoadFailureDoesNotStopTheReport` ends the limit `standalone-plugin-distribution` recorded on 2026-11-20.

### Decision: NestedSessionVariablesAreComparedByEffectiveValue

**Chosen:** `tool-vocabulary.toml` replaces each harness's `environment` list with two: `switch-variables`, and `location-variables`, a table from a variable's name to its default directory or to an empty string for no recorded default.
`XDG_CONFIG_HOME` is a location variable of every harness, with the default `~/.config`.
`CODEX_HOME`, `COPILOT_HOME`, and `PI_CODING_AGENT_DIR` have the defaults `~/.codex`, `~/.copilot`, and `~/.pi/agent`.
On 2026-11-29 each of those harnesses listed the same state with its variable unset and with it set to the default (`evidence/home-variable-default-probes.txt`).
That probe compares lists; it does not show a hook running, so a task runs one session of each harness with the variable set and checks that a Sentinel hook answers, and removes the default of a harness that fails.
`CLAUDE_CONFIG_DIR` has no default: with it set to `~/.claude`, Claude Code 2.1.330 reads its state file at `~/.claude/.claude.json` and not at `~/.claude.json`, so the session starts without the user's login state, MCP servers, and project settings (same evidence file).
`HOME` has no default.

`harness_commands` computes, for each named variable, the value the nested session gets:

- An assignment whose value is literal text, `~`, or a reference to a variable the command does not change resolves against the hook's environment.
- Any other value, and an append with `+=`, is unsettled.
- `unset NAME`, `env -u NAME`, and `env --unset=NAME` remove the variable; `env -i`, `env -`, and `env --ignore-environment` remove every variable.
- The last change in command order decides.

It refuses where a value is unsettled, or where the effective value differs from the hook's own.
Two location values are equal when `guarded_paths.spellings` gives them a common spelling.
Decided with the user on 2026-11-29.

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
