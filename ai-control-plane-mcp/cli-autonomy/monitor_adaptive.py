"""ACP live monitor V8. Read-only, active/queued work, differential terminal redraw."""
from __future__ import annotations
import argparse, collections, contextlib, datetime as dt, io, json, math, os, re, shutil, sqlite3, statistics, sys, time, textwrap, tempfile, stat
from pathlib import Path
ACTIVE={"RUNNING","QUEUED"}
FINAL={"SUCCEEDED","FAILED","TIMED_OUT","INTERRUPTED","CANCELLED","BLOCKED"}
BAD=FINAL-{"SUCCEEDED"}
def elapsed(x):
    if x is None or not math.isfinite(x):return "N/D"
    h,r=divmod(max(0,int(x)),3600);m,s=divmod(r,60)
    return f"{h:02}:{m:02}:{s:02}"
def stamp(x):return dt.datetime.fromtimestamp(x).strftime("%H:%M:%S") if x else "N/D"
def bar(n,t,width=20):
    if not t:return "["+"?"*width+"]"
    a=max(0,min(width if n>=t else max(0,width-1),round(width*n/t)))
    return "["+"#"*a+"-"*(width-a)+"]"
def moving_bar(now,width=20):
    """Indeterminate indicator; position is not a completion estimate."""
    n=int(now)%max(1,2*(width-3))
    n=min(n,2*(width-3)-n)
    return "["+"-"*n+"==="+"-"*(width-3-n)+"]"

def display_progress(j,now):
    """Display-only estimate; native tool events are never functional units."""
    if j["status"]=="QUEUED":return 0.0,"queued",0,0
    units=j.get("units") or {}
    if type(units.get("completed")) is int and type(units.get("total")) is int and units["total"]>0:
        raw=max(0,units["completed"]);total=units["total"]
        return min(99.0,100*raw/total),"declared units",raw,total
    duration=max(0,now-(j.get("started") or j["created"]))
    eta=(j.get("eta") or (None,))[0]
    if eta is not None and math.isfinite(eta) and eta>=0:
        return min(95.0,100*duration/max(1,duration+eta)),"ETA historico; confianza baja",None,None
    return min(90.0,100*duration/(duration+300)),"heuristica temporal 300s; confianza muy baja",None,None

class NativeActivity:
    """Read only Forge event metadata from the current job's own temporary stream.
    No tool arguments, text, outputs or environment values are displayed.
    Tool completions are not semantic work units and cannot reset the watchdog.
    """
    MAX_IDS=8192
    MAX_READ=2*1024*1024
    MAX_LINE=2*1024*1024
    def __init__(self,session):
        self.session=session;self.calls={};self.offset=0;self.identity=None
        self.last=None;self.last_tool=None;self.discard=False;self.partial=False
        self.events=0;self.incomplete=False
    def event(self,e):
        if not isinstance(e,dict) or e.get("session_id")!=self.session:return
        msg=e.get("message")
        if not isinstance(msg,dict) or not isinstance(msg.get("content"),list):return
        for item in msg["content"]:
            if not isinstance(item,dict):continue
            if e.get("type")=="assistant" and item.get("type")=="tool_use":
                i=item.get("id");name=item.get("name")
                if not isinstance(i,str) or not 1<=len(i)<=256 or not isinstance(name,str):continue
                if i not in self.calls:
                    if len(self.calls)>=self.MAX_IDS:self.incomplete=True;continue
                    self.calls[i]=[name if re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}",name) else "tool",None]
                    self.last_tool=self.calls[i][0];self.events+=1
            elif e.get("type")=="user" and item.get("type")=="tool_result":
                i=item.get("tool_use_id")
                if not isinstance(i,str):continue
                call=self.calls.get(i)
                if call is None or call[1] is not None:continue
                if item.get("tool_name",call[0])!=call[0]:continue
                error=item.get("is_error")
                if type(error) is not bool:continue
                call[1]="error" if error else "ok";self.last_tool=call[0];self.events+=1
    def consume(self,path):
        before=path.lstat()
        if not regular_stream(before):raise ValueError("unsafe stream file")
        ident=(before.st_dev,before.st_ino)
        if self.identity is not None and (self.identity!=ident or before.st_size<self.offset):
            raise ValueError("stream changed")
        self.identity=ident
        old=self.events;used=0;self.partial=False
        with open(path,"rb") as f:
            opened=os.fstat(f.fileno())
            if not regular_stream(opened) or (opened.st_dev,opened.st_ino)!=ident:raise ValueError("stream identity changed")
            f.seek(self.offset)
            while used<self.MAX_READ:
                pos=f.tell();line=f.readline(self.MAX_LINE+1)
                if not line:break
                used+=len(line)
                if self.discard or len(line)>self.MAX_LINE:
                    self.discard=not line.endswith(b"\n");self.offset=f.tell();self.incomplete=True;continue
                if not line.endswith(b"\n"):
                    self.offset=pos;break
                self.offset=f.tell()
                try:e=json.loads(line)
                except (ValueError,UnicodeError):self.incomplete=True;continue
                self.event(e)
        self.partial=self.offset<before.st_size
        if self.events!=old:self.last=before.st_mtime
    def summary(self):
        total=len(self.calls);ok=sum(v[1]=="ok" for v in self.calls.values());errors=sum(v[1]=="error" for v in self.calls.values())
        return dict(issued=total,ok=ok,errors=errors,pending=total-ok-errors,completed=ok+errors,
                    last=self.last,last_tool=self.last_tool,events=self.events,partial=self.partial or self.incomplete)

def regular_stream(s):
    return stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not getattr(s,"st_file_attributes",0)&1024

def native_stream(j,proc,cache):
    """Bind stream to verified process birth and current ACP job identity.
    Only the fixed stdout filename under the local temp root is accepted.
    Returns None rather than guessing on access denied or unsupported adapter.
    """
    if j["adapter"]!="forge" or not proc or not proc.get("strict") or not j.get("native_session"):return None,None
    try:
        import psutil
        p=psutil.Process(proc["pid"])
        if p.create_time()!=proc["born"] or not p.is_running():return None,None
        env=p.environ()
        if env.get("ACP_JOB_ID")!=j["id"]:return None,None
        progress=Path(env.get("ACP_PROGRESS_FILE",""))
        root=Path(tempfile.gettempdir()).resolve()
        if not progress.is_absolute() or progress.name!="progress.json" or progress.parent.parent!=root or not re.fullmatch(r"acp-job-[A-Za-z0-9_]{1,40}",progress.parent.name):return None,None
        for a in [*reversed(progress.parent.parents),progress.parent]:
            st=a.lstat()
            if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&1024:return None,None
        if p.create_time()!=proc["born"] or not p.is_running():return None,None
        path=progress.parent/"stdout"
        reader=cache if isinstance(cache,NativeActivity) and cache.session==j["native_session"] else NativeActivity(j["native_session"])
        reader.consume(path)
        return reader.summary(),reader
    except Exception:return None,None

def qtile(x,p):
    a=sorted(x);i=(len(a)-1)*p;k=int(i)
    return a[k]+(a[min(k+1,len(a)-1)]-a[k])*(i-k)
def safe(x,limit=160):
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", " ",str(x))[:limit]
def dbpath(config=None):
    default=(Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"/"config.json") if os.name=="nt" else Path.home()/".config"/"acp-cli-autonomy"/"config.json"
    c=json.loads(Path(config or os.environ.get("ACP_CONFIG") or default).read_text(encoding="utf-8-sig"))
    return Path(c["state_dir"])/"jobs-v2.sqlite3",c
@contextlib.contextmanager
def readonly(path):
    with contextlib.closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)) as d:
        d.row_factory=sqlite3.Row;d.execute("PRAGMA query_only=ON");d.execute("BEGIN")
        try:yield d
        finally:d.rollback()
def tables(d):return {r[0] for r in d.execute("SELECT name FROM sqlite_master WHERE type='table'")}
def rowdict(r):return dict(r) if r else {}
def estimate(samples,age=0):
    """Historical conditional residual. Not a calibrated predictive interval."""
    a=[float(x) for x in samples if x is not None and math.isfinite(x) and x>0]
    if len(a)<5:return None
    tail=[v-age for v in a if v>age]
    if len(tail)<3:return None
    return (statistics.median(tail),qtile(tail,.1),qtile(tail,.9),len(tail))
def historical(d,j,now,tab,exact=True):
    if "job_watchdog" not in tab:return None
    if j["status"]=="RUNNING" and not j.get("started"):return None
    where="AND j.prompt=(SELECT prompt FROM jobs WHERE id=?)" if exact else ""
    args=(j["workspace"],j["adapter"],j["id"])+( (j["id"],) if exact else ())
    samples=[r[0] for r in d.execute("""SELECT j.finished-w.started FROM jobs j JOIN job_watchdog w ON w.job=j.id
        WHERE j.workspace=? AND j.adapter=? AND j.id!=? AND j.status='SUCCEEDED' AND j.finished>w.started
        """+where+" ORDER BY j.finished DESC LIMIT 100",args)]
    age=max(0,now-j["started"]) if j["status"]=="RUNNING" else 0
    return estimate(samples,age)
def checkpoint_eta(d,j,now,tab):
    if j["status"]!="RUNNING" or "acp_job_checkpoints" not in tab:return None
    cols={r[1] for r in d.execute("PRAGMA table_info(acp_job_checkpoints)")}
    if "evidence_hash" not in cols:return None
    last=d.execute("SELECT observed,kind,evidence_hash FROM acp_job_checkpoints WHERE job_id=? ORDER BY step DESC LIMIT 1",(j["id"],)).fetchone()
    if not last or not last["evidence_hash"] or not 0<=now-last["observed"]:return None
    vals=[r[0] for r in d.execute("""SELECT j.finished-MAX(e.observed) FROM jobs j JOIN acp_job_checkpoints e ON e.job_id=j.id
      WHERE j.status='SUCCEEDED' AND j.id!=? AND j.workspace=? AND j.adapter=? AND j.prompt=(SELECT prompt FROM jobs WHERE id=?)
      AND e.kind=? AND e.evidence_hash=? AND j.finished>e.observed
      GROUP BY j.id ORDER BY j.finished DESC LIMIT 100""",(j["id"],j["workspace"],j["adapter"],j["id"],last["kind"],last["evidence_hash"]))]
    return estimate(vals,now-last["observed"])
def unit_eta(record,now):
    """Reported workload units, not verified semantic completion."""
    if not record or record["completed"]>=record["total"]:return None
    try:intervals=json.loads(record["samples"])
    except (TypeError,ValueError):return None
    if not isinstance(intervals,list):return None
    rates=[];gaps=[]
    for pair in intervals:
        if not isinstance(pair,list) or len(pair)!=2:continue
        seconds,units=pair
        if type(seconds) not in (int,float) or type(units) is not int or not math.isfinite(seconds) or seconds<=0 or units<=0:continue
        rates.append(seconds/units);gaps.append(seconds)
    if len(rates)<3 or not 0<=now-record["advanced"]<=max(60,3*statistics.median(gaps)):return None
    remaining=record["total"]-record["completed"]
    return (remaining*statistics.median(rates),remaining*qtile(rates,.1),remaining*qtile(rates,.9),len(rates))
def observed_rate(times,now,remaining):
    """Empirical completion rate; only a projection, not heterogeneous task ETA."""
    t=sorted(float(x) for x in times if x and x<=now)
    if len(t)<4 or remaining<=0:return None
    gaps=[b-a for a,b in zip(t,t[1:]) if b-a>=.05]
    if len(gaps)<3:return None
    # Staleness must not produce an ever more optimistic projection.
    if now-t[-1]>max(60,3*statistics.median(gaps)):return None
    return (remaining*statistics.median(gaps),remaining*qtile(gaps,.1),remaining*qtile(gaps,.9),len(gaps))
def critical(nodes,durations,edges,external):
    """Dependency-only and same-workspace serialization lower bound."""
    ids={n["id"] for n in nodes}
    if external or any(durations.get(i) is None for i in ids):return None
    parents={i:[] for i in ids};children={i:[] for i in ids}
    for child,parent in edges:
        if child in ids and parent in ids:
            parents[child].append(parent);children[parent].append(child)
    deg={i:len(parents[i]) for i in ids};ready=collections.deque(i for i in ids if not deg[i]);end={}
    while ready:
        i=ready.popleft();end[i]=durations[i]+max((end[p] for p in parents[i]),default=0)
        for child in children[i]:
            deg[child]-=1
            if deg[child]==0:ready.append(child)
    if len(end)!=len(ids):return None
    work=collections.defaultdict(float)
    for n in nodes:work[n["workspace"]]+=durations[n["id"]]
    return max(max(end.values(),default=0),max(work.values(),default=0))
def graph_snapshot(d,gid,now,tab):
    nodes=[dict(r) for r in d.execute("""SELECT j.id,j.workspace,j.adapter,j.status,j.created,j.finished,w.started,n.name,n.signature
        FROM acp_graph_nodes n JOIN jobs j ON j.id=n.job_id LEFT JOIN job_watchdog w ON w.job=j.id
        WHERE n.graph_id=? ORDER BY n.name""",(gid,))]
    if not nodes:return None
    counts=collections.Counter(n["status"] for n in nodes);ids={n["id"] for n in nodes}
    edge=[(r[0],r[1],r[2]) for r in d.execute("""SELECT e.job_id,e.prerequisite,p.status FROM acp_graph_edges e
        JOIN acp_graph_nodes n ON n.job_id=e.job_id LEFT JOIN jobs p ON p.id=e.prerequisite WHERE n.graph_id=?""",(gid,))]
    bad=sum(counts[s] for s in BAD);remaining=sum(counts[s] for s in ACTIVE)
    external=any(c in ids and p not in ids and s!="SUCCEEDED" for c,p,s in edge)
    bounds=[{}, {}, {}]
    for n in nodes:
        if n["status"]=="SUCCEEDED":est=(0,0,0,0)
        elif n["status"] in ACTIVE:est=checkpoint_eta(d,n,now,tab) or historical(d,n,now,tab,True)
        else:est=None
        for k in range(3):bounds[k][n["id"]]=est[k] if est else None
    estimates=[critical(nodes,b,[(c,p) for c,p,s in edge],external) for b in bounds] if not bad else [None]*3
    rate=observed_rate([n["finished"] for n in nodes if n["status"]=="SUCCEEDED"],now,remaining) if not bad and not external else None
    return dict(id=gid,total=len(nodes),counts=counts,remaining=remaining,bad=bad,estimate=estimates if estimates[0] is not None else None,rate=rate,external=external,nodes=nodes)
def snapshot(path,now,tracked=(),job_id=None,workspace=None,graph_id=None):
    with readonly(path) as d:
        tab=tables(d);wd="job_watchdog" in tab;life="acp_job_lifecycle" in tab;graphs={"acp_graph_nodes","acp_graph_edges","job_watchdog"}<=tab
        fields="j.id,j.workspace,j.adapter,j.status,j.created,j.finished,j.code"
        jobcols={r[1] for r in d.execute("PRAGMA table_info(jobs)")}
        sessioncols={r[1] for r in d.execute("PRAGMA table_info(sessions)")} if "sessions" in tab else set()
        native="session" in jobcols and {"id","native_id"}<=sessioncols
        fields+=",COALESCE(s.native_id,j.session) AS native_session" if native else ",NULL AS native_session"
        fields+=",w.pid,w.started,w.last_progress,w.steps,w.idle_seconds,w.state AS watchdog,w.observed" if wd else ",NULL AS pid,NULL AS started,NULL AS last_progress,NULL AS steps,NULL AS idle_seconds,NULL AS watchdog,NULL AS observed"
        fields+=",l.phase,l.attempts,l.not_before,l.pid AS life_pid,l.born,l.updated,l.metrics" if life else ",NULL AS phase,NULL AS attempts,NULL AS not_before,NULL AS life_pid,NULL AS born,NULL AS updated,NULL AS metrics"
        fields+=",n.graph_id,n.name AS node_name" if graphs else ",NULL AS graph_id,NULL AS node_name"
        joins=(" LEFT JOIN job_watchdog w ON w.job=j.id" if wd else "")+(" LEFT JOIN acp_job_lifecycle l ON l.job_id=j.id" if life else "")+(" LEFT JOIN acp_graph_nodes n ON n.job_id=j.id" if graphs else "")
        if native:joins+=" LEFT JOIN sessions s ON s.id=j.session"
        active=[dict(r) for r in d.execute("SELECT "+fields+" FROM jobs j"+joins+" WHERE j.status IN ('RUNNING','QUEUED') ORDER BY CASE j.status WHEN 'RUNNING' THEN 0 ELSE 1 END,j.created,j.id")]
        selected=[j for j in active if (not job_id or j["id"]==job_id) and (not workspace or j["workspace"]==workspace) and (not graph_id or j["graph_id"]==graph_id)]
        metas=dict(d.execute("SELECT key,value FROM meta WHERE key IN ('heartbeat','watchdog_mode','adaptive_runtime','worker_identity','active_adapter','preferred_adapter')"))
        blocked={r[0] for r in d.execute("SELECT DISTINCT workspace FROM jobs WHERE status IN ('INTERRUPTED','TIMED_OUT') AND id NOT IN (SELECT job FROM recovery)")}
        gids={j["graph_id"] for j in selected if j["graph_id"]}
        if graph_id and graphs:gids.add(graph_id)
        gs={g:graph_snapshot(d,g,now,tab) for g in sorted(gids)} if graphs else {}
        gs={k:v for k,v in gs.items() if v}
        calibration_budget=4
        for j in selected:
            j["eta"]=None;j["eta_basis"]=None;j["eta_quality"]=None
            if j["status"]=="RUNNING":
                j["eta"]=checkpoint_eta(d,j,now,tab);j["eta_basis"]="checkpoint equivalente + mismo prompt/workspace/CLI"
                if j["eta"] is None:j["eta"]=historical(d,j,now,tab,True);j["eta_basis"]="mismo prompt/workspace/CLI"
                if j["eta"] is None:j["eta"]=historical(d,j,now,tab,False);j["eta_basis"]="mismo workspace/CLI; tareas no equivalentes"
            if j["eta"] and calibration_budget>0:
                try:
                    from eta_calibration import quality
                    j["eta_quality"]=quality(d,j,now)
                    if j["eta_quality"]:calibration_budget-=1
                except (sqlite3.Error,ValueError,TypeError,KeyError,ImportError):pass
            j["deps"]=[]
            if graphs:
                j["deps"]=[dict(r) for r in d.execute("""SELECT e.prerequisite,p.status,n.name FROM acp_graph_edges e LEFT JOIN jobs p ON p.id=e.prerequisite LEFT JOIN acp_graph_nodes n ON n.job_id=e.prerequisite WHERE e.job_id=? AND (p.status IS NULL OR p.status!='SUCCEEDED')""",(j["id"],))]
            j["checkpoints"]=0;j["evidence"]=[]
            if "acp_job_checkpoints" in tab:
                j["checkpoints"]=d.execute("SELECT count(*) FROM acp_job_checkpoints WHERE job_id=?",(j["id"],)).fetchone()[0]
                j["evidence"]=[dict(r) for r in d.execute("SELECT step,observed,kind,artifact_hash FROM acp_job_checkpoints WHERE job_id=? ORDER BY step DESC LIMIT 3",(j["id"],))]
            j["units"]={}
            if "acp_unit_progress" in tab:j["units"]=rowdict(d.execute("SELECT completed,total,unit,phase,advanced,updated,samples FROM acp_unit_progress WHERE job_id=?",(j["id"],)).fetchone())
            j["diagnostic"]={}
            if "acp_watchdog_diagnostic" in tab:j["diagnostic"]=rowdict(d.execute("SELECT kind,count,observed FROM acp_watchdog_diagnostic WHERE job_id=?",(j["id"],)).fetchone())
            j["stop"]={}
            if "acp_stop_requests" in tab:j["stop"]=rowdict(d.execute("SELECT state,requested FROM acp_stop_requests WHERE job_id=?",(j["id"],)).fetchone())
            j["backoff"]={}
            if "acp_provider_backoff" in tab:j["backoff"]=rowdict(d.execute("SELECT until_ts,probe_job FROM acp_provider_backoff WHERE adapter=?",(j["adapter"],)).fetchone())
        ended={};active_ids={j["id"] for j in active}
        for jid in set(tracked)|({job_id} if job_id else set()):
            if jid not in active_ids:
                r=d.execute("SELECT id,workspace,adapter,status,finished,code FROM jobs WHERE id=?",(jid,)).fetchone()
                if r and r["status"] in FINAL:ended[jid]=dict(r)
        return dict(active=active,selected=selected,meta=metas,blocked=blocked,graphs=gs,ended=ended)
def sample(j):
    """OS activity only. Strict PID/birth when lifecycle is available."""
    pid=j.get("life_pid") or j.get("pid");birth=j.get("born");start=j.get("started")
    if not pid or (birth is None and start is None):return None
    try:
        import psutil
        p=psutil.Process(pid);b=p.create_time()
        if not p.is_running() or p.status()==psutil.STATUS_ZOMBIE:return None
        if birth is not None and b!=birth:return None
        if birth is None and abs(b-start)>10:return None
        members={};process_meta={};net=0;net_known=True;rss=0
        for x in [p]+p.children(recursive=True):
            try:
                with x.oneshot():
                    ident=(x.pid,x.create_time());cpu=x.cpu_times();rss+=x.memory_info().rss
                    try:i=x.io_counters();read,write=i.read_bytes,i.write_bytes
                    except (AttributeError,psutil.Error,OSError):read=write=None
                    members[ident]=(cpu.user+cpu.system,read,write)
                    process_meta[ident]=(x.name(),x.status())
                try:net+=sum(c.status in ("ESTABLISHED","SYN_SENT","SYN_RECV") for c in x.net_connections(kind="inet"))
                except (psutil.Error,OSError):net_known=False
            except (psutil.Error,OSError):return None
        return dict(pid=pid,born=b,strict=birth is not None,members=members,process_meta=process_meta,root_status=process_meta[(pid,b)][1],rss=rss,net=net if net_known else None)
    except Exception:return None
def activity(previous,current,seconds):
    if not previous or not current or seconds<=0 or set(previous["members"])!=set(current["members"]):return None
    vals=[]
    for k in range(3):
        old=[previous["members"][i][k] for i in current["members"]];new=[current["members"][i][k] for i in current["members"]]
        if any(x is None for x in old+new) or any(b<a for a,b in zip(old,new)):vals.append(None)
        else:vals.append((sum(new)-sum(old))/seconds)
    return tuple(vals)
def worker_health(meta,now):
    hb=float(meta.get("heartbeat",0));identity=json.loads(meta.get("worker_identity","null"))
    fresh=0<=now-hb<15
    if identity:
        try:
            import psutil
            p=psutil.Process(identity["pid"]);fresh=fresh and p.is_running() and p.create_time()==identity["born"]
        except Exception:fresh=False
    return fresh,hb,identity or {}
def fmt_eta(est,now):
    return f"{elapsed(est[0])} | rango empirico {elapsed(est[1])}-{elapsed(est[2])} | ~{stamp(now+est[0])}"
def render(s,c,now,previous,details=False,job_id=None):
    global_active=s["active"];jobs=s["selected"];meta=s["meta"];graphs=s["graphs"]
    alive,hb,ident=worker_health(meta,now)
    rt=json.loads(meta.get("adaptive_runtime","{}"));policy=c.get("adaptive_scheduler",c.get("workers"))
    adaptive=isinstance(policy,dict);target=rt.get("target") if 0<=now-rt.get("observed",0)<15 else None
    running=sum(j["status"]=="RUNNING" for j in global_active);queued=len(global_active)-running
    header=[f"ACP LIVE V8  |  {stamp(now)}  |  SOLO LECTURA  |  Ctrl+C cierra el monitor",
      f"Supervisor: {'ACTIVO' if alive else 'NO VERIFICADO'} | v{safe(ident.get('version','N/D'))} | PID {ident.get('pid','N/D')} | heartbeat {elapsed(now-hb if hb else None)}",
      f"Workers activos {running} | En espera {queued} | Maximo fijo: {policy.get('maximum') if adaptive and policy.get('maximum') is not None else 'NINGUNO' if adaptive else policy} | Objetivo: {target if target is not None else 'N/D'}",
      f"CLI activo: {safe(meta.get('active_adapter',c.get('default_adapter','N/D')))} | Preferido: {safe(meta.get('preferred_adapter',c.get('preferred_adapter','N/D')))} | Bloqueos: {len(s['blocked'])}"]
    try:
        import psutil
        mem=psutil.virtual_memory();header.append(f"Host CPU {psutil.cpu_percent(interval=.1 if 'tracked' not in previous else None):.1f}% | RAM {mem.percent:.1f}% | Libre {mem.available/2**30:.2f} GiB")
    except Exception:pass
    cards=[]
    for gid,g in graphs.items():
        k=g["counts"]["SUCCEEDED"];n=g["total"]
        if not g["remaining"] and not job_id and not previous.get("explicit_graph"):continue
        a=[f"GRAFO {gid} | {bar(k,n)} {100*k/n:.1f}% tareas OK ({k}/{n})",
           f"  Activas {g['counts']['RUNNING']} | En espera {g['counts']['QUEUED']} | No exitosas {g['bad']}"]
        if g["bad"]:a.append("  ETA: N/D (grafo con fallos o cancelaciones)")
        elif g["remaining"]==0:a.append("  ETA: terminado")
        elif g["estimate"]:a.append("  ETA dependencias/serializacion: "+fmt_eta(g["estimate"],now)+" | cota orientativa, no incluye esperas adicionales")
        elif g["rate"]:a.append("  Proyeccion por ritmo de tareas: "+fmt_eta(g["rate"],now)+f" | baja confianza, n={g['rate'][3]} intervalos; mezcla futura similar")
        else:a.append("  ETA: N/D (dependencias externas o datos comparables insuficientes)")
        cards.append(a)
    current={}
    for j in jobs:
        k=j["id"];state=j["status"];old=previous.get(k,{});proc=sample(j) if state=="RUNNING" else None
        rate=activity(old.get("proc"),proc,now-old.get("time",now)) if proc else None
        cli,reader=native_stream(j,proc,old.get("native_reader")) if state=="RUNNING" else (None,None)
        current[k]={"proc":proc,"time":now,"steps":j.get("steps"),"checkpoints":j["checkpoints"],"observed":j.get("observed"),"units":j["units"].get("completed"),"native_reader":reader,"cli_events":cli["events"] if cli else None}
        duration=now-(j.get("started") or j["created"]);last=j.get("last_progress")
        title=f"{state}  {safe(j['workspace'])}/{safe(j['adapter'])}  |  {k}"
        if j.get("node_name"):title+=" | "+safe(j["node_name"],64)
        a=[title,f"  {'Ejecutando' if state=='RUNNING' else 'En cola'} {elapsed(duration)} | Fase: {safe(j.get('phase') or 'N/D')} | reintentos: {j.get('attempts') or 0}"]
        if state=="QUEUED":
            reasons=[]
            if not alive:reasons.append("supervisor no verificado")
            if j["workspace"] in s["blocked"]:reasons.append("recuperacion requerida")
            if j["deps"]:reasons.append("dependencias: "+", ".join(safe(d.get("name") or d["prerequisite"][:8],30)+":"+safe(d["status"]) for d in j["deps"]))
            if any(x["status"]=="RUNNING" and x["workspace"]==j["workspace"] for x in global_active):reasons.append("workspace ocupado")
            if j.get("not_before") and j["not_before"]>now:reasons.append("reintento en "+elapsed(j["not_before"]-now))
            if j["backoff"].get("until_ts",0)>now:reasons.append("proveedor en cooldown "+elapsed(j["backoff"]["until_ts"]-now))
            elif j["backoff"].get("probe_job"):reasons.append("prueba de recuperacion del proveedor activa")
            if not reasons and running>=1 and rt.get("reason") not in (None,"idle_no_demand","draining"):reasons.append("scheduler: "+safe(rt["reason"]))
            a.append("  Espera: "+("; ".join(reasons) or "admision pendiente (causa especifica no disponible)"))
            a.append(f"  Progreso: {bar(0,100)} 0.0% | en cola")
            a.append("  ETA inicio: N/D")
        else:
            wd_age=now-j["observed"] if j.get("observed") else None
            fresh=wd_age is not None and 0<=wd_age<=45
            idle=max(0,j["idle_seconds"] or 0);timeout=c.get("timeout_seconds",1800)
            delta=(j["steps"]-old["steps"]) if j.get("steps") is not None and old.get("steps") is not None and j["steps"]>=old["steps"] else None
            change=j["checkpoints"]-old.get("checkpoints",j["checkpoints"])
            unit_delta=j["units"].get("completed",0)-old["units"] if j["units"] and old.get("units") is not None else None
            label="PROGRESO OBSERVADO" if delta and delta>0 or change>0 else "PROCESO NO VERIFICADO" if not proc else "ACTIVIDAD SO; progreso funcional desconocido" if rate and any(v is not None and v>0 for v in rate) else "SIN NUEVA EVIDENCIA / posible espera"
            if cli and cli["last"] is not None and 0<=now-cli["last"]<=60:label="ACTIVIDAD CLI RECIENTE; avance global no medido"
            if cli and cli["pending"]:label="LLAMADAS CLI PENDIENTES; posible ejecucion/espera"
            if delta and delta>0 or change>0:label="PROGRESO OBSERVADO"
            if unit_delta is not None and unit_delta>0:label="AVANCE DECLARADO POR CARGA"
            if proc and proc.get("root_status") in ("stopped","tracing-stop"):label="PROCESO SUSPENDIDO POR SO"
            if not alive:label="SUPERVISOR NO VERIFICADO"
            if j["stop"].get("state")=="REQUESTED":label="CANCELACION SOLICITADA"
            a.append(f"  Estado operativo: {label} | Watchdog: {safe(j.get('watchdog') or 'N/D')}")
            if j["diagnostic"]:
                diag=j["diagnostic"];a.append(f"  Alerta no concluyente: {safe(diag['kind'])} x{diag['count']} | hace {elapsed(now-diag['observed'])}; no implica bloqueo")
            a.append(f"  Evidencias: {j['checkpoints']} | Pasos verificados: {j['steps'] if j.get('steps') is not None else 'N/D'} | Delta: {'+'+str(delta) if delta is not None else 'N/D'} | Ultimo: {elapsed(now-last) if last else 'N/D'}")
            a.append(f"  Inactividad registrada: {elapsed(idle) if j.get('idle_seconds') is not None else 'N/D'} / {elapsed(timeout)} | muestra {elapsed(wd_age)} {'vigente' if fresh else 'no vigente'}")
            u=j["units"]
            ue=unit_eta(u,now) if u else None
            if u:
                pct,basis,raw,total=display_progress(j,now)
                a.append(f"  Progreso declarado por carga: {bar(pct,100)} {pct:.1f}% | {raw}/{total} {safe(u['unit'],30)}")
                a.append(f"  Fase declarada: {safe(u['phase'],60)} | ultimo avance {elapsed(now-u['advanced'])} | no equivale a verificacion semantica")
                if u["completed"]==u["total"]:a.append("  Todas las unidades declaradas completas; esperando resultado terminal.")
                if ue:
                    rate_units=(u["total"]-u["completed"])*60/ue[0] if ue[0]>0 else 0
                    a.append(f"  Ritmo mediano: {rate_units:.2f} {safe(u['unit'],30)}/min | Delta unidades: {unit_delta if unit_delta is not None else 'N/D'}")
                    a.append("  ETA por unidades: "+fmt_eta(ue,now)+f" | n={ue[3]} intervalos; ritmo reciente, no calibrado")
                else:a.append("  ETA por unidades: N/D (muestras insuficientes o ritmo obsoleto)")
            else:
                pct,basis,raw,total=display_progress(j,now)
                counts=f" | unidades declaradas {raw}/{total}" if total else ""
                a.append(f"  Progreso estimado: {bar(pct,100)} {pct:.1f}% | {basis}{counts} | solo visualizacion; no prueba cumplimiento")
            if cli and cli["issued"]:
                n=cli["issued"];done=cli["completed"]
                a.append(f"  Llamadas CLI observadas: {bar(done,n)} {100*done/n:.1f}% finalizadas ({done}/{n})"+(" | muestra parcial" if cli["partial"] else ""))
                a.append(f"  CLI: OK {cli['ok']} | errores {cli['errors']} | pendientes {cli['pending']} | ultima: {safe(cli['last_tool'] or 'N/D',32)}")
                a.append(f"  Ultimo evento CLI: {elapsed(now-cli['last']) if cli['last'] else 'N/D'} | no es porcentaje global")
            elif not u and not j["graph_id"]:
                a.append("  Actividad CLI: N/D (sin telemetria nativa observable)")
            if not ue:
                if j["eta"]:
                    a.append("  ETA historico: "+fmt_eta(j["eta"],now)+f" | baja confianza n={j['eta'][3]}, {j['eta_basis']}")
                    quality=j.get("eta_quality")
                    if quality:
                        n=quality["predictions"];coverage=quality["empirical_coverage"]
                        a.append(f"  Backtest retrospectivo a {quality['landmark_seconds']}s: n={n}, cobertura observada "+(f"{100*coverage:.1f}%" if coverage is not None else "N/D")+" | "+("muestra insuficiente" if n<20 else "no garantia prospectiva"))
                else:a.append("  ETA: N/D (duracion comparable insuficiente)")
            if proc:
                a.append(f"  PID {proc['pid']} | hijos SO {len(proc['members'])-1} | RSS {proc['rss']/2**20:.1f} MiB | conexiones {proc['net'] if proc['net'] is not None else 'N/D'}")
                if rate:a.append("  Delta SO: CPU "+(f"{100*rate[0]:.1f}% de un nucleo" if rate[0] is not None else "N/D")+" | lectura "+(f"{rate[1]/1024:.1f} KiB/s" if rate[1] is not None else "N/D")+" | escritura "+(f"{rate[2]/1024:.1f} KiB/s" if rate[2] is not None else "N/D"))
                if details:
                    for ident,values in sorted(proc["members"].items()):a.append(f"    PID {ident[0]} {safe(proc['process_meta'][ident][0],25)} [{safe(proc['process_meta'][ident][1],20)}] | CPU acum {values[0]:.1f}s | IO "+(f"{values[1]/2**20:.1f}/{values[2]/2**20:.1f} MiB" if values[1] is not None and values[2] is not None else "N/D"))
            if details:
                for e in j["evidence"]:a.append(f"    #{e['step']} {stamp(e['observed'])} {safe(e['kind'])}"+(" SHA256 "+safe(e["artifact_hash"][:16])+"..." if e.get("artifact_hash") else ""))
        cards.append(a)
    if not jobs:cards.append(["Sin trabajos activos o en espera en la seleccion."])
    # Show only state transitions observed by this monitor, not a history of jobs.
    notices=previous.get("notices",{})
    for k,j in s["ended"].items():
        if k not in notices and (k in previous.get("tracked",set()) or k==job_id):
            suffix=" | 100% ejecucion finalizada; no certifica objetivo" if j["status"]=="SUCCEEDED" and j["code"]==0 else " | avance final no verificado"
            notices[k]=(now,f"Evento: {safe(j['workspace'])}/{safe(j['adapter'])} {j['status']} | {k} | exit={j['code']}"+suffix)
    notices={k:v for k,v in notices.items() if now-v[0]<=15 or k==job_id}
    footer=[v[1] for v in notices.values()][-2:]
    previous.clear();previous.update(current);previous["tracked"]=set(current);previous["notices"]=notices
    return header,cards,footer

class StableScreen:
    """One alternate-screen entry; update only changed rows, no full clear per refresh."""
    def __init__(self,stream=sys.stdout):
        self.stream=stream;self.old=[];self.enabled=False;self.restore_mode=None;self.size=None
    def __enter__(self):
        if not self.stream.isatty():return self
        if os.name=="nt":
            try:
                import ctypes
                from ctypes import wintypes
                k=ctypes.WinDLL("kernel32",use_last_error=True)
                k.GetStdHandle.argtypes=[wintypes.DWORD];k.GetStdHandle.restype=wintypes.HANDLE
                k.GetConsoleMode.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
                k.SetConsoleMode.argtypes=[wintypes.HANDLE,wintypes.DWORD]
                h=k.GetStdHandle(-11 & 0xffffffff);mode=wintypes.DWORD()
                if not k.GetConsoleMode(h,ctypes.byref(mode)) or not k.SetConsoleMode(h,mode.value|5):return self
                self.restore_mode=(k,h,mode.value)
            except Exception:return self
        elif os.environ.get("TERM")=="dumb":return self
        self.enabled=True;self.stream.write("\x1b[?1049h\x1b[?25l");self.stream.flush();return self
    def draw(self,lines,width,height):
        if not self.enabled:
            self.stream.write("\n".join(lines)+"\n\n");self.stream.flush();return
        new=[safe(x,max(1,width-1)) for x in lines[:height]]
        if self.size!=(width,height):
            # Resize can reflow physical lines. Reset only on a resize, not refresh.
            self.old=[];self.size=(width,height);prefix="\x1b[H\x1b[2J"
        else:prefix=""
        changes=[]
        for i in range(min(height,max(len(new),len(self.old)))):
            val=new[i] if i<len(new) else ""
            if i>=len(self.old) or self.old[i]!=val:
                changes.append(f"\x1b[{i+1};1H"+val+"\x1b[K")
        if prefix or changes:self.stream.write(prefix+"".join(changes));self.stream.flush()
        self.old=new
    def __exit__(self,*args):
        if self.enabled:
            self.stream.write("\x1b[?25h\x1b[?1049l");self.stream.flush()
        if self.restore_mode:
            k,h,mode=self.restore_mode;k.SetConsoleMode(h,mode)
def viewport(header,cards,footer,height,page,now,cycle,width=120):
    height=max(1,height);columns=max(1,width-1)
    def wrap(lines):
        return [part for line in lines for part in (textwrap.wrap(safe(line,2000),width=columns,subsequent_indent="  " if columns>=5 else "",break_long_words=True,break_on_hyphens=False) or [""])]
    head=wrap(header);foot=wrap(footer[-2:]);body=[]
    for card in cards:body.extend([""]+wrap(card))
    # Small terminals must page header/footer content too; otherwise a long
    # wrapped header can consume every physical row and hide all active jobs.
    if len(head)+len(foot)+2>height:
        body=head+body+foot;head=[];foot=[]
    if height==1:
        return [body[((page-1) if page is not None else int(now//cycle))%len(body)] if body else ""]
    available=max(1,height-len(head)-len(foot)-1)
    pages=max(1,math.ceil(len(body)/available))
    index=(page-1 if page is not None else int(now//cycle))%pages
    note=f"Pagina {index+1}/{pages} | rotacion cada {cycle:g}s" if page is None else f"Pagina {index+1}/{pages} | --page para seleccionar"
    if len(note)>columns:note=f"{index+1}/{pages}"[:columns]
    return head+[note]+body[index*available:(index+1)*available]+foot
def main(argv=None):
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--once",action="store_true");a.add_argument("--interval",type=float,default=1)
    g=a.add_mutually_exclusive_group();g.add_argument("--all",action="store_true");g.add_argument("--job-id");g.add_argument("--workspace");g.add_argument("--graph-id")
    a.add_argument("--details",action="store_true");a.add_argument("--no-plan",action="store_true",help="Compatibility; backlog hidden by default")
    a.add_argument("--config");a.add_argument("--project-root",help="Compatibility; documentary backlog is not shown")
    a.add_argument("--page",type=int);a.add_argument("--page-seconds",type=float,default=8)
    args=a.parse_args(argv)
    if not math.isfinite(args.interval) or args.interval<1:a.error("--interval debe ser >= 1")
    if not math.isfinite(args.page_seconds) or args.page_seconds<2:a.error("--page-seconds debe ser >= 2")
    if args.page is not None and args.page<1:a.error("--page debe ser >= 1")
    previous={}
    def frame():
        now=time.time();db,c=dbpath(args.config)
        s=snapshot(db,now,previous.get("tracked",()),args.job_id,args.workspace,args.graph_id)
        if args.graph_id:previous["explicit_graph"]=True
        return now,*render(s,c,now,previous,args.details,args.job_id)
    if args.once:
        try:
            _,head,cards,foot=frame();print("\n".join(head+[line for card in cards for line in [""]+card]+foot));return 0
        except (sqlite3.Error,OSError,ValueError,KeyError) as ex:print("Lectura no disponible:",type(ex).__name__,safe(ex));return 1
    with StableScreen() as screen:
        while True:
            t=time.monotonic()
            try:
                now,head,cards,foot=frame()
                width,height=shutil.get_terminal_size((120,32))
                lines=viewport(head,cards,foot,height,args.page,now,args.page_seconds,width) if screen.enabled else head+[line for card in cards for line in [""]+card]+foot
            except (sqlite3.Error,OSError,ValueError,KeyError) as ex:
                width,height=shutil.get_terminal_size((120,32));lines=["ACP LIVE V8 | Lectura temporalmente no disponible: "+type(ex).__name__+" "+safe(ex)]
            screen.draw(lines,width,height);time.sleep(max(.05,args.interval-(time.monotonic()-t)))
if __name__=="__main__":
    try:raise SystemExit(main())
    except KeyboardInterrupt:print("Monitor cerrado. Los trabajos siguen en MCP.")
