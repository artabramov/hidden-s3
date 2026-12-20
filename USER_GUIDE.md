# User Guide

### Getting started

- [Introduction](#introduction)
- [Project links](#project-links)

### Prerequisites

- [System requirements](#system-requirements)
- [GNU Make](#gnu-make)
- [Docker](#docker)
- [FUSE](#fuse)
- [Shared mount propagation](#shared-mount-propagation)

### Configuration

- [Configuration file](#configuration-file)
- [Filesystem paths](#filesystem-paths)
- [Network interfaces](#network-interfaces)
- [TLS settings](#tls-settings)
- [Management API settings](#management-api-settings)
- [S3 gateway settings](#s3-gateway-settings)
- [WebGUI settings](#webgui-settings)
- [Watchdog settings](#watchdog-settings)
- [Logging settings](#logging-settings)
- [Extension settings](#extension-settings)

### Installation

- [Quick installation](#quick-installation)
- [Custom installation](#custom-installation)
- Verifying the installation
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

## Introduction

This guide covers all aspects of working with **Hidden S3**, from
system requirements and installation to advanced configuration,
disaster recovery, and custom extensions.

**Hidden S3** is a self-hosted, S3-compatible object storage application
designed to protect sensitive data even under circumstances beyond your
control.

A server can be stolen, a hard drive can be lost, or a backup can fall
into the wrong hands. Losing physical control of the infrastructure
should not mean losing control over who can access your data.

Access to encrypted data requires an explicit decision to unlock the
storage. If the conditions required to maintain access are no longer
met, the application attempts to revoke access automatically, even at
the cost of interrupting ongoing operations. This approach makes the
storage owner solely responsible for safeguarding the decryption
secrets.

> [!IMPORTANT]
> There is no password recovery service, no central authority capable
> of restoring access, and no built-in mechanism for bypassing
> encryption. Losing all decryption secrets results in permanent
> loss of access to the encrypted data.

## Project links

- [Official website](https://artabramov.github.io/hidden-s3/) — project
  overview, key features, and architecture.
- [GitHub repository](https://github.com/artabramov/hidden-s3) — source
  code, installation scripts, and documentation.
- [Docker Hub](https://hub.docker.com/r/artabramov/hidden-s3) — Docker
  image and available tags.
- [GitHub Issues](https://github.com/artabramov/hidden-s3/issues) — bug
  reports, feature requests, and technical questions.

## System requirements

The application is distributed as a Docker container to simplify
deployment across different Linux environments. All components and
their dependencies are bundled into a single image, eliminating the
need to install and configure them individually on the host.

The host system must meet the following requirements:

- **Processor architecture:** An `x86_64` (`amd64`) processor.
- **Operating system:** Linux with support for `FUSE` (Filesystem in
  Userspace) and shared mount propagation.
- **Software:** `Docker` Engine for building and running the container,
  `GNU Make` for executing installation and maintenance commands, and
  `sudo` for performing privileged filesystem operations.

> [!NOTE]
> The current architecture restriction is due to the use of a
> precompiled `VersityGW` package when building the Docker image.
> Supporting additional architectures would require corresponding
> builds of `VersityGW`.

## GNU Make

GNU Make is a utility that automates the execution of commands defined
in a file called `Makefile`.

The application uses GNU Make to simplify installation and maintenance.
Operations such as building the Docker image, creating the container,
configuring mount propagation, and managing TLS certificates are
automated through predefined commands.

GNU Make is often already installed on systems with development
tools, including those with the `build-essential` package on Debian
and Ubuntu.

To check whether GNU Make is installed, run:

```sh
make --version
```

If GNU Make is installed, the command displays its version and
build information.

If it is not installed, follow the installation instructions in the
[GNU Make documentation](https://www.gnu.org/software/make/manual/).

## Docker

Docker is a platform for building and running applications in isolated
environments.

The application uses Docker to package all its components and their
dependencies into a single image. This simplifies deployment and
ensures a consistent runtime environment across different Linux
distributions.

Docker Engine must be installed and running on the host. The user
performing the installation must have permission to execute Docker
commands.

To check whether Docker Engine is running and accessible, run:

```sh
docker info
```

If Docker Engine is running and the current user has the required
permissions, the command displays information about the Docker client,
server, and host environment.

If it is not installed, follow the installation instructions in the
[Docker documentation](https://docs.docker.com/engine/install/).

## FUSE

FUSE allows applications to implement filesystems outside the operating
system kernel. It is used by `gocryptfs`, the encryption component
responsible for transparently encrypting and decrypting file contents
and filenames.

Although `gocryptfs` runs inside the container, it relies on the host's
kernel to perform filesystem operations through FUSE. The container
is granted access to the host's `/dev/fuse` device during installation.

Most modern Linux distributions include FUSE support by default.
Neither `gocryptfs` nor the FUSE userspace utilities need to be
installed on the host.

To verify that the FUSE device is available, run the following
command on the host:

```sh
ls -l /dev/fuse
```

If the device exists, no additional FUSE configuration is normally
required.

For more information, see the
[FUSE documentation](https://docs.kernel.org/filesystems/fuse/fuse.html).

## Shared mount propagation

Shared mount propagation is a Linux mechanism that allows filesystem
mount and unmount events to be reflected across different mount
namespaces.

The application uses this mechanism to detect when external storage
containing application secrets is unmounted on the host. Without it,
the contents of the unmounted filesystem could remain accessible
inside the container.

During installation, the parent directory of the secrets volume
(`/mnt/hidden` by default) is configured as a shared mount on the
host and bind-mounted into the container using `rslave` propagation.

This allows mount and unmount events to propagate from the host to
the container, including events involving nested mountpoints. Events
originating inside the container do not propagate back to the host.

For example, when a USB drive mounted at `/mnt/hidden/secrets` is
unmounted on the host, its contents also become unavailable inside
the container. The watchdog detects the absence of the encrypted
passphrase and initiates an emergency unmount of the encrypted
filesystem.

The installation process configures shared mount propagation
automatically. No manual configuration is normally required.

To verify the configuration after installation, run:

```sh
findmnt -o TARGET,PROPAGATION --mountpoint /mnt/hidden
```

If shared mount propagation is configured correctly, the command
displays the following output:

```text
TARGET      PROPAGATION
/mnt/hidden shared
```

For more information, see the
[Docker documentation](https://docs.docker.com/engine/storage/bind-mounts/#configure-bind-propagation).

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

> [!TIP]
> If you want to try the application using the default configuration,
> you can skip this section and proceed directly to
> [Quick installation](#quick-installation).

## Filesystem paths

The `.env` file defines the locations of application files, encrypted
data, and secrets. With the exception of `VOLUME_SECRETS`, all paths
refer to directories inside the Docker container and should normally
be left unchanged.

| Parameter             | Default value             | Description                                 |
|-----------------------|---------------------------|---------------------------------------------|
| `INSTALL_SOURCE_CODE` | `/opt/hidden`             | Application source code and runtime scripts |
| `INSTALL_CIPHERDIR`   | `/var/lib/cipherdir`      | Encrypted filesystem                        |
| `INSTALL_MOUNTPOINT`  | `/var/lib/mountpoint`     | Mountpoint for the decrypted filesystem     |
| `INSTALL_SECRETS`     | `/var/lib/hidden/secrets` | Application secrets inside the container    |
| `VOLUME_SECRETS`      | `/mnt/hidden/secrets`     | Application secrets on the host             |
| `INSTALL_TLS`         | `/var/lib/tls`            | TLS certificate and private key             |

The `INSTALL_CIPHERDIR` and `INSTALL_TLS` directories are mapped to
the `hidden-cipherdir` and `hidden-tls` Docker volumes, respectively.
Docker manages their physical locations on the host.

The `INSTALL_MOUNTPOINT` directory provides access to the decrypted
filesystem while the storage is mounted. It exists exclusively inside
the container and is not mapped to a host directory or Docker volume.

The `VOLUME_SECRETS` parameter specifies where application secrets
are stored on the host. This can be a local directory, removable
media, or a remote filesystem mounted on the host.

During installation, the parent directory of `VOLUME_SECRETS` is
bind-mounted to the parent directory of `INSTALL_SECRETS` inside
the container. This allows filesystem mount and unmount events on
the host to propagate into the container.

For example, to store application secrets on a USB drive mounted
at `/mnt/usb/secrets`, use the following configuration:

```dotenv
VOLUME_SECRETS=/mnt/usb/secrets
INSTALL_SECRETS=/var/lib/hidden/secrets
```

The application will continue to access its secrets through
`/var/lib/hidden/secrets` inside the container.

> [!IMPORTANT]
> The last directory name in `VOLUME_SECRETS` and `INSTALL_SECRETS`
> must be identical because Docker bind-mounts their parent directories.

## Network interfaces

The application provides three external interfaces, each with its own
listening address and TCP port.

| Parameter             | Default value | Description                      |
|-----------------------|---------------|----------------------------------|
| `UVICORN_HOST`        | `0.0.0.0`     | Management API listening address |
| `UVICORN_PORT`        | `8081`        | Management API listening port    |
| `VERSITY_HOST`        | `0.0.0.0`     | S3 API listening address         |
| `VERSITY_PORT`        | `9000`        | S3 API listening port            |
| `VERSITY_WEBGUI_HOST` | `0.0.0.0`     | WebGUI listening address         |
| `VERSITY_WEBGUI_PORT` | `8080`        | WebGUI listening port            |

The management API becomes available when the application starts.
The S3 API and WebGUI become available only after the encrypted
filesystem is mounted.

All three listening addresses are set to `0.0.0.0` by default,
allowing connections through all network interfaces inside the
container. Under normal circumstances, these addresses should be
left unchanged.

During installation, Docker publishes each container port on the
host using the same port number.

If any of the default ports are already in use by another application,
change the corresponding values before installation. For example,
to move the S3 API from port `9000` to port `9001`, use the following
configuration:

```dotenv
VERSITY_PORT=9001
```

When changing the S3 API or WebGUI port, update the corresponding
URLs in the [WebGUI settings](#webgui-settings) as well.

Port mappings are established when the container is created. To
change published ports after installation, edit the `.env` file
in the project root and run `make install` again.

> [!WARNING]
> By default, Docker publishes all three ports on all host network
> interfaces. Restrict access to the management API before installation.
> Until the storage is initialized, anyone with access to this API
> can set the master password and obtain the S3 root credentials.

## TLS settings

HTTPS is mandatory for all external interfaces. The management API,
S3 API, and WebGUI share a single TLS certificate and private key.

You can provide your own certificate during installation or have
the application generate a self-signed certificate.

| Parameter   | Default value         | Description                                                                |
|-------------|-----------------------|----------------------------------------------------------------------------|
| `TLS_HOSTS` | `localhost,127.0.0.1` | DNS names and IP addresses included in a generated self-signed certificate |

The `TLS_HOSTS` parameter specifies a comma-separated list of DNS
names and IP addresses included in the certificate as Subject
Alternative Names (SANs).

When establishing an HTTPS connection, a client checks whether the
hostname or IP address used to reach the server matches one of the
names or addresses listed in the certificate.

The default configuration is suitable for local access. If the server
is also accessible through a domain name or a local network address,
include them in the list.

```dotenv
TLS_HOSTS=localhost,127.0.0.1,storage.example.com,192.168.1.100
```

Specify only hostnames and IP addresses, without protocol names,
port numbers, or URL paths.

Generated self-signed certificates are valid for 730 days and require
explicit trust configuration on client systems.

> [!IMPORTANT]
> The `TLS_HOSTS` parameter is used only when generating a new
> self-signed certificate. Changing its value does not modify an
> existing certificate and has no effect on certificates supplied
> during installation.

See [Managing TLS certificates](#managing-tls-certificates) for
instructions on generating, importing, and replacing certificates.

## Management API settings

The management API provides access to storage initialization,
mounting, unmounting, credential management, and health monitoring.

The following parameters control the API route prefix and
Cross-Origin Resource Sharing (CORS).

| Parameter                | Default value                                   | Description                                                     |
|--------------------------|-------------------------------------------------|-----------------------------------------------------------------|
| `API_PREFIX`             | `/api/v1`                                       | Common URL prefix for management API operations                 |
| `CORS_ALLOW_ORIGINS`     | `https://localhost:3000,https://127.0.0.1:3000` | Browser origins allowed to access the management API            |
| `CORS_MAX_AGE_SECONDS`   | `86400`                                         | Browser cache lifetime for CORS preflight responses, in seconds |

The `API_PREFIX` parameter defines the common path for all management
API operations. For example, with the default configuration, the
health endpoint is available at the following address:

```text
https://localhost:8081/api/v1/gocryptfs/health
```

Changing the prefix to `/api/v2` would change the address of the
same endpoint to `https://localhost:8081/api/v2/gocryptfs/health`.

The `CORS_ALLOW_ORIGINS` parameter determines which web applications
can access the management API from a different origin. An origin
consists of a protocol, a hostname, and a port number.

For example, if you develop a separate web application to manage
the storage and host it at `https://admin.example.com`, use the
following configuration:

```dotenv
CORS_ALLOW_ORIGINS=https://admin.example.com
```

Multiple origins can be specified as a comma-separated list.
All origins must use HTTPS. Leave the value empty if no external
web applications require access to the management API.

Before sending certain cross-origin requests, a browser sends a
preliminary request to determine whether the operation is permitted.
This is called a preflight request.

The `CORS_MAX_AGE_SECONDS` parameter determines how long the browser
may cache a successful preflight response. The default value of
`86400` corresponds to 24 hours. Set it to `0` to disable preflight
caching.

> [!NOTE]
> CORS restrictions are enforced by web browsers. They do not prevent
> direct access to the management API from command-line tools, scripts,
> or other applications. The WebGUI has its own independent
> [CORS configuration](#webgui-settings).

## S3 gateway settings

The application uses `VersityGW` as an S3-compatible gateway. It
starts automatically when the encrypted filesystem is mounted and
stops when the filesystem is unmounted.

The following parameters control how the application monitors the
gateway process during startup and shutdown.

| Parameter                       | Default value | Description                                               |
|---------------------------------|---------------|-----------------------------------------------------------|
| `VERSITY_START_TIMEOUT_SECONDS` | `5`           | Maximum time to wait for the gateway process to appear    |
| `VERSITY_STOP_TIMEOUT_SECONDS`  | `10`          | Maximum time to wait for the gateway process to terminate |
| `VERSITY_POLL_INTERVAL_SECONDS` | `0.1`         | Interval between consecutive process state checks         |

All three values are specified in seconds.

During startup, the application launches `VersityGW` and periodically
checks whether its process appears in the Linux process table. If
the process cannot be detected within the configured startup timeout,
the mount operation fails and the application attempts to unmount
the encrypted filesystem.

During shutdown, the application sends a termination signal (`SIGTERM`)
to the gateway process, allowing it to shut down gracefully. If the
process is still running after the configured timeout, the application
sends a forced termination signal (`SIGKILL`) and waits again for the
same period.

The `VERSITY_POLL_INTERVAL_SECONDS` parameter determines how frequently
the application checks the gateway process during both operations.
The default value of `0.1` corresponds to 100 milliseconds.

Under normal circumstances, these parameters should be left unchanged.

## WebGUI settings

The WebGUI provides a graphical interface for managing buckets,
objects, users, and access policies through a web browser.

The browser communicates directly with the S3 API. Both interfaces
must therefore be accessible from the computer running the browser.

| Parameter                          | Default value            | Description                                |
|------------------------------------|--------------------------|--------------------------------------------|
| `VERSITY_WEBGUI_GATEWAY`           | `https://localhost:9000` | S3 API endpoint used by the WebGUI         |
| `VERSITY_WEBGUI_CORS_ALLOW_ORIGIN` | `https://localhost:8080` | Allowed origin of requests from the WebGUI |

Although the WebGUI and the S3 API run inside the same container,
the browser treats them as separate origins because they use
different ports. Cross-Origin Resource Sharing (CORS) allows the
WebGUI to communicate with the S3 API across these origins.

The `VERSITY_WEBGUI_GATEWAY` parameter tells the browser where to
send S3 requests. The `VERSITY_WEBGUI_CORS_ALLOW_ORIGIN` parameter
tells the S3 gateway which WebGUI origin to allow.

The default configuration assumes that the browser and the server
are running on the same computer.

When deploying on a remote server, replace `localhost` with the
domain name or IP address used to access the server.

```dotenv
VERSITY_WEBGUI_GATEWAY=https://storage.example.com:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://storage.example.com:8080
```

Both URLs must use HTTPS. The hostname or IP address must be covered
by the TLS certificate, and the port numbers must correspond to the
configured [network interfaces](#network-interfaces).

## Watchdog settings

The watchdog is a background process responsible for automatically
locking the storage when certain conditions are no longer met.

The watchdog runs as a separate background process inside the
container. It starts automatically during container initialization
and operates independently of the management API, without relying
on external scheduling services such as `cron`.

This design allows the watchdog to continue monitoring the storage
even if the management API becomes unresponsive, while eliminating
the need to configure and maintain a separate scheduling service
on the host.

While the encrypted filesystem is mounted, the watchdog periodically
checks whether the management API process is running and whether
the file containing the encrypted `gocryptfs` passphrase exists
and is not empty.

If either check fails, the watchdog attempts to stop the S3 gateway
and unmount the decrypted filesystem. If the filesystem is already
unmounted, the watchdog ensures that the S3 gateway is stopped.

The following parameters control the frequency of these checks and
the monitoring of the watchdog itself.

| Parameter                   | Default value | Description                                    |
|-----------------------------|---------------|------------------------------------------------|
| `WATCHDOG_INTERVAL_SECONDS` | `60`          | Waiting time between consecutive watchdog runs |
| `WATCHDOG_LIVENESS_SECONDS` | `120`         | Maximum age of the watchdog heartbeat          |

Both values are specified in seconds.

With the default configuration, the watchdog runs approximately
once a minute. If the external storage containing application secrets
is disconnected immediately after a check, its absence may remain
undetected until the next check.

Each time the watchdog runs, it updates the modification time of a
dedicated file inside the container. This timestamp serves as a
heartbeat, allowing the management API to determine when the
watchdog last ran.

If the heartbeat is more than 120 seconds old, the health endpoint
reports `is_watchdog_alive` as `false`. This parameter affects only
the reported watchdog status and does not trigger an emergency
unmount or restart the watchdog.

To reduce the time required to detect the removal of external
storage, you can shorten the interval. For example, the following
configuration reduces the waiting time between checks to 10 seconds
and the heartbeat validity period to 30 seconds.

```dotenv
WATCHDOG_INTERVAL_SECONDS=10
WATCHDOG_LIVENESS_SECONDS=30
```

> [!IMPORTANT]
> `WATCHDOG_LIVENESS_SECONDS` must be greater than
> `WATCHDOG_INTERVAL_SECONDS`. Allow additional time for the watchdog
> to complete its checks to avoid false reports of inactivity.

See [Automatic unmounting](#automatic-unmounting) for more information
about the emergency unmount procedure.

## Logging settings

The application records information about management API requests,
storage operations, watchdog activity, and errors. Log messages are
written to the standard output of the container and collected by
Docker.

The following parameters control the level of detail and the format
of application log messages.

| Parameter    | Default value | Description                      |
|--------------|---------------|----------------------------------|
| `LOG_LEVEL`  | `INFO`        | Minimum severity of log messages |
| `LOG_FORMAT` | See below     | Format of individual log entries |

The `LOG_LEVEL` parameter determines which messages are written to
the application log. Five logging levels are available, listed in
order of increasing severity.

| Level      | Description                                   |
|------------|-----------------------------------------------|
| `DEBUG`    | Detailed diagnostic information               |
| `INFO`     | Normal application activity                   |
| `WARNING`  | Unexpected conditions and potential problems  |
| `ERROR`    | Errors encountered during operations          |
| `CRITICAL` | Severe errors affecting application operation |

Each level includes messages of higher severity. For example, setting
`LOG_LEVEL=WARNING` includes warnings, errors, and critical messages
while excluding informational and debug messages.

The `LOG_FORMAT` parameter uses Python logging format strings.
The default configuration includes a timestamp, severity level,
logger name, source code line number, request identifier, and message.

```dotenv
LOG_FORMAT="%(asctime)s %(levelname)s %(name)s:%(lineno)d request_uuid=%(request_uuid)s %(message)s"
```

Each management API request is assigned an identifier that appears
in all application log entries associated with that request. This
allows individual operations to be traced from the moment a request
is received until a response is returned.

The identifier is also returned to the client in the `X-Request-ID`
response header. Log entries generated outside the context of an
API request, such as watchdog messages, use `-` as the identifier.

> [!IMPORTANT]
> The application logs the full URL of each management API request,
> including its query string. Never include passwords or other
> sensitive information in URL parameters.

See [Viewing logs](#viewing-logs) for instructions on accessing
and filtering container logs.

## Extension settings

Extensions allow you to add custom functionality to the application
without modifying its source code. For example, an extension can
send a notification when the encrypted storage is mounted or
unmounted.

Extensions are implemented as Python packages located in the
`extensions` directory of the project.

| Parameter              | Default value | Description                                                   |
|------------------------|---------------|---------------------------------------------------------------|
| `ENABLED_EXTENSIONS`   | Empty         | Comma-separated list of enabled extension packages            |
| `HOOK_TIMEOUT_SECONDS` | `5`           | Execution timeout for an individual event handler, in seconds |

No extensions are enabled by default. To enable an extension,
specify its package name in the `ENABLED_EXTENSIONS` parameter.

For example, the following configuration enables the example
extension included in the project:

```dotenv
ENABLED_EXTENSIONS=example_extension
```

Multiple extensions can be enabled by separating their package
names with commas.

```dotenv
ENABLED_EXTENSIONS=example_extension,notifications,monitoring
```

Extensions are loaded during application startup. Each extension
can register one or more event handlers, also known as hooks,
which are executed after successful management API operations.

The `HOOK_TIMEOUT_SECONDS` parameter determines how long an individual
event handler is allowed to run. If the timeout is exceeded, the
application attempts to cancel the handler and logs a warning.

Event handlers are executed sequentially. A failed or timed-out
handler does not reverse an already completed storage operation.

> [!WARNING]
> Extensions run inside the application process with the same
> privileges as the application itself. Only enable extensions
> from trusted sources. A missing extension or an error during
> its initialization will prevent the application from starting.

See [Creating an extension](#creating-an-extension) for instructions
on developing custom extensions and registering event handlers.

## Quick installation

The quickest way to get started is to use the default configuration,
a local directory for application secrets, and a self-signed TLS
certificate.

Run the following command from the project root:

```sh
make install FORCE=1
```

The `FORCE=1` option relaxes two installation requirements:

- **External secrets storage.** The installation process skips the
  mountpoint check for `/mnt/hidden/secrets` and creates the directory
  on the host filesystem if it does not already exist.
- **TLS certificate.** If no certificate is supplied and no existing
  certificate is found, a self-signed certificate and private key
  are generated automatically.

All other installation steps remain unchanged. The installation
process builds the Docker image, prepares the persistent volumes,
configures mount propagation, and starts the container.

> [!NOTE]
> `FORCE=1` does not overwrite existing application secrets or replace
> an existing TLS certificate. A damaged or incomplete certificate
> pair will still cause the installation to fail.

With the default configuration, the generated certificate is valid
for `localhost` and `127.0.0.1` for 730 days. Since it is self-signed,
the browser will display a certificate warning until the certificate
is explicitly trusted.

Once the container is running, open the management API in your browser:

[https://localhost:8081/docs](https://localhost:8081/docs)

Initialize the encrypted storage using `POST /api/v1/gocryptfs/init`
and save the returned S3 root credentials. Then mount the storage
using `POST /api/v1/gocryptfs/mount` with the same master password.

Once the storage is mounted, the remaining interfaces become available.

| Interface | Address |
| --- | --- |
| S3 API | [https://localhost:9000](https://localhost:9000) |
| WebGUI | [https://localhost:8080](https://localhost:8080) |

Use the S3 root credentials obtained during initialization to sign
in to the WebGUI or connect your preferred S3-compatible client.

> [!IMPORTANT]
> When application secrets are stored on the local filesystem,
> they remain available even if no external storage is connected.
> The watchdog continues to operate, but automatic locking through
> physical removal of the secrets volume is no longer available.

For detailed instructions, see [Installation](#installation) and
[Storage initialization](#storage-initialization).

## Custom installation

A custom installation allows you to use external storage for
application secrets, provide your own TLS certificate and private
key, and configure the application for remote access.

Before proceeding, review the [configuration file](#configuration-file)
and adjust the settings to match your environment.

The following example assumes that the application will be deployed
on a dedicated Linux server with a USB drive for application secrets
and a TLS certificate issued for `storage.example.com`.

Application secrets can be stored on removable media, such as a USB
drive or an SD card, or on a remote filesystem mounted on the host.

Keeping secrets on a separate physical device allows you to remove
them independently of the encrypted data. The storage cannot be
unlocked through the management API until the device is reconnected
and the master password is provided.

By default, the installation process expects external storage to be
mounted at `/mnt/hidden/secrets`.

Create the mountpoint on the host:

```sh
sudo mkdir -p /mnt/hidden/secrets
```

To identify the device containing the filesystem you want to mount,
run:

```sh
lsblk -f
```

Assuming that the USB drive contains a formatted partition identified
as `/dev/sdb1`, mount it using the following command:

```sh
sudo mount /dev/sdb1 /mnt/hidden/secrets
```

Replace `/dev/sdb1` with the actual partition identified on your
system.

To verify that the filesystem is mounted, run:

```sh
mountpoint /mnt/hidden/secrets
```

The expected output is:

```text
/mnt/hidden/secrets is a mountpoint
```

If you prefer to use a different mountpoint, update the
`VOLUME_SECRETS` parameter as described in
[Filesystem paths](#filesystem-paths).

The installation process verifies that the specified directory
is a mountpoint. If the check fails, installation stops before
the Docker image is built.

Next, prepare a TLS certificate and its corresponding private key
on the host. Both files must be in PEM format.

The following requirements apply:

- The certificate must be within its validity period.
- The private key must match the server certificate.
- The private key must not be password-protected.
- If a certificate chain is supplied, the server certificate must
  appear first, followed by the intermediate certificates.

The certificate should cover all DNS names and IP addresses that
clients will use to access the server.

For example, a certificate issued by Let's Encrypt typically uses
the following file paths:

```text
/etc/letsencrypt/live/storage.example.com/fullchain.pem
/etc/letsencrypt/live/storage.example.com/privkey.pem
```

Symbolic links are supported and resolved automatically during
installation.

The certificate and private key are imported into the `hidden-tls`
Docker volume. The application subsequently uses its own copy of
these files.

Renewing the original certificate on the host does not update the
certificate inside the Docker volume. See
[Managing TLS certificates](#managing-tls-certificates) for
instructions on replacing an existing certificate.

If you intend to access the WebGUI from another computer, update
the following parameters in the `.env` file before installation:

```dotenv
VERSITY_WEBGUI_GATEWAY=https://storage.example.com:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://storage.example.com:8080
```

Replace `storage.example.com` with the actual hostname of your
server.

The `TLS_HOSTS` parameter can be left unchanged when supplying
your own certificate.

See [Network interfaces](#network-interfaces) and
[WebGUI settings](#webgui-settings) for additional configuration
options.

Once the external storage, TLS credentials, and configuration file
are ready, run the following command from the project root:

```sh
make install \
    TLS_CERT=/etc/letsencrypt/live/storage.example.com/fullchain.pem \
    TLS_KEY=/etc/letsencrypt/live/storage.example.com/privkey.pem
```

The installation command accepts the following parameters:

| Parameter | Description |
| --- | --- |
| `TLS_CERT` | Path to the server certificate or certificate chain on the host |
| `TLS_KEY` | Path to the corresponding private key on the host |
| `FORCE` | Allows installation without a dedicated secrets mountpoint and permits automatic generation of a missing TLS certificate |

The `TLS_CERT` and `TLS_KEY` parameters must always be supplied
together.

During installation, the following operations are performed:

1. The installation parameters and external secrets mountpoint
   are checked.
2. Shared mount propagation is configured on the host.
3. The Docker image is built from the project source code.
4. The supplied TLS certificate and private key are validated.
5. The existing application container, if present, is removed.
6. The TLS credentials are imported into the `hidden-tls` volume.
7. A new container is created and started with the configured
   volume mappings and network ports.

If the supplied TLS credentials fail validation, the installation
process stops without removing the existing container or replacing
its TLS credentials.

> [!IMPORTANT]
> Running `make install` on an existing installation recreates the
> application container. Persistent data, application secrets, and
> existing Docker volumes are preserved. Complete any active data
> transfers and unmount the encrypted storage before proceeding.

If a certificate and private key have already been imported or
generated during a previous installation, you can omit both TLS
parameters.

```sh
make install
```

The installation process checks the existing credentials in the
`hidden-tls` volume and reuses them if they pass validation.

If no TLS credentials are available, installation fails unless
`FORCE=1` is specified. A damaged or incomplete certificate pair
must be replaced explicitly.

Once installation is complete, proceed to
[Verifying the installation](#verifying-the-installation).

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
