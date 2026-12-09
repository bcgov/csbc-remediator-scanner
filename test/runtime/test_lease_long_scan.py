"""A claimed intent survives a stalled heartbeat for as long as the longest tool run."""

import contextlib
import sqlite3
import time
import unittest
from unittest import mock

from runtime.contracts import HEARTBEAT_SECONDS, INTENT_MAX_SECONDS, LEASE_SECONDS
from runtime.engine_watchdog import EngineWatchdog
from runtime.store_leases import LeasesMixin


class Store(LeasesMixin):
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE nodes(id,task_id,kind,state,claim,last_heartbeat_at)")
        self.db.execute("INSERT INTO nodes VALUES('i','t','intent','claimed','c',0)")
        self.now = 0

    def clock(self):
        return self.now

    @contextlib.contextmanager
    def transaction(self):
        yield

    def _event(self, *args):
        pass

    def _task(self, task_id):
        return {"status": "running"}

    def _finish(self, *args):
        pass


class LeaseTests(unittest.TestCase):
    def test_lease_covers_longest_run(self):
        self.assertGreaterEqual(LEASE_SECONDS, INTENT_MAX_SECONDS)
        self.assertLess(HEARTBEAT_SECONDS, LEASE_SECONDS)

    def test_stalled_heartbeat_does_not_expire_live_scan(self):
        store = Store()
        store.now = 600
        self.assertEqual(store.expire_leases(), [])

    def test_silent_claim_still_expires(self):
        store = Store()
        store.now = LEASE_SECONDS + 1
        self.assertEqual(store.expire_leases(), ["i"])


class Beater(EngineWatchdog):
    def __init__(self):
        self.beats, self.calls = 0, 0
        self.store = self

    def clock(self):
        return 0

    def heartbeat(self, *args, **kwargs):
        self.calls += 1
        if self.calls == 2:
            raise sqlite3.OperationalError("database is locked")
        self.beats += 1
        return True

    def expire_leases(self):
        return []


class BeatingTests(unittest.TestCase):
    def test_heartbeat_runs_through_slow_tool_and_survives_locked_db(self):
        beater = Beater()
        with mock.patch("runtime.engine_watchdog.HEARTBEAT_SECONDS", 0.02):
            with beater._beating("t", "i", "c"):
                time.sleep(0.2)  # fake slow toolbox run
        self.assertGreaterEqual(beater.beats, 3)

    def test_host_suspend_does_not_stop_heartbeat(self):
        beater, untils = Beater(), []
        wall = iter(range(0, 10**6, 1000))  # every read: the wall clock jumps 1000 s, monotonic barely moves
        beater.clock = lambda: next(wall)
        beater.heartbeat = lambda t, i, c, until=None: untils.append(until) or True
        with mock.patch("runtime.engine_watchdog.HEARTBEAT_SECONDS", 0.02):
            with beater._beating("t", "i", "c"):
                time.sleep(0.2)
        self.assertGreater(untils[-1], untils[0] + 1000)


if __name__ == "__main__":
    unittest.main()
