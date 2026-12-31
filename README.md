# Hidden S3 — encrypted self-hosted S3 storage

This is S3-compatible object storage for sensitive data on privately
managed infrastructure. It provides filesystem-level encryption
independently of the S3 layer while maintaining full S3 compatibility.

Built on `gocryptfs` and `VersityGW`, the system combines encrypted
storage with an S3-compatible gateway. `VersityGW` provides the S3 API,
IAM, and S3 WebGUI, while `FastAPI` manages the storage lifecycle
through a Service GUI and a REST API. All external interfaces are
available exclusively over HTTPS.

It runs as a `Docker` container with persistent state stored in three
volumes: `cipherdir` for encrypted data, `tls` for TLS credentials,
and a bind-mounted `secrets` volume for internal secrets. The `secrets`
volume can reside on removable media or a separate remote host.

The `cipherdir` is mounted through `gocryptfs` using an encrypted
passphrase stored in `secrets` and unlocked with a `master password`.
When unmounted, the data remains encrypted and inaccessible.

The encrypted filesystem uses a `POSIX` layout, storing S3 objects as
regular files and directories together with IAM data. This allows files
and directories to be transferred directly into or out of the storage
without conversion.

For emergency recovery, the `cipherdir` can be mounted directly with
`gocryptfs` using the decrypted passphrase. The data is not locked into
the application and can be accessed or exported independently.

![version](https://img.shields.io/badge/version-0.10.5-2f81f7)
![test coverage](https://img.shields.io/badge/test%20coverage-99%25-2f81f7)
![security checks](https://img.shields.io/badge/security%20checks-passing-2f81f7)
[![license](https://img.shields.io/badge/license-Apache--2.0-2f81f7)](./LICENSE)

If you like it, star it ⭐ — it helps discoverability. Thank you!

## Documentation

- User guide: [USER_GUIDE.md](./USER_GUIDE.md)
- Architectural decisions: [ADR.md](./ADR.md)
- OWASP self-assessment: [SECURITY.md](./SECURITY.md)

## Quick start

On a Linux host, run the following command from the project root
(requires Make, Docker, and FUSE support):

```sh
make install FORCE=1
```

`FORCE=1` allows local secrets and a self-signed TLS certificate for
trusted environments. For custom installation, TLS certificates, and
external secrets storage, see the [User Guide](./USER_GUIDE.md).

Once the installation is complete, use the Service GUI to initialize
and mount the encrypted storage. Then sign in to the S3 WebGUI with
the root credentials shown during initialization to manage buckets,
files, and user permissions:

| Service GUI — [https://localhost:8081/](https://localhost:8081/)   | S3 WebGUI — [https://localhost:8080](https://localhost:8080)     |
|--------------------------------------------------------------------|------------------------------------------------------------------|
| [![Service GUI](./docs/img/rest-gui.png)](./docs/img/rest-gui.png) | [![S3 WebGUI](./docs/img/web-gui.png)](./docs/img/web-gui.png)   |

The same capabilities are available through the Service REST API and
the S3-compatible API, allowing storage management and data access to be
automated using scripts, command-line tools, and third-party applications.

| Service API — [https://localhost:8081/docs](https://localhost:8081/docs) | S3 API — [https://localhost:9000](https://localhost:9000) |
|--------------------------------------------------------------------------|-----------------------------------------------------------|
| [![Service API](./docs/img/rest-api.png)](./docs/img/rest-api.png)       | [![S3 API](./docs/img/s3-api.png)](./docs/img/s3-api.png) |

That's it — manage the storage in the browser, or use any S3-compatible
client against the S3 API.

## How it works

All persistent data is stored outside the Docker container across
three volumes: two Docker-managed volumes for encrypted storage and TLS
credentials, and a bind-mounted volume for encrypted application secrets.
The TLS credentials are shared across all external interfaces, which
require HTTPS.

| Persistent location                 | Contents                                               |
|-------------------------------------|--------------------------------------------------------|
| `hidden-cipherdir`<br>Docker volume | Encrypted filesystem containing S3 data and IAM state  |
| `hidden-tls`<br>Docker volume       | Certificate chain and unencrypted TLS private key      |
| `/mnt/hidden/secrets`<br>Bind mount | Encrypted gocryptfs passphrase and S3 root credentials |

To access the encrypted filesystem on the `cipherdir` volume, the
`secrets` volume must be available and the `master password` must
be provided. The master password decrypts the `gocryptfs` passphrase
stored on the `secrets` volume. This passphrase is then used to mount
the encrypted filesystem and decrypt the S3 root credentials.

The decrypted filesystem is mounted inside the container and is
externally accessible only through the S3 gateway. It can be
unmounted either manually or automatically.

```mermaid
flowchart LR
    subgraph VOL["External volumes"]
        direction TB
        STORAGE["<b>Encrypted storage</b><br/><small>hidden-cipherdir</small>"]
        TLS["<b>TLS credentials</b><br/><small>hidden-tls</small>"]
        SECRETS["<b>Encrypted secrets</b><br/><small>/mnt/hidden</small>"]
    end

    subgraph INT["Container internals"]
        direction TB
        H["<b>Hidden S3</b><br/>Mounts encrypted storage,<br/>runs the S3 gateway, and<br/>automatically stops the gateway<br/>and unmounts storage when required."]
    end

    subgraph EXT["External interfaces"]
        direction TB
        REST["<b>Service API</b><br/><small>:8081</small>"]
        S3["<b>S3 API</b><br/><small>:9000</small>"]
        GUI["<b>S3 WebGUI</b><br/><small>:8080</small>"]
    end

    STORAGE --> H
    TLS --> H
    SECRETS --> H

    H --> REST
    H --> S3
    H --> GUI

    classDef blue fill:#07539c,color:#fff,stroke:#07539c,stroke-width:2px;
    classDef interface fill:#fff,color:#000,stroke:none;

    class H,TLS blue;
    style STORAGE fill:#333333,color:#fff,stroke:#333333,stroke-width:2px;
    style SECRETS fill:#333333,color:#fff,stroke:#333333,stroke-width:2px;
    class REST,S3,GUI interface;

    style EXT fill:none,stroke:#888,stroke-dasharray:5 5
    style INT fill:none,stroke:#888,stroke-dasharray:5 5
    style VOL fill:none,stroke:#888,stroke-dasharray:5 5
```

When an object is uploaded through the S3 API, `VersityGW` writes it to
the mounted filesystem using standard POSIX operations. These operations
pass through `FUSE` to `gocryptfs`, which transparently encrypts file
contents and filenames before storing them on the underlying filesystem.
Downloads follow the same path in reverse, with data decrypted on the fly.

```mermaid
sequenceDiagram
    participant Client as S3 Client
    participant GW as VersityGW
    participant FS as FUSE
    participant GC as gocryptfs
    participant Disk as Filesystem

    Client->>GW: PUT Object
    GW->>FS: POSIX write()
    FS->>GC: FUSE write request
    Note over GC: Encrypt file contents<br/>and filenames
    GC->>Disk: Write encrypted data

    Note over Client,Disk: Downloads follow the reverse path with transparent decryption
```

As an additional protection layer, a `watchdog` monitors critical
runtime conditions. If the application process stops running or the
`secrets` volume becomes unavailable, it automatically unmounts the
decrypted filesystem and stops the S3 gateway. If the filesystem is
no longer mounted, the watchdog ensures that the S3 gateway is stopped.

## What is protected

The protection model covers physical access to stored data, storage
volumes, or the host system. Encryption remains independent of the S3
layer and application-level access controls.

- **Stolen host or unauthorized disk access.** The `cipherdir` contains
encrypted data only. When the host is powered off or the encrypted
filesystem is unmounted, physical access to the host or storage, raw
disk access, filesystem recovery tools, or direct inspection of the
encrypted volume do not expose plaintext file contents or names.

- **Leaked volume data.** The `cipherdir` and `secrets` volumes are
protected independently. A copied or exposed `cipherdir` remains
encrypted without the corresponding `gocryptfs` passphrase, while the
passphrase stored in `secrets` is itself encrypted and cannot be used
without the `master password`. Even possession of both volumes is
insufficient to access the stored data without the `master password`.

- **Unexpected runtime conditions.** A `watchdog` monitors the
application process, the `secrets` volume, and the encrypted storage.
If a critical condition is detected, it unmounts the decrypted
filesystem and stops the S3 gateway.

- **Container loss or replacement.** Persistent data and secrets are
stored outside the application container, allowing the container to be
replaced without affecting the stored data. The `cipherdir` can also be
mounted directly with `gocryptfs` using the decrypted passphrase,
providing access to its POSIX files and directories independently
of the application.

- **Network traffic interception.** HTTPS is mandatory for all
external interfaces. The Service GUI, management REST API, S3 API,
and S3 WebGUI share a single TLS certificate and private key,
protecting credentials and transferred data from interception and
tampering in transit.

## What is not protected against

The protection model assumes a trusted runtime environment, trusted
extensions, and proper management of passwords and recovery secrets.

- **Runtime host or container compromise.** While the encrypted
filesystem is mounted, decrypted data exists inside the container.
An attacker with sufficient privileges on the host or inside the
container may be able to access the decrypted filesystem directly.

- **Forgotten master password.** The `master password` is not stored
anywhere. If lost, the encrypted passphrase cannot be unlocked and the
storage cannot be recovered (unless the `gocryptfs` passphrase was saved
separately beforehand).

- **Malicious extensions.** Extensions run inside the application
process with full access to its internal state. Installing an extension
requires the same access as modifying the application code, so a
malicious extension is equivalent to a modified application.

## Security audit

The project uses three security analysis tools:

- **Bandit** — scans Python source code for potential security issues.
- **Semgrep** — performs static analysis using Python and security audit rules.
- **pip-audit** — checks Python dependencies for known vulnerabilities.

Run all checks against the running container:

```sh
make audit
```

The audit tools are installed inside the container when invoked.

## See also

The project relies on the following core components:

- Userspace filesystem: [FUSE](https://www.kernel.org/doc/html/next/filesystems/fuse.html)
- Encrypted filesystem: [gocryptfs](https://github.com/rfjakob/gocryptfs)
- S3-compatible gateway: [VersityGW](https://github.com/versity/versitygw)

## License

This project is licensed under the **Apache License 2.0**, allowing
free use, modification, and distribution in accordance with its terms.

See [LICENSE](./LICENSE) for details.
