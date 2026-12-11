"""Read-only recovery inventory. No claims, sends, ACKs or hold changes."""
import contextlib,hashlib,json,os,sqlite3,time
from pathlib import Path
def classify(r,allowed,hold,enabled,now):
    if r["route"]!="EXTENSION_ONLY":return "EXCLUDED_LEGACY"
    if r["owner"]!="local-acp" or r["url"] not in allowed or not r["members"] or r["foreign_members"]:return "POLICY_REVIEW"
    if r["ack"] is not None:return "CLOSED_ACK"
    if r["state"]!="COMPLETE" or r["ready_at"] is None:return "WAIT_BARRIER"
    if r["results"] is None or r["event_id"]!="evt_"+hashlib.sha256(("acp-batch-v1:"+r["id"]).encode()).hexdigest():return "INTEGRITY_REVIEW"
    st=r["delivery_state"]
    if st is not None:
        if r["delivery_event"]!=r["event_id"] or r["delivery_digest"]!=hashlib.sha256(r["results"].encode()).hexdigest():return "INTEGRITY_REVIEW"
        if st in ("SEND_FENCED","SEND_UNCERTAIN","SEND_ATTEMPTED","BLOCKED_AFTER_FENCE"):return "REVIEW_NO_REPLAY"
        if st!="PREPARING" or r["lease_until"] is None:return "INTEGRITY_REVIEW"
    if hold:return "HOLD_ACTIVE"
    if not enabled:return "DELIVERY_DISABLED"
    if st=="PREPARING":return "LEASE_ACTIVE" if r["lease_until"]>now else "LEASE_EXPIRED_REVIEW"
    return "PENDING_REVIEW"
def inventory(db,allowed,hold,enabled,now=None):
    now=time.time() if now is None else now
    with contextlib.closing(sqlite3.connect(Path(db).resolve(strict=True).as_uri()+"?mode=ro",uri=True,timeout=2)) as d:
        d.row_factory=sqlite3.Row
        d.execute("PRAGMA query_only=ON")
        d.execute("BEGIN")
        exists=d.execute("select 1 from sqlite_master where type='table' and name='extension_delivery'").fetchone()
        fields="e.state delivery_state,e.event_id delivery_event,e.digest delivery_digest,e.lease_until" if exists else "NULL delivery_state,NULL delivery_event,NULL delivery_digest,NULL lease_until"
        join="LEFT JOIN extension_delivery e ON e.batch=b.id" if exists else ""
        sql="SELECT b.id,b.owner,b.state,o.url,o.ack,o.browser_state route,o.ready_at,c.event_id,c.results,(SELECT count(*) FROM members m WHERE m.batch=b.id) members,(SELECT count(*) FROM members m WHERE m.batch=b.id AND m.workspace!='test') foreign_members,"+fields+" FROM batches b JOIN normal_origin o ON o.batch=b.id LEFT JOIN completion c ON c.batch=b.id "+join+" ORDER BY b.created,b.id"
        items=[{"batch_id":r["id"],"route":r["route"],"state":classify(r,allowed,hold,enabled,now)} for r in d.execute(sql)]
    counts={}
    for x in items:counts[x["state"]]=counts.get(x["state"],0)+1
    return {"read_only":True,"hold":hold,"delivery_enabled":enabled,"counts":counts,"batches":items,"autonomy_proven":False}
if __name__=="__main__":
    b=Path(os.environ["LOCALAPPDATA"])
    c=json.loads((b/"ACP-CLI-Autonomy-v2/config.json").read_text(encoding="utf-8-sig"))
    s=Path(c["state_dir"]);p=c["normal_batches"]
    if p["workspaces"]!=["test"]:raise SystemExit("Unexpected workspace policy")
    print(json.dumps(inventory(s/"normal-batches.sqlite3",p["browser_chats"],(s/"normal-chat-browser-hold.json").exists(),(b/"ACP-Browser-Bridge-Probe-0.1/extension-delivery-enabled").is_file()),indent=2))
