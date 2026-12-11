"""Read-only ledger acceptance checks; no chat actions."""
import contextlib,hashlib,json,sqlite3
from pathlib import Path

def inspect_batch(db,batch,url):
    with contextlib.closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro",uri=True)) as d:
        d.row_factory=sqlite3.Row
        d.execute("PRAGMA query_only=ON")
        d.execute("BEGIN")
        r=d.execute("SELECT b.*,o.url,o.ack,o.browser_state,o.ready_at,c.event_id,c.results FROM batches b JOIN normal_origin o ON o.batch=b.id LEFT JOIN completion c ON c.batch=b.id WHERE b.id=?",(batch,)).fetchone()
        if not r:return {"batch":batch,"errors":["MISSING_BATCH"]}
        r=dict(r)
        members=[dict(x) for x in d.execute("SELECT job,workspace,adapter FROM members WHERE batch=?",(batch,))]
        exists=d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='extension_delivery'").fetchone()
        e=d.execute("SELECT event_id,digest,state FROM extension_delivery WHERE batch=?",(batch,)).fetchone() if exists else None
    digest=hashlib.sha256(r["results"].encode()).hexdigest() if r["results"] is not None else None
    jobs={m["job"] for m in members}
    try:
        a=json.loads(r["results"])
        valid=len(a)==2 and {x["id"] for x in a}==jobs and all(x["status"]=="SUCCEEDED" and x["code"]==0 for x in a)
    except (TypeError,ValueError,KeyError):valid=False
    checks={"OWNER":r["owner"]=="local-acp","ORIGIN":r["url"]==url,"BARRIER":r["state"]=="COMPLETE" and r["completed"] is not None and r["ready_at"] is not None,"ROUTE":r["browser_state"]=="EXTENSION_ONLY","MEMBERS":len(jobs)==2 and all(m["workspace"]=="test" and m["adapter"]=="forge" for m in members),"RESULTS":valid,"EVENT":r["event_id"]=="evt_"+hashlib.sha256(("acp-batch-v1:"+batch).encode()).hexdigest(),"DELIVERY":bool(e and e["event_id"]==r["event_id"] and e["digest"]==digest and e["state"]=="SEND_ATTEMPTED"),"ACK":r["ack"] is not None and r["completed"] is not None and r["ack"]>=r["completed"]}
    return {"batch":batch,"errors":[k for k,v in checks.items() if not v],"digest":digest,"event_id":r["event_id"],"created":r["created"],"ack":r["ack"],"idem":r["idem"],"jobs":sorted(jobs)}

def inspect_cycles(db,chains):
    if len(chains)!=2 or any(len(s)!=2 for s in chains.values()) or len({b for s in chains.values() for b in s})!=4:raise ValueError("Require two distinct batches per origin")
    reports=[];errors=[]
    for url,seq in chains.items():
        a,b=[inspect_batch(db,i,url) for i in seq];reports.extend((a,b))
        if a.get("ack") is None or b.get("created") is None or b["created"]<a["ack"]:errors.append("NEXT_BEFORE_ACK_OR_UNKNOWN")
    jobs=[j for r in reports for j in r.get("jobs",[])]
    if len(jobs)!=8 or len(set(jobs))!=8:errors.append("DISTINCT_JOBS")
    if len({r.get("idem") for r in reports})!=4:errors.append("DISTINCT_KEYS")
    return {"ledger_pass":not errors and all(not r["errors"] for r in reports),"autonomy_proven":False,"errors":errors,"batches":reports,"limitation":"ACK does not authenticate chat identity or prove absence of human intervention. Independent UI evidence required."}
