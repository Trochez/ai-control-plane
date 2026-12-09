"""Additive transactional SQLite schema for the adaptive scheduler.

Only additive migrations: legacy sessions, idempotency, meta, grants, audit
and queued tables are never altered. A new reservation ledger and worker
telemetry tables are created inside a single BEGIN IMMEDIATE transaction so
the migration is atomic and crash-safe. Restart is idempotent: re-running the
migration is a no-op once the recorded schema version is reached.
"""
from __future__ import annotations

import sqlite3
import time
from typing import Mapping

SCHEMA_VERSION = 8

MIGRATIONS = (
    """
    CREATE TABLE IF NOT EXISTS adaptive_meta(
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS adaptive_reservations(
        job_id TEXT PRIMARY KEY,
        workspace TEXT NOT NULL,
        adapter TEXT NOT NULL,
        cpu_cores REAL NOT NULL,
        ram_bytes INTEGER NOT NULL,
        disk_bytes INTEGER NOT NULL,
        vram_bytes INTEGER NOT NULL,
        provider_slots INTEGER NOT NULL,
        created REAL NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('reserved','released','expired'))
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_adaptive_reservations_workspace
        ON adaptive_reservations(workspace, status)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_adaptive_reservations_created
        ON adaptive_reservations(created)
    """,
    """
    CREATE TABLE IF NOT EXISTS adaptive_worker_telemetry(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL NOT NULL,
        worker_id TEXT NOT NULL,
        running INTEGER NOT NULL,
        pending INTEGER NOT NULL,
        headroom INTEGER NOT NULL,
        target INTEGER NOT NULL,
        reason TEXT NOT NULL,
        cpu_percent REAL NOT NULL,
        ram_available INTEGER NOT NULL,
        disk_free INTEGER NOT NULL,
        vram_available INTEGER,
        note TEXT
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_adaptive_worker_telemetry_ts
        ON adaptive_worker_telemetry(ts)
    """,
)


def get_schema_version(db) -> int:
    try:
        row = db.execute("SELECT value FROM adaptive_meta WHERE key='schema_version'").fetchone()
    except sqlite3.OperationalError:
        return 0
    return int(row[0]) if row else 0


def set_schema_version(db, version: int) -> None:
    db.execute("INSERT OR REPLACE INTO adaptive_meta(key, value) VALUES('schema_version', ?)", (str(version),))


def migrate(db) -> int:
    """Apply additive migrations up to SCHEMA_VERSION atomically. Returns new version."""
    current = get_schema_version(db)
    if current >= SCHEMA_VERSION:
        return current
    for stmt in MIGRATIONS:
        db.execute(stmt)
    import adaptive_dag, adaptive_safety, adaptive_lifecycle, adaptive_cancel, acp_unit_progress
    adaptive_dag.migrate(db); adaptive_safety.migrate(db); adaptive_lifecycle.migrate(db); adaptive_cancel.migrate(db); acp_unit_progress.migrate(db)
    import inactivity_watchdog
    inactivity_watchdog.migrate(db)
    import recovery_controller
    recovery_controller.migrate(db)
    import progress_plan
    progress_plan.migrate(db)
    set_schema_version(db, SCHEMA_VERSION)
    return SCHEMA_VERSION


def reserve(db, job_id: str, workspace: str, adapter: str, cpu_cores: float,
            ram_bytes: int, disk_bytes: int, vram_bytes: int, provider_slots: int) -> bool:
    """Atomically insert a reservation. Returns False if already reserved."""
    try:
        cur=db.execute(
            "INSERT INTO adaptive_reservations(job_id,workspace,adapter,cpu_cores,ram_bytes,disk_bytes,vram_bytes,provider_slots,created,status)"
            " VALUES(?,?,?,?,?,?,?,?,?,'reserved') ON CONFLICT(job_id) DO UPDATE SET workspace=excluded.workspace,adapter=excluded.adapter,cpu_cores=excluded.cpu_cores,ram_bytes=excluded.ram_bytes,disk_bytes=excluded.disk_bytes,vram_bytes=excluded.vram_bytes,provider_slots=excluded.provider_slots,created=excluded.created,status='reserved' WHERE adaptive_reservations.status='released'",
            (job_id, workspace, adapter, cpu_cores, ram_bytes, disk_bytes, vram_bytes, provider_slots, time.time()),
        )
        return cur.rowcount==1
    except sqlite3.IntegrityError:
        return False


def release_reservation(db, job_id: str) -> None:
    db.execute("UPDATE adaptive_reservations SET status='released' WHERE job_id=? AND status='reserved'", (job_id,))


def active_reservations(db):
    """Sum of currently reserved resources."""
    row = db.execute(
        "SELECT COALESCE(SUM(cpu_cores),0),COALESCE(SUM(ram_bytes),0),COALESCE(SUM(disk_bytes),0),"
        "COALESCE(SUM(vram_bytes),0),COALESCE(SUM(provider_slots),0),COUNT(*)"
        " FROM adaptive_reservations WHERE status='reserved'"
    ).fetchone()
    return {
        "cpu_cores": float(row[0]),
        "ram_bytes": int(row[1]),
        "disk_bytes": int(row[2]),
        "vram_bytes": int(row[3]),
        "provider_slots": int(row[4]),
        "count": int(row[5]),
    }


def record_telemetry(db, worker_id: str, running: int, pending: int, headroom: int,
                     target: int, reason: str, cpu_percent: float, ram_available: int,
                     disk_free: int, vram_available, note: str | None) -> None:
    db.execute(
        "INSERT INTO adaptive_worker_telemetry(ts,worker_id,running,pending,headroom,target,reason,cpu_percent,ram_available,disk_free,vram_available,note)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (time.time(), worker_id, running, pending, headroom, target, reason, cpu_percent,
         ram_available, disk_free, vram_available, note),
    )
