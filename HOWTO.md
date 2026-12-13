# How-to guides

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
