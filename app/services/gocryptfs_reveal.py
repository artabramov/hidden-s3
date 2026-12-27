# app/services/gocryptfs_reveal.py
# SPDX-License-Identifier: Apache-2.0

import asyncio
import logging

from app.config import get_config
from app.constants import GOCRYPTFS_REVEAL_COMPLETED
from app.errors import UnauthorizedError
from app.hooks import hooks
from app.locks import lock_manager
from app.io import read
from app.runtime.tls import TLSError, tls_info
from app.runtime.versity import versity_read
from app.security.encryption import decrypt_passphrase

log = logging.getLogger(__name__)


async def gocryptfs_reveal(master_password: str) -> dict:
    """
    Decrypt the stored gocryptfs passphrase using the provided master
    password, then use it to decrypt the VersityGW root credentials.
    Return the passphrase, access key, secret key, and TLS certificate
    details.
    """
    config = get_config()

    async with lock_manager.lock():
        passphrase_encrypted = await read(config.GOCRYPTFS_PASSPHRASE_PATH)

        try:
            passphrase = await asyncio.to_thread(
                decrypt_passphrase,
                passphrase_encrypted,
                master_password.encode("utf-8"),
            )

        except ValueError:
            log.warning("msg=passphrase_invalid")
            raise UnauthorizedError

        versity_access_key, versity_secret_key = await versity_read(
            config.VERSITY_ACCESS_KEY_PATH,
            config.VERSITY_SECRET_KEY_PATH,
            passphrase.decode("utf-8"),
        )

    await hooks.emit(GOCRYPTFS_REVEAL_COMPLETED)

    is_tls_self_signed = None
    tls_days_remaining = None
    tls_fingerprint = None
    try:
        info = await tls_info(config.INSTALL_TLS)
        is_tls_self_signed = info["is_self_signed"]
        tls_days_remaining = info["days_remaining"]
        tls_fingerprint = info["sha256_fingerprint"]
    except (TLSError, OSError) as error:
        log.warning("msg=tls_info_failed error=%s", error)

    return {
        "gocryptfs_passphrase": passphrase.decode("utf-8"),
        "versity_access_key": versity_access_key,
        "versity_secret_key": versity_secret_key,
        "is_tls_self_signed": is_tls_self_signed,
        "tls_days_remaining": tls_days_remaining,
        "tls_fingerprint": tls_fingerprint,
    }
