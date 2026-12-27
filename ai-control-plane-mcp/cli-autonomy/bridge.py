"""CLI-independent ACP job queue and stdio proxy. Python 3.11+, stdlib."""
import argparse, concurrent.futures, contextlib, hashlib, json, os, re, sqlite3, subprocess, sys, tempfile, time, uuid
from pathlib import Path
import acp_background
import research_policy
import adaptive_policy, adaptive_schema, adaptive_admission, adaptive_resources, adaptive_dag, adaptive_safety, adaptive_lifecycle
import threading, shutil
import adapter_preference, adaptive_cancel, acp_unit_progress
import recovery_controller, progress_plan, provider_groups
import inactivity_watchdog as watchdog
import timing_probe
import project_evidence_v4 as structured_pilot
import project_evidence_v5 as structured_pilot_v5
import project_evidence_v6 as structured_pilot_v6
import project_evidence_v7 as structured_pilot_v7
import worktree_scheduler

VERSION = "2.4.8-rc1"
FINAL = ("SUCCEEDED", "FAILED", "INTERRUPTED", "TIMED_OUT", "CANCELLED")
SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, workspace TEXT NOT NULL, adapter TEXT NOT NULL, native_id TEXT);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL, digest TEXT NOT NULL, session TEXT NOT NULL, workspace TEXT NOT NULL, adapter TEXT NOT NULL, prompt TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL, finished REAL, code INTEGER, answer TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recovery(job TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS adapter_events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, old TEXT, new TEXT, reason TEXT NOT NULL, job TEXT);
CREATE TABLE IF NOT EXISTS job_watchdog(job TEXT PRIMARY KEY, pid INTEGER, started REAL, last_progress REAL, steps INTEGER NOT NULL, idle_seconds REAL NOT NULL, state TEXT NOT NULL, observed REAL NOT NULL);
"""
def uid(): return str(uuid.uuid4())
def js(x): return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
def scrub(s):
    return re.sub(r"(?i)(?:sk-[\w-]{12,}|nvapi-[\w-]+|(?:authorization|api[_-]?key|token|password|secret)\s*[:=]\s*(?:bearer\s+)?[^\s,;]+)", "[REDACTED]", s or "")
def argv_check(a):
    if not isinstance(a,list) or not a or not all(isinstance(x,str) and "\x00" not in x for x in a): raise ValueError("Invalid local argv")
    p=Path(a[0])
    if not p.is_absolute() or p.suffix.lower() in (".bat",".cmd"): raise ValueError("Use an absolute native executable, not a shell script")
def load(path):
    c=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if c.get("enabled") is not True: raise ValueError("Local policy not enabled")
    adaptive_policy.parse_adaptive_policy(c)
    adaptive_safety.declarations(c)
    max_pending=c.get("max_pending_jobs",100)
    if max_pending is not None and (type(max_pending) is not int or max_pending<1): raise ValueError("Invalid pending queue limit")
    if type(c["timeout_seconds"]) is not int or not 10<=c["timeout_seconds"]<=7200: raise ValueError("Invalid timeout")
    config=Path(path).resolve(strict=True); source=Path(__file__).resolve()
    state=Path(c["state_dir"]).resolve()
    roots={k:Path(v).resolve(strict=True) for k,v in c["workspaces"].items()}
    if not roots: raise ValueError("No workspaces")
    for name,p in roots.items():
        if not re.fullmatch(r"[\w-]{1,40}",name) or not p.is_dir() or p in (Path(p.anchor),Path.home().resolve()): raise ValueError("Invalid workspace")
        if any(x==p or p in x.parents for x in (config,source,state)) or state in p.parents: raise ValueError("Policy, code and state must be outside workspaces")
        if any(q!=name and (p==r or p in r.parents or r in p.parents) for q,r in roots.items()): raise ValueError("Overlapping workspaces")
    if c["default_adapter"] not in c["adapters"]: raise ValueError("Unknown default adapter")
    if c.get("preferred_adapter") is not None and c["preferred_adapter"] not in c["adapters"]: raise ValueError("Unknown preferred adapter")
    for name,a in c["adapters"].items():
        if a["session_mode"] not in ("assigned","jsonl","none"): raise ValueError("Invalid session mode")
        if a.get("result_format") not in (None,"forge-json") or (a.get("result_format")=="forge-json" and a["session_mode"]!="assigned"): raise ValueError("Invalid result format")
        for field in ("start","resume"):
            if field not in a:
                if field=="start" or a["session_mode"]!="none": raise ValueError("Missing command template")
                continue
            argv_check(a[field])
            if a[field].count("{prompt}")!=1 or any("{" in x or "}" in x for x in a[field] if x not in ("{prompt}","{session}")): raise ValueError("Use standalone placeholders only")
            if field=="resume" and "{session}" not in a[field]: raise ValueError("Missing resume session placeholder")
        if a["session_mode"]=="assigned" and "{session}" not in a["start"]: raise ValueError("Assigned session requires placeholder")
    recovery_controller.enabled(c)
    timing_probe.enabled(c)
    progress_plan.workspaces(c)
    provider_groups.parse(c)
    import normal_batches
    normal_batches.policy(c)
    argv_check(c["legacy_argv"])
    state.mkdir(parents=True,exist_ok=True)
    c["state_dir"]=str(state); c["workspaces"]={k:str(v) for k,v in roots.items()}; c["_config_path"]=str(config)
    return c

# Only these scheduler fields are live-reloadable. Other configuration is a
# process-start contract shared with the MCP proxy and active jobs.
RELOADABLE={"workers","adaptive_scheduler","minimum","maximum","cpu_percent","ram_percent","reserve_cores","reserve_ram","reserve_disk","up_cooldown","down_cooldown","provider_slots","max_disk_io_bps","max_network_bps"}
def immutable_config(c):
    value={k:v for k,v in c.items() if k not in RELOADABLE and k!="_config_path"}
    if "state_dir" in value:value["state_dir"]=str(Path(value["state_dir"]).resolve())
    if "workspaces" in value:value["workspaces"]={k:str(Path(v).resolve()) for k,v in value["workspaces"].items()}
    return js(value)

class Queue:
    version=VERSION
    def __init__(self,c):
        recovery_controller.enabled(c)
        timing_probe.enabled(c)
        progress_plan.workspaces(c)
        self.c=c; self.path=Path(c["state_dir"])/"jobs-v2.sqlite3"
        self.worktree_profile=worktree_scheduler.profile(c)
        with self.db() as db: db.executescript(SCHEMA)
        with self.db(True) as db:
            adaptive_schema.migrate(db);worktree_scheduler.migrate(db)
        self.resource_declarations=adaptive_safety.declarations(c)
        self.provider_groups=provider_groups.parse(c)
        self.admission=adaptive_admission.AdaptiveAdmission(c)
        self.policy=adaptive_policy.parse_adaptive_policy(c)
        self.policy_error=None
        self.immutable_config=immutable_config(c)
        self.last_reload=0
    @contextlib.contextmanager
    def db(self,write=False):
        d=sqlite3.connect(self.path,timeout=15,isolation_level=None); d.row_factory=sqlite3.Row
        try:
            d.execute("PRAGMA busy_timeout=15000"); d.execute("PRAGMA journal_mode=WAL")
            if write: d.execute("BEGIN IMMEDIATE")
            yield d
            if write: d.commit()
        except BaseException:
            if write: d.rollback()
            raise
        finally: d.close()
    def active(self,d):
        r=d.execute("SELECT value FROM meta WHERE key='active_adapter'").fetchone()
        return r[0] if r and r[0] in self.c["adapters"] else self.c["default_adapter"]
    def available(self,name):
        a=self.c["adapters"].get(name)
        return bool(a and Path(a["start"][0]).is_file() and (a["session_mode"]=="none" or Path(a["resume"][0]).is_file()))
    def alternative(self,old,excluded=()):
        return next((n for n in self.c["adapters"] if n!=old and n not in excluded and self.available(n)),None)
    def change(self,d,new,reason,job=None):
        old=self.active(d)
        if old!=new:
            d.execute("INSERT OR REPLACE INTO meta VALUES('active_adapter',?)",(new,))
            d.execute("INSERT INTO adapter_events(ts,old,new,reason,job) VALUES(?,?,?,?,?)",(time.time(),old,new,reason,job))
    def select(self,name):
        if not self.available(name): raise ValueError("Adapter unavailable or not registered")
        with self.db(True) as d:
            if d.execute("SELECT count(*) FROM jobs WHERE status IN ('QUEUED','RUNNING')").fetchone()[0]: raise ValueError("Drain queued and running jobs before selecting CLI")
            if adapter_preference.preferred(self,d):d.execute("INSERT OR REPLACE INTO meta VALUES('preferred_adapter',?)",(name,))
            self.change(d,name,"local selection")
        return self.info()
    def launch_fallback(self,j,excluded):
        if j.get("native_id"): return None
        with self.db(True) as d:
            old=j["adapter"]; new=next((n for n in self.c["adapters"] if n!=old and n not in excluded and self.available(n) and provider_groups.eligible(d,self.provider_groups,n,j["id"])),None)
            if not new or (self.policy.is_adaptive() and not adaptive_safety.eligible(d,new)): return None
            row=d.execute("SELECT status,adapter FROM jobs WHERE id=?",(j["id"],)).fetchone()
            if not row or row["status"]!="RUNNING" or row["adapter"]!=old: return None
            d.execute("UPDATE jobs SET adapter=? WHERE id=?",(new,j["id"]))
            d.execute("UPDATE adaptive_reservations SET adapter=? WHERE job_id=? AND status='reserved'",(new,j["id"]))
            if self.policy.is_adaptive():
                d.execute("UPDATE acp_provider_backoff SET probe_job=NULL WHERE probe_job=?",(j["id"],))
                adaptive_safety.probe(d,new,j["id"])
            d.execute("UPDATE sessions SET adapter=? WHERE id=? AND native_id IS NULL",(new,j["session"]))
            if self.active(d)==old: self.change(d,new,"pre-launch failure; no process started",j["id"])
            else: d.execute("INSERT INTO adapter_events(ts,old,new,reason,job) VALUES(?,?,?,?,?)",(time.time(),old,new,"pre-launch fallback",j["id"]))
            return dict(j,adapter=new)
    def future_fallback(self,j,error=None):
        with self.db(True) as d:
            old=j["adapter"]
            pref=adapter_preference.preferred(self,d)
            if pref and not adapter_preference.provider_failure(error):return
            if self.active(d)==old:
                new=self.alternative(old)
                if new and (not pref or adapter_preference.healthy_for_admission(self,d,new)): self.change(d,new,"failed turn; future jobs only, no replay",j["id"])
    def submit(self,workspace,prompt,idempotency_key,session_id=None,adapter=None,progress_plan_enabled=None):
        if workspace not in self.c["workspaces"]: raise ValueError("Workspace not authorized")
        if not isinstance(prompt,str) or not 1<=len(prompt)<=7000 or "\x00" in prompt or prompt.startswith("-"): raise ValueError("Invalid prompt")
        if not isinstance(idempotency_key,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{8,128}",idempotency_key): raise ValueError("Invalid idempotency key")
        if session_id is not None and not isinstance(session_id,str): raise ValueError("Invalid session")
        with self.db(True) as d:
            worktree_scheduler.authorize_single(d,self.worktree_profile,workspace)
            return self._submit(d,workspace,prompt,idempotency_key,session_id,adapter,progress_plan_enabled)
    def _submit(self,d,workspace,prompt,idempotency_key,session_id,adapter,progress_plan_enabled=None):
        if adapter==timing_probe.ADAPTER:raise PermissionError("Use dedicated timing batch tool")
        reporting=progress_plan.requested(self.c,workspace,progress_plan_enabled)
        session=d.execute("SELECT * FROM sessions WHERE id=?",(session_id,)).fetchone() if session_id else None
        requested=adapter
        digest="v23:"+hashlib.sha256(js([workspace,prompt,session_id,requested]).encode()).hexdigest()
        if progress_plan_enabled is not None:
            digest="plan-v1:"+hashlib.sha256(js([workspace,prompt,session_id,requested,progress_plan_enabled]).encode()).hexdigest()
        old=d.execute("SELECT * FROM jobs WHERE idem=?",(idempotency_key,)).fetchone()
        if old:
            legacy=hashlib.sha256(js([workspace,prompt,session_id,requested or old["adapter"]]).encode()).hexdigest()
            if old["digest"]!=digest and (progress_plan_enabled is not None or old["digest"]!=legacy): raise ValueError("Idempotency conflict")
            return self.public(old)
        active=self.active(d)
        pref=adapter_preference.preferred(self,d)
        if pref:
            if session_id:
                if not session or (requested and requested!=session["adapter"]):raise ValueError("Session adapter mismatch")
                adapter=session["adapter"]
            else:
                adapter=adapter_preference.choose(self,d,requested)
                if not adapter:raise ValueError("No available CLI")
                if not requested:self.change(d,adapter,"preferred routing for new session")
        else:
            if requested and requested!=active: raise ValueError("CLI not selected locally")
            if session_id and (not session or session["adapter"]!=active): raise ValueError("Session belongs to another CLI; select it locally or start a new session")
            adapter=active
        if not session_id and not self.available(adapter):
            new=self.alternative(adapter)
            if not new: raise ValueError("No available CLI")
            self.change(d,new,"selected executable unavailable")
            adapter=new
        if not self.available(adapter): raise ValueError("Selected CLI unavailable")
        pending=d.execute("SELECT count(*) FROM jobs WHERE status='QUEUED'").fetchone()[0]
        bound=self.c.get("max_pending_jobs",100)
        # Disk admission is deliberately independent of the execution slot budget.
        if bound is not None and pending>=bound: raise ValueError("Pending queue full")
        if self.policy.is_adaptive() and shutil.disk_usage(self.c["state_dir"]).free-self.policy.reserve_disk<(pending+1)*65536:
            raise ValueError("Insufficient queue storage headroom")
        if session_id:
            if not session or session["workspace"]!=workspace or session["adapter"]!=adapter or not session["native_id"]: raise ValueError("Session not ready or mismatched")
            last=d.execute("SELECT status FROM jobs WHERE session=? ORDER BY created DESC LIMIT 1",(session_id,)).fetchone()
            if not last or last[0]!="SUCCEEDED": raise ValueError("Session has unfinished or unsuccessful turn")
            if self.c["adapters"][adapter]["session_mode"]=="none": raise ValueError("Adapter is stateless")
        else:
            session_id=uid(); d.execute("INSERT INTO sessions VALUES(?,?,?,NULL)",(session_id,workspace,adapter))
        jid=uid(); d.execute("INSERT INTO jobs(id,idem,digest,session,workspace,adapter,prompt,status,created) VALUES(?,?,?,?,?,?,?,?,?)",(jid,idempotency_key,digest,session_id,workspace,adapter,prompt,"QUEUED",time.time()))
        if reporting:progress_plan.register(d,jid,self.version)
        return self.public(d.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone())
    def submit_graph(self,nodes,idempotency_key,adapter=None):
        if adapter==timing_probe.ADAPTER:raise PermissionError("Use dedicated timing batch tool")
        with self.db(True) as d:
            worktree_scheduler.authorize_graph(d,self.worktree_profile,nodes,idempotency_key,adapter,self.c['workspaces'])
            g=adaptive_dag.submit(self,d,nodes,idempotency_key,adapter,uid)
            worktree_scheduler.record_graph(d,self.worktree_profile,nodes,g)
            return g
    def graph_status(self,graph_id):
        with self.db() as d:
            d.execute("BEGIN")
            return adaptive_dag.snapshot(d,graph_id)
    @staticmethod
    def public(r,output=False):
        keys=["id","session","workspace","adapter","status","created","finished","code"]
        return {k:r[k] for k in keys+(["answer","error"] if output else [])}
    def status(self,job_id,output=False):
        with self.db() as d:
            r=d.execute("SELECT * FROM jobs WHERE id=?",(job_id,)).fetchone()
            if not r: raise ValueError("Unknown job")
            result=self.public(r,output)
            wd=d.execute("SELECT pid,started,last_progress,steps,idle_seconds,state,observed FROM job_watchdog WHERE job=?",(job_id,)).fetchone()
            if wd: result["watchdog"]=dict(wd)
            diagnostic=watchdog.diagnostic(d,job_id)
            if diagnostic:result["watchdog_diagnostic"]=diagnostic
            life=adaptive_lifecycle.details(d,job_id)
            if life:result["lifecycle"]=life
            stopped=adaptive_cancel.details(d,job_id)
            if stopped:result["stop_request"]=stopped
            units=acp_unit_progress.details(d,job_id)
            if units:result["reported_units"]=units
            if progress_plan.active(d,job_id):result["progress_plan"]="reported-plan-v1"
            if r["adapter"]==recovery_controller.ADAPTER:result["recovery_profile"]=recovery_controller.status(d,job_id)
            return result
    def list(self,limit=20):
        if type(limit) is not int or not 1<=limit<=100: raise ValueError("Invalid limit")
        with self.db() as d: return [self.public(r) for r in d.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT ?",(limit,))]
    def cancel(self,job_id):
        with self.db(True) as d:
            if d.execute("UPDATE jobs SET status='CANCELLED',finished=? WHERE id=? AND status='QUEUED'",(time.time(),job_id)).rowcount!=1: raise ValueError("Only queued jobs may be cancelled")
        return self.status(job_id)
    def scheduler_snapshot(self,workspace=None):
        from scheduler_snapshot import snapshot
        return snapshot(self,workspace)
    def info(self):
        with self.db() as d:
            h=d.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
            blocked=[r[0] for r in d.execute("SELECT DISTINCT workspace FROM jobs WHERE status IN ('INTERRUPTED','TIMED_OUT') AND id NOT IN (SELECT job FROM recovery)")]
            age=time.time()-float(h[0]) if h else None
            active=self.active(d)
            preferred=adapter_preference.preferred(self,d)
            identity=d.execute("SELECT value FROM meta WHERE key='worker_identity'").fetchone()
            worker_identity=adaptive_lifecycle.worker_identity(json.loads(identity[0])) if identity else None
            telemetry=d.execute("SELECT value FROM meta WHERE key='adaptive_runtime'").fetchone()
            runtime=json.loads(telemetry[0]) if telemetry else {}
            running=d.execute("SELECT count(*) FROM jobs WHERE status='RUNNING'").fetchone()[0]
            pending=d.execute("SELECT count(*) FROM jobs WHERE status='QUEUED'").fetchone()[0]
            events=[dict(r) for r in d.execute("SELECT ts,old,new,reason,job FROM adapter_events ORDER BY id DESC LIMIT 10")]
            groups=provider_groups.snapshot(d,self.provider_groups,self.c["adapters"])
        return {"version":VERSION,"workspaces":list(self.c["workspaces"]),"adapters":list(self.c["adapters"]),"default_adapter":active,"configured_default":self.c["default_adapter"],"preferred_adapter":preferred or self.c["default_adapter"],"available_adapters":[n for n in self.c["adapters"] if self.available(n)],"adapter_events":events,"fallback_policy":"pre-launch retry; after launch future jobs only","worker_alive":age is not None and 0<=age<15 and (worker_identity is None or worker_identity["verified"]),"worker_identity":worker_identity,"blocked_workspaces":blocked,"workers":runtime.get("target",self.policy.workers) if self.policy.is_adaptive() else self.policy.workers,"scheduler_mode":self.policy.mode,"max_workers":self.policy.maximum if self.policy.is_adaptive() else self.policy.workers,"scheduler_runtime":runtime,"running":running,"pending":pending,"legacy_approvals":"unchanged","research_grants":research_policy.grants(self.c),"model_selection":"CLI configuration","provider_groups":groups}
    def heartbeat(self):
        with self.db(True) as d:
            stamp=str(time.time())
            d.execute("INSERT OR REPLACE INTO meta VALUES('heartbeat',?)",(stamp,))
            d.execute("INSERT OR REPLACE INTO meta VALUES('watchdog_mode','inactivity-v1')")
            d.execute("INSERT OR REPLACE INTO meta VALUES('scheduler_protocol',?)",("dag-v1:"+stamp,))
            if self.worktree_profile:d.execute("INSERT OR REPLACE INTO meta VALUES('worktree_protocol',?)",("wt-v1:"+self.worktree_profile.binding+":"+stamp,))
            else:d.execute("DELETE FROM meta WHERE key='worktree_protocol'")
            recovery_controller.heartbeat(self,d,stamp)
            timing_probe.heartbeat(self,d,stamp)
            d.execute("INSERT OR REPLACE INTO meta VALUES('structured_output_protocol',?)",(("structured-v7:" if structured_pilot_v7.active(self.c.get("normal_project_pilot")) else "structured-v6:" if structured_pilot_v6.active(self.c.get("normal_project_pilot")) else "structured-v5:" if structured_pilot_v5.active(self.c.get("normal_project_pilot")) else "structured-v4:")+stamp,))
            progress_plan.heartbeat(d,stamp)
            d.execute("INSERT OR REPLACE INTO meta VALUES('worker_identity',?)",(js({"pid":os.getpid(),"born":adaptive_lifecycle.birth(os.getpid()),"version":VERSION,"observed":float(stamp)}),))
    def recover(self):
        with self.db(True) as d:
            worktree_scheduler.recover(d)
            adaptive_lifecycle.recover_unlaunched(d)
            for row in d.execute("SELECT id FROM jobs WHERE status='RUNNING'").fetchall():adaptive_lifecycle.terminal(d,row[0],"INTERRUPTED")
            d.execute("UPDATE jobs SET status='INTERRUPTED',finished=?,error='Worker restarted; inspect before retry' WHERE status='RUNNING'",(time.time(),))
            d.execute("UPDATE adaptive_reservations SET status='released' WHERE status='reserved' AND job_id IN (SELECT id FROM jobs WHERE status IN ('SUCCEEDED','FAILED','CANCELLED') OR id IN (SELECT job FROM recovery))")
            adaptive_safety.reconcile(d)
    def ack(self,workspace):
        if workspace not in self.c["workspaces"]: raise ValueError("Unknown workspace")
        with self.db(True) as d:
            d.execute("INSERT OR IGNORE INTO recovery SELECT id FROM jobs WHERE workspace=? AND status IN ('INTERRUPTED','TIMED_OUT')",(workspace,))
            d.execute("UPDATE adaptive_reservations SET status='released' WHERE status='reserved' AND job_id IN (SELECT job FROM recovery)")
            adaptive_safety.reconcile(d)
    def claim(self,durable=False):
        with self.db(True) as d:
            adaptive_dag.propagate(d)
            running=d.execute("SELECT count(*) FROM jobs WHERE status='RUNNING'").fetchone()[0]
            pending=d.execute("SELECT count(*) FROM jobs WHERE status='QUEUED'").fetchone()[0]
            if self.policy_error: return None
            if not self.policy.is_adaptive() and running>=self.policy.workers: return None
            candidates=d.execute("""SELECT j.*,s.native_id FROM jobs j JOIN sessions s ON s.id=j.session LEFT JOIN acp_graph_nodes n ON n.job_id=j.id LEFT JOIN acp_job_lifecycle l ON l.job_id=j.id WHERE j.status='QUEUED' AND COALESCE(l.not_before,0)<=?
              AND NOT EXISTS(SELECT 1 FROM acp_graph_edges e LEFT JOIN jobs p ON p.id=e.prerequisite WHERE e.job_id=j.id AND (p.id IS NULL OR p.status!='SUCCEEDED'))
              ORDER BY CASE WHEN j.created<=?-900 THEN 0 ELSE 1 END,
              CASE WHEN j.created<=?-900 THEN j.created ELSE -(COALESCE(n.priority,0)+CAST(MAX(0,?-j.created)/60 AS INTEGER)) END,j.created,j.id""",(time.time(),time.time(),time.time(),time.time())).fetchall()
            for r in adaptive_dag.rank_candidates(d,candidates):
                allowed,wt_graph=worktree_scheduler.eligibility(d,self.worktree_profile,r,durable)
                if not allowed:continue
                fixed=r["adapter"]==recovery_controller.ADAPTER
                if fixed:
                    if not durable or not recovery_controller.enabled(self.c):continue
                    try: recovery_controller.valid_job(self,d,r)
                    except (ValueError,KeyError):
                        d.execute("UPDATE jobs SET status='CANCELLED',finished=?,error='Invalid recoverable profile identity' WHERE id=?",(time.time(),r["id"]));continue
                timing=r["adapter"]==timing_probe.ADAPTER
                if timing:
                    if not durable:continue
                    try:timing_probe.valid_job(self,d,r)
                    except (ValueError,KeyError):
                        d.execute("UPDATE jobs SET status='CANCELLED',finished=?,error='Invalid timing profile identity' WHERE id=?",(time.time(),r["id"]));continue
                if r["workspace"] not in self.c["workspaces"] or (not fixed and not timing and r["adapter"] not in self.c["adapters"]):
                    d.execute("UPDATE jobs SET status='CANCELLED',finished=?,error='Policy removed' WHERE id=?",(time.time(),r["id"])); continue
                if not provider_groups.eligible(d,self.provider_groups,r["adapter"]):continue
                resources=self.resource_declarations.get(r["workspace"],{})
                if adaptive_safety.conflict(d,resources): continue
                if self.policy.is_adaptive() and not adaptive_safety.eligible(d,r["adapter"]): continue
                if self.policy.is_adaptive():
                    # Arbitrary CLI jobs are conservatively classified unless operator explicitly sets a profile.
                    profile=self.c.get("workload_profiles",{}).get(r["workspace"],"unknown")
                    cost=adaptive_resources.PROFILES.get(profile,adaptive_resources.PROFILES["unknown"])
                    try:
                        dec=self.admission.admit(d,r["id"],r["workspace"],r["adapter"],cost,str(self.worktree_profile.base) if wt_graph else self.c["workspaces"][r["workspace"]],running,pending)
                        self.record_adaptive(d,running,pending,dec.headroom,dec.target,dec.reason)
                        if not dec.admitted: continue
                    except adaptive_admission.AdmissionDenied as e:
                        self.record_adaptive(d,running,pending,0,self.admission.scale_target,str(e))
                        continue
                if not adaptive_safety.acquire(d,r["id"],resources): raise RuntimeError("Atomic lock invariant violated")
                worktree_scheduler.reserve(d,self.worktree_profile,r,wt_graph)
                if self.policy.is_adaptive(): adaptive_safety.probe(d,r["adapter"],r["id"])
                d.execute("UPDATE jobs SET status='RUNNING' WHERE id=?",(r["id"],))
                if durable:adaptive_lifecycle.prepared(d,r["id"])
                return dict(r)
            return None
    def record_adaptive(self,d,running,pending,headroom,target,reason):
        snap=self.admission.last_snapshot
        data={"running":running,"pending":pending,"headroom":headroom,"target":target,"reason":reason,"observed":time.time(),"cpu_percent":snap.cpu_percent if snap else None,"ram_available":snap.ram_available if snap else None,"disk_free":snap.disk_free if snap else None,"vram_available":snap.vram_available if snap else None,"disk_io_bps":snap.disk_io_bps if snap else None,"network_bps":snap.network_bps if snap else None}
        d.execute("INSERT OR REPLACE INTO meta VALUES('adaptive_runtime',?)",(js(data),))
    def refresh_policy(self):
        path=self.c.get("_config_path")
        if not path or time.monotonic()-self.last_reload<2: return
        self.last_reload=time.monotonic()
        try:
            raw=json.loads(Path(path).read_text(encoding="utf-8-sig"))
            if not isinstance(raw,dict) or raw.get("enabled") is not True: raise ValueError("Local policy disabled or invalid")
            if immutable_config(raw)!=self.immutable_config:raise ValueError("Changing non-scheduler configuration requires coordinated restart")
            new=adaptive_policy.parse_adaptive_policy(raw)
            if new.mode!=self.policy.mode: raise ValueError("Changing scheduler mode requires worker restart")
            # Construct the full new effective policy before publishing anything.
            # Do not mutate the config dictionary retained by active executions.
            candidate={k:v for k,v in self.c.items() if k not in RELOADABLE}
            candidate.update({k:v for k,v in raw.items() if k in RELOADABLE})
            if new!=self.policy:
                admission=adaptive_admission.AdaptiveAdmission(candidate)
                if admission.policy!=new:raise ValueError("Inconsistent admission policy")
                self.c=candidate
                self.policy=new
                self.admission=admission
            self.policy_error=None
        except (OSError,ValueError,TypeError,KeyError,OverflowError,AttributeError) as e:
            self.policy_error=type(e).__name__
    def adaptive_tick(self):
        self.refresh_policy()
        if not self.policy_error:
            with self.db(True) as d:adapter_preference.reconcile_idle(self,d)
        if not self.policy.is_adaptive(): return
        with self.db(True) as d:
            running=d.execute("SELECT count(*) FROM jobs WHERE status='RUNNING'").fetchone()[0]
            pending=d.execute("SELECT count(*) FROM jobs WHERE status='QUEUED'").fetchone()[0]
            if self.policy_error:
                self.record_adaptive(d,running,pending,0,max(running,self.admission.scale_target),"invalid_policy")
            elif not pending:
                self.admission.scale_target=self.admission.scale.update(running,0,0)
                self.record_adaptive(d,running,pending,0,self.admission.scale_target,"idle_no_demand" if not running else "draining")
    def request_stop(self,job_id,workspace,reason):
        return adaptive_cancel.request(self,job_id,workspace,scrub(reason))
    def stop_if_requested(self,j,p,born):
        with self.db() as d:reason=adaptive_cancel.pending(d,j["id"])
        if reason is None:return False
        try:state,result=adaptive_cancel.stop_owned(p,born)
        except Exception as e:state,result="UNCERTAIN","Stop verification failed: "+type(e).__name__
        with self.db(True) as d:adaptive_cancel.outcome(d,j["id"],state,result)
        return state!="RACED"
    def mark_launching(self,j):
        with self.db(True) as d:adaptive_lifecycle.launching(d,j["id"])
    def mark_launched(self,j,pid,born):
        with self.db(True) as d:adaptive_lifecycle.launched(d,j["id"],pid,born)
    def watchdog_report(self,j,pid,started,state,last_progress,steps,idle,born=None,records=(),diagnostic=None):
        try:
            metrics=adaptive_lifecycle.proc_metrics(pid,born)
            with self.db(True) as d:
                d.execute("INSERT OR REPLACE INTO job_watchdog VALUES(?,?,?,?,?,?,?,?)",(j["id"],pid,started,last_progress,steps,idle,state,time.time()))
                adaptive_lifecycle.report(d,j["id"],metrics,steps,records)
                watchdog.persist(d,j["id"],diagnostic)
        except sqlite3.Error as e:
            print("Watchdog telemetry write unavailable: "+type(e).__name__,file=sys.stderr,flush=True)
    def finish(self,j,status,code,answer,error,native_id=None,output_receipt=None):
        with self.db(True) as d:
            cur=d.execute("UPDATE jobs SET status=?,finished=?,code=?,answer=?,error=? WHERE id=? AND status='RUNNING'",(status,time.time(),code,scrub(answer)[-16000:],scrub(error)[-16000:],j["id"]))
            if cur.rowcount!=1:return
            if output_receipt is not None:structured_pilot.record(d,j,status,code,scrub(answer)[-16000:],output_receipt)
            worktree_scheduler.terminal(d,j,status)
            adaptive_lifecycle.terminal(d,j["id"],status)
            if adaptive_cancel.pending(d,j["id"]) is not None:adaptive_cancel.outcome(d,j["id"],"RACED","Job finished before stop was applied")
            if status=="SUCCEEDED" and native_id: d.execute("UPDATE sessions SET native_id=? WHERE id=?",(native_id,j["session"]))
            if status in ("SUCCEEDED","FAILED","CANCELLED"): adaptive_schema.release_reservation(d,j["id"])
            if self.policy.is_adaptive(): adaptive_safety.outcome(d,j["adapter"],j["id"],"SUCCEEDED" if output_receipt and output_receipt["transport_success"] else status,error)
            else: adaptive_safety.reconcile(d)

def render(a,j):
    native=j.get("native_id")
    template=a["resume"] if native else a["start"]
    return [j["prompt"] if x=="{prompt}" else (native or j["session"]) if x=="{session}" else x for x in template]
def parse_jsonl(f,expected=None):
    f.seek(0); native=None; answer=""; done=False
    for raw in f:
        try: e=json.loads(raw)
        except (ValueError,UnicodeError): continue
        if not isinstance(e,dict): continue
        if e.get("type")=="thread.started": native=e.get("thread_id")
        if e.get("type")=="item.completed" and isinstance(e.get("item"),dict) and e["item"].get("type")=="agent_message": answer=str(e["item"].get("text",""))
        if e.get("type")=="turn.completed": done=True
    if not done or not isinstance(native,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",native) or (expected and native!=expected): raise ValueError("Missing or mismatched Codex thread evidence")
    return native,answer
def parse_forge(f,expected):
    f.seek(0); r=json.load(f)
    if not isinstance(r,dict) or r.get("type")!="result" or r.get("is_error") is not False or r.get("session_id")!=expected or r.get("end_reason")!="final_answer" or not isinstance(r.get("result"),str):
        raise ValueError("Forge result failed session or completion validation")
    return expected,r["result"]
def forge_stream_argv(a,j):
    argv=render(a,j)
    if a.get("result_format")!="forge-json": return argv,False
    template=a["resume"] if j.get("native_id") else a["start"]
    if "--output-format" not in template:return argv,False
    i=template.index("--output-format")
    if i+1>=len(template) or template[i+1] not in ("json","stream-json"):return argv,False
    argv[i+1]="stream-json"
    return argv,True

def parse_forge_stream(f,expected):
    f.seek(0); result=None
    for line in f:
        try:e=json.loads(line)
        except (ValueError,UnicodeError):continue
        if isinstance(e,dict) and e.get("type")=="result":
            if result is not None:raise ValueError("Multiple Forge final results")
            result=e
    if result is None:raise ValueError("Missing Forge stream final result")
    import io
    return parse_forge(io.BytesIO(js(result).encode()),expected)

def tail(f):
    f.seek(0,2); n=f.tell(); f.seek(max(0,n-16000)); return f.read().decode("utf-8","replace")
def run_job(q,j):
    if j["adapter"]==recovery_controller.ADAPTER:return recovery_controller.run(q,j)
    if j["adapter"]==timing_probe.ADAPTER:return timing_probe.run(q,j)
    c=q.c; a=c["adapters"][j["adapter"]]; p=None; code=None; state="FAILED"; native=None; answer=""; error=""
    contract=None;receipt=None;gate_rejected=False;managed=False;execution_cwd=Path(c["workspaces"][j["workspace"]])
    output_engine=structured_pilot_v7 if structured_pilot_v7.active(c.get("normal_project_pilot")) else structured_pilot_v6 if structured_pilot_v6.active(c.get("normal_project_pilot")) else structured_pilot_v5 if structured_pilot_v5.active(c.get("normal_project_pilot")) else structured_pilot
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("CONTROL_PLANE_")}
    env.update(PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    with q.db() as d:reporting=progress_plan.active(d,j["id"])
    with tempfile.TemporaryDirectory(prefix="acp-job-",ignore_cleanup_errors=True) as temp, open(Path(temp)/"stdout","w+b") as out,tempfile.TemporaryFile() as err:
        progress_path=Path(temp)/"progress.json"
        env.update(ACP_PROGRESS_FILE=str(progress_path),ACP_JOB_ID=j["id"],ACP_PROGRESS_REPORTER=str(Path(acp_unit_progress.__file__).resolve()))
        progress_observer=acp_unit_progress.Observer(progress_path)
        try:
            try:contract=output_engine.worker_contract(q,j)
            except (ValueError,PermissionError,OSError,sqlite3.Error,KeyError,TypeError):
                gate_rejected=True
                raise RuntimeError("STRUCTURED_ADMISSION_REJECTED")
            try:execution_cwd,managed=worktree_scheduler.prepare(q,j)
            except (ValueError,PermissionError,OSError,RuntimeError,sqlite3.Error):
                gate_rejected=True
                raise RuntimeError("WORKTREE_ADMISSION_REJECTED")
            attempted=set()
            while True:
                attempted.add(j["adapter"])
                a=c["adapters"][j["adapter"]]
                try:
                    argv,stream=forge_stream_argv(a,progress_plan.instrument(j,reporting))
                    worktree_scheduler.before_launch(q,j,execution_cwd)
                    q.mark_launching(j)
                    p=subprocess.Popen(argv,cwd=execution_cwd,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,shell=False,start_new_session=os.name!="nt",creationflags=acp_background.console_flags())
                    break
                except OSError:
                    if contract is not None or managed:raise
                    replacement=q.launch_fallback(j,attempted)
                    if not replacement: raise
                    j=replacement
            started=time.time()
            born=adaptive_lifecycle.birth(p.pid);q.mark_launched(j,p.pid,born)
            evidence=watchdog.ForgeEvidence(execution_cwd,j.get("native_id") or j["session"]) if stream else None
            code,timed_out=watchdog.wait(p,c["timeout_seconds"],evidence,Path(temp)/"stdout",lambda status,progress,steps,idle:q.watchdog_report(j,p.pid,started,status,progress,steps,idle,born,evidence.records if evidence else (),evidence.repeats.details() if evidence else None),stop=lambda:q.stop_if_requested(j,p,born),tick=lambda:progress_observer.tick(q,j))
            if timed_out=="STOP_REQUESTED":
                state="INTERRUPTED";error="Operator requested stop; inspect possible effects and detached descendants before retry"
            elif timed_out:
                state="TIMED_OUT"; error="Inactivity threshold exceeded; process tree quiescence confirmed"
                if os.name=="nt":
                    subprocess.run([str(Path(os.environ["SystemRoot"])/"System32"/"taskkill.exe"),"/PID",str(p.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False,creationflags=acp_background.console_flags())
                else:
                    import signal
                    os.killpg(p.pid,signal.SIGKILL)
                if p.poll() is None: p.kill()
                code=p.wait(timeout=15)
            if state not in ("TIMED_OUT","INTERRUPTED") and code==0:
                if a.get("result_format")=="forge-json": native,answer=(parse_forge_stream if stream else parse_forge)(out,j.get("native_id") or j["session"])
                elif a["session_mode"]=="jsonl": native,answer=parse_jsonl(out,j.get("native_id"))
                else:
                    answer=tail(out)
                    if a["session_mode"]=="assigned": native=j.get("native_id") or j["session"]
                state="SUCCEEDED"
                if contract is not None:
                    receipt=output_engine.evaluate(q,j,contract,answer,scrub(answer)[-16000:],code)
                    if not receipt["functional_success"]:
                        state="FAILED";gate_rejected=True
                        error="Structured output rejected: "+receipt["error_code"]
            elif state not in ("TIMED_OUT","INTERRUPTED"): answer="Forge stream failed; see exit code and redacted stderr" if stream else tail(out)
        except Exception as e:
            error=type(e).__name__+": "+str(e)
            if p is not None and p.poll() is None:
                state="INTERRUPTED"
                try: p.kill(); p.wait(timeout=10)
                except Exception: pass
        failure=tail(err)+"\n"+error
        if state not in ("SUCCEEDED","INTERRUPTED") and contract is None and not gate_rejected and not managed:q.future_fallback(j,failure)
        if receipt is None:q.finish(j,state,code,answer,failure,native)
        else:q.finish(j,state,code,answer,failure,native,output_receipt=receipt)

@contextlib.contextmanager
def lock(path):
    with open(Path(path)/"worker.lock","a+b") as f:
        f.seek(0,2)
        if not f.tell(): f.write(b"0"); f.flush()
        f.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
def worker(c,once=False):
    q=Queue(c)
    with lock(c["state_dir"]):
        q.recover()
        batch_reconciler=None;last_batch_tick=0.0
        try:
            import normal_batches
            if normal_batches.policy(c) is not None:batch_reconciler=normal_batches.Normal(q)
        except Exception as e:
            print("Normal batch reconciler initialization failed: "+type(e).__name__,file=sys.stderr,flush=True)
        fs={}
        def execute(f,j):
            try:
                run_job(q,j)
                f.set_result(None)
            except BaseException as e:
                f.set_exception(e)
        while True:
            q.heartbeat()
            for f in list(fs):
                if f.done():
                    j,thread=fs.pop(f); thread.join()
                    try: f.result()
                    except Exception as e:
                        print("Worker future failed: "+type(e).__name__,file=sys.stderr,flush=True)
                        q.finish(j,"INTERRUPTED",None,"","Worker future exception; inspect before retry")
            q.adaptive_tick()
            now=time.monotonic()
            if batch_reconciler is not None and now-last_batch_tick>=1.0:
                last_batch_tick=now
                try:batch_reconciler.tick()
                except Exception as e:print("Normal batch reconciliation failed: "+type(e).__name__,file=sys.stderr,flush=True)
            # One thread per admitted job, no fixed executor ceiling. Transactional
            # claim is the authority on resource budget and workspace exclusion.
            while True:
                j=q.claim(durable=True)
                if not j: break
                f=concurrent.futures.Future()
                thread=threading.Thread(target=execute,args=(f,j),name="acp-job-"+j["id"])
                fs[f]=(j,thread)
                try: thread.start()
                except Exception:
                    fs.pop(f)
                    q.finish(j,"INTERRUPTED",None,"","Thread launch failed; inspect before retry")
                    break
            if once and not fs: return
            time.sleep(.25)

S={"type":"string"}
def spec(name,description,props,required=(),read=True):
    return {"name":name,"description":description,"inputSchema":{"type":"object","properties":props,"required":list(required),"additionalProperties":False},"annotations":{"readOnlyHint":read,"destructiveHint":not read,"idempotentHint":True,"openWorldHint":not read}}
TOOLS=[
spec("agent_info","Read local adapter policy and worker health",{}),
spec("agent_scheduler_snapshot","Read active jobs, worker identity, reservations, queue causes, measured units and ETA; no mutation",{"workspace":S}),
spec("agent_submit","Queue a prompt for an operator-configured CLI and workspace; agent may use its locally configured coding tools.",{"workspace":S,"prompt":S,"idempotency_key":S,"session_id":S,"adapter":S,"progress_plan_enabled":{"type":"boolean","description":"Optional workload-reported fixed plan; original task restrictions take precedence"}},("workspace","prompt","idempotency_key"),False),
spec("agent_status","Read job state",{"job_id":S},("job_id",)),
spec("agent_submit_graph","Atomically queue independent sessions with a DAG of prerequisites; requires graph-aware worker",{"nodes":{"type":"array","items":{"type":"object","properties":{"name":S,"workspace":S,"prompt":S,"depends_on":{"type":"array","items":S},"depends_on_jobs":{"type":"array","items":S},"priority":{"type":"integer"}},"required":["name","workspace","prompt"],"additionalProperties":False}},"idempotency_key":S,"adapter":S},("nodes","idempotency_key"),False),
spec("agent_graph_status","Read persisted dependencies, status and evidence-based critical path",{"graph_id":S},("graph_id",)),
spec("agent_result","Read final answer and diagnostics",{"job_id":S},("job_id",)),
spec("agent_list_jobs","List jobs",{"limit":{"type":"integer","minimum":1,"maximum":100}}),
spec("agent_cancel_queued","Cancel only queued work",{"job_id":S},("job_id",),False),
spec("research_grants","Read locally activated workspace research grants",{}),
spec("research_read","Read an allowed small research file",{"workspace":S,"path":S},("workspace","path")),
spec("research_write","Optimistic-SHA workspace file update, requires local persistent grant",{"workspace":S,"path":S,"content":S,"expected_sha256":S},("workspace","path","content","expected_sha256"),False),
spec("research_binance_spec","Validate a static Binance Data Vision archive URL; does NOT download",{"workspace":S,"url":S},("workspace","url")),
spec("research_process_self","Display only bridge process identity after local grant",{"workspace":S},("workspace",)),
spec("research_log_tail","Read bounded redacted log tail in granted Windows workspace. Prefer over legacy run_command; never use shell for log reads.",{"workspace":S,"path":S,"max_bytes":{"type":"integer"}},("workspace","path")),
spec("research_checkpoint_status","Inspect checkpoint directory, slots count and manifest existence in granted workspace without commands.",{"workspace":S,"directory":S},("workspace","directory")),
spec("research_monitor","Read bridge-host CPU and workspace disk capacity with process-own grant; not remote WSL metrics.",{"workspace":S},("workspace",)),
spec("research_capabilities","Discover actual grants and supported research operations. Prefer typed tools; do not request legacy approval as automatic fallback.",{})]
class Legacy:
    def __init__(self,argv):
        env={k:v for k,v in os.environ.items() if not k.upper().startswith("CONTROL_PLANE_")}
        self.p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=None,text=True,encoding="utf-8",bufsize=1,env=env,creationflags=acp_background.console_flags())
    def call(self,r):
        self.p.stdin.write(js(r)+"\n"); self.p.stdin.flush()
        if "id" not in r: return None
        while True:
            line=self.p.stdout.readline()
            if not line: raise RuntimeError("Legacy MCP exited")
            v=json.loads(line)
            if v.get("id")==r["id"]: return v
    def close(self):
        self.p.stdin.close()
        try: self.p.wait(timeout=3)
        except subprocess.TimeoutExpired: self.p.terminate()
RECOVERY_TOOL=spec("agent_submit_recoverable","Queue fixed transactional hash receipts in locally enabled test workspace; no CLI, network or arbitrary commands",{"total":{"type":"integer","minimum":1,"maximum":128},"input_sha256":S,"idempotency_key":S},("total","input_sha256","idempotency_key"),False)
_DIAG_MAX=160
_DIAG_LABELS={"RESOURCE_READ","BATCH_UI_POLL","BATCH_UI_CLAIM","BATCH_UI_TRACE","HANDSHAKE","POLL_RECEIPT","POLL_RESPONSE","POLL_ERROR"}
_DIAG_FIELDS={"uri","ok","batch_id","transport","phase","receipt","response","error"}
_DIAG_TRANSPORTS={"mcp-apps","compat"}
_DIAG_SECRET_RE=re.compile(r"(?i)(?:sk-[\w-]{12,}|nvapi-[\w-]+|(?:authorization|api[_-]?key|token|password|secret)\s*[:=]\s*(?:bearer\s+)?[^\s,;]+|TICKET-SECRET-[\w-]+)")
def _diag(label, **fields):
    """Bounded, sanitized fail-open diagnostics to stderr only.

    Constant event labels, capped fields. No raw arguments, tickets, prompts,
    exception strings, or URLs from users. Never swallows real tool errors.
    The entire diagnostic path (field building, scrubbing, write) is inside
    try so a diagnostic failure can never affect functionality.
    """
    try:
        if label not in _DIAG_LABELS:
            return
        parts=[label]
        for k,v in fields.items():
            if v is None or k not in _DIAG_FIELDS: continue
            if k=="transport" and v not in _DIAG_TRANSPORTS: continue
            if k=="batch_id":
                try:
                    import uuid as _uuid
                    _uuid.UUID(str(v))
                except Exception:
                    continue
            s=_DIAG_SECRET_RE.sub("[REDACTED]",scrub(str(v)))
            if len(s)>_DIAG_MAX: s=s[:_DIAG_MAX]+"…"
            parts.append(str(k)+"="+s)
        sys.stderr.write("ACP_DIAG "+" ".join(parts)+"\n")
        sys.stderr.flush()
    except Exception:
        pass
def dispatch(q,legacy,r):
    m=r.get("method"); params=r.get("params",{}); name=params.get("name")
    import normal_batches
    batch_enabled=normal_batches.policy(q.c) is not None
    ui_enabled=q.c.get("normal_batches_ui") is True and batch_enabled
    combined_enabled=ui_enabled and q.c.get("normal_combined_dispatch") is True
    if combined_enabled:
        import acp_combined_dispatch_candidate_20261214 as combined
        if m=="tools/call" and name in {t["name"] for t in combined.tools(q.c)}:
            try:
                data=combined.call(q,name,params.get("arguments",{}))
                ticket=data.pop("ticket",None)
                result={"content":[{"type":"text","text":js(data)}],"structuredContent":data}
                if ticket:result["_meta"]={"acp_ui_ticket":ticket}
            except (ValueError,TypeError,KeyError,PermissionError,sqlite3.Error,OSError):
                result={"isError":True,"content":[{"type":"text","text":"Combined request rejected or uncertain; reconcile the same idempotency key and inspect batch status."}]}
            return {"jsonrpc":"2.0","id":r.get("id"),"result":result}
    if ui_enabled and m=="tools/call" and name=="batch_watch" and params.get("arguments",{}).get("auto_resume") is True:
        from acp_combined_dispatch_candidate_20261214 import is_combined_batch
        try:
            guarded=is_combined_batch(q,params.get("arguments",{}).get("batch_id"))
        except (ValueError,TypeError,KeyError,sqlite3.Error,OSError):
            guarded=True
        if guarded:
            return {"jsonrpc":"2.0","id":r.get("id"),"result":{"isError":True,"content":[{"type":"text","text":"Existing combined continuation cannot be rearmed through legacy batch_watch; inspect its status and preserve its batch ID."}]}}
    if ui_enabled:
        import normal_ui
        if m=="initialize":
            res=legacy.call(r)
            if res and "result" in res:res["result"].setdefault("capabilities",{}).setdefault("resources",{})
            return res
        if m=="resources/list":
            res=legacy.call(r)
            if res and "result" in res:
                if res["result"].get("nextCursor"):raise ValueError("Legacy paginated resources unsupported")
                resources=res["result"].setdefault("resources",[])
                if any(x["uri"] in ((normal_ui.URI,normal_ui.ROLLING_URI) if combined_enabled else (normal_ui.URI,)) for x in resources):raise ValueError("Resource collision")
                resources.append(normal_ui.resource())
                if combined_enabled:resources.append(normal_ui.rolling_resource())
                return res
            if res and res.get("error",{}).get("code")==-32601:
                return {"jsonrpc":"2.0","id":r.get("id"),"result":{"resources":[normal_ui.resource()]+([normal_ui.rolling_resource()] if combined_enabled else [])}}
            return res
        if m=="resources/read" and params.get("uri") in ((normal_ui.URI,normal_ui.ROLLING_URI) if combined_enabled else (normal_ui.URI,)):
            uri=params.get("uri")
            try:
                result=normal_ui.read(uri)
                _diag("RESOURCE_READ", uri=uri, ok=True)
                return {"jsonrpc":"2.0","id":r.get("id"),"result":result}
            except Exception as e:
                _diag("RESOURCE_READ", uri=uri, ok=False, error=type(e).__name__)
                raise
        if m=="tools/call" and name=="batch_ui_poll" and combined_enabled:
            args=params.get("arguments",{})
            diag_fields={k:args.get(k) for k in ("batch_id","transport")} if isinstance(args,dict) else {}
            _diag("POLL_RECEIPT", **diag_fields)
            try:
                data=normal_ui.Watch(q).poll(**params.get("arguments",{}))
                result={"content":[{"type":"text","text":js(data)}],"structuredContent":data}
                _diag("POLL_RESPONSE", ok=True, **diag_fields)
            except (ValueError,TypeError,KeyError,sqlite3.Error,OSError):
                result={"isError":True,"content":[{"type":"text","text":"Rolling lease unavailable; preserve original batch ID."}]}
                _diag("POLL_ERROR", ok=False, **diag_fields)
            except Exception:
                _diag("POLL_ERROR", ok=False, **diag_fields)
                raise
            return {"jsonrpc":"2.0","id":r.get("id"),"result":result}
        if m=="tools/call" and name in {t["name"] for t in normal_ui.TOOLS}:
            try:
                watch=normal_ui.Watch(q)
                a=params.get("arguments",{})
                data=watch.render(**a) if name=="batch_watch" else watch.trace(**a) if name=="batch_ui_trace" else watch.claim(**a)
                ticket=data.pop("ticket",None)
                result={"content":[{"type":"text","text":js(data)}],"structuredContent":data}
                if ticket:result["_meta"]={"acp_ui_ticket":ticket}
            except (ValueError,TypeError,KeyError):
                result={"isError":True,"content":[{"type":"text","text":"UI continuation unavailable; use batch_status and manual review."}]}
            return {"jsonrpc":"2.0","id":r.get("id"),"result":result}
    if m=="tools/list":
        res=legacy.call(r)
        if "result" in res:
            if res["result"].get("nextCursor"): raise ValueError("Legacy paginated list unsupported")
            exposed=TOOLS+([RECOVERY_TOOL] if recovery_controller.enabled(q.c) else [])+(normal_batches.TOOLS if batch_enabled else [])
            if ui_enabled:
                exposed=[dict(t,_meta={"ui":{"visibility":["model","app"]},"openai/widgetAccessible":True}) if t["name"]=="batch_status" else t for t in exposed]+normal_ui.TOOLS
            if combined_enabled:exposed+=combined.tools(q.c)+[normal_ui.POLL_TOOL]
            if set(t["name"] for t in res["result"]["tools"]) & set(t["name"] for t in exposed): raise ValueError("Tool name collision")
            res["result"]["tools"]+=exposed
        return res
    handlers={"agent_info":q.info,"agent_scheduler_snapshot":q.scheduler_snapshot,"agent_submit":q.submit,"agent_submit_graph":q.submit_graph,"agent_graph_status":q.graph_status,"agent_status":q.status,"agent_result":lambda job_id:q.status(job_id,True),"agent_list_jobs":q.list,"agent_cancel_queued":q.cancel,
              "research_grants":lambda:research_policy.grants(q.c),
              "research_read":lambda workspace,path:research_policy.read(q.c,workspace,path),
              "research_write":lambda workspace,path,content,expected_sha256:research_policy.write(q.c,workspace,path,content,expected_sha256),
              "research_binance_spec":lambda workspace,url:research_policy.binance_spec(q.c,workspace,url),
              "research_process_self":lambda workspace:{"pid":os.getpid(),"grant":bool(research_policy.check(q.c,workspace,"process-own"))},
              "research_log_tail":lambda workspace,path,max_bytes=12000:research_policy.log_tail(q.c,workspace,path,max_bytes),
              "research_checkpoint_status":lambda workspace,directory:research_policy.checkpoint_status(q.c,workspace,directory),
              "research_monitor":lambda workspace:research_policy.resource_snapshot(q.c,workspace),
              "research_capabilities":lambda:{"grants":research_policy.grants(q.c),"prefer":["research_log_tail","research_checkpoint_status","research_monitor","research_wsl_log_tail","research_wsl_checkpoint","research_wsl_resources","research_read","research_write","list_files","read_file","system_snapshot","job_status","job_log"],"optional_wsl":["research_wsl_offline_run","research_wsl_download"],"requirements":"WSL tools require current gateway, local scoped grants and locally qualified fixed offline profiles","unsupported":["arbitrary_python","durable_long_running_training"],"artifact_export":"bounded opaque file, private gateway state","legacy_fallback":"explicit local approval only; never auto-fallback"}}
    handlers["agent_submit_recoverable"]=lambda total,input_sha256,idempotency_key:recovery_controller.submit(q,total,input_sha256,idempotency_key)
    if m=="tools/call" and batch_enabled and name in {t["name"] for t in normal_batches.TOOLS}:
        try:
            data=normal_batches.Normal(q).handlers()[name](**params.get("arguments",{}));result={"content":[{"type":"text","text":js(data)}]}
            if ui_enabled:result["structuredContent"]=data
        except (ValueError,TypeError,KeyError):result={"isError":True,"content":[{"type":"text","text":"Batch request rejected: check membership, policy, arguments or completion."}]}
        return {"jsonrpc":"2.0","id":r.get("id"),"result":result}
    if m=="tools/call" and name in handlers:
        try:
            data=handlers[name](**params.get("arguments",{})); result={"content":[{"type":"text","text":js(data)}]}
        except Exception as e: result={"isError":True,"content":[{"type":"text","text":scrub(str(e))}]}
        return {"jsonrpc":"2.0","id":r.get("id"),"result":result}
    return legacy.call(r)
def serve(c):
    sys.stdin.reconfigure(encoding="utf-8"); sys.stdout.reconfigure(encoding="utf-8")
    q=Queue(c); legacy=Legacy(c["legacy_argv"])
    try:
        for line in sys.stdin:
            r={}
            try: r=json.loads(line); res=dispatch(q,legacy,r)
            except Exception as e: res={"jsonrpc":"2.0","id":r.get("id") if isinstance(r,dict) else None,"error":{"code":-32603,"message":scrub(str(e))}}
            if res is not None: print(js(res),flush=True)
    finally: legacy.close()
def main():
    p=argparse.ArgumentParser(); p.add_argument("--config",required=True); p.add_argument("mode",choices=["serve","worker","once","doctor","ack-recovery","grant-research","revoke-research","select-cli","request-stop"]); p.add_argument("--adapter"); p.add_argument("--workspace"); p.add_argument("--job-id"); p.add_argument("--reason"); p.add_argument("--operations",nargs="+"); p.add_argument("--hours",type=int,default=24); a=p.parse_args(); c=load(a.config)
    if a.mode=="serve": serve(c)
    elif a.mode=="doctor": print(js(Queue(c).info()))
    elif a.mode=="request-stop":
        if not a.job_id or not a.workspace or not a.reason:raise ValueError("Exact job ID, workspace and reason required")
        print(js(Queue(c).request_stop(a.job_id,a.workspace,a.reason)))
    elif a.mode=="select-cli":
        if not sys.stdin.isatty() or not a.adapter: raise PermissionError("Local interactive terminal and --adapter required")
        print(js(Queue(c).select(a.adapter)))
    elif a.mode in ("grant-research","revoke-research"):
        if not sys.stdin.isatty() or not a.workspace: raise PermissionError("Interactive local terminal required")
        if a.mode=="grant-research":
            print("LOCAL RESEARCH GRANT",a.workspace,a.operations,"hours",a.hours)
            if input("Type AUTHORIZE_RESEARCH to activate: ")!="AUTHORIZE_RESEARCH": raise PermissionError("Not authorized")
            print(js(research_policy.local_change(c,a.workspace,a.operations,a.hours)))
        else:
            if input("Type REVOKE_RESEARCH to revoke: ")!="REVOKE_RESEARCH": raise PermissionError("Not authorized")
            print(js(research_policy.local_change(c,a.workspace,revoke=True)))
    elif a.mode=="ack-recovery":
        if not sys.stdin.isatty() or not a.workspace: raise PermissionError("Local interactive acknowledgment required")
        with lock(c["state_dir"]):
            if input("Inspect orphan processes and effects first; type ACK_RECOVERY: ")!="ACK_RECOVERY": raise PermissionError("Not acknowledged")
            Queue(c).ack(a.workspace)
    else: worker(c,a.mode=="once")
if __name__=="__main__": main()
