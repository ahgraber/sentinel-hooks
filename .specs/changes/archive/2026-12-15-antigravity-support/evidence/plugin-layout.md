# How agy reads a plugin's manifest and hooks

Collected 2026-12-10 with `agy` 1.5.28 on macOS, from `agy plugin validate --json`.
Its help says it "checks a plugin the way the plugin loader reads it".
No hook ran: each run used an empty `HOME`, and `validate` needs no sign-in.
A result here is what the validator reports; `scripts/antigravity-probe.sh` in the `refresh-configuration-floor` skill checks the working directory with a hook that runs.

## Sentinel's plugin directory as it is

`agy plugin validate plugins/sentinel` reads the shared `plugin.json`, which declares the Agent Plugins 1.0.0 `$schema`, and counts 0 hooks.
It reports no error.
Its note: "declares the Agent Plugins 1.0.0 $schema: it loads as an Agent Plugins plugin while the enable-agent-plugins-spec flag is on, and as a native plugin otherwise".

`agy plugin validate` on the repository root fails: "no plugin.json found at the plugin root or in .antigravity-plugin or .gemini-plugin".

`agy plugin validate .agents/plugins/marketplace.json` fails: "plugin "sentinel" is skipped: source has no url".
The catalog is Codex's, and names the plugin by a local path.

## Four manifest layouts

Each layout holds one named hook group in `harnesses/antigravity/hooks.json`.

| Layout                                                                                              | Manifest read                     | Hooks | Finding                                                                    |
| --------------------------------------------------------------------------------------------------- | --------------------------------- | ----- | -------------------------------------------------------------------------- |
| `.antigravity-plugin/plugin.json`, and `hooks.json` at the plugin root                              | `.antigravity-plugin/plugin.json` | 1     | none                                                                       |
| `.antigravity-plugin/plugin.json` with `"hooks": "./harnesses/antigravity/hooks.json"`              | `.antigravity-plugin/plugin.json` | 0     | `unknown field "hooks" is ignored`                                         |
| Agent Plugins `plugin.json` with `"hooks": "./harnesses/antigravity/hooks.json"`                    | `plugin.json`                     | 0     | `unknown field "hooks" is ignored`                                         |
| Agent Plugins `plugin.json`, `.antigravity-plugin/plugin.json`, and `hooks.json` at the plugin root | `.antigravity-plugin/plugin.json` | 1     | `plugin.json`: `ignored: .antigravity-plugin/plugin.json takes precedence` |

The changelog built into the binary also says a `hooks/hooks.json` file "isn't read".
`agy` reads a plugin's hooks from `hooks.json` at the plugin root only.

## A copy of Sentinel's plugin with an Antigravity manifest

A copy of `plugins/sentinel` with `.antigravity-plugin/plugin.json` and a root `hooks.json` validates with 1 hook group.
`.claude-plugin/`, `com.github.copilot/`, and the shared `plugin.json` draw no finding beyond the precedence note above.

The root `hooks.json` named three commands.
The validator's findings on them:

- `./harnesses/antigravity/missing.sh`: "doesn't exist.
  Hook commands run in the plugin folder".
- `sh "${PLUGIN_ROOT}/harnesses/antigravity/present.sh"`: "older versions of Antigravity don't set ${PLUGIN_ROOT} for hook commands, so the hook fails there.
  Hook commands run in the plugin folder, so use ./harnesses/antigravity/present.sh".
- `./harnesses/antigravity/present.sh`: no finding.

## What this changes

- Antigravity needs `.antigravity-plugin/plugin.json` and a `hooks.json` at the plugin root.
- `standalone-plugin-distribution` decided on 2026-11-27, in `NoDefaultHooksFile`, that the plugin holds no `hooks.json` at its root, because VS Code reads one for a plugin in Copilot's own format.
  VS Code picks that format only when it finds no other marker, and Sentinel's root `plugin.json` declares the Agent Plugins `$schema`, which VS Code reads first.
  Whether VS Code and Copilot CLI read a root `hooks.json` beside an Agent Plugins manifest is not checked against their current builds.
- A hook command can name its script relative to the plugin root.
