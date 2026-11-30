"""Portable GUI process locking and staging helpers."""
import os
from pathlib import Path
import shutil


def acquire_server_lock(path):
    """Hold an OS lock until close/exit; stale PID contents never block startup.

    Keep the file after release: unlinking a lock file allows competing processes
    to lock different file objects at the same path.
    """
    stream = Path(path).open('a+b')
    try:
        # msvcrt locks a byte range, including when the old file is empty.
        if os.name == 'nt':
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        stream.close()
        raise
    stream.seek(0)
    stream.truncate()
    stream.write(str(os.getpid()).encode('ascii'))
    stream.flush()
    return stream


def stage_directory(source, target):
    """Windows staging requires no symlink privilege or developer mode."""
    if os.name == 'nt':
        shutil.copytree(source, target)
    else:
        Path(target).symlink_to(Path(source).resolve(), target_is_directory=True)


def python_environment():
    """Make child Python logs independent of the Windows console code page."""
    return {**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
