# Tasks: antigravity-support

## 1. Evidence

Each probe runs through `.agents/skills/refresh-configuration-floor/scripts/antigravity-probe.sh`, reads the `agy` transcripts itself, and records its result in the named evidence file and in `references/probes.md`.
Groups 4 to 8 use these results; a result that contradicts the design goes back to the user before the dependent task starts.

- [x] 1.1 Add a `capture` mode to the probe that records every `toolCall.name` and argument name `agy` sends while the agent edits, searches, lists files, fetches a page, and calls an MCP server; run it and record the names in `evidence/tool-capture.md` (`ToolNamesFromCapture`).
- [x] 1.2 Add a `force-ask-tools` mode that answers `force_ask` for `run_command` and `read_file` after a session-wide approval; run it and record in `evidence/hook-probe.md` which tools hold the call for the user.
- [x] 1.3 Add a `disabled` mode that installs the probe plugin, sets `plugins.<name>.enabled` to `false` in `~/.gemini/config/config.json`, and records whether its hooks run; record the result in `evidence/hook-probe.md` (`ConfigurationFloorValues`).
- [x] 1.4 Add an `overwrite` mode with a plugin hook that answers `allow` and a workspace hook in `.agents/hooks.json` that rewrites the call; record which call runs and the hook order in `evidence/hook-probe.md`, and put the result to the user as the open question on the guarded class of `.agents/hooks.json` and `.agents/plugins/`.
- [x] 1.5 Write a probe that installs a plugin with an Agent Plugins manifest and a root `hooks.json` in Copilot CLI and VS Code, at their current builds, and records whether any hook from the root file runs; record the result in `evidence/root-registration.md` (`RootRegistration`).
  If either harness runs one, stop and return the decision to the user before group 7.

## 2. Encoding under Antigravity

- [x] 2.1 In `tests/shared/test_hook_response.py`, assert for `AI_HOOK_AGENT=antigravity` that `Ask` on `Write`, `Read`, and `Bash` is the `hookSpecificOutput` ask JSON with exit 0, `Ask` on `Edit` and on no tool is exit 2, and `Warn` is exit 0 with no output (`ExitCodes`, `WarnOnAgentThatDoesNot`, `AskOnAgentThatCannotPrompt`); see them fail.
  Task 1.2 showed `force_ask` holding `read_file` and `run_command`, so `Read` and `Bash` prompt.
- [x] 2.2 Add `antigravity` as an agent in `hook_response.py`, outside `_WARN_CAPABLE`, and `antigravity = ["Write"]` under `[ask]` in `tool-vocabulary.toml`, plus any tool task 1.2 shows holding a `force_ask`.

## 3. Shared dispatch module

- [x] 3.1 Run `tests/pi/test_hook_dispatch.py` and the `tests/pi/*.test.mjs` suites and record that they pass before the move.
- [x] 3.2 Move the hook-running, decoding, and combining code of `harnesses/pi/hook-dispatch.py` into `plugins/sentinel/hooks/hook_dispatch.py`; keep Pi's tool mapping and output in `hook-dispatch.py`, and give the module a docstring that states its contract.
- [x] 3.3 Add the module's mechanism-kind entry to the capability records `tests/shared/test_capability_coverage.py` reads, and rerun the tests of task 3.1 plus `test_capability_coverage.py` and `test_plugin_self_contained.py`.

## 4. Vocabulary

- [x] 4.1 Add `[mappings.antigravity]`, `[passthrough.antigravity]`, `[refused.antigravity]`, and `[harness-commands.antigravity]` to `tool-vocabulary.toml` from the names task 1.1 recorded, and no name the capture did not show.
  A second capture, `capture-subagents`, added the subagent tools and `generate_image` as passthrough.
  The capture showed no tool to refuse, and the loader requires a nonempty `refused` table, so `[refused.antigravity]` is not added.
  `[harness-commands.antigravity]` names `agy plugin disable` and `agy plugin uninstall`; `agy` ignores `ANTIGRAVITY_CONFIG_REL_DIR`, so `HOME` is its only location variable.
- [x] 4.2 Extend `tests/shared/test_tool_vocabulary.py` so that it checks the Antigravity tables like the other harnesses' (`AdapterNormalizationIsTotal`, `ToolVocabularyIsDeclared`).
  `tests/shared/test_tamper_gate.py` checks that `agy plugin disable` and `agy plugins uninstall` ask and that `agy plugin list` proceeds.

## 5. Adapter

Tests go in `tests/antigravity/test_antigravity_hook_adapter.py`, with a `conftest.py` that follows `tests/copilot/conftest.py`.
Each task names the write-site its test drives.

- [x] 5.1 Write `harnesses/antigravity/antigravity-hook-adapter.py` with the `uv` shebang: it reads the event argument and the payload, sets `AI_HOOK_AGENT=antigravity`, normalizes the payload (`PayloadNormalization`), runs the hooks through `hook_dispatch.py` and the shell hooks as subprocesses, combines Block over Ask over Allow, and writes one answer with exit 0.
- [x] 5.2 Test the combined answer: every hook allows → `"allow"`, never `"auto_approve"`; one ask on `Write` → `"force_ask"` with the reason; one block beside an ask → `"deny"` (`BlockUnderAntigravity`, `EveryHookJudgesTheToolOfTheCall`).
- [x] 5.3 Test the payload mapping: a relative `Path` reaches the hooks resolved against `cwd`, and a `run_command` reaches the shell hooks as `tool_input.command`, each giving the decision the same Claude Code call gets (`AdaptedInvocationsCarryTheAgentName`).
- [x] 5.4 Test the unlisted-tool path: a `toolCall.name` the vocabulary neither maps nor passes through is answered `"deny"` with the stop instruction and the vocabulary file named, and no hook runs (`AdapterNormalizationIsTotal`).
- [x] 5.5 Test the failure paths, one case each: a Python hook that raises, a Python hook that exits 1, a shell hook that exits 1, a hook that prints output no decoding accepts, and a payload that is not JSON each give `"deny"` (`CrashUnderAntigravity`).
- [x] 5.6 Test the deadline: with the deadline shortened through an environment variable the test sets, a Python hook that hangs and a shell hook that hangs each give `"deny"` within 3 seconds after the deadline (`NoDecisionUnderAntigravity`).
- [x] 5.7 Implement `SessionStart`: run `session-tool-checks.sh` and send its report as an `errorMessage` step and a `systemMessage` step; test that a missing program appears in both and that a clean report sends neither.
- [x] 5.8 Implement `PreInvocation` → `git-baseline.sh init` and `PostToolUse` → `git-baseline.sh update` for a shell command, answering `{}`; test each against `tests/claude/test_git_baseline.py`'s expectations.
- [x] 5.9 Run `git-baseline.sh init` only at a turn's first model call, and `git-baseline.sh check` at each later one, sending drift to the model as a `systemMessage` step; test that HEAD moved between two model calls reaches the model and that the next turn records a new baseline (`DriftBeforeTheNextModelCall`).
- [x] 5.9 Judge the Antigravity adapter against the shared verdict tables, as Copilot's and Pi's are, in `tests/antigravity/test_verdict_tables.py`.
  Each adapter's check lives in its own test folder.
  The routing check needs the registration, so it is task 7.4.

## 6. Guarded surface

- [x] 6.1 Add the `GuardedPathData` entries to `guarded-paths.toml` and `~/.gemini/config/plugins/` to the install locations.
- [x] 6.2 Add one case per new scenario to `tests/shared/guarded-path-cases.json`: `WriteInAntigravitysHome`, `BridgeTokenRead`, `AntigravityConversationFileWrite`, `AntigravityHomeOutsideTheConversations`, `AntigravityPluginSwitchIsWritten`, `PluginFolderIsAddedForAntigravity`, `AntigravityHookFileIsWritten`, and `SkillsBesideTheAntigravityFilesStayRunnable`.
  The table holds file writes only.
  `BridgeTokenRead` is in `tests/shared/test_tamper_gate.py`, whose hook runs with the test's home; the two broad-grant scenarios are in `tests/shared/test_enforcement_floor.py`; `SkillsBesideTheAntigravityFilesStayRunnable` is the existing `.agents/skills` case in `tests/shared/test_project_start_up_files.py`.
- [x] 6.3 Add `.agents/hooks.json`, `.agents/plugins/`, `.agents/mcp_config.json`, and `.gemini/config.json` to `tests/shared/test_project_start_up_files.py`, with `AntigravityPluginIsAddedToTheProject` as a shell-command case.
- [x] 6.4 Declare Antigravity's skills roots exec-through, and test that a helper script under each kind of root runs and a write to it asks (`AntigravitySkillScriptRun`).

## 7. Plugin distribution

- [x] 7.1 Add `.antigravity-plugin/plugin.json` and the root `hooks.json` with relative adapter commands and a 30-second `timeout`, and add the new manifest to the version files `just release-plugin` sets.
  `.gitignore` ignores every dot-directory it does not list, so `.antigravity-plugin/` is added to its list.
- [x] 7.2 Extend `tests/shared/test_plugin_manifests.py` so that the root `hooks.json` starts the adapter in the installed copy, the new manifest carries the shared version, and every registration other than the root `hooks.json` names no Antigravity spelling.
  The test that the plugin holds no root `hooks.json` loses that one case.
- [x] 7.3 Extend `tests/shared/test_capability_coverage.py` so that the Antigravity registration counts as running every enforcement hook through the adapter, as Pi's does through its dispatcher.
  A further test checks that the hooks the adapter runs before a tool call are the hooks Claude Code's registration runs.
- [x] 7.4 Add the root `hooks.json` to `tests/shared/test_registration_routing.py`, so that every Antigravity spelling reaches the hooks that judge its tool through the adapter.
- [x] 7.5 Add `~/.gemini/config/plugins.json` and a project's `.agents/plugins.json` to the enforcement floor, and test that a write to each asks (`AntigravityPluginListIsWritten`).

## 8. Configuration floor

- [x] 8.1 If task 1.3 shows that a disabled plugin's hooks do not run, add the `antigravity` harness and `plugins.sentinel.enabled = false` to `configuration-floor.toml` with the evidence date, and a case to `tests/shared/test_configuration_floor.py`; if not, record why no value is added.
- [x] 8.2 Report an `exclude` entry that names Sentinel in `~/.gemini/config/plugins.json` or a project's `.agents/plugins.json`, through a new `excluded-plugin` value kind, with cases for a name, a path suffix, and entries that name another plugin (`SentinelSwitchedOffInSettings`).

## 9. Documentation and manual evidence

- [x] 9.1 Add Antigravity to `README.md`, `user_guide/install.qmd`, `user_guide/asks-and-refusals.qmd`, and `user_guide/session-start-report.qmd`.
  The install command follows the form the user's skills repository documents: `agy plugin install` with the plugin's folder URL on the `main` branch; `agy plugin validate plugins/sentinel` passes with the shared `plugin.json` precedence warning.
- [x] 9.2 Add to `user_guide/limits.qmd`: a call proceeds when the adapter cannot start; `Ask` refuses on tools other than those `[ask] antigravity` lists; any difference task 9.4 finds.
  The first two are written; task 9.4 was not run, so it adds no difference.
- [x] 9.3 Have the user install Sentinel in `agy` with the documented command and run a session that writes, reads, and runs a command Sentinel judges; record it in `evidence/install-antigravity.md` (`AntigravityInstall`, `AllowUnderAntigravity`, `AskUnderAntigravityAfterASessionApproval`).
  The first run (2026-12-14) loaded the worktree's copy and showed `Ask` on a shell command; it did not install from GitHub or exercise the two `agy` permission scenarios.
  The user accepted this run as the install check on 2026-12-14.
- [x] 9.4 Have the user run the probe in the Antigravity IDE; record tool names and hook behavior that differ from `agy` in `evidence/hook-probe.md`.
  Not run: the user decided on 2026-12-14 not to install the Antigravity IDE.
- [x] 9.5 Draft the `[Unreleased]` entry in `CHANGELOG.md` with the `changelog` skill.
