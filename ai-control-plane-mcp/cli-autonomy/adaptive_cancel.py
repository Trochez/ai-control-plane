"""Durable, job-scoped stop intent; local approved command only.
No arbitrary host PID, no supervisor termination, no recovery acknowledgment.
"""
import os,time
import adaptive_lifecycle

def migrate(d):
    d.execute("""CREATE TABLE IF NOT EXISTS acp_stop_requests(job_id TEXT PRIMARY KEY,workspace TEXT NOT NULL,reason TEXT NOT NULL,requested REAL NOT NULL,state TEXT NOT NULL,result TEXT)""")

def request(q,job_id,workspace,reason):
    if not isinstance(reason,str) or not reason.strip() or len(reason)>400:raise ValueError("Invalid stop reason")
    if workspace not in q.c["workspaces"]:raise ValueError("Unknown workspace")
    with q.db(True) as d:
        j=d.execute("SELECT workspace,status FROM jobs WHERE id=?",(job_id,)).fetchone()
        l=d.execute("SELECT phase,pid,born FROM acp_job_lifecycle WHERE job_id=?",(job_id,)).fetchone()
        w=d.execute("SELECT value FROM meta WHERE key='worker_identity'").fetchone()
        import json
        ident=adaptive_lifecycle.worker_identity(json.loads(w[0])) if w else None
        if not ident or not ident["verified"] or not 0<=time.time()-ident["observed"]<15 or ident["version"]!=q.version:raise ValueError("Compatible verified worker required")
        if not j or j["workspace"]!=workspace or j["status"]!="RUNNING" or not l or l["phase"]!="LAUNCHED" or l["born"] is None:raise ValueError("Job is not a verified launched job in the named workspace")
        old=d.execute("SELECT * FROM acp_stop_requests WHERE job_id=?",(job_id,)).fetchone()
        if old:return dict(old)
        d.execute("INSERT INTO acp_stop_requests VALUES(?,?,?,?,'REQUESTED',NULL)",(job_id,workspace,reason.strip(),time.time()))
        adaptive_lifecycle.event(d,job_id,"STOP_REQUESTED",{"reason":reason.strip()})
        return dict(d.execute("SELECT * FROM acp_stop_requests WHERE job_id=?",(job_id,)).fetchone())

def pending(d,j):
    r=d.execute("SELECT reason FROM acp_stop_requests WHERE job_id=? AND state='REQUESTED'",(j,)).fetchone()
    return r[0] if r else None

def outcome(d,j,state,result):
    d.execute("UPDATE acp_stop_requests SET state=?,result=? WHERE job_id=? AND state='REQUESTED'",(state,result,j))
    adaptive_lifecycle.event(d,j,"STOP_"+state,{"result":result})

def details(d,j):
    r=d.execute("SELECT * FROM acp_stop_requests WHERE job_id=?",(j,)).fetchone()
    return dict(r) if r else None

def stop_owned(p,born):
    """Run only inside owning worker; verify OS parent and birth, preserve uncertainty."""
    import psutil
    if born is None:raise RuntimeError("Unknown process creation time")
    root=psutil.Process(p.pid)
    if root.create_time()!=born or root.ppid()!=os.getpid():raise RuntimeError("Process identity mismatch")
    identities=[(x.pid,x.create_time()) for x in root.children(recursive=True)]
    if p.poll() is not None:return "RACED","Process exited before stop"
    identities.insert(0,(p.pid,born))
    errors=[]
    for pid,created in identities:
        try:
            x=psutil.Process(pid)
            if x.create_time()==created:x.terminate()
        except psutil.NoSuchProcess:pass
        except Exception as e:errors.append(type(e).__name__)
    end=time.monotonic()+5
    while True:
        remaining=[]
        for pid,created in identities:
            try:
                x=psutil.Process(pid)
                if x.create_time()==created and x.is_running() and x.status()!=psutil.STATUS_ZOMBIE:remaining.append(pid)
            except psutil.NoSuchProcess:pass
            except psutil.Error:remaining.append(pid)
        p.poll()
        if not remaining or time.monotonic()>=end:break
        time.sleep(.1)
    return ("UNCERTAIN" if remaining or errors else "APPLIED"),"Known tree remaining: "+str(remaining)+"; errors: "+str(errors)+"; detached descendants not proven absent"
