# extensions/example_extension/__init__.py
# SPDX-License-Identifier: Apache-2.0

"""
Example extension that registers a no-op hook for every management
API event. Copy it as a starting point for a new extension and enable
it by adding its package name to ENABLED_EXTENSIONS.
"""

from app.constants import (
    GOCRYPTFS_INIT_COMPLETED,
    GOCRYPTFS_MOUNT_COMPLETED,
    GOCRYPTFS_RESET_COMPLETED,
    GOCRYPTFS_REVEAL_COMPLETED,
    GOCRYPTFS_ROTATE_COMPLETED,
    GOCRYPTFS_UNMOUNT_COMPLETED,
)
from app.hooks import HookEvent, HookManager


async def init_gocryptfs(event: HookEvent) -> None:
    """Run after the encrypted storage is initialized."""
    ...


async def mount_gocryptfs(event: HookEvent) -> None:
    """Run after the encrypted storage is mounted."""
    ...


async def unmount_gocryptfs(event: HookEvent) -> None:
    """Run after the encrypted storage is unmounted."""
    ...


async def reveal_gocryptfs(event: HookEvent) -> None:
    """Run after the storage secrets are revealed."""
    ...


async def rotate_gocryptfs(event: HookEvent) -> None:
    """Run after the master password is rotated."""
    ...


async def reset_gocryptfs(event: HookEvent) -> None:
    """Run after the encrypted storage is reset."""
    ...


def register(manager: HookManager) -> None:
    """Register the example hooks for all management API events."""
    manager.on(GOCRYPTFS_INIT_COMPLETED, init_gocryptfs)
    manager.on(GOCRYPTFS_MOUNT_COMPLETED, mount_gocryptfs)
    manager.on(GOCRYPTFS_UNMOUNT_COMPLETED, unmount_gocryptfs)
    manager.on(GOCRYPTFS_REVEAL_COMPLETED, reveal_gocryptfs)
    manager.on(GOCRYPTFS_ROTATE_COMPLETED, rotate_gocryptfs)
    manager.on(GOCRYPTFS_RESET_COMPLETED, reset_gocryptfs)
