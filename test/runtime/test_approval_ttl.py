"""Only human approvals expire at consume time; a DEV auto-approval that waited in the queue does not."""

import contextlib
import sqlite3
import unittest

from runtime.contracts import APPROVAL_TTL_SECONDS, RuntimeFault
from runtime.store_approval_decisions import AUTO_EVENT, ApprovalDecisionsMixin


class Store(ApprovalDecisionsMixin):
    def __init__(self, decided_by, auto=False):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE approvals(id,task_id,intent_id,tool,scope,scope_sha256,status,decided_by,decided_at)")
        self.db.execute("CREATE TABLE events(task_id,kind,message)")
        if auto:
            self.db.execute("INSERT INTO events VALUES('t',?,'1')", (AUTO_EVENT,))
        scope = "{}"
        import hashlib
        self.db.execute("INSERT INTO approvals VALUES(1,'t','i','scan_zap',?,?,'approved',?,0)",
                        (scope, hashlib.sha256(scope.encode()).hexdigest(), decided_by))
        self.clock = lambda: APPROVAL_TTL_SECONDS + 1
        self.events = []

    @contextlib.contextmanager
    def transaction(self):
        yield

    def _event(self, *args):
        self.events.append(args)


class ApprovalTtlTests(unittest.TestCase):
    def test_auto_approval_never_expires(self):
        self.assertEqual(Store("dev-standing-accept", auto=True).consume_approval("t", "i")["decided_by"],
                         "dev-standing-accept")

    def test_reserved_name_without_auto_provenance_still_expires(self):
        with self.assertRaises(RuntimeFault) as caught:
            Store("dev-standing-accept").consume_approval("t", "i")  # e.g. a pre-approval whose actor chose the name
        self.assertEqual(caught.exception.code, "approval_expired")

    def test_human_approval_still_expires(self):
        with self.assertRaises(RuntimeFault) as caught:
            Store("alice").consume_approval("t", "i")
        self.assertEqual(caught.exception.code, "approval_expired")


if __name__ == "__main__":
    unittest.main()
