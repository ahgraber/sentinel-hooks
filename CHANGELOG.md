# Changelog

All notable changes to the Sentinel plugin are documented in this file.
Changes to the Pi extension are in [extensions/pi/CHANGELOG.md](extensions/pi/CHANGELOG.md).

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- Let Antigravity show its step checklist and current focus, and list, stop, or send input to its background commands.
- Let Antigravity run web searches.

## [0.2.0] - 2026-12-18

### Added

- Install Sentinel in Google Antigravity, which runs the same hooks and policy as the other agents.
- Ask before an agent changes Antigravity's settings, plugins, or hooks, and warn at session start when Antigravity's settings switch Sentinel off.

### Changed

- Let agents read the public CA certificate bundles of the operating system and of Nix, such as `/etc/ssl/cert.pem`, and name them to any tool, such as `curl --cacert` or `uv pip install --cert`; Sentinel refused them as private keys. A bundle you can change, such as Homebrew's or a virtual environment's `certifi` bundle, stays refused except as `curl --cacert` and similar options to a network command, and a write to any bundle is refused.
- Ask before a command that sets one of bash's own variables, an exported variable, or a program setting such as `LD_PRELOAD`, and then reads a guarded location.

### Fixed

- Refuse each Pi tool call when Sentinel's shared hook files cannot load or a hook's answer cannot be read.
- Ask before a Pi MCP tool call, or another call Sentinel does not otherwise judge, that holds a credential.
- Read a variable that a command sets as its value, so `SK=~/.claude/skills/review; cat $SK/SKILL.md` proceeds with no question.
- Judge a credential read, a guarded write, or a removal through such a variable as if the path were written out.
- Follow a `cd` that stands after a redirection.
- Read a `$HOME` reference whose name continues across a line break as bash does.
- Name the unknown program, not the assignment beside it, as the reason for a question.

## [0.1.1] - 2026-12-05

### Changed

- Write each Codex hook command with `~` for the home directory, so one `hooks.json` shared between computers with different home directories runs Sentinel's hooks on each; run `install-hooks.py` once after the update, and trust the hooks again in `/hooks` if Codex asks.

### Fixed

- Report a policy file at `~/.config/sentinel/guarded-paths.toml` that is a symbolic link to a missing file, or that lies beneath a symbolic link to a missing directory or beneath a file, as a policy that does not load; Sentinel loaded it as an empty policy, so every location it protected lost its protection with no report.

## [0.1.0] - 2026-12-01

### Added

- Install Sentinel as a plugin in Claude Code, Codex, GitHub Copilot CLI, GitHub Copilot in VS Code, and Pi, each from this repository's marketplace or git URL; every agent runs the same hooks and policy.
- Refuse reading credentials or sending them off the machine, gaining privileges, persistence, or remote control, destroying work that cannot be recovered, and calling a tool Sentinel does not know.
- Ask the user before changing Sentinel's installed copy or its settings, before destructive operations that have a legitimate use, and before reading what may be a credential; where an agent cannot ask, refuse instead.
- Ask the user before changing a project file that an agent loads when it starts: an MCP server list, an extension, an editor task file, an instruction file such as `AGENTS.md` or `CLAUDE.md`, an agent definition, a command, or a skill, at any depth in a Git or Jujutsu checkout.
- Report at session start each missing program Sentinel needs and each agent setting that turns its hooks off or lets something other than the user answer its questions.
- Protect your own locations with a policy file at `~/.config/sentinel/guarded-paths.toml`, which adds `guarded` and `block` locations in every agent and cannot remove any protection Sentinel ships with; a `**` in a path matches any number of directories, and `guarded-paths.template.toml` is a starting point.
- Report at session start a policy file that does not load, and ask before each action that changes a file until it is corrected.
- Refuse a command that starts another agent session with the agent's home or `XDG_CONFIG_HOME` moved or removed; a command that sets one to the value it already has proceeds.
- Judge a word quoted as `$'…'` that holds `\u`, `\U`, or `\c?` by both the word macOS `/bin/bash` passes and the word newer versions of bash pass, because the versions decode those escapes differently.
- Install Sentinel's hooks into Codex with `harnesses/codex/install-hooks.py`, because Codex does not run hooks from plugins in the standard plugin format.

[0.1.0]: https://github.com/ahgraber/sentinel-hooks/releases/tag/plugin-v0.1.0
[0.1.1]: https://github.com/ahgraber/sentinel-hooks/compare/plugin-v0.1.0...plugin-v0.1.1
[0.2.0]: https://github.com/ahgraber/sentinel-hooks/compare/plugin-v0.1.1...plugin-v0.2.0
[unreleased]: https://github.com/ahgraber/sentinel-hooks/compare/plugin-v0.2.0...HEAD
