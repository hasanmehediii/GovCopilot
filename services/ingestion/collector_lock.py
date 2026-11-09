"""Fence incompatible runtimes, then serialize collectors with an OS process lock."""

import os
from contextlib import contextmanager
from pathlib import Path


class CollectorRuntimeError(RuntimeError):
    """The data directory belongs to an incompatible or incomplete runtime fence."""


RUNTIME = "windows" if os.name == "nt" else "posix"


def _ensure_runtime(local: Path) -> None:
    # mkdir is exclusive across the Windows/Docker bind mount; their OS locks are not.
    # Keep this ownership after exit/crash. Never use a timeout: OCR can run for hours.
    fence = local / "acquisition.runtime"
    try:
        fence.mkdir()
    except FileExistsError:
        pass
    else:
        (fence / RUNTIME).mkdir()
    if (
        not fence.is_dir()
        or sorted(entry.name for entry in fence.iterdir()) != [RUNTIME]
        or not (fence / RUNTIME).is_dir()
    ):
        raise CollectorRuntimeError(
            f"Collector runtime conflict ({RUNTIME}): {fence} belongs to another runtime "
            "or is incomplete. Stop ALL native and Docker collectors/workers before "
            "removing this directory to switch runtime; then start only the chosen runtime."
        )


@contextmanager
def collector_lock(root: Path):
    path = root / "data/local/acquisition.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    _ensure_runtime(path.parent)
    try:
        stream = path.open("a+b")
    except PermissionError as error:
        # E.g. a lock file created by a root container before images ran as `app` (#30).
        # Without this, Docker's restart: on-failure loops on a bare traceback.
        raise CollectorRuntimeError(
            f"{path} is not writable by this user (uid {getattr(os, 'getuid', lambda: '?')()}). "
            "It was probably created by an older root container. With ALL collectors/workers "
            "stopped, delete this file; it is recreated on the next start."
        ) from error
    with stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


# Keep the lock file after release. Unlinking it would allow a second lock inode.
