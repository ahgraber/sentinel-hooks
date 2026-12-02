# Delta for path-matching

## ADDED Requirements

### Requirement: ARepositoryIsAGitOrJujutsuCheckout

The system SHALL treat a directory as the root of a repository where it holds a `.git` entry or a `.jj` entry, and a supplied path SHALL belong to the closest such directory at or above it.

Serves: a-project-starts-no-code-without-me, my-own-locations-are-protected

A Git worktree marks its root with a `.git` file, and a Jujutsu workspace marks its root with a `.jj` directory, with or without `.git` beside it.
`RepositoryContainment` judges a location by the repository that contains the path; this requirement says which directories are one.

A directory under neither marker is not a repository.
There, only the enforcement floor's declarations for the working directory and the directories above it apply to a project file, and a guarded declaration anchored at a repository covers nothing.
The user chose this bound on 2026-12-01: outside a repository, Sentinel holds the floor and asks for no other project file.

#### Scenario: JujutsuWorkspaceWithoutGit

- **GIVEN** a directory that holds `.jj` and no `.git`
- **WHEN** a tool call writes a location that a guarded declaration anchors at a repository, beneath that directory
- **THEN** the decision is `Ask`

#### Scenario: JujutsuWorkspaceColocatedWithGit

- **GIVEN** a directory that holds both `.jj` and `.git`
- **WHEN** a tool call writes a location that a guarded declaration anchors at a repository, beneath that directory
- **THEN** the decision is `Ask`, and that directory is the one repository root

#### Scenario: DirectoryThatIsNotARepository

- **GIVEN** a directory with neither `.git` nor `.jj` at or above it
- **WHEN** a tool call writes `AGENTS.md` there
- **THEN** the call proceeds
