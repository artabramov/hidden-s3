# User Guide

### Getting started

- [System requirements](#system-requirements)
- [Configuration file](#configuration-file)
- Installation
- Storage initialization

### Storage management

- Mounting and unmounting
- Accessing storage
- Managing users and permissions
- Changing the master password
- Revealing storage credentials
- Resetting storage
- Automatic unmounting

### Maintenance

- Starting and stopping the container
- Managing TLS certificates
- Monitoring storage health
- Viewing logs
- Upgrading
- Uninstallation

### Backup and recovery

- Backing up storage
- Restoring storage
- Emergency recovery without Hidden S3

### Extensions

- Creating an extension
- Registering event handlers
- Enabling and disabling extensions

## System requirements

Hidden S3 is distributed as a Docker container to simplify deployment
across different Linux environments. All application components and
their dependencies are bundled into a single image, eliminating the
need to install and configure them individually on the host.

The host system must meet the following requirements:

- **Processor architecture:** An `x86_64` (`amd64`) processor.
- **Operating system:** Linux with support for FUSE (Filesystem in
  Userspace) and shared mount propagation.
- **Software:** Docker Engine for building and running the container,
  GNU Make for executing installation and maintenance commands, and
  `sudo` for performing privileged filesystem operations.

FUSE allows applications to implement filesystems outside the operating
system kernel. It is used by `gocryptfs` to encrypt and decrypt data
transparently.

Shared mount propagation allows filesystem mount and unmount events
on the host to be reflected inside the container. This is necessary
for detecting the removal of external storage containing application
secrets. The installation process configures it automatically.

To verify that Docker, GNU Make, and the FUSE device are available,
run the following commands on the host:

```sh
docker info
make --version
ls -l /dev/fuse
```

> [!NOTE]
> The current architecture restriction is due to the use of a
> precompiled `VersityGW` package when building the Docker image.
> Supporting additional architectures would require corresponding
> builds of `VersityGW`.

## Configuration file

All user-configurable settings are stored in a single `.env` file
located in the project root. This file is used by both the installation
scripts and the application itself.

During installation, the `Makefile` reads the configuration file to
determine filesystem paths, volume mappings, and network ports. The
same file is then included in the Docker image during the build.
To customize the installation, edit the `.env` file in the project
root before running `make install`.

When the container starts for the first time, the configuration file
is copied from `/opt/hidden/.env` to `/etc/hidden/.env`. On every
startup, the application reads its settings from this copy of the
`.env` file inside the container.

After the container is created, changes to the original `.env` file on
the host have no effect. To update the configuration, edit the `.env`
file on the host and run `make install` again, or edit `/etc/hidden/.env`
inside the container and restart the container.

**Filesystem paths**

The following parameters define the locations of application files,
encrypted data, and secrets.

| Parameter | Default value | Description |
| --- | --- | --- |
| `INSTALL_SOURCE_CODE` | `/opt/hidden` | Application source code and runtime scripts |
| `INSTALL_CIPHERDIR` | `/var/lib/cipherdir` | Encrypted filesystem |
| `INSTALL_MOUNTPOINT` | `/var/lib/mountpoint` | Mountpoint for the decrypted filesystem |
| `INSTALL_SECRETS` | `/var/lib/hidden/secrets` | Application secrets inside the container |
| `VOLUME_SECRETS` | `/mnt/hidden/secrets` | Application secrets on the host |
| `INSTALL_TLS` | `/var/lib/tls` | TLS certificate and private key |

All parameters starting with `INSTALL_` refer to directories inside
the container. Their default values should normally be left unchanged.

The `VOLUME_SECRETS` parameter specifies where application secrets
are stored on the host. Change this value if you intend to use
removable media or remote storage mounted at a different location.

During installation, the parent directory of `VOLUME_SECRETS` is
bind-mounted to the parent directory of `INSTALL_SECRETS` inside
the container. This allows mount and unmount events on the host
to propagate into the container.

For example, the following configuration makes secrets stored at
`/mnt/usb/secrets` on the host available at `/var/lib/hidden/secrets`
inside the container.

```dotenv
VOLUME_SECRETS=/mnt/usb/secrets
INSTALL_SECRETS=/var/lib/hidden/secrets
```

> [!IMPORTANT]
> Since the parent directories are bind-mounted, the last directory
> name in `VOLUME_SECRETS` and `INSTALL_SECRETS` must be identical.

**Network interfaces**

Each of the three external interfaces has its own listening address
and TCP port.

| Interface | Address parameter | Port parameter | Default port |
| --- | --- | --- | --- |
| Management API | `UVICORN_HOST` | `UVICORN_PORT` | `8081` |
| S3 API | `VERSITY_HOST` | `VERSITY_PORT` | `9000` |
| WebGUI | `VERSITY_WEBGUI_HOST` | `VERSITY_WEBGUI_PORT` | `8080` |

All three listening addresses are set to `0.0.0.0` by default.
This allows each service to accept connections on all network
interfaces inside the container.

During installation, Docker publishes each port on the host using
the same port number. If any of the default ports are already in
use by another application, change the corresponding value before
installation.

> [!IMPORTANT]
> Port mappings are established when the container is created.
> Changing port numbers in `/etc/hidden/.env` and restarting the
> container does not update these mappings. To change published
> ports, edit the original `.env` file and run `make install` again.

**TLS settings**

All external interfaces use HTTPS and share a single TLS certificate
and private key.

The `TLS_HOSTS` parameter specifies the DNS names and IP addresses
included in a generated self-signed certificate as Subject Alternative
Names (SANs). Clients use these names and addresses to verify that
the certificate belongs to the server they are connecting to.

The default configuration allows the certificate to be used for
local connections.

```dotenv
TLS_HOSTS=localhost,127.0.0.1
```

If clients connect to the server through a domain name or an IP
address on the local network, include these values in the list.

```dotenv
TLS_HOSTS=localhost,127.0.0.1,storage.example.com,192.168.1.100
```

> [!NOTE]
> `TLS_HOSTS` is used only when generating a new self-signed
> certificate. Changing this parameter does not modify an existing
> certificate and has no effect on certificates supplied during
> installation.

See [Managing TLS certificates](#managing-tls-certificates) for
instructions on generating, importing, and replacing certificates.

**WebGUI settings**

The WebGUI runs in the user's browser and communicates directly
with the S3 API. The following parameters determine where the
browser sends requests and which origin the S3 gateway accepts
requests from.

```dotenv
VERSITY_WEBGUI_GATEWAY=https://localhost:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://localhost:8080
```

- `VERSITY_WEBGUI_GATEWAY` specifies the address of the S3 API
  as seen from the user's browser.
- `VERSITY_WEBGUI_CORS_ALLOW_ORIGIN` specifies the origin from
  which the WebGUI is accessed, including the protocol, hostname,
  and port.

Although both services run inside the same container, the browser
treats them as separate origins because they use different ports.
Cross-Origin Resource Sharing (CORS) allows the WebGUI to communicate
with the S3 API across these origins.

When deploying on a remote server, replace `localhost` with the
domain name or IP address used to access the server.

```dotenv
VERSITY_WEBGUI_GATEWAY=https://storage.example.com:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://storage.example.com:8080
```

If you change `VERSITY_PORT` or `VERSITY_WEBGUI_PORT`, update the
corresponding URLs as well.

> [!IMPORTANT]
> In a browser, `localhost` refers to the computer running the
> browser. When accessing a remote server with the default WebGUI
> settings, the browser will attempt to connect to the S3 API on
> the user's own computer.

**Watchdog settings**

The watchdog periodically checks the state of the encrypted storage,
the availability of the encrypted passphrase, and the application
process. Two parameters control how frequently these checks are
performed and how the application determines whether the watchdog
is still running.

| Parameter | Default value | Description |
| --- | --- | --- |
| `WATCHDOG_INTERVAL_SECONDS` | `60` | Interval between consecutive watchdog checks |
| `WATCHDOG_LIVENESS_SECONDS` | `120` | Maximum age of the watchdog heartbeat |

With the default configuration, the watchdog performs a check
approximately once a minute. If the external storage containing
application secrets is disconnected immediately after a check,
the watchdog may take up to another minute to detect its absence
under normal operating conditions.

Each time the watchdog runs, it updates the modification time of
a dedicated heartbeat file. The management API uses this timestamp
to determine whether the watchdog is active.

The liveness threshold affects the status reported by the health
endpoint. It does not control how frequently the watchdog runs
or when automatic unmounting occurs.

> [!IMPORTANT]
> `WATCHDOG_LIVENESS_SECONDS` must be greater than
> `WATCHDOG_INTERVAL_SECONDS` to avoid reporting an active watchdog
> as inactive between consecutive checks.

**Advanced settings**

The remaining parameters control the management API, application
logging, S3 gateway startup and shutdown, and extensions.

| Parameter | Default value | Description |
| --- | --- | --- |
| `API_PREFIX` | `/api/v1` | URL prefix for management API operations |
| `LOG_LEVEL` | `INFO` | Minimum logging severity |
| `LOG_FORMAT` | See `.env` | Format of application log messages |
| `CORS_ALLOW_ORIGINS` | See `.env` | Allowed browser origins for the management API |
| `CORS_MAX_AGE_SECONDS` | `86400` | Browser cache lifetime for CORS preflight responses |
| `VERSITY_START_TIMEOUT_SECONDS` | `5` | Maximum time to wait for the S3 gateway process to appear |
| `VERSITY_STOP_TIMEOUT_SECONDS` | `10` | Maximum time to wait for the S3 gateway to stop gracefully |
| `VERSITY_POLL_INTERVAL_SECONDS` | `0.1` | Interval between process state checks during gateway startup and shutdown |
| `ENABLED_EXTENSIONS` | Empty | Comma-separated list of enabled extension packages |
| `HOOK_TIMEOUT_SECONDS` | `5` | Execution timeout for an individual extension hook |

All timeout and interval values are specified in seconds.

The `API_PREFIX` parameter defines the common path for management
API operations. For example, with the default configuration, the
health endpoint is available at `/api/v1/gocryptfs/health`.

The `LOG_LEVEL` parameter accepts `DEBUG`, `INFO`, `WARNING`, `ERROR`,
and `CRITICAL`. Set it to `DEBUG` to obtain more detailed diagnostic
information when troubleshooting.

The `CORS_ALLOW_ORIGINS` parameter controls which browser origins
are allowed to make cross-origin requests to the management API.
This setting is independent of the WebGUI CORS configuration.

```dotenv
CORS_ALLOW_ORIGINS=https://localhost:3000,https://127.0.0.1:3000
```

Multiple origins are separated by commas. Leave the value empty
to disable cross-origin access. The `CORS_MAX_AGE_SECONDS` parameter
determines how long a browser can reuse a successful preflight
response. The default value of `86400` corresponds to 24 hours.

The `VERSITY_START_TIMEOUT_SECONDS`, `VERSITY_STOP_TIMEOUT_SECONDS`,
and `VERSITY_POLL_INTERVAL_SECONDS` parameters control how the
application monitors the S3 gateway during startup and shutdown.
If the gateway does not stop within the configured shutdown timeout,
the application attempts to terminate it forcibly.

Extension support is disabled by default. To enable an extension,
add its package name to `ENABLED_EXTENSIONS`.

```dotenv
ENABLED_EXTENSIONS=example_extension
```

The `HOOK_TIMEOUT_SECONDS` parameter determines how long an individual
event handler is allowed to run before the application attempts to
cancel it.

See [Creating an extension](#creating-an-extension) for more information
about extensions and event handlers.




















# User Guide

- [How to enable TLS for S3 and WebGUI](#how-to-enable-tls-for-s3-and-webgui)
- [How to mount cipherdir directly with gocryptfs](#how-to-mount-cipherdir-directly-with-gocryptfs)
- [How to add an extension](#how-to-add-an-extension)

## How to enable TLS for S3 and WebGUI

To enable TLS for both the S3 API and WebGUI, place a PEM certificate
and private key in the project before running `make install`:

```sh
cp /path/to/fullchain.pem ./cert.pem
cp /path/to/private-key.pem ./key.pem
```

Configure their paths and the WebGUI URLs in `.env` (leave `localhost`
when opening the WebGUI at `https://localhost:8080`; otherwise use the
certificate hostname in both URLs and open the WebGUI at that hostname):

```dotenv
VGW_CERT=/opt/hidden/cert.pem
VGW_KEY=/opt/hidden/key.pem
VERSITY_WEBGUI_GATEWAY=https://localhost:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://localhost:8080
```

Then build and run the container:

```sh
make install
```

Because the private key is copied into the Docker image, keep the image
and build context private. For shared images, terminate TLS externally
or mount the certificate and key at runtime instead.

## How to mount cipherdir directly with gocryptfs

Hidden S3 stores S3 objects as regular POSIX files and directories in an
encrypted `gocryptfs` filesystem, which can be mounted independently of
the application.

Retrieve the `gocryptfs` passphrase using `POST /api/v1/gocryptfs/reveal`
in the [http://localhost:8081/docs](http://localhost:8081/docs).

Stop the container:

```sh
docker stop hidden-s3
```

Locate the encrypted volume:

```sh
docker volume inspect hidden-cipherdir
```

Create a mountpoint and mount the filesystem using the volume's
`Mountpoint` path:

```sh
sudo mkdir -p /mnt/recovered
sudo gocryptfs /var/lib/docker/volumes/hidden-cipherdir/_data /mnt/recovered
```

Enter the retrieved passphrase when prompted. The decrypted files are
now accessible at `/mnt/recovered`.

Unmount when finished:

```sh
sudo fusermount3 -u /mnt/recovered
```

## How to add an extension

Extensions react to successful management API operations through hooks.
They run inside the application process as trusted code, so install
only extensions you would accept as changes to the application itself.

Create a package in the `extensions` directory, using
`extensions/example_extension` as a template:

```python
# extensions/notify/__init__.py

import logging

from app.constants import GOCRYPTFS_MOUNT_COMPLETED
from app.hooks import HookEvent, HookManager

log = logging.getLogger(__name__)


async def mount_gocryptfs(event: HookEvent) -> None:
    log.info("msg=storage_mounted unix_timestamp=%s", event.unix_timestamp)


def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, mount_gocryptfs)
```

Hooks are available for `GOCRYPTFS_INIT_COMPLETED`,
`GOCRYPTFS_MOUNT_COMPLETED`, `GOCRYPTFS_UNMOUNT_COMPLETED`,
`GOCRYPTFS_REVEAL_COMPLETED`, `GOCRYPTFS_ROTATE_COMPLETED`, and
`GOCRYPTFS_RESET_COMPLETED`. Each hook receives the event name, the
request identifier, and the Unix time; secrets are never passed to it.

Enable the extension in `.env`:

```dotenv
ENABLED_EXTENSIONS=notify
```

Then rebuild and run the container:

```sh
make install
```

Hooks run sequentially after the operation completes, each limited by
`HOOK_TIMEOUT_SECONDS`. A failing or slow hook is logged and does not
affect the API response. A missing or failing extension stops the
application from starting, so check the container logs after enabling.
