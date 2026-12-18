# app/io.py
# SPDX-License-Identifier: Apache-2.0

import asyncio
import functools
import os
import secrets

import aiofiles
import aiofiles.os
import aiofiles.ospath


async def listdir(path: str) -> list[str]:
    """Return the entry names contained in a directory."""
    return list(await aiofiles.os.listdir(path))


async def isfile(path: str) -> bool:
    """Return whether the path points to a regular file."""
    return await aiofiles.ospath.isfile(path)


async def isdir(path: str) -> bool:
    """Return whether the path points to a directory."""
    return await aiofiles.ospath.isdir(path)


async def ismount(path: str) -> bool:
    """Return whether the path is a mount point."""
    return await aiofiles.ospath.ismount(path)


async def islink(path: str) -> bool:
    """Return whether the path is a symbolic link, even a dangling one."""
    return await aiofiles.ospath.islink(path)


async def exists(path: str) -> bool:
    """
    Return whether the path exists. Symbolic links are followed, so a
    dangling link does not exist.
    """
    return await aiofiles.ospath.exists(path)


async def readlink(path: str) -> str:
    """Return the target of a symbolic link without resolving it."""
    return await aiofiles.os.readlink(path)


async def mkdir(path: str) -> None:
    """
    Create a single directory and persist the parent directory entry.
    The parent directory must already exist.
    """
    await aiofiles.os.mkdir(path)
    await _fsync_dir(_get_parent_dir(path))


async def rmtree(path: str) -> None:
    """
    Remove a directory with the files it contains and persist the
    directory entry updates. A missing directory is left as is.
    Symbolic links are never followed: a link at the path or inside
    the tree is removed as a link, and its target is left as is.
    """
    if await islink(path):
        await delete(path)
        return

    if not await isdir(path):
        return

    for name in await listdir(path):
        child = os.path.join(path, name)

        if not await islink(child) and await isdir(child):
            await rmtree(child)
        else:
            await delete(child)

    await rmdir(path)


async def write(
    destination: str,
    data: bytes | bytearray | memoryview,
    *,
    permissions: int | None = None,
) -> None:
    """
    Atomically write in-memory bytes to destination. Data is written
    to a unique temporary file created with O_CREAT|O_EXCL|O_NOFOLLOW,
    flushed, fsynced, atomically replaced, and the parent directory is
    fsynced. An existing symbolic or hard link at the temporary path
    cannot be opened or truncated. On failure only the temporary file
    created by this call is removed. If permissions are given, the
    temporary file has exactly these permissions before any data is
    written; otherwise the process umask applies to mode 0o666.
    """
    payload = bytes(data)
    parent_directory = _get_parent_dir(destination)
    filename = os.path.basename(destination)
    temporary_path = os.path.join(
        parent_directory,
        f".{filename}.tmp.{secrets.token_hex(8)}",
    )
    mode = 0o666 if permissions is None else permissions
    created = False

    try:
        async with aiofiles.open(
            temporary_path,
            mode="wb",
            opener=functools.partial(
                _open_exclusive,
                permissions=mode,
            ),
        ) as file:
            created = True
            if permissions is not None:
                await asyncio.to_thread(
                    os.fchmod,
                    file.fileno(),
                    permissions,
                )
            await file.write(payload)
            await file.flush()
            await asyncio.to_thread(os.fsync, file.fileno())

        await asyncio.to_thread(os.replace, temporary_path, destination)
        await _fsync_dir(parent_directory)

    except Exception:
        if created:
            try:
                await asyncio.to_thread(os.unlink, temporary_path)
            except FileNotFoundError:
                pass
        raise


async def symlink(target: str, destination: str) -> None:
    """
    Atomically create or replace a symbolic link at destination that
    points to target. The link is created under a temporary name,
    atomically renamed over destination, and the parent directory is
    fsynced. A stale temporary link is replaced. The target is stored
    as given and is not resolved.
    """
    parent_directory = _get_parent_dir(destination)
    linkname = os.path.basename(destination)
    temporary_path = os.path.join(
        parent_directory,
        f".{linkname}.tmp",
    )

    try:
        await _unlink_if_exists(temporary_path)
        await asyncio.to_thread(os.symlink, target, temporary_path)
        await asyncio.to_thread(os.replace, temporary_path, destination)
        await _fsync_dir(parent_directory)

    except Exception:
        await _unlink_if_exists(temporary_path)
        raise


async def read(path: str) -> bytes:
    """Read the whole file asynchronously."""
    async with aiofiles.open(path, mode="rb") as file:
        return await file.read()


async def delete(path: str) -> None:
    """
    Delete a file and persist the directory entry update. The file
    is unlinked and the parent directory is fsynced if the deletion
    succeeds.
    """
    try:
        await asyncio.to_thread(os.unlink, path)
    except FileNotFoundError:
        return

    await _fsync_dir(_get_parent_dir(path))


def _get_parent_dir(path: str) -> str:
    """
    Return the parent directory of a path. Paths without a directory
    resolve to the current directory.
    """
    parent_directory = os.path.dirname(path)
    return parent_directory or "."


async def _fsync_dir(path: str) -> None:
    """
    Fsync a directory to persist metadata changes. Used after create,
    replace, and delete operations.
    """
    directory_fd = await asyncio.to_thread(os.open, path, os.O_RDONLY)
    try:
        await asyncio.to_thread(os.fsync, directory_fd)
    finally:
        await asyncio.to_thread(os.close, directory_fd)


async def rmdir(path: str) -> None:
    """Remove an empty directory and persist the directory entry update."""
    parent = _get_parent_dir(path)
    await aiofiles.os.rmdir(path)
    await _fsync_dir(parent)


async def _unlink_if_exists(path: str) -> None:
    """
    Remove a file or symbolic link without following it. A missing
    path is left as is. The parent directory is not fsynced.
    """
    try:
        await asyncio.to_thread(os.unlink, path)
    except FileNotFoundError:
        pass


def _open_exclusive(path: str, flags: int, permissions: int) -> int:
    """
    Create a new file that must not already exist. O_EXCL rejects an
    existing name, including a hard link. O_NOFOLLOW rejects a
    symbolic link at the final path component.
    """
    return os.open(
        path,
        flags | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        permissions,
    )
