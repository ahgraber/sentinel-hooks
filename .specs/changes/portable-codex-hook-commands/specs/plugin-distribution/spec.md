# Delta for plugin-distribution

## ADDED Requirements

### Requirement: CodexHookCommandsHoldNoHomeDirectory

A command that the Codex hook installer writes for an installed copy beneath the user's home directory SHALL NOT hold the path of that home directory, and SHALL run the hook in the copy beneath the home directory of the user who runs Codex.

Serves: one-hook-file-for-every-machine

A user can keep one Codex hook file for several machines, and the home directory differs between them.
A command that holds one machine's home directory names no file on another.

The home directory of the user who runs Codex is the value of `HOME` in the environment of the hook.
The command still holds the version of the installed copy, so machines that share a hook file run the hooks only where that version is installed.

Where no hook is at the place the command names, the command SHALL refuse the call and SHALL print the installer's command in a form that holds no home directory.

A command for an installed copy outside the user's home directory SHALL name the copy by its full path.

#### Scenario: TwoHomeDirectoriesGiveTheSameCommands

- **GIVEN** one version of Sentinel installed at the same place beneath each of two home directories
- **WHEN** the user of each home directory installs Sentinel's hooks
- **THEN** the two hook files hold the same commands

#### Scenario: CommandRunsTheHookBeneathTheHomeOfTheRunningUser

- **GIVEN** a command that the installer wrote under one home directory, and the same version of Sentinel installed beneath a second home directory
- **WHEN** the command runs with `HOME` set to the second home directory
- **THEN** the hook in the copy beneath the second home directory runs, with the arguments the registration gives it

#### Scenario: NoCopyBeneathTheHomeOfTheRunningUser

- **GIVEN** a command that the installer wrote under one home directory, and a second home directory with no installed copy of that version
- **WHEN** the command runs with `HOME` set to the second home directory
- **THEN** the command exits with the status that refuses the call, and prints the installer's command with `~` for the home directory

#### Scenario: InstalledCopyOutsideTheHomeDirectory

- **GIVEN** an installed copy that is not beneath the user's home directory
- **WHEN** the user installs Sentinel's hooks
- **THEN** each command names the hook by its full path

#### Scenario: EntriesWithAFullPathAreReplaced

- **GIVEN** a Codex hook file that holds Sentinel's entries with the full path of a copy beneath the user's home directory
- **WHEN** the user installs Sentinel's hooks from that copy
- **THEN** the file holds each of Sentinel's hooks once, and no command holds the home directory
