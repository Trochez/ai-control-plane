"""Progress-aware, adapter-neutral timeout; structured Forge events are evidence of completed steps.
Opaque output is not progress. Unknown or active process state defers termination.
"""
import hashlib,json,os,time,subprocess
from collections import OrderedDict
from pathlib import Path

POLL=1.0
MAX_LINE=2*1024*1024
MAX_EVENTS=2048
MUTATIONS={"write_file","edit_file","replace_file","apply_patch","str_replace_editor"}
READS={"read_file","list_files","list_directory","search_files","grep","glob","search_text"}

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def file_hash(root,args):
    # Never follow symlinks, reparse points, hardlinks, secret-named paths, or out-of-root paths.
    v=args.get("path",args.get("file_path"))
    if not isinstance(v,str) or not v:return None
    try:
        p=Path(v)
        if not p.is_absolute():p=root/p
        rel=p.relative_to(root)
        if not rel.parts or any(x in (".","..") or x.startswith(".") or x.lower() in ("credentials","secrets","config.json","id_rsa","id_ed25519") for x in rel.parts):return None
        q=root
        for part in rel.parts:
            q=q/part
            if q.is_symlink():return None
            if not q.exists():return "ABSENT"
            st=q.lstat()
            if getattr(st,"st_file_attributes",0)&1024:return None
        if not q.is_file() or q.stat().st_nlink!=1 or q.stat().st_size>16*1024*1024:return None
        return hashlib.sha256(q.read_bytes()).hexdigest()
    except (OSError,ValueError):return None

class RepeatDiagnostic:
    """Bounded advisory state. Never counts as progress or authorizes termination."""
    def __init__(self,capacity=256,threshold=4,window=300,clock=time.monotonic):
        self.capacity=capacity;self.threshold=threshold;self.window=window;self.clock=clock
        self.calls=OrderedDict();self.last=None;self.generation=0
    def observe(self,sig,failed):
        now=self.clock();key=(sig,failed);old=self.calls.pop(key,None)
        n=old[0]+1 if old and now-old[1]<=self.window else 1
        self.calls[key]=(n,now)
        while len(self.calls)>self.capacity:self.calls.popitem(last=False)
        if n>=self.threshold:
            self.last={"kind":"REPEATED_TOOL_FAILURE" if failed else "REPEATED_TOOL_COMPLETION",
                       "count":n,"signature":sig,"observed":time.time()}
            self.generation+=1
    def progress(self):
        # A distinct verified progress event breaks the observed repetition episode.
        self.calls.clear()
        if self.last is not None:self.last=None;self.generation+=1
    def details(self):
        return dict(self.last) if self.last else None

def migrate(db):
    db.execute('CREATE TABLE IF NOT EXISTS acp_watchdog_diagnostic(job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, count INTEGER NOT NULL, signature TEXT NOT NULL, observed REAL NOT NULL)')

def persist(db,job,diagnostic):
    if diagnostic is None:
        db.execute('DELETE FROM acp_watchdog_diagnostic WHERE job_id=?',(job,));return
    db.execute('INSERT OR REPLACE INTO acp_watchdog_diagnostic VALUES(?,?,?,?,?)',(job,diagnostic['kind'],diagnostic['count'],diagnostic['signature'],diagnostic['observed']))

def diagnostic(db,job):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='acp_watchdog_diagnostic'").fetchone():return None
    row=db.execute('SELECT kind,count,signature,observed FROM acp_watchdog_diagnostic WHERE job_id=?',(job,)).fetchone()
    return dict(zip(('kind','count','signature','observed'),row)) if row else None

class ForgeEvidence:
    def __init__(self,root,session):
        self.root=Path(root).resolve();self.session=session
        self.pending={};self.seen=set();self.artifacts=set();self.repeats=RepeatDiagnostic()
        self.count=0;self.offset=0;self.discard=False;self.backlog=False;self.records=[]
    def event(self,e):
        if not isinstance(e,dict) or e.get("session_id")!=self.session:return False
        msg=e.get("message")
        if not isinstance(msg,dict) or not isinstance(msg.get("content"),list):return False
        advanced=False
        for b in msg["content"]:
            if not isinstance(b,dict):continue
            if e.get("type")=="assistant" and b.get("type")=="tool_use":
                i,n,a=b.get("id"),b.get("name"),b.get("input")
                if not isinstance(i,str) or not isinstance(n,str) or not isinstance(a,dict) or len(self.pending)>=128:continue
                self.pending[i]=(n,digest([n,a]),{k:a[k] for k in ("path","file_path") if k in a})
            elif e.get("type")=="user" and b.get("type")=="tool_result":
                i=b.get("tool_use_id")
                if not isinstance(i,str):continue
                call=self.pending.pop(i,None)
                if not call:continue
                n,sig,a=call
                if b.get("tool_name",n)!=n:continue
                if b.get("is_error") is True:
                    self.repeats.observe(sig,True);continue
                if b.get("is_error") is not False:continue
                if sig in self.seen:
                    self.repeats.observe(sig,False);continue
                # Unique successfully completed read/search is an observed execution step,
                # not proof of overall task completion. Writes need a new on-disk digest.
                if n in MUTATIONS:
                    after=file_hash(self.root,a)
                    if after in (None,"ABSENT"):continue
                    key=digest([a.get("path",a.get("file_path")),after])
                    if key in self.artifacts:
                        self.repeats.observe(sig,False);continue
                    self.artifacts.add(key)
                elif n not in READS:continue
                self.seen.add(sig);self.count+=1;advanced=True;self.repeats.progress()
                self.records.append((self.count,'artifact_observed' if n in MUTATIONS else 'tool_completed',sig,after if n in MUTATIONS else None))
                if len(self.records)>4096:self.records=self.records[-4096:]
        return advanced
    def consume(self,path):
        advanced=False;self.backlog=False
        try:
            with open(path,"rb") as f:
                f.seek(self.offset)
                for _ in range(MAX_EVENTS):
                    pos=f.tell();line=f.readline(MAX_LINE+1)
                    if not line:break
                    if self.discard or len(line)>MAX_LINE:
                        self.discard=not line.endswith(b"\n")
                        self.offset=f.tell();continue
                    if not line.endswith(b"\n"):
                        self.offset=pos;break
                    self.offset=f.tell()
                    try:e=json.loads(line)
                    except (ValueError,UnicodeError):continue
                    advanced=self.event(e) or advanced
                else:self.backlog=True
        except OSError:self.backlog=True
        return advanced

class ProcessProbe:
    """Sampling must show quiescence. Access denied or active child/network defers."""
    def __init__(self,pid):
        self.root=None;self.previous=None
        try:
            import psutil
            self.ps=psutil;self.root=psutil.Process(pid);self.born=self.root.create_time()
        except Exception:self.root=None
    def sample(self):
        if self.root is None:return None
        try:
            if not self.root.is_running() or self.root.create_time()!=self.born:return None
            children=self.root.children(recursive=True)
            current={}
            busy=bool(children)
            for p in [self.root]+children:
                key=(p.pid,p.create_time())
                cpu=p.cpu_times();io=p.io_counters()
                current[key]=(cpu.user+cpu.system,io.read_bytes+io.write_bytes)
                # A network wait is legitimate until separately proved otherwise.
                if any(c.status in ("ESTABLISHED","SYN_SENT","SYN_RECV","CLOSE_WAIT") for c in p.net_connections(kind="inet")):busy=True
            old=self.previous;self.previous=current
            if old is None or set(old)!=set(current):return None
            if any(v[0]-old[k][0]>=.05 or v[1]!=old[k][1] for k,v in current.items()):busy=True
            return not busy
        except Exception:
            self.previous=None
            return None

class Inactivity:
    def __init__(self,seconds,clock=time.monotonic,quiet_seconds=60):
        self.seconds=seconds;self.clock=clock;self.last=clock()
        self.quiet_required=min(seconds,quiet_seconds);self.quiet_since=None
    def progress(self):
        self.last=self.clock();self.quiet_since=None
    def decide(self,quiet):
        now=self.clock()
        if now-self.last<self.seconds:
            self.quiet_since=None;return "RUNNING"
        if quiet is not True:
            self.quiet_since=None;return "DEFERRED_ACTIVE_OR_UNKNOWN"
        if self.quiet_since is None:self.quiet_since=now
        return "TIMED_OUT" if now-self.quiet_since>=self.quiet_required else "CONFIRMING_QUIET"

def wait(p,seconds,evidence,path,report,interval=POLL,stop=None,tick=None):
    clock=Inactivity(seconds)
    probe=ProcessProbe(p.pid)
    progress_at=None
    last_report=0;last_state=None;last_generation=-1
    while True:
        advanced=bool(evidence and evidence.consume(path))
        if advanced:
            clock.progress();progress_at=time.time()
        if tick:tick()
        code=p.poll()
        if code is None and stop is not None and stop():
            report("STOP_REQUESTED",progress_at,evidence.count if evidence else 0,clock.clock()-clock.last)
            return p.poll(),"STOP_REQUESTED"
        state="EXITED" if code is not None else clock.decide(probe.sample() if clock.clock()-clock.last>=seconds else None)
        if evidence and evidence.backlog and state=="TIMED_OUT":state="DEFERRED_ACTIVE_OR_UNKNOWN";clock.quiet_since=None
        now=time.time()
        generation=evidence.repeats.generation if evidence else 0
        if advanced or generation!=last_generation or state!=last_state or now-last_report>=30:
            report(state,progress_at,evidence.count if evidence else 0,clock.clock()-clock.last)
            last_report=now;last_state=state;last_generation=generation
        if code is not None:return code,False
        if state=="TIMED_OUT":
            # Last process poll guards exit race; caller retains the old process-tree termination policy.
            code=p.poll()
            return (code,False) if code is not None else (None,True)
        try:p.wait(timeout=interval)
        except subprocess.TimeoutExpired:pass
