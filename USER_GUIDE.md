# User Guide

### Getting started

- [Introduction](#introduction)
- [How it works](#how-it-works)
- [Project links](#project-links)

### Installation

- [System requirements](#system-requirements)
- [Downloading the source code](#downloading-the-source-code)
- [Quick installation](#quick-installation)
- [Custom installation](#custom-installation)
- [Verifying the installation](#verifying-the-installation)

### Storage management

- [Service GUI](#service-gui)
- [Storage initialization](#storage-initialization)
- [Mounting and unmounting](#mounting-and-unmounting)
- [Automatic unmounting](#automatic-unmounting)
- [Changing the master password](#changing-the-master-password)
- [Revealing storage credentials](#revealing-storage-credentials)
- [Resetting storage](#resetting-storage)
- [REST API](#rest-api)

### Working with data

- [S3 WebGUI](#s3-webgui)
- [S3 clients](#s3-clients)
- [Managing users and permissions](#managing-users-and-permissions)

### Maintenance

- [Starting and stopping the container](#starting-and-stopping-the-container)
- [Managing TLS certificates](#managing-tls-certificates)
- [Monitoring storage health](#monitoring-storage-health)
- [Viewing logs](#viewing-logs)
- [Upgrading](#upgrading)
- [Uninstallation](#uninstallation)
- [Troubleshooting](#troubleshooting)

### Backup and recovery

- [Backing up storage](#backing-up-storage)
- [Restoring storage](#restoring-storage)
- [Emergency recovery without Hidden S3](#emergency-recovery-without-hidden-s3)

### Configuration reference

- [Dotenv file](#dotenv-file)
- [Filesystem paths](#filesystem-paths)
- [Network interfaces](#network-interfaces)
- [TLS settings](#tls-settings)
- [REST API settings](#rest-api-settings)
- [S3 gateway settings](#s3-gateway-settings)
- [S3 WebGUI settings](#s3-webgui-settings)
- [Watchdog settings](#watchdog-settings)
- [Logging settings](#logging-settings)
- [Extension settings](#extension-settings)

### Extensions

- [Creating an extension](#creating-an-extension)
- [Registering event handlers](#registering-event-handlers)
- [Enabling and disabling extensions](#enabling-and-disabling-extensions)

## Introduction

**Hidden S3** is a self-hosted, S3-compatible object storage application
designed to protect sensitive data even under circumstances beyond your
control.

A server can be stolen, a hard drive can be lost, or a backup can fall
into the wrong hands. Losing physical control of the infrastructure
should not mean losing control over who can access your data.

The data is always encrypted on disk. To use it, you unlock the storage
with a master password. When you lock the storage again, or when the
application detects that it should no longer be unlocked, the data
becomes unavailable.

> [!IMPORTANT]
> There is no password recovery service and no way to bypass the
> encryption. If you lose both the master password and the `gocryptfs`
> passphrase, the data is lost permanently.

If you want to try the application first, go straight to
[Quick installation](#quick-installation). To understand what happens
behind the scenes, read the next section.

## How it works

The application runs in a single Docker container and combines two
components:

- `gocryptfs` encrypts files and their names before they reach the
  disk.
- `VersityGW` provides the S3 API and a web interface for working with
  buckets and objects.

### Storage states

The storage is always in one of three states.

| State           | What it means                                      | S3 access |
|-----------------|----------------------------------------------------|-----------|
| Not initialized | The storage has not been created yet               | No        |
| Unmounted       | The storage exists, but the data is locked         | No        |
| Mounted         | The data is unlocked and available through S3      | Yes       |

Mounting does not decrypt the whole storage, and unmounting does not
encrypt it again. Files are encrypted and decrypted on the fly, so both
operations are fast regardless of the amount of data.

### Interfaces

All interfaces use HTTPS and share one TLS certificate.

| Interface   | Default address               | Purpose                        | Available       |
|-------------|-------------------------------|--------------------------------|-----------------|
| Service GUI | `https://localhost:8081/`     | Manage the storage in a browser | Always          |
| REST API    | `https://localhost:8081/docs` | Manage the storage from scripts | Always          |
| S3 API      | `https://localhost:9000`      | Read and write data             | When mounted    |
| S3 WebGUI   | `https://localhost:8080`      | Work with data in a browser     | When mounted    |

The Service GUI and the REST API control the storage itself: they create
it, unlock it, and lock it. The S3 API and the S3 WebGUI work with the
data inside it.

### Where the data is stored

Everything important is stored outside the container, so the container
can be deleted and recreated without losing data.

| Location                          | Contents                                          |
|-----------------------------------|---------------------------------------------------|
| `hidden-cipherdir` Docker volume  | Encrypted S3 objects, users, and permissions      |
| `/mnt/hidden/secrets` on the host | Encrypted passphrase and encrypted S3 credentials |
| `hidden-tls` Docker volume        | TLS certificate and unencrypted private key       |

The secrets directory can be located on a USB drive or on a remote
filesystem. Without it, the storage cannot be unlocked, even by someone
who knows the master password.

### Passwords and keys

Three kinds of credentials are used, and it is important not to confuse
them.

| Credential             | What it is for                                       | Who creates it  |
|------------------------|------------------------------------------------------|-----------------|
| Master password        | Unlocks and manages the storage                      | You             |
| `gocryptfs` passphrase | Encrypts the data; needed for emergency recovery     | The application |
| S3 root credentials    | Administrator access to the S3 API and the S3 WebGUI | The application |

They form a chain. The master password decrypts the `gocryptfs`
passphrase, and the passphrase decrypts both the data and the S3 root
credentials. The master password itself is never stored anywhere.

## Project links

- [Official website](https://artabramov.github.io/hidden-s3/) — project
  overview, key features, and architecture.
- [GitHub repository](https://github.com/artabramov/hidden-s3) — source
  code, installation scripts, and documentation.
- [Docker Hub](https://hub.docker.com/r/artabramov/hidden-s3) — prebuilt
  image of the application.
- [Security assessment](./SECURITY.md) — threat model and known
  limitations.
- [GitHub Issues](https://github.com/artabramov/hidden-s3/issues) — bug
  reports, feature requests, and technical questions.

## System requirements

You need a Linux host with an `x86_64` (`amd64`) processor and the
following software. Everything else is included in the Docker image.

| Requirement   | Why it is needed                                | How to check         |
|---------------|-------------------------------------------------|----------------------|
| Docker Engine | Runs the application                            | `docker info`        |
| GNU Make      | Runs the installation and maintenance commands  | `make --version`     |
| FUSE          | Lets `gocryptfs` mount the encrypted filesystem | `ls -l /dev/fuse`    |
| `sudo`        | Prepares the secrets directory on the host      | `sudo -v`            |

Each command should complete without errors. If `docker info` reports
that permission is denied, your user is not allowed to run Docker
commands.

Most Linux distributions support FUSE by default. You do not need to
install `gocryptfs` on the host.

If something is missing, see the installation instructions for
[Docker Engine](https://docs.docker.com/engine/install/) and
[GNU Make](https://www.gnu.org/software/make/). On Debian and Ubuntu,
GNU Make can be installed with `sudo apt install make`.

> [!NOTE]
> Other processor architectures are not supported because the image
> includes a precompiled `VersityGW` package for `amd64`.

## Downloading the source code

Clone the repository and open the project directory:

```sh
git clone https://github.com/artabramov/hidden-s3.git
cd hidden-s3
```

Without Git, download the source code from GitHub using `Code` →
`Download ZIP`, extract the archive, and make the startup script
executable:

```sh
chmod +x entrypoint.sh
```

Run all `make` commands in this guide from the project directory.

> [!NOTE]
> This guide installs from the source code. `make install` builds the
> Docker image locally from the checked-out tree and does not pull from
> [Docker Hub](https://hub.docker.com/r/artabramov/hidden-s3). A prebuilt
> image is published there as `artabramov/hidden-s3:latest`. The Makefile,
> `.env`, and other project files from the repository are still required.

## Quick installation

This is the easiest way to try the application on your own computer. It
uses the default settings, stores the secrets in a local directory, and
creates a self-signed TLS certificate.

**1. Install the application.**

```sh
make install FORCE=1
```

**2. Open the Service GUI** at
[https://localhost:8081/](https://localhost:8081/).

The browser will warn you about the certificate because it is
self-signed. This is expected. Accept the warning to continue.

**3. Initialize the storage.** Enter a master password twice and click
**Initialize storage**. Save the S3 access key and secret key that
appear on the page.

**4. Mount the storage.** Enter the same master password and click
**Mount storage**.

**5. Open the S3 WebGUI** at
[https://localhost:8080](https://localhost:8080) and sign in with the S3
keys from step 3.

The storage is ready to use. Before storing anything important, save the
`gocryptfs` passphrase as described in
[Revealing storage credentials](#revealing-storage-credentials).

### What FORCE=1 does

A regular installation requires external storage for the secrets and
your own TLS certificate. The `FORCE=1` option relaxes both
requirements:

- The secrets directory `/mnt/hidden/secrets` does not have to be a
  separate mounted device. It is created if it does not exist.
- If there is no TLS certificate yet, a self-signed one is generated.

`FORCE=1` never overwrites existing secrets or an existing certificate.

> [!IMPORTANT]
> When the secrets are stored on the same disk as the data, you cannot
> lock the storage by disconnecting a device, and a thief gets both the
> data and the encrypted passphrase. Only the master password protects
> the data in this case. For real use, choose
> [Custom installation](#custom-installation).

## Custom installation

This section describes a typical server installation: the secrets are
stored on a USB drive, the certificate is issued for
`storage.example.com`, and the storage is accessed from other computers.

### Step 1. Connect the storage for secrets

Create a directory and mount the device to it:

```sh
sudo mkdir -p /mnt/hidden/secrets
lsblk -f
sudo mount /dev/sdb1 /mnt/hidden/secrets
```

The `lsblk -f` command lists the available devices. Replace `/dev/sdb1`
with the partition of your drive.

Check the result:

```sh
mountpoint /mnt/hidden/secrets
```

The command should report that the directory is a mountpoint. Otherwise,
the installation will stop with an error.

A remote filesystem can be used in the same way. To use a different
directory, change `VOLUME_SECRETS` as described in
[Filesystem paths](#filesystem-paths).

> [!NOTE]
> A device mounted with the `mount` command is not mounted again after a
> host reboot. Mount it manually each time or add it to `/etc/fstab`.
> Manual mounting is safer: a stolen and restarted server will not have
> access to the secrets.

### Step 2. Prepare the TLS certificate

You need two files in PEM format: a certificate and its private key.
They must meet the following requirements:

- The certificate is valid today and covers the names or addresses that
  clients will use.
- The private key matches the certificate and is not protected with a
  password.
- If the certificate file contains a chain, the server certificate comes
  first.

For Let's Encrypt, these are usually the `fullchain.pem` and
`privkey.pem` files in `/etc/letsencrypt/live/storage.example.com/`.

If you do not have a certificate, you can use a self-signed one. In this
case, add the server name or address to `TLS_HOSTS` in the `.env` file
**before** the installation, and install with `FORCE=1`:

```dotenv
TLS_HOSTS=localhost,127.0.0.1,storage.example.com
```

### Step 3. Edit the configuration

Open the `.env` file in the project directory and replace `localhost`
with the name of your server in these two parameters:

```dotenv
VERSITY_WEBGUI_GATEWAY=https://storage.example.com:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://storage.example.com:8080
```

Without this change, the S3 WebGUI will not work from other computers.
The remaining parameters can be left unchanged. They are described in
the configuration reference, starting with [Dotenv file](#dotenv-file).

### Step 4. Restrict network access

Docker opens ports `8081`, `9000`, and `8080` on all network interfaces
of the host. Allow access only from trusted networks, especially to port
`8081`. There are two reasons:

- Until the storage is initialized, anyone who can open the Service GUI
  can set the master password.
- The number of password attempts is not limited.

> [!WARNING]
> Ports published by Docker can bypass the rules of host firewalls such
> as `ufw`. See
> [Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
> in the Docker documentation, or restrict access on an external
> firewall.

### Step 5. Install

```sh
make install \
    TLS_CERT=/etc/letsencrypt/live/storage.example.com/fullchain.pem \
    TLS_KEY=/etc/letsencrypt/live/storage.example.com/privkey.pem
```

If the command reports that a certificate path is not a file although it
exists, your user cannot read it. This is typical for
`/etc/letsencrypt`. Run the same command with `sudo`.

| Parameter              | Description                                                   |
|------------------------|---------------------------------------------------------------|
| `TLS_CERT` and `TLS_KEY` | Paths to the certificate and its key; always used together  |
| `FORCE=1`              | Relaxed installation, see [What FORCE=1 does](#what-force1-does) |

The certificate is copied to the `hidden-tls` volume. When the original
file is renewed, the copy does not change. See
[Managing TLS certificates](#managing-tls-certificates).

### Installing again

Run `make install` again to apply a new configuration or a new version.
The data, the secrets, and the certificate are preserved, so `TLS_CERT`
and `TLS_KEY` can be omitted. Add `FORCE=1` if the secrets are stored in
a local directory.

The new image and the certificate are checked before the old container is
removed. If something is wrong with them, the running application is not
affected.

> [!IMPORTANT]
> The container is recreated during the installation. Finish active
> transfers and unmount the storage first, then mount it again
> afterwards.

## Verifying the installation

Check that the container is running:

```sh
docker ps --filter name=hidden-s3
```

The status should start with `Up`. If the container is missing or keeps
restarting, look for errors in the logs:

```sh
docker logs hidden-s3
```

Then open the Service GUI at
[https://localhost:8081/](https://localhost:8081/). On a remote server,
replace `localhost` with its name or address. For a new installation,
the page shows the following:

| Line                 | Expected value                  |
|----------------------|---------------------------------|
| Version              | The installed application version |
| Storage initialized  | `No`                            |
| Encrypted filesystem | `Not initialized`               |
| S3 gateway           | `Stopped`                       |
| Watchdog             | `Active` (after about a minute) |

The `STORAGE IS NOT READY` status is normal at this stage. The watchdog
is shown as `Inactive` until its first check, which takes place 60
seconds after the container starts.

## Service GUI

The Service GUI is the main tool for managing the storage. It is
available at [https://localhost:8081/](https://localhost:8081/) whenever
the container is running.

The page consists of three parts:

- **State** shows whether the storage is ready for work. The **Browse**
  button next to it opens the S3 WebGUI.
- **Choose operation** lets you select what to do. The most relevant
  operation is already selected: initialize, mount, or unmount. The
  others are available in the list once the storage is initialized.
- **The status list** shows the details. It is refreshed every five
  seconds.

`STORAGE IS READY` appears only when the storage is initialized and
mounted, the S3 root credentials exist, the S3 gateway is running, and
the watchdog is active. If you mount the storage right after starting
the container, wait for the first watchdog check. An unmounted storage
is always shown as not ready.

Every operation requires the master password. There are no user accounts
and no sessions, so you do not need to sign in or out.

## Storage initialization

Initialization creates a new encrypted storage. It is done once.
Restarting, reinstalling, or upgrading the application does not require
it again.

Open the Service GUI, enter a master password, repeat it, and click
**Initialize storage**. The browser will ask you to confirm the
operation.

The master password must contain:

- from 16 to 1024 characters;
- at least one lowercase letter, one uppercase letter, and one digit.

After initialization, the page shows the **S3 access key** and **S3
secret key**. Save them: you will need them to work with the data. They
disappear when you click **Hide** or leave the page, but you can
[reveal them](#revealing-storage-credentials) again later.

The storage is now created but still locked. Do two more things:

1. [Reveal the credentials](#revealing-storage-credentials) and save the
   `gocryptfs` passphrase in a safe place. With it, you can recover the
   data even if you forget the master password or lose the secrets.
2. [Mount the storage](#mounting-and-unmounting) to start using it.

## Mounting and unmounting

**To unlock the storage,** open the Service GUI, enter the master
password, and click **Mount storage**. The S3 API and the S3 WebGUI
become available.

**To lock the storage,** enter the master password and click **Unmount
storage**. The S3 API and the S3 WebGUI stop working, and the data
becomes unavailable. The container keeps running, so you can mount the
storage again at any time.

Both operations require the secrets directory to be available.

> [!IMPORTANT]
> Finish active uploads and downloads before unmounting. Interrupted
> uploads can remain incomplete.

The storage is never mounted automatically. After every restart of the
container or the host, you need to enter the master password again.

## Automatic unmounting

A background process called the watchdog can lock the storage without
your participation. Once a minute, it checks two conditions:

- the file with the encrypted passphrase is available in the secrets
  directory;
- the application is running.

If either condition is not met, the watchdog stops the S3 gateway and
unmounts the storage. The master password is not required.

This gives you a quick way to lock the storage from the host: unmount
the device that contains the secrets.

```sh
sudo umount /mnt/hidden/secrets
```

The storage will be locked at the next check, that is, within about a
minute. To react faster, reduce the interval in the
[Watchdog settings](#watchdog-settings).

> [!TIP]
> Always run `umount` before removing the device. If you simply pull it
> out, the system may not notice the missing file immediately.

When you connect the device again, the storage stays locked until you
mount it with the master password.

> [!WARNING]
> Automatic unmounting puts confidentiality first and can interrupt
> active transfers. It is not instantaneous, and a process that already
> has a file open may keep access to it for a short time. In an
> emergency, stopping the container with `make stop` is the faster way.

### How the container notices the removed device

The container sees the parent of the secrets directory, `/mnt/hidden` by
default. During the installation, this directory is configured so that
mounting and unmounting on the host is also visible inside the
container. In Linux, this is called shared mount propagation. No manual
configuration is required.

To check it after the installation, run:

```sh
findmnt -o TARGET,PROPAGATION --mountpoint /mnt/hidden
```

The `PROPAGATION` column should contain `shared`. This setting does not
survive a host reboot. Usually this is not a problem, because most
distributions use shared propagation for the whole filesystem. If the
container does not start after a reboot, see
[Troubleshooting](#troubleshooting).

## Changing the master password

In the Service GUI, select **Rotate master password**, enter the current
password, enter the new one twice, and submit the form. The storage can
be mounted or unmounted.

The new password works immediately. The data does not need to be
encrypted again, and active S3 connections are not interrupted. S3 keys,
users, and permissions stay the same.

After changing the password, update the backup of the secrets directory.

> [!IMPORTANT]
> Old copies of the secrets can still be opened with the old password.
> The `gocryptfs` passphrase also stays the same: anyone who has seen it
> can still decrypt a copy of the data.

## Revealing storage credentials

In the Service GUI, select **Reveal credentials** and enter the master
password. The page shows the storage secrets and TLS certificate
details:

- **gocryptfs passphrase** — needed to
  [recover the data](#emergency-recovery-without-hidden-s3) without the
  application;
- **S3 access key** and **S3 secret key** — administrator access to the
  data;
- **TLS self-signed**, **TLS expires in**, and **TLS fingerprint** —
  details of the certificate used by all HTTPS interfaces.

Nothing is changed by this operation. Click **Hide** when you have
finished.

Save the passphrase right after initialization, and keep it separately
from the server and its backups, for example, in a password manager or
on paper in a safe.

> [!IMPORTANT]
> The passphrase and a copy of the encrypted data are enough to read
> everything. The master password is not needed. The passphrase and the
> S3 root credentials cannot be changed without creating a new storage.

## Resetting storage

Resetting deletes everything and returns the storage to the
uninitialized state:

- all buckets, objects, users, and permissions;
- the encrypted passphrase and the S3 root credentials.

The container, its configuration, and the TLS certificate are preserved.

In the Service GUI, select **Reset storage**, enter the master password,
and click the red button. Deleting a large number of files can take some
time.

> [!CAUTION]
> The reset starts immediately, without additional confirmation, and
> cannot be undone. A saved passphrase does not help, because the data
> itself is deleted. Make a [backup](#backing-up-storage) first if you
> may need the data.

After the reset, you can initialize a new storage. It will have a new
passphrase and new S3 keys.

## REST API

Everything you can do in the Service GUI is also available through the
REST API. Use it for scripts and automation.

Interactive documentation is available at
[https://localhost:8081/docs](https://localhost:8081/docs). To try an
operation, expand it, fill in the request body, and click `Execute`.

All paths start with `/api/v1/gocryptfs`.

| Request         | Purpose                      | Successful response       |
|-----------------|------------------------------|---------------------------|
| `GET /health`   | Current state                | `200` and the state       |
| `POST /init`    | Create a new storage         | `200` and S3 credentials  |
| `POST /mount`   | Unlock the storage           | `204`                     |
| `POST /unmount` | Lock the storage             | `204`                     |
| `POST /reveal`  | Show secrets and TLS details | `200` and the secrets     |
| `POST /rotate`  | Change the master password   | `204`                     |
| `POST /reset`   | Delete everything            | `204`                     |

The `health` request needs no password. The `rotate` request accepts two
fields:

```json
{
    "current_master_password": "YourCurrentPassword123",
    "changed_master_password": "YourNewPassword456"
}
```

All other requests accept one:

```json
{
    "master_password": "YourMasterPassword123"
}
```

### Example

To let `curl` trust a self-signed certificate, save a copy of it first:

```sh
docker exec hidden-s3 cat /var/lib/tls/current/cert.pem > ~/hidden-s3.crt
```

Check the state of the storage:

```sh
curl --cacert ~/hidden-s3.crt https://localhost:8081/api/v1/gocryptfs/health
```

Mount the storage. In Bash, the following commands ask for the password
without showing it on the screen or saving it in the command history:

```sh
read -rs MASTER_PASSWORD
printf '{"master_password": "%s"}' "$MASTER_PASSWORD" |
    curl --cacert ~/hidden-s3.crt \
        -H 'Content-Type: application/json' -d @- \
        -w '%{http_code}\n' \
        https://localhost:8081/api/v1/gocryptfs/mount
unset MASTER_PASSWORD
```

If the password contains `"` or `\`, these characters must be escaped as
required by JSON. The `--cacert` option is not needed if the certificate
was issued by a public certificate authority.

### Error codes

| Code  | Meaning                                                               |
|-------|-----------------------------------------------------------------------|
| `401` | The master password is wrong, or the passphrase file is damaged       |
| `422` | The request is invalid, or the new password is too weak               |
| `500` | Internal error; see the [logs](#viewing-logs)                         |
| `502` | The operation conflicts with the current state, for example, the storage is already mounted or initialized |
| `503` | The storage is not initialized, not mounted, or the secrets are unavailable |

Only the `422` response contains a description. The other error
responses have an empty body.

## S3 WebGUI

The S3 WebGUI lets you work with buckets, objects, and users in a
browser. Mount the storage and open
[https://localhost:8080](https://localhost:8080), or click **Browse** in
the Service GUI. Sign in with the S3 access key and secret key.

With a self-signed certificate, signing in can fail because the browser
does not yet trust the S3 API, which uses a different port. Open
[https://localhost:9000](https://localhost:9000) in the same browser,
accept the warning, and try again. An error message in XML format on
that page is normal.

## S3 clients

Any application that supports S3-compatible storage can work with
Hidden S3. Use the following settings:

| Setting          | Value                             |
|------------------|-----------------------------------|
| Endpoint         | `https://localhost:9000`          |
| Region           | `us-east-1`                       |
| Access key       | Your S3 access key                |
| Secret key       | Your S3 secret key                |
| Addressing style | Path-style                        |

Path-style means that the bucket name is part of the path:
`https://localhost:9000/documents/report.pdf`.

For example, to use [AWS CLI](https://aws.amazon.com/cli/), create a
profile and enter your keys and region when asked:

```sh
aws configure --profile hidden
aws configure set s3.addressing_style path --profile hidden
aws configure set ca_bundle ~/hidden-s3.crt --profile hidden
```

The last command is needed only for a self-signed certificate. The
[REST API example](#example) shows how to get the `hidden-s3.crt` file.

Create a bucket, upload a file, and view the result:

```sh
aws --profile hidden --endpoint-url https://localhost:9000 \
    s3 mb s3://documents
aws --profile hidden --endpoint-url https://localhost:9000 \
    s3 cp report.pdf s3://documents/
aws --profile hidden --endpoint-url https://localhost:9000 \
    s3 ls s3://documents/
```

When the storage is unmounted, clients cannot connect. After it is
mounted again, they continue to work with the same settings.

## Managing users and permissions

The S3 root credentials give full access to all data. Do not use them in
everyday work. Create a separate user for each person or application in
the S3 WebGUI.

`VersityGW` supports three roles:

| Role       | Permissions                                                    |
|------------|----------------------------------------------------------------|
| `admin`    | Manages users and has access to all buckets                    |
| `userplus` | Creates buckets and works with the buckets available to them   |
| `user`     | Works only with the buckets available to them                  |

Users and permissions are stored inside the encrypted storage together
with the data. S3 users cannot mount or unmount the storage: this
requires the master password.

For bucket policies and other S3 features, see the
[VersityGW documentation](https://github.com/versity/versitygw/wiki).

## Starting and stopping the container

```sh
make stop
make start
```

Finish active transfers and unmount the storage before stopping the
container. After starting it, mount the storage again.

The container starts automatically after a host reboot, unless you
stopped it yourself. The storage stays locked in any case. If the
secrets are on an external device, mount the device before unlocking the
storage.

## Managing TLS certificates

One certificate is used for all interfaces. It is not related to the
encryption of the data, so replacing it is safe for the storage.

The application does not renew certificates. Use **Reveal credentials**
in the Service GUI, or the `reveal` request, to check how many days
remain until the certificate expires. When fewer than 30 days remain, a
warning is also written to the log each time the container starts.

If the certificate expires, the application keeps working, but browsers
and clients will refuse to connect or will show warnings.

### Replacing the certificate

**1.** Unmount the storage and stop the container:

```sh
make stop
```

**2.** Install a new certificate. The requirements are listed in
[Custom installation](#step-2-prepare-the-tls-certificate). To use your
own certificate, run:

```sh
make tls \
    TLS_CERT=/etc/letsencrypt/live/storage.example.com/fullchain.pem \
    TLS_KEY=/etc/letsencrypt/live/storage.example.com/privkey.pem
```

To generate a new self-signed certificate for 730 days, run the command
without parameters:

```sh
make tls
```

**3.** Start the container and mount the storage:

```sh
make start
```

The new files are checked before the replacement. If they are not
suitable, the previous certificate remains in place.

If you use Let's Encrypt, repeat this procedure after each renewal.
Clients that trusted the old self-signed certificate need to trust the
new one.

### Changing names in a self-signed certificate

The names are taken from `TLS_HOSTS` in the `.env` file, which is built
into the Docker image. After changing this parameter, rebuild the image
before generating the certificate:

```sh
make stop
docker build -t hidden-s3 .
make tls
make start
```

## Monitoring storage health

The Service GUI shows the current state to a person. For monitoring
systems, use the `health` request. It does not require a password:

```text
GET https://localhost:8081/api/v1/gocryptfs/health
```

| Field                  | Meaning                                            | Unmounted | Mounted |
|------------------------|----------------------------------------------------|-----------|---------|
| `version`              | Application version                                | any       | any     |
| `is_cipherdir_created` | The encrypted storage is created                   | `true`    | `true`  |
| `is_cipherdir_mounted` | The storage is unlocked                            | `false`   | `true`  |
| `is_versity_created`   | The files with the S3 root credentials are available | `true`  | `true`  |
| `is_versity_running`   | The S3 gateway is running                          | `false`   | `true`  |
| `is_watchdog_alive`    | The watchdog has run recently                      | `true`    | `true`  |

Before initialization, all boolean fields except `is_watchdog_alive` are
`false`. If the secrets are disconnected, `is_versity_created` is also
`false`.

The response also contains `unix_timestamp` and `timezone_name` for the
current time in the container.

TLS certificate details are not part of `health`. They are returned by
`reveal` after the master password is accepted:

| Field                | Meaning                                                          |
|----------------------|------------------------------------------------------------------|
| `is_tls_self_signed` | The certificate is self-signed                                   |
| `tls_days_remaining` | Whole days until the certificate expires; negative if it has expired |
| `tls_fingerprint`    | SHA-256 fingerprint of the certificate                           |

If the certificate cannot be read, the three TLS fields are `null`.

> [!NOTE]
> The `health` request returns `200 OK` in any state. A monitoring
> system must check the fields, not only the response code.

## Viewing logs

```sh
docker logs hidden-s3                 # all entries
docker logs --tail 100 hidden-s3      # last 100 entries
docker logs --since 30m hidden-s3     # last 30 minutes
docker logs --follow hidden-s3        # in real time, Ctrl+C to exit
```

To show only problems:

```sh
docker logs hidden-s3 2>&1 | grep -E 'WARNING|ERROR|CRITICAL'
```

Useful messages to look for:

| Message                        | Meaning                                            |
|--------------------------------|----------------------------------------------------|
| `passphrase_invalid`           | Someone entered a wrong master password            |
| `watchdog_passphrase_missing`  | The secrets are unavailable; the storage is being locked |
| `watchdog_application_missing` | The application is not running; the storage is being locked |
| `watchdog_unmount_completed`   | The watchdog has locked the storage                |
| `versity_start_failed`         | The S3 gateway did not start                       |
| `tls_certificate_expiring`     | The certificate expires in fewer than 30 days      |
| `extension_loaded`             | An extension has been loaded                       |

Each request to the REST API has an identifier. It is written to the log
as `request_uuid` and returned in the `X-Request-ID` response header. To
find everything related to one request, run:

```sh
docker logs hidden-s3 2>&1 | grep 'request_uuid=<identifier>'
```

An open Service GUI page requests the state every five seconds, and
these requests also appear in the log.

> [!NOTE]
> Docker deletes the logs together with the container, including during
> `make install`. Save them beforehand if you need them.

## Upgrading

An upgrade replaces the container and does not affect the data.

**1.** [Back up](#backing-up-storage) the storage, including the `.env`
file. Leave the storage unmounted.

**2.** Download the new version. If you cloned the repository and changed
the `.env` file, restore its original version first. Your copy is
already in the backup.

```sh
git restore .env
git pull
```

**3.** Transfer your settings from the saved copy to the new `.env`
file. Do not simply replace the file: a new version can add parameters
that are required for the application to start.

```sh
diff ~/hidden-s3-backup/.env .env
```

**4.** Make sure that the secrets are available, and install the new
version:

```sh
make install
```

Add `FORCE=1` if the secrets are stored in a local directory.

**5.** Open the Service GUI and mount the storage with your existing
master password. Do not initialize it again.

Check the [changelog](./CHANGELOG.md) before upgrading to see what has
changed.

## Uninstallation

Unmount the storage, then remove the container:

```sh
make uninstall
```

The data, the secrets, the certificate, and the Docker image are
preserved. To return to work, run `make install` again.

To delete the image as well:

```sh
docker image rm hidden-s3
```

To permanently delete the data and the certificate:

```sh
docker volume rm hidden-cipherdir hidden-tls
```

Delete the files in `/mnt/hidden/secrets` separately.

> [!CAUTION]
> Deleting the `hidden-cipherdir` volume destroys all stored data. It
> cannot be recovered without a backup.

## Troubleshooting

### Installation problems

| Problem | Solution |
|---------|----------|
| `VOLUME_SECRETS is missing or not a mountpoint` | Mount the device with the secrets, or use `FORCE=1` to store them in a local directory |
| `TLS certificate bundle is missing on hidden-tls` | Specify `TLS_CERT` and `TLS_KEY`, or use `FORCE=1` to generate a self-signed certificate |
| `... is not a file` for an existing certificate | Your user cannot read the file; run the command with `sudo` |
| `port is already allocated` | Another application uses the port; see [Network interfaces](#network-interfaces) |

### Startup problems

| Problem | Solution |
|---------|----------|
| The container keeps restarting | Look for the reason in `docker logs hidden-s3`. Common causes are a damaged certificate, a missing parameter in `.env`, or a faulty extension |
| After a host reboot, Docker reports that the path is not a shared or slave mount | Run the two commands below, then `make start` |

```sh
sudo mount --rbind /mnt/hidden /mnt/hidden
sudo mount --make-shared /mnt/hidden
```

If you use another secrets directory, replace `/mnt/hidden` with its
parent.

### Operation problems

| Problem | Solution |
|---------|----------|
| The storage is mounted, but shown as not ready | Wait a minute for the watchdog. Check that the S3 gateway is running and the secrets are available |
| "Required storage infrastructure or secrets are unavailable" | Check that the device with the secrets is mounted on the host |
| "Storage components are in an unexpected state" | Usually the secrets are disconnected. Connect them and wait for the page to refresh; otherwise, check the logs |
| The S3 WebGUI opens, but signing in fails | Accept the certificate of the [S3 API](#s3-webgui). For remote access, check the [S3 WebGUI settings](#s3-webgui-settings) |
| The storage locks itself | The secrets are unavailable; look for `watchdog` in the logs |
| The master password is forgotten | If you saved the passphrase, [recover the data](#emergency-recovery-without-hidden-s3) and upload it to a new storage. Otherwise, the data cannot be recovered |

## Backing up storage

A backup can be made without the master password: the files are copied
in encrypted form. You need two parts, and one is useless without the
other:

- the `hidden-cipherdir` volume with the encrypted data;
- the secrets directory with the encrypted passphrase.

The certificate and the `.env` file are optional, but they make
restoring easier.

**1.** Unmount the storage and stop the container, so that the files do
not change while they are being copied:

```sh
make stop
```

**2.** Create a directory for the backup:

```sh
mkdir -p -m 700 ~/hidden-s3-backup
```

> [!WARNING]
> Do not keep backups in the project directory. Everything in it is
> copied into the Docker image during the installation, including the
> unencrypted TLS key from the backup.

**3.** Copy the encrypted data:

```sh
docker run --rm \
    -v hidden-cipherdir:/source:ro \
    -v ~/hidden-s3-backup:/backup \
    --entrypoint tar \
    hidden-s3 \
    --xattrs --acls -cpf /backup/cipherdir.tar -C /source .
```

The `--xattrs` option is important: S3 metadata is stored in extended
file attributes. If you use another backup tool, make sure that it
preserves them.

**4.** Copy the secrets:

```sh
sudo tar -cpf ~/hidden-s3-backup/secrets.tar -C /mnt/hidden/secrets .
```

**5.** Copy the certificate and the configuration:

```sh
docker run --rm \
    -v hidden-tls:/source:ro \
    -v ~/hidden-s3-backup:/backup \
    --entrypoint tar \
    hidden-s3 \
    -cpf /backup/tls.tar -C /source .
cp .env ~/hidden-s3-backup/.env
```

**6.** Start the container and mount the storage:

```sh
make start
```

Move the backup to another device. It is best to keep `secrets.tar`
separately from `cipherdir.tar`, just as you keep the secrets separately
from the server. The `tls.tar` file contains an unencrypted private key,
so protect it from outsiders.

> [!IMPORTANT]
> A backup of the secrets is opened with the master password that was in
> use when the backup was made. Keep the master password and the
> `gocryptfs` passphrase separately from the backup.

## Restoring storage

You can restore a backup on the same host or on a new one. The
instructions assume that the archives are in `~/hidden-s3-backup`.

**1.** On a new host, check the
[system requirements](#system-requirements) and
[download the source code](#downloading-the-source-code). Use the same
version of the application if possible.

**2.** Make sure that there is no old data. The backup must be restored
to an empty volume and an empty secrets directory. If the application is
already installed on this host, run `make uninstall`, then delete the
old volumes and secrets as described in
[Uninstallation](#uninstallation).

> [!CAUTION]
> Before deleting anything, make sure that the backup is complete and
> can be read, for example, with `tar -tf`.

**3.** Restore the configuration and build the image:

```sh
cp ~/hidden-s3-backup/.env .env
docker build -t hidden-s3 .
```

**4.** Restore the encrypted data. The volume is created automatically:

```sh
docker run --rm \
    -v hidden-cipherdir:/target \
    -v ~/hidden-s3-backup:/backup:ro \
    --entrypoint tar \
    hidden-s3 \
    --xattrs --acls -xpf /backup/cipherdir.tar -C /target
```

**5.** Mount the device for the secrets, or create a local directory,
and restore the secrets:

```sh
sudo mkdir -p /mnt/hidden/secrets
sudo tar -xpf ~/hidden-s3-backup/secrets.tar -C /mnt/hidden/secrets
```

**6.** Restore the certificate. Skip this step if you are going to use a
new one:

```sh
docker run --rm \
    -v hidden-tls:/target \
    -v ~/hidden-s3-backup:/backup:ro \
    --entrypoint tar \
    hidden-s3 \
    -xpf /backup/tls.tar -C /target
```

**7.** Install the application:

```sh
make install
```

Add `FORCE=1` for a local secrets directory, or `TLS_CERT` and `TLS_KEY`
for a new certificate.

**8.** Open the Service GUI. The storage should be shown as initialized
and unmounted. Mount it with the master password that was in use when
the backup was made, and check your data.

## Emergency recovery without Hidden S3

The data is not tied to the application. The encrypted storage is a
regular `gocryptfs` filesystem, and S3 objects are regular files in it.
You can open it on any Linux computer, even if Hidden S3 no longer works
or the master password is lost.

You need two things:

- the contents of the `hidden-cipherdir` volume or its backup;
- the `gocryptfs` passphrase, saved in advance.

The master password is not suitable here. If you do not have the
passphrase but Hidden S3 still works,
[reveal it](#revealing-storage-credentials) now.

**1.** Install `gocryptfs`. On Debian and Ubuntu:

```sh
sudo apt install gocryptfs
```

**2.** Prepare the encrypted data. If you have a backup, extract it:

```sh
sudo mkdir -p /mnt/cipherdir
sudo tar --xattrs --acls -xpf ~/hidden-s3-backup/cipherdir.tar -C /mnt/cipherdir
```

If the original Docker volume is available, stop the container and find
out where the volume is located:

```sh
docker stop hidden-s3
docker volume inspect hidden-cipherdir --format '{{ .Mountpoint }}'
```

Use this path instead of `/mnt/cipherdir` in the next step.

**3.** Mount the data in read-only mode, so that nothing can be damaged:

```sh
sudo mkdir -p /mnt/recovered
sudo gocryptfs -ro /mnt/cipherdir /mnt/recovered
```

Enter the `gocryptfs` passphrase when asked for a password.

**4.** Copy the files you need. Buckets are located in the `data`
directory, one directory per bucket. The `iam` directory contains
service information about users.

```sh
sudo ls -la /mnt/recovered/data
sudo mkdir -p /mnt/export
sudo cp -a /mnt/recovered/data/. /mnt/export/
```

**5.** Lock the data again:

```sh
sudo umount /mnt/recovered
```

> [!WARNING]
> The copied files are no longer encrypted. Store them only on a trusted
> device.

## Dotenv file

All settings are stored in the `.env` file in the project directory. The
default values are suitable for most installations. For remote access,
you usually change only the two parameters listed in
[Custom installation](#step-3-edit-the-configuration).

Write each parameter on a separate line, without spaces around `=`:

```dotenv
VERSITY_PORT=9001
```

The file is copied into the container during the installation. To apply
changes, unmount the storage and run the installation again:

```sh
make install
```

Add `FORCE=1` if the secrets are stored in a local directory.

There is one exception: changing `TLS_HOSTS` does not affect an existing
certificate. See
[Changing names in a self-signed certificate](#changing-names-in-a-self-signed-certificate).

> [!NOTE]
> The running container uses its own copy of the file,
> `/etc/hidden/.env`. You can edit it and restart the container, but
> ports and directories cannot be changed this way, and all changes are
> lost at the next installation.

## Filesystem paths

| Parameter             | Default value             | Description                                 |
|-----------------------|---------------------------|---------------------------------------------|
| `VOLUME_SECRETS`      | `/mnt/hidden/secrets`     | Secrets directory on the host               |
| `INSTALL_SECRETS`     | `/var/lib/hidden/secrets` | Secrets directory inside the container      |
| `INSTALL_CIPHERDIR`   | `/var/lib/cipherdir`      | Encrypted data inside the container         |
| `INSTALL_MOUNTPOINT`  | `/var/lib/mountpoint`     | Decrypted data inside the container         |
| `INSTALL_TLS`         | `/var/lib/tls`            | TLS certificate and key inside the container |
| `INSTALL_SOURCE_CODE` | `/opt/hidden`             | Application code inside the container       |

Only `VOLUME_SECRETS` refers to the host, and usually it is the only one
worth changing. For example, for a drive mounted at `/mnt/usb/secrets`:

```dotenv
VOLUME_SECRETS=/mnt/usb/secrets
```

Two rules apply:

- The last part of the path must be the same as in `INSTALL_SECRETS`,
  that is, `secrets` by default.
- The parent directory, `/mnt/usb` in this example, becomes visible
  inside the container. Use a separate directory that contains nothing
  else.

The decrypted data exists only inside the container and is never
available on the host.

## Network interfaces

| Parameter             | Default value | Description                             |
|-----------------------|---------------|-----------------------------------------|
| `UVICORN_HOST`        | `0.0.0.0`     | Address of the Service GUI and REST API |
| `UVICORN_PORT`        | `8081`        | Port of the Service GUI and REST API    |
| `VERSITY_HOST`        | `0.0.0.0`     | Address of the S3 API                   |
| `VERSITY_PORT`        | `9000`        | Port of the S3 API                      |
| `VERSITY_WEBGUI_HOST` | `0.0.0.0`     | Address of the S3 WebGUI                |
| `VERSITY_WEBGUI_PORT` | `8080`        | Port of the S3 WebGUI                   |

If a port is already in use, choose another one. The same port number is
used inside the container and on the host. When you change the port of
the S3 API or the S3 WebGUI, also change it in the
[S3 WebGUI settings](#s3-webgui-settings).

The addresses apply inside the container. Leave them unchanged,
otherwise the interfaces become unreachable. To limit access from the
network, use a firewall.

> [!NOTE]
> The **Browse** button in the Service GUI always opens port `8080`. If
> you change `VERSITY_WEBGUI_PORT`, open the S3 WebGUI by its address or
> change `data-webgui-port` in `app/ui/index.html` before the
> installation.

## TLS settings

| Parameter   | Default value         | Description                                     |
|-------------|-----------------------|-------------------------------------------------|
| `TLS_HOSTS` | `localhost,127.0.0.1` | Names and addresses in a self-signed certificate |

List all names and IP addresses that clients use to connect, separated
by commas, without `https://` and port numbers:

```dotenv
TLS_HOSTS=localhost,127.0.0.1,storage.example.com,192.168.1.100
```

The parameter is used only when a self-signed certificate is generated.
It has no effect on your own certificates.

## REST API settings

| Parameter              | Default value                                   | Description                             |
|------------------------|-------------------------------------------------|-----------------------------------------|
| `API_PREFIX`           | `/api/v1`                                       | Beginning of all REST API paths         |
| `CORS_ALLOW_ORIGINS`   | `https://localhost:3000,https://127.0.0.1:3000` | Other websites allowed to use the API   |
| `CORS_MAX_AGE_SECONDS` | `86400`                                         | How long browsers remember this permission |

`CORS_ALLOW_ORIGINS` is needed only if you develop your own web
application that calls the REST API from a browser. Specify its address
with the protocol and port, separating several addresses with commas.
Otherwise, leave the value empty:

```dotenv
CORS_ALLOW_ORIGINS=
```

This parameter does not affect the Service GUI and does not protect the
API from scripts and other programs. It is only a rule for browsers.

> [!WARNING]
> The Service GUI expects the `/api/v1` prefix and stops working if you
> change `API_PREFIX`. If you need another prefix, make the same change
> in `data-api-prefix` in `app/ui/index.html` before the installation.

## S3 gateway settings

| Parameter                       | Default value | Description                                 |
|---------------------------------|---------------|---------------------------------------------|
| `VERSITY_START_TIMEOUT_SECONDS` | `5`           | How long to wait for the S3 gateway to start |
| `VERSITY_STOP_TIMEOUT_SECONDS`  | `10`          | How long to wait for it to stop              |
| `VERSITY_POLL_INTERVAL_SECONDS` | `0.1`         | How often to check its state while waiting   |

The S3 gateway starts when the storage is mounted and stops when it is
unmounted. If it does not start in time, the storage is unmounted again
and the operation fails. If it does not stop in time, it is terminated
forcibly.

Increase the timeouts only if the logs contain `versity_start_failed` or
`versity_stop_timeout` on a slow server.

## S3 WebGUI settings

| Parameter                          | Default value            | Description                 |
|------------------------------------|--------------------------|-----------------------------|
| `VERSITY_WEBGUI_GATEWAY`           | `https://localhost:9000` | Address of the S3 API       |
| `VERSITY_WEBGUI_CORS_ALLOW_ORIGIN` | `https://localhost:8080` | Address of the S3 WebGUI    |

The S3 WebGUI runs in your browser and connects to the S3 API directly.
Therefore, both addresses must be written as they are seen from **your
computer**, not from the server:

```dotenv
VERSITY_WEBGUI_GATEWAY=https://storage.example.com:9000
VERSITY_WEBGUI_CORS_ALLOW_ORIGIN=https://storage.example.com:8080
```

Open the S3 WebGUI at exactly the address specified in the second
parameter. For example, if it contains a name, opening the page by IP
address will not work.

## Watchdog settings

| Parameter                   | Default value | Description                                         |
|-----------------------------|---------------|-----------------------------------------------------|
| `WATCHDOG_INTERVAL_SECONDS` | `60`          | Pause between checks                                |
| `WATCHDOG_LIVENESS_SECONDS` | `120`         | Time without checks after which the watchdog is shown as inactive |

To lock the storage faster after the secrets are disconnected, reduce
both values:

```dotenv
WATCHDOG_INTERVAL_SECONDS=10
WATCHDOG_LIVENESS_SECONDS=30
```

The second value must always be greater than the first, with some
reserve. It affects only the displayed status and does not lock the
storage.

## Logging settings

| Parameter    | Default value | Description                 |
|--------------|---------------|-----------------------------|
| `LOG_LEVEL`  | `INFO`        | Which messages are recorded |
| `LOG_FORMAT` | See `.env`    | How a message looks         |

`LOG_LEVEL` accepts `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `CRITICAL`,
from the most detailed to the shortest log. For example, with `WARNING`,
only problems are recorded. Messages from the web server and `VersityGW`
do not depend on these parameters.

`LOG_FORMAT` uses the
[Python logging format](https://docs.python.org/3/library/logging.html#logrecord-attributes).
The additional `request_uuid` field contains the request identifier.

> [!IMPORTANT]
> Passwords are not written to the log, but full request addresses are.
> Never put passwords in a URL.

## Extension settings

| Parameter              | Default value | Description                                       |
|------------------------|---------------|---------------------------------------------------|
| `ENABLED_EXTENSIONS`   | Empty         | Names of enabled extensions, separated by commas  |
| `HOOK_TIMEOUT_SECONDS` | `5`           | Maximum running time of one event handler         |

See [Enabling and disabling extensions](#enabling-and-disabling-extensions).

## Creating an extension

An extension is your own Python code that runs after an operation with
the storage. For example, it can send a notification when the storage is
mounted. You do not need to change the application itself.

> [!WARNING]
> Extensions have full access to the application, including decrypted
> data and passwords in memory. Install only code that you trust.

Each extension is a directory inside `extensions`. The project includes
`example_extension`, a template with empty handlers for all events. Copy
it to create an extension named `notify`:

```sh
cp -r extensions/example_extension extensions/notify
```

The name can contain only letters, digits, and underscores, and cannot
start with a digit.

Replace the contents of `extensions/notify/__init__.py`:

```python
import logging

from app.constants import GOCRYPTFS_MOUNT_COMPLETED
from app.hooks import HookEvent, HookManager

log = logging.getLogger(__name__)


async def storage_mounted(event: HookEvent) -> None:
    log.info("msg=storage_mounted time=%s", event.unix_timestamp)


def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, storage_mounted)
```

This extension writes a message to the log each time the storage is
mounted. It has two parts:

- `storage_mounted()` is an event handler. It does the actual work.
- `register()` connects handlers to events. It is required and runs once
  when the application starts.

If the extension needs additional Python packages, add them to
`requirements.txt`. Then
[enable the extension](#enabling-and-disabling-extensions).

## Registering event handlers

The following events are available in `app.constants`:

| Event                         | When it occurs                       |
|-------------------------------|--------------------------------------|
| `GOCRYPTFS_INIT_COMPLETED`    | The storage has been initialized     |
| `GOCRYPTFS_MOUNT_COMPLETED`   | The storage has been mounted         |
| `GOCRYPTFS_UNMOUNT_COMPLETED` | The storage has been unmounted       |
| `GOCRYPTFS_REVEAL_COMPLETED`  | The credentials have been revealed   |
| `GOCRYPTFS_ROTATE_COMPLETED`  | The master password has been changed |
| `GOCRYPTFS_RESET_COMPLETED`   | The storage has been reset           |

Events occur only after successful operations in the Service GUI or the
REST API. Failed operations and
[automatic unmounting](#automatic-unmounting) do not create events.

A handler receives an object with three attributes:

| Attribute        | Type  | Description                                      |
|------------------|-------|--------------------------------------------------|
| `name`           | `str` | Event name, for example, `gocryptfs_mount:completed` |
| `request_uuid`   | `str` | Request identifier, the same as in the log       |
| `unix_timestamp` | `int` | Event time as a Unix timestamp                   |

Passwords, the passphrase, and S3 keys are never passed to handlers.

One handler can be used for several events, and one event can have
several handlers:

```python
def register(manager: HookManager) -> None:
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, write_audit_log)
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, send_notification)
    manager.on(GOCRYPTFS_UNMOUNT_COMPLETED, send_notification)
```

Keep the following in mind:

- Handlers must be declared with `async def`.
- They run one after another, in the order of registration.
- The user receives a response only after all handlers have finished, so
  slow handlers delay it.
- A handler that runs longer than `HOOK_TIMEOUT_SECONDS` is cancelled.
- An error in a handler is written to the log. It does not cancel the
  operation or stop the other handlers.

## Enabling and disabling extensions

List the extensions in the `.env` file, separated by commas. They are
loaded in the same order:

```dotenv
ENABLED_EXTENSIONS=notify,example_extension
```

Unmount the storage and run the installation to apply the changes:

```sh
make install
```

Add `FORCE=1` if the secrets are stored in a local directory. Repeat
this step each time you change the code of an extension.

Check that the extensions have been loaded:

```sh
docker logs hidden-s3 2>&1 | grep extension_loaded
```

There should be one line for each extension:

```text
msg=extension_loaded module=extensions.notify
```

To disable an extension, remove it from the list and run the
installation again. Its code remains in the project.

If an extension is missing or contains an error, the application does
not start. Find the reason in the logs, or disable the extension.
