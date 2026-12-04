"""SQLite-backed approval and job journal. Approval is never exposed as an MCP tool."""
from __future__ import annotations

import hashlib
from contextlib import contextmanager
import json
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',',':'))

class Store:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory.chmod(0o700)
        self.directory = directory
        self.file = directory / 'acp.sqlite3'
        with self.connection() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS approvals (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, arguments TEXT NOT NULL,
                digest TEXT NOT NULL, state TEXT NOT NULL,
                created_at REAL NOT NULL, expires_at REAL NOT NULL, approved_at REAL
            );
            CREATE TABLE IF NOT EXISTS grants (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, root TEXT NOT NULL,
                created_at REAL NOT NULL, expires_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL,
                command TEXT NOT NULL, cwd TEXT NOT NULL, log_path TEXT NOT NULL,
                pid INTEGER, return_code INTEGER, error TEXT,
                created_at REAL NOT NULL, started_at REAL, finished_at REAL
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, action TEXT NOT NULL,
                outcome TEXT NOT NULL, detail TEXT NOT NULL
            );
            ''')
        self.file.chmod(0o600)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.file, timeout=15, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA busy_timeout=15000')
            yield db
        finally:
            db.close()

    def audit(self, action: str, outcome: str, detail: dict | None = None):
        # Audit only metadata; never tool results / file contents / secrets.
        with self.connection() as db:
            db.execute('INSERT INTO audit(at,action,outcome,detail) VALUES (?,?,?,?)',
                       (time.time(),action,outcome,stable_json(detail or {})[:3000]))

    def list_audit(self, limit: int = 30):
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                'SELECT id,at,action,outcome,detail FROM audit ORDER BY id DESC LIMIT ?', (max(1,min(limit,100)),))]

    def request(self, kind: str, args: dict, ttl_seconds: int = 900):
        request_id = 'req_' + secrets.token_hex(9)
        payload = stable_json(args)
        digest = hashlib.sha256(f'{kind}:{payload}'.encode()).hexdigest()
        with self.connection() as db:
            db.execute('INSERT INTO approvals(id,kind,arguments,digest,state,created_at,expires_at) VALUES(?,?,?,?,?,?,?)',
                       (request_id,kind,payload,digest,'PENDING',time.time(),time.time()+min(ttl_seconds,3600)))
        self.audit('request_action','PENDING',{'kind':kind,'request_id':request_id})
        return {'request_id':request_id,'action':kind,'state':'PENDING',
                'fingerprint':digest[:16], 'approve_locally':f'acp-mcp admin approve {request_id}'}

    def pending(self):
        with self.connection() as db:
            rows = db.execute('SELECT * FROM approvals WHERE state=? ORDER BY created_at DESC LIMIT 100',('PENDING',)).fetchall()
        return [dict(x) for x in rows]

    def get_request(self, request_id: str):
        with self.connection() as db:
            row=db.execute('SELECT * FROM approvals WHERE id=?',(request_id,)).fetchone()
        return dict(row) if row else None

    def approve(self, request_id: str):
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM approvals WHERE id=?',(request_id,)).fetchone()
            if not row or row['state']!='PENDING' or row['expires_at']<time.time():
                db.rollback(); raise ValueError('Approval missing, expired or not pending')
            db.execute('UPDATE approvals SET state=?,approved_at=? WHERE id=?',('APPROVED',time.time(),request_id))
            db.commit()
        self.audit('approve','APPROVED',{'id':request_id,'kind':row['kind']})

    def consume(self, request_id: str, kind: str, args: dict):
        digest = hashlib.sha256(f'{kind}:{stable_json(args)}'.encode()).hexdigest()
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM approvals WHERE id=?',(request_id,)).fetchone()
            if not row or row['state']!='APPROVED' or row['expires_at']<time.time() or not secrets.compare_digest(row['digest'],digest):
                db.rollback(); raise PermissionError('Requires an exact, unused local approval matching all arguments')
            db.execute('UPDATE approvals SET state=? WHERE id=?',('CONSUMED',request_id))
            db.commit()
        self.audit('consume_approval','OK',{'id':request_id,'kind':kind})

    def grant(self, scope: str, root: str, ttl: int):
        gid='grant_'+secrets.token_hex(8)
        expiry=time.time()+max(60,min(ttl,(720 if scope in ('research-run','research-download') else 8)*3600))
        with self.connection() as db:
            db.execute('INSERT INTO grants(id,scope,root,created_at,expires_at) VALUES(?,?,?,?,?)',
                       (gid,scope,root,time.time(),expiry))
        self.audit('grant','OK',{'scope':scope,'root':root,'expires_at':expiry})
        return gid

    def require_grant(self, scope: str, root: str):
        with self.connection() as db:
            row=db.execute('SELECT id FROM grants WHERE scope=? AND (root=? OR root=?) AND expires_at>? ORDER BY expires_at DESC LIMIT 1',
                           (scope,root,'*',time.time())).fetchone()
        if not row:
            raise PermissionError(f'Local {scope} grant required for root {root}; run: acp-mcp admin grant {scope} --root {root} --minutes 30')

    def revoke_grants(self):
        with self.connection() as db:
            count=db.execute('DELETE FROM grants').rowcount
        self.audit('revoke_grants','OK',{'count':count})
        return count

    def create_job(self, jobid: str, kind: str, command: list[str], cwd: Path, logfile: Path):
        with self.connection() as db:
            db.execute('INSERT INTO jobs(id,kind,state,command,cwd,log_path,created_at) VALUES(?,?,?,?,?,?,?)',
                       (jobid,kind,'QUEUED',stable_json(command),str(cwd),str(logfile),time.time()))

    def change_job(self, jobid: str, state: str, **fields):
        allowed={'pid','return_code','error','started_at','finished_at'}
        vals={k:v for k,v in fields.items() if k in allowed}
        names=['state']+list(vals)
        sql='UPDATE jobs SET '+','.join(k+'=?' for k in names)+' WHERE id=?'
        with self.connection() as db:
            db.execute(sql,[state,*vals.values(),jobid])
        self.audit('job_'+state,'OK',{'job_id':jobid})

    def get_job(self, jobid: str):
        with self.connection() as db:
            row=db.execute('SELECT * FROM jobs WHERE id=?',(jobid,)).fetchone()
        if not row:
            raise ValueError('Unknown job')
        val=dict(row)
        val.pop('command',None)  # Commands may include sensitive values.
        return val

    def list_jobs(self, limit: int=20):
        with self.connection() as db:
            ids=[row[0] for row in db.execute('SELECT id FROM jobs ORDER BY created_at DESC LIMIT ?', (max(1,min(limit,100)),))]
        return [self.get_job(jobid) for jobid in ids]
