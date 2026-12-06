# Design: portable-codex-hook-commands

## Context

`install-hooks.py` writes each hook command as `sh -c <script> <hook> <arguments>`.
`<hook>` is the full path of the hook in the installed copy, and the script reads it as `$0`: it runs the hook where the file can be executed, and otherwise prints a notice with the installer's command and exits 2.

Two readers depend on that form:

- The installer finds its own entries by the text `Sentinel: $0 is missing. Run:` in the command.
  An entry without that text is the user's, and the installer keeps it.
- `configuration_floor.py` finds the same text, then takes the fourth word of the command as the hook's path and reports the hook's file name.

Sentinel already refuses a command that starts a Codex session with `HOME` or `CODEX_HOME` moved, under `hook-tampering-blocking` `SessionsWithoutTheHooksAreRefused`.

## Decisions

### Decision: TheHomeIsReadWhenTheCommandRuns

**Problem:** the command must name the hook without the home directory, and the two readers above must still find the entry and the hook's name.

**Chosen:** for a copy beneath `Path.home()`, the installer writes `<hook>` as `~/` and the path beneath the home directory.
The word is quoted, so no shell expands the `~`.
The script builds the hook's path as `"$HOME${0#\~}"`, tests it, and runs it.
The notice keeps the text `Sentinel: $0 is missing. Run:`, so it prints the hook with `~`, and it prints the installer's command with `~` and with `*` for the version.
For a copy that is not beneath `Path.home()`, the installer writes the full path and the script it writes today, which runs `$0` as it is.

**Rationale:** the marker text and the position of the hook's path do not change, so the installer replaces the entries of an earlier version, and `configuration_floor.py` needs no change.
`sh` expands `${0#\~}` in every POSIX shell; a probe on 2026-12-05 ran the script under `sh`, `dash`, and `bash` with a home directory whose name holds a space.

**Alternatives considered:**

- Write `$HOME` in the command and let the shell expand it: the hook's path is an argument that `shlex.join` quotes, so no shell expands it.
  Leaving it unquoted breaks a home directory whose name holds a space.
- Build the path from `CODEX_HOME`: the copy lies beneath the Codex home, so this follows a moved Codex home too.
  Whether Codex passes `CODEX_HOME` to a hook is not verified, and the user chose the home directory.
- A second marker text for the new entries: the installer and `configuration_floor.py` would each match two texts.

## Risks

- **`HOME` is unset or wrong in the hook's environment**: the command finds no hook, refuses the call, and prints the installer's command.
  It does not run a hook from another place unless a file is at that place beneath the wrong home directory, and Sentinel refuses an agent's command that starts Codex with `HOME` moved.
- **Machines with different versions share the file**: every machine but the one that ran the installer last refuses each Codex call.
  The user guide says that the machines need the same version.
- **Codex's record of a trusted hook**: the command's text changes once, so Codex asks the user to trust Sentinel's hooks again after this update, as it does after each update today.
  This is inferred from the `trusted_hash` values in the user's Codex settings, and is not verified against Codex's source.
