# Delta for guarded-surface

## ADDED Requirements

### Requirement: TrustStoresAreDeclared

The manifest SHALL declare, as exceptions for the trust-store surface, the CA certificate bundles that TLS clients read on the supported platforms, and each path that a link to one of them passes through.

Serves: tools-use-the-trust-store, no-key-through-a-trust-store-link

The declarations are:

- Linux: `/etc/ssl/certs/ca-certificates.crt`, `/etc/pki/tls/certs/ca-bundle.crt`, `/etc/ssl/ca-bundle.pem`, `/etc/pki/tls/cacert.pem`, `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem`, `/etc/ssl/cert.pem`, `/etc/pki/tls/cert.pem`, `/etc/ssl/certs/ca-bundle.crt`, and `/etc/ca-certificates/extracted/tls-ca-bundle.pem`
- macOS: `/private/etc/ssl/cert.pem`, the spelling of `/etc/ssl/cert.pem` through the `/etc` link
- Homebrew: `/opt/homebrew/etc/openssl@3/cert.pem`, `/opt/homebrew/etc/ca-certificates/cert.pem`, `/usr/local/etc/openssl@3/cert.pem`, and `/usr/local/etc/ca-certificates/cert.pem`
- Nix system bundle: `/etc/static/ssl/certs/ca-certificates.crt`, `/etc/static/ssl/certs/ca-bundle.crt`, `/private/etc/ssl/certs/ca-certificates.crt`, `/private/etc/static/ssl/certs/ca-certificates.crt`, and `/run/current-system/sw/etc/ssl/certs/ca-certificates.crt`
- Nix store and profiles: `/nix/**/etc/ssl/certs/ca-bundle.crt`, `/nix/**/etc/ssl/certs/ca-certificates.crt`, and `/nix/store/*-ca-certificates.crt`
- Nix user profile: `~/.nix-profile/etc/ssl/certs/ca-bundle.crt` and `~/.local/state/nix/profiles/*/etc/ssl/certs/ca-bundle.crt`
- Python: `/**/site-packages/certifi/cacert.pem` and `/**/dist-packages/certifi/cacert.pem`

These files hold public certificates only.
`sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration` excuses a read of a declared path and nothing else.

A wildcard declaration SHALL lie under `/nix/` or under `~/.local/state/nix/profiles/`, or SHALL end in `/certifi/cacert.pem`.
Nothing under `/nix` holds a user's own key, Nix names the profiles under `~/.local/state/nix/profiles/` itself (`profile`, `profile-12-link`), and a `certifi` bundle is installed by a package manager.
A user can change a file in a user profile, so a read of it proceeds only through the link chain Nix makes into `/nix/store`.
A wildcard elsewhere would cover files that a user names: `/opt/homebrew/etc/*/cert.pem` would also cover a server's own `cert.pem`, which can hold its private key.

No trust-store declaration SHALL name a directory.
A certificate directory such as `/etc/ssl/certs/` can hold other files that an administrator keeps there.

The exception matches each spelling against the declarations as written, so a link to a bundle is readable only where each path it passes through is declared.
For each declared bundle present on a machine, every spelling of it SHALL match a declaration.

#### Scenario: EachTrustStoreIsDeclared

- **GIVEN** the shipped manifest
- **WHEN** its trust-store exceptions are read
- **THEN** they name exactly the declarations listed above

#### Scenario: EveryHopOfAPresentBundleIsDeclared

- **GIVEN** a declared bundle that is present on the test machine, as a file or as a link
- **WHEN** each spelling of its path is listed: the path as written, each path its links pass through, and the resolved path
- **THEN** each spelling matches a trust-store declaration

#### Scenario: AWildcardOutsideTheNixStoreOrCertifiIsInvalid

- **GIVEN** a trust-store exception whose pattern holds a wildcard, lies outside `/nix/` and `~/.local/state/nix/profiles/`, and does not end in `/certifi/cacert.pem`
- **WHEN** the manifest is validated
- **THEN** validation fails

#### Scenario: ATrustStoreExceptionIsNotADirectory

- **GIVEN** a trust-store exception whose pattern ends in `/`
- **WHEN** the manifest is validated
- **THEN** validation fails, because a certificate directory can hold files that are not public

## REMOVED Requirements

### Requirement: NameHeuristicExceptionIsDeclared

Removed because: the program that renders the MCP environment file belongs to the user's own configuration, not to Sentinel, and the shipped manifest has never declared it.
Keeping the MCP environment file and its renderer away from agents is the user's responsibility.
The name-heuristic exception surface stays, under `sensitive-path-blocking` `TheNameHeuristicIsExcusedOnlyByDeclaration`.
