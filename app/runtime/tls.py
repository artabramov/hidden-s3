# app/runtime/tls.py
# SPDX-License-Identifier: Apache-2.0

import argparse
import asyncio
import ipaddress
import logging
import math
import os
import re
import secrets
import ssl
import sys
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.types import (
    PrivateKeyTypes,
)
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.config import get_config
from app.constants import (
    TLS_CERT_FILENAME,
    TLS_CURRENT_DIRNAME,
    TLS_EXPIRY_WARNING_DAYS,
    TLS_KEY_FILENAME,
    TLS_SETS_DIRNAME,
    TLS_VALIDITY_DAYS,
)
from app.io import (
    delete,
    exists,
    isdir,
    isfile,
    islink,
    listdir,
    mkdir,
    read,
    readlink,
    rmdir,
    symlink,
    write,
)
from app.log import init_logging

log = logging.getLogger(__name__)

_COMMON_NAME = "Hidden S3"
_CLOCK_SKEW = timedelta(minutes=5)
_FILE_PERMISSIONS = 0o600
_HOSTNAME_LABEL = r"(?!-)[A-Za-z0-9-]{1,63}(?<!-)"
_HOSTNAME_RE = re.compile(rf"^{_HOSTNAME_LABEL}(\.{_HOSTNAME_LABEL})*$")


class TLSError(Exception):
    """Raised when a TLS certificate bundle is missing or unusable."""


class TLSMissingError(TLSError):
    """Raised when the TLS certificate bundle is missing."""


async def tls_ensure(tls_dir: str) -> None:
    """
    Verify that the TLS directory holds a usable certificate bundle.
    Do not generate or replace certificates. A missing bundle raises
    TLSMissingError. A partial or invalid bundle raises TLSError. An
    expired, not yet valid, or soon expiring certificate is only
    logged as a warning.
    """
    current = os.path.join(tls_dir, TLS_CURRENT_DIRNAME)
    if not await islink(current) and not await exists(current):
        raise TLSMissingError("TLS certificate bundle is missing")

    cert_path, key_path = await _resolve_current(tls_dir)
    certs, _ = _load_bundle(
        await _read_file(cert_path),
        await _read_file(key_path),
    )
    await _check_usable(cert_path, key_path)
    _warn_validity(certs[0])

    log.info(
        "msg=tls_ensure_completed fingerprint=%s days_remaining=%d",
        _fingerprint(certs[0]),
        _days_remaining(certs[0]),
    )


async def tls_generate(tls_dir: str, hostnames: str) -> None:
    """
    Generate a new self-signed certificate and private key and make
    them the current bundle. The previous bundle stays active if the
    generation fails.
    """
    cert = await _install(tls_dir, *_generate_bundle(hostnames))
    log.info("msg=tls_generated fingerprint=%s", _fingerprint(cert))


async def tls_import(tls_dir: str, cert_path: str, key_path: str) -> None:
    """
    Validate the provided certificate chain and private key and make
    them the current bundle. The previous bundle stays active if the
    validation or the replacement fails.
    """
    cert = await _install(
        tls_dir,
        await _read_file(cert_path),
        await _read_file(key_path),
    )
    log.info("msg=tls_imported fingerprint=%s", _fingerprint(cert))


async def tls_info(tls_dir: str) -> dict:
    """
    Return public details of the current server certificate. Raise
    TLSError if the current bundle is missing or incomplete.
    """
    cert_path, _ = await _resolve_current(tls_dir)
    try:
        cert = x509.load_pem_x509_certificates(
            await _read_file(cert_path),
        )[0]
    except ValueError as error:
        raise TLSError(f"invalid certificate file: {error}") from error

    try:
        san = cert.extensions.get_extension_for_class(
            x509.SubjectAlternativeName,
        ).value
        dns_names = san.get_values_for_type(x509.DNSName)
        ip_addresses = [
            str(ip) for ip in san.get_values_for_type(x509.IPAddress)
        ]
    except x509.ExtensionNotFound:
        dns_names, ip_addresses = [], []

    return {
        "is_self_signed": _is_self_signed(cert),
        "subject": cert.subject.rfc4514_string(),
        "dns_names": dns_names,
        "ip_addresses": ip_addresses,
        "not_before": int(cert.not_valid_before_utc.timestamp()),
        "not_after": int(cert.not_valid_after_utc.timestamp()),
        "days_remaining": _days_remaining(cert),
        "sha256_fingerprint": _fingerprint(cert),
    }


async def run_tls_command(argv: list[str]) -> int:
    """
    Run a TLS management command from the command line and return the
    process exit code: 0 on success, 1 on failure, and 2 when ensure
    finds that the certificate bundle is missing.
    """
    parser = argparse.ArgumentParser(prog="python3 -m app.runtime.tls")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "ensure",
        help="verify the current bundle without changing it",
    )
    commands.add_parser(
        "generate",
        help="replace the bundle with a new self-signed one",
    )
    import_parser = commands.add_parser(
        "import",
        help="replace the bundle with the provided certificate and key",
    )
    import_parser.add_argument("cert")
    import_parser.add_argument("key")
    args = parser.parse_args(argv)

    config = get_config()
    try:
        if args.command == "ensure":
            await tls_ensure(config.INSTALL_TLS)
        elif args.command == "generate":
            await tls_generate(config.INSTALL_TLS, config.TLS_HOSTS)
        else:
            await tls_import(config.INSTALL_TLS, args.cert, args.key)
    except (TLSError, OSError) as error:
        log.error("msg=tls_%s_failed error=%s", args.command, error)
        if isinstance(error, TLSMissingError):
            return 2
        return 1

    return 0


async def _install(
    tls_dir: str,
    cert_pem: bytes,
    key_pem: bytes,
) -> x509.Certificate:
    """
    Validate a certificate bundle, write it to a new set directory, and
    switch the current symlink to it. Return the server certificate.
    """
    certs, key = _load_bundle(cert_pem, key_pem)
    _check_validity(certs[0])
    cert_pem, key_pem = _dump_bundle(certs, key)

    sets_dir = await _get_sets_dir(tls_dir, create=True)
    previous = await _get_current_set_name(tls_dir)
    await _remove_orphans(tls_dir, previous)

    name = _new_set_name()
    set_dir = os.path.join(sets_dir, name)
    current = os.path.join(tls_dir, TLS_CURRENT_DIRNAME)
    cert_path = os.path.join(set_dir, TLS_CERT_FILENAME)
    key_path = os.path.join(set_dir, TLS_KEY_FILENAME)

    # The certificate and key are two files, so replacing them one by
    # one is not atomic. The new pair is written to a fresh directory
    # and becomes active with a single rename of the current symlink.
    await mkdir(set_dir)
    try:
        await write(cert_path, cert_pem, permissions=_FILE_PERMISSIONS)
        await write(key_path, key_pem, permissions=_FILE_PERMISSIONS)
        await _check_usable(cert_path, key_path)
        await symlink(os.path.join(TLS_SETS_DIRNAME, name), current)
    except Exception:
        if await _get_current_set_name(tls_dir) != name:
            await _remove_set_entry(set_dir)
        raise

    if previous is not None:
        await _remove_set_entry(os.path.join(sets_dir, previous))

    return certs[0]


async def _resolve_current(tls_dir: str) -> tuple[str, str]:
    """
    Return the certificate and key paths of the current bundle. Raise
    TLSError if the current symlink is invalid, the set directory is
    not a real directory, or a certificate file is missing or is a
    symbolic link. Inside the TLS directory only current may be a
    symbolic link.
    """
    current = os.path.join(tls_dir, TLS_CURRENT_DIRNAME)
    name = await _get_current_set_name(tls_dir)
    if name is None:
        raise TLSError(f"{current} is not a valid bundle symlink")

    sets_dir = await _get_sets_dir(tls_dir)
    set_dir = os.path.join(sets_dir, name)
    await _require_real_directory(set_dir)

    cert_path = os.path.join(set_dir, TLS_CERT_FILENAME)
    key_path = os.path.join(set_dir, TLS_KEY_FILENAME)
    cert_ok = await _is_regular_file(cert_path)
    key_ok = await _is_regular_file(key_path)

    if not cert_ok and not key_ok:
        raise TLSError(
            f"certificate and key are missing or are symbolic links "
            f"in {set_dir}",
        )
    if not cert_ok:
        raise TLSError(
            f"certificate is missing or is a symbolic link: {cert_path}",
        )
    if not key_ok:
        raise TLSError(
            f"private key is missing or is a symbolic link: {key_path}",
        )

    return cert_path, key_path


async def _get_current_set_name(tls_dir: str) -> str | None:
    """
    Return the set directory name the current symlink points to, or
    None if it is not a symlink of the form sets/<name>.
    """
    current = os.path.join(tls_dir, TLS_CURRENT_DIRNAME)
    if not await islink(current):
        return None

    parent, name = os.path.split(await readlink(current))
    if parent != TLS_SETS_DIRNAME or name in ("", ".", ".."):
        return None

    return name


async def _get_sets_dir(tls_dir: str, *, create: bool = False) -> str:
    """
    Return the path of the sets directory. Raise TLSError if the path
    is a symbolic link or exists and is not a directory. If create is
    true, create the directory when it is missing.
    """
    sets_dir = os.path.join(tls_dir, TLS_SETS_DIRNAME)

    if await islink(sets_dir) or await exists(sets_dir):
        await _require_real_directory(sets_dir)
        return sets_dir
    if not create:
        raise TLSError(f"{sets_dir} is missing")

    await mkdir(sets_dir)
    return sets_dir


async def _require_real_directory(path: str) -> None:
    """
    Raise TLSError unless the path is a real directory. Symbolic links
    are rejected even when they point to a directory.
    """
    if await islink(path):
        raise TLSError(
            f"{path} must be a directory, not a symbolic link",
        )
    if not await isdir(path):
        raise TLSError(f"{path} must be a directory")


async def _is_regular_file(path: str) -> bool:
    """
    Return whether the path is a regular file. Symbolic links are
    rejected even when they point to a file.
    """
    return not await islink(path) and await isfile(path)


async def _remove_orphans(tls_dir: str, keep: str | None) -> None:
    """
    Remove leftovers of interrupted installs: every entry of the sets
    directory except the set that is kept. Raise TLSError if the sets
    path is missing or is not a real directory.
    """
    sets_dir = await _get_sets_dir(tls_dir)
    for name in await listdir(sets_dir):
        if name != keep:
            await _remove_set_entry(os.path.join(sets_dir, name))


async def _remove_set_entry(path: str) -> None:
    """
    Remove an entry of the sets directory without following symbolic
    links. A set is a flat directory, so a nested directory raises
    TLSError instead of being traversed.
    """
    if await islink(path) or not await isdir(path):
        await delete(path)
        return

    for name in await listdir(path):
        child = os.path.join(path, name)
        if not await islink(child) and await isdir(child):
            raise TLSError(f"unexpected directory in bundle set: {child}")
        await delete(child)

    await rmdir(path)


def _load_bundle(
    cert_pem: bytes,
    key_pem: bytes,
) -> tuple[list[x509.Certificate], PrivateKeyTypes]:
    """
    Parse a PEM certificate chain and an unencrypted PEM private key
    and check that the key matches the server certificate, which is the
    first one in the chain. Raise TLSError if the bundle is invalid.
    """
    try:
        certs = x509.load_pem_x509_certificates(cert_pem)
    except ValueError as error:
        raise TLSError(f"invalid certificate file: {error}") from error

    try:
        key = serialization.load_pem_private_key(key_pem, password=None)
    except TypeError as error:
        raise TLSError("private key must not be encrypted") from error
    except ValueError as error:
        raise TLSError(f"invalid private key file: {error}") from error

    if _public_key_der(key) != _public_key_der(certs[0]):
        raise TLSError("private key does not match the certificate")

    return certs, key


def _dump_bundle(
    certs: list[x509.Certificate],
    key: PrivateKeyTypes,
) -> tuple[bytes, bytes]:
    """
    Serialize the certificate chain and the private key to PEM, so
    that only the parsed and validated content is stored.
    """
    cert_pem = b"".join(
        cert.public_bytes(serialization.Encoding.PEM) for cert in certs
    )
    key_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return cert_pem, key_pem


def _check_validity(cert: x509.Certificate) -> None:
    """Raise TLSError if the certificate is not valid right now."""
    now = datetime.now(timezone.utc)
    if now < cert.not_valid_before_utc:
        raise TLSError("certificate is not yet valid")
    if now > cert.not_valid_after_utc:
        raise TLSError("certificate has expired")


def _warn_validity(cert: x509.Certificate) -> None:
    """Log a warning if the certificate is invalid or expires soon."""
    try:
        _check_validity(cert)
    except TLSError as error:
        log.warning("msg=tls_certificate_invalid error=%s", error)
        return

    days_remaining = _days_remaining(cert)
    if days_remaining < TLS_EXPIRY_WARNING_DAYS:
        log.warning(
            "msg=tls_certificate_expiring days_remaining=%d",
            days_remaining,
        )


async def _check_usable(cert_path: str, key_path: str) -> None:
    """
    Load the bundle into a TLS server context, the same way the HTTPS
    server does. Raise TLSError if it cannot be loaded.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    try:
        await asyncio.to_thread(context.load_cert_chain, cert_path, key_path)
    except ssl.SSLError as error:
        raise TLSError(f"TLS server cannot load bundle: {error}") from error


def _generate_bundle(hostnames: str) -> tuple[bytes, bytes]:
    """
    Generate an ECDSA P-256 key and a self-signed server certificate
    valid for TLS_VALIDITY_DAYS, with the given hostnames as subject
    alternative names. Return both as PEM.
    """
    names = _parse_hostnames(hostnames)
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, _COMMON_NAME)],
    )
    not_before = datetime.now(timezone.utc) - _CLOCK_SKEW

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_before + timedelta(days=TLS_VALIDITY_DAYS))
        .add_extension(
            x509.SubjectAlternativeName(
                [_to_general_name(name) for name in names],
            ),
            critical=False,
        )
        .add_extension(
            x509.BasicConstraints(ca=False, path_length=None),
            critical=True,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    return _dump_bundle([cert], key)


def _parse_hostnames(value: str) -> list[str]:
    """
    Parse a comma-separated list of DNS names and IP addresses, drop
    empty items and duplicates, and validate each item. Raise TLSError
    if an item is invalid or the list is empty.
    """
    names = []
    for item in value.split(","):
        name = item.strip().lower()
        if not name or name in names:
            continue
        if not _is_ip_address(name) and not (
            len(name) <= 253 and _HOSTNAME_RE.match(name)
        ):
            raise TLSError(f"invalid TLS hostname: {name}")
        names.append(name)

    if not names:
        raise TLSError("TLS_HOSTS is empty")

    return names


def _to_general_name(name: str) -> x509.GeneralName:
    """Convert a hostname or IP address to a SAN entry."""
    if _is_ip_address(name):
        return x509.IPAddress(ipaddress.ip_address(name))
    return x509.DNSName(name)


def _is_ip_address(value: str) -> bool:
    """Return whether the value is an IPv4 or IPv6 address."""
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def _is_self_signed(cert: x509.Certificate) -> bool:
    """
    Return whether the certificate is self-signed: its issuer equals
    its subject and its signature verifies with its own public key.
    """
    if cert.issuer != cert.subject:
        return False
    try:
        cert.verify_directly_issued_by(cert)
    except (InvalidSignature, TypeError, ValueError):
        return False
    return True


def _days_remaining(cert: x509.Certificate) -> int:
    """
    Return the number of whole days until the certificate expires,
    negative once it has expired.
    """
    remaining = cert.not_valid_after_utc - datetime.now(timezone.utc)
    return math.floor(remaining.total_seconds() / 86400)


def _fingerprint(cert: x509.Certificate) -> str:
    """Return the SHA-256 fingerprint as colon-separated hex."""
    return cert.fingerprint(hashes.SHA256()).hex(":").upper()


def _public_key_der(source: x509.Certificate | PrivateKeyTypes) -> bytes:
    """Return the DER-encoded public key of a key or certificate."""
    return source.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def _new_set_name() -> str:
    """Return a unique, time-ordered set directory name."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{timestamp}-{secrets.token_hex(4)}"


async def _read_file(path: str) -> bytes:
    """Read a whole file. Raise TLSError if it cannot be read."""
    try:
        return await read(path)
    except OSError as error:
        raise TLSError(f"cannot read {path}: {error.strerror}") from error


if __name__ == "__main__":
    init_logging()
    raise SystemExit(asyncio.run(run_tls_command(sys.argv[1:])))
