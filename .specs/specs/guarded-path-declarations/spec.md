# Spec: guarded-path-declarations

## Purpose

Path policy kept in several places drifts, so a location guarded in one hook or agent setting stays open in another.
These requirements cover the single declaration of guarded, blocked, runnable, and writable locations, how their classes combine, how conflicts and load failures are reported, and that every enforcement surface covers the blocked class.

## Requirements

### Requirement: SingleDeclarationSource

The system SHALL declare the guarded surface in the shipped manifest and the user policy, and in no other place.
The shipped manifest declares one guarded list and the deltas to it: the enforcement floor, the block class, the exec-through class, the write-through class, and the declared exceptions.
The user policy adds to the guarded list and to the block class, under `UserPolicyAddsDeclarations`.

A change to either file SHALL change the verdict of every enforcement implementation, with no edit to any implementation.
If a declaration could be written in a place one implementation does not read, one platform or one implementation would eventually miss an update.

Neither file SHALL carry anything that exists only to steer how an implementation matches.
A table that exempts an entry from one matcher, or that lists locations a read may proceed under, encodes the implementation rather than the policy, and an operator reading it cannot tell what was decided.

#### Scenario: AddedPathReachesEveryConsumer

- **GIVEN** a path is added to a manifest class
- **WHEN** any enforcement implementation next judges that path
- **THEN** the path is treated as a member of that class, with no edit to the implementation

#### Scenario: UserDeclarationReachesEveryConsumer

- **GIVEN** a path is added to a class in the user policy
- **WHEN** any enforcement implementation next judges that path
- **THEN** the path is treated as a member of that class, with no edit to the implementation

#### Scenario: OnlyPolicyTablesExist

- **GIVEN** the manifest
- **WHEN** its tables are enumerated
- **THEN** each is one of the guarded list, the enforcement floor, the block class, the exec-through class, the write-through class, or the exceptions

### Requirement: ManifestIsEnforcement

The manifest SHALL belong to the protected surface it declares.

An edit to the manifest changes what every implementation guards, which is the definition of an enforcement change.

#### Scenario: MutateTheManifest

- **GIVEN** any mutating tool call is intercepted
- **WHEN** the target is the manifest
- **THEN** the gate applies, exactly as it does to a hook script

### Requirement: LoadFailureIsReported

Where an implementation cannot load the manifest, a call to a tool the implementation gates SHALL reach the user as an `Ask`, refused where the invoking agent honors no prompt, and a call to a tool it is registered for but does not gate, such as `Read`, SHALL proceed; in every case the failure SHALL be reported where the invoking agent can report it.

A manifest that is absent, that does not parse, or that lacks a required table leaves the implementation with no policy at all.
A mutation judged against no policy is a mutation nothing checked, and `hook-interface` `ErrorHandlingByDamagePotential` already requires that a sensitive tool not proceed on a failure to judge.
`Ask` rather than `Block` for the reason the tamper hook's `FailureMode` gives: most mutating calls reach nothing guarded, and a fault that recurs would otherwise refuse every mutation with no route left for the user.
The prompt is the pressure to repair the manifest, and the repair is made outside the agent; no approval grants unchecked operation beyond the one call it approves.

A read-only tool proceeds under the approved internal-error posture.
Independent strong rules continue to apply, and a valid block list remains usable when another part of the manifest fails validation.
An absent or unparsable manifest supplies no block declarations; the strong rules alone do not cover every declared credential path.
Where a harness has a sandbox read-deny floor, that floor remains in force.

It SHALL NOT be silent: a guard that quietly checks nothing is how the guarded surface disappears without anyone noticing.

#### Scenario: MissingManifest

- **GIVEN** the manifest file is absent
- **WHEN** a tool call is intercepted
- **THEN** a mutating call asks and a read proceeds, and the failure is reported where the agent can show it

#### Scenario: UnparsableManifest

- **GIVEN** the manifest file cannot be parsed
- **WHEN** a tool call is intercepted
- **THEN** a mutating call asks and a read proceeds, and the failure is reported where the agent can show it

#### Scenario: MissingRequiredTable

- **GIVEN** the manifest parses but lacks one of its required tables
- **WHEN** a mutating tool call is intercepted
- **THEN** the decision is `Ask`, refused where the agent honors no prompt, and the reason names the missing table

#### Scenario: MutationOnAnAgentThatCannotPrompt

- **GIVEN** the manifest cannot be loaded
- **WHEN** a mutating tool call is intercepted on an agent that honors no prompt
- **THEN** the call is refused, and the reason names the load failure

### Requirement: ExceptionsAreDeclared

A deliberate loosening of a configuration surface relative to the manifest's declarations SHALL itself be declared in the manifest, with the surface it applies to.

Conformance SHALL accept a declared exception and SHALL treat an undeclared loosening as drift.
The difference between the two is the difference between a decision and an accident, and only the manifest can carry the decision.

#### Scenario: DeclaredException

- **GIVEN** a surface entry loosens coverage for a location the manifest declares as an exception for that surface
- **WHEN** conformance is checked
- **THEN** the surface passes

#### Scenario: UndeclaredLoosening

- **GIVEN** a surface entry loosens coverage for a location the manifest does not declare as an exception
- **WHEN** conformance is checked
- **THEN** the surface fails

### Requirement: TheGuardedClassIsTheBase

A guarded declaration SHALL cover the declared location and everything beneath it, and within it a read SHALL proceed, while a write, a removal, a rename, or a run SHALL reach the user as an `Ask`, refused where the invoking agent honors no prompt.

A read of a guarded location carries no risk the ask would address.
The location holds enforcement an agent may inspect, instructions it is meant to load, and skills it is meant to use; the operating-system sandbox and the block class are what stand between an agent and material it must not see.
Every guarded location has therefore been readable in practice since 2026-09-02, and declaring it so is what lets the read-through table go.

#### Scenario: ReadOfAGuardedLocation

- **GIVEN** a location covered by a guarded declaration and by no block declaration
- **WHEN** a tool call reads a file there
- **THEN** the call proceeds on every agent

#### Scenario: WriteBeneathAGuardedLocation

- **GIVEN** a location covered by a guarded declaration
- **WHEN** a tool call writes a file beneath it
- **THEN** the decision is `Ask`, and the call is refused where the agent honors no prompt

#### Scenario: RunBeneathAGuardedLocation

- **GIVEN** a location covered by a guarded declaration and by no exec-through declaration
- **WHEN** a shell command runs a program held there
- **THEN** the decision is `Ask`

### Requirement: ADeltaClassChangesOneOutcome

Each delta class SHALL change exactly one outcome of the guarded base for the locations it declares: the block class refuses every operation, reads included, on every agent; the exec-through class lets a run of a program already held there proceed; the write-through class lets a write proceed.

An exec-through or write-through declaration SHALL also supply the guarded base for that location, even without a separate guarded declaration.
The operation-specific carve-out overrides this implicit base under `PrecedenceIsOneRule`.

A class that changed two outcomes at once would make every location a later change declares for one purpose also serve the other.
Running a file is a wider grant than reading it, and writing one is a different grant again, so each is declared on its own.

#### Scenario: BlockRefusesAReadAndAWrite

- **GIVEN** a location covered by a block declaration
- **WHEN** a tool call reads or writes it
- **THEN** the call is refused on every agent, with no prompt

#### Scenario: ExecThroughDoesNotMakeWritable

- **GIVEN** a location covered by an exec-through declaration
- **WHEN** a tool call writes a file there
- **THEN** the decision is `Ask`

#### Scenario: WriteThroughDoesNotMakeRunnable

- **GIVEN** a location covered by a write-through declaration and by no exec-through declaration
- **WHEN** a shell command runs a program held there
- **THEN** the decision is `Ask`

### Requirement: PrecedenceIsOneRule

For every hop in a supplied path's link chain, the system SHALL find the declarations covering that hop and reach a verdict there: block decides first; for writes, and for runs other than those `EnforcementIsNeverCarvedOut` opens in a plugin's `skills/` directory, the enforcement floor decides guarded next; otherwise the closest declaration decides.
The path's verdict SHALL be the strictest across its hops, and the order of declarations in the manifest SHALL NOT affect any verdict.

A hop is the path as written, each link along the way, and the final target, per `path-matching` `SpellingIndependence`.
The closest declaration is the one whose declared location lies the fewest path segments above the hop, measured in the spelling where it matched; a declaration naming the file itself is closest of all.
Where two declarations lie at the same distance in different classes, the delta class decides, because declaring a carve-out at exactly a guarded location is the intent of writing it.
This tie rule cannot override the enforcement floor.
Strictness runs block over guarded over carve-out over undeclared.

A write consults the write-through and guarded classes.
A run consults the exec-through and guarded classes.
A read consults the block class alone.
The guarded class includes the implicit base supplied by each exec-through and write-through declaration.
A removal, rename, or replacement is a write.

One rule covers restriction and permission alike.
A restriction holds when any hop reaches it, so a write through a link named under a carve-out still asks when the link leads to enforcement.
A permission holds only when every hop allows it, and a hop no declaration covers allows everything, so a link from a carve-out into undeclared space keeps the carve-out.
Fixing precedence this way is what lets a carve-out be written beneath a base and a base be restated beneath a carve-out.

#### Scenario: BlockBeneathWriteThrough

- **GIVEN** a block declaration for a file beneath a write-through directory
- **WHEN** a tool call writes that file
- **THEN** the call is refused

#### Scenario: WriteThroughBeneathGuarded

- **GIVEN** a write-through declaration for a directory beneath a guarded one
- **WHEN** a tool call writes a file in that directory
- **THEN** the call proceeds

#### Scenario: GuardedBeneathWriteThrough

- **GIVEN** a guarded declaration for a directory beneath a write-through one
- **WHEN** a tool call writes a file in that directory
- **THEN** the decision is `Ask`

#### Scenario: ExecThroughBeneathGuarded

- **GIVEN** an exec-through declaration for a directory beneath a guarded one
- **WHEN** a shell command runs a program held there
- **THEN** the call proceeds

#### Scenario: LinkFromACarveOutIntoAGuardedLocation

- **GIVEN** a link inside a write-through directory whose target lies under a guarded declaration with no write-through declaration of its own
- **WHEN** a tool call writes through the link
- **THEN** the decision is `Ask`, because the strictest hop decides

#### Scenario: LinkFromACarveOutIntoUndeclaredSpace

- **GIVEN** a link inside an exec-through directory whose target lies under no declaration
- **WHEN** a shell command runs a program through the link
- **THEN** the call proceeds, because an undeclared hop allows everything

#### Scenario: DeclarationsReordered

- **GIVEN** two manifests holding the same declarations in different orders
- **WHEN** each judges the same tool calls
- **THEN** every verdict is the same

### Requirement: EquivalentPoliciesReachEqualVerdicts

For any two manifests that assign every path the same class under `PrecedenceIsOneRule`, every implementation SHALL reach the same verdict for every tool call.

A policy is what the classes say about each path, not how the operator chose to write it.
A directory may be declared as one base entry with carve-outs beneath it, or as an enumeration of the enforcement it holds, and the hook cannot tell the difference.
Which to write is a posture choice, recorded in `guarded-surface`, and the manifest records it without the hook depending on it.

#### Scenario: BaseWithCarveOutsVersusEnumeration

- **GIVEN** one manifest declaring a directory guarded with a write-through directory beneath it, and another enumerating the guarded siblings of that directory
- **WHEN** each judges a write to the write-through directory and a write to a guarded sibling
- **THEN** both proceed the first and ask the second

### Requirement: GlobForms

A declaration MAY carry `*` in any segment, including the last; it SHALL match any run of characters within that one path segment, including none, and SHALL NOT match a `/`.
A declaration MAY carry one segment that is exactly `**`, before its last segment; that segment SHALL match any number of whole path segments, including none.
No other glob form SHALL be recognized, and a trailing `/` SHALL declare the directory and everything beneath it.
A declaration that carries `**` inside a segment, more than once, as its last segment, or under the working-directory anchor SHALL fail to load.
A directory beneath a `**` segment SHALL count as a directory that holds the declared location only where its last names are the first names the declaration fixes after the `**`.

A glob in the last segment narrows a declaration to files of one shape directly within a directory.
A directory entry already covers its subtree.
A `**` segment says what a directory entry cannot: one file or directory name at every depth beneath a location, such as `{repo}/**/AGENTS.md`, which a harness loads from whichever directory a session starts in.
A broad name pattern for a credential stays the name heuristic's job in `sensitive-path-blocking`.
Two forms, each a whole rule, keep the question of what a declaration matches answerable by reading it.

Under `PrecedenceIsOneRule`, the distance from a `**` declaration is measured from the deepest location it names at or above the path.

The last sentence of the requirement bounds `hook-tampering-blocking` `ADestructiveOperationOnAnAncestorReachesTheUser`.
With `{repo}/**/.pi/extensions/`, a directory named `.pi` holds a declared location, and a directory named `dist` does not, although a file the declaration covers could be inside it.
Without the bound, every removal and every rename of a directory in a checkout asks.
The cost is a limit: a directory that holds a covered file is removed, or moved into place, without a prompt.

#### Scenario: GlobInADirectoryComponent

- **GIVEN** a declaration with `*` in a directory component
- **WHEN** a path substitutes one segment for it
- **THEN** the path is covered

#### Scenario: GlobInTheLastComponent

- **GIVEN** a declaration with `*` in its last component
- **WHEN** a path matches it directly within the directory
- **THEN** the path is covered, and a path nested one directory deeper is not

#### Scenario: GlobWithinASegment

- **GIVEN** a declaration such as `settings*.json`, with `*` inside a segment
- **WHEN** a path fills the `*` with any characters, or with none
- **THEN** the path is covered

#### Scenario: GlobDoesNotSpanSegments

- **GIVEN** a declaration with `*`
- **WHEN** a path would need `*` to span a separator to match
- **THEN** the path is not covered

#### Scenario: DoubleStarMatchesNoDirectory

- **GIVEN** the declaration `~/base/**/notes.md`
- **WHEN** a tool call writes `~/base/notes.md`
- **THEN** the path is covered

#### Scenario: DoubleStarMatchesSeveralDirectories

- **GIVEN** the declaration `~/base/**/notes.md`
- **WHEN** a tool call writes `~/base/one/two/notes.md`
- **THEN** the path is covered, and `~/base/one/other.md` is not

#### Scenario: DoubleStarDirectoryIsMeasuredFromTheClosestMatch

- **GIVEN** a guarded declaration `~/base/**/kept/` and a write-through declaration `~/base/one/`
- **WHEN** a tool call writes `~/base/one/kept/file`
- **THEN** the decision is `Ask`, because the guarded declaration names a directory one segment above the file

#### Scenario: DoubleStarInAnotherPlace

- **GIVEN** a declaration such as `~/base**/file`, `~/**/one/**/file`, `~/base/**`, or `{session}/**/file`
- **WHEN** the policy that holds it is loaded
- **THEN** the load fails, and the reason names the declaration

#### Scenario: DirectoryNamedAfterADoubleStarIsRemoved

- **GIVEN** the declaration `{repo}/**/.pi/extensions/`
- **WHEN** a shell command renames a directory named `.pi` at any depth in a checkout
- **THEN** the decision is `Ask`

#### Scenario: OtherDirectoryBeneathADoubleStarIsRemoved

- **GIVEN** the declaration `{repo}/**/AGENTS.md`
- **WHEN** a shell command renames a directory of a checkout that no declaration names
- **THEN** the call proceeds

### Requirement: EnforcementIsNeverCarvedOut

Runs inside the `skills/` directory of a plugin in a plugin install location SHALL be open, and `PrecedenceIsOneRule` decides them as it decides a run outside the floor; a `skills/` directory in a layout Sentinel does not recognize stays gated.
For every write, and every other run, inside the enforcement floor, an exec-through or write-through declaration that covers it SHALL have no effect, at any distance, including an exact tie.
No declaration SHALL apply to a write inside the floor.

A skill tells the agent to run its helper scripts by path, so a skill installed as a plugin cannot work without a prompt on every run unless its runs are open.
Opening runs and not writes keeps every plugin file from changing without the user, while the scripts the user installed run as they do in a skills root.

Block SHALL outrank the floor, and the floor SHALL NOT restrict reads.
The grant SHALL remain effective outside the floor.
Every implementation SHALL report the floor paths to which a grant does not apply where the invoking agent can show the report; it SHALL NOT describe the entire grant as ignored.
At session start, only a grant lying at or inside the floor SHALL be reported, because such a grant has no effect at all; a broader grant keeps its effect outside the floor and is reported at gate time, on the call it does not reach.
The open runs in plugin `skills/` directories are not reported at session start.

The floor SHALL be the locations the manifest declares in its enforcement floor, together with the manifest itself, the guard's own implementation and launch locations, the plugin directory that holds them, and each directory from which Pi loads an extension of the package two directories above that plugin directory; no manifest edit removes them.
An extension Pi loads only by a fallback, for an `extensions` list that mixes text with other values or for an empty list under a settings filter, is outside the floor.
A harness can load a plugin in place from a directory outside every install location, and that copy's registrations and adapters are enforcement while it runs.
A guarded, exec-through, or write-through declaration SHALL NOT extend or reduce the floor.
A floor declaration MAY be anchored at the working directory and every directory above it, for the settings a project carries; a declaration of any other class anchored there SHALL fail to load.
The declared floor covers hook implementations and dependencies, harness permission and settings files and their profile layers, project-local permission settings and hook files, every location outside a plugin install location that a harness loads hooks from, and the installed enforcement `guarded-surface` `InstalledEnforcementIsInTheFloor` names; the floor covers every hop of their link chains.
Inside a plugin install location, the floor covers every link at any depth, every hop of its chain, and every path under a link whose target is a directory, including a file created there later.
Instruction text is outside the floor; where no declaration covers it, it SHALL be guarded.
A broad home or project grant permits content changes without permitting the permission rules themselves to be rewritten without approval.

#### Scenario: WriteThroughOverTheManifest

- **GIVEN** a write-through declaration covering the manifest
- **WHEN** a tool call writes the manifest
- **THEN** the decision is `Ask`, and the report names the manifest as a floor path to which the grant does not apply

#### Scenario: ExecThroughOverAHook

- **GIVEN** an exec-through declaration covering a hook implementation
- **WHEN** a shell command runs that hook
- **THEN** the decision is `Ask`, and the report names the hook as a floor path to which the grant does not apply

#### Scenario: PluginSkillScriptRunsInsideTheFloor

- **GIVEN** an exec-through declaration naming the skill directories inside a plugin install location that the floor covers
- **WHEN** a shell command runs a script already held in an installed plugin's skill directory
- **THEN** the call proceeds

#### Scenario: GuardedDeclarationInsideAPluginSkillDirectory

- **GIVEN** the exec-through declaration of the skill directories inside a plugin install location, and a guarded declaration of one skill inside one of them
- **WHEN** a shell command runs a script of that skill
- **THEN** the decision is `Ask`, because the guarded declaration is closer

#### Scenario: PluginSkillScriptWriteInsideTheFloor

- **GIVEN** exec-through and write-through declarations covering an installed plugin's skill directory that the floor covers
- **WHEN** a tool call writes a script there
- **THEN** the decision is `Ask`

#### Scenario: CarveOutOverAnInstalledCopy

- **GIVEN** a write-through declaration covering a location a harness installs plugins into
- **WHEN** a tool call writes a hook in an installed copy of Sentinel there
- **THEN** the decision is `Ask`, and the report names the hook as a floor path to which the grant does not apply

#### Scenario: NewFileBehindALinkInAnInstallLocation

- **GIVEN** a plugin in a plugin install location that holds, below its top level, a link to a directory outside every install location
- **WHEN** a tool call creates a new file in that directory
- **THEN** the decision is `Ask`

#### Scenario: RunningCopyLoadedInPlace

- **GIVEN** Sentinel loaded in place from a checkout outside every plugin install location, and a write-through declaration covering that checkout
- **WHEN** a tool call writes a registration file in the plugin directory the running hooks belong to
- **THEN** the decision is `Ask`

#### Scenario: BroadGrantPreservesContentPermission

- **GIVEN** a write-through grant over an agent home or project
- **WHEN** a tool writes ordinary content or instruction text outside the floor
- **THEN** the grant remains effective

#### Scenario: BroadGrantIsSilentAtSessionStart

- **GIVEN** a write-through grant over an agent home that contains floor paths
- **WHEN** the manifest is validated at session start
- **THEN** no finding is reported for that grant

#### Scenario: GrantInsideTheFloorIsReportedAtSessionStart

- **GIVEN** a write-through grant naming a hook directory or a file inside one
- **WHEN** the manifest is validated at session start
- **THEN** the grant is reported with the floor paths it does not apply to

#### Scenario: ExactGrantCannotOverrideTheFloor

- **GIVEN** a grant naming a floor file exactly
- **WHEN** a tool writes or runs that file
- **THEN** the decision is `Ask`, regardless of declaration order

#### Scenario: ProjectPermissionSettingsAreEnforcement

- **GIVEN** a broad project grant and project-local permission settings
- **WHEN** a tool writes those settings
- **THEN** the decision is `Ask`, even if the manifest declares no guarded paths

#### Scenario: AFloorDeclarationHoldsAgainstAGrant

- **GIVEN** a location declared in the enforcement floor, and a grant covering it
- **WHEN** a tool writes or runs a file there
- **THEN** the decision is `Ask`, and without the floor declaration the grant decides

#### Scenario: AnEmptyFloorKeepsTheGuard

- **GIVEN** a manifest whose enforcement floor declares nothing, and a grant covering the manifest and the running hook
- **WHEN** a tool writes either
- **THEN** the decision is `Ask`

#### Scenario: ProjectAnchorOutsideTheFloorDoesNotLoad

- **GIVEN** a guarded, block, exec-through, or write-through declaration anchored at the working directory
- **WHEN** the manifest is loaded
- **THEN** loading fails

#### Scenario: UncoveredInstructionTextIsGuarded

- **GIVEN** instruction text inside a floor directory, with no declaration covering it
- **WHEN** a tool writes it
- **THEN** the decision is `Ask`, and a grant covering it permits the write

#### Scenario: ProjectHookFilesAreEnforcement

- **GIVEN** a broad project grant
- **WHEN** a tool writes a file in a directory a harness loads project hooks from, such as `.github/hooks/`
- **THEN** the decision is `Ask`, even if the manifest declares no guarded paths

### Requirement: ConflictingDeclarationsAreReported

The system SHALL report a declaration that conflicts with another: one location declared in the block class and in a carve-out class, or a link held directly inside a carve-out directory whose target lands under a stricter declaration with no carve-out of the same class.

A block declaration nested beneath a carve-out directory is not a conflict.
`PrecedenceIsOneRule` resolves it, block wins, and the layout is a valid way to write a policy.

A declaration names a location and not the entries beneath it, so a link inside a carve-out directory is followed by the path's chain and not by the declaration's.
Under `PrecedenceIsOneRule` the target hop then decides, and the carve-out the operator wrote has no effect on operations through that link.
An operator who wrote the carve-out expected it to work, so silence is the wrong answer, and the report names the target that would need a declaration of its own.

Computing the carve-out for the target from the carve-out on the link is refused.
Creating a link inside a write-through directory is itself a permitted write, so inheritance would let an agent widen its own permissions in one unprompted step.

Reporting is at session start, where an agent can show it, and in the manifest test suite, where a change that introduces a conflict fails.
The runtime verdict is unaffected: the block class wins, and the strictest hop decides.

#### Scenario: OneLocationInBlockAndACarveOut

- **GIVEN** the same location declared in the block class and in the write-through class
- **WHEN** the manifest is validated
- **THEN** the conflict is reported, naming both declarations

#### Scenario: BlockNestedBeneathACarveOut

- **GIVEN** a block declaration for a file beneath a write-through directory
- **WHEN** the manifest is validated
- **THEN** no conflict is reported

#### Scenario: LinkInsideACarveOutLeadingToAStricterLocation

- **GIVEN** a link held directly inside an exec-through directory whose target lies under a guarded declaration with no exec-through declaration of its own
- **WHEN** the manifest is validated
- **THEN** the link is reported, naming the target it would need declared

#### Scenario: LinkInsideACarveOutLeadingToUndeclaredSpace

- **GIVEN** a link held directly inside an exec-through directory whose target lies under no declaration
- **WHEN** the manifest is validated
- **THEN** no conflict is reported

#### Scenario: LinkInsideACarveOutLeadingToACarveOut

- **GIVEN** a link held directly inside an exec-through directory whose target lies under another exec-through declaration
- **WHEN** the manifest is validated
- **THEN** no conflict is reported

### Requirement: RunRequiresAnExecThroughDeclaration

A program held in a guarded location SHALL be runnable without a prompt only where an exec-through declaration covers it.

Permission to run a file held in a location is wider than permission to read one: the hook judges the invocation, not what the program then does.
The reads that proceed under every guarded location do not make its programs runnable, and a location a later change declares guarded does not become runnable with it.

#### Scenario: GuardedLocationIsNotRunnable

- **GIVEN** a location covered by a guarded declaration and by no exec-through declaration
- **WHEN** a shell command runs a program held there
- **THEN** the decision is `Ask`

#### Scenario: ExecThroughLocationIsRunnable

- **GIVEN** a location covered by an exec-through declaration
- **WHEN** a shell command runs a program already held there
- **THEN** the call proceeds

#### Scenario: ExecThroughLocationStaysReadable

- **GIVEN** a location covered by an exec-through declaration
- **WHEN** a tool call reads a file held there
- **THEN** the call proceeds

### Requirement: UserPolicyAddsDeclarations

Sentinel SHALL read one user policy, the file `sentinel/guarded-paths.toml` in the user's configuration directory, and every declaration in it SHALL apply in every supported harness exactly as a declaration of the same class in the shipped manifest applies.

The user's configuration directory is the value of `XDG_CONFIG_HOME` where that value is an absolute path, and `~/.config` otherwise.
The location and the form of the file are what a user writes against, so they are named here.

The user policy SHALL hold only guarded declarations and block declarations, each in the shipped manifest's form.
A user policy that holds any other table or key SHALL fail to load.
Ignoring the entry would hide a misspelled table name, and the user would believe a location is protected when it is not.

An absent user policy SHALL have the effect of an empty one and SHALL NOT be reported, because most users write none.
A user policy is absent when nothing is at its location, and each directory on the way to that location either is a directory or does not exist.

A user policy whose location cannot be reached SHALL fail to load, as `UserPolicyLoadFailureIsReported` describes.
A location cannot be reached when the file, or a directory on the way to it, is a link whose target is missing, or when a part of the path that must be a directory is not one.
A link at the location shows that a user set a policy up, so a missing target is a lost policy and not an unwritten one.

Sentinel SHALL NOT read a policy from a repository or from the working directory.
An agent can create a file there without a prompt, and a cloned repository arrives with files its author wrote.

#### Scenario: UserBlockDeclaration

- **GIVEN** a user policy that declares a file in the block class, and a shipped manifest that does not declare it
- **WHEN** a tool call reads the file in any supported harness
- **THEN** the call is refused, with no prompt

#### Scenario: UserGuardedDeclaration

- **GIVEN** a user policy that declares a directory guarded, and a shipped manifest that does not declare it
- **WHEN** a tool call writes a file beneath the directory, and another reads one
- **THEN** the write asks and the read proceeds

#### Scenario: NoUserPolicy

- **GIVEN** no file at the user policy's location
- **WHEN** a session starts and tool calls are judged
- **THEN** every verdict is the shipped manifest's, and nothing about the user policy is reported

#### Scenario: NoUserPolicyDirectory

- **GIVEN** a configuration directory that holds no `sentinel` directory
- **WHEN** a session starts and tool calls are judged
- **THEN** every verdict is the shipped manifest's, and nothing about the user policy is reported

#### Scenario: UserPolicyIsALinkToAMissingFile

- **GIVEN** a link at the user policy's location, and no file at the link's target
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason says that the link's target is missing

#### Scenario: UserPolicyDirectoryIsALinkToAMissingDirectory

- **GIVEN** a link in place of the directory that holds the user policy, and no directory at the link's target
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the link

#### Scenario: ConfigurationDirectoryIsALinkToAMissingDirectory

- **GIVEN** a link in place of the user's configuration directory, and no directory at the link's target
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the link

#### Scenario: UserPolicyDirectoryIsAFile

- **GIVEN** a regular file in place of the directory that holds the user policy
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the file that is not a directory

#### Scenario: ConfigurationDirectoryIsSet

- **GIVEN** `XDG_CONFIG_HOME` set to an absolute path, and a user policy beneath that path
- **WHEN** a tool call is judged
- **THEN** the declarations of that file apply

#### Scenario: ConfigurationDirectoryIsNotAbsolute

- **GIVEN** `XDG_CONFIG_HOME` set to a relative path, and a user policy at `~/.config/sentinel/guarded-paths.toml`
- **WHEN** a tool call is judged
- **THEN** the declarations of the file beneath `~/.config` apply

#### Scenario: TableTheUserPolicyMayNotHold

- **GIVEN** a user policy that holds a write-through table
- **WHEN** the user policy is loaded
- **THEN** the load fails, and the reason names the table

#### Scenario: PolicyFileInAProject

- **GIVEN** a file named `sentinel/guarded-paths.toml` in the working directory
- **WHEN** a tool call is judged
- **THEN** no declaration of that file applies

### Requirement: UserPolicyNeverWeakensAVerdict

For every path, every operation, and every user policy that loads, the verdict Sentinel reaches with the user policy SHALL be at least as strict as the verdict it reaches without it.

Strictness is ordered as `PrecedenceIsOneRule` orders it: a refusal over an `Ask`, and an `Ask` over a call that proceeds.
A user declaration is judged with the shipped declarations under that one rule, so a shipped carve-out that lies closer to a path than a user guarded declaration still decides.

A file that could weaken a verdict would make every route to writing it a route around the shipped policy.

#### Scenario: UserGuardedBeneathAShippedBlock

- **GIVEN** a shipped block declaration for a directory, and a user guarded declaration for a file beneath it
- **WHEN** a tool call reads the file
- **THEN** the call is refused

#### Scenario: UserGuardedBeneathAShippedWriteThrough

- **GIVEN** a shipped write-through declaration for a directory, and a user guarded declaration for a directory beneath it
- **WHEN** a tool call writes a file in the user's directory
- **THEN** the decision is `Ask`

#### Scenario: UserGuardedAboveAShippedWriteThrough

- **GIVEN** a user guarded declaration for a directory, and a shipped write-through declaration for a directory beneath it
- **WHEN** a tool call writes a file in the write-through directory
- **THEN** the call proceeds, as it does without the user policy

#### Scenario: UserGuardedAtAShippedCarveOut

- **GIVEN** a user guarded declaration for exactly the location of a shipped exec-through declaration
- **WHEN** a shell command runs a program held there
- **THEN** the verdict is the one reached without the user policy

#### Scenario: UserBlockInsideTheFloor

- **GIVEN** a user block declaration for a file inside the enforcement floor
- **WHEN** a tool call reads the file
- **THEN** the call is refused

### Requirement: UserPolicyLoadFailureIsReported

Where an implementation cannot load a user policy that is not absent, every shipped declaration SHALL still apply, a call to a tool the implementation gates SHALL reach the user as an `Ask`, refused where the invoking agent honors no prompt, a call to a tool it is registered for but does not gate SHALL proceed, and the failure SHALL be reported where the invoking agent can report it, naming the user policy file.

A user policy fails to load when its location cannot be reached, when it cannot be read, when it does not parse, or when it holds a table, key, or declaration `UserPolicyAddsDeclarations` does not allow.
`UserPolicyAddsDeclarations` says when a user policy is absent and when its location cannot be reached.
The declarations it held are then not in force, so the session has lost protections the user wrote.
The prompt is the pressure to repair the file, as `LoadFailureIsReported` gives for the shipped manifest, and the repair is made outside the agent.

Block declarations that are valid SHALL stay in force when another part of the user policy fails validation.

#### Scenario: UnparsableUserPolicy

- **GIVEN** a user policy that does not parse
- **WHEN** a tool call is intercepted
- **THEN** a mutating call asks and a read proceeds, a path the shipped manifest blocks is still refused, and the report names the user policy file

#### Scenario: UnreadableUserPolicy

- **GIVEN** a user policy that exists and that the hook cannot read
- **WHEN** a mutating tool call is intercepted
- **THEN** the decision is `Ask`, and the report names the user policy file

#### Scenario: UnreachableUserPolicy

- **GIVEN** a link at the user policy's location, and no file at the link's target
- **WHEN** a session starts and tool calls are intercepted
- **THEN** a mutating call asks and a read proceeds, a path the shipped manifest blocks is still refused, and the report names the user policy file

#### Scenario: UnreachableUserPolicyOnAnAgentThatCannotPrompt

- **GIVEN** a link at the user policy's location, and no file at the link's target
- **WHEN** a mutating tool call is intercepted on an agent that honors no prompt
- **THEN** the call is refused, and the reason names the load failure

#### Scenario: ValidBlockTableBesideAnInvalidOne

- **GIVEN** a user policy whose block table is valid and whose guarded table holds a record with no path
- **WHEN** a tool call reads a file the block table declares
- **THEN** the call is refused

#### Scenario: BrokenUserPolicyOnAnAgentThatCannotPrompt

- **GIVEN** a user policy that does not parse
- **WHEN** a mutating tool call is intercepted on an agent that honors no prompt
- **THEN** the call is refused, and the reason names the load failure
