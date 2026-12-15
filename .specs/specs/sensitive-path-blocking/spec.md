# Spec: sensitive-path-blocking

## Purpose

An agent that reads a credential file holds the secret for the rest of the session, where any later call can disclose or use it.
These requirements cover which paths are zero-access, how each tool and shell form that reads or writes them is refused, the declared exceptions, and the limits of the shell checks.

## Requirements

### Requirement: ToolScope

The system SHALL evaluate tool calls when `tool_name` is `Bash`, `Read`, `Write`, `Edit`, or `apply_patch`.

The hook is shared (symlinked) between Claude Code and Codex, which send the same snake_case `{tool_name, tool_input}` PreToolUse payload.
`Read`/`Write`/`Edit` are Claude tools; `apply_patch` is the Codex edit tool; `Bash` is common (Codex's shell tool also reports `tool_name == "Bash"`).
A tool a given agent never emits is an inert branch there.

Because the hook handles a mix of sensitive tools (`Bash`, `Write`, `Edit`) and a read-only tool (`Read`), it cannot determine the tool type on a JSON parse failure.
The system SHALL exit 0 on parse failure (fail-open), per `hook-interface` `ErrorHandlingByDamagePotential`.

Failing open SHALL NOT extend to a path that cannot be resolved.
Such a path is judged from the path as written, per `path-matching` `UnresolvablePathIsGuarded`.

### Requirement: ZeroAccessPaths

The system SHALL define a set of zero-access paths that may never be written to or modified.

Zero-access paths include:

- Dot-env files: `.env`, `.env.*`, `.envrc` (case-insensitive; the `.env` forms also match shell globs such as `*.env` and `.env*`)
- Credential directories, matched wherever they appear in a path (not only under `~`): `.ssh/`, `.aws/`, `.kube/`, `.gnupg/`, `.azure/`
- SSH key filenames anywhere: `id_rsa*`, `id_dsa*`, `id_ecdsa*`, `id_ed25519*` (private and public)
- Credential config files anywhere: `.netrc`, `.npmrc`, `.pypirc`, `.git-credentials`, `.docker/config.json`, `service-account*.json`
- Certificate and key files: `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.crt`, `*.cer`
- Terraform state files: `*.tfstate`, `*.tfstate.backup`
- Shell history files: `.bash_history`, `.zsh_history`, `.sh_history`, `.node_repl_history`, `.python_history`
- Files whose name contains `credentials` or `secret` (case-insensitive), unless the path falls within a package or dependency directory (see `PackageDirExemption`)

A zero-access path SHALL be recognized whether it is supplied as written, with a home reference such as `~` or `$HOME`, with `..` components, or through a symbolic link.
The stated limits of `path-matching` apply here unchanged.

Letter case SHALL NOT follow the volume here.

This requirement asks a different question from a guarded location.
A guarded location asks whether a path _is_ a declared file, so two spellings are one file only where the volume says so, and `secret-access-blocking` `AskOnCredentialStoreRead` is decided that way.
This requirement asks whether a path _looks like_ it holds a secret, from its extension, its basename, and the directories it passes through.
On a volume that distinguishes case, `SECRET.PEM` is a different file from `secret.pem`, and it is equally a private key.
A name heuristic that stopped applying because a letter was capitalized would be defeated by capitalizing a letter.

Every pattern in this requirement therefore matches without regard to case, on every volume.
The error this admits is refusing a path that resembles a secret and is not one, which is the safe direction for a set whose members may never be read.

#### Scenario: CaseVariantCredentialDirectory

- **GIVEN** a Read, Write, or Edit tool call is intercepted
- **WHEN** the target lies within a credential directory named under a differing letter case
- **THEN** the hook exits 2, whether or not the filesystem folds case

### Requirement: PackageDirExemption

Name-based patterns (`credentials`, `secret`) SHALL NOT apply to paths within package or dependency directories, where these are valid module or source file names rather than credential stores.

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

### Requirement: BlockWriteEditToZeroAccessPath

The system SHALL block `Write` and `Edit` tool calls targeting a zero-access path.

#### Scenario: WriteToEnvFile

- **GIVEN** a Write tool call is intercepted
- **WHEN** `tool_input.path` matches a zero-access path pattern
- **THEN** the hook exits 2

#### Scenario: EditSshKey

- **GIVEN** an Edit tool call is intercepted
- **WHEN** `tool_input.path` is within `~/.ssh/`
- **THEN** the hook exits 2

### Requirement: BlockApplyPatchToZeroAccessPath

The system SHALL block a Codex `apply_patch` tool call that adds, updates, deletes, or moves a zero-access path.

The `apply_patch` target paths SHALL be read from the command body (`*** Add File:`, `*** Update File:`, `*** Delete File:`, `*** Move to:` lines) in `tool_input.command`.

#### Scenario: ApplyPatchToEnvFile

- **GIVEN** an `apply_patch` tool call is intercepted
- **WHEN** the patch body names a zero-access path (e.g. `*** Add File: config/.env`)
- **THEN** the hook exits 2

### Requirement: BlockReadFromZeroAccessPath

The system SHALL block `Read` tool calls whose `file_path` matches any zero-access path pattern defined in `ZeroAccessPaths`.

Reading zero-access paths exposes secret material to Claude's context window.
A subsequent operation — network call, file write, or command — could then transmit that material without a further confirmation opportunity.
Hard-blocking the read prevents the secret from entering context at all.

#### Scenario: ReadSshKey

- **GIVEN** a Read tool call is intercepted
- **WHEN** `tool_input.file_path` is within `~/.ssh/`
- **THEN** the hook exits 2

#### Scenario: ReadEnvFile

- **GIVEN** a Read tool call is intercepted
- **WHEN** `tool_input.file_path` matches a dot-env pattern (`.env`, `.env.*`, `.envrc`)
- **THEN** the hook exits 2

#### Scenario: ReadPemFile

- **GIVEN** a Read tool call is intercepted
- **WHEN** `tool_input.file_path` has a zero-access extension (`.pem`, `.key`, `.p12`, etc.)
- **THEN** the hook exits 2

#### Scenario: ReadCredentialNamedFile

- **GIVEN** a Read tool call is intercepted
- **WHEN** `tool_input.file_path` basename matches `credentials` or `secret` (case-insensitive) and the path is not within a package directory
- **THEN** the hook exits 2

#### Scenario: ReadCredentialNamedFileInVenv

- **GIVEN** a Read tool call is intercepted
- **WHEN** `tool_input.file_path` basename matches `credentials` or `secret` but the path contains `.venv/` or `site-packages/`
- **THEN** the hook exits 0 (package-dir exemption applies)

### Requirement: BlockBashWriteToZeroAccessPath

The system SHALL block `Bash` commands that write to or overwrite a zero-access path.

Write-to-path patterns in Bash include:

- Output redirection (`>`, `>>`) to a zero-access path
- `cp`, `mv`, `install`, `tee` with a zero-access path as the destination
- `chmod` or `chown` targeting a zero-access path
- `dd of=` a zero-access path

#### Scenario: RedirectToEnvFile

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command contains `> .env` or `>> .env`
- **THEN** the hook exits 2

#### Scenario: CpToSshDir

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command copies a file into `~/.ssh/`
- **THEN** the hook exits 2

### Requirement: BlockBashReadFromZeroAccessPath

The system SHALL block `Bash` commands that read a zero-access path, so its contents cannot enter the agent's context.

This enforcement matters most on Linux, where the OS sandbox (bubblewrap) ignores glob deny rules such as `Read(**/.env)` and so does not stop a plain `cat ./project/.env`; on macOS the Seatbelt sandbox honors those globs.
The hook makes read blocking uniform across platforms.

This hook is a `shell-lexing` path hook.
When a command uses quoting, escapes, or words the shell rewrites, the hook SHALL judge the words bash would produce.
If the hook cannot work them out, it SHALL treat them as unresolvable.
It SHALL NOT judge them as written.

Where any word of a segment names a recognized read utility, every word in that segment SHALL be judged by the strong rules, whatever its kind: an extension, a credential directory, a key filename, a dotenv name, and a declared block path each name a file wherever they appear, so `-f.env`, `if=.env`, and `sudo -u root cat .env` all block.
A read utility SHALL be recognized here by its exact name in any word, and whatever the case of its name where it is the program a segment runs or a program that `xargs` or `find -exec` launches, because macOS's default filesystem finds a program that way, so `CAT .env` runs `cat`.
An unresolvable word SHALL be judged by the paths it holds.
Input redirection targets SHALL be judged regardless of the command word.

The name heuristic, which guesses contents from a word in a name, SHALL be applied to a path candidate, as `shell-lexing` `APathCandidateDenotesAFile` defines it, to a redirection target, and in a segment that reads to an unresolvable word that may denote a file, and to no other word.
An unresolvable word may denote a file when the shell builds it from an expansion, when the segment's directory does not resolve, or when its spelling in a directory the segment may run in names an existing entry; that last test is the one a bare word already meets to be a path candidate.
A search pattern, a selector expression, and a commit subject are words a read utility receives that name no file, and refusing them stopped ordinary work over this module four times in one session.
A bare word that names an entry in the working directory is a path candidate, so the same word is refused the moment a file of that name exists.

The bias still prefers false positives over false negatives for every rule that recognizes a shape.
The name heuristic is the one rule that recognizes a word, and a word that denotes no file is outside what it can be right about.

Read-from-path forms in Bash include:

- A recognized read command (`cat`, `head`, `grep`, `sed`, `awk`, `jq`, `sort`, `source`, `openssl`, `tar`, `unzip`, `install`, an editor, ...) in a segment that also contains a zero-access word
- Input redirection (`<`, `0<`, `$(< file)`, `mapfile`/`read < file`) from a zero-access path
- `dd if=` a zero-access path
- A value a `for` or `select` loop passes to its body through the loop variable, whatever program the body runs

#### Scenario: CatEnvFile

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command reads a zero-access path (e.g. `cat ./project/.env`)
- **THEN** the hook exits 2

#### Scenario: RedirectReadWithoutCommand

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a zero-access path is read via input redirection with no external command (e.g. `mapfile -t a < .env`, `x=$(< .env)`)
- **THEN** the hook exits 2

#### Scenario: BareCredentialFilename

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a read command targets an extensionless key filename (e.g. `cat id_rsa`) outside a package directory
- **THEN** the hook exits 2, whether or not the file exists

#### Scenario: SearchPatternIsNotAPath

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a search command's pattern carries a name-heuristic word and names no entry in the working directory (e.g. `grep -r secret .`)
- **THEN** the hook exits 0

#### Scenario: SearchPatternAfterADirectoryChange

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a search after a resolved `cd` carries a name-heuristic word that names no entry in any directory the search may run in (e.g. `cd sub && rg secret .`)
- **THEN** the hook exits 0

#### Scenario: NamedFileAfterADirectoryChange

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a read after a `cd` names a file whose name carries a name-heuristic word, and the `cd` is unresolved or the file exists in a directory the read may run in (e.g. `X=~/.config; cd $X && cat deploy-secrets.env`, `if cd ~/.config; then cat deploy-secrets.env; fi`)
- **THEN** the hook exits 2

#### Scenario: NamedFileBehindAnExpansion

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a read names a file through an expansion carrying a name-heuristic word (e.g. `cat ${X:-deploy-secrets.env}`)
- **THEN** the hook exits 2

#### Scenario: SearchPatternNamingAnExistingEntry

- **GIVEN** a Bash tool call is intercepted, and an entry named by a name-heuristic word exists in the working directory
- **WHEN** a read command receives that bare word
- **THEN** the hook exits 2

#### Scenario: NameHeuristicWordWithASeparator

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a read command receives a word carrying a separator and a name-heuristic word, whether or not the file exists
- **THEN** the hook exits 2

#### Scenario: AQuotedZeroAccessPathIsResolved

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a read command receives a zero-access path in a quoting form, ANSI-C quoting included
- **THEN** the hook exits 2

#### Scenario: AZeroAccessPathInsideAnUnresolvableWord

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a read command receives an unresolvable word that holds a zero-access path
- **THEN** the hook exits 2

#### Scenario: AZeroAccessPathALoopPassesToItsBody

- **GIVEN** a Bash tool call is intercepted
- **WHEN** a loop passes a zero-access path to its body through the loop variable (e.g. `for f in id_rsa; do cat "$f"; done`)
- **THEN** the hook exits 2

### Requirement: APathThroughAnAssignedVariableIsJudgedAsWritten

A Bash command that names a zero-access path through a variable SHALL be refused where `shell-lexing` `AVariableTheCommandSetsIsResolved` resolves the word and the same command with the path written out is refused.

A refusal that a variable undoes depends on how the command spells the path, not on what the command reads or writes.
The hook judges the resolved word, so the path is found whether the variable holds the whole path, a directory above it, or a part of a name.

#### Scenario: TheVariableHoldsTheWholePath

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command assigns a zero-access path to a variable in a plain assignment and reads it with a recognized read command (e.g. `K=/srv/app/.env; cat $K`)
- **THEN** the hook exits 2

#### Scenario: TheVariableHoldsAPartOfTheName

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the path is zero-access only after the value takes the place of the reference (e.g. `A=/srv/app/.e; cat ${A}nv`)
- **THEN** the hook exits 2

#### Scenario: AWriteThroughTheVariable

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command assigns a zero-access path to a variable in a plain assignment and redirects output into it (e.g. `K=/srv/app/.env; echo x > $K`)
- **THEN** the hook exits 2

### Requirement: BashReadBestEffort

Bash read blocking is fail-safe but not a boundary: some ways of reading a file need real shell evaluation that command-text parsing cannot do.

The following are OUT OF SCOPE and SHALL NOT be relied upon:

- Interpreters that open the file in code (`python -c`, `node -e`, `perl`, `ruby`)
- Words hidden behind a variable that `shell-lexing` `AVariableTheCommandSetsIsResolved` does not resolve: the command word (`c=cat; $c .env`), and an operand whose variable the command does not set, sets more than once, or sets other than in a plain assignment that bash always runs (`export f=.env; cat "$f"`)
- Wrappers whose child is a nested command string (`bash -c '...'`, `eval`, backticks) or where the secret and the reader land in different pipeline segments (`echo .env | xargs cat`)
- Symlink indirection (`ln -s <secret> link`, then reading `link`)
- A recursive read of a directory holding a secret (`grep -r x ~`, `rg --hidden x ~`, `tar -c ~`, `cp -r ~/.config dest`), which reaches the files beneath the directory without naming them
- A read utility named in another case and run by a program the hooks do not unwrap, one that takes the command it runs as its arguments

For these forms, three other layers are the boundary: the OS sandbox's denies, the network egress allowlist, and `secret-access-blocking`.
The user configures the sandbox and the egress allowlist, and Sentinel neither sets nor checks them, so on an agent whose sandbox does not deny a secret, these forms reach it.

#### Scenario: RecursiveReadOfADeclaredCredential

- **GIVEN** a directory holding a file the block class declares
- **WHEN** a Bash command reads the directory recursively
- **THEN** the hooks do not refuse it

### Requirement: SecretMaterialIsDeclaredRatherThanRecognized

A file holding live credentials SHALL be refused because the manifest declares it, and SHALL NOT rest on the name heuristic alone.

The strong rules here recognize a shape: an extension, a credential directory, a file called `.env`.
The name heuristic recognizes nothing; it guesses contents from a word in a name, and it is the weakest thing in this capability.
A credential whose only refusal comes from that guess is protected by what it is called, so renaming it withdraws the protection and nothing reports that anything changed.

An environment file rendered at login, such as `~/.config/deploy-secrets.env`, is such a file.
The dotenv rule requires `.env` at a path boundary, so a `*.env` suffix reaches no strong rule.

#### Scenario: DeclaredCredentialIsRefused

- **GIVEN** a path declared in the manifest's block class
- **WHEN** a tool call would read it
- **THEN** it is refused on every agent

#### Scenario: RenamingDoesNotWithdrawTheRefusal

- **GIVEN** a declared credential path
- **WHEN** its name carries no term the name heuristic recognizes
- **THEN** it is still refused, because the declaration rather than the name is what refuses it

### Requirement: TheNameHeuristicIsExcusedOnlyByDeclaration

Where a file's name is the only signal against it, the system SHALL excuse it only where the manifest declares an exception for this surface, and SHALL judge that exception against one spelling at a time.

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

### Requirement: TrustStoreReadIsExcusedOnlyByDeclaration

A read of a file the extension rule refuses SHALL proceed only where every spelling of the path matches a trust-store declaration, the user running the hook can change no spelling of the path, and no other rule refuses the path.
Such an exception SHALL excuse reads only; a write SHALL still be refused.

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

### Requirement: DotenvPlaceholderReadIsExcusedOnlyByDeclaration

A read of a file the dotenv rule refuses SHALL proceed only where the manifest declares an exception for the dotenv surface whose file name matches the file's name, without regard to case.
Such an exception SHALL excuse reads only; a write SHALL still be refused.
The exception SHALL allow a read only if every spelling of the path carries a declared name: the path as written, and each path its links resolve through.
So a link with a placeholder name is refused if the dotenv rule refuses its target.

A project commits a file such as `.env.example` to list the variables it expects, with placeholder values.
The dotenv rule recognizes `.env` followed by any suffix, so it refuses these files along with `.env.local` and `.env.production`, which hold live values.
A refused placeholder stops routine work that reads it, and holds nothing a refusal protects.

The exception names a file name rather than a path, because a placeholder sits wherever its project keeps one.
It excuses only the dotenv rule: a placeholder inside a credential directory is still refused by that rule.
A write stays refused because the hazard is the reverse of a read: an agent can copy a live value into a placeholder that is then committed.

A shell command reads a placeholder only where the read classifier recognizes its segment as a read, by the criterion `hook-tampering-blocking` `ReadClassifierAdmitsOnlySelfDescribingUtilities` sets.
The rules that refuse take the broad set of programs that may read a file; an exemption takes the narrow set of utilities that only read their arguments.
`sed`, `awk`, and an editor can write the file they name, and the hook recognizes no in-place write, so a placeholder named to one of them stays refused.
A redirection's target is judged by its direction, as `UnrecognizedCommandsAreGated` judges it: an input target as a read, and an output target as a write.

A placeholder read refused only because its command is not recognized as a read SHALL carry the retry form of `hook-interface` `BlockAIGuidance`, with the recognized reads listed and a statement that writing to the placeholder is refused.
The policy permits the read, so the stop form would tell the agent to abandon work a different command completes.
A refusal any other rule makes SHALL keep the stop form, including a placeholder whose resolved form the dotenv rule refuses.

#### Scenario: DeclaredPlaceholderIsReadable

- **GIVEN** the manifest declares `.env.example` for the dotenv surface
- **WHEN** a tool call reads `apps/web/.env.example`
- **THEN** the read proceeds

#### Scenario: PlaceholderWriteIsRefused

- **GIVEN** a declared placeholder name
- **WHEN** a tool call writes a file of that name
- **THEN** the write is refused

#### Scenario: UndeclaredVariantIsRefused

- **GIVEN** the declared placeholder names
- **WHEN** a tool call reads `.env.local` or `.env.example.local`
- **THEN** the read is refused, because neither name is declared

#### Scenario: PlaceholderLinkToSecretIsRefused

- **GIVEN** a link named `.env.example` whose target is `.env`
- **WHEN** a tool call reads the link
- **THEN** the read is refused, because the resolved form is a name the dotenv rule refuses

#### Scenario: GlobIsJudgedByItsMatches

- **GIVEN** the declared placeholder names
- **WHEN** a shell command reads `.env.*`
- **THEN** the read proceeds only if every current match is a declared placeholder; if any match is a refused name, or nothing matches, the read is refused

#### Scenario: PlaceholderReadThroughARedirection

- **GIVEN** a declared placeholder name
- **WHEN** a recognized read takes it as an input redirection target, or writes its output to a file the policy permits
- **THEN** the read proceeds

#### Scenario: UnrecognizedPlaceholderReadNamesTheReadsThatProceed

- **GIVEN** a declared placeholder name
- **WHEN** a shell command reads it with a program the classifier does not recognize as a read
- **THEN** the refusal carries the retry form, lists the recognized reads, and states that writing to the placeholder is refused

### Requirement: SuggestiveNamesAsk

A `Read`, `Write`, `Edit`, or `apply_patch` call SHALL reach `Ask` when a spelling of a target path it names is suggestive and no rule in this capability refuses the target.
A name is suggestive when its basename contains `token`, `password`, `passwd`, `api_key`, `api-key`, `apikey`, `auth_key`, or `credential`, or ends in `.keystore` or `.jks`, matched without regard to letter case.
The package-directory exemption and the declared name-heuristic exceptions SHALL excuse a suggestive name exactly as they excuse the name heuristic.
A name that identifies a credential store rather than suggesting one, such as `.credentials.json`, SHALL reach `Ask` inside a package directory too.

These names suggest a credential without proving one, so the user decides rather than the hook refusing.
They sit in this capability because it owns the judgment of which paths hold credentials, and it reads the manifest: one declaration then holds for every rule.

The ask SHALL name the file and satisfy `hook-interface` `ExplanationContract`.
An agent that cannot show a prompt for the tool SHALL receive a refusal whose explanation does not ask anyone to approve.
A Bash command naming such a file is judged by the Bash read rules alone.

#### Scenario: SuggestiveNameAsks

- **GIVEN** a `Read` tool call targets `/project/auth_token.json`
- **WHEN** the hook judges it
- **THEN** the decision is `Ask`, and the reason names the file

#### Scenario: SuggestiveNameInAPackageDirectory

- **GIVEN** a `Read` tool call targets `token.py` inside a `.venv` package directory
- **WHEN** the hook judges it
- **THEN** the hook exits 0

#### Scenario: OAuthStoreInAPackageDirectory

- **GIVEN** a `Read` tool call targets `.credentials.json` inside a `.venv` package directory
- **WHEN** the hook judges it
- **THEN** the decision is `Ask`

#### Scenario: DeclaredReadsReachNoAsk

- **GIVEN** a `Read` tool call targets a declared dotenv placeholder or a declared name-heuristic exception
- **WHEN** the hook judges it
- **THEN** the hook exits 0

#### Scenario: AgentThatCannotPrompt

- **GIVEN** an agent that cannot show a prompt for the tool
- **WHEN** a call reaches this ask
- **THEN** the call is refused, and the explanation asks no one to approve

### Requirement: AMultiLineCommandReachesItsOneLineVerdict

A Bash command written across lines SHALL reach the same verdict as its one-line form.
If the hook cannot read the command as a whole, and any strong rule refuses a path anywhere in the text, the hook SHALL refuse the command.
No exemption applies.

The hook judges the words of each segment.
So a command read across lines gets the same rules on the same words as its one-line form.
A placeholder dotenv file read on one line of a multi-line command therefore proceeds as it does alone, and a write to it is refused as it is alone.

A here-document is data, and names no file, only where `hook-tampering-blocking` `UnrecognizedCommandsAreGated` says so: where a recognized read or a named sink reads it.
A secret-looking name inside a data body is therefore not refused.
If any other program reads the body, the body is program text.
If any strong rule refuses a path anywhere in the body, the hook SHALL then refuse the command.
The hook treats the body as it treats a command it cannot read, because it does not know what that program does with the body.

If the hook cannot read a command as a whole, it cannot tell what the command reads, writes, or only mentions.
So no exemption applies.

#### Scenario: ASecretReadOnAnyLineIsRefused

- **GIVEN** a multi-line command one of whose lines reads a zero-access path
- **WHEN** the command is judged
- **THEN** it is refused, whichever line holds the read

#### Scenario: APlaceholderReadAcrossLinesProceeds

- **GIVEN** a multi-line command one of whose lines reads a declared placeholder with a recognized read
- **WHEN** the command is judged
- **THEN** the read proceeds, as it does alone

#### Scenario: ANameInsideAHereDocumentIsText

- **GIVEN** a here-document with a quoted delimiter, read by `cat` or `git commit -F -`
- **WHEN** its body names a zero-access path
- **THEN** the command is not refused for that name

#### Scenario: ANameInsideAProgramBodyIsRefused

- **GIVEN** a here-document read by `bash`, `xargs`, `sed -f -`, `cat` piped into a shell, or any program not named as a data reader
- **WHEN** its body names a zero-access path
- **THEN** the command is refused

#### Scenario: UnreadableTextIsJudgedPieceByPiece

- **GIVEN** a command that cannot be read as a whole, such as one with an unclosed quote
- **WHEN** any piece of its text names a zero-access path, a placeholder included
- **THEN** it is refused
