# tests/test_hooks.py
# SPDX-License-Identifier: Apache-2.0

import asyncio
import dataclasses
import functools
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

from app.constants import (
    GOCRYPTFS_INIT_COMPLETED,
    GOCRYPTFS_MOUNT_COMPLETED,
    GOCRYPTFS_RESET_COMPLETED,
    GOCRYPTFS_REVEAL_COMPLETED,
    GOCRYPTFS_ROTATE_COMPLETED,
    GOCRYPTFS_UNMOUNT_COMPLETED,
)
from app.context import reset_context, set_context_var
from app.hooks import HOOK_EVENTS, HookEvent, HookManager, hooks


def _config(enabled_extensions="", timeout=1.0):
    config = MagicMock()
    config.ENABLED_EXTENSIONS = enabled_extensions
    config.HOOK_TIMEOUT_SECONDS = timeout
    return config


async def _first(event):
    pass


async def _second(event):
    pass


class TestHookEvents(unittest.TestCase):
    def test_allows_management_events(self):
        self.assertEqual(
            HOOK_EVENTS,
            {
                GOCRYPTFS_INIT_COMPLETED,
                GOCRYPTFS_MOUNT_COMPLETED,
                GOCRYPTFS_UNMOUNT_COMPLETED,
                GOCRYPTFS_REVEAL_COMPLETED,
                GOCRYPTFS_ROTATE_COMPLETED,
                GOCRYPTFS_RESET_COMPLETED,
            },
        )

    def test_event_is_immutable(self):
        event = HookEvent(
            name=GOCRYPTFS_MOUNT_COMPLETED,
            request_uuid="request",
            unix_timestamp=1,
        )

        with self.assertRaises(dataclasses.FrozenInstanceError):
            event.name = GOCRYPTFS_RESET_COMPLETED

    def test_exposes_process_wide_manager(self):
        self.assertIsInstance(hooks, HookManager)


class TestHookRegistration(unittest.TestCase):
    def test_registers_hooks_in_order(self):
        manager = HookManager()

        manager.on(GOCRYPTFS_MOUNT_COMPLETED, _first)
        manager.on(GOCRYPTFS_MOUNT_COMPLETED, _second)

        self.assertEqual(
            manager._hooks[GOCRYPTFS_MOUNT_COMPLETED],
            [_first, _second],
        )

    def test_rejects_unknown_event(self):
        manager = HookManager()

        with self.assertRaises(ValueError):
            manager.on("gocryptfs_health:completed", _first)

        self.assertEqual(dict(manager._hooks), {})

    def test_rejects_sync_hook(self):
        manager = HookManager()

        with self.assertRaises(TypeError):
            manager.on(GOCRYPTFS_MOUNT_COMPLETED, lambda event: None)

        self.assertEqual(dict(manager._hooks), {})


class TestHookEmit(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        reset_context()

    def tearDown(self):
        reset_context()

    @contextmanager
    def _patched(self, timeout=1.0):
        with (
            patch(
                "app.hooks.get_config",
                return_value=_config(timeout=timeout),
            ) as get_config,
            patch("app.hooks.time.time", return_value=1700000000.9),
            patch("app.hooks.log") as log,
        ):
            yield SimpleNamespace(get_config=get_config, log=log)

    async def test_passes_event_metadata_to_hooks_in_order(self):
        manager = HookManager()
        received = []

        async def first(event):
            received.append(("first", event))

        async def second(event):
            received.append(("second", event))

        manager.on(GOCRYPTFS_MOUNT_COMPLETED, first)
        manager.on(GOCRYPTFS_MOUNT_COMPLETED, second)
        set_context_var("request_uuid", "request-1")

        with self._patched() as mocks:
            await manager.emit(GOCRYPTFS_MOUNT_COMPLETED)

        event = HookEvent(
            name=GOCRYPTFS_MOUNT_COMPLETED,
            request_uuid="request-1",
            unix_timestamp=1700000000,
        )
        self.assertEqual(received, [("first", event), ("second", event)])
        mocks.log.warning.assert_not_called()
        mocks.log.exception.assert_not_called()

    async def test_uses_placeholder_without_request_context(self):
        manager = HookManager()
        received = []

        async def hook(event):
            received.append(event.request_uuid)

        manager.on(GOCRYPTFS_RESET_COMPLETED, hook)

        with self._patched():
            await manager.emit(GOCRYPTFS_RESET_COMPLETED)

        self.assertEqual(received, ["-"])

    async def test_skips_config_without_hooks(self):
        manager = HookManager()
        manager.on(GOCRYPTFS_MOUNT_COMPLETED, _first)

        with self._patched() as mocks:
            await manager.emit(GOCRYPTFS_UNMOUNT_COMPLETED)

        mocks.get_config.assert_not_called()

    async def test_rejects_unknown_event(self):
        manager = HookManager()

        with self._patched() as mocks:
            with self.assertRaises(ValueError):
                await manager.emit("gocryptfs_health:completed")

        mocks.get_config.assert_not_called()

    async def test_logs_failed_hook_and_continues(self):
        manager = HookManager()
        received = []

        async def failing(event):
            raise RuntimeError("hook")

        async def following(event):
            received.append(event.name)

        manager.on(GOCRYPTFS_ROTATE_COMPLETED, failing)
        manager.on(GOCRYPTFS_ROTATE_COMPLETED, following)

        with self._patched() as mocks:
            await manager.emit(GOCRYPTFS_ROTATE_COMPLETED)

        self.assertEqual(received, [GOCRYPTFS_ROTATE_COMPLETED])
        mocks.log.exception.assert_called_once_with(
            "msg=hook_failed event=%s hook=%s",
            GOCRYPTFS_ROTATE_COMPLETED,
            f"{__name__}.{failing.__qualname__}",
        )

    async def test_cancels_slow_hook_and_continues(self):
        manager = HookManager()
        cancelled = asyncio.Event()
        received = []

        async def slow(event):
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled.set()
                raise

        async def following(event):
            received.append(event.name)

        manager.on(GOCRYPTFS_INIT_COMPLETED, slow)
        manager.on(GOCRYPTFS_INIT_COMPLETED, following)

        with self._patched(timeout=0.01) as mocks:
            await manager.emit(GOCRYPTFS_INIT_COMPLETED)

        self.assertTrue(cancelled.is_set())
        self.assertEqual(received, [GOCRYPTFS_INIT_COMPLETED])
        mocks.log.warning.assert_called_once_with(
            "msg=hook_timeout event=%s hook=%s",
            GOCRYPTFS_INIT_COMPLETED,
            f"{__name__}.{slow.__qualname__}",
        )
        mocks.log.exception.assert_not_called()

    async def test_names_hook_without_qualname_by_repr(self):
        manager = HookManager()

        async def failing(event, reason):
            raise RuntimeError(reason)

        hook = functools.partial(failing, reason="hook")
        manager.on(GOCRYPTFS_REVEAL_COMPLETED, hook)

        with self._patched() as mocks:
            await manager.emit(GOCRYPTFS_REVEAL_COMPLETED)

        mocks.log.exception.assert_called_once_with(
            "msg=hook_failed event=%s hook=%s",
            GOCRYPTFS_REVEAL_COMPLETED,
            repr(hook),
        )


class TestExtensionLoading(unittest.TestCase):
    @contextmanager
    def _patched(self, enabled_extensions):
        with (
            patch(
                "app.hooks.get_config",
                return_value=_config(enabled_extensions=enabled_extensions),
            ) as get_config,
            patch("app.hooks.log") as log,
            patch("app.hooks.importlib") as importlib,
        ):
            yield SimpleNamespace(
                get_config=get_config,
                import_module=importlib.import_module,
                log=log,
            )

    def test_loads_enabled_extensions_once(self):
        manager = HookManager()
        first = SimpleNamespace(register=MagicMock())
        second = SimpleNamespace(register=MagicMock())

        with self._patched(" first, ,second, first ") as mocks:
            mocks.import_module.side_effect = [first, second]
            manager.load_extensions()
            manager.load_extensions()

        self.assertEqual(
            mocks.import_module.call_args_list,
            [call("extensions.first"), call("extensions.second")],
        )
        first.register.assert_called_once_with(manager)
        second.register.assert_called_once_with(manager)
        mocks.get_config.assert_called_once_with()
        self.assertEqual(
            mocks.log.info.call_args_list,
            [
                call("msg=extension_loaded module=%s", "extensions.first"),
                call("msg=extension_loaded module=%s", "extensions.second"),
            ],
        )

    def test_loads_nothing_when_disabled(self):
        manager = HookManager()

        with self._patched("") as mocks:
            manager.load_extensions()

        mocks.import_module.assert_not_called()
        self.assertTrue(manager._loaded)

    def test_rejects_invalid_extension_name(self):
        for name in ("nested.module", "../escape", "has space", "1st"):
            with self.subTest(name=name):
                manager = HookManager()

                with self._patched(name) as mocks:
                    with self.assertRaises(ValueError):
                        manager.load_extensions()

                mocks.import_module.assert_not_called()
                self.assertFalse(manager._loaded)

    def test_rejects_extension_without_register(self):
        manager = HookManager()

        with self._patched("broken") as mocks:
            mocks.import_module.return_value = SimpleNamespace(register=None)
            with self.assertRaises(ValueError):
                manager.load_extensions()

        mocks.log.info.assert_not_called()
        self.assertFalse(manager._loaded)

    def test_propagates_import_error(self):
        manager = HookManager()

        with self._patched("missing") as mocks:
            mocks.import_module.side_effect = ModuleNotFoundError("missing")
            with self.assertRaises(ModuleNotFoundError):
                manager.load_extensions()

        self.assertFalse(manager._loaded)

    def test_propagates_register_error(self):
        manager = HookManager()
        module = SimpleNamespace(
            register=MagicMock(side_effect=ValueError("event")),
        )

        with self._patched("faulty") as mocks:
            mocks.import_module.return_value = module
            with self.assertRaises(ValueError):
                manager.load_extensions()

        mocks.log.info.assert_not_called()
        self.assertFalse(manager._loaded)
