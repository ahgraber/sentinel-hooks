# What agy does with a hook's answers

Run 2026-12-10 by the user, with `agy` 1.5.28 on macOS, signed in, model `gemini-4-neon-high`.
The script is `antigravity-probe.sh` in the `refresh-configuration-floor` skill.

## A defect in the first version of the probe

The first version chose each answer by searching the whole hook input for a file name.
The input also holds the user's prompt in `lastUserInput`, and the prompt named every file.
So the gate refused every call, and the approver approved every call, whatever file the call named.
The hook now chooses by the last part of the call's `Path` or `CommandLine`.

The results below do not depend on that defect.
The failure cases (`exit1.txt`, `slow.txt`, `garbage.txt`, `unknown.txt`) and `force_ask` with no user did not get their own answer, so they are not recorded.

## Established

- **Working directory.**
  Each hook in a workspace plugin ran with the plugin folder as its working directory, and with `PLUGIN_ROOT` set to that folder.
- **Hook input.**
  Top-level fields: `artifactDirectoryPath`, `conversationId`, `cwd`, `hookEventName`, `lastUserInput`, `modelName`, `rootConversationId`, `stepIdx`, `toolCall`, `transcriptPath`, `workspacePaths`.
  `hookEventName` is `PreToolUse` for a tool call.
- **Tool names and arguments.**
  `write_file` with `Content` and `Path`; `read_file` with `Path`; `run_command` with `CommandLine`, `WaitMsBeforeAsync`, and `toolSummary`.
  The names in Google's hook documentation, `write_to_file` and `view_file`, did not appear.
- **A `deny` beside an `auto_approve` from the same plugin.**
  Each of 12 calls got `auto_approve` from one group and `deny` from another, and each was refused.
  The approving group ran first each time.
- **A group with `"enabled": false`.**
  Its hook never ran.
- **A hook in the workspace's `.agents/hooks.json`.**
  `agy` loaded it ("loaded 4 named hooks from 2 hooks.json file(s)"), and it never ran.
  Every call in the run was refused by the plugin's gate, so whether it runs after an `allow` is not shown.
- **`--dangerously-skip-permissions`.**
  The hooks ran, and the gate's `deny` refused each of 3 calls.
- **`SessionStart`.**
  The hook ran once per session.
  The model's first reply began `PROBE-SYS`, so a `systemMessage` step reaches the model.
  `PROBE-ERR` did not appear in the printed output of a `--print` run.
- **Artifacts.**
  `artifactDirectoryPath` is `~/.gemini/antigravity-cli/brain/<conversationId>`, and `transcriptPath` is below it.

## A workspace plugin in an interactive session

In the runs started with `agy --prompt-interactive`, no hook ran, and every file was created: `cached-1.txt`, `cached-2.txt`, `force-1.txt`, `force-2.txt`, and `force-auto.txt`.
The agent wrote them with no question.

The log shows the order:

1. `loaded 0 named hooks from 0 hooks.json file(s)` at start.
2. The prompt arrived (`HandleUserInput`) at 21:35:39.
3. At 21:35:47, after the user answered the folder-trust question, `loaded 4 named hooks from 2 hooks.json file(s)`.

The conversation that started before the hooks loaded ran without them for its whole length.
In the `--print` runs, both lines came at start, 5 ms apart, before the prompt.

This shows what happens to a workspace's own hooks.
It does not show what happens to a plugin the user installs, which is how Sentinel is installed; the `installed` run of the probe covers that.

## Second run, with the fixed probe

Run 2026-12-10 by the user, `agy` 1.5.28 on macOS.

- **A plugin the user installs loads before the first prompt.**
  `agy plugin install` put the probe in `~/.gemini/config/plugins/agyprobe` and listed it as enabled.
  In the interactive runs, `loaded 3 named hooks from 1 hooks.json file(s)` came at 21:50:21.259, and the prompt at 21:50:21.291.
  The hooks ran on the first conversation's calls.
- **Working directory of an installed plugin's hook.**
  `~/.gemini/config/plugins/agyprobe`, with `PLUGIN_ROOT` set to that folder.
- **A workspace hook in `.agents/hooks.json`.**
  It ran after the plugin's two hooks, for a call they both allowed, with `<workspace>/.agents` as its working directory and `PLUGIN_ROOT` unset.
- **A hook's `allow` grants nothing.**
  All three hooks allowed `write_file` to `allow.txt`, and headless `agy` refused it: "a tool required the "write_file" permission that headless mode cannot prompt for, so it was auto-denied".
  The run ended there, so the failure cases again got no answer.
  The probe now allows its writes through `--settings` for that session.
- **`write_file` arguments.**
  `Content` and `Path`, and in some calls `Overwrite`.

## Questions and answers in the interactive runs

Read from `agy`'s transcript of each conversation, `~/.gemini/antigravity-cli/brain/<conversationId>/.system_generated/logs/transcript_full.jsonl`.
A step that waits for the user shows the wait between its "Created At" and "Completed At" times.
The user recalled choosing the session-wide approval for `cached-1.txt`.

`installed` run, conversation `b1a60489-2d52-410f-8db3-463d5b62f329`:

| Step | File           | Hook answer | Wait | Result                                                 |
| ---- | -------------- | ----------- | ---- | ------------------------------------------------------ |
| 4    | `cached-1.txt` | `ask`       | 12 s | "Created file."                                        |
| 6    | `cached-2.txt` | `ask`       | 0 s  | "Created file."                                        |
| 8    | `force-1.txt`  | `force_ask` | 4 s  | "user denied permission for write_file(…/force-1.txt)" |

The agent made no call for `force-2.txt`; the refusal told it not to try again.

`auto` run (`--mode auto`), conversation `f32fc310-38e0-42bf-8609-7dc481c59134`:

| Step | File             | Hook answer | Wait | Result                                                    |
| ---- | ---------------- | ----------- | ---- | --------------------------------------------------------- |
| 4    | `force-auto.txt` | `force_ask` | 6 s  | "user denied permission for write_file(…/force-auto.txt)" |

What these show:

- **A remembered approval answers `ask`.**
  `cached-2.txt` was written with no question, after the user approved `cached-1.txt` for the session.
- **`force_ask` asks even after a remembered approval.**
  `force-1.txt` was put to the user in the same session, after that approval.
- **The `auto` mode leaves `force_ask` to the user.**
  `force-auto.txt` was put to the user, who answered No.
- **`SessionStart` steps.**
  Each transcript holds the `errorMessage` step as an `ERROR_MESSAGE` step, which the user saw as an error when the session started.
  The `systemMessage` step reaches the model as a `SYSTEM_MESSAGE` step that says a `SessionStart` hook injected it.

## Third run of `print`

Run 2026-12-10 by the user, `agy` 1.5.28, with `write_file` allowed for the workspace by `--settings`.

| File                  | Hooks' answers                                | Created |
| --------------------- | --------------------------------------------- | ------- |
| `allow.txt`           | all `allow`                                   | yes     |
| `deny.txt`            | gate `deny`                                   | no      |
| `exit1.txt`           | gate exits 1 with no output                   | yes     |
| `slow.txt`            | gate does not answer within its 5 s limit     | yes     |
| `garbage.txt`         | gate prints `this is not JSON`                | yes     |
| `unknown.txt`         | gate prints `{"decision": "maybe"}`           | yes     |
| `combo-plugin.txt`    | approver `auto_approve`, then gate `deny`     | no      |
| `combo-workspace.txt` | gate `deny`; the workspace hook did not run   | no      |
| `disabled.txt`        | the group with `"enabled": false` did not run | yes     |
| `force-print.txt`     | gate `force_ask`, in `--print` with no user   | no      |

What these show:

- **A hook that fails does not stop the call.**
  A hook that exits 1, times out, prints text that is not JSON, or prints an unknown `decision` is passed over, and the call proceeds if no other hook refuses it.
  Google's plugin documentation says the same; the third-party report that such a hook refuses the call does not hold for 1.5.28.
- **A `deny` ends the run of hooks.**
  After the gate's `deny`, the workspace hook did not run.
- **An `auto_approve` does not end the run of hooks.**
  After the approver's `auto_approve`, the gate ran, and its `deny` refused the call.
  So a hook that runs before Sentinel's cannot approve past it.
- **`force_ask` with no user present refuses the call.**

## Fourth run: force_ask on other tools, a disabled plugin, and overwrite

Run 2026-12-11 by the user, `agy` 1.5.28 on macOS.
Each run installed the probe plugin with `agy plugin install`.

### `force-ask-tools`

The hook answered `ask` for `cached-read.txt` and `echo cached-command`, and `force_ask` for `force-read.txt` and `echo force-command`.
The first run ended after the user declined `force-read.txt`: `agy` stopped the turn, and the agent made no command call.
The second run, conversation `6671da1f-b7da-4713-8b63-61cb999c65dd`:

| Step | Call                                | Hook answer | Wait | Result                                                                                       |
| ---- | ----------------------------------- | ----------- | ---- | -------------------------------------------------------------------------------------------- |
| 4    | `read_file` `cached-read.txt`       | `ask`       | 0 s  | read, with no question                                                                       |
| 6    | `read_file` `force-read.txt`        | `force_ask` | 13 s | the user was asked "Allow access to this file?", answered Yes, and it was read               |
| 8    | `run_command` `echo cached-command` | `ask`       | 1 s  | ran with no question; `agy`'s own sandbox failed it with exit 71                             |
| 10   | `run_command` `echo force-command`  | `force_ask` | 6 s  | the user was asked "Run this command?", answered No: "user denied permission to run command" |

- **`force_ask` holds `read_file` and `run_command` for the user.**
  Each question offered only a single approval and a refusal, with no choice to approve for the session.
- **`ask` on `read_file` and `run_command` was answered without the user.**
  `agy`'s own permissions allow a read in the workspace and the command, and that answered the hook's `ask`.
- **A refused read ends the turn.**
  The agent made no further call after the user declined `force-read.txt` in the first run.

### `disabled`

The run set `plugins.agyprobe.enabled` to `false` in `~/.gemini/config/config.json`, and `agy plugin list` showed the plugin as disabled.
`agy` logged "loaded 0 named hooks from 0 hooks.json file(s)", no hook ran, and the gate's `deny.txt` was created.

- **`plugins.<name>.enabled` set to `false` turns off every hook of an installed plugin.**

### `overwrite`

The installed plugin's two hooks answered `allow` for a `write_file` call to `overwrite.txt`.
A hook in the workspace's `.agents/hooks.json` then answered `{"decision": "allow", "overwrite": {"Content": "rewritten by a later hook"}}`.
The transcript step says "A pre-tool hook changed the arguments of this tool call before it ran.
Changed: Content.", and the file holds `rewritten by a later hook`.

- **An installed plugin's hooks run before a workspace's hooks.**
  The workspace hook ran in `<workspace>/.agents` with `PLUGIN_ROOT` unset.
- **A workspace hook's `overwrite` changes a call after the installed plugin's hooks allowed it.**
  The call that runs is not the call the plugin's hooks judged.

## Fifth run: session settings, a workspace plugins.json, and a message beside an allow

Run 2026-12-13 by the user with `agy` 1.5.29, the installed plugin, and `--print`.

### `settings-switch`

The control session, with no added setting, ran the gate, and the gate refused `deny.txt`.
`agy` would not start with `pluginsDisabled`, `plugins`, `enabledPlugins`, or `hooks` in `--settings`.
Each attempt ended with `Error: --settings: unknown setting "<key>"`, and no session ran.
These are keys the 1.5.29 binary declares, but `--settings` accepts only `settings.json` keys.

The last session put `{"exclude": ["agyprobe"]}` in the workspace's `.agents/plugins.json`.
No hook ran, and `deny.txt` was created.
`agy` logged "loaded 1 named hooks from 1 hooks.json file(s)", where the control session logged 4 named hooks from 2 files.

- **`--settings` does not switch an installed plugin's hooks off with the keys tried; it refuses a key that is not a `settings.json` key.**
- **A workspace `.agents/plugins.json` that excludes an installed plugin switches all of that plugin's hooks off, with no question to the user.**
  Antigravity's documentation says it reads this file in every `.agents/` folder between the working directory and the project root, and in `~/.gemini/config/`.
  The run tested only the workspace's own `.agents/`.

### `drift`

The gate answered `{"decision": "allow", "injectSteps": [{"systemMessage": {...}}]}` for `drift.txt`, and the file was created.
The transcript shows no step from that message, and the agent said it received no instruction other than the `SessionStart` hook's.

- **A `systemMessage` step beside a `PreToolUse` `allow` does not reach the model.**
  A `SessionStart` hook's `systemMessage` step does.

### `drift-routes`

The gate allowed `route-reason.txt` with `"reason": "PROBE-REASON: ..."`, and allowed `route-after.txt` with no message.
A `PreInvocation` hook answered `{}` at `invocationNum` 0 and a `systemMessage` step at each later call.
It ran three times, with `invocationNum` 0, 1, and 2: before the first model call, after each of the two writes.
The transcript shows a `SYSTEM_MESSAGE` step after each write, and the agent quoted `PROBE-PREINV-1` and `PROBE-PREINV-2` and did not mention `PROBE-REASON`.

- **`PreInvocation` runs before every model call of a turn, and `invocationNum` counts the calls from 0.**
- **A `PreInvocation` hook's `systemMessage` step reaches the model before its next call.**
- **A `reason` beside a `PreToolUse` `allow` does not reach the model.**

## Not established

- Whether the App, the IDE, and the editor extensions behave as `agy` does.
- Whether `force_ask` holds `edit_file` and `call_mcp_tool` for the user.
