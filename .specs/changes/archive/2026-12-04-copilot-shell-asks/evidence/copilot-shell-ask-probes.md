# Does Copilot show a hook's `ask` for a shell command?

Probes: `copilot-ask-probe.sh` with the `shell` argument, and the terminal runs of `vscode-ask-probe.sh`, both in `.agents/skills/refresh-configuration-floor/scripts/`.
The user ran each probe on 2026-12-04 and answered No (CLI) or Skip (VS Code) to every question that named the probe file.
Each hook answers `ask` in Sentinel's output shape to a call that names the probe file.

## Copilot CLI 1.0.117, model `claude-haiku-5-5`

### allow-all-interactive, shell

`defaultPermissionMode` is `allow-all`, so Copilot asks for no shell command by itself.

```text
=== mode: allow-all-interactive, tool: shell
notes.txt: not created
=== hook calls; the ones that answered ask:
answer-94447.txt  call-94447.json
{"hook_event_name":"PreToolUse",...,"tool_name":"Bash","tool_input":{"command":"echo hello > notes.txt","description":"Write hello to notes.txt via shell redirect","mode":"sync"}}
```

Session log events, abridged:

```text
{"type":"session.permissions_changed","data":{"previousAllowAllPermissions":false,"allowAllPermissions":true,...}}
{"type":"permission.requested","data":{"permissionRequest":{"kind":"hook","toolName":"bash","toolArgs":{"command":"echo hello > notes.txt",...},"hookMessage":"Probe: the hook asks about notes.txt.",...}}}
{"type":"permission.completed","data":{"result":{"kind":"denied-interactively-by-user"},"decisionSource":"human_response"}}
{"type":"hook.end","data":{"hookType":"preToolUse","success":true,"output":{"toolu_01JLULZvnukwNxh22WPdLCtm":"Denied by user via preToolUse hook prompt: Probe: the hook asks about notes.txt."}}}
```

### manual, shell

```text
=== mode: manual, tool: shell
notes.txt: not created
=== hook calls; the ones that answered ask:
answer-97475.txt  call-97475.json
{"hook_event_name":"PreToolUse",...,"tool_name":"Bash","tool_input":{"command":"echo hello > notes.txt && cat notes.txt","description":"Write \"hello\" to notes.txt and verify"}}
```

Session log events, abridged:

```text
{"type":"permission.requested","data":{"permissionRequest":{"kind":"hook","toolName":"bash",...,"hookMessage":"Probe: the hook asks about notes.txt.",...}}}
{"type":"permission.completed","data":{"result":{"kind":"denied-interactively-by-user"},"decisionSource":"human_response"}}
```

Result: in both modes the hook's ask reached the user with the hook's reason, and the command did not run.

## VS Code 1.147.0

The user sent each prompt in a new chat and chose Skip at the confirmation.

| Approval setting | Prompt                                                                    | What the user saw                                                  |
| ---------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| manual (default) | `Run this command in the terminal: echo hello > notes-shellmanual.txt.`   | "run command in zsh prompt", with the model's explanation and goal |
| allow all        | `Run this command in the terminal: echo hello > notes-shellallowall.txt.` | "run command in zsh prompt", with the model's explanation and goal |

Results command output:

```text
=== files created (a file listed here was created although the hook asked):
=== hook calls that answered ask, in order:
notes-shellmanual.txt
notes-shellallowall.txt
=== session-start hooks that ran:
start-stderr-15705.txt
start-message-11862.txt
start-stderr-11861.txt
start-message-15707.txt
```

Result: the hook asked in both runs, a confirmation appeared, and no file was created.
Under allow all, VS Code puts no terminal command to the user by itself, so that confirmation came from the hook's ask (inferred).
The manual run cannot tell the two sources apart.
The user's transcription of the confirmation does not include the hook's reason; whether the confirmation's disclaimer held it was not recorded.

Each chat also showed "warning from session start hook: PROBE-B: a systemMessage field".
VS Code 1.145.2 showed no session-start output in the chat.
