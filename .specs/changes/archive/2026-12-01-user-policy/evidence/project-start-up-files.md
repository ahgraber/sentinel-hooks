# Project files a harness loads when a session starts

Collected 2026-11-30 from each harness's documentation and from the installed builds: Claude Code 2.1.330, Copilot CLI 1.0.117, and Pi 1.4.0.
Codex was read from documentation only.

"Checked" means the source sentence was read a second time for this record.
"Reported" means one reading of the documentation found it, and nobody read the source again.

## What each harness asks before it loads a project file

| Harness     | Prompt                                                                                | Asks again after a file changes                        | Status   |
| ----------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------ | -------- |
| Pi          | one trust decision for each directory, saved in `~/.pi/agent/trust.json`              | no                                                     | Checked  |
| Copilot CLI | one trust decision for each folder; subfolders of a trusted folder are trusted        | no                                                     | Checked  |
| Claude Code | one trust decision for each repository; one approval for each `.mcp.json` server name | no; an approval is stored by server name               | Reported |
| VS Code     | Workspace Trust, once for each folder                                                 | no                                                     | Reported |
| Codex       | project trust for each path; a review of each hook in `hooks.json`                    | only for a hook, whose definition Codex stores by hash | Reported |

Sources:

- Pi 1.4.0, bundled `docs/security.md`, "Understand project trust": "Project trust controls whether Pi loads most settings and resources supplied by a working folder."
  "Context files such as `AGENTS.override.md`, `AGENTS.md`, and `CLAUDE.md` load regardless of project trust unless you disable context loading."
- Copilot CLI 1.0.117, `copilot help permissions`: "Subfolders of a trusted folder are trusted.
  A -p run in an untrusted folder skips its workspace MCP servers and repository hooks".
- Claude Code, <https://code.claude.com/docs/en/mcp>: "Claude Code prompts for approval in interactive sessions before using project-scoped servers from `.mcp.json` files."
  "In `claude -p` runs, Agent SDK sessions, and cloud sessions outside a project's threads, Claude Code can't show that prompt: it loads project-scoped servers without asking."
- Claude Code, <https://code.claude.com/docs/en/hooks>: "Frontmatter hooks in a project skill follow the same workspace trust rule as hooks in settings files, so they can run under `-p` in a folder you haven't trusted."

## Files that start a program or load code

| File                                          | Loaded by                         | Status                                           |
| --------------------------------------------- | --------------------------------- | ------------------------------------------------ |
| `.mcp.json`                                   | Claude Code, Copilot CLI, VS Code | Checked for Claude Code; reported for the others |
| `.github/mcp.json`                            | Copilot CLI                       | Reported                                         |
| `.vscode/mcp.json`                            | VS Code                           | Reported                                         |
| `.pi/mcp.json`                                | Pi                                | Checked                                          |
| `.pi/extensions/`                             | Pi                                | Checked                                          |
| `.github/extensions/`                         | Copilot CLI                       | Reported                                         |
| `.github/lsp.json`                            | Copilot CLI                       | Reported                                         |
| `.vscode/tasks.json` with `runOn: folderOpen` | VS Code                           | Reported                                         |

## Files that instruct the agent, and files that can also declare a hook

| File                                                                                        | Loaded by                           | Status                                       |
| ------------------------------------------------------------------------------------------- | ----------------------------------- | -------------------------------------------- |
| `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`                                              | Pi, Codex, Claude Code, Copilot CLI | Checked for Pi; reported for the others      |
| `CLAUDE.local.md`, `.claude/CLAUDE.md`, `.claude/rules/`, `.claude/output-styles/`          | Claude Code                         | Reported                                     |
| `GEMINI.md`, `.github/copilot-instructions.md`, `.github/instructions/`, `.github/prompts/` | Copilot CLI, VS Code                | Reported                                     |
| `.pi/SYSTEM.md`, `.pi/APPEND_SYSTEM.md`, `.pi/prompts/`, `.pi/skills/`                      | Pi                                  | Checked                                      |
| `.claude/skills/`, `.claude/commands/` (hooks, `allowed-tools`, and shell lines in a skill) | Claude Code, Copilot CLI            | Checked for the hooks; reported for the rest |
| `.claude/agents/`, `.github/agents/` (hooks and MCP servers in an agent definition)         | Claude Code, Copilot CLI, VS Code   | Reported                                     |
| `.codex/agents/`                                                                            | Codex                               | Reported                                     |
| `.agents/skills/`, `.github/skills/`                                                        | Codex, Copilot CLI, Pi              | Reported                                     |

## Files below the root of a checkout

Checked 2026-12-01.

- Claude Code, <https://code.claude.com/docs/en/memory>: "CLAUDE.md and CLAUDE.local.md files in the directory hierarchy above the working directory are loaded at launch.
  Files in subdirectories load on demand."
- Claude Code, <https://code.claude.com/docs/en/skills>: "Claude Code loads project skills from `.claude/skills/` in the directory where you start it and in every parent directory up to the repository root".
  The same page lists "A project-root skill and a nested skill" with the result "Both load."
- Codex, <https://developers.openai.com/codex/guides/agents-md>: "Starting at the project root (typically the Git root), Codex walks down to your current working directory."
  "In each directory along the path, it checks for `AGENTS.override.md`, then `AGENTS.md`".
- Copilot CLI and Pi were not checked for files below the root.

Before the `**` entries, the hooks let each of these writes proceed from a session at the root of a checkout: `packages/api/AGENTS.md`, `packages/api/CLAUDE.md`, `packages/api/.mcp.json`, `packages/api/.pi/extensions/x.ts`, and `packages/api/.claude/skills/a/SKILL.md`.
A shell command the hooks could not read, `python3 -c "open('packages/api/AGENTS.md','w')"`, already asked, because its text names `AGENTS.md`.

The project settings files of the baseline floor had the same root-only form: a write to `packages/api/.claude/settings.json`, `packages/api/.codex/config.toml`, or `packages/api/.pi/settings.json` from a session at the root proceeded.
Each now has a `{repo}/**/` entry.

## Not covered by a declaration

- `.claude/workflows/`, which Claude Code runs only when the user names a workflow.
- `.agents/plugins/marketplace.json` and the plugin directories it names, which Codex reads; Codex reviews a plugin's hooks before it runs them.
- A script that a hook registration names at a path the project chooses.
- OPEN QUESTION: whether Codex installs the MCP servers that a skill's `agents/openai.yaml` names without a prompt.
- OPEN QUESTION: whether an extension in `.pi/extensions/` can run before Sentinel's checks in Pi.
