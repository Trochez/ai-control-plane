"""Immutable semantic-review attestation for the locally scoped V7 pilot.
The MCP caller is trusted under the existing local plugin grant. The supplied
origin URL is a scope locator, NOT authentication of the reviewer or chat.
No verdict changes, automatic review, dispatch, or ACK side effects.
"""
import time
from pathlib import Path
from types import SimpleNamespace
import evidence_engine as e
import project_evidence_v7 as v
from structured_output_gateway import OutputError,need
from batch_events import transaction
REASONS={"APPROVED":{"ALL_FINDINGS_ACCEPTED"},"REJECTED":{"CONTRADICTION","INSUFFICIENT_SUPPORT","FUNCTIONAL_FAILURE","OTHER_SEMANTIC_FAILURE"}}
DDL="""CREATE TABLE IF NOT EXISTS normal_semantic_review(
 batch TEXT PRIMARY KEY REFERENCES batches(id), record TEXT NOT NULL, digest TEXT NOT NULL)"""
def delivery(d,p,b,*,require_return=True):
    r=d.execute("""SELECT b.state,b.owner,o.ack,o.url,o.browser_state,i.pilot_id,i.phase
      FROM batches b JOIN normal_origin o ON o.batch=b.id
      JOIN normal_project_pilot_intent i ON i.batch=b.id WHERE b.id=?""",(b,)).fetchone()
    need(r and r[0]=="COMPLETE" and r[1]=="local-acp" and r[2] is not None and r[3]==p["origin_url"] and r[4]=="UI_CLAIMED" and r[5]==p["id"],"REVIEW_ACK_OR_SCOPE_REQUIRED")
    t=d.execute("SELECT digest,claimed,expires FROM normal_ui_ticket WHERE batch=?",(b,)).fetchone()
    need(t and t[1] is not None,"REVIEW_CLAIM_REQUIRED")
    rows=d.execute("SELECT phase,transport,first_at,last_at,count FROM normal_ui_trace WHERE batch=? AND digest=?",(b,t[0])).fetchall()
    claims=[x for x in rows if x[0]=="CLIENT_CLAIM_V5" and x[2]==t[1]]
    returns=[x for x in rows if x[0]=="HOST_RETURNED"]
    bad=any(x[0] in ("HOST_ERROR","CLAIM_UNCERTAIN") for x in rows)
    observed=(len(claims)==1 and len(returns)==1 and not bad and returns[0][1]==claims[0][1] and t[1]<=returns[0][2]<=min(t[2]+300,time.time()) and returns[0][2]==returns[0][3] and returns[0][4]==1)
    if require_return:need(observed,"REVIEW_HOST_RETURN_REQUIRED")
    # A genuine return may be persisted after ACK, but always before approval.
    # Server timestamp only; no model-provided backdating or synthesis.
    observation={"state":("HOST_RETURNED_BEFORE_ACK" if returns[0][2]<=r[2] else "HOST_RETURNED_AFTER_ACK") if observed else "HOST_RETURN_UNCONFIRMED","claimed_at":t[1],"ack_at":r[2],"host_returned_at":returns[0][2] if observed else None,"transport":returns[0][1] if observed else None,"host_authenticated":False}
    return r[6],observation
def binding(p,x):
    need(x.get("receipt_verified") is True,"REVIEW_VERIFIED_RECEIPT_REQUIRED")
    return {"pilot_id":p["id"],"origin_url":p["origin_url"],"batch_id":x["batch_id"],"phase":x["phase"],"event_id":x["event_id"],"result_digest":x["result_digest"],"receipt_digest":x["receipt_digest"],"facts_digest":x["facts_digest"],"manifest_digest":x["manifest_digest"],"canonical_sha256":x["canonical_sha256"]}
def existing(d,p,x):
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_semantic_review'").fetchone():return None
    row=d.execute("SELECT record,digest FROM normal_semantic_review WHERE batch=?",(x["batch_id"],)).fetchone()
    if not row:return None
    try:
        rec=e.decode(row[0])
        need(set(rec)=={"binding","verdict","reason_code","recorded_at","reviewer_scope","delivery_observation"} and e.digest(rec)==row[1] and rec["binding"]==binding(p,x) and rec["verdict"] in REASONS and rec["reason_code"] in REASONS[rec["verdict"]] and rec["reviewer_scope"]=="local_plugin_caller_origin_locator_only","REVIEW_RECORD_MISMATCH")
        need(rec["verdict"]!="APPROVED" or x.get("functional_success") is True and x.get("evidence_validated") is True,"REVIEW_RECORD_MISMATCH")
        if rec["verdict"]=="APPROVED":
            _,obs=delivery(d,p,x["batch_id"])
            need(rec["delivery_observation"]==obs and obs["host_returned_at"]<=rec["recorded_at"],"REVIEW_RECORD_MISMATCH")
    except (ValueError,TypeError,KeyError) as ex:raise OutputError("REVIEW_RECORD_MISMATCH") from ex
    return {"record":rec,"review_digest":row[1]}
def record(q,batch_id,origin_url,event_id,result_digest,receipt_digest,facts_digest,verdict,reason_code):
    import project_pilot as pmod
    p=pmod.policy(q.c)
    need(v.active(p) and origin_url==p["origin_url"],"REVIEW_SCOPE_NOT_AUTHORIZED")
    need(isinstance(verdict,str) and verdict in REASONS and isinstance(reason_code,str) and reason_code in REASONS[verdict],"REVIEW_VERDICT_INVALID")
    with transaction(q.path.parent/"normal-batches.sqlite3") as d:
        phase,obs=delivery(d,p,batch_id,require_return=verdict=="APPROVED");phase=pmod.phase_number(phase);files=pmod.FILES[phase]
        m,_,_=v.load(d,batch_id,files,phase)
        pmod.authorize(d,q.c,batch_id,v.make_nodes(files,phase,m),"forge")
        x=v.validate_result(d,q,batch_id,files,phase);bind=binding(p,x)
        need(all(bind[k]==val for k,val in (("event_id",event_id),("result_digest",result_digest),("receipt_digest",receipt_digest),("facts_digest",facts_digest))),"REVIEW_BINDING_MISMATCH")
        need(verdict!="APPROVED" or x.get("functional_success") is True and x.get("evidence_validated") is True,"REVIEW_FUNCTIONAL_SUCCESS_REQUIRED")
        if verdict=="APPROVED" and phase==1:need(x.get("semantic_guard_pass") is True,"REVIEW_GUARD_REQUIRED")
        old=existing(d,p,x)
        if old:
            need(old["record"]["verdict"]==verdict and old["record"]["reason_code"]==reason_code,"REVIEW_IMMUTABLE")
            return dict(old,reused=True)
        rec={"binding":bind,"verdict":verdict,"reason_code":reason_code,"recorded_at":time.time(),"reviewer_scope":"local_plugin_caller_origin_locator_only","delivery_observation":obs}
        d.execute(DDL);d.execute("INSERT INTO normal_semantic_review VALUES(?,?,?)",(batch_id,e.canonical(rec),e.digest(rec)))
        return {"record":rec,"review_digest":e.digest(rec),"reused":False}
def require_approved(d,c,p):
    """Called on phase-two reservation AND dispatch/recovery authorization."""
    import project_pilot as pmod
    prior=d.execute("SELECT batch FROM normal_project_pilot_intent WHERE pilot_id=? AND phase=1",(p["id"],)).fetchone()
    need(prior,"SEMANTIC_APPROVAL_REQUIRED")
    b=prior[0];need(delivery(d,p,b)[0]==1,"REVIEW_PHASE_MISMATCH")
    q=SimpleNamespace(c=c,path=Path(c["state_dir"])/"jobs-v2.sqlite3")
    x=v.validate_result(d,q,b,pmod.FILES[1],1)
    need(x.get("functional_success") is True and x.get("evidence_validated") is True and x.get("semantic_guard_pass") is True,"SEMANTIC_APPROVAL_REQUIRED")
    old=existing(d,p,x)
    need(old and old["record"]["verdict"]=="APPROVED","SEMANTIC_APPROVAL_REQUIRED")
    return old
