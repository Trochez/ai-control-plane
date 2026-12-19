"""Offline inspection and non-destructive retirement of successful custody.
Never adopts uncertain effects, deletes worktree files, merges, or replays.
Caller owns maintenance barrier: local interactive admin, stopped worker and CLIs.
"""
import hashlib,json,time
from pathlib import Path
import worktree_scheduler as wt
import adaptive_dag
from worktree_monitor import exists
def counts(d):
    return {"active_graphs":d.execute("SELECT count(*) FROM acp_worktree_graph WHERE state!='ARCHIVED'").fetchone()[0] if exists(d,"acp_worktree_graph") else 0,
      "leases":d.execute("SELECT count(*) FROM acp_worktree_leases").fetchone()[0] if exists(d,"acp_worktree_leases") else 0,
      "integration_locks":d.execute("SELECT count(*) FROM acp_worktree_integration").fetchone()[0] if exists(d,"acp_worktree_integration") else 0}
def plan(d,p,graph_id):
    if not p:raise ValueError("Exact original profile required for retirement")
    g=d.execute("SELECT * FROM acp_worktree_graph WHERE graph=?",(graph_id,)).fetchone()
    if not g or g["state"]!="ACTIVE" or g["binding"]!=p.binding or g["workspace"]!=p.workspace:raise ValueError("Active graph binding mismatch")
    if d.execute("SELECT 1 FROM jobs WHERE status IN ('RUNNING','QUEUED')").fetchone():raise ValueError("Drain queue first")
    if d.execute("SELECT 1 FROM acp_worktree_integration WHERE workspace=?",(p.workspace,)).fetchone():raise ValueError("Integration fence held")
    rows=d.execute("SELECT l.*,j.status,j.code,n.name FROM acp_worktree_leases l JOIN jobs j ON j.id=l.job JOIN acp_graph_nodes n ON n.job_id=l.job WHERE l.graph=? ORDER BY n.name",(graph_id,)).fetchall()
    if not rows or len(rows)!=d.execute("SELECT count(*) FROM acp_graph_nodes WHERE graph_id=?",(graph_id,)).fetchone()[0]:raise ValueError("Missing custody; operator reconciliation required")
    git=wt.git_runner(p);records=[]
    for row in rows:
        r=dict(row)
        if r["binding"]!=p.binding or r["state"]!="RETAINED" or r["status"]!="SUCCEEDED" or r["code"]!=0:raise ValueError("Uncertain/non-successful custody cannot retire")
        wt.verify_source(p,r,git)
        path=wt.custody.exact_dir(r["path"])
        if path.parent!=p.base or wt.ident(path)!=r["physical_id"] or Path(git.git(path,"rev-parse","--show-toplevel")).resolve()!=path or Path(git.git(path,"rev-parse","--path-format=absolute","--git-common-dir")).resolve()!=Path(git.git(p.repo,"rev-parse","--path-format=absolute","--git-common-dir")).resolve():raise ValueError("Retained physical identity mismatch")
        # Inventory is descriptive, not a promise that external actors cannot modify files.
        r["observed_head"]=git.git(path,"rev-parse","HEAD")
        r["status_sha256"]=hashlib.sha256(git.git(path,"status","--porcelain","--untracked-files=all","--ignored=matching").encode()).hexdigest()
        records.append(r)
    batch=d.execute("SELECT batch FROM acp_worktree_batch WHERE graph=?",(graph_id,)).fetchone()
    return {"graph":graph_id,"binding":p.binding,"workspace":p.workspace,"batch":batch[0] if batch else None,"records":records,"preserve_directories":True}
def receipt(plan_data,ledger):
    if not plan_data["batch"]:return None
    b=plan_data["batch"]
    r=ledger.execute("SELECT b.state,o.ack,c.event_id,c.results,i.binding FROM batches b JOIN normal_origin o ON o.batch=b.id JOIN completion c ON c.batch=b.id JOIN normal_worktree_intent i ON i.batch=b.id WHERE b.id=?",(b,)).fetchone()
    if not r or r[0]!="COMPLETE" or r[1] is None or r[4]!=plan_data["binding"]:raise ValueError("Review exact completed batch before retirement")
    rows=json.loads(r[3])
    if {x["id"] for x in rows}!={x["job"] for x in plan_data["records"]} or any(x["status"]!="SUCCEEDED" or x["code"]!=0 for x in rows):raise ValueError("Batch member mismatch")
    return {"batch":b,"event_id":r[2],"result_digest":hashlib.sha256(r[3].encode()).hexdigest(),"ack_at":r[1]}
def archive(d,p,graph_id,expected_digest,ledger=None):
    # Exact plan reviewed by operator and recomputed in same queue write transaction.
    data=plan(d,p,graph_id)
    data["batch_receipt"]=receipt(data,ledger) if data["batch"] else None
    if adaptive_dag.digest(data)!=expected_digest:raise ValueError("Retirement plan changed")
    for r in data["records"]:
        record={"lease":r,"graph":graph_id,"retirement_plan_digest":expected_digest,"batch_receipt":data["batch_receipt"],"directories_preserved":True}
        d.execute("INSERT INTO acp_worktree_archive VALUES(?,?,?,?,?)",(r["job"],p.workspace,adaptive_dag.canonical(record),adaptive_dag.digest(record),time.time()))
    d.execute("DELETE FROM acp_worktree_leases WHERE graph=?",(graph_id,))
    if d.execute("UPDATE acp_worktree_graph SET state='ARCHIVED' WHERE graph=? AND state='ACTIVE'",(graph_id,)).rowcount!=1:raise RuntimeError("Archive conflict")
    return data
