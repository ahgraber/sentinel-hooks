# Delta for cross-agent-capability-parity

## MODIFIED Requirements

### Requirement: AdapterNormalizationIsTotal

> Previously: no hook ran on a passthrough tool, so the scans that read every tool call skipped it under an adapter.

Every agent SHALL map each tool name its harness can send onto the declared tool vocabulary, or find the tool in the declaration's passthrough list for that harness.
The agent SHALL refuse a tool name that is in neither.
An agent whose harness reaches the hooks through an adapter refuses at the adapter.
An agent whose harness sends its tool names to the hooks directly refuses through the hook `unlisted-tool-refusal` specifies.
An adapter SHALL pass a payload that does not parse to the hook unchanged, so the hook answers it as it does on a harness that sends payloads to the hooks directly.
Text that is not valid UTF-8, or that holds `NaN`, `Infinity`, or a number outside the range of a double, does not parse.

Serves: guardrails-in-antigravity

The shared hooks gate on a declared vocabulary and allow any tool outside it, because every agent also emits tools no hook judges.
An unmapped name is therefore indistinguishable at the hook from a tool that was never gated, and the call proceeds with nothing refusing it and nothing reporting it.
Invoking the shared implementation satisfies a capability only where the payload reaches that implementation in a form it recognizes, so the mapping is part of the capability rather than a detail of the adapter.

The passthrough list is what lets the refusal hold without refusing every read, search, and MCP call a harness makes.
It records that a person decided no hook judges the tool by its name, which an unmapped name does not.
An adapter SHALL still run the shared hooks on a passthrough tool, under the harness's own name for it, so the checks that read every tool call, such as `secret-access-blocking` `UniversalSecretScan`, judge it as they do on a harness that sends its tool names to the hooks directly.
A tool refused on purpose SHALL be declared refused with its reason, so conformance reports only a tool in no table.
A spelling SHALL sit in at most one of the mapped, passthrough, and refused tables, so no reader decides between them.

A passthrough entry MAY be a name pattern, for a harness whose tool names are generated, such as the MCP tools an editor names after the server that provides them.
A pattern admits every later tool its name matches, including one that writes, so it trades the refusal for that family against an edit per new tool.

#### Scenario: DeclaredPassthroughToolProceeds

- **GIVEN** a tool the declaration lists as passthrough for the harness, by name or by pattern, whose arguments no check that reads every tool call objects to
- **WHEN** the adapter normalizes the payload
- **THEN** the call proceeds, and no hook gates it by its name

#### Scenario: PassthroughToolIsScanned

- **GIVEN** a tool the declaration lists as passthrough for the harness, whose arguments hold a secret
- **WHEN** the adapter runs the shared hooks on it
- **THEN** the call gets the decision `UniversalSecretScan` gives it, as on a harness that sends its tool names to the hooks directly

#### Scenario: SpellingMappedAndPassthrough

- **GIVEN** a declaration that lists a spelling as passthrough and also maps it, directly or through a pattern
- **WHEN** the declaration is read
- **THEN** reading fails, and no adapter runs on it

#### Scenario: MappedToolReachesTheGate

- **GIVEN** a tool the harness emits under its own spelling
- **WHEN** the adapter normalizes the payload
- **THEN** the shared implementation judges it under the declared vocabulary

#### Scenario: UnmappedToolIsRefused

- **GIVEN** a tool name the adapter has no mapping for, and the declaration does not list as passthrough
- **WHEN** the adapter normalizes the payload
- **THEN** the call is refused

#### Scenario: HarnessGainsATool

- **GIVEN** a harness whose tool set has grown since its mapping was written
- **WHEN** conformance checks that mapping against the harness's declared tool set
- **THEN** conformance fails on the tool that is not mapped or listed as passthrough or refused

#### Scenario: PayloadThatDoesNotParseReachesTheHook

- **GIVEN** a payload that does not parse, sent through an adapter
- **WHEN** the adapter runs a hook on it
- **THEN** the hook gives the answer it gives when it reads the payload directly
