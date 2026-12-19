# User Guide

### Getting started

- [System requirements](#system-requirements)
- Configuration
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

- **Operating system:** Linux with support for FUSE (Filesystem in
  Userspace) and shared mount propagation.
- **Processor architecture:** An `x86_64` (`amd64`) processor, required
  by the precompiled `VersityGW` package.
- **Software:** Docker Engine for building and running the container,
  GNU Make for executing installation and maintenance commands, and
  `sudo` for performing privileged filesystem operations.

FUSE (Filesystem in Userspace) allows applications to implement
filesystems outside the operating system kernel. It is used by
`gocryptfs` to encrypt and decrypt data transparently.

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
> The current installation process uses a precompiled `VersityGW`
> package for the `amd64` architecture. Other processor architectures
> are currently unsupported.



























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
