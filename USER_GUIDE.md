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

- [Dotenv file](#dotenv-file)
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

- [Downloading the source code](#downloading-the-source-code)
- [Quick installation](#quick-installation)
- [Custom installation](#custom-installation)
- [Installation from Docker Hub](#installation-from-docker-hub)
- [Verifying the installation](#verifying-the-installation)
- [Storage initialization](#storage-initialization)

### Storage management

- [Mounting and unmounting](#mounting-and-unmounting)
- [Automatic unmounting](#resetting-storage)
- [Accessing storage](#accessing-storage)
- [Changing the master password](#changing-the-master-password)
- [Revealing storage credentials](#revealing-storage-credentials)
- [S3 operations](#s3-operations)
- [Resetting storage](#resetting-storage)

### Maintenance

- [Starting and stopping the container](#starting-and-stopping-the-container)
- [Managing TLS certificates](#managing-tls-certificates)
- [Monitoring storage health](#monitoring-storage-health)
- [Viewing logs](#viewing-logs)
- [Upgrading](#upgrading)
- [Uninstallation](#uninstallation)

### Backup and recovery

- [Backing up storage](#backing-up-storage)
- [Restoring storage](#restoring-storage)
- [Emergency recovery without Hidden S3](#emergency-recovery-without-hidden-s3)

### Extensions

- [Creating an extension](#creating-an-extension)
- [Registering event handlers](#registering-event-handlers)
- [Enabling and disabling extensions](#enabling-and-disabling-extensions)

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

## Dotenv file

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

The application provides three external listening ports. The Service
GUI and Service REST API share the management port. The S3 API and
S3 WebGUI use separate ports.

| Parameter             | Default value | Description                                      |
|-----------------------|---------------|--------------------------------------------------|
| `UVICORN_HOST`        | `0.0.0.0`     | Service GUI and Service REST API listening address |
| `UVICORN_PORT`        | `8081`        | Service GUI and Service REST API listening port    |
| `VERSITY_HOST`        | `0.0.0.0`     | S3 API listening address                         |
| `VERSITY_PORT`        | `9000`        | S3 API listening port                            |
| `VERSITY_WEBGUI_HOST` | `0.0.0.0`     | S3 WebGUI listening address                      |
| `VERSITY_WEBGUI_PORT` | `8080`        | S3 WebGUI listening port                         |

The Service GUI and Service REST API become available when the
application starts. The S3 API and S3 WebGUI become available only
after the encrypted filesystem is mounted.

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

When changing the S3 API or S3 WebGUI port, update the corresponding
URLs in the [WebGUI settings](#webgui-settings) as well.

Port mappings are established when the container is created. To
change published ports after installation, edit the `.env` file
in the project root and run `make install` again.

> [!WARNING]
> By default, Docker publishes all three ports on all host network
> interfaces. Restrict access to the Service GUI and Service REST API
> before installation. Until the storage is initialized, anyone with
> access to these interfaces can set the master password and obtain
> the S3 root credentials.

## TLS settings

HTTPS is mandatory for all external interfaces. The Service GUI,
Service REST API, S3 API, and S3 WebGUI share a single TLS
certificate and private key.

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

The management API controls the lifecycle of the encrypted storage:
initialization, mounting, unmounting, credential management, and
health monitoring.

Two interfaces are available on the same port:

| Interface | Address | Description |
| --- | --- | --- |
| Service GUI | `https://localhost:8081/` | Built-in web interface for everyday storage management |
| Service REST API | `https://localhost:8081/docs` | Interactive OpenAPI documentation (Swagger UI) and the underlying REST endpoints |

The Service GUI is built on top of the REST API. It polls the health
endpoint, offers the available storage operations for the current
state, and can open the S3 WebGUI when the storage is mounted.

Use the Service GUI for normal operation. Use the REST API when you
need automation, scripting, or direct access to individual endpoints.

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
> direct access to the Service REST API from command-line tools,
> scripts, or other applications. The S3 WebGUI has its own independent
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

The S3 WebGUI provides a graphical interface for managing buckets,
objects, users, and access policies through a web browser.

The browser communicates directly with the S3 API. Both interfaces
must therefore be accessible from the computer running the browser.

| Parameter                          | Default value            | Description                                |
|------------------------------------|--------------------------|--------------------------------------------|
| `VERSITY_WEBGUI_GATEWAY`           | `https://localhost:9000` | S3 API endpoint used by the S3 WebGUI         |
| `VERSITY_WEBGUI_CORS_ALLOW_ORIGIN` | `https://localhost:8080` | Allowed origin of requests from the S3 WebGUI |

Although the S3 WebGUI and the S3 API run inside the same container,
the browser treats them as separate origins because they use
different ports. Cross-Origin Resource Sharing (CORS) allows the
S3 WebGUI to communicate with the S3 API across these origins.

The `VERSITY_WEBGUI_GATEWAY` parameter tells the browser where to
send S3 requests. The `VERSITY_WEBGUI_CORS_ALLOW_ORIGIN` parameter
tells the S3 gateway which S3 WebGUI origin to allow.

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

## Downloading the source code

The source code, configuration file, and installation scripts are
available in the [GitHub repository](https://github.com/artabramov/hidden-s3).

If Git is installed on the host, clone the repository using the
following command:

```sh
git clone https://github.com/artabramov/hidden-s3.git
```

Navigate to the project directory:

```sh
cd hidden-s3
```

Alternatively, download the source code as a ZIP archive using
the `Code` → `Download ZIP` option on GitHub. Extract the archive
and navigate to the extracted project directory.

When using a ZIP archive, make sure that the container entrypoint
script has execution permissions:

```sh
chmod +x entrypoint.sh
```

The project directory contains the `Makefile`, `Dockerfile`, `.env`
configuration file, application source code, and documentation.

All subsequent installation and maintenance commands in this guide
are executed from the project root unless otherwise specified.

> [!TIP]
> Cloning the repository with Git simplifies future upgrades by
> allowing you to download changes without manually replacing
> the project files.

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

Once the container is running, open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

Initialize the encrypted storage, save the returned S3 root
credentials, and then mount the storage with the same master
password. The REST API at
[https://localhost:8081/docs](https://localhost:8081/docs)
remains available for the same operations.

Once the storage is mounted, the remaining interfaces become available.

| Interface | Address |
| --- | --- |
| S3 API | [https://localhost:9000](https://localhost:9000) |
| S3 WebGUI | [https://localhost:8080](https://localhost:8080) |

Use the S3 root credentials obtained during initialization to sign
in to the S3 WebGUI or connect your preferred S3-compatible client.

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

If you intend to access the S3 WebGUI from another computer, update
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

## Installation from Docker Hub

A prebuilt Docker image is available on
[Docker Hub](https://hub.docker.com/r/artabramov/hidden-s3).

Using a prebuilt image allows you to deploy the application without
downloading the source code or building the image locally.

## Verifying the installation

After installation, verify that the Docker container is running,
the Service GUI is accessible, and the watchdog is active.

To check the container status, run the following command on the host:

```sh
docker ps --filter name=hidden-s3
```

The output should contain a container named `hidden-s3` with a
status of `Up`, followed by the time elapsed since it started.

If the container is missing from the list or repeatedly restarting,
check its logs for startup errors.

```sh
docker logs hidden-s3
```

Next, open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

If you installed the application on a remote server, replace
`localhost` with the corresponding hostname or IP address.

The page should load and show the current storage state. For a new
installation, the storage is not ready yet, and the default action
is initialization.

Alternatively, open the Service REST API documentation:

[https://localhost:8081/docs](https://localhost:8081/docs)

Select the following endpoint:

```text
GET /api/v1/gocryptfs/health
```

Click `Try it out` and then `Execute`. This operation does not
require authentication.

The server should return `200 OK` with a JSON response containing
information about the encrypted filesystem, S3 gateway, watchdog,
and TLS certificate.

For a new installation, before storage initialization, the following
values are expected:

| Field                  | Expected value | Description                                       |
|------------------------|----------------|---------------------------------------------------|
| `is_cipherdir_created` | `false`        | The encrypted filesystem has not been initialized |
| `is_cipherdir_mounted` | `false`        | The encrypted filesystem is not mounted           |
| `is_versity_created`   | `false`        | S3 root credentials have not been generated       |
| `is_versity_running`   | `false`        | The S3 gateway is not running                     |
| `is_watchdog_alive`    | `true`         | The watchdog has recently performed a check       |

> [!NOTE]
> The watchdog performs its first check after the interval specified
> by `WATCHDOG_INTERVAL_SECONDS`. With the default configuration,
> `is_watchdog_alive` may remain `false` during the first 60 seconds
> after installation. Wait for the first check and repeat the request.

The response also contains the following information about the
installed TLS certificate:

| Field                | Description                                                  |
|----------------------|--------------------------------------------------------------|
| `is_tls_self_signed` | Indicates whether the certificate is self-signed             |
| `tls_days_remaining` | Number of whole days remaining until the certificate expires |
| `tls_fingerprint`    | SHA-256 fingerprint of the server certificate                |

If you performed a [quick installation](#quick-installation) on a
new system, `is_tls_self_signed` should be `true` and the remaining
validity period should be approximately 730 days.

If you supplied your own certificate, verify that its fingerprint
and remaining validity period match those of the original certificate.

At this stage, the S3 API and S3 WebGUI are not yet available. Both
interfaces will become available once the encrypted filesystem has
been initialized and mounted.

If all checks are successful, proceed to
[Storage initialization](#storage-initialization).

## Storage initialization

Storage initialization is a one-time operation that prepares the
encrypted filesystem, generates the S3 root credentials, and allows
you to set the master password.

Initialization is required only when creating a new storage instance.
Reinstalling the application, upgrading it, or restarting the container
does not require reinitialization as long as the existing data and
application secrets are preserved.

Before proceeding, make sure that the storage intended for application
secrets is connected and accessible.

Open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

Choose **Initialize storage**, enter a master password, and submit
the form.

The master password must meet the following requirements:

- Be between 16 and 1024 characters long.
- Contain at least one lowercase letter.
- Contain at least one uppercase letter.
- Contain at least one digit.

Alternatively, use the Service REST API at
[https://localhost:8081/docs](https://localhost:8081/docs)
with the following endpoint:

```text
POST /api/v1/gocryptfs/init
```

```json
{
    "master_password": "YourMasterPassword123"
}
```

During initialization, the application performs the following
operations:

1. Generates a random 80-character `gocryptfs` passphrase.
2. Encrypts the passphrase using the master password and stores
   it on the `secrets` volume.
3. Initializes the encrypted filesystem on the `cipherdir` volume
   using the generated passphrase.
4. Generates the S3 root access key and secret key.
5. Encrypts both keys using the `gocryptfs` passphrase and stores
   them on the `secrets` volume.

If initialization succeeds, the server returns `200 OK` with the
generated S3 root credentials.

```json
{
    "access_key": "generated-access-key",
    "secret_key": "generated-secret-key"
}
```

Save both values in a secure location. You will need them to sign
in to the S3 WebGUI or connect an S3-compatible client.

The master password, the `gocryptfs` passphrase, and the S3 root
credentials serve different purposes.

| Credential             | Purpose                                                                                 |
|------------------------|-----------------------------------------------------------------------------------------|
| Master password        | Authorizes storage management operations and decrypts the stored `gocryptfs` passphrase |
| `gocryptfs` passphrase | Unlocks the encrypted filesystem and decrypts the S3 root credentials                   |
| S3 root credentials    | Provide administrative access to the S3 API and S3 WebGUI                               |

The application does not store the master password. The `gocryptfs`
passphrase and S3 root credentials are stored only in encrypted form.

> [!IMPORTANT]
> Before storing any sensitive data, retrieve the `gocryptfs`
> passphrase as described in [Revealing storage credentials](#revealing-storage-credentials)
> and save it separately in a secure location. This passphrase allows
> you to recover your data independently of the application, even if
> the master password or the `secrets` volume is lost.

To verify that initialization was successful, use the following
endpoint:

```text
GET /api/v1/gocryptfs/health
```

The following values are expected:

| Field                  | Expected value |
|------------------------|----------------|
| `is_cipherdir_created` | `true`         |
| `is_cipherdir_mounted` | `false`        |
| `is_versity_created`   | `true`         |
| `is_versity_running`   | `false`        |

The encrypted filesystem is now initialized but remains locked.
The S3 API and S3 WebGUI will become available only after the storage
is mounted. You can also confirm the new state in the Service GUI.

Proceed to [Mounting and unmounting](#mounting-and-unmounting)
to unlock the storage.

## Mounting and unmounting

Mounting and unmounting control the availability of the encrypted
storage. The application container can remain running regardless of
whether the storage is mounted.

When the storage is mounted, `gocryptfs` provides a decrypted view
of the encrypted filesystem inside the container. The application
then starts the S3 gateway, making the stored data accessible through
the S3 API and S3 WebGUI.

Encryption and decryption occur transparently as files are written
and read. Mounting does not require decrypting the entire storage,
and unmounting does not require encrypting it again.

Both operations require the `secrets` volume to be available and
the master password to be provided.

Open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

To mount the storage, choose **Mount storage**, enter the master
password specified during
[storage initialization](#storage-initialization), and submit the
form. When the operation succeeds, the S3 API and S3 WebGUI become
available. The Service GUI can also open the S3 WebGUI through the
**Browse** link.

To unmount the storage, choose **Unmount storage**, enter the same
master password, and submit the form. The application verifies the
master password, attempts to stop the S3 gateway, and unmounts the
decrypted filesystem.

Alternatively, use the Service REST API at
[https://localhost:8081/docs](https://localhost:8081/docs):

```text
POST /api/v1/gocryptfs/mount
POST /api/v1/gocryptfs/unmount
```

```json
{
    "master_password": "your-master-password"
}
```

A successful REST call returns `204 No Content`.

The Service GUI and Service REST API remain available, allowing you
to mount the storage again without restarting the container.

> [!IMPORTANT]
> Complete all active uploads and downloads before unmounting the
> storage. Unmounting can interrupt ongoing S3 requests and leave
> write operations incomplete.

To verify the current storage state, use the following endpoint:

```text
GET /api/v1/gocryptfs/health
```

The following fields indicate whether the encrypted filesystem
is mounted and the S3 gateway is running.

| Field | Mounted | Unmounted |
| --- | --- | --- |
| `is_cipherdir_mounted` | `true` | `false` |
| `is_versity_running` | `true` | `false` |

The storage can also be unmounted automatically by the watchdog.
See [Automatic unmounting](#automatic-unmounting) for details.

## Automatic unmounting

In addition to manual unmounting through the management API, the
application provides a mechanism for automatically locking the
storage when certain runtime conditions are no longer met.

This mechanism is implemented by a watchdog that runs independently
of the management API inside the same container.

While the encrypted filesystem is mounted, the watchdog periodically
checks whether:

- The management API process is running.
- The file containing the encrypted `gocryptfs` passphrase exists
  and is not empty.

If either condition is no longer met, the watchdog initiates an
emergency unmount without requiring the master password or any
interaction with the management API.

The watchdog first attempts to stop the S3 gateway. It then unmounts
the decrypted filesystem, even if the attempt to stop the gateway
was unsuccessful.

If the encrypted filesystem is already unmounted, the watchdog
checks whether the S3 gateway is still running and attempts to
stop it if necessary.

This mechanism allows you to lock the storage by unmounting the
external device containing application secrets from the host.

For example, if application secrets are stored on a USB drive
mounted at the default location, run the following command on
the host:

```sh
sudo umount /mnt/hidden/secrets
```

Through [shared mount propagation](#shared-mount-propagation),
the encrypted passphrase becomes unavailable inside the container.
The watchdog detects its absence during the next check and
initiates an emergency unmount.

By default, the watchdog runs approximately once a minute. The
interval can be adjusted as described in
[Watchdog settings](#watchdog-settings).

> [!WARNING]
> Emergency unmounting prioritizes data confidentiality over
> availability. Active transfers may be interrupted, and processes
> holding open file descriptors may temporarily retain access to
> decrypted data after the filesystem has been detached.

Reconnecting the external storage containing application secrets
does not automatically unlock the encrypted filesystem. Access
must be restored manually by providing the master password through
the management API.

See [Mounting and unmounting](#mounting-and-unmounting) for details.

## Accessing storage

Once the encrypted filesystem is mounted, the storage becomes
accessible through the S3 WebGUI and the S3 API. Both interfaces
provide access to the same buckets and objects and use the same
authentication credentials.

To access the storage through a web browser, open the following
address:

[https://localhost:8080](https://localhost:8080)

If the application is running on a remote server, replace `localhost`
with the corresponding hostname or IP address. You can also open the
same interface from the Service GUI with the **Browse** link.

Enter the access key and secret key obtained during
[storage initialization](#storage-initialization) to sign in to
the S3 WebGUI.

The S3 WebGUI provides a graphical interface for creating buckets,
uploading and downloading objects, browsing stored data, and
managing access permissions.

Alternatively, you can access the storage using an S3-compatible
client, command-line utility, backup application, or software
development kit (SDK).

To establish a connection, use the following settings:

| Parameter | Value |
| --- | --- |
| Protocol | `HTTPS` |
| Endpoint | `https://localhost:9000` |
| Access key | Your S3 access key |
| Secret key | Your S3 secret key |
| Addressing style | Path-style |

Depending on the client, the endpoint may need to be specified
as separate hostname, port, and protocol settings.

Path-style addressing places the bucket name in the URL path.
For example, an object named `document.pdf` stored in a bucket
named `documents` has the following address:

```text
https://localhost:9000/documents/document.pdf
```

If you are using a self-signed TLS certificate, you may need to
configure your S3 client to trust it before establishing a connection.

The master password is not required to access buckets and objects.
It is used exclusively for storage management operations. Access
to the mounted storage is controlled independently by the S3 gateway
using its own credentials and access policies.

Unmounting the encrypted filesystem makes both the S3 API and
S3 WebGUI unavailable. Mounting it again restores access without
requiring changes to existing client configurations.

> [!IMPORTANT]
> The S3 root credentials provide unrestricted administrative access
> to the storage. For everyday use, create separate user accounts
> with permissions appropriate to their tasks.

See [Managing users and permissions](#managing-users-and-permissions)
for instructions on creating additional accounts and restricting
access to individual buckets and objects.

## Changing the master password

The master password can be changed at any time after storage
initialization, regardless of whether the encrypted filesystem
is mounted.

Changing the master password requires the `secrets` volume to be
available and the current master password to be provided.

Open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

Choose **Rotate master password**, enter the current and new master
passwords, and submit the form.

Alternatively, use the Service REST API at
[https://localhost:8081/docs](https://localhost:8081/docs)
with the following endpoint:

```text
POST /api/v1/gocryptfs/rotate
```

```json
{
    "current_master_password": "YourCurrentPassword123",
    "changed_master_password": "YourNewPassword456"
}
```

The new master password must meet the same requirements as those
specified during [storage initialization](#storage-initialization).

Replace the example passwords with your own and click `Execute`.

The application decrypts the stored `gocryptfs` passphrase using
the current master password, encrypts it again using the new master
password, and replaces the encrypted passphrase on the `secrets`
volume.

If the operation succeeds, the server returns `204 No Content`.
The new master password takes effect immediately.

Since the `gocryptfs` passphrase itself remains unchanged, the
operation does not require re-encryption of the stored data.
Its duration is independent of the amount of data in the storage.

Changing the master password also leaves the S3 credentials, user
accounts, and access permissions unchanged. If the storage is
mounted, it remains accessible without interrupting active S3
operations.

If you maintain a backup of the `secrets` volume, update it after
changing the master password.

> [!IMPORTANT]
> Previously saved copies of the encrypted `gocryptfs` passphrase
> can still be decrypted using the corresponding previous master
> password. Anyone who has already obtained the decrypted passphrase
> retains the ability to access the encrypted filesystem directly.

## Revealing storage credentials

The management API allows you to retrieve the `gocryptfs` passphrase
and S3 root credentials generated during storage initialization.

This operation can be used to recover lost S3 root credentials or
obtain the passphrase required to access the encrypted filesystem
independently of the application.

Storage credentials can be retrieved regardless of whether the
encrypted filesystem is mounted. The `secrets` volume must be
available and the master password must be provided.

Open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

Choose **Reveal credentials**, enter the master password, and
submit the form.

Alternatively, use the Service REST API at
[https://localhost:8081/docs](https://localhost:8081/docs)
with the following endpoint:

```text
POST /api/v1/gocryptfs/reveal
```

```json
{
    "master_password": "YourMasterPassword123"
}
```

The application decrypts the stored `gocryptfs` passphrase using
the master password and then uses the decrypted passphrase to
decrypt the S3 root credentials.

If the operation succeeds, the server returns `200 OK` with a
JSON response containing all three credentials in plaintext.

```json
{
    "gocryptfs_passphrase": "decrypted-passphrase",
    "versity_access_key": "decrypted-access-key",
    "versity_secret_key": "decrypted-secret-key"
}
```

| Field | Description |
| --- | --- |
| `gocryptfs_passphrase` | Passphrase used to mount the encrypted filesystem directly |
| `versity_access_key` | S3 root access key |
| `versity_secret_key` | S3 root secret key |

Retrieving these credentials does not modify the stored secrets,
change the master password, or affect the current storage state.

It is recommended to save a copy of the `gocryptfs` passphrase
immediately after storage initialization and keep it in a secure
location separate from the encrypted data and application secrets.

> [!IMPORTANT]
> Anyone with access to the `gocryptfs` passphrase and the encrypted
> filesystem can decrypt the stored data without the master password,
> the `secrets` volume, or the application itself. Changing the master
> password does not invalidate a previously retrieved passphrase.

See [Emergency recovery without Hidden S3](#emergency-recovery-without-hidden-s3)
for instructions on accessing the encrypted filesystem directly.

## S3 operations

All S3 operations, including bucket and object management, user
administration, and access control, are handled by `VersityGW`.

For detailed instructions, see the official
[VersityGW documentation](https://github.com/versity/versitygw/wiki).


## Resetting storage

Resetting the storage permanently deletes all stored data and
application secrets, returning the storage to its uninitialized
state without reinstalling the application.

This operation can be performed regardless of whether the encrypted
filesystem is mounted. The `secrets` volume must be available and
the current master password must be provided.

The following data is deleted during a reset:

- All S3 buckets, objects, and associated metadata.
- All user accounts, access permissions, and bucket policies.
- The encrypted filesystem configuration.
- The encrypted `gocryptfs` passphrase.
- The encrypted S3 root credentials.

The application container, configuration file, Docker volumes,
and TLS certificate and private key remain intact.

> [!CAUTION]
> This operation cannot be undone. A previously saved `gocryptfs`
> passphrase alone cannot recover deleted data. Make sure you have
> a complete backup of the encrypted filesystem before proceeding.
> No additional confirmation is requested after submitting the
> master password.

Open the Service GUI in your browser:

[https://localhost:8081/](https://localhost:8081/)

Choose **Reset storage**, enter the current master password, and
submit the form.

Alternatively, use the Service REST API at
[https://localhost:8081/docs](https://localhost:8081/docs)
with the following endpoint:

```text
POST /api/v1/gocryptfs/reset
```

```json
{
    "master_password": "YourMasterPassword123"
}
```

The application verifies the master password, attempts to stop
the S3 gateway, and unmounts the encrypted filesystem if it is
mounted. It then deletes the contents of the `cipherdir` volume
and removes the application secrets from the `secrets` volume.

Depending on the number of stored files and directories, this
operation may take some time to complete.

If the operation succeeds, the server returns `204 No Content`.

To verify that the storage has been reset, use the following
endpoint:

```text
GET /api/v1/gocryptfs/health
```

The following values are expected:

| Field | Expected value |
| --- | --- |
| `is_cipherdir_created` | `false` |
| `is_cipherdir_mounted` | `false` |
| `is_versity_created` | `false` |
| `is_versity_running` | `false` |

The storage is now ready to be initialized again. A new initialization
will generate a new `gocryptfs` passphrase and a new pair of S3 root
credentials, even if the same master password is used.

See [Storage initialization](#storage-initialization) for details.

## Starting and stopping the container

The application container can be started and stopped independently
of the encrypted storage. Both operations preserve the application
configuration, stored data, and credentials.

To stop the container, run the following command from the project
root:

```sh
make stop
```

This command stops the application and makes all external interfaces
unavailable, including the Service GUI, Service REST API, S3 API,
and S3 WebGUI.

To start the container again, run:

```sh
make start
```

The application loads its configuration, verifies the TLS certificate
and private key, and starts the watchdog and management API.

Starting the container does not automatically unlock the encrypted
storage. Even if the storage was mounted before the container was
stopped, the master password must be provided again to restore access.

Both commands are equivalent to the following Docker commands, which
can be executed from any directory on the host:

```sh
docker stop hidden-s3
docker start hidden-s3
```

To restart the container in a single operation, run:

```sh
docker restart hidden-s3
```

During installation, the container is configured with the Docker
restart policy `unless-stopped`. This allows Docker to restart the
container automatically after an unexpected termination or a host
reboot, unless it was explicitly stopped by the user.

Regardless of how the container is started, the encrypted storage
remains locked until it is mounted manually.

> [!IMPORTANT]
> Before stopping or restarting the container, complete all active
> data transfers and unmount the encrypted filesystem. Stopping the
> container does not initiate the regular storage unmount procedure
> and may interrupt ongoing write operations.

See [Mounting and unmounting](#mounting-and-unmounting) for
instructions on restoring access to the storage.

## Managing TLS certificates

The management API, S3 API, and WebGUI share a single TLS certificate
and private key stored in the `hidden-tls` Docker volume.

The certificate and private key are independent of the encrypted
filesystem and application secrets. Replacing them does not affect
stored data, the master password, or S3 credentials.

The application supports both self-signed certificates and certificates
issued by external certificate authorities (CAs).

To check the status of the installed certificate, open the management
API and select the following endpoint:

```text
GET /api/v1/gocryptfs/health
```

The response contains three fields related to the TLS certificate.

| Field | Description |
| --- | --- |
| `is_tls_self_signed` | Indicates whether the certificate is self-signed |
| `tls_days_remaining` | Number of whole days remaining until the certificate expires |
| `tls_fingerprint` | SHA-256 fingerprint of the server certificate |

A certificate fingerprint is a unique identifier calculated from
the contents of the certificate. It can be used to verify that the
expected certificate is installed or to confirm that a replacement
was successful.

At container startup, the application checks the certificate's
validity period and logs a warning if the certificate has expired,
is not yet valid, or expires in fewer than 30 days.

An expired certificate does not prevent the application from
starting. However, clients performing certificate validation may
refuse to establish a connection.

The application does not renew certificates automatically.

Before replacing a certificate, complete all active data transfers,
unmount the encrypted filesystem, and stop the container.

```sh
make stop
```

To install a new certificate issued by a certificate authority,
provide the paths to the certificate chain and its corresponding
private key.

```sh
make tls \
    TLS_CERT=/etc/letsencrypt/live/storage.example.com/fullchain.pem \
    TLS_KEY=/etc/letsencrypt/live/storage.example.com/privkey.pem
```

Both files must be in PEM format. The private key must be unencrypted
and must match the server certificate. The server certificate must
be within its validity period.

The application validates the supplied files before replacing the
existing certificate and private key. If validation fails, the
previously installed credentials remain intact.

The certificate and private key are imported into the Docker volume.
Subsequent changes to the original files on the host are not reflected
inside the container.

If you use an automated certificate renewal service such as Certbot,
repeat the import procedure after each renewal.

To generate a new self-signed certificate instead, run the following
command without additional parameters:

```sh
make tls
```

The application generates a new private key and a self-signed
certificate valid for 730 days. The DNS names and IP addresses
included in the certificate are determined by the `TLS_HOSTS`
parameter in the configuration bundled into the Docker image.

If you need to change these names or addresses, update the original
`.env` file and rebuild the Docker image before generating the
certificate.

```sh
docker build -t hidden-s3 .
```

> [!IMPORTANT]
> Running `make tls` without parameters replaces the existing
> certificate and private key with a newly generated self-signed
> pair, regardless of how the previous certificate was issued.
> Clients that explicitly trusted the previous certificate will
> need to trust the new one.

Once the certificate has been replaced successfully, start the
container:

```sh
make start
```

Use the health endpoint to verify the new certificate fingerprint
and expiration period.

Finally, mount the encrypted storage to restore access to the
S3 API and S3 WebGUI.

See [TLS settings](#tls-settings) for information about configuring
hostnames and IP addresses for self-signed certificates.

## Monitoring storage health

The Service GUI shows the current storage state, including whether
the filesystem is initialized and mounted, whether the S3 gateway
is running, and how many days remain until the TLS certificate
expires.

Open the Service GUI at
[https://localhost:8081/](https://localhost:8081/).

The same information is available from the health endpoint of the
Service REST API. The endpoint does not require the master password
and works regardless of whether the storage is initialized or mounted.

```text
GET /api/v1/gocryptfs/health
```

With the default configuration, the endpoint is available at
[https://localhost:8081/api/v1/gocryptfs/health](https://localhost:8081/api/v1/gocryptfs/health).

The response contains the following fields:

| Field | Description |
| --- | --- |
| `is_cipherdir_created` | Whether the encrypted filesystem appears to be initialized. |
| `is_cipherdir_mounted` | Whether the decrypted filesystem is currently mounted. |
| `is_versity_created` | Whether both encrypted S3 root credential files exist, are readable, and contain non-empty values. |
| `is_versity_running` | Whether the `VersityGW` process is running. |
| `is_watchdog_alive` | Whether the watchdog has updated its heartbeat within the configured time interval. |
| `is_tls_self_signed` | Whether the TLS certificate is self-signed. |
| `tls_days_remaining` | Number of whole days remaining until the TLS certificate expires. Negative values indicate an expired certificate. |
| `tls_fingerprint` | SHA-256 fingerprint of the TLS certificate. |
| `unix_timestamp` | Current Unix timestamp in seconds. |
| `timezone_name` | Local time zone of the application. |

If the TLS certificate cannot be read, all three TLS-related fields
return `null`.

The expected values depend on the current storage state.

| Field | Uninitialized | Unmounted | Mounted |
| --- | --- | --- | --- |
| `is_cipherdir_created` | `false` | `true` | `true` |
| `is_cipherdir_mounted` | `false` | `false` | `true` |
| `is_versity_created` | `false` | `true` | `true` |
| `is_versity_running` | `false` | `false` | `true` |
| `is_watchdog_alive` | `true` | `true` | `true` |

Immediately after the container starts, `is_watchdog_alive` may
temporarily return `false` until the watchdog completes its first
heartbeat. With the default configuration, this takes approximately
60 seconds.

The health endpoint can be polled periodically by external monitoring
systems to detect unexpected changes in storage state, watchdog
failures, and approaching TLS certificate expiration.

> [!NOTE]
> An HTTP `200 OK` response indicates that the management API
> successfully retrieved the current storage state. Monitoring
> systems should evaluate the individual response fields to determine
> whether the application is operating as expected.

## Viewing logs

The application writes log messages to the standard output of the
container. Docker collects these messages and makes them available
through the `docker logs` command.

To display all available log entries, run the following command
on the host:

```sh
docker logs hidden-s3
```

To display the last 100 log entries:

```sh
docker logs --tail 100 hidden-s3
```

To display log entries from the last 30 minutes:

```sh
docker logs --since 30m hidden-s3
```

To monitor application activity in real time:

```sh
docker logs --follow hidden-s3
```

Press `Ctrl+C` to stop monitoring. The container will continue
running.

Log entries can also be filtered using standard Linux command-line
utilities. For example, to display warnings, errors, and critical
messages:

```sh
docker logs hidden-s3 2>&1 | grep -E 'WARNING|ERROR|CRITICAL'
```

To display messages related to watchdog activity:

```sh
docker logs hidden-s3 2>&1 | grep watchdog
```

Each management API request is assigned a request identifier
(`request_uuid`). This identifier is included in log entries
generated during request processing and returned to the client
in the `X-Request-ID` response header.

To retrieve all log entries associated with a specific request,
replace `<request_uuid>` with the corresponding identifier:

```sh
docker logs hidden-s3 2>&1 | grep 'request_uuid=<request_uuid>'
```

Log entries generated outside the context of a management API
request use `request_uuid=-`.

For information about configuring the logging level and message
format, see [Logging settings](#logging-settings).

> [!NOTE]
> With the default Docker logging configuration, logs are removed
> when the container is deleted. If you need to retain logs across
> container replacements, configure an external logging driver or
> export the logs before reinstalling the application.

## Upgrading

The application can be upgraded by rebuilding the Docker image
and replacing the existing container with a new one. All persistent
data, including S3 objects, IAM data, application secrets, and TLS
credentials, is stored outside the container and preserved during
the upgrade.

Before upgrading, complete all active uploads and downloads,
unmount the encrypted storage, and stop the container:

```sh
make stop
```

Create a backup of the existing storage and save a copy of your
current `.env` file. For backup instructions, see
[Backing up storage](#backing-up-storage).

Download the new version of the application as described in
[Downloading the source code](#downloading-the-source-code).

Compare the `.env` file included in the new version with your
existing configuration. Transfer your custom settings to the new
file, taking into account any parameters that have been added,
renamed, or removed.

Make sure that the `VOLUME_SECRETS` parameter points to the existing
secrets directory and that the external storage containing the
application secrets is mounted and accessible.

From the project root of the new version, run:

```sh
make install
```

If you are using a local directory for application secrets, run:

```sh
make install FORCE=1
```

The installation process builds a new Docker image, removes the
existing container, and starts a new one using the existing storage
volumes. The TLS certificate and private key are reused automatically.

Once the upgrade is complete, follow the instructions in
[Verifying the installation](#verifying-the-installation) and mount
the encrypted storage using your existing `master password`.

Storage initialization is not required.

> [!IMPORTANT]
> Any changes made directly inside the existing container, including
> changes to `/etc/hidden/.env`, will be lost when the container
> is replaced. Transfer these changes to the new version before
> running `make install`.

## Uninstallation

Uninstalling the application removes the Docker container while
preserving all persistent data, application secrets, and TLS
credentials.

Before uninstalling, complete all active uploads and downloads
and unmount the encrypted storage.

To uninstall the application, run the following command from the
project root:

```sh
make uninstall
```

The command stops and removes the Docker container. The following
resources remain on the host:

| Resource | Contents |
| --- | --- |
| `hidden-s3` Docker image | Application and its dependencies |
| `hidden-cipherdir` Docker volume | Encrypted S3 objects and IAM data |
| `hidden-tls` Docker volume | TLS certificate chain and private key |
| `/mnt/hidden/secrets` | Encrypted application secrets |

The project directory and its configuration files are also preserved.

To remove the Docker image, run:

```sh
docker image rm hidden-s3
```

The application can be reinstalled at any time using the existing
storage volumes, application secrets, and `master password`.

If you no longer need the stored data, you can permanently remove
both Docker volumes:

```sh
docker volume rm hidden-cipherdir hidden-tls
```

Application secrets must be removed separately from their storage
location.

> [!WARNING]
> Removing the `hidden-cipherdir` volume permanently deletes all
> stored objects and IAM data. Make sure you have a complete backup
> before removing this volume.

## Backing up storage

The encrypted filesystem can be backed up directly without mounting
it or providing the `master password`. All files and directories
remain encrypted throughout the backup process.

A complete backup of the storage consists of two components:

| Resource | Contents |
| --- | --- |
| `hidden-cipherdir` Docker volume | Encrypted S3 objects, IAM data, and `gocryptfs` configuration |
| `/mnt/hidden/secrets` | Encrypted `gocryptfs` passphrase and S3 root credentials |

The `hidden-tls` volume and the `.env` configuration file can also
be backed up to simplify the restoration of the original application
environment. Neither is required to decrypt the stored data.

Before creating a backup, complete all active uploads and downloads,
unmount the encrypted storage, and stop the container:

```sh
make stop
```

This ensures that the contents of the encrypted filesystem remain
unchanged throughout the backup process.

Create a directory on the host to store the backup files:

```sh
mkdir -p backup
```

To back up the encrypted filesystem, run:

```sh
docker run --rm \
    -v hidden-cipherdir:/source:ro \
    -v "$(pwd)/backup:/backup" \
    --entrypoint tar \
    hidden-s3 \
    --xattrs --acls -cpf /backup/cipherdir.tar -C /source .
```

The command starts a temporary container with read-only access to
the encrypted storage volume and creates a `cipherdir.tar` archive
containing its entire contents, including filesystem metadata,
extended attributes, and hidden files.

Make sure that the storage containing the application secrets is
connected and accessible, then create a separate archive:

```sh
sudo tar -cpf backup/secrets.tar -C /mnt/hidden/secrets .
```

If you have changed the `VOLUME_SECRETS` parameter, replace
`/mnt/hidden/secrets` with the corresponding path.

To back up the TLS certificate and private key, run:

```sh
docker run --rm \
    -v hidden-tls:/source:ro \
    -v "$(pwd)/backup:/backup" \
    --entrypoint tar \
    hidden-s3 \
    -cpf /backup/tls.tar -C /source .
```

To save a copy of the application configuration, run:

```sh
cp .env backup/.env
```

Once the backup is complete, the backup directory should contain
the following files:

| File | Contents |
| --- | --- |
| `cipherdir.tar` | Encrypted filesystem |
| `secrets.tar` | Encrypted application secrets |
| `tls.tar` | TLS certificate chain and unencrypted private key |
| `.env` | Application configuration |

The container can now be started again:

```sh
make start
```

Mount the encrypted storage using your existing `master password`
to resume normal operation.

The backup archives can be transferred to removable media, remote
storage, or a dedicated backup system. Since the contents of the
encrypted filesystem are already encrypted, additional compression
typically provides little benefit.

When changing the `master password`, remember to update the backup
of the application secrets. Previously created copies of the
encrypted passphrase remain protected by the password that was
in use at the time of the backup.

> [!IMPORTANT]
> Store the `master password` separately from the backup archives.
> Restoring access to the encrypted filesystem requires both the
> encrypted `gocryptfs` passphrase and the corresponding `master
> password`, or an independently saved copy of the decrypted
> `gocryptfs` passphrase.

## Restoring storage

Storage can be restored on the original host or transferred to
another host that meets the [System requirements](#system-requirements).

The following instructions assume that the backup was created as
described in [Backing up storage](#backing-up-storage) and that
the backup archives are available in the `backup` directory on
the host.

If you are restoring storage on a new host, download the application
source code as described in
[Downloading the source code](#downloading-the-source-code).

If an existing installation is present, unmount the encrypted
storage and stop the container:

```sh
make stop
```

> [!IMPORTANT]
> Restore the backup into empty storage volumes and an empty secrets
> directory. Extracting backup archives over existing data can result
> in an inconsistent filesystem or a mismatch between the encrypted
> data and its encryption credentials.

Restore the original configuration file or configure the application
manually according to the new host environment.

```sh
cp backup/.env .env
```

Build the Docker image without starting the application:

```sh
docker build -t hidden-s3 .
```

Create the Docker volume for the encrypted filesystem:

```sh
docker volume create hidden-cipherdir
```

Restore the contents of the encrypted filesystem:

```sh
docker run --rm \
    -v hidden-cipherdir:/target \
    -v "$(pwd)/backup:/backup:ro" \
    --entrypoint tar \
    hidden-s3 \
    --xattrs --acls -xpf /backup/cipherdir.tar -C /target
```

The archive is extracted directly into the Docker volume, preserving
the encrypted file contents, filenames, permissions, and extended
attributes. The `master password` is not required at this stage.

Connect and mount the external storage intended for application
secrets at `/mnt/hidden/secrets`. If you are using a local directory
instead, create it on the host:

```sh
sudo mkdir -p /mnt/hidden/secrets
```

Restore the application secrets:

```sh
sudo tar -xpf backup/secrets.tar -C /mnt/hidden/secrets
```

If you have changed the `VOLUME_SECRETS` parameter, replace
`/mnt/hidden/secrets` with the corresponding path.

If you want to reuse the original TLS certificate and private key,
create the TLS volume and restore its contents:

```sh
docker volume create hidden-tls
```

```sh
docker run --rm \
    -v hidden-tls:/target \
    -v "$(pwd)/backup:/backup:ro" \
    --entrypoint tar \
    hidden-s3 \
    -xpf /backup/tls.tar -C /target
```

If the original TLS certificate is no longer valid or the hostname
has changed, you can provide a new certificate during installation.
See [Custom installation](#custom-installation) for details.

Once all required data has been restored, install the application:

```sh
make install
```

If you are using a local directory for application secrets, run:

```sh
make install FORCE=1
```

Follow the instructions in
[Verifying the installation](#verifying-the-installation) to confirm
that the application recognizes the restored filesystem and S3
credentials.

The storage is already initialized. Mount it using the `master password`
that was in use when the application secrets were backed up.

Once the storage is mounted, verify that your buckets, objects,
users, and access policies are available and that existing S3
credentials provide the expected level of access.

## Emergency recovery without Hidden S3

S3 objects are stored as regular POSIX files and directories in an
encrypted `gocryptfs` filesystem, which can be mounted independently
of the application, Docker, and the S3 gateway.

This allows you to recover your data even if the original host has
been lost or the application is no longer available.

Direct access to the encrypted filesystem requires two components:

- The contents of the `cipherdir` volume, including the original
  `gocryptfs.conf` and `gocryptfs.diriv` files.
- The decrypted `gocryptfs` passphrase.

The `master password` cannot be used directly with `gocryptfs`.
Its purpose is to decrypt the passphrase stored on the `secrets`
volume.

If the application is still running, retrieve the `gocryptfs`
passphrase using the following management API endpoint:

```text
POST /api/v1/gocryptfs/reveal
```

> [!IMPORTANT]
> Obtain and securely store a copy of the decrypted `gocryptfs`
> passphrase in advance. This allows you to recover your data even
> if the `secrets` volume is lost or the `master password` is
> forgotten.

Install `gocryptfs` on a Linux host with FUSE support. On Debian
and Ubuntu, run:

```sh
sudo apt install gocryptfs
```

If the original Docker volume is still available, unmount the
encrypted storage and stop the container:

```sh
docker stop hidden-s3
```

Determine the location of the encrypted volume on the host:

```sh
docker volume inspect hidden-cipherdir --format '{{ .Mountpoint }}'
```

With the default Docker configuration, the command typically
returns the following path:

```text
/var/lib/docker/volumes/hidden-cipherdir/_data
```

Alternatively, if you are recovering data from a backup archive,
create a directory and extract the encrypted filesystem into it:

```sh
sudo mkdir -p /mnt/cipherdir
sudo tar --xattrs --acls -xpf backup/cipherdir.tar -C /mnt/cipherdir
```

Create a mountpoint for the decrypted filesystem:

```sh
sudo mkdir -p /mnt/recovered
```

To mount the original Docker volume in read-only mode, run:

```sh
sudo gocryptfs -ro /var/lib/docker/volumes/hidden-cipherdir/_data /mnt/recovered
```

Replace the source path with the one returned by `docker volume
inspect` if it differs from the example above.

To mount the encrypted filesystem extracted from a backup archive,
run:

```sh
sudo gocryptfs -ro /mnt/cipherdir /mnt/recovered
```

When prompted for a password, enter the decrypted `gocryptfs`
passphrase.

Once the filesystem is mounted, its decrypted contents are
available in the `/mnt/recovered` directory:

```sh
sudo ls -la /mnt/recovered
```

You can browse the filesystem and copy individual files, directories,
or entire buckets to another storage location using standard Linux
filesystem utilities.

For example, to recover the entire filesystem into a separate
directory, run:

```sh
sudo mkdir -p /mnt/export
sudo cp -a /mnt/recovered/. /mnt/export/
```

The exported files are no longer protected by the original
filesystem encryption.

Once recovery is complete, unmount the decrypted filesystem:

```sh
sudo fusermount3 -u /mnt/recovered
```

Mounting the filesystem in read-only mode ensures that the original
encrypted data remains unchanged throughout the recovery process.

## Creating an extension

Extensions allow you to implement custom actions in response to
successful management API operations through event handlers, also
known as hooks. For example, an extension can send notifications,
record storage activity in an external database, or integrate the
application with a monitoring system.

Each extension is implemented as a separate Python package located
in the `extensions` directory of the project. The package name
must be a valid Python identifier.

The project includes an example extension in the
`extensions/example_extension` directory. It contains empty event
handlers for all supported events and can be used as a starting
point for developing your own extensions.

To create a new extension named `notify`, run the following command
from the project root:

```sh
cp -r extensions/example_extension extensions/notify
```

Open the `extensions/notify/__init__.py` file and replace its
contents with the following code:

```python
# extensions/notify/__init__.py

import logging

from app.constants import GOCRYPTFS_MOUNT_COMPLETED
from app.hooks import HookEvent, HookManager

log = logging.getLogger(__name__)


async def mount_gocryptfs(event: HookEvent) -> None:
    log.info(
        "msg=storage_mounted unix_timestamp=%s",
        event.unix_timestamp,
    )


def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, mount_gocryptfs)
```

This extension writes a message to the application log every time
the encrypted storage is successfully mounted through the management
API.

The `register()` function is the entry point of the extension.
It is called once during application startup and receives an
instance of `HookManager`, which is used to associate event handlers
with specific events.

The `mount_gocryptfs()` function is an asynchronous event handler.
It receives an instance of `HookEvent` containing the event name,
request identifier, and Unix timestamp. Master passwords,
passphrases, and S3 credentials are never passed to event handlers.

The following events are available:

| Event | Description |
| --- | --- |
| `GOCRYPTFS_INIT_COMPLETED` | Storage initialized |
| `GOCRYPTFS_MOUNT_COMPLETED` | Storage mounted |
| `GOCRYPTFS_UNMOUNT_COMPLETED` | Storage manually unmounted |
| `GOCRYPTFS_REVEAL_COMPLETED` | Storage credentials revealed |
| `GOCRYPTFS_ROTATE_COMPLETED` | Master password changed |
| `GOCRYPTFS_RESET_COMPLETED` | Storage reset |

Event handlers are executed sequentially in registration order
after the corresponding operation has completed successfully.
The execution time of each handler is limited by the
`HOOK_TIMEOUT_SECONDS` parameter.

If a handler fails or exceeds the configured timeout, the error
is logged and the remaining handlers are executed. The failure
does not affect the outcome of the original operation or the
contents of the API response.

More complex extensions can contain additional Python modules,
classes, and functions. If your extension requires third-party
Python packages, add them to the `requirements.txt` file in the
project root so that they are installed during the Docker image
build.

To enable the extension, edit the `.env` file in the project root:

```dotenv
ENABLED_EXTENSIONS=notify
```

Rebuild the Docker image and recreate the container:

```sh
make install
```

If you are using a local directory for application secrets, run:

```sh
make install FORCE=1
```

To verify that the extension has been loaded successfully, check
the container logs:

```sh
docker logs hidden-s3 2>&1 | grep extension_loaded
```

The following message should appear in the logs:

```text
msg=extension_loaded module=extensions.notify
```

A missing extension, an import error, or an exception raised during
registration prevents the application from starting.

> [!IMPORTANT]
> Extensions run inside the application process with the same
> privileges and full access to its internal state. There is no
> sandbox, permission model, or integrity verification. Installing
> an extension requires the same level of trust as modifying the
> application source code.

## Registering event handlers

An event handler is an asynchronous Python function that is executed
when a specific management API operation completes successfully.

Event handlers are registered using the `on()` method of the
`HookManager` instance passed to the extension's `register()`
function.

```python
def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, mount_gocryptfs)
```

The first argument specifies the event to monitor. The second
argument is the function to execute when the event occurs.

A single extension can register handlers for multiple events.
The same handler can also be registered for different events.

For example, the following extension records both mounting and
unmounting operations using a single event handler:

```python
import logging

from app.constants import (
    GOCRYPTFS_MOUNT_COMPLETED,
    GOCRYPTFS_UNMOUNT_COMPLETED,
)
from app.hooks import HookEvent, HookManager

log = logging.getLogger(__name__)


async def storage_event(event: HookEvent) -> None:
    log.info(
        "msg=storage_event event=%s request_uuid=%s unix_timestamp=%s",
        event.name,
        event.request_uuid,
        event.unix_timestamp,
    )


def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, storage_event)
    manager.on(GOCRYPTFS_UNMOUNT_COMPLETED, storage_event)
```

Each handler receives an immutable `HookEvent` object containing
the following attributes:

| Attribute | Type | Description |
| --- | --- | --- |
| `name` | `str` | Name of the event |
| `request_uuid` | `str` | Identifier of the management API request that triggered the event |
| `unix_timestamp` | `int` | Time the event was emitted, in seconds since January 1, 1970 UTC |

Multiple handlers can be registered for the same event, either
within a single extension or across different extensions.

```python
def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, write_audit_log)
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, send_notification)
```

In this example, `write_audit_log()` is executed first, followed
by `send_notification()`.

Handlers are executed after the application releases the lock
protecting the storage operation. This allows a handler to call
other management services without waiting for the original
operation to release the lock.

Although the storage operation has already completed, event
handlers are executed before the API response is returned to
the client. Long-running handlers can therefore increase the
response time of management API requests.

All handlers must be declared using `async def`. Registering a
synchronous function or an unsupported event raises an exception
during application startup.

> [!NOTE]
> Events are generated exclusively by successful management API
> operations. Failed operations and automatic unmounting performed
> by the watchdog do not trigger event handlers.

## Enabling and disabling extensions

Extensions are enabled and disabled through the `ENABLED_EXTENSIONS`
parameter in the `.env` file. All extensions are disabled by default.

To enable a single extension, specify its package name:

```dotenv
ENABLED_EXTENSIONS=notify
```

To enable multiple extensions, separate their package names with
commas:

```dotenv
ENABLED_EXTENSIONS=notify,example_extension
```

Extensions are loaded in the order in which they appear in the
configuration file. This also determines the execution order of
handlers registered by different extensions for the same event.

Duplicate entries and empty values are ignored.

To disable an individual extension, remove its name from the list.
To disable all extensions, leave the parameter empty:

```dotenv
ENABLED_EXTENSIONS=
```

Disabling an extension does not remove its source code from the
project or the Docker image.

If you have added a new extension or modified its source code,
rebuild the Docker image and recreate the container:

```sh
make install
```

If you are using a local directory for application secrets, run:

```sh
make install FORCE=1
```

If the extension is already included in the Docker image, you can
also enable or disable it by editing `/etc/hidden/.env` inside the
container and restarting the container:

```sh
make stop
make start
```

Changes made directly to the configuration file inside the container
are lost when the container is recreated.

To check which extensions have been loaded during application
startup, run:

```sh
docker logs hidden-s3 2>&1 | grep extension_loaded
```

Each successfully loaded extension produces a separate log entry:

```text
msg=extension_loaded module=extensions.notify
msg=extension_loaded module=extensions.example_extension
```

If the application fails to start after enabling an extension,
check the container logs for import errors, missing dependencies,
or exceptions raised during registration. To restore normal
operation, remove the affected extension from the configuration
and recreate the container.
