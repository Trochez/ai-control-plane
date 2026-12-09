"""Durable lifecycle: recover only claims proved not to have launched."""
import json,time,os
from dataclasses import asdict
import adaptive_schema

def migrate(d):
    d.execute("""CREATE TABLE IF NOT EXISTS acp_job_lifecycle(job_id TEXT PRIMARY KEY,phase TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,not_before REAL NOT NULL DEFAULT 0,pid INTEGER,born REAL,updated REAL NOT NULL,metrics TEXT,steps INTEGER NOT NULL DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS acp_job_events(id INTEGER PRIMARY KEY,job_id TEXT NOT NULL,ts REAL NOT NULL,kind TEXT NOT NULL,data TEXT NOT NULL)""")
    d.execute("CREATE INDEX IF NOT EXISTS acp_job_events_job ON acp_job_events(job_id,id)")
    d.execute("""CREATE TABLE IF NOT EXISTS acp_job_checkpoints(job_id TEXT NOT NULL,step INTEGER NOT NULL,observed REAL NOT NULL,kind TEXT NOT NULL,evidence_hash TEXT NOT NULL,artifact_hash TEXT,PRIMARY KEY(job_id,step))""")

def event(d,j,kind,data=None):
    d.execute("INSERT INTO acp_job_events(job_id,ts,kind,data) VALUES(?,?,?,?)",(j,time.time(),kind,json.dumps(data or {},separators=(",",":"))))

def prepared(d,j):
    now=time.time()
    d.execute("""INSERT INTO acp_job_lifecycle(job_id,phase,updated) VALUES(?,'PREPARED',?)
      ON CONFLICT(job_id) DO UPDATE SET phase='PREPARED',pid=NULL,born=NULL,updated=excluded.updated,metrics=NULL,steps=0""",(j,now))
    event(d,j,"PREPARED")

def launching(d,j):
    # Committed BEFORE Popen. Crash after this point is ambiguous, even if PID is missing.
    d.execute("""INSERT INTO acp_job_lifecycle(job_id,phase,updated) VALUES(?,'LAUNCHING',?)
      ON CONFLICT(job_id) DO UPDATE SET phase='LAUNCHING',updated=excluded.updated""",(j,time.time()))
    event(d,j,"LAUNCHING")

def launched(d,j,pid,born):
    d.execute("UPDATE acp_job_lifecycle SET phase='LAUNCHED',pid=?,born=?,updated=? WHERE job_id=?",(pid,born,time.time(),j))
    event(d,j,"LAUNCHED",{"pid":pid,"born":born})

def proc_metrics(pid,born):
    if born is None:return None
    try:
        import psutil
        root=psutil.Process(pid)
        if root.create_time()!=born or not root.is_running():return None
        ps=[root]+root.children(recursive=True)
        rss=cpu=reads=writes=0;io_known=True
        for p in ps:
            with p.oneshot():
                rss+=p.memory_info().rss
                c=p.cpu_times();cpu+=c.user+c.system
                try:i=p.io_counters();reads+=i.read_bytes;writes+=i.write_bytes
                except (AttributeError,psutil.Error):io_known=False
        return {"processes":len(ps),"rss_bytes":rss,"cpu_seconds":cpu,"read_bytes":reads if io_known else None,"write_bytes":writes if io_known else None}
    except Exception:return None

def birth(pid):
    try:
        import psutil
        return psutil.Process(pid).create_time()
    except Exception:return None

def report(d,j,metrics,steps,records=()):
    row=d.execute("SELECT steps FROM acp_job_lifecycle WHERE job_id=?",(j,)).fetchone()
    if row is None:return
    now=time.time()
    for step,kind,evidence,artifact in records:
        if step<=row[0]:continue
        d.execute("INSERT OR IGNORE INTO acp_job_checkpoints VALUES(?,?,?,?,?,?)",(j,step,now,kind,evidence,artifact))
    if metrics is not None:metrics["observed"]=now
    d.execute("UPDATE acp_job_lifecycle SET updated=?,metrics=COALESCE(?,metrics),steps=MAX(steps,?) WHERE job_id=?",(now,json.dumps(metrics) if metrics is not None else None,steps,j))

def terminal(d,j,status):
    d.execute("UPDATE acp_job_lifecycle SET phase=?,updated=? WHERE job_id=?",(status,time.time(),j))
    event(d,j,status)

def recover_unlaunched(d):
    """Called only under exclusive supervisor lock. Never replay after LAUNCHING."""
    now=time.time()
    rows=d.execute("""SELECT j.id,l.attempts FROM jobs j JOIN acp_job_lifecycle l ON j.id=l.job_id
        WHERE j.status='RUNNING' AND l.phase='PREPARED' AND l.pid IS NULL""").fetchall()
    for job,attempts in rows:
        if attempts>=3:continue
        d.execute("UPDATE jobs SET status='QUEUED',finished=NULL,code=NULL,answer=NULL,error=NULL WHERE id=? AND status='RUNNING'",(job,))
        d.execute("UPDATE acp_job_lifecycle SET phase='RETRY_WAIT',attempts=attempts+1,not_before=?,updated=? WHERE job_id=?",(now+min(120,5*2**attempts),now,job))
        # No process launched. Reservations and declared locks can be released.
        adaptive_schema.release_reservation(d,job)
        d.execute("DELETE FROM acp_resource_locks WHERE job_id=?",(job,))
        d.execute("UPDATE acp_provider_backoff SET probe_job=NULL WHERE probe_job=?",(job,))
        event(d,job,"SAFE_PRELAUNCH_REQUEUE",{"attempt":attempts+1})

def details(d,j):
    row=d.execute("SELECT * FROM acp_job_lifecycle WHERE job_id=?",(j,)).fetchone()
    if not row:return None
    out=dict(row)
    out["metrics"]=json.loads(out["metrics"]) if out["metrics"] else None
    out["checkpoint_count"]=d.execute("SELECT count(*) FROM acp_job_checkpoints WHERE job_id=?",(j,)).fetchone()[0]
    out["checkpoints"]=[dict(r) for r in d.execute("SELECT step,observed,kind,evidence_hash,artifact_hash FROM acp_job_checkpoints WHERE job_id=? ORDER BY step DESC LIMIT 20",(j,))]
    out["events"]=[dict(r) for r in d.execute("SELECT ts,kind FROM acp_job_events WHERE job_id=? ORDER BY id DESC LIMIT 20",(j,))]
    return out

def worker_identity(identity):
    """Independently verify PID + creation time, and optional privilege status."""
    if not identity:return None
    out=dict(identity,verified=False,elevated=None)
    try:
        import psutil
        p=psutil.Process(identity["pid"])
        if identity["born"] is None or p.create_time()!=identity["born"] or not p.is_running():return out
        out["verified"]=True
        if os.name!="nt":
            out["elevated"]=p.uids().effective==0
            return out
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True);a=ctypes.WinDLL("advapi32",use_last_error=True)
        k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
        k.CloseHandle.argtypes=[wintypes.HANDLE];a.OpenProcessToken.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
        a.GetTokenInformation.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
        h=k.OpenProcess(0x1000,False,p.pid)
        if not h:return out
        handle=wintypes.HANDLE()
        try:
            if a.OpenProcessToken(h,8,ctypes.byref(handle)):
                val=wintypes.DWORD();size=wintypes.DWORD()
                if a.GetTokenInformation(handle,20,ctypes.byref(val),ctypes.sizeof(val),ctypes.byref(size)):out["elevated"]=bool(val.value)
        finally:
            if handle.value:k.CloseHandle(handle)
            k.CloseHandle(h)
    except Exception:pass
    return out
