# Whether Copilot CLI and VS Code run a root hooks.json

Run 2026-12-11 by the user, on macOS.
The script is `root-hooks-file-probe.sh` in the `refresh-configuration-floor` skill.

The probe plugin is laid out as Sentinel's will be: an Agent Plugins `plugin.json`, `.claude-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, Copilot's registration in `com.github.copilot/hooks/hooks.json`, and a `hooks.json` at the plugin root in Antigravity's format.
Each registration has a `SessionStart` hook and a `PreToolUse` hook.
Each hook names its script by an absolute path, so a hook that runs leaves a mark whatever its working directory.
The Copilot registration is the control.

## Results

| Harness             | How the plugin was loaded                                                       | Control hooks that ran       | Root hooks that ran |
| ------------------- | ------------------------------------------------------------------------------- | ---------------------------- | ------------------- |
| Copilot CLI 1.0.125 | `copilot plugin install` from a local marketplace, in a separate `COPILOT_HOME` | `SessionStart`, `PreToolUse` | none                |
| VS Code 1.147.0     | the plugin folder named in `chat.pluginLocations`                               | `SessionStart`, `PreToolUse` | none                |

In each harness the plugin loaded and its Copilot registration ran, and no hook from the root `hooks.json` ran.

## What this changes

`NoDefaultHooksFile` (`standalone-plugin-distribution`, 2026-11-27) kept a root `hooks.json` out of the plugin, because VS Code reads one for a plugin in Copilot's own format.
With an Agent Plugins `plugin.json` at the root, neither harness runs a root `hooks.json` in Antigravity's format at these builds.
The condition `RootRegistration` sets for adding the file holds.
