"""Local operator-declared conflict groups and persisted provider backoff."""
import re,time
from pathlib import Path
from collections.abc import Mapping

def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS acp_resource_locks(job_id TEXT NOT NULL,resource TEXT NOT NULL,mode TEXT NOT NULL,PRIMARY KEY(job_id,resource))""")
    db.execute("""CREATE TABLE IF NOT EXISTS acp_provider_backoff(adapter TEXT PRIMARY KEY,failures INTEGER NOT NULL,until_ts REAL NOT NULL,probe_job TEXT)""")

def declarations(c):
    raw=c.get("workspace_resources",{})
    if not isinstance(raw,Mapping):raise ValueError("workspace_resources must be a mapping")
    result={}
    for workspace,items in raw.items():
        if workspace not in c["workspaces"] or not isinstance(items,list):raise ValueError("Invalid resource workspace")
        values={}
        for item in items:
            if not isinstance(item,dict) or set(item)!={"key","mode"}:raise ValueError("Invalid lock declaration")
            key=item["key"];mode=item["mode"]
            if not isinstance(key,str) or not 1<=len(key)<=512 or mode not in ("shared","exclusive"):raise ValueError("Invalid resource lock")
            if key.startswith("path:"):
                p=Path(key[5:])
                if not p.is_absolute():raise ValueError("Lock path must be absolute")
                key="path:"+str(p.resolve()).casefold()
            elif not re.fullmatch(r"(?:db|resource):[a-zA-Z0-9_.:/-]+",key):raise ValueError("Unknown resource key")
            if key in values:raise ValueError("Duplicate resource")
            values[key]=mode
        result[workspace]=values
    return result

def overlap(a,b):
    if a==b:return True
    if a.startswith("path:") and b.startswith("path:"):
        p=Path(a[5:]);q=Path(b[5:])
        return p in q.parents or q in p.parents
    return False

def conflict(db,resources):
    for key,mode in resources.items():
        for row in db.execute("SELECT resource,mode FROM acp_resource_locks"):
            if overlap(key,row[0]) and (mode=="exclusive" or row[1]=="exclusive"):return True
    return False

def acquire(db,job,resources):
    if conflict(db,resources):return False
    db.executemany("INSERT INTO acp_resource_locks VALUES(?,?,?)",[(job,k,v) for k,v in resources.items()])
    return True

def reconcile(db):
    db.execute("""DELETE FROM acp_resource_locks WHERE job_id IN (SELECT id FROM jobs WHERE status IN ('SUCCEEDED','FAILED','CANCELLED') OR id IN (SELECT job FROM recovery))""")
    db.execute("""UPDATE acp_provider_backoff SET probe_job=NULL WHERE probe_job IS NOT NULL AND probe_job IN (SELECT id FROM jobs WHERE status NOT IN ('QUEUED','RUNNING'))""")

def eligible(db,adapter,now=None):
    now=time.time() if now is None else now
    row=db.execute("SELECT until_ts,probe_job FROM acp_provider_backoff WHERE adapter=?",(adapter,)).fetchone()
    return not row or (now>=row[0] and row[1] is None)

def probe(db,adapter,job):
    db.execute("UPDATE acp_provider_backoff SET probe_job=? WHERE adapter=?",(job,adapter))

def outcome(db,adapter,job,status,error,now=None):
    now=time.time() if now is None else now
    row=db.execute("SELECT failures,probe_job FROM acp_provider_backoff WHERE adapter=?",(adapter,)).fetchone()
    # Adapter-level circuit is deliberately conservative; model-specific quotas are unknown.
    limited=bool(re.search(r"(?i)(rate.limit.exceeded|rate.limit.error|model_cooldown|upstream error:\s*429|provider unavailable)",error or ""))
    if status=="FAILED" and limited:
        count=min(3,1+(row[0] if row else 0))
        db.execute("INSERT OR REPLACE INTO acp_provider_backoff VALUES(?,?,?,NULL)",(adapter,count,now+min(120,10*3**(count-1))))
    elif row and row[1]==job:
        if status=="SUCCEEDED":db.execute("DELETE FROM acp_provider_backoff WHERE adapter=?",(adapter,))
        else:db.execute("UPDATE acp_provider_backoff SET probe_job=NULL,until_ts=? WHERE adapter=?",(now+30,adapter))
    reconcile(db)
