"""Isolated payment boundary tests. All identities and overtime entries are synthetic."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from examples.overtime.server.payments import initialize, record


class Payments(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "payments.db"
        with closing(sqlite3.connect(self.file)) as db, db:
            initialize(db)
            db.executemany("INSERT INTO shifts VALUES (?, ?, ?)",
                           [("A", 1, "Approved"), ("B", 1, "Approved"), ("B", 2, "Pending")])

    def pay(self, tenant="A", role="payroll", shift=1):
        with closing(sqlite3.connect(self.file)) as db:
            return record(db, tenant, role, shift)

    def rows(self):
        with closing(sqlite3.connect(self.file)) as db:
            return db.execute("SELECT tenant, shift FROM payments ORDER BY tenant").fetchall()

    def test_denied_requests_leave_no_payment(self):
        for tenant, role, shift in [("A", "employee", 1), ("C", "payroll", 1),
                                    ("B", "payroll", 2), ("A' OR 1=1 --", "payroll", 1)]:
            with self.subTest(tenant=tenant, shift=shift), self.assertRaises(PermissionError):
                self.pay(tenant, role, shift)
        self.assertEqual(self.rows(), [])

    def test_same_id_in_two_tenants(self):
        self.assertTrue(self.pay("A"))
        self.assertTrue(self.pay("B"))
        self.assertFalse(self.pay("A"))
        self.assertEqual(self.rows(), [("A", 1), ("B", 1)])

    def test_overlapping_retries_on_independent_connections(self):
        barrier = threading.Barrier(4, timeout=5)

        def retry(_):
            barrier.wait()
            return self.pay()

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(retry, range(4))), 1)
        self.assertEqual(self.rows(), [("A", 1)])

    def test_write_failure_rolls_back_and_allows_retry(self):
        with closing(sqlite3.connect(self.file)) as db:
            db.execute("CREATE TRIGGER reject BEFORE INSERT ON payments "
                       "BEGIN SELECT RAISE(ABORT, 'simulated write failure'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                record(db, "A", "payroll", 1)
            self.assertFalse(db.in_transaction)
            db.execute("DROP TRIGGER reject")
        self.assertEqual(self.rows(), [])
        self.assertTrue(self.pay())

    def test_referenced_shift_cannot_be_deleted(self):
        self.assertTrue(self.pay())
        with closing(sqlite3.connect(self.file)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute("DELETE FROM shifts WHERE tenant='A' AND shift=1")
            self.assertEqual(db.execute("SELECT stage FROM shifts WHERE tenant='A' AND shift=1").fetchone(),
                             ("Approved",))
        self.assertEqual(self.rows(), [("A", 1)])
