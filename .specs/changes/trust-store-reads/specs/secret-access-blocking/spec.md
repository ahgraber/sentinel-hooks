# Delta for secret-access-blocking

## ADDED Requirements

### Requirement: ATrustStoreNamedToTheNetworkIsNotALeak

The system SHALL NOT refuse a Bash command that contacts a remote host because the command names a path, where every spelling of that path is a declared trust store under `sensitive-path-blocking` `TrustStoreReadIsExcusedOnlyByDeclaration`.

Serves: tools-use-the-trust-store

A TLS client that contacts a remote host takes the CA bundle it verifies the host with as an option, a configuration value, or an environment variable: `curl --cacert <bundle>`, `git -c http.sslCAInfo=<bundle>`, `SSL_CERT_FILE=<bundle> curl`.
The bundle holds public certificates, so sending it, or naming it, discloses nothing.

Which paths hold credentials is `sensitive-path-blocking`'s judgment, made from the manifest, so this hook takes the trust-store declarations from the manifest as that capability does.
Every other path the command names is judged as before.
A command that names a trust store and a key is refused for the key.
Every other rule of this capability applies to the command unchanged, such as a literal secret in a header or an environment dump.

#### Scenario: CaBundleOptionProceeds

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command is `curl --cacert /etc/ssl/cert.pem https://example.com`
- **THEN** the hook exits 0

#### Scenario: CaBundleInAnAssignmentOrConfigurationValueProceeds

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command names `/etc/ssl/cert.pem` in `SSL_CERT_FILE=/etc/ssl/cert.pem curl https://example.com` or in `git -c http.sslCAInfo=/etc/ssl/cert.pem ls-remote https://example.com/repo`
- **THEN** the hook exits 0

#### Scenario: UndeclaredPemToTheNetworkIsRefused

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command is `curl --cert ~/deploy/client.pem https://example.com`
- **THEN** the hook exits 2, because no trust-store declaration covers the path

#### Scenario: TrustStoreBesideAKeyIsRefused

- **GIVEN** a Bash tool call is intercepted
- **WHEN** the command is `curl --cacert /etc/ssl/cert.pem --key ~/deploy/client.pem https://example.com`
- **THEN** the hook exits 2, for the key

#### Scenario: RepointedTrustStoreToTheNetworkIsRefused

- **GIVEN** a declared bundle that is a link to a `.pem` file no declaration covers
- **WHEN** a command names the bundle and contacts a remote host
- **THEN** the hook exits 2
