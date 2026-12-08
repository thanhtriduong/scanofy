"""OS file locks bound document jobs across API processes on this machine.

Files remain on disk; the OS releases their locks when a process exits.
This provides admission control, not a durable queue or restart recovery.
"""
from contextlib import contextmanager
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
