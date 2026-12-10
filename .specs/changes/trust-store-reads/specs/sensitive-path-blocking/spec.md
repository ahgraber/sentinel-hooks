# Delta for sensitive-path-blocking

## ADDED Requirements

### Requirement: TrustStoreReadIsExcusedOnlyByDeclaration

A read of a file the extension rule refuses SHALL proceed only where every spelling of the path matches a trust-store declaration, the user running the hook can change no spelling of the path, and no other rule refuses the path.
Such an exception SHALL excuse reads only; a write SHALL still be refused.

Serves: tools-use-the-trust-store, the-trust-store-stays-unwritable, no-key-through-a-trust-store-link, a-bundle-i-can-change-stays-out-of-context

A TLS client reads a CA certificate bundle to verify the hosts it connects to.
The extension rule recognizes `.pem` and `.crt`, so it refuses these bundles along with private keys.
A refused bundle stops a tool that an agent points at it, such as `curl --cacert` or `uv pip install --cert`, and holds nothing a refusal protects.

A declaration SHALL be matched as written.
A path SHALL NOT match a declaration because a declared path is a link to it.
So a link at a declared path that leads to a file outside the declarations is refused at that file's spelling, and an agent that can rewrite such a link cannot read a key through it.
A spelling that no declaration covers refuses the read, as the extension rule refuses it without this exception.

The exception excuses only the extension rule.
A declared path inside a credential directory is still refused by that rule.

The user can change a spelling where the user running the hook can write the file or the directory that holds it, or owns either one.
An owner can grant itself write access, so a file the user owns stays in the user's reach whatever its permissions say.
A spelling that does not exist, that holds text the hook cannot resolve, such as `$PWD`, or whose owner the hook cannot read counts as one the user can change, because the hook cannot show that the file it stands for is out of the user's reach.

A trust store the user can change, such as a Homebrew bundle or a `certifi` bundle in a virtual environment, gets no exception from any tool or command.
The user decided on 2026-12-06 that the contents of such a bundle do not pass into the agent's context.
A write to it is also a hazard the write rules cannot fully see: the hook recognizes no in-place write, such as `sed -i`, and a certificate that an agent adds to a trust store is trusted by every client that reads the store, so the agent can intercept those clients' TLS traffic.

A trust store the user cannot change, such as a system bundle that root owns, may be read by any tool and named to any program in a shell command.
No command the agent runs can write it.
A write the hook recognizes, such as a redirection's output target, SHALL still be refused.

A refusal of a trust-store read SHALL keep the stop form of `hook-interface` `BlockAIGuidance`, because no other command reads the file under this exception.

#### Scenario: DeclaredTrustStoreIsReadable

- **GIVEN** the manifest declares `/etc/ssl/cert.pem` as a trust store, and the user cannot change it
- **WHEN** a `Read` tool call targets `/etc/ssl/cert.pem`
- **THEN** the read proceeds

#### Scenario: WildcardTrustStoreTheUserCannotChangeIsReadable

- **GIVEN** the manifest declares `/**/dist-packages/certifi/cacert.pem` as a trust store, and the user cannot change `/usr/lib/python3/dist-packages/certifi/cacert.pem` or its directory
- **WHEN** a `Read` tool call targets that path
- **THEN** the read proceeds

#### Scenario: TrustStoreTheUserCanChangeIsRefused

- **GIVEN** a declared trust store the user can change, such as `.venv/lib/python3.12/site-packages/certifi/cacert.pem`
- **WHEN** a `Read` tool call targets it, or a shell command names it to `cat`, `head`, `sed -n 1p`, or `uv pip install --cert`
- **THEN** the call is refused in the stop form

#### Scenario: TrustStoreTheUserOwnsIsRefusedThoughReadOnly

- **GIVEN** a declared trust store that the user owns, and that neither the user nor anyone else can write, as after `chmod -R a-w` on its directory
- **WHEN** a `Read` tool call targets it
- **THEN** the read is refused

#### Scenario: TrustStoreWriteIsRefused

- **GIVEN** a declared trust store
- **WHEN** a `Write`, `Edit`, or `apply_patch` tool call writes it, or a shell command redirects output to it or copies a file onto it
- **THEN** the write is refused

#### Scenario: LinkWhoseEveryHopIsDeclaredIsReadable

- **GIVEN** a declared bundle that is a link, each path the link passes through is declared, and the user can change none of them
- **WHEN** a tool call reads the bundle
- **THEN** the read proceeds

#### Scenario: RepointedLinkIsRefused

- **GIVEN** a declared bundle that is a link to a `.pem` file no declaration covers
- **WHEN** a tool call reads the bundle
- **THEN** the read is refused, and the refusal keeps the stop form

#### Scenario: UndeclaredBundleIsRefused

- **GIVEN** the shipped trust-store declarations
- **WHEN** a tool call reads `~/certs/ca.pem` or `/etc/ssl/certs/server.pem`
- **THEN** the read is refused, because neither path is declared

#### Scenario: TrustStoreInsideACredentialDirectoryIsRefused

- **GIVEN** a path inside `.ssh/` that matches `/**/site-packages/certifi/cacert.pem`
- **WHEN** a tool call reads it
- **THEN** the read is refused by the credential-directory rule

#### Scenario: AnyProgramMayNameATrustStoreTheUserCannotChange

- **GIVEN** a declared trust store whose file and directory the user cannot change
- **WHEN** a shell command names it to `cat`, to `uv pip install --cert`, or to `openssl s_client -CAfile`
- **THEN** the command proceeds

#### Scenario: AnUnresolvedTrustStorePathCountsAsChangeable

- **GIVEN** a shell command whose word names a declared trust store through text the hook cannot resolve, such as `$PWD/.venv/lib/python3.12/site-packages/certifi/cacert.pem`
- **WHEN** the command is judged
- **THEN** the command is refused, because the hook cannot show that the user cannot change the file

#### Scenario: RedirectionToATrustStoreTheUserCannotChangeIsRefused

- **GIVEN** a declared trust store whose file and directory the user cannot change
- **WHEN** a shell command redirects output to it
- **THEN** the command is refused

## MODIFIED Requirements

### Requirement: TheNameHeuristicIsExcusedOnlyByDeclaration

> Previously: a declaration that was a link also excused the file it led to.

Where a file's name is the only signal against it, the system SHALL excuse it only where the manifest declares an exception for this surface, and SHALL judge that exception against one spelling at a time.

Serves: no-secret-through-an-exception-link

A name describes its subject, which is not always its contents.
A program that renders a secret file is named for the file it renders, and a guardrail source is named for what it guards against; both read as data to a rule that sees only the name.
The strong rules are unaffected, because each recognizes a shape rather than a word.

The exception is declared rather than written into the rule so that the reason travels with it, which is what this module already requires of every loosening.
A declared exception that no implementation applies records an intention but has no effect.
So a declared exception SHALL take effect in every implementation, with no other edit.

Judging one spelling at a time is what keeps the exemption with the file it was written for.
A link whose own name triggers the heuristic SHALL be refused even where its target is excused.

A declaration SHALL be matched as written.
A path SHALL NOT match a declaration because a declared path is a link to it.
A declared file sits where its owner keeps it, which can be a directory the agent can write.
An agent that replaces the declared file with a link to a file whose name the heuristic recognizes would otherwise read that file under the declaration.

#### Scenario: DeclaredExceptionIsReadable

- **GIVEN** a file whose name is the only signal against it
- **WHEN** the manifest declares an exception covering it for this surface
- **THEN** the read proceeds

#### Scenario: UndeclaredNeighborIsRefused

- **GIVEN** a file beside a declared exception, with a name carrying the same term
- **WHEN** it is read
- **THEN** it is refused, because an exception covers what it names and nothing more

#### Scenario: ExceptionDoesNotTravelAlongALink

- **GIVEN** a link whose own name carries a term the heuristic recognizes
- **WHEN** its target is covered by a declared exception
- **THEN** the read is refused, because the spelling that triggered the heuristic is not the spelling the exception covers

#### Scenario: DeclaredLinkDoesNotExcuseItsTarget

- **GIVEN** a declared exception whose path is a link to a file that carries a term the heuristic recognizes and that no declaration covers
- **WHEN** a tool call reads the declared path
- **THEN** the read is refused, because the target's spelling is not declared

### Requirement: PackageDirExemption

> Previously: path-based patterns, `*.pem` among them, were zero-access regardless of location, with no exception.

Name-based patterns (`credentials`, `secret`) SHALL NOT apply to paths within package or dependency directories, where these are valid module or source file names rather than credential stores.

Serves: tools-use-the-trust-store

The exemption SHALL cover only directories a package manager creates and fills with installed code, and SHALL cover at least:

- `.venv/`, `venv/` (Python virtual environments)
- `site-packages/` (anywhere in the path)
- `node_modules/`

Path-based patterns (e.g., `~/.aws/**`, `~/.ssh/**`, `*.pem`) are not subject to this exemption.
A package directory does not excuse them: a `certifi` bundle in `site-packages/` is excused by `TrustStoreReadIsExcusedOnlyByDeclaration`, for a read only and only where the user cannot change it, and any other `*.pem` there stays zero-access.

The exemption SHALL NOT depend on a file that an agent can create without asking the user.
A file planted in a project would otherwise switch the name-based patterns off for every path beside it.

No file in this repository's plugin, extension, or test directories SHALL have a name that matches a name-based pattern.
Sentinel's own files are then reachable without any exemption, in a checkout and in every installed copy.

#### Scenario: APlantedHookSourceDoesNotExempt

- **GIVEN** a directory holds a file at `hooks/guarded_paths.py`
- **WHEN** a Read, Write, or Edit tool call targets a file beside it whose name matches a name-based pattern
- **THEN** the hook exits 2

#### Scenario: NoSentinelFileMatchesANamePattern

- **GIVEN** the files under this repository's plugin, extension, and test directories
- **WHEN** each file name is checked against the name-based patterns
- **THEN** none matches

#### Scenario: CredentialsModuleInVenv

- **GIVEN** a Write or Edit tool call is intercepted
- **WHEN** `tool_input.path` matches `*credentials*` but contains `.venv/` in the path
- **THEN** the hook exits 0 (library source, not a credential store)

#### Scenario: CredentialsFileOutsideVenv

- **GIVEN** a Write or Edit tool call is intercepted
- **WHEN** `tool_input.path` matches `*credentials*` and is not within a package directory
- **THEN** the hook exits 2

#### Scenario: KeyInAPackageDirectoryIsRefused

- **GIVEN** a `Read` tool call is intercepted
- **WHEN** `tool_input.file_path` ends in `.pem` inside `site-packages/` and no trust-store declaration covers it
- **THEN** the hook exits 2
