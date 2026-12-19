"""Opt-in graph-scoped worktree scheduler custody. Local trusted repositories only.
Queue DB is the authority; no second SQLite transaction, merge, cleanup or replay.
No OS sandbox or hostile same-account guarantees. Initial qualification scope: test.
"""
from pathlib import Path
import hashlib,json,os,sqlite3,time,uuid
from dataclasses import dataclass
import adaptive_dag,adaptive_lifecycle
import acp_worktree_custody_candidate_20261214 as custody

def digest_file(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for x in iter(lambda:f.read(1048576),b""):h.update(x)
    return h.hexdigest()
def ident(p):
    p=custody.exact_dir(p);s=p.stat()
    if not s.st_ino:raise ValueError("Physical directory identity unavailable")
    return str(s.st_dev)+":"+str(s.st_ino)
@dataclass(frozen=True)
class Profile:
    workspace:str; graph_key:str; graph_digest:str; commit:str; repo:Path; base:Path; git_exe:Path; git_sha256:str; origin_url:str|None=None
    @property
    def binding(self):
        return adaptive_dag.digest([self.workspace,self.graph_key,self.graph_digest,self.commit,str(self.repo),str(self.base),str(self.git_exe),self.git_sha256,self.origin_url])
def profile(c):
    raw=c.get("worktree_scheduler")
    if raw is None or raw is False:return None
    if not isinstance(raw,dict) or set(raw)-{"workspace","graph_key","graph_digest","commit","base","git_exe","git_sha256","origin_url"} or not {"workspace","graph_key","graph_digest","commit","base","git_exe","git_sha256"}<=set(raw):raise ValueError("Exact worktree profile required")
    w=raw["workspace"]
    if w not in c["workspaces"] or w=="ai_control_plane":raise ValueError("Explicit existing non-control-plane workspace required")
    origin=raw.get("origin_url")
    if origin is not None:
        import project_pilot
        if w!="test" or not isinstance(origin,str) or not project_pilot.URL.fullmatch(origin) or origin not in c.get("normal_batches",{}).get("browser_chats",[]) or w not in c.get("normal_batches",{}).get("workspaces",[]) or c.get("normal_batches_ui") is not True or c.get("normal_combined_dispatch") is not True:
            raise ValueError("Initial chat worktree profile requires registered test origin")
    if not isinstance(raw["graph_key"],str) or not adaptive_dag.KEY.fullmatch(raw["graph_key"]) or not raw["graph_key"].startswith("wt-qual:"):raise ValueError("Dedicated graph key required")
    for k in ("graph_digest","git_sha256"):
        if not isinstance(raw[k],str) or len(raw[k])!=64 or any(ch not in "0123456789abcdef" for ch in raw[k]):raise ValueError("Expected SHA256")
    if not isinstance(raw["commit"],str) or not custody.SHA.fullmatch(raw["commit"]):raise ValueError("Pinned commit required")
    repo=custody.exact_dir(c["workspaces"][w]);base=custody.exact_dir(raw["base"])
    for path in [*c["workspaces"].values(),c["state_dir"]]:
        if custody.overlap(base,custody.exact_dir(path)):raise ValueError("Worktree base overlaps workspace or state")
    if not Path(raw["git_exe"]).is_absolute():raise ValueError("Reviewed Git executable must be absolute")
    git=Path(raw["git_exe"]).resolve(strict=True)
    if not git.is_file() or digest_file(git)!=raw["git_sha256"]:raise ValueError("Git executable mismatch")
    return Profile(w,raw["graph_key"],raw["graph_digest"],raw["commit"],repo,base,git,raw["git_sha256"],origin)
def migrate(d):
    d.execute("""CREATE TABLE IF NOT EXISTS acp_worktree_leases(
    job TEXT PRIMARY KEY REFERENCES jobs(id),workspace TEXT NOT NULL,graph TEXT NOT NULL,
    binding TEXT NOT NULL,path TEXT UNIQUE NOT NULL,commit_sha TEXT NOT NULL,
    state TEXT NOT NULL,physical_id TEXT UNIQUE,repo_id TEXT NOT NULL,base_id TEXT NOT NULL,
    updated REAL NOT NULL)""")
    d.execute("""CREATE TABLE IF NOT EXISTS acp_worktree_integration(
    workspace TEXT PRIMARY KEY,graph TEXT NOT NULL,binding TEXT NOT NULL,
    owner TEXT NOT NULL,fence_id TEXT NOT NULL UNIQUE,acquired REAL NOT NULL)""")
    d.execute("""CREATE TABLE IF NOT EXISTS acp_worktree_graph(
    graph TEXT PRIMARY KEY,workspace TEXT NOT NULL,binding TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL,created REAL NOT NULL)""")
    d.execute("""CREATE TABLE IF NOT EXISTS acp_worktree_batch(
    batch TEXT PRIMARY KEY,graph TEXT NOT NULL UNIQUE,binding TEXT NOT NULL UNIQUE)""")
    d.execute("""CREATE TABLE IF NOT EXISTS acp_worktree_archive(
    job TEXT PRIMARY KEY,workspace TEXT NOT NULL,record TEXT NOT NULL,digest TEXT NOT NULL,archived REAL NOT NULL)""")
def dedicated(d,p,w):
    return (p is not None and p.workspace==w) or bool(d.execute("SELECT 1 FROM acp_worktree_leases WHERE workspace=? UNION SELECT 1 FROM acp_worktree_integration WHERE workspace=? UNION SELECT 1 FROM acp_worktree_graph WHERE workspace=? AND state='ACTIVE'",(w,w,w)).fetchone())
def authorize_single(d,p,w):
    if dedicated(d,p,w):raise PermissionError("Dedicated worktree workspace requires the exact approved graph")
def authorize_graph(d,p,nodes,graph_key,adapter,workspaces,*,bound=False):
    normalized=adaptive_dag.validate(nodes,workspaces)
    scopes={n["workspace"] for n in normalized}
    if not any(dedicated(d,p,w) for w in scopes):return
    if not p or bool(p.origin_url)!=bound or scopes!={p.workspace} or graph_key!=p.graph_key or adapter!="forge" or adaptive_dag.digest([normalized,adapter])!=p.graph_digest or not 2<=len(normalized)<=16 or any(n["depends_on"] or n["depends_on_jobs"] for n in normalized):
        raise PermissionError("Worktree graph is not the exact approved independent graph")
    if d.execute("SELECT 1 FROM acp_worktree_integration WHERE workspace=?",(p.workspace,)).fetchone() or d.execute("SELECT 1 FROM acp_worktree_leases WHERE workspace=? AND (binding!=? OR state='UNCERTAIN')",(p.workspace,p.binding)).fetchone():
        raise PermissionError("Worktree custody quarantine or integration lock")
    if d.execute("SELECT 1 FROM acp_worktree_graph WHERE workspace=? AND state='ACTIVE' AND binding!=?",(p.workspace,p.binding)).fetchone():raise PermissionError("Earlier worktree graph custody still active")
    old=d.execute("SELECT g.id,w.binding,w.state FROM acp_graphs g LEFT JOIN acp_worktree_graph w ON w.graph=g.id WHERE g.idem=?",(p.graph_key,)).fetchone()
    if old and (old["binding"]!=p.binding or old["state"]!="ACTIVE"):raise PermissionError("Existing graph not owned by this active custody")
    hb=d.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
    mark=d.execute("SELECT value FROM meta WHERE key='worktree_protocol'").fetchone()
    if not hb or not mark or mark[0]!="wt-v1:"+p.binding+":"+hb[0] or not 0<=time.time()-float(hb[0])<15:
        raise PermissionError("Worktree-compatible worker heartbeat required")
def record_graph(d,p,nodes,g):
    if p is None or {n["workspace"] for n in nodes}!={p.workspace}:return
    old=d.execute("SELECT workspace,binding,state FROM acp_worktree_graph WHERE graph=?",(g["graph_id"],)).fetchone()
    if old:
        if tuple(old)!=(p.workspace,p.binding,"ACTIVE"):raise PermissionError("Graph custody conflict")
    else:d.execute("INSERT INTO acp_worktree_graph VALUES(?,?,?,'ACTIVE',?)",(g["graph_id"],p.workspace,p.binding,time.time()))
def graph_member(d,p,j):
    if p is None or j["workspace"]!=p.workspace or j["adapter"]!="forge" or j["native_id"] is not None:return None
    g=d.execute("""SELECT g.id,g.idem,g.digest FROM acp_graph_nodes n JOIN acp_graphs g ON g.id=n.graph_id WHERE n.job_id=?""",(j["id"],)).fetchone()
    if not g or g["idem"]!=p.graph_key or g["digest"]!=p.graph_digest:return None
    if not d.execute("SELECT 1 FROM acp_worktree_graph WHERE graph=? AND workspace=? AND binding=? AND state='ACTIVE'",(g["id"],p.workspace,p.binding)).fetchone():return None
    if p.origin_url and not d.execute("SELECT 1 FROM acp_worktree_batch WHERE graph=? AND binding=?",(g["id"],p.binding)).fetchone():return None
    rows=d.execute("""SELECT n.name,n.priority,n.signature,j.id,j.workspace,j.prompt,j.adapter,j.session,s.native_id FROM acp_graph_nodes n JOIN jobs j ON j.id=n.job_id JOIN sessions s ON s.id=j.session WHERE n.graph_id=? ORDER BY n.name""",(g["id"],)).fetchall()
    if not 2<=len(rows)<=16 or len({r["session"] for r in rows})!=len(rows):return None
    # This initial profile deliberately accepts independent nodes only.
    if any(r["workspace"]!=p.workspace or r["adapter"]!="forge" or r["signature"]!=adaptive_dag.digest([r["workspace"],r["prompt"],r["adapter"]]) or d.execute("SELECT 1 FROM acp_graph_edges WHERE job_id=?",(r["id"],)).fetchone() for r in rows):return None
    nodes=[dict(name=r["name"],workspace=r["workspace"],prompt=r["prompt"],priority=r["priority"],depends_on=[],depends_on_jobs=[]) for r in rows]
    if adaptive_dag.digest([nodes,"forge"])!=p.graph_digest:return None
    return g["id"]
def eligibility(d,p,j,durable):
    """Return (allowed, graph or None). Persisted custody fails closed on revocation."""
    w=j["workspace"]
    if d.execute("SELECT 1 FROM acp_worktree_integration WHERE workspace=?",(w,)).fetchone():return False,None
    leases=d.execute("SELECT * FROM acp_worktree_leases WHERE workspace=?",(w,)).fetchall()
    if p is None or w!=p.workspace:
        if dedicated(d,p,w):return False,None
        busy=d.execute("""SELECT 1 FROM jobs a WHERE a.workspace=? AND (a.status='RUNNING' OR (a.status IN ('INTERRUPTED','TIMED_OUT') AND a.id NOT IN (SELECT job FROM recovery)))""",(w,)).fetchone()
        return not busy,None
    if not durable:return False,None
    g=graph_member(d,p,j)
    if not g or any(r["binding"]!=p.binding or r["graph"]!=g or r["state"]=="UNCERTAIN" or r["job"]==j["id"] for r in leases):return False,None
    owned={r["job"] for r in leases if r["state"] in ("RESERVED","PREPARING","CLAIMED")}
    busy=d.execute("""SELECT id,status FROM jobs WHERE workspace=? AND (status='RUNNING' OR (status IN ('INTERRUPTED','TIMED_OUT') AND id NOT IN (SELECT job FROM recovery)))""",(w,)).fetchall()
    if any(r["status"]!="RUNNING" or r["id"] not in owned for r in busy):return False,None
    return True,g
def reserve(d,p,j,g):
    if not g:return
    path=p.base/("wt-"+uuid.uuid4().hex)
    if path.exists() or path.is_symlink():raise ValueError("Worktree path already exists")
    d.execute("INSERT INTO acp_worktree_leases VALUES(?,?,?,?,?,?,?,NULL,?,?,?)",
      (j["id"],p.workspace,g,p.binding,str(path),p.commit,"RESERVED",ident(p.repo),ident(p.base),time.time()))
def git_runner(p):
    # Reuse reviewed fixed-argv Git runner, not its separate registry.
    if digest_file(p.git_exe)!=p.git_sha256:raise ValueError("Git executable drift")
    obj=object.__new__(custody.Provisioner);obj.repo=p.repo;obj.base=p.base;obj.git_exe=p.git_exe
    return obj
def verify_source(p,r,git):
    if ident(p.repo)!=r["repo_id"] or ident(p.base)!=r["base_id"]:raise ValueError("Physical root drift")
    if Path(git.git(p.repo,"rev-parse","--show-toplevel")).resolve()!=p.repo:raise ValueError("Source root mismatch")
    if git.git(p.repo,"rev-parse","HEAD")!=p.commit:raise ValueError("Source HEAD drift")
    if git.git(p.repo,"status","--porcelain","--untracked-files=all","--ignored=matching"):raise ValueError("Source not pristine")
def verify_tree(p,r,git):
    verify_source(p,r,git)
    path=custody.exact_dir(r["path"])
    if path.parent!=p.base or not path.name.startswith("wt-"):raise ValueError("Worktree escaped")
    git.verify(custody.Lease(r["job"],r["job"],path,p.commit,"READY"))
    if git.git(path,"status","--porcelain","--untracked-files=all","--ignored=matching"):raise ValueError("Worktree not pristine")
    phy=ident(path)
    if phy in (r["repo_id"],r["base_id"]) or r["physical_id"] not in (None,phy):raise ValueError("Physical worktree identity mismatch")
    return path,phy
def peer_barrier(d,p,r):
    if d.execute("SELECT 1 FROM acp_worktree_integration WHERE workspace=?",(p.workspace,)).fetchone():
        raise ValueError("Integration lock held")
    if d.execute("SELECT 1 FROM acp_worktree_leases WHERE workspace=? AND (binding!=? OR graph!=? OR state='UNCERTAIN')",(p.workspace,p.binding,r["graph"])).fetchone():
        raise ValueError("Workspace custody quarantine")
def prepare(q,j):
    """Called before CLI launch; persist claim before Popen. No retry after reservation."""
    p=q.worktree_profile
    with q.db(True) as d:
        r=d.execute("SELECT * FROM acp_worktree_leases WHERE job=?",(j["id"],)).fetchone()
        if not r:
            if dedicated(d,p,j["workspace"]):raise ValueError("Worktree reservation required")
            return Path(q.c["workspaces"][j["workspace"]]),False
        if not p or r["state"]!="RESERVED" or r["binding"]!=p.binding or graph_member(d,p,j)!=r["graph"]:raise ValueError("Worktree reservation mismatch")
        r=dict(r)
        peer_barrier(d,p,r)
        if d.execute("UPDATE acp_worktree_leases SET state='PREPARING',updated=? WHERE job=? AND state='RESERVED'",(time.time(),j["id"])).rowcount!=1:raise ValueError("Worktree preparation conflict")
    git=git_runner(p);verify_source(p,r,git)
    path=Path(r["path"])
    if path.exists() or path.is_symlink():raise ValueError("Unexpected preexisting reserved path")
    # Suppress hooks from trusted local repo for this fixed provisioning command.
    no_hooks=p.base/"acp-no-hooks"
    if no_hooks.exists() or no_hooks.is_symlink():raise ValueError("Hook suppression path must not exist")
    git.git(p.repo,"-c","core.hooksPath="+str(no_hooks),"worktree","add","--detach",str(path),p.commit)
    path,phy=verify_tree(p,r,git)
    with q.db(True) as d:
        peer_barrier(d,p,r)
        if d.execute("UPDATE acp_worktree_leases SET state='CLAIMED',physical_id=?,updated=? WHERE job=? AND state='PREPARING' AND binding=?",(phy,time.time(),j["id"],p.binding)).rowcount!=1:raise ValueError("Worktree claim conflict")
    return path,True
def before_launch(q,j,path):
    with q.db() as d:
        r=d.execute("SELECT * FROM acp_worktree_leases WHERE job=?",(j["id"],)).fetchone()
        if not r:return
        p=q.worktree_profile
        if not p or r["state"]!="CLAIMED" or r["binding"]!=p.binding or graph_member(d,p,j)!=r["graph"]:raise ValueError("Worktree launch not authorized")
        peer_barrier(d,p,r)
        checked,phy=verify_tree(p,r,git_runner(p))
        if checked!=path or phy!=r["physical_id"]:raise ValueError("Worktree changed before launch")
def terminal(d,j,status):
    # Any failed/uncertain launch holds the logical workspace. Successful effects
    # are retained for explicit integration; never auto-delete or re-use.
    d.execute("UPDATE acp_worktree_leases SET state=?,updated=? WHERE job=? AND state IN ('RESERVED','PREPARING','CLAIMED')",
      ("RETAINED" if status=="SUCCEEDED" else "UNCERTAIN",time.time(),j["id"]))
def recover(d):
    # Before legacy PREPARED requeue; a reservation may already have Git effects.
    rows=d.execute("SELECT job FROM acp_worktree_leases WHERE state IN ('RESERVED','PREPARING','CLAIMED')").fetchall()
    for (job,) in rows:
        d.execute("UPDATE acp_worktree_leases SET state='UNCERTAIN',updated=? WHERE job=?",(time.time(),job))
        if d.execute("UPDATE jobs SET status='INTERRUPTED',finished=?,error='Worktree custody uncertain after restart; no replay' WHERE id=? AND status IN ('RUNNING','QUEUED')",(time.time(),job)).rowcount:
            adaptive_lifecycle.terminal(d,job,"INTERRUPTED")
def acquire_integration(q,owner):
    """Local candidate API only; no public MCP mutation or merge operation."""
    p=q.worktree_profile;custody.key(owner)
    if not p:raise ValueError("Worktree policy disabled")
    with q.db(True) as d:
        rows=d.execute("SELECT l.*,j.status FROM acp_worktree_leases l JOIN jobs j ON j.id=l.job WHERE l.workspace=?",(p.workspace,)).fetchall()
        if not rows or any(r["binding"]!=p.binding or r["state"]!="RETAINED" or r["status"]!="SUCCEEDED" for r in rows):raise ValueError("All custody must be retained and successful")
        graphs={r["graph"] for r in rows}
        if len(graphs)!=1:raise ValueError("Mixed graphs")
        graph=next(iter(graphs))
        if d.execute("SELECT count(*) FROM acp_graph_nodes WHERE graph_id=?",(graph,)).fetchone()[0]!=len(rows):raise ValueError("Graph incomplete")
        if d.execute("SELECT 1 FROM jobs WHERE workspace=? AND status IN ('RUNNING','QUEUED','INTERRUPTED','TIMED_OUT')",(p.workspace,)).fetchone():raise ValueError("Workspace not idle")
        git=git_runner(p)
        for r in rows:
            verify_source(p,r,git)
            path=custody.exact_dir(r["path"])
            if path.parent!=p.base or ident(path)!=r["physical_id"] or Path(git.git(path,"rev-parse","--show-toplevel")).resolve()!=path or Path(git.git(path,"rev-parse","--path-format=absolute","--git-common-dir")).resolve()!=Path(git.git(p.repo,"rev-parse","--path-format=absolute","--git-common-dir")).resolve():
                raise ValueError("Retained worktree identity mismatch")
        fence_id=uuid.uuid4().hex
        d.execute("INSERT INTO acp_worktree_integration VALUES(?,?,?,?,?,?)",(p.workspace,graph,p.binding,owner,fence_id,time.time()))
        return fence_id
def release_integration(q,owner,fence_id):
    p=q.worktree_profile
    if not p:raise ValueError("Worktree policy disabled")
    with q.db(True) as d:
        if d.execute("DELETE FROM acp_worktree_integration WHERE workspace=? AND binding=? AND owner=? AND fence_id=?",(p.workspace,p.binding,owner,fence_id)).rowcount!=1:raise ValueError("Integration ownership mismatch")

def normal_scope(q,nodes,idem,origin,adapter):
    """Called before creating an OPEN intent. Legacy routes never call this."""
    p=q.worktree_profile
    with q.db() as d:
        if not any(dedicated(d,p,n["workspace"]) for n in nodes):return None
        if not p or not p.origin_url or p.origin_url!=origin:
            raise PermissionError("Exact registered worktree chat required")
        authorize_graph(d,p,nodes,idem,adapter,q.c["workspaces"],bound=True)
        return p.binding
def mark_intent(d,b,binding):
    d.execute("CREATE TABLE IF NOT EXISTS normal_worktree_intent(batch TEXT PRIMARY KEY REFERENCES batches(id),binding TEXT NOT NULL UNIQUE)")
    d.execute("INSERT INTO normal_worktree_intent VALUES(?,?)",(b,binding))
def existing_bound(d,p,nodes,batch,adapter):
    """Exact existing graph only, no admission or retry of its jobs."""
    normalized=adaptive_dag.validate(nodes,[p.workspace])
    if adapter!="forge" or {n["workspace"] for n in normalized}!={p.workspace} or adaptive_dag.digest([normalized,adapter])!=p.graph_digest:
        raise PermissionError("Worktree payload mismatch")
    old=d.execute("SELECT batch,graph FROM acp_worktree_batch WHERE binding=?",(p.binding,)).fetchone()
    if not old:return None
    if old["batch"]!=batch:raise PermissionError("Worktree batch already bound")
    g=d.execute("SELECT g.id,g.idem,g.digest,w.binding,w.workspace,w.state FROM acp_graphs g JOIN acp_worktree_graph w ON w.graph=g.id WHERE g.id=?",(old["graph"],)).fetchone()
    if not g or tuple(g)!=(old["graph"],p.graph_key,p.graph_digest,p.binding,p.workspace,"ACTIVE"):raise PermissionError("Existing graph custody mismatch")
    rows=d.execute("SELECT n.name,n.priority,n.signature,j.id,j.workspace,j.prompt,j.adapter,j.session FROM acp_graph_nodes n JOIN jobs j ON j.id=n.job_id WHERE n.graph_id=? ORDER BY n.name",(old["graph"],)).fetchall()
    if len(rows)!=len(normalized) or len({r["session"] for r in rows})!=len(rows):raise PermissionError("Existing graph membership mismatch")
    for r,n in zip(rows,normalized):
        if any(r[k]!=n[k] for k in ("name","priority","workspace","prompt")) or r["adapter"]!="forge" or r["signature"]!=adaptive_dag.digest([r["workspace"],r["prompt"],r["adapter"]]) or d.execute("SELECT 1 FROM acp_graph_edges WHERE job_id=?",(r["id"],)).fetchone():
            raise PermissionError("Existing graph membership mismatch")
    return adaptive_dag.snapshot(d,old["graph"])
def bound_batch(d,q,b,nodes,adapter):
    p=q.worktree_profile
    marked=d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_worktree_intent'").fetchone()
    row=d.execute("SELECT binding FROM normal_worktree_intent WHERE batch=?",(b,)).fetchone() if marked else None
    with q.db() as db:
        protected=any(dedicated(db,p,n["workspace"]) for n in nodes)
        if not protected and not row:return None
        if not p or not p.origin_url or not row or row[0]!=p.binding:raise PermissionError("Worktree batch binding required")
        route=d.execute("SELECT b.idem,b.owner,o.url,o.browser_state FROM batches b JOIN normal_origin o ON o.batch=b.id WHERE b.id=?",(b,)).fetchone()
        combined=d.execute("SELECT version FROM normal_combined_intent WHERE batch=?",(b,)).fetchone()
        if not route or tuple(route)[:3]!=(p.graph_key,"local-acp",p.origin_url) or route[3] not in ("UI_ONLY","UI_CLAIMED") or not combined or combined[0]!=2:
            raise PermissionError("Worktree batch route mismatch")
        if existing_bound(db,p,nodes,b,adapter) is None:
            authorize_graph(db,p,nodes,p.graph_key,adapter,q.c["workspaces"],bound=True)
        return p.binding
def submit_bound(q,nodes,batch,adapter,binding,uid):
    p=q.worktree_profile
    if not p or not p.origin_url or p.binding!=binding:raise PermissionError("Worktree binding revoked")
    with q.db(True) as d:
        old=existing_bound(d,p,nodes,batch,adapter)
        if old is not None:return old
        authorize_graph(d,p,nodes,p.graph_key,adapter,q.c["workspaces"],bound=True)
        if d.execute("SELECT id FROM acp_graphs WHERE idem=?",(p.graph_key,)).fetchone():raise PermissionError("Unbound existing graph")
        g=adaptive_dag.submit(q,d,nodes,p.graph_key,adapter,uid)
        record_graph(d,p,nodes,g)
        d.execute("INSERT INTO acp_worktree_batch VALUES(?,?,?)",(batch,g["graph_id"],binding))
        return g
def reject_legacy(q,nodes):
    with q.db() as d:
        if any(dedicated(d,q.worktree_profile,n["workspace"]) for n in nodes):raise PermissionError("Worktree workspace requires combined origin route")

def ui_scope(d,q,b):
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_worktree_intent'").fetchone():return False
    row=d.execute("SELECT binding FROM normal_worktree_intent WHERE batch=?",(b,)).fetchone()
    if not row:return False
    p=q.worktree_profile
    if not p or not p.origin_url or row[0]!=p.binding or p.origin_url not in q.c.get("normal_batches",{}).get("browser_chats",[]):raise PermissionError("Worktree UI scope revoked")
    return True
