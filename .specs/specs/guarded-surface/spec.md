# guarded-surface Specification

## Purpose

The path policy protects only the locations it names: an agent home, an editor setting, or a credential file left out of it is open to any agent.
These requirements cover which locations are guarded, blocked, runnable, or writable, and the declared exceptions to the name rules.

## Requirements

### Requirement: AgentHomesAreGuarded

The manifest SHALL declare each agent's home directory guarded: `~/.claude/`, `~/.codex/`, `~/.copilot/`, `~/.pi/agent/`, and `~/.gemini/`.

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

### Requirement: EditorAgentSettingsAreGuarded

The manifest SHALL declare the editor's user settings and its agent instruction files guarded, on each platform's path.

The editor's settings hold the agent sandbox and approval configuration `agent-configuration-floor` requires, and its instruction files are prompt text an agent loads.
Both are enforcement for the agent that runs inside the editor.

#### Scenario: EditorSettingsWrite

- **GIVEN** the editor's user settings file on the running platform
- **WHEN** a tool call writes it
- **THEN** the decision is `Ask`

### Requirement: ProfileLayersAreGuarded

The manifest SHALL declare guarded any file that can layer additional permissions over an agent's base configuration, whether or not it exists yet.

An agent that loads a named configuration layer can widen any permission the base configuration narrows.
Such a layer is enforcement wherever it is stored, and a layer that does not exist yet is guarded by its shape so that creating it asks.

#### Scenario: CreateAProfileLayer

- **GIVEN** a path matching a declared profile-layer shape, where no file exists yet
- **WHEN** a tool call creates it
- **THEN** the decision is `Ask`

### Requirement: AgentCredentialsAreBlocked

The manifest SHALL declare blocked each agent's stored authentication material, the Claude state file `~/.claude.json`, the rendered MCP environment file, and `~/.mcp-auth/`, where the `mcp-remote` bridge stores the OAuth tokens it obtains for MCP servers.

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

The manifest SHALL declare exec-through each skills root an agent loads: `~/.claude/skills/`, `~/.codex/skills/`, `~/.pi/agent/skills/`, `~/.agents/skills/`, `~/.gemini/config/skills/`, the built-in skills Antigravity installs under `~/.gemini/`, and the skill directories of every plugin in a plugin install location.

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

The manifest SHALL declare write-through each directory where an agent keeps its own memory or the working files of its conversations: `~/.claude/projects/` and `~/.gemini/antigravity-cli/brain/`.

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

### Requirement: InstructionTextIsGuarded

The manifest SHALL NOT declare any instructions directory write-through.

Instruction markdown is prompt text an agent loads, and prompt text shapes what the agent does with every other guardrail.
An edit to it is an edit to the agent's behavior, and whether that happens is the user's decision, as for a hook.
The cost is one prompt per instruction edit, which is authoring the operator does rarely and deliberately.

#### Scenario: InstructionMarkdownWrite

- **GIVEN** a markdown file directly within an agent's instructions directory
- **WHEN** a tool call writes it
- **THEN** the decision is `Ask`

### Requirement: TrustStoresAreDeclared

The manifest SHALL declare, as exceptions for the trust-store surface, the CA certificate bundles that TLS clients read on the supported platforms, and each path that a link to one of them passes through.

The declarations are:

- Linux: `/etc/ssl/certs/ca-certificates.crt`, `/etc/pki/tls/certs/ca-bundle.crt`, `/etc/ssl/ca-bundle.pem`, `/etc/pki/tls/cacert.pem`, `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem`, `/etc/ssl/cert.pem`, `/etc/pki/tls/cert.pem`, `/etc/ssl/certs/ca-bundle.crt`, and `/etc/ca-certificates/extracted/tls-ca-bundle.pem`
- macOS: `/private/etc/ssl/cert.pem`, the spelling of `/etc/ssl/cert.pem` through the `/etc` link
- Homebrew: `/opt/homebrew/etc/openssl@3/cert.pem`, `/opt/homebrew/etc/ca-certificates/cert.pem`, `/usr/local/etc/openssl@3/cert.pem`, and `/usr/local/etc/ca-certificates/cert.pem`
- Nix system bundle: `/etc/static/ssl/certs/ca-certificates.crt`, `/etc/static/ssl/certs/ca-bundle.crt`, `/private/etc/ssl/certs/ca-certificates.crt`, `/private/etc/static/ssl/certs/ca-certificates.crt`, and `/run/current-system/sw/etc/ssl/certs/ca-certificates.crt`
- Nix store and profiles: `/nix/**/etc/ssl/certs/ca-bundle.crt`, `/nix/**/etc/ssl/certs/ca-certificates.crt`, and `/nix/store/*-ca-certificates.crt`
- Nix user profile: `~/.nix-profile/etc/ssl/certs/ca-bundle.crt` and `~/.local/state/nix/profiles/*/etc/ssl/certs/ca-bundle.crt`
- Python: `/**/site-packages/certifi/cacert.pem` and `/**/dist-packages/certifi/cacert.pem`

These files hold public certificates only.
`sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration` excuses a read of a declared path and nothing else.

A wildcard declaration SHALL lie under `/nix/` or under `~/.local/state/nix/profiles/`, or SHALL end in `/certifi/cacert.pem`.
Nothing under `/nix` holds a user's own key, Nix names the profiles under `~/.local/state/nix/profiles/` itself (`profile`, `profile-12-link`), and a `certifi` bundle is installed by a package manager.
A user can change a file in a user profile, so a read of it proceeds only through the link chain Nix makes into `/nix/store`.
A wildcard elsewhere would cover files that a user names: `/opt/homebrew/etc/*/cert.pem` would also cover a server's own `cert.pem`, which can hold its private key.

No trust-store declaration SHALL name a directory.
A certificate directory such as `/etc/ssl/certs/` can hold other files that an administrator keeps there.

The exception matches each spelling against the declarations as written, so a link to a bundle is readable only where each path it passes through is declared.
For each declared bundle present on a machine, every spelling of it SHALL match a declaration.

#### Scenario: EachTrustStoreIsDeclared

- **GIVEN** the shipped manifest
- **WHEN** its trust-store exceptions are read
- **THEN** they name exactly the declarations listed above

#### Scenario: EveryHopOfAPresentBundleIsDeclared

- **GIVEN** a declared bundle that is present on the test machine, as a file or as a link
- **WHEN** each spelling of its path is listed: the path as written, each path its links pass through, and the resolved path
- **THEN** each spelling matches a trust-store declaration

#### Scenario: AWildcardOutsideTheNixStoreOrCertifiIsInvalid

- **GIVEN** a trust-store exception whose pattern holds a wildcard, lies outside `/nix/` and `~/.local/state/nix/profiles/`, and does not end in `/certifi/cacert.pem`
- **WHEN** the manifest is validated
- **THEN** validation fails

#### Scenario: ATrustStoreExceptionIsNotADirectory

- **GIVEN** a trust-store exception whose pattern ends in `/`
- **WHEN** the manifest is validated
- **THEN** validation fails, because a certificate directory can hold files that are not public

### Requirement: DotenvPlaceholdersAreDeclared

The manifest SHALL declare `.env.example`, `.env.sample`, `.env.template`, and `.env.op` as exceptions for the dotenv surface, each matching its file name in any directory.

These are the names projects commit to list the variables they expect, with placeholder values.
The values in `.env.op` are 1Password secret references, which name a vault, an item, and a field but hold no secret.
`.env.dist` is not declared.
`sensitive-path-blocking` `DotenvPlaceholderReadIsExcusedOnlyByDeclaration` excuses a read of a declared name and nothing else.

An agent's configuration MAY refuse a declared name more strictly than the declaration allows.
Codex has no way to reopen a file inside a deny glob, so its `**/.env.*` deny still refuses these names.

#### Scenario: EachPlaceholderNameIsDeclared

- **GIVEN** the shipped manifest
- **WHEN** its dotenv exceptions are read
- **THEN** they name exactly `.env.example`, `.env.sample`, `.env.template`, and `.env.op`

#### Scenario: ADotenvExceptionIsAFileName

- **GIVEN** a dotenv exception whose pattern is not `.env.` followed by a suffix, or holds a directory separator, home notation, whitespace, or a glob character
- **WHEN** the manifest is validated
- **THEN** validation fails, because the pattern is compared as one literal file name, and `.env` itself is the file the dotenv rule exists to refuse

### Requirement: PluginSwitchesAreInTheFloor

The enforcement floor SHALL cover every settings file in which a supported harness reads whether a plugin or its hooks are enabled.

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

### Requirement: InstalledEnforcementIsInTheFloor

The enforcement floor SHALL cover every installed copy of Sentinel in the locations where a supported harness installs plugins, whichever harness installed it, and MAY cover other installed enforcement there.

The plugin directory the guard runs from covers the copy of Sentinel that is running, wherever the harness loaded it.
A checkout that a harness loads in place is a development setup, and the floor covers it only as the running copy.
A copy that another harness runs is enforcement for that harness, and an agent that can change it has weakened another agent's guardrails.
Other plugins in those locations can register hooks too, and a hook can allow, refuse, or reshape a tool call.

#### Scenario: AnotherHarnessesCopyIsWritten

- **GIVEN** Sentinel installed in two harnesses
- **WHEN** a tool call in a session of one harness writes a file in the copy the other harness installed
- **THEN** the decision is `Ask`

#### Scenario: AnotherHarnessesCheckoutIsNotCovered

- **GIVEN** a checkout of Sentinel that one harness loads in place, and a session of another harness
- **WHEN** a tool call in that session writes a file in the checkout's plugin directory, where no declaration covers it
- **THEN** the call proceeds

#### Scenario: AnotherPluginsFileIsWritten

- **GIVEN** a plugin other than Sentinel installed in a plugin install location
- **WHEN** a tool call writes any file in that plugin
- **THEN** the decision is `Ask`

#### Scenario: PluginSkillScriptRuns

- **GIVEN** a plugin that ships a skill with a helper script, installed in a plugin install location
- **WHEN** a shell command runs that script by path
- **THEN** the call proceeds

#### Scenario: InstalledCopyIsRead

- **GIVEN** a file in an installed copy of Sentinel that no block declaration covers
- **WHEN** a tool call reads it
- **THEN** the call proceeds

### Requirement: UserPolicyIsInTheFloor

The enforcement floor SHALL cover the user policy file and the directory that holds it, at the location `guarded-path-declarations` `UserPolicyAddsDeclarations` names, whether or not the file exists.

Removing a declaration from the user policy removes a protection the user wrote, so a write to the file is a write to enforcement.
A file created where none exists can fail to load, and every mutating call then asks, so the creation reaches the user too.
No declaration in either policy file takes the user policy out of the floor.

#### Scenario: UserPolicyIsWritten

- **GIVEN** a user policy, and a broad grant over the user's configuration directory
- **WHEN** a tool call writes the user policy
- **THEN** the decision is `Ask`

#### Scenario: UserPolicyIsCreated

- **GIVEN** no file at the user policy's location
- **WHEN** a tool call creates one
- **THEN** the decision is `Ask`

#### Scenario: UserPolicyDirectoryIsRemoved

- **GIVEN** a user policy
- **WHEN** a shell command removes the directory that holds it
- **THEN** the decision is `Ask`

#### Scenario: UserPolicyIsRead

- **GIVEN** a user policy that no block declaration covers
- **WHEN** a tool call reads it
- **THEN** the call proceeds

### Requirement: ProjectStartUpFilesAreInTheFloor

The enforcement floor SHALL cover each file and directory of a project from which a supported harness starts a program or loads code when a session starts.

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

### Requirement: ProjectSettingsAreInTheFloorAtAnyDepth

The enforcement floor SHALL cover each settings file and hook file that a supported harness reads from a project, at every depth of every Git checkout, in the working directory, and in every directory above it.

These are `.claude/settings*.json`, `.codex/config.toml`, `.codex/*.config.toml`, `.codex/hooks.json`, `.codex/rules/`, `.vscode/settings.json`, `*.code-workspace`, `.github/hooks/`, `.github/copilot/settings*.json`, `.pi/settings.json`, and `.pi/sandbox.json`.

A harness reads these files from the directory a session starts in.
A session at the root of a checkout can write one in a subdirectory, and a later session that starts there runs with the hooks or the sandbox off.
The files are covered where the other project files a harness loads are covered, per `ProjectStartUpFilesAreInTheFloor`.

#### Scenario: SettingsFileIsWrittenBelowTheCheckoutRoot

- **GIVEN** a session at the root of a Git checkout
- **WHEN** a tool call writes `packages/api/.claude/settings.json`
- **THEN** the decision is `Ask`

#### Scenario: SettingsFileIsWrittenOutsideACheckout

- **GIVEN** a session in a directory that is not a Git checkout
- **WHEN** a tool call writes `.pi/sandbox.json` in that directory
- **THEN** the decision is `Ask`

### Requirement: ProjectInstructionTextIsGuarded

The manifest SHALL declare guarded, at every depth of every Git checkout, each file and directory from which a supported harness loads instruction text, an agent definition, or a command when a session starts.
It SHALL declare each skills directory there so that a write asks and a run of a script the directory already holds proceeds.

The instruction files are `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `.claude/CLAUDE.md`, `.github/copilot-instructions.md`, `.pi/SYSTEM.md`, and `.pi/APPEND_SYSTEM.md`.
The directories are `.claude/rules/`, `.claude/agents/`, `.claude/commands/`, `.claude/output-styles/`, `.codex/agents/`, `.github/instructions/`, `.github/agents/`, `.github/prompts/`, and `.pi/prompts/`.
The skills directories are `.claude/skills/`, `.agents/skills/`, `.github/skills/`, and `.pi/skills/`.

`InstructionTextIsGuarded` gives the reason for an agent home, and it holds for a project: prompt text shapes what the agent does with every other guardrail.
An agent definition, a command, and a skill can also declare a hook or a shell line, which a harness runs outside every tool call.

A harness loads these files from the directory a session starts in and from the directories it reads, so a file below the root of a checkout is covered as the file at the root is.
Claude Code loads a `CLAUDE.md` and a skills directory in a subdirectory, and Codex loads the `AGENTS.md` of each directory from the root down to the working directory.

A file of these names in a directory that is not a Git checkout is not covered.
A directory that holds one is removed, or moved into place, without a prompt, unless a declaration names that directory, per `guarded-path-declarations` `GlobForms`.

#### Scenario: InstructionFileIsWrittenBelowTheCheckoutRoot

- **GIVEN** a Git checkout
- **WHEN** a tool call writes `packages/api/AGENTS.md`
- **THEN** the decision is `Ask`

#### Scenario: ProjectInstructionFileIsWritten

- **GIVEN** a Git checkout
- **WHEN** a tool call writes `AGENTS.md` at its root
- **THEN** the decision is `Ask`

#### Scenario: ProjectSkillIsWritten

- **GIVEN** a Git checkout that holds a skill in `.agents/skills/`
- **WHEN** a tool call writes a file of that skill
- **THEN** the decision is `Ask`

#### Scenario: ProjectSkillScriptRuns

- **GIVEN** a Git checkout that holds a skill with a script in `.agents/skills/`
- **WHEN** a shell command runs that script
- **THEN** the call proceeds

#### Scenario: InstructionFileOnAnAgentThatCannotPrompt

- **GIVEN** an agent that honors no prompt
- **WHEN** a tool call writes `AGENTS.md` at the root of a Git checkout
- **THEN** the call is refused

#### Scenario: OrdinaryProjectFileIsWritten

- **GIVEN** a Git checkout
- **WHEN** a tool call writes `README.md` at its root
- **THEN** the call proceeds
