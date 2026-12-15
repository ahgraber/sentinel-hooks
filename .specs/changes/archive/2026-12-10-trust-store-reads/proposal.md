# Proposal: trust-store-reads

## Intent

The extension rule refuses every path that ends in `.pem`, `.crt`, or `.cer`, wherever it is.
It therefore refuses the public CA certificate bundles that TLS clients use: the system trust store, such as `/etc/ssl/cert.pem`, the bundles that Homebrew and Nix install, and the bundle that the Python package `certifi` installs.
These files hold only public certificates.
A tool that loads its bundle itself is not affected, because no hook sees that read.
A command that names a bundle is refused: `curl --cacert <bundle>`, `SSL_CERT_FILE=<bundle> uv pip install`, or a read of the bundle.
The refusal protects nothing.

This change lets a read of a declared trust-store path proceed where the user cannot change the file, as for a system or Nix bundle.
A bundle the user can change, such as a Homebrew bundle or a `certifi` bundle in a virtual environment, stays refused.
A write stays refused: an agent that adds a certificate to a trust store makes every client that reads it trust that certificate, so the agent can intercept the client's TLS traffic.

## User Stories

### Story: tools-use-the-trust-store

As a developer whose agent runs tools that verify TLS certificates, I want the agent to name and read the CA bundle those tools use, so that those tools work without a refusal that protects no secret.

North star: "Ordinary, recoverable work proceeds without friction."

### Story: the-trust-store-stays-unwritable

As a developer, I want a write to a trust store to stay refused, so that an agent cannot make my TLS clients trust a certificate it chose.

North star: "Sentinel refuses credential access, exfiltration, privilege escalation, and persistence."

### Story: no-key-through-a-trust-store-link

As a developer, I want a link at a trust-store path to be refused when it leads to a file outside the declared trust stores, so that an agent cannot repoint a bundle at a private key and read the key.

North star: "Degradation never grants more than the full encoding would."

### Story: a-bundle-i-can-change-stays-out-of-context

As a developer, I want the contents of a trust store I can change to stay out of the agent's context, so that a bundle the agent or another process could have altered never reaches the agent through an exception made for public certificates.

North star: "Degradation never grants more than the full encoding would."

### Story: no-secret-through-an-exception-link

As a developer, I want every declared exception to cover only the path it names, so that an agent cannot replace a declared file with a link to a secret and read the secret under the declaration.

North star: "Degradation never grants more than the full encoding would."

## Scope

**In scope:**

- `guarded-surface`: the manifest declares the trust-store paths as exceptions for a new trust-store surface.
  `NameHeuristicExceptionIsDeclared` is removed: the program that renders the MCP environment file belongs to the user's configuration, and keeping it from agents is the user's responsibility.
- `sensitive-path-blocking`: a read of a declared trust-store path escapes the extension rule.
  A write does not.
  A link escapes only if every spelling, each hop included, is itself declared.
  A read, by any tool or shell command, escapes only where the user cannot change the file.
- `sensitive-path-blocking` `TheNameHeuristicIsExcusedOnlyByDeclaration`: a name-heuristic declaration is matched as written, so a declared link does not excuse its target.
- `secret-access-blocking`: `block-leaks` does not refuse a command that contacts a remote host for naming a declared trust store.
- One exception table in `guarded_paths.py` that holds each exception surface's pattern checks, matching rule, and refusal wording, and through which every hook loads its exceptions.
- The user guide, the changelog, and the `*.pem` exemption statement in `SensitivePathBlocking`, which says the extension rule applies regardless of location.

**Decided against:**

- A trust-store directory, such as `/etc/ssl/certs/`.
  An administrator can keep other files in it.
- A check of the file's contents.
  The user chose a declared path list over content inspection on 2026-12-06.
- `block-leaks` judging every path with the sensitive-path rules.
  On 2026-12-06 the user kept the current `block-leaks` policy, because closing the upload of `.crt`, `.tfstate`, and secret-named files would refuse valid commands such as `curl --cacert ./ca.crt` and `scp server.crt host:`.

**Facts that bound this change:**

- A trust store at a path not declared, such as a corporate CA bundle or the copy of `certifi` that `pip` vendors, stays refused.
- A user policy cannot declare exceptions; `user-policy-widening` adds that through the exception table.
- Claude Code's sandbox can deny a declared path, and a denial from any layer is final.

## Approach

Add the surface `sensitive-path-trust-store` to the manifest's exception surfaces.
The extension rule escapes on a read where the spelling matches a trust-store declaration.

Today each exception surface is a name in `EXCEPTION_SURFACES`, and each hook builds its own matcher for it, so the dotenv placeholder and the name heuristic each have their own code in `block-sensitive-paths.py`.
Validation runs only where a `PathPolicy` is built, so a hook that loads the manifest another way gets unvalidated exceptions.
And the caller says which exceptions apply with the `reading` flag, which a third surface would need a second flag for.
This change replaces those with one exception table: each surface holds its pattern checks, its matching rule, and its refusal wording, every hook loads exceptions through it, and a caller passes the set of surfaces whose condition holds for the access.
`design.md` gives the details.

### Each hop is matched literally

The hook resolves a declaration's own link chain when it loads, and a path that matches any hop of that chain matches the declaration.
A probe on 2026-12-06 showed the result for an exception.
A declared bundle that is a link the agent can rewrite, such as Homebrew's `/opt/homebrew/etc/openssl@3/cert.pem`, can be repointed at a private key, and the key's spelling then matches the declaration.
The trust-store surface therefore matches each spelling against the declarations as written, without resolving the declarations.
Every hop of a link must then be declared, and a hop that leaves the declared trust stores is refused.

A missing declaration fails closed: the read is refused, as it is today.
So a declaration list that misses a hop on some platform costs a refusal, not a key.

Nix store paths start with a hash, so their declarations use a `*` within one component, such as `/nix/store/*-ca-certificates.crt`.
The wildcard widens which store names count, and each hop must still match.
A store path that is a link to a file outside the trust stores is refused at that file's spelling.

### Declared paths

- Linux: the six bundle files that Go's `crypto/x509` searches (`root_linux.go`): `/etc/ssl/certs/ca-certificates.crt`, `/etc/pki/tls/certs/ca-bundle.crt`, `/etc/ssl/ca-bundle.pem`, `/etc/pki/tls/cacert.pem`, `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem`, and `/etc/ssl/cert.pem`.
  Also Fedora's `/etc/pki/tls/cert.pem`, and Arch's `/etc/ssl/certs/ca-bundle.crt` with its target `/etc/ca-certificates/extracted/tls-ca-bundle.pem`.
- macOS: `/etc/ssl/cert.pem`, and `/private/etc/ssl/cert.pem`, its spelling through the `/etc` link.
- Homebrew: `etc/openssl@3/cert.pem` and `etc/ca-certificates/cert.pem` under `/opt/homebrew` and under `/usr/local`.
- Nix system bundle (nix-darwin and NixOS): `/etc/static/ssl/certs/ca-certificates.crt`, `/etc/static/ssl/certs/ca-bundle.crt`, `/private/etc/ssl/certs/ca-certificates.crt`, `/private/etc/static/ssl/certs/ca-certificates.crt`, and `/run/current-system/sw/etc/ssl/certs/ca-certificates.crt`.
- Nix store and profiles: `/nix/**/etc/ssl/certs/ca-bundle.crt`, `/nix/**/etc/ssl/certs/ca-certificates.crt`, and `/nix/store/*-ca-certificates.crt`.
  The `/nix/**` declarations cover the default profile, its `per-user/root/profile` and `profile-*-link` hops, the user environment, and the `nss-cacert` bundle.
- Nix user profile: `~/.nix-profile/etc/ssl/certs/ca-bundle.crt` and `~/.local/state/nix/profiles/*/etc/ssl/certs/ca-bundle.crt`.
- Python: `/**/site-packages/certifi/cacert.pem` and `/**/dist-packages/certifi/cacert.pem`.

A `**` declaration is safe under `/nix` and for `certifi`, because nothing there holds a user's own key.
Homebrew is declared by its two exact paths: a declaration such as `/opt/homebrew/etc/*/cert.pem` would also cover a server's own `cert.pem`, which can hold its private key.

Tests resolve the chains present on the test machine, and assert that each hop is declared.

### Which reads proceed

The exception holds only where the user running the hook can change no spelling of the path: neither the file nor the directory that holds it.
The system bundles under `/etc` and `/nix/store` are owned by root, so any tool may read them, and any program may be given them in a shell command.
A Homebrew bundle or a `certifi` bundle in a virtual environment is owned by the user, so it gets no exception: the `Read` tool, `cat`, and `uv pip install --cert` are all refused, in the stop form.
A write that the hook recognizes is refused in both cases.

Two reasons exclude a bundle the user can change.
The user decided on 2026-12-06 that its contents do not pass into the agent's context.
And the hook does not recognize an in-place write such as `sed -i`, which is the interception that the second story forbids; that write is possible only where the user can change the file or its directory.
The read classifier, which admits `cat` and `head` for a dotenv placeholder, does not decide a trust-store verdict.

`program-semantics-table` decides that only directories root alone can change are trusted, because the agent runs as the user; this condition applies the same rule to the bundle.
When that change types each argument by effect, it adds a condition for a bundle the user can change: the catalog shows that the tool only reads the trust store, and that the tool does not pass the file's contents to its output, so the contents do not reach the agent.
`uv pip install --cert <bundle>` meets it; `cat <bundle>` and `openssl x509 -in <bundle>`, which print the certificates, do not.
That change adds the catalog effect `path-load`, a file the program reads for its own use and does not copy to its output, and the condition holds where the reading is complete and each word that names the trust store carries `path-load` and no other effect.
That is a requirement change in `program-semantics-table`.

### `block-leaks`

A probe on 2026-12-06 ran six commands that name `/etc/ssl/cert.pem` through both hooks.
`block-sensitive-paths` refused `cat`, `uv pip install --cert`, and `openssl s_client -CAfile`.
`block-leaks` refused `curl --cacert`, `SSL_CERT_FILE=… curl`, and `git -c http.sslCAInfo=…` with "credential file referenced in a command with network egress".
Its rule matches a `*.pem` name in the command text, which `secret-access-blocking` does not specify and which contradicts that capability's statement that the hook does not judge a file path as a location.
`block-leaks` applies the trust-store exception to the paths that rule matches, through the same declarations.

## Resolved Questions

- 2026-12-06 Scope the exception by a declared path list, not by a check of the file's contents.
  Decided with the user.
- 2026-12-06 Declare the Homebrew, Nix, and further Linux bundles.
  Decided with the user.
- 2026-12-06 Match each hop literally and declare Nix store paths with a hash wildcard, rather than resolve the declarations.
  A probe showed that a resolved declaration excuses the target of a rewritten link.
- 2026-12-06 Declare Homebrew by exact paths and Nix with `/nix/**` and `/nix/store/*` wildcards.
  Decided with the user.
- 2026-12-06 A shell command may name a trust store where the user can change no spelling of it, whatever the program.
  Decided with the user.
  A second condition, a read the classifier recognizes, was also decided then, and withdrawn later the same day by the decision below on bundles the user can change.
- 2026-12-06 `block-leaks` joins the scope, after the probe showed that it refuses `curl --cacert`, `SSL_CERT_FILE=`, and `git -c http.sslCAInfo=` with a bundle.
  Decided with the user.
- 2026-12-06 Build one exception table for every surface, rather than add a trust-store matcher and a second flag beside the existing exceptions.
  An independent review found two defects in the second form: `block-leaks` would load unvalidated exceptions, and the form-only check in `_bash_refusal` would need the new flag set by hand.
  Decided with the user.
- 2026-12-06 Remove `guarded-surface` `NameHeuristicExceptionIsDeclared`; the MCP environment file is the user's responsibility.
  Decided with the user.
- 2026-12-06 Keep the name-heuristic surface in the table and match it as written, so that `user-policy-widening` can let a user declare a name-heuristic exception through the table without the link hole.
  Decided with the user, who added user exceptions to the scope of `user-policy-widening`.
- 2026-12-06 Keep `block-leaks`' own extension list; do not refuse uploads of `.crt`, `.tfstate`, or secret-named files.
  Decided with the user, because valid commands use them.
- 2026-12-06 `program-semantics-table` adds the third condition for a trust store the user can change: the catalog shows that the tool only reads it and does not pass its contents to the agent.
  Decided with the user.
- 2026-12-06 A trust store the user can change gets no exception in this change: the `Read` tool, `cat`, and `head` are refused for it, as is every other command.
  Only a tool that uses the bundle without printing it may be given one, and that arrives with `program-semantics-table`.
  Decided with the user, who decided that the contents of such a bundle do not pass into the agent's context.
- 2026-12-06 Do not excuse a trust store that a command names only as a variable's value, such as `SSL_CERT_FILE=<venv bundle> uv pip install x`.
  A probe in a sandbox that allows the default bundle showed `curl`, Python, and `uv` reaching HTTPS with no CA variable set, so agents set `SSL_CERT_FILE` only when the sandbox denies the default bundle.
  Decided with the user.
- 2026-12-06 Allow a trust-store wildcard under `~/.local/state/nix/profiles/` as well as under `/nix/` and in a `certifi` path.
  Implementation found that the approved list declares `~/.local/state/nix/profiles/*/etc/ssl/certs/ca-bundle.crt`, which the approved wildcard rule rejected; Nix names the profiles there, so no literal list covers them.
  Decided with the user.
- 2026-12-06 In `block-leaks`, a trust-store declaration excuses only the key-like file name; a credential directory in the same path still refuses the command.
  Implementation found that the `certifi` wildcard covers a path under `~/.ssh/`, which `block-sensitive-paths` refuses to read and the requirement as first written would have let a network command upload.
  The user chose this over a credential-directory check inside the trust-store matcher, which would add a third hand-kept copy of the credential-directory list.
  Decided with the user.
- 2026-12-09 Keep `block-leaks`' exception for a trust store the user can change, though it also lets a command upload the bundle.
  Verification found that `curl -F f=@<venv bundle>` passes both hooks, so a server that echoes the request can return the contents of a bundle the user can change to the agent.
  Refusing such a bundle in `block-leaks` would restore the refusal of `curl --cacert <venv bundle>`; `program-semantics-table` closes the gap with the `path-load` effect.
  Decided with the user.
- 2026-12-09 The user can change a file the user owns, or whose directory the user owns, whatever its permissions.
  Verification found that `chmod -R a-w` on a `certifi` directory passes the hooks and makes a bundle the user owns readable, and that a write check inside a sandbox reports a file the user owns as unwritable.
  Single-user Nix installs lose the Nix bundle reads; the check moves to `guarded_paths.py` so that other hooks ask it the same way.
  Decided with the user.
