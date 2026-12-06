# Proposal: portable-codex-hook-commands

## Intent

The Codex hook installer writes each hook command into the user's Codex hook file with the full path of the installed copy.
That path holds the user's home directory, which differs between machines: `/Users/<name>` on macOS and `/home/<name>` on Linux.

A user who keeps the hook file in a settings repository, and links it into place on each machine, has one file for every machine.
The installer writes through the link, so the machine that ran the installer last decides the paths in the file.
On every other machine the paths name no file, and each entry refuses every Codex call until the user runs the installer there, which breaks the first machine again.

This change makes the commands the same text on each machine, for one version of Sentinel.

## User Stories

### Story: one-hook-file-for-every-machine

As the operator of Codex on several machines who keeps one hook file for all of them, I want the entries Sentinel writes to hold no path of one machine's home directory, so that each machine runs Sentinel's hooks from the file another machine wrote.

North star: "One policy holds for every agent."

## Scope

**In scope:**

- `plugin-distribution`: a new requirement on the text of the commands the Codex hook installer writes.
- `harnesses/codex/install-hooks.py`: the command it writes for a copy beneath the user's home directory.
- User guide: the install page says that one hook file serves machines with different home directories, and that each machine needs the same version.
- A changelog entry.

**Out of scope:**

- The version in the command.
  Machines that share a hook file must have the same version of Sentinel installed.
  A machine with another version refuses each Codex call and prints the installer's command, as it does today after an update.
- An installed copy outside the user's home directory, which `CODEX_HOME` can give.
  Its commands keep the full path.
- The states Codex records for each hook in its own settings.
  Codex names a state by the full path of the hook file, so a shared settings file holds one set of states for each home directory.
- Claude Code, Copilot, and Pi, whose hook registrations hold no path of the home directory.

## Approach

For a copy beneath the user's home directory, the installer writes the hook's path with `~` in place of the home directory.
The command replaces that `~` with the value of `HOME` when it runs.
The installer's own command, which an entry prints when its hook is missing, is written the same way, so a user can paste it into a shell on any machine.

An entry written by an earlier version of Sentinel holds the text that marks every entry of the installer, so the next install replaces it.

## Resolved Questions

- 2026-12-05 Only the home directory is made portable, and the version stays in the command.
  Decided with the user.
