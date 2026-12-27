"""Opt-in deterministic recovery profile; no arbitrary CLI execution.

All effects are deterministic receipts in the ACP database. Only a locally
enabled test workspace can submit this profile. A known child exit can be
recovered; supervisor death/unknown process ownership still blocks recovery.
"""
from __future__ import annotations
import acp_background
import hashlib,json,os,re,shutil,subprocess,sys,time,uuid
from pathlib import Path
import adaptive_lifecycle,adaptive_cancel
import checkpoint_contract as contract
import recovery_fixture as fixture

ADAPTER="acp-recoverable-v1"
MAX_TOTAL=128
PROTOCOL="rec-v1:"
def enabled(c):
    workspace=c.get("recoverable_fixture_workspace")
    if ADAPTER in c["adapters"]:raise ValueError("Reserved fixture adapter")
    if workspace is None:return False
    if workspace!="test" or workspace not in c["workspaces"]:raise ValueError("Only the explicit test workspace supports recoverable fixture")
    return True

def migrate(d):
    fixture.migrate(d)
    d.execute("""CREATE TABLE IF NOT EXISTS acp_recovery_attempt(
       job_id TEXT NOT NULL, epoch INTEGER NOT NULL, owner_pid INTEGER NOT NULL,
       owner_born REAL NOT NULL, phase TEXT NOT NULL, pid INTEGER, born REAL,
       launched REAL, exited REAL, exit_code INTEGER, PRIMARY KEY(job_id,epoch))""")

def heartbeat(q,d,stamp):
    if enabled(q.c):
        d.execute("INSERT OR REPLACE INTO meta VALUES('recovery_protocol',?)",(PROTOCOL+stamp,))
    else:d.execute("DELETE FROM meta WHERE key='recovery_protocol'")

def submit(q,total,input_sha256,idempotency_key):
    if not enabled(q.c):raise PermissionError("Local recoverable profile disabled")
    if type(total) is not int or not 1<=total<=MAX_TOTAL or not contract.hex64(input_sha256):raise ValueError("Invalid fixture input")
    if not isinstance(idempotency_key,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{8,128}",idempotency_key):raise ValueError("Invalid idempotency key")
    digest=contract.sha(contract.canonical([fixture.PROFILE,"test",total,input_sha256]))
    idem="recoverable-v1:"+idempotency_key
    with q.db(True) as d:
        old=d.execute("SELECT * FROM jobs WHERE idem=?",(idem,)).fetchone()
        if old:
            if old["digest"]!="rec-v1:"+digest or old["adapter"]!=ADAPTER:raise ValueError("Idempotency conflict")
            return q.public(old)
        hb=d.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
        cap=d.execute("SELECT value FROM meta WHERE key='recovery_protocol'").fetchone()
        if not hb or not cap or cap[0]!=PROTOCOL+hb[0] or not 0<=time.time()-float(hb[0])<15:raise ValueError("Compatible recovery worker required")
        owner=d.execute("SELECT value FROM meta WHERE key='worker_identity'").fetchone()
        identity=adaptive_lifecycle.worker_identity(json.loads(owner[0])) if owner else None
        if not identity or not identity.get("verified") or identity.get("observed")!=float(hb[0]) or identity.get("version")!=q.version:raise ValueError("Compatible verified recovery worker required")
        pending=d.execute("SELECT count(*) FROM jobs WHERE status='QUEUED'").fetchone()[0]
        limit=q.c.get("max_pending_jobs",100)
        if limit is not None and pending>=limit:raise ValueError("Pending queue full")
        reserve=q.policy.reserve_disk if q.policy.is_adaptive() else 0
        if shutil.disk_usage(q.c["state_dir"]).free-reserve<(pending+1)*65536:raise ValueError("Insufficient queue storage headroom")
        job,session=str(uuid.uuid4()),str(uuid.uuid4())
        ident=dict(job_id=job,session_id=session,native_session_id=None,workspace="test",adapter="fixture",profile=fixture.PROFILE,job_digest=digest,input_sha256=input_sha256)
        d.execute("INSERT INTO sessions VALUES(?,?,?,NULL)",(session,"test",ADAPTER))
        d.execute("INSERT INTO jobs(id,idem,digest,session,workspace,adapter,prompt,status,created) VALUES(?,?,?,?,?,?,?,?,?)",(job,idem,"rec-v1:"+digest,session,"test",ADAPTER,fixture.PROFILE,"QUEUED",time.time()))
        fixture.create(d,ident,total)
        return q.public(d.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone())

def valid_job(q,d,j):
    if not enabled(q.c) or j["workspace"]!="test" or j["adapter"]!=ADAPTER:raise ValueError("Unqualified recovery job")
    r=fixture.get(d,j["id"]);ident=contract.identity(json.loads(r["identity_json"]))
    if not 1<=r["total"]<=MAX_TOTAL or ident["job_id"]!=j["id"] or ident["session_id"]!=j["session"] or ident["workspace"]!="test" or ident["adapter"]!="fixture" or ident["profile"]!=fixture.PROFILE or j["digest"]!="rec-v1:"+ident["job_digest"]:raise ValueError("Recovery job identity mismatch")
    expected=contract.sha(contract.canonical([fixture.PROFILE,"test",r["total"],ident["input_sha256"]]))
    if expected!=ident["job_digest"]:raise ValueError("Recovery input mismatch")
    return r,ident

def status(d,job):
    r=fixture.get(d,job)
    return {"profile":fixture.PROFILE,"phase":r["phase"],"total":r["total"],"completed":fixture.verified_prefix(d,job),"epoch":r["epoch"],"attempts":r["attempts"],
       "executions":[dict(x) for x in d.execute("SELECT epoch,phase,pid,born,launched,exited,exit_code FROM acp_recovery_attempt WHERE job_id=? ORDER BY epoch",(job,))]}

def child(db,job,epoch):
    epoch=int(epoch)
    with fixture.transaction(db) as d:
        r=fixture.get(d,job);start=fixture.verified_prefix(d,job)+1
        if r["epoch"]!=epoch or r["phase"]!="RUNNING" or r["total"]>MAX_TOTAL:raise ValueError("Invalid child claim")
    for unit in range(start,r["total"]+1):
        with fixture.transaction(db) as d:fixture.commit_unit(d,job,epoch,unit)
    with fixture.transaction(db) as d:fixture.finish(d,job,epoch)

def child_argv(db,job,epoch):
    script="import sys;sys.path.insert(0,sys.argv[1]);from recovery_controller import child;child(*sys.argv[2:])"
    return [sys.executable,"-I","-B","-c",script,str(Path(__file__).resolve().parent),str(db),job,str(epoch)]

def private_root(q,job):
    if str(uuid.UUID(job))!=job:raise ValueError("Invalid job identity")
    root=contract.root_check(Path(q.c["state_dir"]).resolve())
    for part in ("recovery-checkpoints",job):
        root=root/part;root.mkdir(mode=0o700,exist_ok=True);contract.root_check(root)
    return root

def seal_resume(q,d,j,r,ident,root,epoch):
    n=fixture.verified_prefix(d,j["id"])
    seq=r["checkpoint_sequence"]+1
    p=root/("state-%d.json"%seq)
    with p.open("xb") as f:
        f.write(contract.canonical({"identity":ident,"sequence":seq,"completed":n}));f.flush();os.fsync(f.fileno())
    manifest=dict(version=1,identity=ident,sequence=seq,completed=n,total=r["total"],artifacts=[contract.measure(root,p.name)])
    digest=contract.manifest_digest(manifest)
    fixture.freeze(d,j["id"],epoch,ident,digest,seq,n)
    return fixture.claim_resume(d,j["id"],root,manifest,ident,digest)

def run(q,j):
    """Own and join each fixed child. Never fall back to a native CLI."""
    job=j["id"];p=None;code=None;owner=os.getpid();owner_born=adaptive_lifecycle.birth(owner)
    try:
        if owner_born is None:raise RuntimeError("Unverified recovery controller")
        root=private_root(q,job)
        while True:
            with q.db(True) as d:
                r,ident=valid_job(q,d,j);epoch=r["epoch"]
                current=d.execute("SELECT status FROM jobs WHERE id=?",(job,)).fetchone()
                if not current or current[0]!="RUNNING" or r["phase"]!="RUNNING":raise ValueError("Inactive recovery claim")
                if adaptive_cancel.pending(d,job):raise RuntimeError("Stop pending; no launch")
                d.execute("INSERT INTO acp_recovery_attempt(job_id,epoch,owner_pid,owner_born,phase) VALUES(?,?,?,?,'LAUNCHING')",(job,epoch,owner,owner_born))
                adaptive_lifecycle.launching(d,job)
            env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL"}}
            p=subprocess.Popen(child_argv(q.path,job,epoch),cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False,creationflags=acp_background.console_flags())
            born=adaptive_lifecycle.birth(p.pid);started=time.time()
            with q.db(True) as d:
                d.execute("UPDATE acp_recovery_attempt SET phase='LAUNCHED',pid=?,born=?,launched=? WHERE job_id=? AND epoch=? AND owner_pid=? AND owner_born=?",(p.pid,born,started,job,epoch,owner,owner_born))
                adaptive_lifecycle.launched(d,job,p.pid,born)
            end=time.monotonic()+120
            while p.poll() is None:
                if q.stop_if_requested(j,p,born):
                    q.finish(j,"INTERRUPTED",p.poll(),"","Fixed profile stopped; reconcile before retry")
                    return
                if time.monotonic()>=end:
                    p.kill();p.wait(timeout=10)
                    q.finish(j,"INTERRUPTED",p.returncode,"","Fixed profile exceeded bounded qualification duration")
                    return
                try:p.wait(timeout=.25)
                except subprocess.TimeoutExpired:pass
            code=p.wait()
            with q.db(True) as d:
                cur=d.execute("UPDATE acp_recovery_attempt SET phase='EXITED',exit_code=?,exited=? WHERE job_id=? AND epoch=? AND owner_pid=? AND owner_born=? AND phase='LAUNCHED' AND pid=?",(code,time.time(),job,epoch,owner,owner_born,p.pid))
                if cur.rowcount!=1:raise RuntimeError("Exit evidence mismatch")
                r,ident=valid_job(q,d,j);n=fixture.verified_prefix(d,job)
                stop=adaptive_cancel.pending(d,job)
                adaptive_lifecycle.event(d,job,"RECOVERY_CHILD_EXITED",{"epoch":epoch,"exit_code":code,"committed":n})
            if stop:
                q.finish(j,"INTERRUPTED",code,"","Stop requested before recovery");return
            if code==0 and r["phase"]=="SUCCEEDED" and n==r["total"]:
                q.finish(j,"SUCCEEDED",0,"RECOVERABLE_FIXTURE_OK","");return
            if code==0 or born is None or r["phase"]!="RUNNING" or n>=r["total"] or r["attempts"]>=fixture.MAX_ATTEMPTS:
                q.finish(j,"INTERRUPTED",code,"","Recovery proof insufficient or attempts exhausted");return
            with q.db(True) as d:
                if adaptive_cancel.pending(d,job):raise RuntimeError("Stop pending; no resume")
                r,ident=valid_job(q,d,j)
                attempt=d.execute("SELECT phase,exit_code FROM acp_recovery_attempt WHERE job_id=? AND epoch=?",(job,epoch)).fetchone()
                if not attempt or attempt[0]!="EXITED" or attempt[1]!=code:raise RuntimeError("Missing durable exit evidence")
                claim=seal_resume(q,d,j,r,ident,root,epoch)
                adaptive_lifecycle.event(d,job,"SEALED_RECOVERY_CLAIM",claim)
    except Exception as e:
        # Unknown supervisor/child effects never authorize a new launch.
        if p is not None and p.poll() is None:
            try:p.kill();p.wait(timeout=10)
            except Exception:pass
        q.finish(j,"INTERRUPTED",code,"","Recovery controller stopped: "+type(e).__name__)
