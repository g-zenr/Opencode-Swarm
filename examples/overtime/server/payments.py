"""Synthetic SQLite adapter. The caller supplies a trusted tenant and authenticated role."""


def initialize(db):
    db.execute("""CREATE TABLE shifts (
        tenant TEXT NOT NULL, shift INTEGER NOT NULL, stage TEXT NOT NULL,
        PRIMARY KEY (tenant, shift))""")
    db.execute("""CREATE TABLE payments (
        tenant TEXT NOT NULL, shift INTEGER NOT NULL, PRIMARY KEY (tenant, shift),
        FOREIGN KEY (tenant, shift) REFERENCES shifts (tenant, shift))""")


def record(db, tenant, role, shift):
    """On a fresh connection, return True once and False for an authorized retry."""
    if role != "payroll":
        raise PermissionError("payment denied")
    db.execute("PRAGMA foreign_keys = ON")
    with db:
        db.execute("BEGIN IMMEDIATE")
        key = (tenant, shift)
        row = db.execute("SELECT stage FROM shifts WHERE tenant = ? AND shift = ?", key).fetchone()
        if row != ("Approved",):
            raise PermissionError("payment denied")
        result = db.execute("INSERT INTO payments VALUES (?, ?) ON CONFLICT (tenant, shift) DO NOTHING", key)
        return result.rowcount == 1
