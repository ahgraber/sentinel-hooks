# Design: antigravity-support

## Context

- Antigravity reads one hook system in every surface: `hooks.json` files, with events `SessionStart`, `PreToolUse`, `PostToolUse`, `PreInvocation`, `PostInvocation`, and `Stop`.
  Facts below come from `evidence/plugin-layout.md` and `evidence/hook-probe.md` (`agy` 1.5.28, 2026-12-10) unless marked.
- Hook input is camelCase JSON: `toolCall.name`, `toolCall.args`, `conversationId`, `cwd`, `hookEventName`, `transcriptPath`, and others.
  `agy` sent `run_command` (`CommandLine`), `read_file` (`Path`), and `write_file` (`Path`, `Content`, `Overwrite`).
- A `PreToolUse` answer is exit 0 with JSON `{"decision": ..., "reason": ...}`.
  A hook that exits with a status other than 0, times out, prints text that is not JSON, or prints an unknown `decision` is passed over, and the call proceeds.
- A `deny` ends the run of hooks for a call; an `auto_approve` does not.
  How Antigravity combines a `force_ask` with a later `allow` is not known.
- A plugin's hooks are read only from `hooks.json` at the plugin root; `.antigravity-plugin/plugin.json` takes precedence over the shared `plugin.json`.
  Hook commands run in the plugin folder, and `PLUGIN_ROOT` is set on 1.5.28 but not on older builds.
- A `SessionStart` hook's `errorMessage` step is shown to the user as an error; its `systemMessage` step reaches the model.
- Claude Code's registration runs `session-tool-checks.sh` at session start, `git-baseline.sh init` on each prompt, eight hooks before a tool call (`block-dangerous-bash.sh`, `block-sensitive-paths.py`, `block-hook-tampering.py`, `git-baseline.sh check`, `block-destructive-ops.py`, `block-leaks.py`, `refuse-unlisted-tools.py`, `bash-command-validator.sh`), and `git-baseline.sh update` after a shell command.
- The shared Python hooks encode their decisions for the agent `AI_HOOK_AGENT` names.
  `hook_response.py` sends a `Warn` as exit 1 only to Claude Code and Pi; the shell hooks exit 0 or 2.
- `harnesses/pi/hook-dispatch.py` runs the shared Python hooks in one process, decodes each outcome, refuses on a crash, and keeps the most restrictive decision.
  Its tool mapping and its output format are Pi's; the rest is not.
- `go-rewrite` starts after this change is synced and replaces the Python hooks and adapters.

## Decisions

### Decision: OneAdapterAnswersEachEvent

**Chosen:** the registration runs one command per event, `harnesses/antigravity/antigravity-hook-adapter.py <event>`, with an empty matcher for `PreToolUse`.
For a tool call, the adapter maps the call onto the vocabulary, runs every shared hook Claude Code's registration runs for that tool, combines their decisions with `Block` over `Ask` over `Allow`, and writes one Antigravity answer.

**Rationale:** Antigravity passes over a hook that exits 2, which is how every shell hook refuses, so no shared hook can be registered directly.
Combining inside the adapter makes the verdict independent of how Antigravity combines a `force_ask` with a later `allow`, which is untested.
One process per call also means one refusal path when the adapter itself fails.

**Alternatives considered:**

- One registration entry per shared hook, each through the adapter, as Copilot does: the verdict would depend on Antigravity's untested combination of `force_ask` and `allow`, and each of the eight processes is a separate place where a failure lets the call through.

### Decision: SharedDispatchModule

Status: decided by the user, 2026-12-11.

**Chosen:** move the hook-running, decoding, and combining code of `harnesses/pi/hook-dispatch.py` into `plugins/sentinel/hooks/hook_dispatch.py`.
`hook-dispatch.py` keeps Pi's mapping and output, and the Antigravity adapter keeps Antigravity's.
The module takes an `exit_one` parameter that states how a hook's exit 1 is read: `"warn"`, the default, which allows the call with a notice, or `"failure"`, which refuses it as a crash does.
The parameter names the rule, not a harness: Pi keeps the default, and the Antigravity adapter passes `"failure"`, because Antigravity receives a `Warn` as exit 0.

**Rationale:** the Antigravity adapter needs the same decoding and combining, including the rule that a crash refuses.
Two copies drift, and a fix to one misses the other.
The blast radius is Pi's dispatcher and its tests; the module needs a mechanism-kind entry in the capability records `cross-agent-capability-parity` `EveryAgentImplementsEveryCapability` checks.

**Alternatives considered:**

- A copy in the Antigravity adapter: leaves Pi untouched, and leaves two copies of the decode-and-combine rules until `go-rewrite` replaces both.

### Decision: EncodingTranslation

**Chosen:** the adapter sets `AI_HOOK_AGENT=antigravity`, a name `hook_response.py` recognizes, and decodes each hook's outcome in the shared encoding:

| Hook outcome                                       | Decision | Antigravity answer                    |
| -------------------------------------------------- | -------- | ------------------------------------- |
| exit 0, no output                                  | Allow    | `{"decision": "allow"}`               |
| exit 0, `hookSpecificOutput` with `ask`            | Ask      | `{"decision": "force_ask", "reason"}` |
| exit 2                                             | Block    | `{"decision": "deny", "reason"}`      |
| any other status, other output, a crash, no answer | none     | `{"decision": "deny", "reason"}`      |

`Ask` is honored for the tools `[ask] antigravity` lists in `tool-vocabulary.toml`.
The list is `["Bash", "Read", "Write"]`, the tools the probes showed holding a `force_ask` for the user (`evidence/hook-probe.md`); `hook_response.py` encodes `Ask` as a refusal for every other tool until a probe adds it.
Antigravity is not added to `_WARN_CAPABLE`, so a `Warn` reaches the adapter as exit 0, and a hook that exits 1 has failed.
The adapter never writes `auto_approve`.

**Rationale:** the shared hooks already encode per agent and per tool; adding Antigravity as an agent keeps one encoding rule in `hook_response.py`.
Every status but 0 and 2 is a failure under Antigravity, so a refusal is the only safe reading (`hook-interface` `ExitCodes`).

**Alternatives considered:**

- Teach `hook_response.py` to write Antigravity's JSON directly: the shell hooks would still need translating, and the combined verdict needs one writer anyway.
- `ask` instead of `force_ask`: a session-wide approval answers a later `ask` without the user (probe).

### Decision: AnswerWithinTheHookTimeout

**Chosen:** the registration gives each command a 30-second `timeout`.
The adapter sets a 25-second deadline when it starts, through a `SIGALRM` timer, and writes `deny` when the deadline passes; each shell hook it runs gets the time that remains as its subprocess timeout.
`SENTINEL_HOOK_DEADLINE_SECONDS` can shorten the deadline, which the tests use, and cannot lengthen it.
The timer writes its answer straight to file descriptor 1 and ends the process, because a hook running in the process redirects `sys.stdout`.

**Rationale:** Antigravity lets the call proceed when a hook gives no answer in time, so the adapter must answer first.
The shared hooks run in the adapter's process, and only a signal interrupts one that hangs.
A variable that could lengthen the deadline past the registration's time limit would let a hanging hook's call proceed.

**Alternatives considered:**

- Run every hook as a subprocess with its own timeout: costs one interpreter start per Python hook, about 0.1 s each, and still needs an overall deadline.

### Decision: PayloadNormalization

**Chosen:** the adapter builds the payload the shared hooks read: `tool_name` from the vocabulary mapping of `toolCall.name`; `tool_input.command` from `CommandLine`; `tool_input.file_path` from `Path`, resolved against `cwd` when relative; `tool_input.content` from `Content`; `tool_input.old_string` and `tool_input.new_string` from `edit_file`'s `Target` and `Replacement`; `session_id` from `conversationId`; `cwd` and `hook_event_name` copied.
The other arguments stay in `tool_input`, as Copilot's adapter keeps them, so a hook that scans the whole call still sees them.
A tool name the vocabulary neither maps nor lists as passthrough is refused in the adapter, with the stop instruction, as Copilot's and Pi's adapters do; `refuse-unlisted-tools.py` is not run.
A payload that does not parse reaches every hook as it came (`cross-agent-capability-parity` `PayloadThatDoesNotParseReachesTheHook`); `block-destructive-ops.py` refuses it, so the combined answer is `deny`.

**Rationale:** the shared hooks read Claude Code's field names, and `cross-agent-capability-parity` `AdapterNormalizationIsTotal` puts the refusal of an unmapped tool in the adapter.

### Decision: PassthroughToolsAreScanned

**Chosen:** Antigravity's adapter and Pi's dispatcher run the shared Python hooks on a passthrough tool, under the harness's own name for it, with its arguments as `tool_input`.
The hooks that judge by tool name allow it, and `block-leaks.py` scans its arguments, as it does for Claude Code, which runs every hook on every tool, and for Copilot, whose adapter passes a passthrough tool to the hooks unchanged.
No shell hook runs, because each judges only the shell tools.
Under Antigravity the scan's `Ask` on a passthrough tool is a refusal, because `[ask] antigravity` holds no passthrough tool.

**Rationale:** `secret-access-blocking` `UniversalSecretScan` applies to every tool call, and an MCP call is where a credential leaves the machine.
**Rejected:** narrowing `UniversalSecretScan` to exclude passthrough tools, which would keep the harnesses judging the same call differently.
The user chose to scan passthrough tools, and to fix Pi in this change, on 2026-12-14.

### Decision: ToolNamesFromCapture

**Chosen:** before the vocabulary table is written, a capture run of the probe records every tool name and argument name `agy` sends while the agent edits, searches, lists, browses, and calls an MCP server.
The table maps each name seen and lists the rest as passthrough or refused.
Names from Google's documentation that no capture shows are not added.

**Rationale:** the documentation's names (`write_to_file`, `view_file`) differ from what `agy` 1.5.28 sent.
A name no table lists is refused, so a missing name fails safe.

### Decision: RootRegistration

**Chosen:** the plugin gains `.antigravity-plugin/plugin.json` and a root `hooks.json`, whose commands name the adapter as `./harnesses/antigravity/antigravity-hook-adapter.py`.
This reverses `NoDefaultHooksFile` from `standalone-plugin-distribution` (2026-11-27) for one file, and only after a probe shows that Copilot CLI and VS Code, at their current builds, run no hook from a root `hooks.json` beside an Agent Plugins manifest.

**Rationale:** Antigravity reads a plugin's hooks from no other file.
VS Code reads a root `hooks.json` only for a plugin in Copilot's own format, chosen when no other marker is found, and Sentinel's root manifest is an Agent Plugins marker; the probe checks that this still holds.
A relative command works on every `agy` build, where `${PLUGIN_ROOT}` does not.

**Alternatives considered:**

- An installer that writes `~/.gemini/config/hooks.json`, as Codex has: a step outside the harness, which `plugin-distribution` `EachSupportedHarnessInstallsSentinel` rules out where the harness can install hooks itself.

### Decision: SessionEvents

**Chosen:** `SessionStart` runs `session-tool-checks.sh`; the adapter sends its report as an `errorMessage` step, which the user sees, and as a `systemMessage` step, which tells the model to relay it.
`PreInvocation` runs before every model call of a turn, and its `invocationNum` counts them from 0.
At 0 it runs `git-baseline.sh init`; after that it runs `git-baseline.sh check`, as `DriftWarningBeforeEachModelCall` describes.
`PostToolUse` runs `git-baseline.sh update` for a shell command and answers `{}`.

**Rationale:** these are the events Claude Code's registration uses, under Antigravity's names.
`init` at every model call would move the baseline to the current HEAD between two tool calls, and the check would then find no drift, so `init` runs once per turn, as Claude Code's `UserPromptSubmit` does.
The probe shows the `errorMessage` route reaches the user.

### Decision: DriftWarningBeforeEachModelCall

**Chosen:** `git-baseline.sh check` runs at `PreInvocation` for each model call after the first of a turn, and the `additionalContext` it writes when HEAD has moved goes to the model as a `systemMessage` step in `injectSteps`.
The adapter's `PreToolUse` hooks do not include the check, and an `allow` answer carries no message.

**Rationale:** `git-baseline-drift` `DriftWarning` requires model-visible context before a mutating call.
In the 2026-12-13 probes with `agy` 1.5.29 (`evidence/hook-probe.md`), neither a `systemMessage` step nor a `reason` beside a `PreToolUse` `allow` reached the model, and a `PreInvocation` hook's `systemMessage` step at `invocationNum` 1 and 2 did.
Antigravity's guide says a `PostToolUse` answer can only replace a tool's result, which the hook never receives.
The warning reaches the model after one tool call and before it chooses the next, so a call the model chooses after HEAD moves is preceded by the warning.
HEAD that moves after the model chose a call and before that call runs is reported before the following model call, as Pi reports drift after the call.

**Alternatives considered:**

- A `systemMessage` step or a `reason` beside a `PreToolUse` `allow`: neither reached the model in the probe.
- A `force_ask` while HEAD has moved: the user sees the warning and the model does not, and every write asks until a shell command advances the baseline.
- A warning only at the first model call after a write: it drops warnings `DriftWarningPersistence` requires, and still cannot know the next call.

The user decided on 2026-12-13 that `git-baseline-drift` `DriftWarning` gains an exception for Antigravity beside Pi's, and that `ReadDoesNotQualify` does not apply to Antigravity.

### Decision: ConfigurationFloorValues

**Chosen:** `configuration-floor.toml` gains an `antigravity` harness that reads `~/.gemini/config/config.json`, `~/.gemini/config/plugins.json`, and each project's `.agents/plugins.json`.
It reports `plugins.sentinel.enabled` set to `false` in `config.json`, and an `exclude` entry in a `plugins.json` that names Sentinel's plugin folder.
An `exclude` entry names a folder by its name, or, with a `/`, by the end of its path, as Antigravity's guide describes; a new value kind, `excluded-plugin`, reads it.
No permission mode is reported: hooks ran under `--dangerously-skip-permissions`, and `force_ask` reached the user in the `auto` mode.

**Rationale:** the floor reports only values with evidence of an effect on Sentinel (`agent-configuration-floor` `SettingsThatDefeatTheHooksAreReported`).
The `disabled` probe (2026-12-11) showed that a disabled plugin's hooks do not run, and the `settings-switch` probe (2026-12-13) showed that a workspace `exclude` leaves the plugin unloaded.
`--settings` takes no key that switches plugins or hooks off, so a session setting adds no value.
A group's `"enabled": false` in Sentinel's own `hooks.json` is a write to the installed plugin, which the floor already guards.
No existing kind reads a list that names a plugin: `setting` compares a whole value in one file, and `plugin-entry` reads a table keyed by plugin name.

**Rejected:**

- A `contains` field on `setting`: it changes a kind every harness uses, reads one file where Antigravity reads every `plugins.json`, and misses an entry that names Sentinel by path.
- Leaving `exclude` unreported: `SettingsThatDefeatTheHooksAreReported` requires every value that stops the hooks, and the probe showed that `exclude` does.

The user chose the `excluded-plugin` kind on 2026-12-13.

### Decision: GuardedPathData

**Chosen:** `guarded-paths.toml` gains:

- guarded: `~/.gemini/`;
- enforcement floor: `~/.gemini/config/config.json`, `~/.gemini/config/hooks.json`, `~/.gemini/config/plugins/`, `~/.gemini/config/plugins.json`, and `{repo}/**/` plus working-directory entries for `.agents/hooks.json`, `.agents/plugins/`, `.agents/plugins.json`, `.agents/mcp_config.json`, and `.gemini/config.json`;
- write-through: `~/.gemini/antigravity-cli/brain/`;
- exec-through: `~/.gemini/config/skills/`, the built-in skills under `~/.gemini/antigravity-cli/builtin/` and `~/.gemini/antigravity/builtin/` (each with `skills/` and `contrib/skills/`), and `~/.gemini/config/plugins/*/skills/`;
- block: `~/.mcp-auth/`.

The skills roots follow `SkillsRootsAreRunnable`, as every other harness's do; the user decided this on 2026-12-11.
Antigravity's own guide names `~/.gemini/config/` as its global customization root, and skills load from a root's `skills/` folder; the built-in and plugin paths are where `agy` 1.5.28 installed them on the probe machine.

The installed plugin location `~/.gemini/config/plugins/` is also an install location for `guarded-surface` `InstalledEnforcementIsInTheFloor`.

A workspace `.agents/plugins.json` whose `exclude` names a plugin switched that installed plugin's hooks off in the 2026-12-13 probe (`evidence/hook-probe.md`), so `PluginSwitchesAreInTheFloor` covers it.
Antigravity's guide says it reads the file in every `.agents/` folder up to the project root and in `~/.gemini/config/`; the probe tested only the workspace's own `.agents/`.

## Architecture

```text
Antigravity (App, IDE, agy, extensions)
  └─ plugin: .antigravity-plugin/plugin.json + hooks.json (root)
       ├─ SessionStart  ─┐
       ├─ PreInvocation ─┤
       ├─ PreToolUse    ─┼─> harnesses/antigravity/antigravity-hook-adapter.py <event>
       └─ PostToolUse   ─┘        │  AI_HOOK_AGENT=antigravity, 25 s deadline
                                  │  map toolCall onto tool-vocabulary.toml (refuse if unlisted)
                                  ├─> hooks/hook_dispatch.py ─> shared Python hooks (in process)
                                  ├─> shared shell hooks (subprocess)
                                  │  combine: Block > Ask > Allow; failure = Block
                                  └─> stdout: {"decision": allow | force_ask | deny, "reason"}, exit 0
```

## Risks

- **The adapter fails before it can answer**, for example `uv` is missing or Python cannot start: Antigravity lets the call proceed.
  The session-start check cannot report a missing `uv`, because its hook also starts through `uv`.
  Mitigation: the user guide's limits page states the gap and points to the prerequisites.
  `go-rewrite` removes the `uv` dependency.
- **`agy` renames a tool**: the adapter refuses it until the vocabulary maps it.
  Mitigation: the refusal names the tool and the vocabulary file; the capture probe is rerun with `refresh-configuration-floor`.
- **A workspace hook that runs after Sentinel's rewrites an allowed call with `overwrite`**: the call that runs is not the call Sentinel judged.
  The probe shows that this happens: an installed plugin's hooks run first, and a workspace hook's `overwrite` takes effect.
  Mitigation: a write to `.agents/hooks.json` or `.agents/plugins/` asks the user, as a write to the other project start-up files does (decided with the user, 2026-12-11).
- **The App, the IDE, and the extensions differ from `agy`** in tool names or hook behavior: forum reports say IDE hooks sometimes do not fire.
  Mitigation: an IDE run of the probe before the change is verified; differences are recorded as limits.
- **The root `hooks.json` is read by another harness** in a later build.
  Mitigation: the probe task for `RootRegistration`, and the conformance check that each registration routes only its harness's spellings.

## Spec Changes

- `guarded-surface` `PluginSwitchesAreInTheFloor`: the list of Antigravity's files gains `~/.gemini/config/plugins.json` and a project's `.agents/plugins.json`, and the requirement gains the scenario `AntigravityPluginListIsWritten`.
  **Source:** the requirement's own statement, that the floor covers every file in which a harness reads whether a plugin is enabled, and the 2026-12-13 probe.
  **Approved by user:** 2026-12-13

- `git-baseline-drift` `DriftWarning`: an exception for Antigravity beside Pi's; `ReadDoesNotQualify` applies to agents other than Antigravity; the scenario `DriftBeforeTheNextModelCall` is added.
  **Source:** the user's decision of 2026-12-13, from the `drift-routes` probe.
  **Approved by user:** 2026-12-13

- `cross-agent-capability-parity` `AdapterNormalizationIsTotal`: an adapter runs the shared hooks on a passthrough tool; `DeclaredPassthroughToolProceeds` covers arguments no universal check objects to, and the scenario `PassthroughToolIsScanned` is added.
  **Source:** the user's decision of 2026-12-14, from a review finding that the requirement conflicted with `secret-access-blocking` `UniversalSecretScan`.
  **Approved by user:** 2026-12-14

## Verification Waivers

- **Requirement:** `plugin-distribution` `EachSupportedHarnessInstallsSentinel`, scenario `AntigravityInstall` **Reason:** installing and running a session needs a signed-in Antigravity, which the test suite does not have.
  **Manual evidence:** `evidence/install-antigravity.md`, recorded from the user's run of the documented command.
  **Recorded:** 2026-12-11
- **Requirement:** `plugin-distribution` `EachHarnessRunsOnlyItsOwnRegistration`, scenario `AntigravityRegistrationInAnotherHarness` **Reason:** needs signed-in Copilot CLI and VS Code sessions with Sentinel installed.
  **Manual evidence:** `evidence/root-registration.md`, recorded from the probe run.
  **Recorded:** 2026-12-11
- **Requirement:** `hook-interface` `ExitCodes`, scenarios `AllowUnderAntigravity` and `AskUnderAntigravityAfterASessionApproval` **Reason:** the outcome is what Antigravity shows the user, which needs a signed-in session.
  **Manual evidence:** `evidence/hook-probe.md` for the encodings; `evidence/install-antigravity.md` for Sentinel's own answers in a session.
  **Recorded:** 2026-12-11
