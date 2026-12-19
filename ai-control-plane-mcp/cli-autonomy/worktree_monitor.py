"""Read-only custody observations for MCP snapshot and bilingual overview."""
from collections import Counter
def exists(d,name):
    return bool(d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone())
def read(d,c):
    raw=c.get("worktree_scheduler")
    configured=raw.get("workspace") if isinstance(raw,dict) else None
    graphs=[dict(r) for r in d.execute("SELECT graph,workspace,binding,state,created FROM acp_worktree_graph ORDER BY created")] if exists(d,"acp_worktree_graph") else []
    leases=[dict(r) for r in d.execute("SELECT job,workspace,graph,state,path,physical_id,updated FROM acp_worktree_leases ORDER BY updated")] if exists(d,"acp_worktree_leases") else []
    fences=[dict(r) for r in d.execute("SELECT workspace,graph,acquired FROM acp_worktree_integration")] if exists(d,"acp_worktree_integration") else []
    archives=dict(d.execute("SELECT workspace,count(*) FROM acp_worktree_archive GROUP BY workspace")) if exists(d,"acp_worktree_archive") else {}
    active=[r for r in graphs if r["state"]=="ACTIVE"]
    spaces=set([r["workspace"] for r in active+leases+fences])|set(archives)
    if configured:spaces.add(configured)
    return {"configured_workspace":configured,"graphs":active,"leases":leases,"fences":fences,"archived_counts":archives,"workspaces":{w:{"configured":w==configured,"active_graphs":sum(r["workspace"]==w for r in active),"lease_counts":dict(Counter(r["state"] for r in leases if r["workspace"]==w)),"integration_locked":any(r["workspace"]==w for r in fences),"archived":archives.get(w,0)} for w in sorted(spaces)}}
def reason(info,j):
    w=j["workspace"];r=info["workspaces"].get(w)
    if not r or not (r["configured"] or r["active_graphs"] or r["lease_counts"] or r["integration_locked"]):return None
    if r["integration_locked"]:return "worktree_integration_locked"
    if r["lease_counts"].get("UNCERTAIN"):return "worktree_custody_uncertain"
    if not r["configured"]:return "worktree_profile_disabled_custody_retained"
    if any(g["workspace"]==w and g["graph"]==j.get("graph_id") for g in info["graphs"]):return "worktree_admission_not_verified"
    return "worktree_exact_graph_required"
