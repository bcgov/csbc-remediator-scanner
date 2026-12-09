"""The heartbeat watchdog and the claim helpers the Engine uses around one intent."""

from contextlib import contextmanager
import subprocess
import sqlite3
import threading
import time

from tools.engine import Invocation

from .contracts import CAPABILITY, HEARTBEAT_SECONDS, INTENT_MAX_SECONDS, LIMITS, RuntimeFault


def _stop_toolbox(task_id):
    """Stop the toolbox container(s) of an interrupted task: names end with the task id."""
    try:
        names = subprocess.run(["docker", "ps", "-q", "--filter", f"name=csbc-toolbox-.*{task_id}"],
                               capture_output=True, text=True, timeout=20).stdout.split()
        if names:
            subprocess.run(["docker", "stop", *names], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass


class EngineWatchdog:
    def _watch_step(self, task_id, intent_id, claim, until, refused):
        """One watchdog step, run from the heartbeat thread, not the (possibly blocked) engine thread.

        Beat while the store allows progress; after one refusal never beat again. Always run lease
        expiry. Returns (refused, finished). finished is True once the claim is gone."""
        if not refused:
            try:
                refused = not self.store.heartbeat(task_id, intent_id, claim, until=until)
            except (sqlite3.Error, RuntimeFault):
                pass  # transient (e.g. database locked by another task): retry on the next beat
        try:
            expired = self.store.expire_leases()
        except (sqlite3.Error, RuntimeFault):
            return refused, False
        return refused, intent_id in expired

    @contextmanager
    def _beating(self, task_id, intent_id, claim):
        """Watchdog for an owned operation: heartbeat while allowed, expire leases regardless."""
        done = threading.Event()
        until = self.store.clock() + INTENT_MAX_SECONDS

        def beat():
            nonlocal until
            refused = stopped = False
            mono, wall = time.monotonic(), self.store.clock()
            while not done.wait(HEARTBEAT_SECONDS):
                now_mono, now_wall = time.monotonic(), self.store.clock()
                slept = (now_wall - wall) - (now_mono - mono)  # host suspend: monotonic stops, the wall clock jumps
                mono, wall = now_mono, now_wall
                if slept > HEARTBEAT_SECONDS:
                    until += slept
                refused, finished = self._watch_step(task_id, intent_id, claim, until, refused)
                if finished:
                    _stop_toolbox(task_id)
                    return
                if refused and not stopped:  # deadline or cap reached: stop the tool now, not when the lease expires
                    stopped = True
                    _stop_toolbox(task_id)
                if refused and not stopped:  # deadline or cap reached: stop the tool now, not when the lease expires
                    stopped = True
                    _stop_toolbox(task_id)

        thread = threading.Thread(target=beat, name="csbc-heartbeat", daemon=True)
        thread.start()
        try:
            yield
        finally:
            done.set()
            thread.join(timeout=2)

    def _call(self, task):
        return Invocation(
            CAPABILITY, task["stage"], target_ref="synthetic-" + task["app"],
            scope_ref="fixture-" + task["fixture"], limits=" ".join(LIMITS),
        )

    def _unclaim(self, task_id, intent_id, claim):
        """Put a claimed-but-not-started intent back to pending/unclaimed."""
        with self.store.transaction():
            self.store.db.execute(
                "UPDATE nodes SET state='pending',claim=NULL,last_heartbeat_at=NULL WHERE id=? AND task_id=? AND claim=?",
                (intent_id, task_id, claim))
