"""OS file locks bound document jobs across API processes on this machine.

Files remain on disk; the OS releases their locks when a process exits.
This provides admission control, not a durable queue or restart recovery.
"""
from contextlib import contextmanager, ExitStack
import errno
import os
from pathlib import Path
import time


def _lock(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def try_task_lock(root: Path, key: str):
    """Nonblocking admission for a caller-supplied hex task digest on this host."""
    if len(key) != 64 or any(char not in "0123456789abcdef" for char in key):
        raise ValueError("Task key must be a SHA-256 digest.")
    with _try_file_lock(root / f"{key}.lock") as acquired:
        yield acquired


@contextmanager
def _try_file_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        if os.fstat(handle.fileno()).st_size == 0:
            handle.write(b"0")
            handle.flush()
        try:
            _lock(handle)
        except OSError as exc:
            if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                raise
            yield False
            return
        try:
            yield True
        finally:
            _unlock(handle)


@contextmanager
def try_cpu_idle(root: Path, limit: int):
    """Hold every slot without waiting, including slots used by older workers.

    Recovery must not mistake a pre-ownership-lock worker for an abandoned job.
    All API processes on this host must share root and the same slot limit.
    """
    if limit < 1:
        raise ValueError("CPU slot limit must be positive.")
    with ExitStack() as stack:
        for index in range(limit):
            if not stack.enter_context(_try_file_lock(root / f"slot-{index}.lock")):
                yield False
                return
        yield True


@contextmanager
def cpu_slot(root: Path, limit: int):
    if limit < 1:
        raise ValueError("CPU slot limit must be positive.")
    root.mkdir(parents=True, exist_ok=True)
    while True:
        for index in range(limit):
            handle = (root / f"slot-{index}.lock").open("a+b")
            try:
                if os.fstat(handle.fileno()).st_size == 0:
                    handle.write(b"0")
                    handle.flush()
                _lock(handle)
            except OSError as exc:
                handle.close()
                if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise
                continue
            try:
                yield
            finally:
                try:
                    _unlock(handle)
                finally:
                    handle.close()
            return
        time.sleep(0.1)
