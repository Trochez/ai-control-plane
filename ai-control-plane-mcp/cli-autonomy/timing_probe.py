"""Fixed timing probe, test-only. No LLM, arbitrary commands or shell."""
import acp_background
import hashlib,json,math,os,re,shutil,subprocess,sys,tempfile,time,uuid
from pathlib import Path
import adaptive_dag,adaptive_lifecycle,adaptive_cancel
ADAPTER="acp-timing-probe-v1"
PROTOCOL="timing-v1:"
INTERVAL=60
def enabled(c):
    if ADAPTER in c.get("adapters",{}):raise ValueError("Reserved timing adapter")
    return c.get("normal_combined_dispatch") is True and c.get("normal_batches_ui") is True and isinstance(c.get("normal_batches"),dict) and c["normal_batches"].get("workspaces")==["test"] and "test" in c.get("workspaces",{})
def duration(n):
    if type(n) is not int or not 5<=n<=3600:raise ValueError("Duration integer 5..3600 required")
    return n
def prompt(n):return "ACP_TIMING_PROBE_V1:"+str(duration(n))
def nodes(n):return [{"name":"timing_probe","workspace":"test","prompt":prompt(n)}]
def parse_prompt(s):
    if not isinstance(s,str) or not re.fullmatch(r"ACP_TIMING_PROBE_V1:[0-9]{1,4}",s):raise ValueError("Invalid profile")
    n=duration(int(s.split(":")[1]))
    if s!=prompt(n):raise ValueError("Noncanonical duration")
    return n
def validate_nodes(c,items):
    if not enabled(c):raise PermissionError("Test timing profile disabled")
    normalized=adaptive_dag.validate(items,["test"])
    if len(normalized)!=1:raise ValueError("Exactly one timing node")
    n=parse_prompt(normalized[0]["prompt"])
    if normalized!=adaptive_dag.validate(nodes(n),["test"]):raise ValueError("Fixed timing node required")
    return normalized,n
def heartbeat(q,d,stamp):
    if enabled(q.c):d.execute("INSERT OR REPLACE INTO meta VALUES('timing_protocol',?)",(PROTOCOL+stamp,))
    else:d.execute("DELETE FROM meta WHERE key='timing_protocol'")
def worker_ready(q,d):
    hb=d.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
    mark=d.execute("SELECT value FROM meta WHERE key='timing_protocol'").fetchone()
    owner=d.execute("SELECT value FROM meta WHERE key='worker_identity'").fetchone()
    ident=adaptive_lifecycle.worker_identity(json.loads(owner[0])) if owner else None
    if not hb or not mark or mark[0]!=PROTOCOL+hb[0] or not 0<=time.time()-float(hb[0])<15 or not ident or not ident["verified"] or ident["observed"]!=float(hb[0]) or ident["version"]!=q.version:raise ValueError("Verified compatible timing worker required")
def authorize(d,q,batch,items):
    normalized,n=validate_nodes(q.c,items)
    mark=d.execute("SELECT seconds FROM normal_timing_intent WHERE batch=?",(batch,)).fetchone()
    route=d.execute("SELECT url,browser_state FROM normal_origin WHERE batch=?",(batch,)).fetchone()
    v=d.execute("SELECT version FROM normal_combined_intent WHERE batch=?",(batch,)).fetchone()
    if not mark or mark[0]!=n or not v or v[0]!=2 or not route or route["url"] not in q.c["normal_batches"].get("browser_chats",[]) or route["browser_state"] not in ("UI_ONLY","UI_CLAIMED"):raise PermissionError("No authorized timing intent")
    return normalized
def digest(w,p,s):return PROTOCOL+hashlib.sha256(adaptive_dag.canonical([w,p,s,ADAPTER]).encode()).hexdigest()
class _Queue:
    def __init__(self,q):self.q=q;self.c=q.c
    def _submit(self,d,workspace,prompt_text,idem,session_id,adapter):
        n=parse_prompt(prompt_text)
        if adapter!=ADAPTER or workspace!="test" or session_id is not None or not enabled(self.c):raise ValueError("Invalid timing admission")
        q=self.q;worker_ready(q,d)
        if d.execute("SELECT count(*) FROM jobs WHERE adapter=? AND status IN ('QUEUED','RUNNING')",(ADAPTER,)).fetchone()[0]:raise ValueError("One active timing probe allowed")
        pending=d.execute("SELECT count(*) FROM jobs WHERE status='QUEUED'").fetchone()[0]
        limit=q.c.get("max_pending_jobs",100)
        if limit is not None and pending>=limit:raise ValueError("Pending queue full")
        reserve=q.policy.reserve_disk if q.policy.is_adaptive() else 0
        if shutil.disk_usage(q.c["state_dir"]).free-reserve<(pending+1)*65536:raise ValueError("Insufficient queue storage")
        j,s=str(uuid.uuid4()),str(uuid.uuid4())
        d.execute("INSERT INTO sessions VALUES(?,?,?,NULL)",(s,workspace,ADAPTER))
        d.execute("INSERT INTO jobs(id,idem,digest,session,workspace,adapter,prompt,status,created) VALUES(?,?,?,?,?,?,?,?,?)",(j,idem,digest(workspace,prompt_text,s),s,workspace,ADAPTER,prompt(n),"QUEUED",time.time()))
        return q.public(d.execute("SELECT * FROM jobs WHERE id=?",(j,)).fetchone())
def submit_graph(q,batch,items):
    from batch_events import transaction
    with transaction(Path(q.c["state_dir"])/"normal-batches.sqlite3") as d:normalized=authorize(d,q,batch,items)
    with q.db(True) as d:return adaptive_dag.submit(_Queue(q),d,normalized,"batch:"+batch,ADAPTER,lambda:str(uuid.uuid4()))
def valid_job(q,d,j):
    if not enabled(q.c) or j["workspace"]!="test" or j["adapter"]!=ADAPTER or j["digest"]!=digest(j["workspace"],j["prompt"],j["session"]):raise ValueError("Invalid timing job")
    n=parse_prompt(j["prompt"])
    row=d.execute("SELECT g.idem,n.name FROM acp_graph_nodes n JOIN acp_graphs g ON g.id=n.graph_id WHERE n.job_id=?",(j["id"],)).fetchone()
    if not row or not row["idem"].startswith("batch:") or row["name"]!="timing_probe":raise ValueError("Missing graph identity")
    return n
CHILD="""import json,sys,time
n=int(sys.argv[1])
if not 5<=n<=3600:raise ValueError('duration')
start=time.monotonic()
while time.monotonic()-start<n:
    time.sleep(min(1,max(0,n-(time.monotonic()-start))))
print(json.dumps({'elapsed_seconds':time.monotonic()-start,'requested_seconds':n}),flush=True)
"""
def run(q,j):
    p=None;code=None;born=None
    try:
        with q.db() as d:n=valid_job(q,d,j)
        with q.db(True) as d:
            if adaptive_cancel.pending(d,j["id"]):raise RuntimeError("Stop pending")
        env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL"}}
        with tempfile.TemporaryDirectory(prefix="acp-timing-probe-") as root,tempfile.TemporaryFile() as out:
            q.mark_launching(j)
            start=time.monotonic();wall=time.time()
            p=subprocess.Popen([sys.executable,"-I","-B","-c",CHILD,str(n)],cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,shell=False,creationflags=acp_background.console_flags())
            born=adaptive_lifecycle.birth(p.pid);q.mark_launched(j,p.pid,born)
            if born is None:raise RuntimeError("Unverified child")
            records=[];observations=[];next_at=INTERVAL
            q.watchdog_report(j,p.pid,wall,"RUNNING",wall,0,0,born)
            while p.poll() is None:
                if q.stop_if_requested(j,p,born):
                    q.finish(j,"INTERRUPTED",p.poll(),"","Timing stopped; reconcile before retry");return
                elapsed=time.monotonic()-start
                if elapsed>n+30:raise RuntimeError("Probe overrun")
                if elapsed>=next_at and next_at<n:
                    v={"step":len(records)+1,"elapsed_seconds":elapsed,"observed_at":time.time()}
                    observations.append(v);records.append((v["step"],"timing_observed",hashlib.sha256(adaptive_dag.canonical(v).encode()).hexdigest(),None))
                    q.watchdog_report(j,p.pid,wall,"RUNNING",v["observed_at"],len(records),0,born,records)
                    next_at=(math.floor(elapsed/INTERVAL)+1)*INTERVAL
                try:p.wait(timeout=.25)
                except subprocess.TimeoutExpired:pass
            code=p.wait();elapsed=time.monotonic()-start
            out.seek(0);child=json.loads(out.read(4096))
            if code!=0 or child["requested_seconds"]!=n or not n<=child["elapsed_seconds"]<=n+30 or not n<=elapsed<=n+31:raise RuntimeError("Timing proof failed")
            if n>=INTERVAL and len(observations)<max(0,math.ceil(n/INTERVAL)-2):raise RuntimeError("Insufficient checkpoints")
            v={"step":len(records)+1,"elapsed_seconds":elapsed,"observed_at":time.time()}
            observations.append(v);records.append((v["step"],"timing_completed",hashlib.sha256(adaptive_dag.canonical(v).encode()).hexdigest(),None))
            q.watchdog_report(j,p.pid,wall,"EXITED",v["observed_at"],len(records),0,born,records)
            result={"marker":"ACP_TIMING_PROBE_OK","requested_seconds":n,"monotonic_elapsed_seconds":elapsed,"child_elapsed_seconds":child["elapsed_seconds"],"checkpoint_interval_seconds":INTERVAL,"checkpoints":observations,"pid":p.pid}
            q.finish(j,"SUCCEEDED",0,json.dumps(result,separators=(",",":")),"")
    except Exception as e:
        if p is not None and p.poll() is None:
            try:
                if born is not None:adaptive_cancel.stop_owned(p,born)
            except Exception:pass
        q.finish(j,"INTERRUPTED",code,"","Timing probe interrupted: "+type(e).__name__)
