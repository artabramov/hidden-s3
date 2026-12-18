# tests/test_constants.py
# SPDX-License-Identifier: Apache-2.0

import unittest

from app import constants


class TestConstants(unittest.TestCase):
    def test_exposes_runtime_contracts(self):
        self.assertEqual(
            constants.HIDDEN_TITLE,
            "Hidden S3 — encrypted self-hosted S3 storage",
        )
        self.assertEqual(constants.GOCRYPTFS_PASSPHRASE_LENGTH, 80)
        self.assertEqual(
            constants.GOCRYPTFS_PASSPHRASE_FILENAME,
            "gocryptfs_passphrase.enc",
        )
        self.assertEqual(
            constants.WATCHDOG_HEARTBEAT_PATH,
            "/tmp/gocryptfs-watchdog.touch",
        )
        self.assertEqual(constants.VERSITY_ACCESS_KEY_LENGTH, 20)
        self.assertEqual(
            constants.VERSITY_ACCESS_KEY_FILENAME,
            "versity_access_key.enc",
        )
        self.assertEqual(constants.VERSITY_SECRET_KEY_LENGTH, 40)
        self.assertEqual(
            constants.VERSITY_SECRET_KEY_FILENAME,
            "versity_secret_key.enc",
        )
        self.assertEqual(constants.VERSITY_DATA_DIRNAME, "data")
        self.assertEqual(constants.VERSITY_IAM_DIRNAME, "iam")
        self.assertEqual(constants.EXTENSIONS_PACKAGE, "extensions")

    def test_exposes_tls_contracts(self):
        self.assertEqual(constants.TLS_CURRENT_DIRNAME, "current")
        self.assertEqual(constants.TLS_SETS_DIRNAME, "sets")
        self.assertEqual(constants.TLS_CERT_FILENAME, "cert.pem")
        self.assertEqual(constants.TLS_KEY_FILENAME, "key.pem")
        self.assertEqual(constants.TLS_VALIDITY_DAYS, 730)
        self.assertEqual(constants.TLS_EXPIRY_WARNING_DAYS, 30)

    def test_exposes_hook_events(self):
        self.assertEqual(
            constants.GOCRYPTFS_INIT_COMPLETED,
            "gocryptfs_init:completed",
        )
        self.assertEqual(
            constants.GOCRYPTFS_MOUNT_COMPLETED,
            "gocryptfs_mount:completed",
        )
        self.assertEqual(
            constants.GOCRYPTFS_UNMOUNT_COMPLETED,
            "gocryptfs_unmount:completed",
        )
        self.assertEqual(
            constants.GOCRYPTFS_REVEAL_COMPLETED,
            "gocryptfs_reveal:completed",
        )
        self.assertEqual(
            constants.GOCRYPTFS_ROTATE_COMPLETED,
            "gocryptfs_rotate:completed",
        )
        self.assertEqual(
            constants.GOCRYPTFS_RESET_COMPLETED,
            "gocryptfs_reset:completed",
        )
