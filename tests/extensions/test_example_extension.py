# tests/extensions/test_example_extension.py
# SPDX-License-Identifier: Apache-2.0

import unittest

from app.hooks import HOOK_EVENTS, HookEvent, HookManager
from extensions import example_extension


class TestExampleExtension(unittest.IsolatedAsyncioTestCase):
    def test_registers_hook_for_every_event(self):
        manager = HookManager()

        example_extension.register(manager)

        self.assertEqual(set(manager._hooks), HOOK_EVENTS)
        for name in HOOK_EVENTS:
            with self.subTest(event=name):
                self.assertEqual(len(manager._hooks[name]), 1)

    async def test_hooks_do_nothing(self):
        manager = HookManager()
        example_extension.register(manager)

        for name, registered in manager._hooks.items():
            event = HookEvent(
                name=name,
                request_uuid="request",
                unix_timestamp=1,
            )
            with self.subTest(event=name):
                self.assertIsNone(await registered[0](event))
