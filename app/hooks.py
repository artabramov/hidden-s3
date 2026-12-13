# app/hooks.py
# SPDX-License-Identifier: Apache-2.0

import asyncio
import importlib
import inspect
import logging
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Awaitable, Callable

from app.config import get_config
from app.constants import (
    EXTENSIONS_PACKAGE,
    GOCRYPTFS_INIT_COMPLETED,
    GOCRYPTFS_MOUNT_COMPLETED,
    GOCRYPTFS_RESET_COMPLETED,
    GOCRYPTFS_REVEAL_COMPLETED,
    GOCRYPTFS_ROTATE_COMPLETED,
    GOCRYPTFS_UNMOUNT_COMPLETED,
)
from app.context import get_context_var

log = logging.getLogger(__name__)

# NOTE (ADR-09): Extensions are trusted in-process code.
# 1. Extensions are Python packages in the extensions directory. They
#    are enabled through ENABLED_EXTENSIONS and loaded once at startup;
#    a missing or failing extension stops the application from starting.
# 2. An enabled extension runs inside the application process with the
#    same privileges and full access to its internal state. There is no
#    sandbox, permission model, or integrity verification.
# 3. Installing an extension requires the same access as modifying the
#    application code, so it is treated as an equivalent change.

# NOTE (ADR-10): Hooks run after a successful operation, outside a lock.
# 1. Hooks are emitted only by management API services, only after the
#    operation has succeeded and the process-wide lock is released. They
#    cannot change the outcome of the operation, and a hook can call a
#    management service without deadlocking.
# 2. Hooks receive event metadata only: event name, request identifier,
#    and Unix time. Master passwords, passphrases, and S3 credentials
#    are never passed to hooks.
# 3. Hooks run sequentially within the request in registration order,
#    each limited by HOOK_TIMEOUT_SECONDS. Failures and timeouts are
#    logged and affect neither the response nor the remaining hooks.
# 4. The watchdog emergency unmount is not a management API operation
#    and does not emit hooks.

HOOK_EVENTS = frozenset({
    GOCRYPTFS_INIT_COMPLETED,
    GOCRYPTFS_MOUNT_COMPLETED,
    GOCRYPTFS_UNMOUNT_COMPLETED,
    GOCRYPTFS_REVEAL_COMPLETED,
    GOCRYPTFS_ROTATE_COMPLETED,
    GOCRYPTFS_RESET_COMPLETED,
})


@dataclass(frozen=True)
class HookEvent:
    """
    Immutable metadata of a completed operation passed to hooks. It
    never contains master passwords, passphrases, or S3 credentials.
    """

    name: str
    request_uuid: str
    unix_timestamp: int


Hook = Callable[[HookEvent], Awaitable[None]]


class HookManager:
    """
    Register hooks for management API events, load them from enabled
    extensions, and execute them after successful operations.
    """

    def __init__(self) -> None:
        self._hooks: dict[str, list[Hook]] = defaultdict(list)
        self._loaded = False

    def on(self, name: str, hook: Hook) -> None:
        """
        Register an async hook for the event. Hooks of the same event
        run in registration order. Raise ValueError for an unknown event
        and TypeError for a hook that is not an async function.
        """
        if name not in HOOK_EVENTS:
            raise ValueError(f"unknown hook event: {name}")

        if not inspect.iscoroutinefunction(hook):
            raise TypeError(f"hook is not an async function: {hook!r}")

        self._hooks[name].append(hook)

    async def emit(self, name: str) -> None:
        """
        Execute the hooks registered for the event sequentially, each
        limited by HOOK_TIMEOUT_SECONDS. Failures and timeouts are
        logged and do not interrupt the remaining hooks. Raise
        ValueError for an unknown event.
        """
        if name not in HOOK_EVENTS:
            raise ValueError(f"unknown hook event: {name}")

        registered = list(self._hooks.get(name, []))
        if not registered:
            return

        config = get_config()
        event = HookEvent(
            name=name,
            request_uuid=get_context_var("request_uuid", "-"),
            unix_timestamp=int(time.time()),
        )

        for hook in registered:
            hook_name = _get_hook_name(hook)

            try:
                await asyncio.wait_for(
                    hook(event),
                    timeout=config.HOOK_TIMEOUT_SECONDS,
                )

            except TimeoutError:
                log.warning(
                    "msg=hook_timeout event=%s hook=%s",
                    name,
                    hook_name,
                )

            except Exception:
                log.exception(
                    "msg=hook_failed event=%s hook=%s",
                    name,
                    hook_name,
                )

    def load_extensions(self) -> None:
        """
        Import the extensions listed in ENABLED_EXTENSIONS from the
        extensions package and pass this manager to their register
        function. Extensions are loaded only once. A missing extension,
        a failing import, or a missing register function raises an
        error that stops the application from starting.
        """
        if self._loaded:
            return

        config = get_config()

        for extension_name in _parse_extension_names(
            config.ENABLED_EXTENSIONS,
        ):
            module_name = f"{EXTENSIONS_PACKAGE}.{extension_name}"
            module = importlib.import_module(module_name)

            register = getattr(module, "register", None)
            if not callable(register):
                raise ValueError(
                    f"extension has no register function: {module_name}"
                )

            register(self)
            log.info("msg=extension_loaded module=%s", module_name)

        self._loaded = True


def _parse_extension_names(value: str) -> list[str]:
    """
    Split a comma-separated list of extension names, skipping empty
    entries and duplicates. Raise ValueError for a name that is not
    a Python identifier, so it cannot address a nested module.
    """
    names = [name.strip() for name in value.split(",") if name.strip()]

    for name in names:
        if not name.isidentifier():
            raise ValueError(f"invalid extension name: {name}")

    return list(dict.fromkeys(names))


def _get_hook_name(hook: Hook) -> str:
    """
    Return the module-qualified hook name used in log messages, or
    the hook representation when the name is not available.
    """
    module = getattr(hook, "__module__", None)
    qualname = getattr(hook, "__qualname__", None)
    if module and qualname:
        return f"{module}.{qualname}"
    return repr(hook)


hooks = HookManager()
