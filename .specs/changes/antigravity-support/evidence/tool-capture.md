# Which tool names agy sends to a hook

Run 2026-12-11 by the user, with `agy` 1.5.28 on macOS, signed in.
The script is `antigravity-probe.sh capture` in the `refresh-configuration-floor` skill.
The probe plugin was installed with `agy plugin install`, with an MCP server named `echo` that has one tool, `echo`.
Every hook allowed every call, and the run used `--dangerously-skip-permissions`.
The agent finished all nine steps of the prompt, and `notes.txt` was created and edited.

## Names the hooks received

| Tool name       | Argument names                                    | Step of the prompt                                                 |
| --------------- | ------------------------------------------------- | ------------------------------------------------------------------ |
| `write_file`    | `Content`, `Overwrite`, `Path`                    | create a file                                                      |
| `edit_file`     | `Path`, `Replacement`, `Target`                   | replace a word in a file                                           |
| `read_file`     | `Path`                                            | read a file; also read the schema of an MCP tool before calling it |
| `run_command`   | `CommandLine`, `WaitMsBeforeAsync`, `toolSummary` | search with `grep`, find with `find`, list with `ls`, run `echo`   |
| `call_mcp_tool` | `Arguments`, `ServerName`, `ToolName`             | fetch a page; call the probe's `echo` tool                         |

## What the run shows

- **Searching, finding, and listing go through `run_command`.**
  The agent used no separate search, find, or list tool.
- **An MCP tool reaches a hook as `call_mcp_tool`.**
  The server and tool are in its arguments, not in the tool name.
  No `mcp_<server>_<tool>` name appeared.
- **The page was fetched through an MCP server.**
  The agent called `read_url` on another installed plugin's MCP server, through `call_mcp_tool`.
  So the run shows no built-in fetch tool, and does not show whether `agy` has one.
- **The names in Google's hook documentation did not appear.**
  `write_to_file`, `view_file`, `replace_file_content`, and `multi_replace_file_content` were not sent.

## Second run: subagents and images

Run 2026-12-11 by the user, with `agy` 1.5.28, through `antigravity-probe.sh capture-subagents`, set up as the first run.
The agent finished all six steps, and the subagent created `subagent.txt`.

| Tool name          | Argument names                                                                                     | Sent by                          |
| ------------------ | -------------------------------------------------------------------------------------------------- | -------------------------------- |
| `manage_subagents` | `Action`, and `ConversationIds` to stop a subagent                                                 | the main agent                   |
| `invoke_subagent`  | `Prompt`, `Role`, `TypeName`                                                                       | the main agent                   |
| `send_message`     | `Message`, `Recipient`                                                                             | the main agent and each subagent |
| `define_subagent`  | `Description`, `EnableMCPTools`, `EnableSubagentTools`, `EnableWriteTools`, `Name`, `SystemPrompt` | the main agent                   |
| `generate_image`   | `AspectRatio`, `ImageName`, `Prompt`                                                               | the `image-generator` subagent   |
| `write_file`       | `Content`, `Overwrite`, `Path`                                                                     | the started subagent             |

- **A subagent's own tool calls reach the hooks.**
  The subagent's `write_file` call reached the installed plugin's hooks with a `conversationId` other than its `rootConversationId`.
  Each subagent also ran the plugin's `SessionStart` hook.
- **A defined subagent is not saved outside the conversation.**
  After the run, `probe-helper` appeared only in the conversation's transcript under `~/.gemini/antigravity-cli/brain/`, in no other file under `~/.gemini/`, and in no file in the workspace.
- **`generate_image` saved its image in the conversation's folder.**
  The image was written to `~/.gemini/antigravity-cli/brain/<conversationId>/`.

## Not established

- Whether `agy` has a built-in tool that fetches a page, or a browser tool, and what each is named.
- Which names the App, the IDE, and the editor extensions send.
