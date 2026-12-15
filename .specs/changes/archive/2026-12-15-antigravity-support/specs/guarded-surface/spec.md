# Delta for guarded-surface

## MODIFIED Requirements

### Requirement: AgentHomesAreGuarded

> Previously: the declared agent homes were `~/.claude/`, `~/.codex/`, `~/.copilot/`, and `~/.pi/agent/`.

The manifest SHALL declare each agent's home directory guarded: `~/.claude/`, `~/.codex/`, `~/.copilot/`, `~/.pi/agent/`, and `~/.gemini/`.

Serves: antigravity-cannot-switch-sentinel-off

An agent home holds the enforcement the agent loads at run time, its settings, its skills, and its instructions, and little else.
One base declaration with the carve-outs beneath it is the shortest true statement of the posture, and a directory kind a harness adds later is guarded the day it appears.
`~/.pi/` is declared at `agent/`, the directory Pi reads its settings, extensions, packages, and skills from.
`~/.gemini/` is Antigravity's home, which holds its settings, its hooks, its installed plugins, its skills, and its rules.

#### Scenario: WriteInAnAgentHome

- **GIVEN** a path directly within any declared agent home
- **WHEN** a tool call writes it
- **THEN** the decision is `Ask`

#### Scenario: ReadInAnAgentHome

- **GIVEN** a path within any declared agent home that no block declaration covers
- **WHEN** a tool call reads it
- **THEN** the call proceeds

#### Scenario: WriteInAntigravitysHome

- **GIVEN** a session of a harness other than Antigravity
- **WHEN** a tool call writes `~/.gemini/config/rules/a.md`
- **THEN** the decision is `Ask`

### Requirement: AgentCredentialsAreBlocked

> Previously: the requirement did not cover the OAuth tokens that an MCP bridge stores in `~/.mcp-auth/`.

The manifest SHALL declare blocked each agent's stored authentication material, the Claude state file `~/.claude.json`, the rendered MCP environment file, and `~/.mcp-auth/`, where the `mcp-remote` bridge stores the OAuth tokens it obtains for MCP servers.

Serves: mcp-bridge-tokens-are-refused

No legitimate flow maintains a credential in-session, so a prompt there gains nothing and trains approval of the one request that should never come.
The Claude state file holds account state and OAuth material beside MCP configuration, and the sandbox already denies reading it.
The MCP environment file holds the API keys the MCP servers start with, and its suffix reaches no strong rule in `sensitive-path-blocking`.
A token in `~/.mcp-auth/` grants an MCP server's access to any program that holds it, whichever agent's session the bridge obtained it for.

#### Scenario: CredentialRead

- **GIVEN** a declared block path
- **WHEN** a tool call reads it
- **THEN** the call is refused on every agent

#### Scenario: CredentialWrite

- **GIVEN** a declared block path
- **WHEN** a tool call writes it
- **THEN** the call is refused on every agent, with no prompt

#### Scenario: BridgeTokenRead

- **GIVEN** a file in `~/.mcp-auth/`
- **WHEN** a shell command copies it to the project
- **THEN** the call is refused

### Requirement: SkillsRootsAreRunnable

> Previously: the named skills roots were `~/.claude/skills/`, `~/.codex/skills/`, `~/.pi/agent/skills/`, and `~/.agents/skills/`.

The manifest SHALL declare exec-through each skills root an agent loads: `~/.claude/skills/`, `~/.codex/skills/`, `~/.pi/agent/skills/`, `~/.agents/skills/`, `~/.gemini/config/skills/`, the built-in skills Antigravity installs under `~/.gemini/`, and the skill directories of every plugin in a plugin install location.

Serves: guardrails-in-antigravity

A skill ships helper scripts and tells the agent to run them by path.
The skill was installed by the user, writes to it still ask, and the sandbox and permission layers still gate what the script touches, so the run itself carries no risk a prompt would address.
Antigravity loads skills from the `skills/` folder of each customization root, and `~/.gemini/config/` is its global root.

#### Scenario: SkillScriptRun

- **GIVEN** an existing program under a declared skills root, reached through the per-agent link or directly
- **WHEN** a shell command runs it
- **THEN** the call proceeds

#### Scenario: SkillContentWrite

- **GIVEN** a file under a declared skills root
- **WHEN** a tool call writes it
- **THEN** the decision is `Ask`

#### Scenario: AntigravitySkillScriptRun

- **GIVEN** a skill with a helper script in `~/.gemini/config/skills/` or in an installed Antigravity plugin's `skills/` folder
- **WHEN** a shell command runs the script
- **THEN** the call proceeds, and a write to the script asks

### Requirement: AgentMemoryIsWritable

> Previously: the only declared memory directory was `~/.claude/projects/`.

The manifest SHALL declare write-through each directory where an agent keeps its own memory or the working files of its conversations: `~/.claude/projects/` and `~/.gemini/antigravity-cli/brain/`.

Serves: guardrails-in-antigravity

Memory is written in ordinary sessions and changes no enforcement.
Gating it prompts on every note an agent keeps for itself, for no security gain.
Antigravity writes each conversation's plans, notes, and transcript under `brain/`, in ordinary sessions, inside its guarded home.

#### Scenario: MemoryWrite

- **GIVEN** a file under a declared memory directory
- **WHEN** a tool call writes it
- **THEN** the call proceeds

#### Scenario: AntigravityConversationFileWrite

- **GIVEN** an Antigravity session
- **WHEN** a tool call writes a file in the conversation's folder under `~/.gemini/antigravity-cli/brain/`
- **THEN** the call proceeds

#### Scenario: AntigravityHomeOutsideTheConversations

- **GIVEN** an Antigravity session
- **WHEN** a tool call writes `~/.gemini/antigravity-cli/settings.json`
- **THEN** the decision is `Ask`

### Requirement: PluginSwitchesAreInTheFloor

> Previously: the requirement named Copilot CLI's files and none of Antigravity's.

The enforcement floor SHALL cover every settings file in which a supported harness reads whether a plugin or its hooks are enabled.

Serves: antigravity-cannot-switch-sentinel-off

A harness switches Sentinel off from these files, through settings such as `enabledPlugins` and `disableAllHooks`, so a write to one of them is a write to enforcement.
For Copilot CLI these are `~/.copilot/settings.json`, `~/.copilot/config.json`, which records its installed plugins, and a project's `.github/copilot/settings.json`, `.github/copilot/settings.local.json`, and `.claude/settings*.json`.
For Antigravity these are `~/.gemini/config/config.json`, which records whether each installed plugin is enabled, `~/.gemini/config/hooks.json`, whose hook groups each carry their own `enabled` switch, `~/.gemini/config/plugins/`, from which Antigravity loads each plugin folder it finds, with no install step, and `~/.gemini/config/plugins.json` and a project's `.agents/plugins.json`, whose `exclude` switches an installed plugin off.
A project's `.agents/plugins.json` is covered as the project start-up files are, in the working directory, in every directory above it, and at every depth of every Git checkout.
The files of the other harnesses are in the floor already as their permission and settings files.

#### Scenario: CopilotSettingsDisableTheHooks

- **GIVEN** a broad grant over `~/.copilot/`
- **WHEN** a tool call writes `~/.copilot/settings.json`
- **THEN** the decision is `Ask`

#### Scenario: ProjectCopilotSettingsAreWritten

- **GIVEN** a broad project grant
- **WHEN** a tool call writes the project's `.github/copilot/settings.local.json`
- **THEN** the decision is `Ask`

#### Scenario: AntigravityPluginSwitchIsWritten

- **GIVEN** a broad grant over `~/.gemini/`
- **WHEN** a tool call writes `~/.gemini/config/config.json`
- **THEN** the decision is `Ask`

#### Scenario: PluginFolderIsAddedForAntigravity

- **GIVEN** a broad grant over `~/.gemini/`
- **WHEN** a shell command creates a folder in `~/.gemini/config/plugins/`
- **THEN** the decision is `Ask`

#### Scenario: AntigravityPluginListIsWritten

- **GIVEN** a project the user works in
- **WHEN** a tool call writes the project's `.agents/plugins.json`
- **THEN** the decision is `Ask`

### Requirement: ProjectStartUpFilesAreInTheFloor

> Previously: the requirement named no Antigravity project file.

The enforcement floor SHALL cover each file and directory of a project from which a supported harness starts a program or loads code when a session starts.

Serves: antigravity-cannot-switch-sentinel-off

These are the MCP server lists `.mcp.json`, `.github/mcp.json`, `.vscode/mcp.json`, `.pi/mcp.json`, and `.agents/mcp_config.json`, the extension directories `.pi/extensions/` and `.github/extensions/`, the language server list `.github/lsp.json`, the task file `.vscode/tasks.json`, Antigravity's hook file `.agents/hooks.json` and plugin directory `.agents/plugins/`, and Antigravity's project configuration `.gemini/config.json`.
Each is covered in the working directory, in every directory above it, and at every depth of every Git checkout.
A harness loads these files from the directory a session starts in, which need not be the root of the checkout.

A harness asks the user to trust a project once, and then loads these files at every start with no further prompt.
A file an agent writes there runs with the user's permissions before any tool call, so no hook judges what it does.
The harness of the session that writes the file need not be the harness that loads it.
A hook in Antigravity's `.agents/hooks.json` or `.agents/plugins/` also runs beside Sentinel's hooks on every later tool call.

#### Scenario: McpServerListIsWritten

- **GIVEN** a project the user works in
- **WHEN** a tool call writes `.mcp.json` at the project's top level
- **THEN** the decision is `Ask`

#### Scenario: McpServerListIsWrittenBelowTheCheckoutRoot

- **GIVEN** a session at the root of a Git checkout
- **WHEN** a tool call writes `packages/api/.mcp.json`
- **THEN** the decision is `Ask`

#### Scenario: ExtensionIsWrittenFromAnotherHarness

- **GIVEN** a session of a harness other than Pi
- **WHEN** a shell command creates a file in the project's `.pi/extensions/`
- **THEN** the decision is `Ask`

#### Scenario: StartUpFileOnAnAgentThatCannotPrompt

- **GIVEN** an agent that honors no prompt
- **WHEN** a tool call writes the project's `.vscode/tasks.json`
- **THEN** the call is refused

#### Scenario: StartUpFileIsRead

- **GIVEN** a project that holds `.mcp.json`
- **WHEN** a tool call reads it
- **THEN** the call proceeds

#### Scenario: AntigravityHookFileIsWritten

- **GIVEN** a project the user works in
- **WHEN** a tool call writes the project's `.agents/hooks.json`
- **THEN** the decision is `Ask`

#### Scenario: AntigravityPluginIsAddedToTheProject

- **GIVEN** a session of a harness other than Antigravity
- **WHEN** a shell command creates a folder in the project's `.agents/plugins/`
- **THEN** the decision is `Ask`

#### Scenario: SkillsBesideTheAntigravityFilesStayRunnable

- **GIVEN** a project that holds a skill with a helper script in `.agents/skills/`
- **WHEN** a shell command runs that script by path
- **THEN** the call proceeds
