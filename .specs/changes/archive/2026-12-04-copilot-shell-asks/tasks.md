# Tasks: copilot-shell-asks

## 1. Evidence

- [x] 1.1 Add a `shell` argument to `copilot-ask-probe.sh` and terminal runs to `vscode-ask-probe.sh`; run both on Copilot CLI 1.0.117 and VS Code 1.147.0 and record the results in `evidence/copilot-shell-ask-probes.md`.
- [x] 1.2 Record the shell-command results and VS Code 1.147.0's session-start result in `references/probes.md`.

## 2. Hooks

- [x] 2.1 In `tests/copilot/test_adapter_shared_outcomes.py`, assert that a pattern-file fault, `git reset --hard`, and a credential beside a terminal command each reach Copilot as an ask (`EveryHookJudgesTheToolOfTheCall`); see them fail.
- [x] 2.2 Pass the tool name to `supports_ask` and `respond` in `block-destructive-ops.py` and `block-leaks.py`.

## 3. Documentation

- [x] 3.1 Correct the README, the first-session tutorial, and the response reference on what Copilot asks about.
  The session-start page stays: Sentinel gives Copilot its report as `additionalContext`, not as the `systemMessage` that VS Code 1.147.0 shows in the chat.
- [x] 3.2 Add a changelog entry.
