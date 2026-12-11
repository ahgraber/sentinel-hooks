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
The list starts as `["Write"]`, the one tool the probe showed holding a `force_ask`; `hook_response.py` encodes `Ask` as a refusal for every other tool until a probe adds it.
Antigravity is not added to `_WARN_CAPABLE`, so a `Warn` reaches the adapter as exit 0.
The adapter never writes `auto_approve`.

**Rationale:** the shared hooks already encode per agent and per tool; adding Antigravity as an agent keeps one encoding rule in `hook_response.py`.
Every status but 0 and 2 is a failure under Antigravity, so a refusal is the only safe reading (`hook-interface` `ExitCodes`).

**Alternatives considered:**

- Teach `hook_response.py` to write Antigravity's JSON directly: the shell hooks would still need translating, and the combined verdict needs one writer anyway.
- `ask` instead of `force_ask`: a session-wide approval answers a later `ask` without the user (probe).

### Decision: AnswerWithinTheHookTimeout

**Chosen:** the registration gives each command a 30-second `timeout`.
The adapter sets a 25-second deadline when it starts, through `signal.alarm`, and writes `deny` when the deadline passes; each shell hook it runs gets the time that remains as its subprocess timeout.

**Rationale:** Antigravity lets the call proceed when a hook gives no answer in time, so the adapter must answer first.
The shared hooks run in the adapter's process, and only a signal interrupts one that hangs.

**Alternatives considered:**

- Run every hook as a subprocess with its own timeout: costs one interpreter start per Python hook, about 0.1 s each, and still needs an overall deadline.

### Decision: PayloadNormalization

**Chosen:** the adapter builds the payload the shared hooks read: `tool_name` from the vocabulary mapping of `toolCall.name`; `tool_input.command` from `CommandLine`; `tool_input.file_path` from `Path`, resolved against `cwd` when relative; `tool_input.content` from `Content`; `session_id` from `conversationId`; `cwd` and `hook_event_name` copied.
A tool name the vocabulary neither maps nor lists as passthrough is refused in the adapter, with the stop instruction, as Copilot's and Pi's adapters do; `refuse-unlisted-tools.py` is not run.

**Rationale:** the shared hooks read Claude Code's field names, and `cross-agent-capability-parity` `AdapterNormalizationIsTotal` puts the refusal of an unmapped tool in the adapter.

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
`PreInvocation`, which runs before each prompt, runs `git-baseline.sh init`.
`PostToolUse` runs `git-baseline.sh update` for a shell command and answers `{}`.

**Rationale:** these are the events Claude Code's registration uses, under Antigravity's names.
The probe shows the `errorMessage` route reaches the user.

### Decision: ConfigurationFloorValues

**Chosen:** `configuration-floor.toml` gains an `antigravity` harness that reads `~/.gemini/config/config.json` and reports `plugins.sentinel.enabled` set to `false`, once a probe shows that a disabled plugin's hooks do not run.
No permission mode is reported: hooks ran under `--dangerously-skip-permissions`, and `force_ask` reached the user in the `auto` mode.

**Rationale:** the floor reports only values with evidence of an effect on Sentinel (`agent-configuration-floor` `SettingsThatDefeatTheHooksAreReported`).
A group's `"enabled": false` in Sentinel's own `hooks.json` is a write to the installed plugin, which the floor already guards.

### Decision: GuardedPathData

**Chosen:** `guarded-paths.toml` gains:

- guarded: `~/.gemini/`;
- enforcement floor: `~/.gemini/config/config.json`, `~/.gemini/config/hooks.json`, `~/.gemini/config/plugins/`, and `{repo}/**/` plus working-directory entries for `.agents/hooks.json`, `.agents/plugins/`, `.agents/mcp_config.json`, and `.gemini/config.json`;
- write-through: `~/.gemini/antigravity-cli/brain/`;
- block: `~/.mcp-auth/`.

The installed plugin location `~/.gemini/config/plugins/` is also an install location for `guarded-surface` `InstalledEnforcementIsInTheFloor`.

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
  Mitigation: the session-start check reports a missing `uv`; the user guide's limits page states the gap.
  `go-rewrite` removes the `uv` dependency.
- **`agy` renames a tool**: the adapter refuses it until the vocabulary maps it.
  Mitigation: the refusal names the tool and the vocabulary file; the capture probe is rerun with `refresh-configuration-floor`.
- **A workspace hook that runs after Sentinel's rewrites an allowed call with `overwrite`**: the call that runs is not the call Sentinel judged.
  Mitigation: `.agents/hooks.json` and `.agents/plugins/` ask on write; a probe decides whether they move to a stricter class (open question in the proposal).
- **The App, the IDE, and the extensions differ from `agy`** in tool names or hook behavior: forum reports say IDE hooks sometimes do not fire.
  Mitigation: an IDE run of the probe before the change is verified; differences are recorded as limits.
- **The root `hooks.json` is read by another harness** in a later build.
  Mitigation: the probe task for `RootRegistration`, and the conformance check that each registration routes only its harness's spellings.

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
