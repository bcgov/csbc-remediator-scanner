"""Private durable task state and linked graphs. Not active application Knowledge."""

import fcntl
import os
import sqlite3
import stat
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .contracts import RuntimeFault, SCHEMA_VERSION
from .store_constants import private_file
from .store_sql import APPROVALS_SQL, SCHEMA
from .store_parts import StoreOperations


class Store(StoreOperations):
    def __init__(self, directory, *, clock=time.time):
        self.clock = clock
        self.root = Path(directory).absolute()
        if self.root.is_symlink() or self.root.parent.is_symlink():
            raise RuntimeFault("Runtime storage must not be a symbolic link.", "unsafe_storage")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.root.stat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077
                or info.st_uid != os.getuid()):
            raise RuntimeFault("Runtime directory must be owned and private (0700).", "unsafe_storage")
        self.lock = threading.RLock()
        descriptor = os.open(self.root / "process.lock",
                             os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        self.process_lock = os.fdopen(descriptor, "a+")
        try:
            private_file(self.root / "process.lock")
            fcntl.flock(self.process_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, RuntimeFault) as error:
            self.process_lock.seek(0)
            held = self.process_lock.read().strip()  # the live holder wrote its PID here when it acquired the lock
            self.process_lock.close()
            who = f" It is held by PID {held}." if held.isdigit() else ""
            raise RuntimeFault(f"Runtime storage is unsafe or already in use.{who}", "unsafe_storage") from error
        self.process_lock.seek(0)  # record THIS engine's PID so a later start that fails can name the holder
        self.process_lock.truncate()
        self.process_lock.write(f"{os.getpid()}\n")
        self.process_lock.flush()
        self.db = None
        try:
            path = self.root / "runtime.sqlite3"
            fresh = not path.exists()
            if fresh:
                descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(descriptor)
            private_file(path)
            self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
            self.db.row_factory = sqlite3.Row
            try:
                self.db.execute("PRAGMA busy_timeout=3000")
                self.db.execute("PRAGMA foreign_keys=ON")
                version = self.db.execute("PRAGMA user_version").fetchone()[0]
                tables = self.db.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
                empty = version == 0 and tables == 0  # New file, or a file left empty by a crash.
                if not empty and version not in (1, SCHEMA_VERSION):
                    raise RuntimeFault("Unsupported runtime database version.", "unsafe_storage")
                self.db.execute("PRAGMA journal_mode=WAL")
                if empty or version == 1:
                    # Tables and user_version commit together or not at all. Version 1 only
                    # lacks the approvals table, so it is migrated, never dropped.
                    script = SCHEMA if empty else APPROVALS_SQL + f"PRAGMA user_version={SCHEMA_VERSION};"
                    try:
                        self.db.executescript("BEGIN IMMEDIATE;" + script + "COMMIT;")
                    except BaseException:
                        if self.db.in_transaction:
                            self.db.execute("ROLLBACK")
                        raise
            except sqlite3.DatabaseError as error:
                raise RuntimeFault("Unsupported runtime database version.", "unsafe_storage") from error
            self.interrupt_unsettled()
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        self.process_lock.close()

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
