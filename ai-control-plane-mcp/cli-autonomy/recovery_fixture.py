"""REC-03 experimental transactional recovery for an explicitly fixed workload.

The only qualified profile here writes deterministic unit receipts to its
private SQLite database in the SAME transaction as progress. No external
effects, shell, CLI, provider, network or production integration. Never use
this ledger to acknowledge an interrupted arbitrary ACP agent.
"""
from __future__ import annotations
import contextlib,hashlib,json,sqlite3
from pathlib import Path
import checkpoint_contract as contract

PROFILE="transactional-hash-fixture-v1"
MAX_ATTEMPTS=3
MAX_UNITS=10000

@contextlib.contextmanager
def transaction(path):
    d=sqlite3.connect(path,timeout=5,isolation_level=None)
    d.row_factory=sqlite3.Row
    try:
        d.execute("PRAGMA busy_timeout=5000")
        d.execute("PRAGMA synchronous=FULL")
        d.execute("BEGIN IMMEDIATE")
        yield d
        d.commit()
    except BaseException:
        d.rollback();raise
    finally:d.close()

def migrate(d):
    d.execute("""CREATE TABLE IF NOT EXISTS fixture_run(
       job_id TEXT PRIMARY KEY, identity_json TEXT NOT NULL, total INTEGER NOT NULL,
       phase TEXT NOT NULL, epoch INTEGER NOT NULL, attempts INTEGER NOT NULL,
       checkpoint_digest TEXT, checkpoint_sequence INTEGER NOT NULL DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS fixture_receipts(
       job_id TEXT NOT NULL, unit INTEGER NOT NULL, receipt TEXT NOT NULL,
       PRIMARY KEY(job_id,unit))""")

def create(d,identity,total):
    ident=contract.identity(identity)
    if ident["profile"]!=PROFILE or ident["adapter"]!="fixture":
        raise ValueError("Unqualified recovery profile")
    if type(total) is not int or not 1<=total<=MAX_UNITS:raise ValueError("invalid total")
    raw=contract.canonical(ident).decode("ascii")
    row=d.execute("SELECT identity_json,total FROM fixture_run WHERE job_id=?",(ident["job_id"],)).fetchone()
    if row:
        if (row[0],row[1])!=(raw,total):raise ValueError("Immutable run identity mismatch")
        return
    d.execute("INSERT INTO fixture_run VALUES(?,?,?,'RUNNING',1,0,NULL,0)",(ident["job_id"],raw,total))

def get(d,job):
    row=d.execute("SELECT * FROM fixture_run WHERE job_id=?",(job,)).fetchone()
    if row is None:raise ValueError("Unknown fixture run")
    return dict(row)

def receipt(ident,unit):
    return hashlib.sha256(contract.canonical([ident["input_sha256"],unit])).hexdigest()

def verified_prefix(d,job):
    r=get(d,job);ident=json.loads(r["identity_json"])
    rows=d.execute("SELECT unit,receipt FROM fixture_receipts WHERE job_id=? ORDER BY unit",(job,)).fetchall()
    if len(rows)>r["total"]:raise ValueError("Invalid receipt count")
    for i,x in enumerate(rows,1):
        if x[0]!=i or x[1]!=receipt(ident,i):raise ValueError("Receipt integrity mismatch")
    return len(rows)

def commit_unit(d,job,epoch,unit):
    r=get(d,job)
    if r["phase"]!="RUNNING" or r["epoch"]!=epoch:raise ValueError("Stale or inactive execution epoch")
    if type(unit) is not int or not 1<=unit<=r["total"]:raise ValueError("Invalid unit")
    prefix=verified_prefix(d,job)
    if unit<=prefix:return False
    if unit!=prefix+1:raise ValueError("Unit gap")
    d.execute("INSERT INTO fixture_receipts VALUES(?,?,?)",(job,unit,receipt(json.loads(r["identity_json"]),unit)))
    return True

def freeze(d,job,epoch,expected_identity,manifest_digest,sequence,completed):
    """Trusted local controller only, AFTER child exit has been independently observed.
    This does not prove process death itself. The fixture controller owns and
    joins the subprocess; no general scheduler callers are supported.
    """
    r=get(d,job)
    if r["phase"]!="RUNNING" or r["epoch"]!=epoch:raise ValueError("Stale epoch")
    if contract.canonical(contract.identity(expected_identity)).decode("ascii")!=r["identity_json"]:raise ValueError("Identity mismatch")
    if not contract.hex64(manifest_digest) or type(sequence) is not int or sequence<=r["checkpoint_sequence"]:raise ValueError("Invalid checkpoint seal")
    if type(completed) is not int or completed!=verified_prefix(d,job) or completed>=r["total"]:raise ValueError("Incomplete or inconsistent checkpoint")
    d.execute("UPDATE fixture_run SET phase='FROZEN',checkpoint_digest=?,checkpoint_sequence=? WHERE job_id=?",(manifest_digest,sequence,job))

def claim_resume(d,job,root,manifest,expected_identity,expected_digest):
    """One transactional claim per sealed checkpoint. Exact identity + bytes,
    durable prefix, profile and bounded retry checks are all mandatory.
    The new epoch fences old fixture writers.
    """
    r=get(d,job);ident=contract.identity(expected_identity)
    if r["phase"]!="FROZEN":raise ValueError("Checkpoint not frozen or already claimed")
    if r["attempts"]>=MAX_ATTEMPTS:raise ValueError("Resume attempts exhausted")
    if ident["profile"]!=PROFILE or ident["adapter"]!="fixture" or ident["job_id"]!=job:raise ValueError("Unqualified recovery profile")
    if contract.canonical(ident).decode("ascii")!=r["identity_json"]:raise ValueError("Identity mismatch")
    if expected_digest!=r["checkpoint_digest"]:raise ValueError("Untrusted seal")
    proof=contract.verify(root,manifest,ident,expected_digest)
    if proof["sequence"]!=r["checkpoint_sequence"] or proof["total"]!=r["total"] or proof["completed"]!=verified_prefix(d,job):raise ValueError("Checkpoint receipt mismatch")
    epoch=r["epoch"]+1
    d.execute("UPDATE fixture_run SET phase='RUNNING',epoch=?,attempts=attempts+1 WHERE job_id=?",(epoch,job))
    return {"epoch":epoch,"next_unit":proof["completed"]+1,"attempt":r["attempts"]+1}

def finish(d,job,epoch):
    r=get(d,job)
    if r["phase"]!="RUNNING" or r["epoch"]!=epoch or verified_prefix(d,job)!=r["total"]:raise ValueError("Incomplete or stale run")
    d.execute("UPDATE fixture_run SET phase='SUCCEEDED' WHERE job_id=?",(job,))
