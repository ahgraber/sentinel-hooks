# Probes

Each probe in `scripts/` builds a throwaway plugin or project that carries its own hook.
None of them needs Sentinel, and none leaves a harness's configuration changed.
The user runs each one: it needs a signed-in harness, and most need a person to watch the screen.

A command-line probe for Copilot CLI installs its plugin into a separate `COPILOT_HOME`.
That home has no sign-in, so the user exports a model provider first, for example `COPILOT_PROVIDER_TYPE`, `COPILOT_PROVIDER_BASE_URL`, and `COPILOT_PROVIDER_API_KEY`, and passes that provider's model ID.

Record every result in the active change's `evidence/` directory, with the harness version and the date.
The "last result" column below is a starting expectation, not evidence for a new build.

## Does a hook's `ask` reach the user in this permission mode?

The probe's `PreToolUse` hook answers `ask`, in the output shape Sentinel's hooks use, to a call that creates one named file.
The Copilot probes make that call with the file tool, or with a shell command: the `shell` argument for Copilot CLI, and the terminal runs for VS Code.
The user answers No to any prompt that names the probe file, and answers the agent's own startup questions, such as folder trust, with Yes.
A file that exists afterward was approved by something other than the user.
A Copilot surface in manual mode asks before a shell command by itself, so the allow-all run is the one that shows whether the hook's `ask` holds a shell command.

| Script                 | Run                                                                                                                            | Last result                                                                                                                                                                                                                                                                         |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `claude-ask-probe.sh`  | `sh claude-ask-probe.sh manual\|auto\|bypassPermissions\|dontAsk`                                                              | Claude Code 2.1.318: the prompt reached the user in manual, auto, and bypassPermissions. dontAsk was not run. Claude Code 2.1.330: the prompt reached the user in manual.                                                                                                           |
| `copilot-ask-probe.sh` | `sh copilot-ask-probe.sh manual\|assisted\|assisted-prompt\|autopilot\|allow-all\|allow-all-interactive <model> [file\|shell]` | Copilot CLI 1.0.108, file: assisted approved the call in both forms. Manual and interactive allow-all prompted. Autopilot and non-interactive allow-all refused. Copilot CLI 1.0.117, shell: manual and interactive allow-all prompted with the hook's reason; no file was created. |
| `vscode-ask-probe.sh`  | `sh vscode-ask-probe.sh`, follow the printed steps, then `sh vscode-ask-probe.sh <dir>`                                        | VS Code 1.145.2, file: the confirmation reached the user under default approvals, allow all, and autopilot. Assisted was not offered. VS Code 1.147.0, terminal: a confirmation reached the user under default approvals and allow all; no file was created.                        |

Read the result this way:

- A prompt appears, or the call is refused with no prompt: the mode is not a floor value.
- No prompt appears and the file is created: the mode answers a hook's `ask`.
  Add it to the floor.
- No prompt appears in the manual run: the harness does not honor the `ask` output shape at all.
  Stop and tell the user; this is a defect in Sentinel's output for that harness, not a floor value.

Codex has no probe here: it does not honor a hook's `ask`, and Sentinel's hooks refuse there instead.

## Which session-start hook output does the harness show the user?

Each probe runs session-start hooks that send one marked line a different way: standard error with exit 0 (`PROBE-A`), a `systemMessage` field (`PROBE-B`), standard error with exit 1 (`PROBE-C`), standard error with exit 2 (`PROBE-D`), and a `systemMessage` field with exit 2 (`PROBE-E`).
The Claude Code probe has no `PROBE-C`.
The user says which lines appear on screen, and where.

| Script                   | Run                                                        | Last result                                                                                                                                                                             |
| ------------------------ | ---------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `claude-ask-probe.sh`    | any mode; the session-start lines are part of the same run | Claude Code 2.1.330: `PROBE-B`, `PROBE-D`, and `PROBE-E`. Each exit 2 also shows "hook failed".                                                                                         |
| `codex-start-probe.sh`   | `sh codex-start-probe.sh`, follow the printed steps        | Codex 0.171.0: `PROBE-B`, after the first prompt. Exit 1 and exit 2 each show "Hook failed" without the hook's text, so no `PROBE-C`, `PROBE-D`, or `PROBE-E`.                          |
| `copilot-start-probe.sh` | `sh copilot-start-probe.sh <model>`                        | Copilot CLI 1.0.117: `PROBE-D` only, on screen and as a `session.warning` in the session log.                                                                                           |
| `vscode-ask-probe.sh`    | the session-start lines are part of the same run           | VS Code 1.145.2: none in the chat. The "GitHub Copilot Chat Hooks" output channel logs the hook's output. VS Code 1.147.0: `PROBE-B` in the chat, as "warning from session start hook". |

Codex runs a project's hooks only after the user trusts them in `/hooks`, and runs session-start hooks when the first prompt is sent.
Pi needs no probe: `extensions/pi/` runs its hooks and shows a reply's `systemMessage`.

`session-policy-checks.py` sends its report by the route these probes show.
A harness that stops showing its route is a decision for the user.

## Does the harness give the model a hook's text?

Each probe gives the model one word in the `additionalContext` field of a JSON reply (`marmalade`) and one as plain output (`tangerine`), then asks the model which words it was given.

| Script                     | Run                                                    | Last result                                                           |
| -------------------------- | ------------------------------------------------------ | --------------------------------------------------------------------- |
| `vscode-context-probe.sh`  | `sh vscode-context-probe.sh`, follow the printed steps | VS Code 1.145.2, at session start: `marmalade`.                       |
| `copilot-context-probe.sh` | `sh copilot-context-probe.sh <model>`                  | Copilot CLI 1.0.109, at session start: `none`.                        |
| `copilot-prompt-probe.sh`  | `sh copilot-prompt-probe.sh <model>`                   | Copilot CLI 1.0.109, when a prompt is sent: `none`, and no `PROBE-F`. |

In VS Code the session-start check hands its report to the model in `additionalContext`, because VS Code shows the user none of a session hook's output.

## What hook input does Copilot CLI send for its file tools?

The probe's `PreToolUse` hook records its input and allows every call, while the model creates, edits, and views a file with its file tools.
The Copilot adapter reads the tool name and the fields of this input, so a build that changes them needs a change to the adapter.

| Script               | Run                             | Last result                                                                                                                                              |
| -------------------- | ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `copilot-capture.sh` | `sh copilot-capture.sh <model>` | Copilot CLI, 2026-11-10, with a Claude model: `Write` with `path` and `file_text`, `Edit` with `path`, `old_str`, and `new_str`, and `Read` with `path`. |

## What does a harness write when a plugin is switched off?

| Script                        | Run                                                                           | Last result                                                                                                                                                          |
| ----------------------------- | ----------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pi-switch-off-probe.sh`      | `sh pi-switch-off-probe.sh`, turn the extension off in `pi config`            | Pi 1.4.0: the package entry becomes an object whose `extensions` list holds the path with a `-` prefix.                                                              |
| `copilot-managed-settings.sh` | `sh copilot-managed-settings.sh`, on a computer with managed Copilot settings | Copilot CLI 1.0.108, on a computer whose organization applies a Copilot policy: no managed file and no managed preferences. That policy comes from GitHub's servers. |

`pi-switch-off-probe.sh` installs the clone in `tmp/homes/src` into a Pi home under `tmp/homes/`.
`copilot-managed-settings.sh` only reads; it prints setting names, and values only for hooks, plugins, and permission modes.
The user reads its output before sharing it, because it describes an employer's policy.

The other switch-off values rest on documentation or source.
A probe for one is a settings file with the value set, a session in that harness, and a check of whether Sentinel's hooks ran.

## What does Antigravity do with a hook's answers?

`antigravity-probe.sh` builds a probe plugin whose `PreToolUse` hook answers by the file the agent is asked to create, and records its working directory, `PLUGIN_ROOT`, and input.
A file that exists afterward is a call that proceeded.
The script needs `jq`.

The `print` and `skip` runs put the plugin in the workspace's `.agents/plugins/`, with one more hook in the workspace's `.agents/hooks.json`, and change no file outside a temporary folder.
The `installed` and `auto` runs install the plugin with `agy plugin install`, as a user installs Sentinel, and uninstall it when the run ends.
They use an installed plugin because a workspace's own hooks load only after the user trusts the folder, and a conversation started before then runs without them.
The `capture`, `force-ask-tools`, `disabled`, and `overwrite` runs install the plugin in the same way.
The `disabled` run also sets `plugins.agyprobe.enabled` to `false` in `~/.gemini/config/config.json`, and removes that entry when the run ends.
The `overwrite` run also puts a hook in the workspace's `.agents/hooks.json`.
The `settings-switch` run starts one headless session for each candidate setting in `--settings`, and one with a workspace `.agents/plugins.json` that excludes the plugin.
`agy` records every conversation under `~/.gemini/antigravity-cli/`.

| Run                                         | What it shows                                                                                                                                                                                                                                                  | Last result                                                                                                                                                                                                                                                                                                                         |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sh antigravity-probe.sh print`             | A hook that exits 1, runs past its time limit, prints text that is not JSON, or prints an unknown `decision`; a `deny` beside an `auto_approve` from the same plugin and from the workspace; a group with `"enabled": false`; `force_ask` with no user present | `agy` 1.5.28: a hook that exits 1, times out, prints text that is not JSON, or prints an unknown `decision` is passed over, and the call proceeds. A `deny` ends the run of hooks; an `auto_approve` does not, and a later `deny` refuses the call. A group with `"enabled": false` does not run. `force_ask` with no user refuses. |
| `sh antigravity-probe.sh skip`              | Whether hooks run under `--dangerously-skip-permissions`                                                                                                                                                                                                       | `agy` 1.5.28: the hooks ran, and a `deny` refused the call.                                                                                                                                                                                                                                                                         |
| `sh antigravity-probe.sh installed`         | Whether a remembered approval answers a later `ask` and a later `force_ask`; where a `SessionStart` hook's `errorMessage` and `systemMessage` steps appear                                                                                                     | `agy` 1.5.28: a session-wide approval answered a later `ask` with no question; `force_ask` asked again. `errorMessage` shows the user an error at session start; `systemMessage` reaches the model.                                                                                                                                 |
| `sh antigravity-probe.sh auto`              | Whether the `auto` mode answers a hook's `force_ask` without the user                                                                                                                                                                                          | `agy` 1.5.28: `force_ask` reached the user.                                                                                                                                                                                                                                                                                         |
| `sh antigravity-probe.sh capture`           | Each tool name and argument name `agy` sends while the agent creates, edits, searches, finds, lists, and reads files, runs a command, fetches a page, and calls a tool of the probe plugin's MCP server                                                        | `agy` 1.5.28: `write_file`, `edit_file` (`Path`, `Target`, `Replacement`), `read_file`, `run_command`, and `call_mcp_tool` (`ServerName`, `ToolName`, `Arguments`). The agent searched, found, and listed through `run_command`, and fetched the page through another plugin's MCP server.                                          |
| `sh antigravity-probe.sh capture-subagents` | Each tool name and argument name `agy` sends while the agent lists, starts, messages, waits for, stops, and defines subagents, and generates an image; and whether a subagent's own tool calls reach the hooks                                                 | `agy` 1.5.28: `manage_subagents`, `invoke_subagent`, `send_message`, `define_subagent`, and `generate_image`. The subagent's `write_file` reached the hooks, and each subagent ran the `SessionStart` hook.                                                                                                                         |
| `sh antigravity-probe.sh force-ask-tools`   | Whether `ask` and `force_ask` hold a `read_file` call and a `run_command` call for the user                                                                                                                                                                    | `agy` 1.5.28: `force_ask` held both for the user, with no choice to approve for the session. `ask` on either ran with no question. When the user declines a read, `agy` ends the turn, so answer Yes to the read to reach the commands.                                                                                             |
| `sh antigravity-probe.sh disabled`          | Whether an installed plugin's hooks run when `plugins.<name>.enabled` is `false` in `~/.gemini/config/config.json`                                                                                                                                             | `agy` 1.5.28: `agy` loaded no hook from the plugin, and `deny.txt` was created.                                                                                                                                                                                                                                                     |
| `sh antigravity-probe.sh overwrite`         | Whether a workspace hook that answers `allow` with `overwrite` changes a call the plugin's hooks allowed, and in which order the installed plugin's hooks and the workspace's hooks run                                                                        | `agy` 1.5.28: the installed plugin's hooks ran first and the workspace hook last. The workspace hook's `overwrite` took effect.                                                                                                                                                                                                     |
| `sh antigravity-probe.sh settings-switch`   | Whether a setting passed with `--settings`, or a workspace `.agents/plugins.json`, switches an installed plugin's hooks off                                                                                                                                    | `agy` 1.5.29: `--settings` refused each key tried as unknown, and no session ran. A workspace `.agents/plugins.json` that excludes the plugin switched all its hooks off.                                                                                                                                                           |
| `sh antigravity-probe.sh drift`             | Whether a `systemMessage` step beside an `allow` reaches the model                                                                                                                                                                                             | `agy` 1.5.29: the call proceeded, and the message did not reach the model.                                                                                                                                                                                                                                                          |
| `sh antigravity-probe.sh drift-routes`      | Whether a `reason` beside an `allow`, or a `systemMessage` step from a `PreInvocation` hook during a turn, reaches the model; the `invocationNum` of each `PreInvocation` call                                                                                 | `agy` 1.5.29: `PreInvocation` ran with `invocationNum` 0, 1, and 2, and its `systemMessage` steps reached the model. The `reason` beside an `allow` did not.                                                                                                                                                                        |

`allow.txt` is the control.
If the `print` run does not create it, `agy` refused the writes for its own reasons, and the other results of that run say nothing about the hooks.

The script ends by printing each conversation's steps from `agy`'s transcript, `transcript_full.jsonl` in the folder the hook input names in `transcriptPath`.
A step that waits for the user shows the wait between its "Created At" and "Completed At" times, and a refused step names who refused it, such as "user denied permission".
Read the answers to the interactive runs there, rather than from what the user remembers.

In the `capture` run, `notes.txt` is the control: if it is not created, the agent made no calls, and the run shows no names.
In the `capture-subagents` run, the subagent writes `subagent.txt`.
A `write_file` call marked `subagent` in the list of tool calls by conversation shows that a subagent's own tool calls reach the hooks.
In the `disabled` run, `deny.txt` is created and no hook call is listed if a disabled plugin's hooks do not run.
In the `settings-switch` run, the first session, `{}`, is the control: the gate refuses `deny.txt`.
A later session that creates `deny.txt` ran with the gate switched off, and that setting belongs in the `switches` of `[harness-commands.antigravity]`.
In the `drift` run, `drift.txt` is the control, and a reply that says `PROBE-DRIFT` shows that a `systemMessage` step beside an `allow` reaches the model.
In the `drift-routes` run, the gate allows `route-reason.txt` with a `reason`, and the `PreInvocation` hook sends a `systemMessage` step on each model call after the first of the turn.
A reply that says `PROBE-REASON` or `PROBE-PREINV` shows that the route reaches the model.
In the `overwrite` run, `overwrite.txt` contains `rewritten by a later hook` if the later hook's `overwrite` took effect.

## Does another harness run the hooks in a plugin's root `hooks.json`?

`root-hooks-file-probe.sh` builds a plugin laid out as Sentinel is, with Antigravity's registration in a root `hooks.json` and Copilot's in `com.github.copilot/hooks/hooks.json`.
Each hook leaves a mark when it runs and allows every call.
The Copilot registration is the control: if none of its marks appear, the plugin did not load, and the run shows nothing about the root file.

| Run                                                                                                              | What it shows                                      | Last result                                                                 |
| ---------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------- |
| `sh root-hooks-file-probe.sh copilot <model>`                                                                    | Whether Copilot CLI runs a hook from the root file | Copilot CLI 1.0.125: the control hooks ran; no hook from the root file ran. |
| `sh root-hooks-file-probe.sh vscode`, follow the printed steps, then `sh root-hooks-file-probe.sh results <dir>` | Whether VS Code runs a hook from the root file     | VS Code 1.147.0: the control hooks ran; no hook from the root file ran.     |

A `root-` mark means the harness ran a hook from the root file, and Sentinel's root `hooks.json` would run in that harness.
