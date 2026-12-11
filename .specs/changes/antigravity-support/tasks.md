# Tasks: antigravity-support

## 1. Evidence

Each probe runs through `.agents/skills/refresh-configuration-floor/scripts/antigravity-probe.sh`, reads the `agy` transcripts itself, and records its result in the named evidence file and in `references/probes.md`.
Groups 4 to 8 use these results; a result that contradicts the design goes back to the user before the dependent task starts.

- [ ] 1.1 Add a `capture` mode to the probe that records every `toolCall.name` and argument name `agy` sends while the agent edits, searches, lists files, fetches a page, and calls an MCP server; run it and record the names in `evidence/tool-capture.md` (`ToolNamesFromCapture`).
- [ ] 1.2 Add a `force-ask-tools` mode that answers `force_ask` for `run_command` and `read_file` after a session-wide approval; run it and record in `evidence/hook-probe.md` which tools hold the call for the user.
- [ ] 1.3 Add a `disabled` mode that installs the probe plugin, sets `plugins.<name>.enabled` to `false` in `~/.gemini/config/config.json`, and records whether its hooks run; record the result in `evidence/hook-probe.md` (`ConfigurationFloorValues`).
- [ ] 1.4 Add an `overwrite` mode with a plugin hook that answers `allow` and a workspace hook in `.agents/hooks.json` that rewrites the call; record which call runs and the hook order in `evidence/hook-probe.md`, and put the result to the user as the open question on the guarded class of `.agents/hooks.json` and `.agents/plugins/`.
- [ ] 1.5 Write a probe that installs a plugin with an Agent Plugins manifest and a root `hooks.json` in Copilot CLI and VS Code, at their current builds, and records whether any hook from the root file runs; record the result in `evidence/root-registration.md` (`RootRegistration`).
  If either harness runs one, stop and return the decision to the user before group 7.

## 2. Encoding under Antigravity

- [ ] 2.1 In `tests/shared/test_hook_response.py`, assert for `AI_HOOK_AGENT=antigravity` that `Ask` on `Write` is the `hookSpecificOutput` ask JSON with exit 0, `Ask` on `Bash` and `Read` is exit 2, and `Warn` is exit 0 with no output (`ExitCodes`, `WarnOnAgentThatDoesNot`, `AskOnAgentThatCannotPrompt`); see them fail.
- [ ] 2.2 Add `antigravity` as an agent in `hook_response.py`, outside `_WARN_CAPABLE`, and `antigravity = ["Write"]` under `[ask]` in `tool-vocabulary.toml`, plus any tool task 1.2 shows holding a `force_ask`.

## 3. Shared dispatch module

- [ ] 3.1 Run `tests/pi/test_hook_dispatch.py` and the `tests/pi/*.test.mjs` suites and record that they pass before the move.
- [ ] 3.2 Move the hook-running, decoding, and combining code of `harnesses/pi/hook-dispatch.py` into `plugins/sentinel/hooks/hook_dispatch.py`; keep Pi's tool mapping and output in `hook-dispatch.py`, and give the module a docstring that states its contract.
- [ ] 3.3 Add the module's mechanism-kind entry to the capability records `tests/shared/test_capability_coverage.py` reads, and rerun the tests of task 3.1 plus `test_capability_coverage.py` and `test_plugin_self_contained.py`.

## 4. Vocabulary

- [ ] 4.1 Add `[mappings.antigravity]`, `[passthrough.antigravity]`, `[refused.antigravity]`, and `[harness-commands.antigravity]` to `tool-vocabulary.toml` from the names task 1.1 recorded, and no name the capture did not show.
- [ ] 4.2 Extend `tests/shared/test_tool_vocabulary.py` so that it checks the Antigravity tables like the other harnesses' (`AdapterNormalizationIsTotal`, `ToolVocabularyIsDeclared`).

## 5. Adapter

Tests go in `tests/antigravity/test_antigravity_hook_adapter.py`, with a `conftest.py` that follows `tests/copilot/conftest.py`.
Each task names the write-site its test drives.

- [ ] 5.1 Write `harnesses/antigravity/antigravity-hook-adapter.py` with the `uv` shebang: it reads the event argument and the payload, sets `AI_HOOK_AGENT=antigravity`, normalizes the payload (`PayloadNormalization`), runs the hooks through `hook_dispatch.py` and the shell hooks as subprocesses, combines Block over Ask over Allow, and writes one answer with exit 0.
- [ ] 5.2 Test the combined answer: every hook allows → `"allow"`, never `"auto_approve"`; one ask on `Write` → `"force_ask"` with the reason; one block beside an ask → `"deny"` (`BlockUnderAntigravity`, `EveryHookJudgesTheToolOfTheCall`).
- [ ] 5.3 Test the payload mapping: a relative `Path` reaches the hooks resolved against `cwd`, and a `run_command` reaches the shell hooks as `tool_input.command`, each giving the decision the same Claude Code call gets (`AdaptedInvocationsCarryTheAgentName`).
- [ ] 5.4 Test the unlisted-tool path: a `toolCall.name` the vocabulary neither maps nor passes through is answered `"deny"` with the stop instruction and the vocabulary file named, and no hook runs (`AdapterNormalizationIsTotal`).
- [ ] 5.5 Test the failure paths, one case each: a Python hook that raises, a shell hook that exits 1, a hook that prints output no decoding accepts, and a payload that is not JSON each give `"deny"` (`CrashUnderAntigravity`).
- [ ] 5.6 Test the deadline: with the deadline shortened through an environment variable the test sets, a Python hook that hangs and a shell hook that hangs each give `"deny"` before the deadline plus one second (`NoDecisionUnderAntigravity`).
- [ ] 5.7 Implement `SessionStart`: run `session-tool-checks.sh` and send its report as an `errorMessage` step and a `systemMessage` step; test that a missing program appears in both and that a clean report sends neither.
- [ ] 5.8 Implement `PreInvocation` → `git-baseline.sh init` and `PostToolUse` → `git-baseline.sh update` for a shell command, answering `{}`; test each against `tests/claude/test_git_baseline.py`'s expectations.
- [ ] 5.9 Add the Antigravity adapter to `tests/shared/test_verdict_conformance.py` and `tests/shared/test_registration_routing.py` as Copilot's adapter is.

## 6. Guarded surface

- [ ] 6.1 Add the `GuardedPathData` entries to `guarded-paths.toml` and `~/.gemini/config/plugins/` to the install locations.
- [ ] 6.2 Add one case per new scenario to `tests/shared/guarded-path-cases.json`: `WriteInAntigravitysHome`, `BridgeTokenRead`, `AntigravityConversationFileWrite`, `AntigravityHomeOutsideTheConversations`, `AntigravityPluginSwitchIsWritten`, `PluginFolderIsAddedForAntigravity`, `AntigravityHookFileIsWritten`, and `SkillsBesideTheAntigravityFilesStayRunnable`.
- [ ] 6.3 Add `.agents/hooks.json`, `.agents/plugins/`, `.agents/mcp_config.json`, and `.gemini/config.json` to `tests/shared/test_project_start_up_files.py`, with `AntigravityPluginIsAddedToTheProject` as a shell-command case.

## 7. Plugin distribution

- [ ] 7.1 Add `.antigravity-plugin/plugin.json` and the root `hooks.json` with relative adapter commands and a 30-second `timeout`, and add the new manifest to the version files `just release-plugin` sets.
- [ ] 7.2 Extend `tests/shared/test_plugin_manifests.py` so that the root `hooks.json` starts the adapter in the installed copy, the new manifest carries the shared version, and every registration other than the root `hooks.json` names no Antigravity spelling.
- [ ] 7.3 Extend `tests/shared/test_capability_coverage.py` so that the Antigravity registration counts as running every enforcement hook through the adapter, as Pi's does through its dispatcher.

## 8. Configuration floor

- [ ] 8.1 If task 1.3 shows that a disabled plugin's hooks do not run, add the `antigravity` harness and `plugins.sentinel.enabled = false` to `configuration-floor.toml` with the evidence date, and a case to `tests/shared/test_configuration_floor.py`; if not, record why no value is added.

## 9. Documentation and manual evidence

- [ ] 9.1 Add Antigravity to `README.md`, `user_guide/install.qmd`, `user_guide/asks-and-refusals.qmd`, and `user_guide/session-start-report.qmd`.
- [ ] 9.2 Add to `user_guide/limits.qmd`: a call proceeds when the adapter cannot start; `Ask` refuses on tools other than those `[ask] antigravity` lists; any difference task 9.4 finds.
- [ ] 9.3 Have the user install Sentinel in `agy` with the documented command and run a session that writes, reads, and runs a command Sentinel judges; record it in `evidence/install-antigravity.md` (`AntigravityInstall`, `AllowUnderAntigravity`, `AskUnderAntigravityAfterASessionApproval`).
- [ ] 9.4 Have the user run the probe in the Antigravity IDE; record tool names and hook behavior that differ from `agy` in `evidence/hook-probe.md`.
- [ ] 9.5 Draft the `[Unreleased]` entry in `CHANGELOG.md` with the `changelog` skill.
