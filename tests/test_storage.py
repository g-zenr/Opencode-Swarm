"""Executable catalog examples using disposable SQLite databases and independent connections."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest


class Storage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "catalog.db"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)

    def rows(self, query, *args):
        return self.db.execute(query, args).fetchall()

    def compete(self, *transactions):
        self.db.commit()
        ready = Barrier(len(transactions), timeout=10)

        def run(transaction):
            with closing(sqlite3.connect(self.path)) as connection, connection:
                ready.wait()
                connection.execute("BEGIN IMMEDIATE")
                return transaction(connection)

        with ThreadPoolExecutor(max_workers=len(transactions)) as pool:
            return list(pool.map(run, transactions))

    def test_required_column(self):
        self.db.executescript("""
            CREATE TABLE items(id INTEGER PRIMARY KEY);
            INSERT INTO items VALUES (1),(2);
            ALTER TABLE items ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1;
        """)
        self.assertEqual(self.rows("SELECT id,enabled FROM items ORDER BY id"), [(1, 1), (2, 1)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO items VALUES (3,NULL)")

    def test_active_username(self):
        self.db.executescript("""
            CREATE TABLE users(tenant TEXT, name TEXT, active INTEGER);
            CREATE UNIQUE INDEX active_name ON users(tenant,name) WHERE active=1;
            INSERT INTO users VALUES ('A','sam',1), ('A','sam',0), ('B','sam',1);
        """)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE users SET active=1 WHERE active=0")
        self.assertEqual(self.rows("SELECT tenant FROM users WHERE active=1 ORDER BY tenant"), [('A',), ('B',)])

    def test_last_unit(self):
        self.db.executescript("CREATE TABLE stock(units INTEGER); INSERT INTO stock VALUES (1);")

        def reserve(db):
            return db.execute("UPDATE stock SET units=units-1 WHERE units>0").rowcount

        self.assertCountEqual(self.compete(reserve, reserve), [1, 0])
        self.assertEqual(self.rows("SELECT units FROM stock"), [(0,)])

    def test_report_plan(self):
        self.db.execute("CREATE TABLE events(day INTEGER, customer INTEGER)")
        self.db.executemany("INSERT INTO events VALUES (?,?)", ((i % 365, i) for i in range(12000)))
        query = "SELECT customer FROM events WHERE day BETWEEN 20 AND 22 ORDER BY customer"
        before = self.rows(query)
        plan = "EXPLAIN QUERY PLAN " + query
        self.assertTrue(any("SCAN" in row[-1] for row in self.rows(plan)))
        self.db.execute("CREATE INDEX by_day ON events(day)")
        self.assertTrue(any("by_day" in row[-1] for row in self.rows(plan)))
        self.assertEqual(self.rows(query), before)
        self.assertEqual(len(before), 99)

    def test_failed_credit(self):
        self.db.executescript("""
            CREATE TABLE balances(id INTEGER PRIMARY KEY, amount INTEGER CHECK(amount<=100));
            INSERT INTO balances VALUES (1,40),(2,95);
        """)
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.db.execute("UPDATE balances SET amount=amount-10 WHERE id=1")
            self.db.execute("UPDATE balances SET amount=amount+10 WHERE id=2")
        self.assertEqual(self.rows("SELECT amount FROM balances ORDER BY id"), [(40,), (95,)])

    def test_backfill_restart(self):
        self.db.executescript("""
            CREATE TABLE items(code TEXT UNIQUE);
            INSERT INTO items VALUES ('old'),(NULL),(NULL),(NULL);
        """)
        sql = """UPDATE items SET code=lower(hex(randomblob(16))) WHERE rowid IN
                 (SELECT rowid FROM items WHERE code IS NULL ORDER BY rowid LIMIT 2)"""
        with self.db:
            self.assertEqual(self.db.execute(sql).rowcount, 2)
        first = self.rows("SELECT code FROM items ORDER BY rowid")
        with closing(sqlite3.connect(self.path)) as other, other:
            self.assertEqual(other.execute(sql).rowcount, 1)
            self.assertEqual(other.execute(sql).rowcount, 0)
        self.assertEqual(self.rows("SELECT code FROM items ORDER BY rowid LIMIT 3"), first[:3])
        self.assertEqual(self.rows("SELECT count(code) FROM items"), [(4,)])

    def test_rename_round_trip(self):
        self.db.executescript("CREATE TABLE items(name TEXT); INSERT INTO items VALUES ('a'),(NULL),('');")
        before = self.rows("SELECT rowid,name FROM items ORDER BY rowid")
        self.db.execute("ALTER TABLE items RENAME COLUMN name TO title")
        self.assertEqual(self.rows("SELECT rowid,title FROM items ORDER BY rowid"), before)
        self.db.execute("ALTER TABLE items RENAME COLUMN title TO name")
        self.assertEqual(self.rows("SELECT rowid,name FROM items ORDER BY rowid"), before)

    def test_archive_during_edit(self):
        self.db.executescript("""
            CREATE TABLE items(id INTEGER, expires INTEGER, value TEXT);
            CREATE TABLE archive(id INTEGER, expires INTEGER, value TEXT);
            INSERT INTO items VALUES (1,9,'expired'),(2,10,'live');
        """)

        def archive(db):
            db.execute("INSERT INTO archive SELECT * FROM items WHERE expires<10")
            return db.execute("DELETE FROM items WHERE expires<10").rowcount

        def edit(db):
            return db.execute("UPDATE items SET value='edited' WHERE id=2").rowcount

        self.assertEqual(self.compete(archive, edit), [1, 1])
        self.assertEqual(self.rows("SELECT * FROM archive"), [(1, 9, 'expired')])
        self.assertEqual(self.rows("SELECT * FROM items"), [(2, 10, 'edited')])

    def test_stream_sequence(self):
        self.db.executescript("""
            CREATE TABLE events(stream TEXT, seq INTEGER, PRIMARY KEY(stream,seq));
            INSERT INTO events VALUES ('B',1);
        """)

        def append(db):
            db.execute("INSERT INTO events SELECT 'A',coalesce(max(seq),0)+1 FROM events WHERE stream='A'")

        self.compete(append, append, append)
        self.assertEqual(self.rows("SELECT * FROM events ORDER BY stream,seq"),
                         [('A', 1), ('A', 2), ('A', 3), ('B', 1)])

    def test_pagination_ties(self):
        self.db.executescript("""
            CREATE TABLE events(at INTEGER, id INTEGER PRIMARY KEY);
            INSERT INTO events VALUES (1,4),(1,1),(1,3),(1,2),(2,5),(2,6);
        """)
        cursor, seen = (0, 0), []
        for _ in range(3):
            page = self.rows("SELECT at,id FROM events WHERE (at,id)>(?,?) ORDER BY at,id LIMIT 2", *cursor)
            seen.extend(item for _, item in page)
            cursor = page[-1]
        self.assertEqual(seen, [1, 2, 3, 4, 5, 6])

    def test_zero_price(self):
        self.db.executescript("CREATE TABLE items(price INTEGER); INSERT INTO items VALUES (0),(NULL),(30);")
        self.assertEqual(self.rows("SELECT coalesce(price,?) FROM items ORDER BY rowid", 15), [(0,), (15,), (30,)])

    def test_last_local_day(self):
        self.db.executescript("""
            CREATE TABLE events(at TEXT);
            INSERT INTO events VALUES ('2026-02-28 15:59:00'), ('2026-02-28 16:00:00');
        """)
        query = """SELECT at FROM events WHERE at>=datetime(?,'-8 hours')
                   AND at<datetime(?,'+1 day','-8 hours')"""
        self.assertEqual(self.rows(query, "2026-02-01", "2026-02-28"), [('2026-02-28 15:59:00',)])

    def test_optional_category(self):
        self.db.executescript("""
            CREATE TABLE categories(id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE items(category INTEGER);
            INSERT INTO categories VALUES (7,'books');
            INSERT INTO items VALUES (NULL),(7);
        """)
        self.assertEqual(self.rows("SELECT i.rowid,c.name FROM items i LEFT JOIN categories c "
                                   "ON i.category=c.id ORDER BY i.rowid"), [(1, None), (2, 'books')])

    def test_checkpointed_import(self):
        self.db.executescript("""
            CREATE TABLE imported(id INTEGER PRIMARY KEY);
            CREATE TABLE checkpoint(last_id INTEGER);
            INSERT INTO checkpoint VALUES (0);
        """)

        def batch(db, interrupt=False):
            with db:
                start, = db.execute("SELECT last_id FROM checkpoint").fetchone()
                db.executemany("INSERT INTO imported VALUES (?)", [(start + 1,), (start + 2,)])
                if interrupt:
                    raise InterruptedError()
                db.execute("UPDATE checkpoint SET last_id=last_id+2")

        batch(self.db)
        with self.assertRaises(InterruptedError):
            batch(self.db, interrupt=True)
        with closing(sqlite3.connect(self.path)) as other:
            batch(other)
        self.assertEqual(self.rows("SELECT id FROM imported ORDER BY id"), [(1,), (2,), (3,), (4,)])
        self.assertEqual(self.rows("SELECT last_id FROM checkpoint"), [(4,)])

    def test_bulk_assignment(self):
        self.db.executescript("CREATE TABLE items(owner TEXT); INSERT INTO items VALUES (NULL),('old'),(NULL);")
        sql = "UPDATE items SET owner='new' WHERE rowid=? AND owner IS NULL"
        result = {key: self.db.execute(sql, (key,)).rowcount for key in (1, 2, 3, 4)}
        self.assertEqual(result, {1: 1, 2: 0, 3: 1, 4: 0})
        self.assertEqual(self.rows("SELECT owner FROM items ORDER BY rowid"), [('new',), ('old',), ('new',)])

    def test_refund_limit(self):
        self.db.executescript("CREATE TABLE orders(remaining INTEGER); INSERT INTO orders VALUES (100);")
        sql = "UPDATE orders SET remaining=remaining-? WHERE remaining>=? AND ?>0"
        self.assertEqual([self.db.execute(sql, (n, n, n)).rowcount for n in (70, 30, 1)], [1, 1, 0])
        self.assertEqual(self.rows("SELECT remaining FROM orders"), [(0,)])

    def test_primary_address(self):
        self.db.executescript("""
            CREATE TABLE addresses(account TEXT, preferred INTEGER);
            CREATE UNIQUE INDEX one_address ON addresses(account) WHERE preferred=1;
            INSERT INTO addresses VALUES ('A',1),('A',0),('B',1);
        """)
        with self.db:
            self.db.execute("UPDATE addresses SET preferred=0 WHERE account='A'")
            self.db.execute("UPDATE addresses SET preferred=1 WHERE account='A' AND rowid=2")
        self.assertEqual(self.rows("SELECT rowid FROM addresses WHERE preferred=1 ORDER BY rowid"), [(2,), (3,)])

    def test_idempotent_order(self):
        self.db.execute("CREATE TABLE orders(key TEXT UNIQUE, body TEXT)")

        def create(key, body):
            with self.db:
                self.db.execute("INSERT INTO orders VALUES (?,?) ON CONFLICT(key) DO NOTHING", (key, body))
                order, original = self.rows("SELECT rowid,body FROM orders WHERE key=?", key)[0]
                if original != body:
                    raise ValueError("conflict")
                return order

        order = create('A', 'first')
        self.assertEqual(create('A', 'first'), order)
        with self.assertRaises(ValueError):
            create('A', 'second')
        self.assertEqual(self.rows("SELECT body FROM orders"), [('first',)])

    def test_concurrent_edits(self):
        self.db.executescript("CREATE TABLE docs(version INTEGER, body TEXT); INSERT INTO docs VALUES (1,'old');")
        sql = "UPDATE docs SET version=version+1, body=? WHERE version=?"
        with closing(sqlite3.connect(self.path)) as other:
            version, = other.execute("SELECT version FROM docs").fetchone()
            with self.db:
                self.assertEqual(self.db.execute(sql, ('first', 1)).rowcount, 1)
            self.assertEqual(other.execute(sql, ('second', version)).rowcount, 0)
        self.assertEqual(self.rows("SELECT * FROM docs"), [(2, 'first')])

    def test_batched_lookup(self):
        self.db.execute("CREATE TABLE customers(id INTEGER PRIMARY KEY)")
        self.db.executemany("INSERT INTO customers VALUES (?)", ((i,) for i in range(50)))
        for size in (1, 50):
            statements = []
            self.db.set_trace_callback(statements.append)
            params = ",".join("?" for _ in range(size))
            rows = self.rows(f"SELECT id FROM customers WHERE id IN ({params}) ORDER BY id", *range(size))
            self.assertEqual(rows, [(i,) for i in range(size)])
            self.assertEqual(len(statements), 1)
