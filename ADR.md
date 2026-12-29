# ADR Registry

This file indexes architectural decisions referenced in code through
`NOTE (ADR-XX)` comments. The source of truth is the code. Use global
search across the project for details.

- ADR-01: [Naming and code style conventions follow PEP 8.](./app/constants.py)
- ADR-02: [Application runs inside a Docker container.](./Makefile)
- ADR-03: [gocryptfs is used for filesystem-level encryption.](./Dockerfile)
- ADR-04: [gocryptfs passphrase is protected by master password.](./app/services/gocryptfs_init.py)
- ADR-05: [gocryptfs passphrase is provided through tmpfs.](./app/services/gocryptfs_init.py)
- ADR-06: [Cipherdir initialization is a one-time operation.](./app/services/gocryptfs_init.py)
- ADR-07: [Cipherdir uses a Docker volume; secrets use a bind mount.](./Makefile)
- ADR-08: [S3 credentials are encrypted with gocryptfs passphrase.](./app/runtime/versity.py)
- ADR-09: [Extensions are trusted in-process code.](./app/hooks.py)
- ADR-10: [Hooks run after a successful operation, outside a lock.](./app/hooks.py)
