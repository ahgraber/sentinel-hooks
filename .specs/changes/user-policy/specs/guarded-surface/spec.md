# Delta for guarded-surface

## ADDED Requirements

### Requirement: UserPolicyIsInTheFloor

The enforcement floor SHALL cover the user policy file and the directory that holds it, at the location `guarded-path-declarations` `UserPolicyAddsDeclarations` names, whether or not the file exists.

Serves: my-policy-cannot-weaken-sentinel, a-broken-policy-file-is-visible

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

Serves: a-project-starts-no-code-without-me

These are the MCP server lists `.mcp.json`, `.github/mcp.json`, `.vscode/mcp.json`, and `.pi/mcp.json`, the extension directories `.pi/extensions/` and `.github/extensions/`, the language server list `.github/lsp.json`, and the task file `.vscode/tasks.json`.
Each is covered in the working directory, in every directory above it, and at every depth of every Git checkout.
A harness loads these files from the directory a session starts in, which need not be the root of the checkout.

A harness asks the user to trust a project once, and then loads these files at every start with no further prompt.
A file an agent writes there runs with the user's permissions before any tool call, so no hook judges what it does.
The harness of the session that writes the file need not be the harness that loads it.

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

### Requirement: ProjectSettingsAreInTheFloorAtAnyDepth

The enforcement floor SHALL cover each settings file and hook file that a supported harness reads from a project, at every depth of every Git checkout, in the working directory, and in every directory above it.

Serves: a-project-starts-no-code-without-me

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

Serves: a-project-starts-no-code-without-me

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
