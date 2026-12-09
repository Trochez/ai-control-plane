"""Optional numeric workload progress contract.
Counters are workload-reported, never evidence of semantic success or a watchdog reset.
The worker supplies the exact per-job file; arbitrary paths are not accepted by ingestion.
"""
import argparse,json,math,os,re,sqlite3,stat,tempfile,time
from pathlib import Path

LIMIT=4096
LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}")
def validate(x,job):
    if not isinstance(x,dict) or set(x)!={"job_id","completed","total","unit","phase"} or x["job_id"]!=job:return None
    n=x["completed"];t=x["total"]
    if type(n) is not int or type(t) is not int or not 0<=n<=t<=10**12 or t==0:return None
    if any(not isinstance(x[k],str) or not LABEL.fullmatch(x[k]) for k in ("unit","phase")):return None
    return x

def report(completed,total,unit="units",phase="processing"):
    """Call from a workload after its actual unit has completed successfully.
    Requires worker-provided environment; standalone invocation cannot register a job.
    """
    path=os.environ.get("ACP_PROGRESS_FILE");job=os.environ.get("ACP_JOB_ID")
    if not path or not job:raise RuntimeError("No ACP progress channel")
    x=validate(dict(job_id=job,completed=completed,total=total,unit=unit,phase=phase),job)
    if x is None:raise ValueError("Invalid progress declaration")
    dest=Path(path);payload=json.dumps(x,separators=(",",":")).encode("ascii")
    with tempfile.NamedTemporaryFile(prefix="progress-",dir=dest.parent,delete=False) as f:
        tmp=Path(f.name);f.write(payload);f.flush()
    try:
        for attempt in range(5):
            try:os.replace(tmp,dest);break
            except PermissionError:
                if attempt==4:raise
                time.sleep(.02)
    finally:tmp.unlink(missing_ok=True)

def read(path,job):
    try:
        # Never open a user-specified path or traverse a reparse point.
        parent=path.parent.stat(follow_symlinks=False)
        before=path.stat(follow_symlinks=False)
        def reparse(s):return bool(getattr(s,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024))
        if reparse(parent) or not stat.S_ISDIR(parent.st_mode) or reparse(before) or not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>LIMIT:return None
        fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0))
        try:
            actual=os.fstat(fd)
            if (actual.st_dev,actual.st_ino)!=(before.st_dev,before.st_ino) or not stat.S_ISREG(actual.st_mode) or actual.st_nlink!=1 or actual.st_size>LIMIT:return None
            raw=os.read(fd,LIMIT+1)
        finally:os.close(fd)
        if len(raw)>LIMIT:return None
        return validate(json.loads(raw),job)
    except (OSError,ValueError,TypeError,UnicodeError):return None

def migrate(d):
    d.execute("""CREATE TABLE IF NOT EXISTS acp_unit_progress(job_id TEXT PRIMARY KEY, completed INTEGER NOT NULL,total INTEGER NOT NULL,unit TEXT NOT NULL,phase TEXT NOT NULL,advanced REAL NOT NULL,updated REAL NOT NULL,samples TEXT NOT NULL)""")

def observe(d,job,record,now=None):
    record=validate(record,job)
    if record is None:return False
    now=time.time() if now is None else now
    if not math.isfinite(now):return False
    n,t,u,phase=[record[k] for k in ("completed","total","unit","phase")]
    old=d.execute("SELECT completed,total,unit,phase,advanced,updated,samples FROM acp_unit_progress WHERE job_id=?",(job,)).fetchone()
    if not old:
        d.execute("INSERT INTO acp_unit_progress VALUES(?,?,?,?,?,?,?,?)",(job,n,t,u,phase,now,now,"[]"));return True
    prev,pt,pu,pp,advanced,updated,raw=old
    if t!=pt or u!=pu or n<prev or now<updated:return False
    if n==prev and phase==pp:return False
    samples=json.loads(raw)
    if n>prev:
        if now>advanced:samples=(samples+[[now-advanced,n-prev]])[-20:]
        advanced=now
    d.execute("UPDATE acp_unit_progress SET completed=?,phase=?,advanced=?,updated=?,samples=? WHERE job_id=?",(n,phase,advanced,now,json.dumps(samples,separators=(",",":")),job))
    return True

class Observer:
    def __init__(self,path):self.path=path;self.last=None
    def tick(self,q,j):
        x=read(self.path,j["id"])
        if x is None or x==self.last:return
        try:
            with q.db(True) as d:observe(d,j["id"],x)
            self.last=x
        except (sqlite3.Error,ValueError,TypeError):
            # Optional telemetry must not terminate an otherwise useful job.
            return

def details(d,job):
    row=d.execute("SELECT completed,total,unit,phase,advanced,updated,samples FROM acp_unit_progress WHERE job_id=?",(job,)).fetchone()
    return dict(row) if row else None

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--completed",required=True,type=int);p.add_argument("--total",required=True,type=int);p.add_argument("--unit",default="units");p.add_argument("--phase",default="processing")
    a=p.parse_args();report(a.completed,a.total,a.unit,a.phase)
