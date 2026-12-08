# Tasks: trust-store-reads

## 1. Baseline

- [x] 1.1 Run `scripts/apps-test.sh shared` and `scripts/apps-test.sh pi` before any edit, and record that both pass, so the table refactor in group 2 is judged against a passing suite.

## 2. Exception table (`guarded_paths.py`)

- [x] 2.1 In a new `tests/shared/test_exception_table.py`, add failing tests: `Exceptions.from_manifest` returns a matcher per declared surface; it raises `ManifestError` naming the pattern for an invalid placeholder pattern without a `PathPolicy` being built; a manifest with an unknown surface fails as today.
- [x] 2.2 In `guarded_paths.py`, replace the `EXCEPTION_SURFACES` set with the `Surface` mapping and add `Exceptions.from_manifest`, as `design.md` `OneExceptionTable` describes; move the placeholder pattern check into its surface, and make `_validate_manifest_shape` delegate the exception records.
- [x] 2.3 In `block-sensitive-paths.py`, build `NAME_HEURISTIC_EXCEPTIONS` and the placeholder matcher from `Exceptions.from_manifest`, keeping the module attribute names; run `tests/shared/test_dotenv_placeholders.py` and `tests/shared/test_guarded_surface.py` and confirm they pass unchanged.

## 3. Trust-store declarations (`guarded-surface`)

- [x] 3.1 In a new `tests/shared/test_trust_store_declarations.py`, add failing tests: the shipped trust-store exceptions are exactly the list in `TrustStoresAreDeclared` (`EachTrustStoreIsDeclared`); a pattern with a wildcard outside `/nix/` and `~/.local/state/nix/profiles/` that does not end in `/certifi/cacert.pem` fails validation (`AWildcardOutsideTheNixStoreOrCertifiIsInvalid`); a pattern ending in `/` fails validation (`ATrustStoreExceptionIsNotADirectory`).
- [x] 3.2 In `guarded_paths.py`, add the `sensitive-path-trust-store` surface with its checks and its as-written matcher.
- [x] 3.3 In `guarded-paths.toml`, add one `[[exceptions]]` entry per trust-store declaration, each with a reason.
- [x] 3.4 In `tests/shared/test_trust_store_declarations.py`, test that each spelling of each declared bundle present on the test machine matches a declaration, for each literal declaration and for each `certifi/cacert.pem` under the repository's `.venv`; skip a bundle that is absent (`EveryHopOfAPresentBundleIsDeclared`).

## 4. Name heuristic matched as written (`sensitive-path-blocking`)

- [x] 4.1 In `tests/shared/test_guarded_surface.py`, add a failing test that builds the name-heuristic matcher through `Exceptions.from_manifest` from a manifest declaring a path that is a link to an undeclared file named `deploy-secrets.sh`, and asserts that reading the declared path is refused (`TheNameHeuristicIsExcusedOnlyByDeclaration`: `DeclaredLinkDoesNotExcuseItsTarget`).
- [x] 4.2 In `guarded_paths.py`, give the name-heuristic surface the as-written matcher, as `design.md` `ExceptionsAreMatchedAsWritten` describes.

## 5. Excused surfaces in the rules (`sensitive-path-blocking`)

- [x] 5.1 In a new `tests/shared/test_trust_store_reads.py`, add failing tests through `block-sensitive-paths.py` `main()` with a test manifest whose trust-store declarations name paths under `tmp_path`.
  A fixture makes a declared store unchangeable with `chmod` on the file and its directory, restores the modes in teardown, and skips where the effective user ID is 0.
  The tests: a `Read` of an unchangeable declared path proceeds (`DeclaredTrustStoreIsReadable`); a `Read` of an unchangeable path matched by a `/**/dist-packages/certifi/cacert.pem` declaration proceeds (`WildcardTrustStoreTheUserCannotChangeIsReadable`); a `Read` of a changeable declared `site-packages/certifi/cacert.pem` is refused in the stop form (`TrustStoreTheUserCanChangeIsRefused`); `Write`, `Edit`, and `apply_patch` are refused (`TrustStoreWriteIsRefused`); a link whose every hop is declared and unchangeable is readable (`LinkWhoseEveryHopIsDeclaredIsReadable`); a declared link to an undeclared `.pem` file is refused in the stop form (`RepointedLinkIsRefused`); `~/certs/ca.pem` and `/etc/ssl/certs/server.pem` are refused (`UndeclaredBundleIsRefused`); a declared path inside `.ssh/` is refused (`TrustStoreInsideACredentialDirectoryIsRefused`); a `Read` of `site-packages/other.pem` is refused (`PackageDirExemption`: `KeyInAPackageDirectoryIsRefused`).
- [x] 5.2 In `block-sensitive-paths.py`, add `user_can_change` and `_excused_for_read`, replace the `reading` keyword of `is_zero_access` and `should_block` with `excused`, add the trust-store escape of the extension rule, and pass `_excused_for_read(True, spellings)` for the `Read` tool, as `design.md` `WhetherTheUserCanChangeTheFile` and `TheRulesTakeTheExcusedSurfaces` describe.

## 6. Shell commands (`sensitive-path-blocking`)

- [x] 6.1 In `tests/shared/test_trust_store_reads.py`, add failing tests through `main()` with a Bash payload, using the fixture from 5.1: `cat`, `uv pip install --cert <store>`, and `openssl s_client -CAfile <store>` on an unchangeable declared store proceed (`AnyProgramMayNameATrustStoreTheUserCannotChange`); `cat`, `head`, `sed -n 1p`, and `uv pip install --cert` on a changeable declared store are refused in the stop form (`TrustStoreTheUserCanChangeIsRefused`); `echo x > <store>` and `cp x <store>` are refused where the store is unchangeable (`RedirectionToATrustStoreTheUserCannotChangeIsRefused`, `TrustStoreWriteIsRefused`).
- [x] 6.2 In the same file, test that `export SSL_CERT_FILE=$PWD/<declared certifi path>` is refused (`AnUnresolvedTrustStorePathCountsAsChangeable`), and that `cat` of a declared trust store that does not exist is refused.
- [x] 6.3 In the same file, test that a command the lexer cannot read, which names a declared trust store, is refused (`AMultiLineCommandReachesItsOneLineVerdict`: no exemption applies to an unreadable command).
- [x] 6.4 In `block-sensitive-paths.py`, pass `_excused_for_read(bash_commands.read_only(segment), forms)` for each read word in `_bash_refusal`, and decide a form-only refusal against `_excused_for_read(True, forms)`, as `design.md` `TheRulesTakeTheExcusedSurfaces` describes; run `tests/shared/test_dotenv_placeholders.py` and confirm the placeholder verdicts and text are unchanged.
- [x] 6.5 Add rows to `tests/shared/sensitive-path-cases.json` for `echo x > /etc/ssl/cert.pem` (blocked) and for `cat` of a declared path that does not exist (blocked), so the Pi suite judges them too; the verdict of `cat /etc/ssl/cert.pem` depends on the machine's file permissions, so it stays out of the shared table.

## 7. Generated evidence (`sensitive-path-blocking`)

- [x] 7.1 In a new `tests/shared/test_trust_store_properties.py`, add a Hypothesis property over link chains: generate one to three hops under `tmp_path`, each placed under a declared or an undeclared directory that is writable or not, ending at a `.pem` file in a declared or undeclared directory that is writable or not, and declare the chosen directories in a test manifest.
  Oracle: a `Read` of the first hop proceeds if and only if every hop and the final file are under a declared location and none is writable, as the generator recorded.
  Cover chains with zero links, a repointed declared link, a declared link to a declared file, a chain with one writable hop, and a mix of `**` and literal declarations; skip where the effective user ID is 0.

## 8. `block-leaks` (`secret-access-blocking`)

- [x] 8.1 In a new `tests/shared/test_trust_store_leaks.py`, add failing tests through `block-leaks.py` `main()`: `curl --cacert /etc/ssl/cert.pem https://example.com` proceeds (`CaBundleOptionProceeds`); `SSL_CERT_FILE=/etc/ssl/cert.pem curl https://example.com` and `git -c http.sslCAInfo=/etc/ssl/cert.pem ls-remote https://example.com/repo` proceed (`CaBundleInAnAssignmentOrConfigurationValueProceeds`); `curl --cert ~/deploy/client.pem https://example.com` is refused (`UndeclaredPemToTheNetworkIsRefused`); a command that names the trust store and `--key ~/deploy/client.pem` is refused (`TrustStoreBesideAKeyIsRefused`); a declared link to an undeclared `.pem` file named in `curl --cacert` is refused (`RepointedTrustStoreToTheNetworkIsRefused`); `curl --cacert` with a declared `certifi` bundle the user can change proceeds, because this hook judges what is sent, not who can change the file.
- [x] 8.2 In the same file, test that a manifest that fails to load or validate leaves `curl --cacert /etc/ssl/cert.pem https://example.com` refused.
- [x] 8.3 In `block-leaks.py`, load the manifest through `Exceptions.from_manifest` and excuse trust-store tokens in the egress path rule, as `design.md` `BlockLeaksExcusesTrustStoresByToken` describes, and update the module docstring.

## 9. Documentation

- [x] 9.1 In `user_guide/asks-and-refusals.qmd`, after "Ordinary project reads and edits, tests, and commits proceed without a Sentinel prompt.", state that the public CA certificate bundles of the system and Nix can be read and named to any tool, that a bundle the user can change, such as Homebrew's or a virtual environment's `certifi` bundle, stays refused except as `curl --cacert` and similar options to a network command, and that a write to any bundle is refused.
- [x] 9.2 Add an entry under `[Unreleased]`, `Changed`, in `CHANGELOG.md`, drafted with the `changelog` skill.

## 10. Checks

- [x] 10.1 Run `scripts/apps-test.sh` for `shared`, `claude`, `codex`, `copilot`, and `pi`.
- [x] 10.2 Run the hooks on every changed file, as `CLAUDE.md` "Definition of Done" gives the command.
