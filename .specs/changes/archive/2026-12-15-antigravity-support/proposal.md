# Proposal: antigravity-support

## Intent

Google Antigravity runs coding agents in four surfaces: the Antigravity App, the Antigravity IDE, the `agy` command-line program, and the Antigravity extensions for other editors.
Sentinel does not support it, so an agent in any of these surfaces runs with none of Sentinel's guardrails.
An Antigravity agent can also write the homes, settings, and installed plugins of the harnesses Sentinel supports, and those writes are guarded today only because the other harnesses' sessions run Sentinel.

Antigravity has a hook system that every surface reads.
Its `PreToolUse` hook can refuse a tool call and can put a question to the user, and its `SessionStart` hook can show the user an error that the model does not see.
Sentinel can therefore apply the same policy in Antigravity that it applies in Claude Code, Codex, Copilot, and Pi.

## User Stories

### Story: guardrails-in-antigravity

As a user who runs agents in Antigravity, I want each tool call judged as Sentinel judges it in the other harnesses, so that the agent I pick does not decide which guardrails hold.

North star: "One policy holds for every agent."

### Story: antigravity-cannot-switch-sentinel-off

As a user who runs several harnesses, I want a write to Antigravity's settings, hook files, and plugins to ask me first, from every harness, so that no agent can turn Sentinel off in Antigravity without my decision.

North star: "An agent that can weaken another agent's guardrails has weakened its own."

### Story: antigravity-reports-what-defeats-sentinel

As a user of Antigravity, I want the session-start report to name each Antigravity setting that turns Sentinel's hooks off or answers Sentinel's questions without me, so that I know when the guardrails do not hold.

North star: "Degradation never grants more than the full encoding would."

### Story: mcp-bridge-tokens-are-refused

As a user who connects agents to MCP servers through `mcp-remote`, I want a read of the OAuth tokens it stores in `~/.mcp-auth/` refused, so that an agent cannot read or send those tokens.

North star: "Sentinel refuses credential access, exfiltration, privilege escalation, and persistence."

## Scope

**In scope:**

Antigravity is added to existing capabilities; the change adds no capability of its own.
Each Antigravity surface, the App, the IDE, `agy`, and the editor extensions, is covered through one Sentinel registration.

- `plugin-distribution`:
  - `EachSupportedHarnessInstallsSentinel`: Antigravity installs Sentinel through its own plugin mechanism, documented in the README and the user guide.
  - `EachHarnessRunsOnlyItsOwnRegistration`: Antigravity's registration is a `hooks.json` at the plugin root, which no other harness reads.
- `hook-interface`:
  - `ExitCodes`: Antigravity's encoding, with `Allow` as `allow`, `Block` as `deny`, and `Ask` as `force_ask`, each with exit 0, and a check that fails to answer encoded as `deny`.
- `guarded-surface`:
  - `AgentHomesAreGuarded`: `~/.gemini/`.
  - `PluginSwitchesAreInTheFloor`: `~/.gemini/config/config.json`, `~/.gemini/config/hooks.json`, `~/.gemini/config/plugins/`, `~/.gemini/config/plugins.json`, and a project's `.agents/plugins.json`.
  - `ProjectStartUpFilesAreInTheFloor`: `.agents/hooks.json`, `.agents/plugins/`, `.agents/mcp_config.json`, and `.gemini/config.json`.
  - `AgentMemoryIsWritable`: `~/.gemini/antigravity-cli/brain/`.
  - `AgentCredentialsAreBlocked`: `~/.mcp-auth/`.
- `git-baseline-drift`:
  - `DriftWarning`: Antigravity delivers the warning before each model call while HEAD differs, whatever tool the model calls next.

These need data and no change to a requirement's text, because each requirement already applies to every supported harness:

- `cross-agent-capability-parity` `AdapterNormalizationIsTotal` and `ToolVocabularyIsDeclared`: an `antigravity` table in `tool-vocabulary.toml`.
- `agent-configuration-floor` `SettingsThatDefeatTheHooksAreReported`: Antigravity's values in `configuration-floor.toml`, each with evidence.
- `hook-interface` `AdaptedInvocationsCarryTheAgentName`: the adapter names Antigravity, a name the shared hooks recognize.

Tooling: a probe script in the `refresh-configuration-floor` skill, with its results in this change's `evidence/` directory.

**Out of scope:**

- Windows.
  Antigravity runs there, and Sentinel does not; `windows-support` covers it.

## Approach

- Antigravity sends a payload in a shape no other harness uses: the tool call is in `toolCall.name` and `toolCall.args`, with argument names such as `CommandLine` and `Path` (`evidence/hook-probe.md`).
  The payload names no harness.
  Antigravity therefore reaches Sentinel's checks through an adapter, as Copilot in VS Code and Pi do.
  The adapter names the agent, maps each tool name, and turns each argument into the field Sentinel's checks read.
- `agy` 1.5.28 passes over a hook that exits with a code other than 0, runs past its time limit, prints text that is not JSON, or prints a `decision` it does not know, and the call proceeds (`evidence/hook-probe.md`).
  Every refusal is therefore expressed as exit 0 with `{"decision": "deny"}`.
  A check that fails to answer is also turned into `deny`, and the adapter answers before the hook's time limit.
  A failure before the adapter can answer, such as a missing `uv`, lets the call proceed; the session-start check reports a missing program, and the user guide states the limit.
- `Allow` is expressed as `allow`, which passes the call to the next hook and to Antigravity's own permission settings.
  Sentinel never answers `auto_approve`.
- `Ask` is expressed as `force_ask`.
  With `ask`, a session-wide approval answered a later call with no question; with `force_ask`, the user was asked again, in `--mode auto` too, and a call with no user present was refused.
- The tool vocabulary gets an `antigravity` table.
  `agy` 1.5.28 sent `run_command`, `read_file`, and `write_file`, which map to `Bash`, `Read`, and `Write`.
  Google's hook documentation names `view_file`, `write_to_file`, `replace_file_content`, and `multi_replace_file_content` instead; each spelling a surface is seen to send is mapped.
  Tools that no check judges, such as `list_dir` and `browser_*`, are listed as passthrough.
  MCP tools, which reach a hook as `call_mcp_tool` or as `mcp_<server>_<tool>`, are listed as passthrough by name pattern, as the other harnesses' MCP tools are.
- The session-start check reads `~/.gemini/antigravity-cli/settings.json` and `~/.gemini/config/config.json`, and reports a value only where a probe or Google's documentation shows its effect.
  Candidates: `toolPermission` set to `always-proceed`; `agentMode` set to `auto`; a Sentinel hook group with `"enabled": false`; `plugins.sentinel.enabled` set to `false`.
- The plugin gets `.antigravity-plugin/plugin.json` and a `hooks.json` at its root, the only places `agy` reads them (`evidence/plugin-layout.md`).
  `agy` reads `.antigravity-plugin/plugin.json` ahead of the shared `plugin.json`, so the shared manifest is unchanged.
- Each hook command names the adapter relative to the plugin root.
  Hook commands run in the plugin folder, as a probe on `agy` 1.5.28 shows, and older `agy` builds do not set `${PLUGIN_ROOT}` for them.
- The writable carve-out under `~/.gemini/` is `~/.gemini/antigravity-cli/brain/`, where each conversation's artifacts go.

## Dependencies

- `go-rewrite` replaces every hook with one Go program, and ports this change's adapter with the others.
  The specs, the tool-vocabulary table, the path declarations, the configuration-floor entries, and the probe carry over unchanged.

## Open Questions

- Which tool names the App, the IDE, and the editor extensions send, if they differ from `agy`'s.
- Whether IDE hooks fire reliably.
  Forum reports from August 2026 say IDE hooks sometimes do not fire.
- Whether the editor extensions read the same `~/.gemini/config/` files as the App, the IDE, and `agy`.
- Where Antigravity stores its own sign-in credentials, for the blocked class.

## Resolved Questions

- 2026-11-30 Surfaces: every Antigravity surface is supported, as for the other harnesses.
  Decided with the user.
- 2026-11-30 Questions: Sentinel's `Ask` is expressed as `force_ask`, so the user is asked each time, as in the other harnesses.
  Decided with the user.
- 2026-11-30 Install: Sentinel documents installation through Antigravity's own plugin mechanism.
  The user decides how it is run on each machine.
  Decided with the user.
- 2026-11-30 Probe: the probe lives in this repository, and its results are recorded in this change.
  Decided with the user.
- 2026-12-10 `~/.mcp-auth/` is declared blocked in this change.
  Decided with the user.
- 2026-12-10 Timing: this change is implemented now, in Python, before `go-rewrite`, so Antigravity agents get Sentinel's guardrails before the rewrite lands.
  `go-rewrite` ports the adapter with the others.
  Decided with the user.
- 2026-12-11 Root `hooks.json`: Copilot CLI 1.0.125 and VS Code 1.147.0 run no hook from a root `hooks.json` beside an Agent Plugins manifest (`evidence/root-registration.md`).
  The plugin gains the file, which reverses `NoDefaultHooksFile` from `standalone-plugin-distribution` (2026-11-27) for that one file, as `RootRegistration` states.
- 2026-12-11 Workspace hooks: a hook in `.agents/hooks.json` runs after an installed plugin's hooks, and its `overwrite` changes a call they allowed (`evidence/hook-probe.md`).
  A write to `.agents/hooks.json` or `.agents/plugins/` stays in the enforcement floor and asks the user, as a write to the other project start-up files does.
  Always refusing it would make these two paths stricter than start-up files that already run programs with the user's permissions.
  Decided with the user.
- 2026-12-11 Skills: Antigravity's skills roots run their helper scripts without a prompt, as every other harness's do: `~/.gemini/config/skills/`, its built-in skills, and the `skills/` folder of each plugin in `~/.gemini/config/plugins/`.
  Decided with the user.
- 2026-12-13 Plugin list: `~/.gemini/config/plugins.json` and a project's `.agents/plugins.json` are in the enforcement floor, because an `exclude` there switched an installed plugin's hooks off (`evidence/hook-probe.md`).
  Decided with the user.
- 2026-12-13 Drift: under Antigravity the drift warning reaches the model before each model call while HEAD differs, whatever tool the model calls next, so `DriftWarning` gains an exception beside Pi's and `ReadDoesNotQualify` does not apply to Antigravity.
  A `PreToolUse` answer that allows a call gives the model no message (`evidence/hook-probe.md`).
  Decided with the user.
- 2026-12-14 Install command: the user guide installs Sentinel with `agy plugin install https://github.com/ahgraber/sentinel-hooks/tree/main/plugins/sentinel`, the plugin's folder URL on GitHub.
  The repository root holds no plugin manifest, and `agy` skips the entry in Codex's `.agents/plugins/marketplace.json` because it has no URL.
  Decided with the user.
- 2026-12-14 Manual checks: the `agy` session in `evidence/install-antigravity.md` completes the install check, and the probe is not run in the Antigravity IDE.
  The user guide claims every Antigravity surface with no note that only `agy` was checked, on the user's assumption that Google keeps the surfaces alike.
  Decided with the user.
- 2026-12-14 Passthrough tools: the credential scan applies to passthrough tools, as `UniversalSecretScan` requires, so Antigravity's adapter and Pi's dispatcher run the shared hooks on them.
  Pi's dispatcher is fixed in this change.
  Decided with the user.
