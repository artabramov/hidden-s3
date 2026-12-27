# tests/services/test_gocryptfs_reveal.py
# SPDX-License-Identifier: Apache-2.0

import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.constants import GOCRYPTFS_REVEAL_COMPLETED
from app.errors import UnauthorizedError
from app.locks import lock_manager
from app.runtime.tls import TLSError
from app.services.gocryptfs_reveal import gocryptfs_reveal

_PASSWORD = "пароль"
_PASSPHRASE = "секрет"

_TLS_INFO = {
    "is_self_signed": True,
    "subject": "CN=Hidden S3",
    "dns_names": ["localhost"],
    "ip_addresses": ["127.0.0.1"],
    "not_before": 1000,
    "not_after": 2000,
    "days_remaining": 700,
    "sha256_fingerprint": "AA:BB",
}

_TLS_FIELDS = {
    "is_tls_self_signed": True,
    "tls_days_remaining": 700,
    "tls_fingerprint": "AA:BB",
}

_TLS_MISSING = {
    "is_tls_self_signed": None,
    "tls_days_remaining": None,
    "tls_fingerprint": None,
}


def _config():
    config = MagicMock()
    config.GOCRYPTFS_PASSPHRASE_PATH = "/secrets/passphrase"
    config.VERSITY_ACCESS_KEY_PATH = "/secrets/access"
    config.VERSITY_SECRET_KEY_PATH = "/secrets/secret"
    config.INSTALL_TLS = "/tls"
    return config


class TestGocryptfsReveal(unittest.IsolatedAsyncioTestCase):
    def tearDown(self):
        self.assertFalse(lock_manager._lock.locked())

    @contextmanager
    def _patched(self, tls=_TLS_INFO):
        with (
            patch(
                "app.services.gocryptfs_reveal.get_config",
                return_value=_config(),
            ),
            patch(
                "app.services.gocryptfs_reveal.read",
                new=AsyncMock(return_value=b"encrypted"),
            ) as read,
            patch(
                "app.services.gocryptfs_reveal.decrypt_passphrase",
                return_value=_PASSPHRASE.encode("utf-8"),
            ) as decrypt,
            patch(
                "app.services.gocryptfs_reveal.versity_read",
                new=AsyncMock(return_value=("ключ", "secret-key")),
            ) as versity_read,
            patch(
                "app.services.gocryptfs_reveal.hooks",
                new=MagicMock(emit=AsyncMock()),
            ) as hooks,
            patch(
                "app.services.gocryptfs_reveal.tls_info",
                new=AsyncMock(
                    side_effect=tls if isinstance(tls, Exception) else None,
                    return_value=tls,
                ),
            ) as info,
            patch("app.services.gocryptfs_reveal.log") as log,
        ):
            yield SimpleNamespace(
                read=read,
                decrypt=decrypt,
                versity_read=versity_read,
                hooks=hooks,
                info=info,
                log=log,
            )

    async def test_returns_decrypted_secrets(self):
        async def read_credentials(access_path, secret_path, passphrase):
            self.assertTrue(lock_manager._lock.locked())
            return "ключ", "secret-key"

        async def emitted(name):
            self.assertFalse(lock_manager._lock.locked())

        with self._patched() as mocks:
            mocks.versity_read.side_effect = read_credentials
            mocks.hooks.emit.side_effect = emitted
            result = await gocryptfs_reveal(_PASSWORD)

        self.assertEqual(
            result,
            {
                "gocryptfs_passphrase": _PASSPHRASE,
                "versity_access_key": "ключ",
                "versity_secret_key": "secret-key",
                **_TLS_FIELDS,
            },
        )
        mocks.read.assert_awaited_once_with("/secrets/passphrase")
        mocks.decrypt.assert_called_once_with(
            b"encrypted",
            _PASSWORD.encode("utf-8"),
        )
        mocks.versity_read.assert_awaited_once_with(
            "/secrets/access",
            "/secrets/secret",
            _PASSPHRASE,
        )
        mocks.hooks.emit.assert_awaited_once_with(GOCRYPTFS_REVEAL_COMPLETED)
        mocks.info.assert_awaited_once_with("/tls")

    async def test_reports_missing_tls_certificate(self):
        for error in (TLSError("missing"), OSError("io")):
            with self.subTest(error=error):
                with self._patched(tls=error) as mocks:
                    result = await gocryptfs_reveal(_PASSWORD)

                self.assertEqual(
                    {
                        key: result[key]
                        for key in _TLS_MISSING
                    },
                    _TLS_MISSING,
                )
                mocks.log.warning.assert_any_call(
                    "msg=tls_info_failed error=%s",
                    error,
                )
                mocks.info.assert_awaited_once_with("/tls")

    async def test_rejects_invalid_password(self):
        with self._patched() as mocks:
            mocks.decrypt.side_effect = ValueError("bad")
            with self.assertRaises(UnauthorizedError):
                await gocryptfs_reveal(_PASSWORD)

        mocks.log.warning.assert_called_once_with("msg=passphrase_invalid")
        mocks.versity_read.assert_not_awaited()
        mocks.hooks.emit.assert_not_awaited()
        mocks.info.assert_not_awaited()

    async def test_propagates_unexpected_decrypt_error(self):
        with self._patched() as mocks:
            mocks.decrypt.side_effect = OSError("decrypt")
            with self.assertRaises(OSError):
                await gocryptfs_reveal(_PASSWORD)

        mocks.log.warning.assert_not_called()
        mocks.versity_read.assert_not_awaited()
        mocks.info.assert_not_awaited()

    async def test_propagates_credential_decrypt_error(self):
        with self._patched() as mocks:
            mocks.versity_read.side_effect = ValueError("corrupted")
            with self.assertRaises(ValueError):
                await gocryptfs_reveal(_PASSWORD)

        mocks.log.warning.assert_not_called()
        mocks.hooks.emit.assert_not_awaited()
        mocks.info.assert_not_awaited()
