"""Transactional DAG persistence. Callers own the SQLite write transaction."""
from __future__ import annotations
import hashlib,json,math,re,time,statistics
from dataclasses import asdict
from adaptive_graph import Graph,Node,duration_estimate,quantile

DDL=(
"""CREATE TABLE IF NOT EXISTS acp_graphs(id TEXT PRIMARY KEY, idem TEXT NOT NULL UNIQUE, digest TEXT NOT NULL, created REAL NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS acp_graph_nodes(graph_id TEXT NOT NULL, name TEXT NOT NULL, job_id TEXT UNIQUE NOT NULL, priority INTEGER NOT NULL, signature TEXT NOT NULL, PRIMARY KEY(graph_id,name))""",
"""CREATE TABLE IF NOT EXISTS acp_graph_edges(job_id TEXT NOT NULL, prerequisite TEXT NOT NULL, PRIMARY KEY(job_id,prerequisite))""",
"""CREATE INDEX IF NOT EXISTS acp_graph_edges_prerequisite ON acp_graph_edges(prerequisite)""",
"""CREATE INDEX IF NOT EXISTS acp_graph_nodes_signature ON acp_graph_nodes(signature)""",
)
KEY=re.compile(r"[A-Za-z0-9_.:-]{8,128}")
NAME=re.compile(r"[A-Za-z0-9_.-]{1,64}")

def migrate(db):
    for sql in DDL: db.execute(sql)

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()

def validate(nodes,workspaces):
    if not isinstance(nodes,list) or not 1<=len(nodes)<=256:raise ValueError("Graph requires 1..256 nodes per request")
    normalized=[]
    for n in nodes:
        if not isinstance(n,dict) or set(n)-{"name","workspace","prompt","depends_on","depends_on_jobs","priority"}:raise ValueError("Unknown node fields")
        name=n.get("name");workspace=n.get("workspace");prompt=n.get("prompt");priority=n.get("priority",0)
        deps=n.get("depends_on",[]);external=n.get("depends_on_jobs",[])
        if not isinstance(name,str) or not NAME.fullmatch(name):raise ValueError("Invalid node name")
        if not isinstance(workspace,str) or workspace not in workspaces:raise ValueError("Workspace not authorized")
        if not isinstance(prompt,str) or not 1<=len(prompt)<=7000 or "\x00" in prompt or prompt.startswith("-"):raise ValueError("Invalid prompt")
        if type(priority) is not int or not -100<=priority<=100:raise ValueError("Priority outside -100..100")
        if not isinstance(deps,list) or not isinstance(external,list) or any(not isinstance(k,str) or not k for k in deps+external) or len(set(external))!=len(external):raise ValueError("Invalid dependencies")
        normalized.append(dict(name=name,workspace=workspace,prompt=prompt,priority=priority,depends_on=sorted(deps),depends_on_jobs=sorted(external)))
    Graph(Node(n["name"],tuple(n["depends_on"]),n["priority"]) for n in normalized)
    return sorted(normalized,key=lambda n:n["name"])

def submit(q,db,nodes,idempotency_key,adapter,uid):
    if not isinstance(idempotency_key,str) or not KEY.fullmatch(idempotency_key):raise ValueError("Invalid graph idempotency key")
    nodes=validate(nodes,q.c["workspaces"])
    sig=digest([nodes,adapter])
    old=db.execute("SELECT id,digest FROM acp_graphs WHERE idem=?",(idempotency_key,)).fetchone()
    if old:
        if old["digest"]!=sig:raise ValueError("Graph idempotency conflict")
        return snapshot(db,old["id"])
    # Prevent an old already-running worker from ignoring new graph dependencies.
    marker=db.execute("SELECT value FROM meta WHERE key='scheduler_protocol'").fetchone()
    hb=db.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
    if not marker or not hb or marker[0]!="dag-v1:"+hb[0] or not 0<=time.time()-float(hb[0])<15:
        raise ValueError("Graph-compatible worker heartbeat required")
    for n in nodes:
        for job in n["depends_on_jobs"]:
            row=db.execute("SELECT workspace FROM jobs WHERE id=?",(job,)).fetchone()
            if not row or row["workspace"] not in q.c["workspaces"]:raise ValueError("Unknown or unauthorized prerequisite job")
    gid=uid()
    db.execute("INSERT INTO acp_graphs VALUES(?,?,?,?)",(gid,idempotency_key,sig,time.time()))
    ids={}
    for n in nodes:
        # New independent native sessions only. No replay of effects across graphs.
        j=q._submit(db,n["workspace"],n["prompt"],"graph:"+gid+":"+n["name"],None,adapter)
        ids[n["name"]]=j["id"]
        db.execute("INSERT INTO acp_graph_nodes VALUES(?,?,?,?,?)",(gid,n["name"],j["id"],n["priority"],digest([n["workspace"],n["prompt"],j["adapter"]])))
    for n in nodes:
        for parent in [ids[k] for k in n["depends_on"]]+n["depends_on_jobs"]:
            db.execute("INSERT INTO acp_graph_edges VALUES(?,?)",(ids[n["name"]],parent))
    return snapshot(db,gid)

def propagate(db):
    """A failed prerequisite cancels only queued dependants, transitively."""
    while True:
        cur=db.execute("""UPDATE jobs SET status='CANCELLED',finished=?,error='Dependency failed; not executed'
          WHERE status='QUEUED' AND EXISTS(SELECT 1 FROM acp_graph_edges e LEFT JOIN jobs p ON p.id=e.prerequisite
          WHERE e.job_id=jobs.id AND (p.id IS NULL OR p.status IN ('FAILED','INTERRUPTED','TIMED_OUT','CANCELLED')))""",(time.time(),))
        if not cur.rowcount:return

def snapshot(db,graph_id):
    g=db.execute("SELECT id,created FROM acp_graphs WHERE id=?",(graph_id,)).fetchone()
    if not g:raise ValueError("Unknown graph")
    rows=[dict(r) for r in db.execute("""SELECT n.name,n.job_id,n.priority,n.signature,j.status,j.workspace,j.adapter,j.created,j.finished,w.started
      FROM acp_graph_nodes n JOIN jobs j ON j.id=n.job_id LEFT JOIN job_watchdog w ON w.job=j.id
      WHERE n.graph_id=? ORDER BY n.name""",(graph_id,))]
    ids={r["job_id"] for r in rows}; nodes=[]; durations={}; total=0
    for r in rows:
        deps=[dict(x) for x in db.execute("SELECT e.prerequisite AS job_id,p.status FROM acp_graph_edges e LEFT JOIN jobs p ON p.id=e.prerequisite WHERE e.job_id=? ORDER BY e.prerequisite",(r["job_id"],))]
        r["dependencies"]=deps
        r["queue_reason"]=("dependency_failed" if any(d["status"] in (None,"FAILED","INTERRUPTED","TIMED_OUT","CANCELLED") for d in deps) else "waiting_dependencies" if any(d["status"]!="SUCCEEDED" for d in deps) else "ready_for_resource_and_conflict_checks") if r["status"]=="QUEUED" else None
        nodes.append(Node(r["job_id"],tuple(d["job_id"] for d in deps if d["job_id"] in ids),r["priority"],r["created"]))
        # Exact workspace + prompt + original adapter signature, actual start-to-finish only.
        signature=r.pop("signature")
        values=[x[0] for x in db.execute("""SELECT j.finished-w.started FROM acp_graph_nodes n JOIN jobs j ON j.id=n.job_id JOIN job_watchdog w ON w.job=j.id
          WHERE n.signature=? AND j.adapter=? AND j.status='SUCCEEDED' AND j.finished>=w.started ORDER BY j.finished DESC LIMIT 100""",(signature,r["adapter"]))]
        est=duration_estimate(values)
        remaining=None
        remaining_range=None
        if r["status"]=="SUCCEEDED":remaining=0;remaining_range=[0,0];total+=1
        elif r["status"]=="QUEUED" and est and all(d["status"]=="SUCCEEDED" or d["job_id"] in ids for d in deps):remaining=est.central;remaining_range=[est.low,est.high]
        elif r["status"]=="RUNNING" and r["started"] is not None and len(values)>=5:
            age=max(0,time.time()-r["started"]);tail=[v-age for v in values if v>age]
            if len(tail)>=3:remaining=statistics.median(tail);remaining_range=[quantile(tail,.1),quantile(tail,.9)]
        r["remaining_seconds"]=remaining
        r["remaining_range_seconds"]=remaining_range
        durations[r["job_id"]]=remaining
        r["duration_estimate"]=asdict(est) if est else None
    graph=Graph(nodes);critical,paths=graph.critical_remaining(durations)
    plan=None
    if critical and all(x is not None for x in critical.values()):
        k=max(critical,key=critical.get)
        low,_=graph.critical_remaining({r["job_id"]:r["remaining_range_seconds"][0] for r in rows})
        high,_=graph.critical_remaining({r["job_id"]:r["remaining_range_seconds"][1] for r in rows})
        plan={"seconds":critical[k],"range_seconds":[max(low.values()),max(high.values())],"path":paths[k],"basis":"dependency-only empirical estimate; excludes resource contention; not a calibrated interval","confidence":"low"}
    return {"graph_id":graph_id,"created":g["created"],"nodes":rows,"succeeded":total,"total":len(rows),"critical_path":plan}

def rank_candidates(db,rows,now=None):
    """Only graph candidates need critical-path evaluation; unknown duration uses depth.
    Starvation and explicit priority remain stronger than the critical-path tie break.
    """
    now=time.time() if now is None else now
    graph_ids={}
    for row in rows:
        x=db.execute("SELECT graph_id,priority FROM acp_graph_nodes WHERE job_id=?",(row["id"],)).fetchone()
        if x:graph_ids[row["id"]]=(x[0],x[1])
    if not graph_ids:return rows
    scores={}
    for gid in {x[0] for x in graph_ids.values()}:
        g=snapshot(db,gid);ns=g["nodes"];ids={n["job_id"] for n in ns}
        graph=Graph(Node(n["job_id"],tuple(d["job_id"] for d in n["dependencies"] if d["job_id"] in ids),n["priority"],n["created"]) for n in ns)
        duration={n["job_id"]:n["remaining_seconds"] for n in ns}
        measured,_=graph.critical_remaining(duration)
        depth,_=graph.critical_remaining({n["job_id"]:0 if n["status"]=="SUCCEEDED" else 1 for n in ns})
        for j in ids:scores[j]=(measured[j],depth[j])
    def key(row):
        j=row["id"];age=max(0,now-row["created"])
        if age>=900:return (0,row["created"],0,0,0,j)
        priority=graph_ids.get(j,(None,0))[1]+int(age//60)
        measured,depth=scores.get(j,(None,0))
        return (1,-priority,-(measured if measured is not None else 0),-depth,row["created"],j)
    return sorted(rows,key=key)
