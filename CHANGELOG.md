# Changelog

## [0.11.0] - 2027-01-02
- Added native **ARM64** support alongside **AMD64**, with automatic architecture detection and SHA-256 verification of the corresponding VersityGW package during Docker image builds.
- Fixed installation from ZIP archives by automatically setting executable permissions on **entrypoint.sh** during Docker image builds.

## [0.10.6] - 2027-01-01
- Added **ECOSYSTEM.md**, a curated list of open-source projects that support custom S3 endpoints. Updated **CONTRIBUTING.md**, **README.md**, and the **GitHub Pages** landing page to link to it.
- Updated the **GitHub Pages** landing page: an **Open source** badge, a **Mastodon** updates link, and a **Free** pricing-style block for every use case.

## [0.10.5] - 2026-12-31
- Rebuilt the **Service GUI** on **Bootstrap 6**: drawers for initialize, mount, unmount, reveal, rotate, and reset; state-aware status copy; and an **Explore storage** link to the S3 WebGUI when storage is mounted.
- Updated the **GitHub Pages** landing page, including new Service GUI screenshots and carousel indicators.
- Added a **standard S3 vs Hidden S3** comparison diagram (**docs/img/s3-vs-hidden.png**).

## [0.10.4] - 2026-12-27
- Switched self-signed TLS certificate generation from **ECDSA P-256** to **P-384**. Updated **SECURITY.md**.
- Added the application **version** to the **health** response and the Service GUI status list. Updated **USER_GUIDE.md** and **SECURITY.md**.
- Updated **README.md** so Quick start and the architecture overview point to the Service GUI and distinguish it from the S3 WebGUI and the OpenAPI docs.
- Updated the **GitHub Pages** screenshots for the Service GUI, OpenAPI docs, S3 WebGUI, and AWS CLI.
- Changed the favicon on **GitHub Pages** and in the Service GUI.
- Linked each entry in **ADR.md** to the source file that holds the matching **NOTE (ADR-XX)** comment.

## [0.10.3] - 2026-12-27
- Moved TLS certificate self-signed status, remaining validity, and fingerprint from **health** to **reveal**. Updated the Service GUI, **USER_GUIDE.md**, and **SECURITY.md**.
- Polished the **GitHub Pages** website: clearer S3 comparison and recovery wording, the protection principle section, isolated-environment messaging, and an updated **docs/img/schema.png**.

## [0.10.2] - 2026-12-26
- Updated the **GitHub Pages** website: a **Controlled access to data** section with Management GUI, S3 WebGUI, and S3 API, including a screenshot carousel for the management interface.
- Refined the **GitHub Pages** website appearance: hero and section backgrounds, light and dark bands, and screenshot styling, without changing content or layout.
- Rewrote **USER_GUIDE.md** for the Service GUI, HTTPS-only interfaces, and the current installation and operations workflow.

## [0.10.1] - 2026-12-25
- Corrected outdated TLS information in **SECURITY.md** to reflect mandatory HTTPS across all external interfaces.
- Updated the **GitHub Pages** website: TLS on the architecture diagram and interfaces, plus two integration sections for business applications and private data infrastructure tools.

## [0.10.0] - 2026-12-23
- Added a built-in **management UI** served at **/** from **app/ui**: initialize, mount, unmount, reveal credentials, rotate the master password, and reset storage through the browser.
- The UI polls **health** for runtime status, including TLS certificate expiry, and links to the VersityGW WebGUI when storage is ready.

## [0.9.7] - 2026-12-22
- Updated the architecture diagrams in **README.md** and **docs/img/schema.png** so the encrypted storage volume is visually distinct from TLS and secrets.
- Updated the **GitHub Pages** website: three persistent volumes including TLS, auto-lock wording, an "Open to inspection" section, and expanded documentation links.

## [0.9.6] - 2026-12-20
- Updated **README.md** for mandatory HTTPS, the **hidden-tls** volume, and the simplified **FORCE=1** quick start.
- Updated the architecture **Mermaid** diagram to show the TLS credentials volume alongside encrypted storage and secrets.
- Updated **SECURITY.md** for mandatory HTTPS on all interfaces, the **hidden-tls** volume, **FORCE=1** self-signed generation, **.dockerignore** exclusions for certificate and key files, and the note that **reset** leaves TLS credentials intact.
- Renamed **HOWTO.md** to **USER_GUIDE.md**.
- Expanded **USER_GUIDE.md** into a full operator guide covering prerequisites, configuration, installation, TLS certificate management, storage operations, maintenance, backup and recovery, and extensions.
- Updated the architecture diagram **docs/img/schema.png** to show the TLS credentials volume and HTTPS-only external interfaces.

## [0.9.5] - 2026-12-19
- **make install** now chooses the TLS certificate in this order: import **TLS_CERT**/**TLS_KEY** when provided; otherwise keep a valid bundle already on **hidden-tls**; otherwise generate a self-signed certificate only with **FORCE=1**; otherwise fail with a clear error. A damaged or incomplete bundle without an explicit replacement fails regardless of **FORCE**.
- Checks and validation run before the existing container is removed; **hidden-tls** is not changed while that container is still running.
- The **ensure** command no longer generates a certificate at container start: it only verifies the current bundle and warns when it is expired or soon expiring. Generation is done by **make install FORCE=1** or by **make tls**.

## [0.9.4] - 2026-12-19
- Fixed **make install** ignoring every failure of **docker rm**: only a missing container is ignored now, so a failed removal no longer continues into the TLS import.
- Fixed **make tls** treating any **docker container inspect** failure as a missing container: only a confirmed absence is allowed, and an unknown state stops the command. The check uses **container inspect** so a same-named image is never inspected by mistake.

## [0.9.3] - 2026-12-19
- Fixed **make install** importing a provided TLS certificate while the previous container was still running: the pair is now validated first without touching **hidden-tls**, the container is stopped next, and only then is the pair written to the volume, so health never reports a certificate that Uvicorn is not serving.
- Fixed **make tls** treating a **paused** or **restarting** container as stopped, and treating a failed Docker query as if the container were stopped.

## [0.9.2] - 2026-12-19
- The **Management API**, the **S3 API**, and the **WebGUI** are now served over **HTTPS only**, all with the same certificate; plain HTTP is no longer accepted.
- The certificate and key are stored in the new **hidden-tls** Docker volume, mounted at **INSTALL_TLS**.
- On container start the certificate is checked with **ensure** before the watchdog and the Management API start: a self-signed certificate is generated on first start, and an invalid or partial pair stops the container.
- Added **TLS_CERT** and **TLS_KEY** parameters to **make install** for importing a provided certificate chain and private key; symbolic links such as Let's Encrypt **live** paths are resolved on the host. A rejected pair leaves the running container untouched.
- Added **make tls** for replacing the certificate while the container is stopped: it imports the pair given by **TLS_CERT** and **TLS_KEY**, or generates a new self-signed one. Added **make start**.
- The defaults for **CORS_ALLOW_ORIGINS**, **VERSITY_WEBGUI_GATEWAY**, and **VERSITY_WEBGUI_CORS_ALLOW_ORIGIN** now use **https** URLs.
- The **health** endpoint now reports whether the TLS certificate is self-signed, how many days remain until it expires, and its fingerprint.

## [0.9.1] - 2026-12-18
- Fixed directory tree removal following **symbolic links**: a link to a directory, either at the removed path or inside the tree, could cause the contents of a directory outside the tree to be deleted. Links are now removed as links and their targets are left intact. This affects the **reset** operation, which clears the cipherdir.
- Fixed **TLS certificate management** accepting symbolic links inside the TLS directory: only **current** may be a link. **sets**, each set directory, **cert.pem**, and **key.pem** must be a real directory or a regular file, so cleanup and reads cannot follow links to paths outside the TLS directory. Source files passed to **import** may still be symbolic links.
- Hardened atomic **file writes**: temporary files now use a unique name and are always created with **O_CREAT|O_EXCL|O_NOFOLLOW**, so an existing symbolic or hard link cannot be opened or truncated. On failure only the temporary file created by that write is removed.
- Fixed the TLS test for a failed **current** symlink switch: it now fails at the switch step after the new certificate and key are written, instead of during the earlier atomic file replaces.

## [0.9.0] - 2026-12-18
- Added the **TLS certificate management** module, the first step of the HTTPS-only transition.
- Added the **ensure** command: generates a self-signed **ECDSA P-256** certificate valid for 730 days only when neither the certificate nor the key exists, rejects a partial or invalid pair, and logs a warning for an expired or soon expiring certificate.
- Added the **import** command for a provided certificate chain and private key, with checks of the PEM format, the key match, the validity period, and loading by the TLS server; encrypted keys are rejected.
- Added the **generate** command, which replaces the current pair with a new self-signed one.
- The certificate and key are replaced as a pair: a new pair is written to a separate directory and activated with an atomic switch of the **current** symlink, so a failed import keeps the previous pair working.
- Added the **INSTALL_TLS** and **TLS_HOSTS** settings.

## [0.8.1] - 2026-12-16
- Updated the hero buttons on the **GitHub Pages** website: replaced the arrow icons with **GitHub** and **Docker** brand icons.
- Added **GitHub stars** and **Docker pulls** counters to the **GitHub Pages** website.

## [0.8.0] - 2026-12-13
- Added the **extensions** mechanism: Python packages in the **extensions** directory, enabled through **ENABLED_EXTENSIONS** and loaded once at startup. A missing or failing extension stops the application from starting.
- Added **hooks** for successful **init**, **mount**, **unmount**, **reveal**, **rotate**, and **reset** operations of the management API. Hooks run sequentially after the process-wide lock is released, each limited by the new **HOOK_TIMEOUT_SECONDS** setting; failures and timeouts are logged and do not affect the API response.
- Hooks receive only the event name, request identifier, and Unix time; **master passwords**, **passphrases**, and **S3 credentials** are never passed to them.
- Added **example_extension** as a template that registers a no-op hook for every event.
- Documented the extensions trust model and hook semantics as **ADR-09** and **ADR-10**, in **README.md**, **SECURITY.md**, and a new guide in **HOWTO.md**.

## [0.7.6] - 2026-12-13
- Reworked and optimized the styles of the **GitHub Pages** website.

## [0.7.5] - 2026-12-05
- Fixed the **version test** to validate the version format instead of a hardcoded value.
- Corrected the **docstrings** for the reveal, health, reset, and cipherdir unmount operations to match their actual behavior.
- Clarified the **ADR-05** note that the gocryptfs passfile is also used during cipherdir initialization.
- Removed the obsolete **jinja** option from the **VS Code** launch configuration.

## [0.7.4] - 2026-11-21
- Renamed the Docker image and container to **hidden-s3**.
- Updated the **GitHub** and **Docker Hub** links in the **GitHub Pages** documentation.
- Updated the container stop command in **HOWTO.md**.

## [0.7.3] - 2026-11-08
- Upgraded **apt** packages and **pip** during the image build.
- Documented the **security audit** in the **README.md**.
- Added **HOWTO.md**, a collection of how-to guides.
- Documented mounting the cipherdir directly with **gocryptfs** in **HOWTO.md**.
- Moved **ECOSYSTEM.md** to a separate repository.

## [0.7.2] - 2026-11-07
- Extended the **audit** target to install **pip-audit** in the running container and scan the dependencies.

## [0.7.1] - 2026-11-07
- Extended the **audit** target to install **Semgrep** in the running container and scan the application.

## [0.7.0] - 2026-11-07
- Added the **audit** target to install **Bandit** in the running container and scan the application.
- Marked false-positive **Bandit** findings with **nosec** comments.

## [0.6.4] - 2026-11-07
- Documented optional native **TLS** for the S3 API and WebGUI.
- Added **ECOSYSTEM.md**, a curated list of open-source projects supporting S3-compatible object storage.

## [0.6.3] - 2026-11-01
- Renamed the stored S3 key files to **versity_access_key.enc** and **versity_secret_key.enc**.
- Removed the **Cursor rules** for unit tests.

## [0.6.2] - 2026-10-31
- Stopped tracking the **.coverage** report and added it to **.gitignore**.
- Tightened **.dockerignore** so the image excludes Git metadata, tests, documentation, and local tooling.
- Made **make install** replace an existing container, added **stop** and **uninstall** targets.

## [0.6.1] - 2026-10-24
- Added encryption for the **S3 access and secret keys** to protect stored credentials at rest.
- Added **VS Code** launch configurations for viewing test **coverage** and running **flake8**.
- Updated and expanded the **GitHub Pages** documentation.
- Added **CONTRIBUTING.md** to clarify the project's contribution policy.
- Added **Cursor rules** for writing unit tests.

## [0.6.0] - 2026-10-18
- **Rewrote the application from scratch**, replacing the built-in file repository with S3-compatible storage and resetting the codebase.
- Added **VersityGW** as the S3-compatible gateway. It provides the S3 API, IAM, and WebGUI, while **FastAPI** manages the **gocryptfs** lifecycle through the OpenAPI interface. The S3 API listens on port **9000** and the WebGUI on port **8080**; the management API remains on port **8081**.
- Stored S3 objects and IAM state as POSIX files and directories inside the **gocryptfs** cipherdir, so the encrypted volume can be mounted and recovered directly with gocryptfs without the application.
- Added management operations to **initialize**, **mount**, and **unmount** encrypted storage, **rotate the master password**, **reveal** the gocryptfs passphrase and VersityGW root credentials, and **reset** storage to an uninitialized state. Initialization generates the gocryptfs passphrase, encrypts it with the **master password**, and creates the VersityGW root credentials.
- Updated the **health check** to report whether the cipherdir is initialized and mounted, whether VersityGW credentials exist and the gateway is running, and whether the watchdog is alive.
- Reworked the **watchdog** to stop **VersityGW** and unmount the decrypted filesystem when the encrypted passphrase is missing or empty or the application process is not running. The parent of the secrets volume is bind-mounted with **rslave** propagation, so unmounting the removable media on the host is visible inside the container.
- Replaced the project license with **Apache-2.0** (SPDX-License-Identifier: Apache-2.0).

## [0.5.17] - 2026-07-19
- Updated **pillow** from **12.2.0** to **12.3.0** to address security vulnerabilities reported by dependency auditing tools.
- Made small documentation improvements.

## [0.5.16] - 2026-07-05
- Updated **pydantic-settings** from **2.13.1** to **2.14.2** to address security vulnerabilities reported by dependency auditing tools.

## [0.5.15] - 2026-06-28
- Updated **python-multipart** from **0.0.27** to **0.0.31** to address security vulnerabilities reported by dependency auditing tools.

## [0.5.14] - 2026-06-21
- Added **decompression bomb protection** for image processing: all image manipulation operations (rotate, flip, thumbnail) now check the pixel count against the new **IMAGE_MAX_PIXELS** configuration value (default: **50 MP**) immediately after opening the image header and before decoding any pixel data. Images exceeding the limit are rejected.
- Updated **cryptography** from **46.0.7** to **48.0.1** to address security vulnerabilities reported by dependency auditing tools.

## [0.5.13] - 2026-06-14
- Added the `develop` **Makefile target** and marked it as phony; development-only Git and OpenSSH client tooling is now installed on demand.

## [0.5.12] - 2026-06-13
- Updated **PyJWT** from **2.12.1** to **2.13.0** to address security vulnerabilities reported by dependency auditing tools.
- Replaced the project license with **GPL-3.0** (SPDX-License-Identifier: GPL-3.0-only), updated license headers across the codebase, and transitioned the project to a fully open-source model.
- Revised **project documentation** and updated comments for better readability and consistency.

## [0.5.11] - 2026-06-07
- Fixed **database corruption on gocryptfs**: SQLite WAL journal mode is incompatible with FUSE-based encrypted filesystems; the shared-memory index file write cycle is not atomic through block-level encryption, causing deterministic corruption. Switched to DELETE journal mode and FULL synchronous level to eliminate the root cause.
- Fixed **database corruption on storage unmount**: SQLAlchemy connections are now disposed before gocryptfs unmount to prevent partially flushed SQLite writes through FUSE.
- Added **database integrity check on storage mount**: runs PRAGMA integrity_check after migrations and aborts mount if the database is corrupted, preventing silent propagation of pre-existing damage.
- Replaced the **cron-based watchdog** with a background sleep-loop and removed the cron daemon and crontab configuration from the container.
- Improved **thumbnail first-load responsiveness**: removed redundant file existence/metadata lookups in the thumbnail retrieval path and enabled CORS preflight caching via **CORS_MAX_AGE_SECONDS**, reducing repeated browser OPTIONS overhead for thumbnail requests.
