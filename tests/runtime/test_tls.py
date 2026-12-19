# tests/runtime/test_tls.py
# SPDX-License-Identifier: Apache-2.0

import ipaddress
import os
import runpy
import ssl
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app import io as app_io
from app.runtime import tls
from app.runtime.tls import (
    TLSError,
    TLSMissingError,
    _check_usable,
    _generate_bundle,
    _is_self_signed,
    _get_sets_dir,
    _parse_hostnames,
    _remove_set_entry,
    run_tls_command,
    tls_ensure,
    tls_generate,
    tls_import,
    tls_info,
)


def _key():
    return ec.generate_private_key(ec.SECP256R1())


def _name(common_name):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])


def _cert(
    key,
    subject="leaf",
    issuer=None,
    issuer_key=None,
    not_before=None,
    not_after=None,
    hostnames=None,
):
    now = datetime.now(timezone.utc)
    builder = (
        x509.CertificateBuilder()
        .subject_name(_name(subject))
        .issuer_name(_name(issuer or subject))
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before or now - timedelta(hours=1))
        .not_valid_after(not_after or now + timedelta(days=365))
    )
    if hostnames:
        builder = builder.add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName(name) for name in hostnames],
            ),
            critical=False,
        )
    return builder.sign(issuer_key or key, hashes.SHA256())


def _cert_pem(*certs):
    return b"".join(
        cert.public_bytes(serialization.Encoding.PEM) for cert in certs
    )


def _key_pem(key, password=None):
    encryption = (
        serialization.BestAvailableEncryption(password)
        if password
        else serialization.NoEncryption()
    )
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=encryption,
    )


def _write(path, data):
    with open(path, "wb") as file:
        file.write(data)
    return path


def _handshake(cert_path, key_path, cafile, server_hostname):
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(cert_path, key_path)
    client_context = ssl.create_default_context(cafile=cafile)

    client_in, client_out = ssl.MemoryBIO(), ssl.MemoryBIO()
    server_in, server_out = ssl.MemoryBIO(), ssl.MemoryBIO()
    client = client_context.wrap_bio(
        client_in,
        client_out,
        server_hostname=server_hostname,
    )
    server = server_context.wrap_bio(server_in, server_out, server_side=True)

    done = {client: False, server: False}
    for _ in range(10):
        for side in (client, server):
            if not done[side]:
                try:
                    side.do_handshake()
                    done[side] = True
                except ssl.SSLWantReadError:
                    pass
        server_in.write(client_out.read())
        client_in.write(server_out.read())
        if all(done.values()):
            return

    raise AssertionError("TLS handshake did not complete")


class _TLSDirTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tls_dir = os.path.join(self._tmp.name, "tls")
        self.input_dir = os.path.join(self._tmp.name, "input")
        os.mkdir(self.tls_dir)
        os.mkdir(self.input_dir)
        self.current = os.path.join(self.tls_dir, "current")
        self.sets_dir = os.path.join(self.tls_dir, "sets")

    def tearDown(self):
        self._tmp.cleanup()

    def write_input(self, cert_pem, key_pem):
        return (
            _write(os.path.join(self.input_dir, "cert.pem"), cert_pem),
            _write(os.path.join(self.input_dir, "key.pem"), key_pem),
        )

    def write_set(self, cert_pem, key_pem, name="manual"):
        set_dir = os.path.join(self.sets_dir, name)
        os.makedirs(set_dir)
        _write(os.path.join(set_dir, "cert.pem"), cert_pem)
        _write(os.path.join(set_dir, "key.pem"), key_pem)
        os.symlink(os.path.join("sets", name), self.current)

    def current_target(self):
        return os.readlink(self.current)

    def current_cert(self):
        with open(os.path.join(self.current, "cert.pem"), "rb") as file:
            return x509.load_pem_x509_certificates(file.read())

    def current_key_pem(self):
        with open(os.path.join(self.current, "key.pem"), "rb") as file:
            return file.read()


class TestParseHostnames(unittest.TestCase):
    def test_normalizes_and_deduplicates(self):
        self.assertEqual(
            _parse_hostnames(" LocalHost, 127.0.0.1,,localhost, ::1 "),
            ["localhost", "127.0.0.1", "::1"],
        )

    def test_rejects_invalid_hostname(self):
        for value in ("bad_host", "-a.example", "a..example", "a.example."):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TLSError, "invalid TLS hostname"):
                    _parse_hostnames(value)

    def test_rejects_too_long_hostname(self):
        value = ".".join(["a" * 63] * 4)

        with self.assertRaisesRegex(TLSError, "invalid TLS hostname"):
            _parse_hostnames(value)

    def test_rejects_empty_list(self):
        with self.assertRaisesRegex(TLSError, "TLS_HOSTS is empty"):
            _parse_hostnames(" , ")


class TestGenerateBundle(_TLSDirTestCase):
    async def test_generates_self_signed_server_certificate(self):
        cert_pem, key_pem = _generate_bundle("localhost,127.0.0.1")
        [cert] = x509.load_pem_x509_certificates(cert_pem)
        key = serialization.load_pem_private_key(key_pem, password=None)

        self.assertIn(b"-----BEGIN PRIVATE KEY-----", key_pem)
        self.assertIsInstance(key.curve, ec.SECP256R1)
        self.assertEqual(cert.subject, _name("Hidden S3"))
        self.assertTrue(_is_self_signed(cert))
        self.assertEqual(
            cert.not_valid_after_utc - cert.not_valid_before_utc,
            timedelta(days=730),
        )
        self.assertLess(
            cert.not_valid_before_utc,
            datetime.now(timezone.utc),
        )

        san = cert.extensions.get_extension_for_class(
            x509.SubjectAlternativeName,
        ).value
        self.assertEqual(san.get_values_for_type(x509.DNSName), ["localhost"])
        self.assertEqual(
            san.get_values_for_type(x509.IPAddress),
            [ipaddress.ip_address("127.0.0.1")],
        )

        constraints = cert.extensions.get_extension_for_class(
            x509.BasicConstraints,
        )
        self.assertTrue(constraints.critical)
        self.assertFalse(constraints.value.ca)
        self.assertEqual(
            list(
                cert.extensions.get_extension_for_class(
                    x509.ExtendedKeyUsage,
                ).value
            ),
            [ExtendedKeyUsageOID.SERVER_AUTH],
        )

    async def test_client_trusting_certificate_completes_handshake(self):
        cert_path, key_path = self.write_input(
            *_generate_bundle("localhost,127.0.0.1"),
        )

        _handshake(cert_path, key_path, cert_path, "localhost")
        _handshake(cert_path, key_path, cert_path, "127.0.0.1")

        with self.assertRaises(ssl.SSLCertVerificationError):
            _handshake(cert_path, key_path, cert_path, "example.com")


class TestEnsure(_TLSDirTestCase):
    async def test_rejects_when_bundle_is_missing(self):
        with self.assertRaises(TLSMissingError):
            await tls_ensure(self.tls_dir)

        self.assertFalse(os.path.exists(self.current))
        self.assertFalse(os.path.exists(self.sets_dir))

    async def test_keeps_existing_bundle(self):
        await tls_generate(self.tls_dir, "localhost")
        target = self.current_target()

        with patch.object(tls, "log") as log:
            await tls_ensure(self.tls_dir)

        self.assertEqual(self.current_target(), target)
        log.warning.assert_not_called()
        self.assertEqual(
            log.info.call_args.args[0],
            "msg=tls_ensure_completed fingerprint=%s days_remaining=%d",
        )
        self.assertEqual(log.info.call_args.args[2], 729)

    async def test_rejects_current_that_is_not_a_symlink(self):
        os.mkdir(self.current)

        with self.assertRaisesRegex(TLSError, "not a valid bundle symlink"):
            await tls_ensure(self.tls_dir)

    async def test_rejects_symlink_outside_sets(self):
        for target in (self.input_dir, "sets/..", "other/name", "sets/"):
            with self.subTest(target=target):
                os.symlink(target, self.current)
                try:
                    with self.assertRaisesRegex(
                        TLSError,
                        "not a valid bundle symlink",
                    ):
                        await tls_ensure(self.tls_dir)
                finally:
                    os.unlink(self.current)

    async def test_rejects_sets_symbolic_link(self):
        outside = os.path.join(self.input_dir, "outside")
        os.makedirs(outside)
        outside_file = _write(os.path.join(outside, "keep.pem"), b"keep")
        os.symlink(outside, self.sets_dir)

        with self.assertRaisesRegex(TLSError, "not a symbolic link"):
            await tls_generate(self.tls_dir, "localhost")

        self.assertTrue(os.path.islink(self.sets_dir))
        self.assertEqual(os.listdir(outside), ["keep.pem"])
        with open(outside_file, "rb") as file:
            self.assertEqual(file.read(), b"keep")

    async def test_rejects_sets_symbolic_link_when_resolving_current(self):
        # current points at a usable pair behind sets -> outside; resolve
        # must reject sets itself before reading that pair.
        outside = os.path.join(self.input_dir, "outside")
        set_dir = os.path.join(outside, "planted")
        os.makedirs(set_dir)
        outside_file = _write(os.path.join(outside, "keep.pem"), b"keep")
        key = _key()
        _write(os.path.join(set_dir, "cert.pem"), _cert_pem(_cert(key)))
        _write(os.path.join(set_dir, "key.pem"), _key_pem(key))
        os.symlink(outside, self.sets_dir)
        os.symlink(os.path.join("sets", "planted"), self.current)

        with self.assertRaisesRegex(TLSError, "not a symbolic link"):
            await tls_ensure(self.tls_dir)

        self.assertTrue(os.path.islink(self.sets_dir))
        self.assertEqual(
            sorted(os.listdir(outside)),
            ["keep.pem", "planted"],
        )
        with open(outside_file, "rb") as file:
            self.assertEqual(file.read(), b"keep")

    async def test_rejects_sets_that_is_not_a_directory(self):
        _write(self.sets_dir, b"not a directory")

        with self.assertRaisesRegex(TLSError, "must be a directory"):
            await tls_generate(self.tls_dir, "localhost")

        with open(self.sets_dir, "rb") as file:
            self.assertEqual(file.read(), b"not a directory")

    async def test_rejects_missing_sets_directory(self):
        with self.assertRaisesRegex(TLSError, "is missing"):
            await _get_sets_dir(self.tls_dir)

    async def test_rejects_missing_sets_directory_when_resolving_current(
        self,
    ):
        os.symlink("sets/missing", self.current)

        with self.assertRaisesRegex(TLSError, "is missing"):
            await tls_ensure(self.tls_dir)

    async def test_rejects_missing_set_directory(self):
        os.makedirs(self.sets_dir)
        os.symlink("sets/missing", self.current)

        with self.assertRaisesRegex(TLSError, "must be a directory"):
            await tls_ensure(self.tls_dir)

        self.assertEqual(os.listdir(self.sets_dir), [])

    async def test_rejects_bundle_without_both_files(self):
        empty = os.path.join(self.sets_dir, "empty")
        os.makedirs(empty)
        os.symlink(os.path.join("sets", "empty"), self.current)

        with self.assertRaisesRegex(
            TLSError,
            "certificate and key are missing or are symbolic links",
        ):
            await tls_ensure(self.tls_dir)

    async def test_rejects_set_directory_symbolic_link(self):
        outside = os.path.join(self.input_dir, "outside")
        os.makedirs(outside)
        outside_file = _write(os.path.join(outside, "keep.pem"), b"keep")
        key = _key()
        _write(os.path.join(outside, "cert.pem"), _cert_pem(_cert(key)))
        _write(os.path.join(outside, "key.pem"), _key_pem(key))
        os.makedirs(self.sets_dir)
        os.symlink(outside, os.path.join(self.sets_dir, "planted"))
        os.symlink(os.path.join("sets", "planted"), self.current)

        with self.assertRaisesRegex(TLSError, "not a symbolic link"):
            await tls_ensure(self.tls_dir)

        self.assertEqual(
            sorted(os.listdir(outside)),
            ["cert.pem", "keep.pem", "key.pem"],
        )
        with open(outside_file, "rb") as file:
            self.assertEqual(file.read(), b"keep")

    async def test_rejects_certificate_or_key_symbolic_link(self):
        await tls_generate(self.tls_dir, "localhost")
        set_dir = os.path.join(self.tls_dir, self.current_target())
        outside = os.path.join(self.input_dir, "outside.pem")
        _write(outside, b"keep")

        for filename, message in (
            ("cert.pem", "certificate is missing or is a symbolic link"),
            ("key.pem", "private key is missing or is a symbolic link"),
        ):
            with self.subTest(filename=filename):
                path = os.path.join(set_dir, filename)
                backup = path + ".bak"
                os.rename(path, backup)
                os.symlink(outside, path)
                try:
                    with self.assertRaisesRegex(TLSError, message):
                        await tls_ensure(self.tls_dir)
                finally:
                    os.unlink(path)
                    os.rename(backup, path)

        with open(outside, "rb") as file:
            self.assertEqual(file.read(), b"keep")

    async def test_rejects_bundle_without_one_file(self):
        await tls_generate(self.tls_dir, "localhost")
        set_dir = os.path.join(self.tls_dir, self.current_target())
        cert_path = os.path.join(set_dir, "cert.pem")
        key_path = os.path.join(set_dir, "key.pem")

        os.rename(cert_path, cert_path + ".bak")
        with self.assertRaisesRegex(
            TLSError,
            "certificate is missing or is a symbolic link",
        ):
            await tls_ensure(self.tls_dir)
        os.rename(cert_path + ".bak", cert_path)

        os.unlink(key_path)
        with self.assertRaisesRegex(
            TLSError,
            "private key is missing or is a symbolic link",
        ):
            await tls_ensure(self.tls_dir)

    async def test_rejects_invalid_bundle(self):
        key = _key()
        self.write_set(_cert_pem(_cert(_key())), _key_pem(key))

        with self.assertRaisesRegex(TLSError, "does not match"):
            await tls_ensure(self.tls_dir)

    async def test_warns_when_certificate_expires_soon(self):
        key = _key()
        not_after = datetime.now(timezone.utc) + timedelta(days=10)
        self.write_set(
            _cert_pem(_cert(key, not_after=not_after)),
            _key_pem(key),
        )

        with patch.object(tls, "log") as log:
            await tls_ensure(self.tls_dir)

        log.warning.assert_called_once_with(
            "msg=tls_certificate_expiring days_remaining=%d",
            9,
        )

    async def test_warns_and_starts_when_certificate_is_not_valid_now(self):
        now = datetime.now(timezone.utc)
        cases = {
            "certificate has expired": {
                "not_before": now - timedelta(days=10),
                "not_after": now - timedelta(days=1),
            },
            "certificate is not yet valid": {
                "not_before": now + timedelta(days=1),
                "not_after": now + timedelta(days=10),
            },
        }
        for message, dates in cases.items():
            with self.subTest(message=message):
                key = _key()
                self.write_set(
                    _cert_pem(_cert(key, **dates)),
                    _key_pem(key),
                    name=message.replace(" ", "-"),
                )
                try:
                    with patch.object(tls, "log") as log:
                        await tls_ensure(self.tls_dir)
                finally:
                    os.unlink(self.current)

                log.warning.assert_called_once()
                call = log.warning.call_args.args
                self.assertEqual(
                    call[0],
                    "msg=tls_certificate_invalid error=%s",
                )
                self.assertEqual(str(call[1]), message)


class TestImport(_TLSDirTestCase):
    async def test_replaces_bundle_and_removes_previous_set(self):
        await tls_generate(self.tls_dir, "localhost")
        previous = self.current_target()
        key = _key()
        cert = _cert(key, hostnames=["s3.example"])
        cert_path, key_path = self.write_input(
            b"subject=leaf\n" + _cert_pem(cert),
            _key_pem(key),
        )

        with patch.object(tls, "log") as log:
            await tls_import(self.tls_dir, cert_path, key_path)

        self.assertNotEqual(self.current_target(), previous)
        self.assertEqual(
            os.listdir(self.sets_dir),
            [os.path.basename(self.current_target())],
        )
        self.assertEqual(self.current_cert(), [cert])
        self.assertTrue(
            self.current_key_pem().startswith(b"-----BEGIN PRIVATE KEY"),
        )
        log.info.assert_called_once_with(
            "msg=tls_imported fingerprint=%s",
            cert.fingerprint(hashes.SHA256()).hex(":").upper(),
        )

    async def test_imports_certificate_chain(self):
        ca_key, key = _key(), _key()
        ca = _cert(ca_key, subject="ca")
        leaf = _cert(key, issuer="ca", issuer_key=ca_key)
        cert_path, key_path = self.write_input(
            _cert_pem(leaf, ca),
            _key_pem(key),
        )

        await tls_import(self.tls_dir, cert_path, key_path)

        self.assertEqual(self.current_cert(), [leaf, ca])

    async def test_imports_from_symbolic_link_sources(self):
        cert_path, key_path = self.write_input(*_generate_bundle("a.test"))
        linked_cert = os.path.join(self.input_dir, "live.pem")
        linked_key = os.path.join(self.input_dir, "live.key")
        os.symlink(cert_path, linked_cert)
        os.symlink(key_path, linked_key)

        await tls_import(self.tls_dir, linked_cert, linked_key)

        set_dir = os.path.join(self.tls_dir, self.current_target())
        stored_cert = os.path.join(set_dir, "cert.pem")
        stored_key = os.path.join(set_dir, "key.pem")
        self.assertFalse(os.path.islink(stored_cert))
        self.assertFalse(os.path.islink(stored_key))
        self.assertEqual(
            (await tls_info(self.tls_dir))["dns_names"],
            ["a.test"],
        )

    async def test_keeps_previous_bundle_when_validation_fails(self):
        key = _key()
        valid_cert = _cert(key)
        now = datetime.now(timezone.utc)
        cases = {
            "invalid certificate file": (b"garbage", _key_pem(key)),
            "invalid private key file": (
                _cert_pem(valid_cert),
                b"garbage",
            ),
            "must not be encrypted": (
                _cert_pem(valid_cert),
                _key_pem(key, password=b"secret"),
            ),
            "does not match": (
                _cert_pem(_cert(_key())),
                _key_pem(key),
            ),
            "has expired": (
                _cert_pem(
                    _cert(
                        key,
                        not_before=now - timedelta(days=10),
                        not_after=now - timedelta(days=1),
                    ),
                ),
                _key_pem(key),
            ),
            "not yet valid": (
                _cert_pem(_cert(key, not_before=now + timedelta(days=1))),
                _key_pem(key),
            ),
        }
        await tls_generate(self.tls_dir, "localhost")
        previous = self.current_target()

        for message, (cert_pem, key_pem) in cases.items():
            with self.subTest(message=message):
                cert_path, key_path = self.write_input(cert_pem, key_pem)

                with self.assertRaisesRegex(TLSError, message):
                    await tls_import(self.tls_dir, cert_path, key_path)

                self.assertEqual(self.current_target(), previous)
                self.assertEqual(
                    os.listdir(self.sets_dir),
                    [os.path.basename(previous)],
                )

    async def test_rejects_unreadable_file(self):
        with self.assertRaisesRegex(TLSError, "cannot read"):
            await tls_import(
                self.tls_dir,
                "/nonexistent/cert.pem",
                "key.pem",
            )

    async def test_keeps_previous_bundle_when_server_cannot_load_it(self):
        await tls_generate(self.tls_dir, "localhost")
        previous = self.current_target()
        cert_path, key_path = self.write_input(*_generate_bundle("a.test"))

        with patch.object(
            tls,
            "_check_usable",
            side_effect=TLSError("TLS server cannot load bundle"),
        ):
            with self.assertRaisesRegex(TLSError, "cannot load bundle"):
                await tls_import(self.tls_dir, cert_path, key_path)

        self.assertEqual(self.current_target(), previous)
        self.assertEqual(
            os.listdir(self.sets_dir),
            [os.path.basename(previous)],
        )

    async def test_keeps_previous_bundle_when_switch_fails(self):
        await tls_generate(self.tls_dir, "localhost")
        previous = self.current_target()
        cert_path, key_path = self.write_input(*_generate_bundle("a.test"))
        written = []

        async def fail_switch(target, destination):
            set_dir = os.path.join(self.tls_dir, target)
            written.extend(sorted(os.listdir(set_dir)))
            raise OSError("boom")

        with patch.object(tls, "symlink", side_effect=fail_switch):
            with self.assertRaisesRegex(OSError, "boom"):
                await tls_import(self.tls_dir, cert_path, key_path)

        self.assertEqual(written, ["cert.pem", "key.pem"])
        self.assertEqual(self.current_target(), previous)
        self.assertEqual(
            sorted(os.listdir(self.tls_dir)),
            ["current", "sets"],
        )
        self.assertEqual(
            os.listdir(self.sets_dir),
            [os.path.basename(previous)],
        )

    async def test_keeps_new_bundle_when_sync_after_switch_fails(self):
        await tls_generate(self.tls_dir, "localhost")
        cert_path, key_path = self.write_input(*_generate_bundle("a.test"))
        fsync_dir = app_io._fsync_dir

        async def failing_fsync_dir(path):
            if path == self.tls_dir:
                raise OSError("fsync")
            await fsync_dir(path)

        with patch("app.io._fsync_dir", side_effect=failing_fsync_dir):
            with self.assertRaisesRegex(OSError, "fsync"):
                await tls_import(self.tls_dir, cert_path, key_path)

        self.assertEqual(
            (await tls_info(self.tls_dir))["dns_names"],
            ["a.test"],
        )

    async def test_replaces_stale_temporary_symlink(self):
        await tls_generate(self.tls_dir, "localhost")
        stale = os.path.join(self.tls_dir, ".current.tmp")
        os.symlink(self.input_dir, stale)

        await tls_generate(self.tls_dir, "a.test")

        self.assertFalse(os.path.lexists(stale))
        self.assertEqual(
            (await tls_info(self.tls_dir))["dns_names"],
            ["a.test"],
        )

    async def test_replaces_broken_bundle(self):
        os.symlink("sets/missing", self.current)
        cert_path, key_path = self.write_input(*_generate_bundle("a.test"))

        await tls_import(self.tls_dir, cert_path, key_path)

        self.assertEqual(
            os.listdir(self.sets_dir),
            [os.path.basename(self.current_target())],
        )


class TestGenerate(_TLSDirTestCase):

    async def test_removes_leftovers_of_interrupted_installs(self):
        await tls_generate(self.tls_dir, "localhost")
        target = self.current_target()
        orphan = os.path.join(self.sets_dir, "orphan")
        os.makedirs(orphan)
        _write(os.path.join(orphan, "cert.pem"), b"")
        _write(os.path.join(self.sets_dir, "stray"), b"")

        await tls_generate(self.tls_dir, "other.example")

        self.assertEqual(
            os.listdir(self.sets_dir),
            [os.path.basename(self.current_target())],
        )
        self.assertNotEqual(
            os.path.basename(target),
            os.path.basename(self.current_target()),
        )

    async def test_replaces_bundle_with_new_self_signed_one(self):
        await tls_generate(self.tls_dir, "localhost")
        previous = self.current_cert()

        with patch.object(tls, "log") as log:
            await tls_generate(self.tls_dir, "s3.example")

        [cert] = self.current_cert()
        self.assertNotEqual([cert], previous)
        self.assertEqual(
            (await tls_info(self.tls_dir))["dns_names"],
            ["s3.example"],
        )
        log.info.assert_called_once_with(
            "msg=tls_generated fingerprint=%s",
            cert.fingerprint(hashes.SHA256()).hex(":").upper(),
        )

    async def test_keeps_previous_bundle_when_hostnames_are_invalid(self):
        await tls_generate(self.tls_dir, "localhost")
        previous = self.current_target()

        with self.assertRaisesRegex(TLSError, "invalid TLS hostname"):
            await tls_generate(self.tls_dir, "bad_host")

        self.assertEqual(self.current_target(), previous)


class TestCheckUsable(_TLSDirTestCase):
    async def test_rejects_bundle_that_server_cannot_load(self):
        cert_path, key_path = self.write_input(
            _cert_pem(_cert(_key())),
            _key_pem(_key()),
        )

        with self.assertRaisesRegex(TLSError, "cannot load bundle"):
            await _check_usable(cert_path, key_path)


class TestRemoveSetEntry(_TLSDirTestCase):
    def setUp(self):
        super().setUp()
        self.outside = os.path.join(self.input_dir, "outside")
        os.mkdir(self.outside)
        self.outside_file = _write(
            os.path.join(self.outside, "keep.pem"),
            b"keep",
        )
        os.mkdir(self.sets_dir)

    async def test_removes_symlink_without_following_it(self):
        link = os.path.join(self.sets_dir, "link")
        os.symlink(self.outside, link)

        await _remove_set_entry(link)

        self.assertFalse(os.path.lexists(link))
        self.assertTrue(os.path.isfile(self.outside_file))

    async def test_removes_set_with_symlinks_inside(self):
        set_dir = os.path.join(self.sets_dir, "set")
        os.mkdir(set_dir)
        _write(os.path.join(set_dir, "cert.pem"), b"")
        os.symlink(self.outside, os.path.join(set_dir, "dir-link"))
        os.symlink(self.outside_file, os.path.join(set_dir, "key.pem"))

        await _remove_set_entry(set_dir)

        self.assertFalse(os.path.lexists(set_dir))
        self.assertTrue(os.path.isfile(self.outside_file))

    async def test_rejects_nested_directory(self):
        set_dir = os.path.join(self.sets_dir, "set")
        os.makedirs(os.path.join(set_dir, "nested"))

        with self.assertRaisesRegex(TLSError, "unexpected directory"):
            await _remove_set_entry(set_dir)

        self.assertTrue(os.path.isdir(os.path.join(set_dir, "nested")))


class TestInfo(_TLSDirTestCase):
    async def test_describes_generated_certificate(self):
        await tls_generate(self.tls_dir, "localhost,127.0.0.1")
        [cert] = self.current_cert()

        info = await tls_info(self.tls_dir)

        self.assertEqual(info, {
            "is_self_signed": True,
            "subject": "CN=Hidden S3",
            "dns_names": ["localhost"],
            "ip_addresses": ["127.0.0.1"],
            "not_before": int(cert.not_valid_before_utc.timestamp()),
            "not_after": int(cert.not_valid_after_utc.timestamp()),
            "days_remaining": 729,
            "sha256_fingerprint": (
                cert.fingerprint(hashes.SHA256()).hex(":").upper()
            ),
        })
        self.assertRegex(
            info["sha256_fingerprint"],
            r"^[0-9A-F]{2}(:[0-9A-F]{2}){31}$",
        )

    async def test_describes_ca_issued_certificate_without_san(self):
        ca_key, key = _key(), _key()
        now = datetime.now(timezone.utc)
        leaf = _cert(
            key,
            issuer="ca",
            issuer_key=ca_key,
            not_before=now - timedelta(days=10),
            not_after=now - timedelta(hours=1),
        )
        self.write_set(_cert_pem(leaf, _cert(ca_key, subject="ca")), b"")

        info = await tls_info(self.tls_dir)

        self.assertFalse(info["is_self_signed"])
        self.assertEqual(info["subject"], "CN=leaf")
        self.assertEqual(info["dns_names"], [])
        self.assertEqual(info["ip_addresses"], [])
        self.assertEqual(info["days_remaining"], -1)

    async def test_rejects_invalid_certificate_file(self):
        self.write_set(b"garbage", b"")

        with self.assertRaisesRegex(TLSError, "invalid certificate file"):
            await tls_info(self.tls_dir)

    async def test_rejects_missing_bundle(self):
        with self.assertRaisesRegex(TLSError, "not a valid bundle symlink"):
            await tls_info(self.tls_dir)


class TestIsSelfSigned(unittest.TestCase):
    def test_requires_issuer_equal_to_subject(self):
        ca_key = _key()
        cert = _cert(_key(), issuer="ca", issuer_key=ca_key)

        self.assertFalse(_is_self_signed(cert))

    def test_requires_valid_own_signature(self):
        cert = _cert(_key(), issuer_key=_key())

        self.assertEqual(cert.issuer, cert.subject)
        self.assertFalse(_is_self_signed(cert))


class TestRunTlsCommand(unittest.IsolatedAsyncioTestCase):
    async def _run(self, argv, **overrides):
        config = SimpleNamespace(INSTALL_TLS="/tls", TLS_HOSTS="h")
        mocks = {
            "tls_ensure": AsyncMock(),
            "tls_generate": AsyncMock(),
            "tls_import": AsyncMock(),
            **overrides,
        }
        self.addCleanup(patch.stopall)
        patch.object(tls, "get_config", return_value=config).start()
        for name, mock in mocks.items():
            patch.object(tls, name, new=mock).start()
        log = patch.object(tls, "log").start()

        return await run_tls_command(argv), mocks, log

    async def test_dispatches_commands(self):
        code, mocks, _ = await self._run(["ensure"])
        self.assertEqual(code, 0)
        mocks["tls_ensure"].assert_awaited_once_with("/tls")

        code, mocks, _ = await self._run(["generate"])
        self.assertEqual(code, 0)
        mocks["tls_generate"].assert_awaited_once_with("/tls", "h")

        code, mocks, _ = await self._run(["import", "c.pem", "k.pem"])
        self.assertEqual(code, 0)
        mocks["tls_import"].assert_awaited_once_with(
            "/tls",
            "c.pem",
            "k.pem",
        )

    async def test_reports_failures(self):
        for error in (TLSError("bad bundle"), OSError("disk full")):
            with self.subTest(error=error):
                code, _, log = await self._run(
                    ["generate"],
                    tls_generate=AsyncMock(side_effect=error),
                )

                self.assertEqual(code, 1)
                log.error.assert_called_once_with(
                    "msg=tls_%s_failed error=%s",
                    "generate",
                    error,
                )

    async def test_reports_missing_bundle_with_exit_code_2(self):
        error = TLSMissingError("TLS certificate bundle is missing")
        code, _, log = await self._run(
            ["ensure"],
            tls_ensure=AsyncMock(side_effect=error),
        )

        self.assertEqual(code, 2)
        log.error.assert_called_once_with(
            "msg=tls_%s_failed error=%s",
            "ensure",
            error,
        )

    async def test_reports_invalid_bundle_with_exit_code_1(self):
        error = TLSError("private key does not match the certificate")
        code, _, log = await self._run(
            ["ensure"],
            tls_ensure=AsyncMock(side_effect=error),
        )

        self.assertEqual(code, 1)
        log.error.assert_called_once_with(
            "msg=tls_%s_failed error=%s",
            "ensure",
            error,
        )

    async def test_rejects_unknown_command(self):
        with patch("sys.stderr"):
            with self.assertRaises(SystemExit) as raised:
                await self._run(["renew"])

        self.assertEqual(raised.exception.code, 2)


class TestTlsMain(unittest.TestCase):
    def test_runs_command_and_exits(self):
        def finish(coro):
            try:
                self.assertEqual(coro.cr_code.co_name, "run_tls_command")
            finally:
                coro.close()
            return 1

        with (
            patch("app.log.init_logging") as init_logging,
            patch("asyncio.run", side_effect=finish) as run,
            patch("sys.argv", ["tls", "ensure"]),
        ):
            with self.assertRaises(SystemExit) as raised:
                runpy.run_path(tls.__file__, run_name="__main__")

        self.assertEqual(raised.exception.code, 1)
        init_logging.assert_called_once_with()
        run.assert_called_once()
