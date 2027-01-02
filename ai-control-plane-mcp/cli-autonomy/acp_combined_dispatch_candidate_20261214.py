"""Candidate: combined ACP dispatch and bounded UI continuation.
Uses the deployed ledger and dispatcher; no browser route, no host wake guarantee.
Not enabled in the installed MCP until a reviewed source integration.
"""
from __future__ import annotations
import hashlib
import hmac
import secrets
import sqlite3
import time
import uuid
import adaptive_dag
import worktree_scheduler
import timing_probe
import project_pilot
import project_evidence_v2 as evidence_v2
import project_evidence_v3 as evidence_v3
import project_evidence_v4 as evidence_v4
import project_evidence_v5 as evidence_v5
import project_evidence_v6 as evidence_v6
import semantic_review
import project_evidence_v7 as evidence_v7
import semantic_review_v7
import structured_output_gateway as output_gate
from batch_events import canonical, transaction
from normal_batches import OWNER, NODE, S, spec, policy as installed_policy
from normal_ui import Watch, ROLLING_URI as URI, LEASE_SECONDS
from acp_delivery_contract_candidate_20261214 import preflight, delivery_status, canonical_url, readonly

ROUTE_MODES = ("active_view", "recoverable_active_view", "durable_required")
PUBLIC_TOOLS = [
    spec("batch_preflight",
         "Read-only readiness; durable normal-chat wakeup is unsupported.",
         {"origin_url":S,"workspaces":{"type":"array","items":S},
          "route_mode":{"type":"string","enum":list(ROUTE_MODES)},
          "opt_in":{"type":"boolean"}},
         ["origin_url","workspaces","route_mode","opt_in"],True),
    spec("batch_delivery_status",
         "Read persisted delivery observations, not a guarantee or receipt.",
         {"batch_id":S,"origin_url":S},["batch_id","origin_url"],True),
    dict(spec("batch_submit_watch",
         "Submit one immutable batch in the originating normal chat. recoverable_active_view explicitly retains unclaimed consent across lease gaps until ACK or revocation. Requires original private widget ticket; no guaranteed closed-chat wakeup. Never replay uncertain delivery.",
         {"nodes":{"type":"array","items":NODE},"idempotency_key":S,
          "origin_url":S,"adapter":S,
          "route_mode":{"type":"string","enum":list(ROUTE_MODES)},
          "opt_in":{"type":"boolean"}},
         ["nodes","idempotency_key","origin_url","route_mode","opt_in"]),
         _meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
]

TIMING_TOOL=dict(spec("batch_submit_timing_probe","Submit one fixed local timing diagnostic (5..3600 real seconds), test workspace only, and arm the renewable V5 component. No CLI, shell, arbitrary commands or guaranteed closed-chat wakeup.",{"duration_seconds":{"type":"integer","minimum":5,"maximum":3600},"idempotency_key":S,"origin_url":S,"route_mode":{"type":"string","enum":list(ROUTE_MODES)},"opt_in":{"type":"boolean"}},["duration_seconds","idempotency_key","origin_url","route_mode","opt_in"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_TOOL=dict(spec("batch_submit_project_pilot","Run one of two fixed read-only review phases in the locally authorized ACP workspace and exact registered origin. Forge only, no user-provided commands or prompts. Phase 2 requires reviewed successful phase 1 evidence. Existing CLI permissions unchanged; no closed-chat guarantee.",{"phase":{"type":"integer","enum":[1,2]},"origin_url":S,"route_mode":{"type":"string","enum":list(ROUTE_MODES)},"opt_in":{"type":"boolean"}},["phase","origin_url","route_mode","opt_in"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_V2_TOOL=dict(spec("batch_submit_project_pilot_v2","Submit one of two fixed Forge analysis phases with ACP-native hashed evidence, bounded line-numbered excerpts, and V5 continuation. No model-side hashing. Phase 2 requires validated and reviewed phase 1.",PILOT_TOOL["inputSchema"]["properties"],PILOT_TOOL["inputSchema"]["required"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_EVIDENCE_TOOL=spec("batch_project_pilot_evidence","Read-only native validation of V2 completed pilot result, source hashes, exact citations and graph binding. Structural validation only; semantic review required.",{"batch_id":S,"origin_url":S},["batch_id","origin_url"],True)
PILOT_V3_TOOL=dict(spec("batch_submit_project_pilot_v3","Submit one of two fixed Forge review phases with ACP-assigned immutable evidence IDs and V5 continuation. Model returns reference IDs, not literal quotes. Phase 2 requires reviewed native-validated phase 1.",PILOT_TOOL["inputSchema"]["properties"],PILOT_TOOL["inputSchema"]["required"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_V3_EVIDENCE_TOOL=spec("batch_project_pilot_evidence_v3","Read-only V3 evidence validation and deterministic reference resolution. Returns evidence_validated=false with stable error_code on failure; no dispatch, no ACK. Semantic review required.",{"batch_id":S,"origin_url":S},["batch_id","origin_url"],True)
PILOT_V4_TOOL=dict(spec("batch_submit_project_pilot_v4","Run fixed Forge evidence-card analysis with pre-terminal structured-output validation and V5 continuation. No automatic semantic retry. Phase 2 requires reviewed valid phase 1.",PILOT_TOOL["inputSchema"]["properties"],PILOT_TOOL["inputSchema"]["required"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_V4_EVIDENCE_TOOL=spec("batch_project_pilot_evidence_v4","Read-only validation of V4 output receipt, source/manifest/graph bindings and evidence cards; returns functional_success and stable error_code. Semantic review required.",{"batch_id":S,"origin_url":S},["batch_id","origin_url"],True)
PILOT_V5_TOOL=dict(spec("batch_submit_project_pilot_v5","Run fixed Forge evidence-card analysis with pre-terminal structured-output validation and V5 continuation. No automatic semantic retry. Phase 2 requires reviewed valid phase 1.",PILOT_TOOL["inputSchema"]["properties"],PILOT_TOOL["inputSchema"]["required"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_V5_EVIDENCE_TOOL=spec("batch_project_pilot_evidence_v5","Read-only validation of V5 normalized output receipt and native facts, source/manifest/graph bindings and evidence cards; returns verified failure receipts as well as functional_success and stable error_code. Semantic review required.",{"batch_id":S,"origin_url":S},["batch_id","origin_url"],True)
PILOT_V6_TOOL=dict(spec("batch_submit_project_pilot_v6","Fixed Forge analysis with qualitative fact guard and V5 continuation. Phase 2 requires immutable explicit semantic approval of phase 1, not ACK alone. No semantic retries.",PILOT_TOOL["inputSchema"]["properties"],PILOT_TOOL["inputSchema"]["required"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_V6_EVIDENCE_TOOL=spec("batch_project_pilot_evidence_v6","Read-only V6 validation, canonical JSON, receipt JSON, native facts and immutable semantic review state. Structural success is not semantic approval.",{"batch_id":S,"origin_url":S},["batch_id","origin_url"],True)
PILOT_V6_REVIEW_TOOL=spec("batch_project_pilot_review_v6","Record explicit independent semantic verdict AFTER ACK and review of exact V6 result. Locally scoped caller attestation, origin locator not authenticated identity. Immutable; same verdict and binding idempotent. Never dispatches or ACKs.",{"batch_id":S,"origin_url":S,"event_id":S,"result_digest":S,"receipt_digest":S,"facts_digest":S,"verdict":{"type":"string","enum":["APPROVED","REJECTED"]},"reason_code":{"type":"string","enum":["ALL_FINDINGS_ACCEPTED","CONTRADICTION","INSUFFICIENT_SUPPORT","FUNCTIONAL_FAILURE","OTHER_SEMANTIC_FAILURE"]}},["batch_id","origin_url","event_id","result_digest","receipt_digest","facts_digest","verdict","reason_code"],False)
PILOT_V7_TOOL=dict(spec("batch_submit_project_pilot_v7","Fixed Forge analysis with qualitative fact guard and V5 continuation. Phase 2 requires immutable explicit semantic approval of phase 1, not ACK alone. No semantic retries.",PILOT_TOOL["inputSchema"]["properties"],PILOT_TOOL["inputSchema"]["required"]),_meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI})
PILOT_V7_EVIDENCE_TOOL=spec("batch_project_pilot_evidence_v7","Read-only V7 validation, canonical JSON, receipt JSON, native facts and immutable semantic review state. Structural success is not semantic approval.",{"batch_id":S,"origin_url":S},["batch_id","origin_url"],True)
PILOT_V7_REVIEW_TOOL=spec("batch_project_pilot_review_v7","Record explicit independent semantic verdict AFTER ACK and review of exact V7 result. Locally scoped caller attestation, origin locator not authenticated identity. Immutable; same verdict and binding idempotent. Never dispatches or ACKs.",{"batch_id":S,"origin_url":S,"event_id":S,"result_digest":S,"receipt_digest":S,"facts_digest":S,"verdict":{"type":"string","enum":["APPROVED","REJECTED"]},"reason_code":{"type":"string","enum":["ALL_FINDINGS_ACCEPTED","CONTRADICTION","INSUFFICIENT_SUPPORT","FUNCTIONAL_FAILURE","OTHER_SEMANTIC_FAILURE"]}},["batch_id","origin_url","event_id","result_digest","receipt_digest","facts_digest","verdict","reason_code"],False)
def tools(config):
    p=project_pilot.policy(config)
    return PUBLIC_TOOLS+([TIMING_TOOL] if timing_probe.enabled(config) else [])+([PILOT_V7_TOOL,PILOT_V7_EVIDENCE_TOOL,PILOT_V7_REVIEW_TOOL] if evidence_v7.active(p) else [PILOT_V6_TOOL,PILOT_V6_EVIDENCE_TOOL,PILOT_V6_REVIEW_TOOL] if evidence_v6.active(p) else [PILOT_V5_TOOL,PILOT_V5_EVIDENCE_TOOL] if evidence_v5.active(p) else [PILOT_V4_TOOL,PILOT_V4_EVIDENCE_TOOL] if evidence_v4.active(p) else [PILOT_V3_TOOL,PILOT_V3_EVIDENCE_TOOL] if evidence_v3.active(p) else [PILOT_V2_TOOL,PILOT_EVIDENCE_TOOL] if evidence_v2.active(p) else [PILOT_TOOL] if p else [])
def pilot_evidence_v4(q,batch_id,origin_url):
    def failure(code):return {"evidence_validated":False,"functional_success":False,"contract_version":4,"error_code":code,"semantic_review_required":True}
    try:
        p=project_pilot.policy(q.c)
        if not evidence_v4.active(p) or origin_url!=p["origin_url"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
        with readonly(q.path.parent/"normal-batches.sqlite3") as d:
            r=d.execute("SELECT phase,pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone()
            if not r or r[1]!=p["id"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
            phase=project_pilot.phase_number(r[0]);files=project_pilot.FILES[phase]
            m,_,_=evidence_v4.load(d,batch_id,files,phase)
            project_pilot.authorize(d,q.c,batch_id,evidence_v4.make_nodes(files,phase,m),"forge")
            return evidence_v4.validate_result(d,q,batch_id,files,phase)
    except output_gate.OutputError as ex:return failure(ex.code)
    except PermissionError:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
    except (OSError,sqlite3.Error):return failure("EVIDENCE_STORAGE_ERROR")
    except (ValueError,TypeError,KeyError,RuntimeError):return failure("EVIDENCE_VALIDATION_INTERNAL_ERROR")
def pilot_evidence_v5(q,batch_id,origin_url):
    def failure(code):return {"evidence_validated":False,"functional_success":False,"contract_version":5,"error_code":code,"semantic_review_required":True}
    try:
        p=project_pilot.policy(q.c)
        if not evidence_v5.active(p) or origin_url!=p["origin_url"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
        with readonly(q.path.parent/"normal-batches.sqlite3") as d:
            r=d.execute("SELECT phase,pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone()
            if not r or r[1]!=p["id"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
            phase=project_pilot.phase_number(r[0]);files=project_pilot.FILES[phase]
            m,_,_=evidence_v5.load(d,batch_id,files,phase)
            project_pilot.authorize(d,q.c,batch_id,evidence_v5.make_nodes(files,phase,m),"forge")
            return evidence_v5.validate_result(d,q,batch_id,files,phase)
    except output_gate.OutputError as ex:return failure(ex.code)
    except PermissionError:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
    except (OSError,sqlite3.Error):return failure("EVIDENCE_STORAGE_ERROR")
    except (ValueError,TypeError,KeyError,RuntimeError):return failure("EVIDENCE_VALIDATION_INTERNAL_ERROR")
def pilot_evidence_v6(q,batch_id,origin_url):
    def failure(code):return {"evidence_validated":False,"functional_success":False,"contract_version":6,"error_code":code,"semantic_review_required":True}
    try:
        p=project_pilot.policy(q.c)
        if not evidence_v6.active(p) or origin_url!=p["origin_url"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
        with readonly(q.path.parent/"normal-batches.sqlite3") as d:
            r=d.execute("SELECT phase,pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone()
            if not r or r[1]!=p["id"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
            phase=project_pilot.phase_number(r[0]);files=project_pilot.FILES[phase]
            m,_,_=evidence_v6.load(d,batch_id,files,phase)
            project_pilot.authorize(d,q.c,batch_id,evidence_v6.make_nodes(files,phase,m),"forge")
            x=evidence_v6.validate_result(d,q,batch_id,files,phase)
            old=semantic_review.existing(d,p,x)
            return dict(x,semantic_review_state=old['record']['verdict'] if old else 'PENDING',semantic_review=old)
    except output_gate.OutputError as ex:return failure(ex.code)
    except PermissionError:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
    except (OSError,sqlite3.Error):return failure("EVIDENCE_STORAGE_ERROR")
    except (ValueError,TypeError,KeyError,RuntimeError):return failure("EVIDENCE_VALIDATION_INTERNAL_ERROR")
def pilot_evidence_v7(q,batch_id,origin_url):
    def failure(code):return {"evidence_validated":False,"functional_success":False,"contract_version":7,"error_code":code,"semantic_review_required":True}
    try:
        p=project_pilot.policy(q.c)
        if not evidence_v7.active(p) or origin_url!=p["origin_url"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
        with readonly(q.path.parent/"normal-batches.sqlite3") as d:
            r=d.execute("SELECT phase,pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone()
            if not r or r[1]!=p["id"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
            phase=project_pilot.phase_number(r[0]);files=project_pilot.FILES[phase]
            m,_,_=evidence_v7.load(d,batch_id,files,phase)
            project_pilot.authorize(d,q.c,batch_id,evidence_v7.make_nodes(files,phase,m),"forge")
            x=evidence_v7.validate_result(d,q,batch_id,files,phase)
            old=semantic_review_v7.existing(d,p,x)
            return dict(x,semantic_review_state=old['record']['verdict'] if old else 'PENDING',semantic_review=old)
    except output_gate.OutputError as ex:return failure(ex.code)
    except PermissionError:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
    except (OSError,sqlite3.Error):return failure("EVIDENCE_STORAGE_ERROR")
    except (ValueError,TypeError,KeyError,RuntimeError):return failure("EVIDENCE_VALIDATION_INTERNAL_ERROR")
def pilot_evidence_v3(q,batch_id,origin_url):
    # Only fixed, safe codes; never echo paths, exception internals or ticket.
    def failure(code):return {"evidence_validated":False,"contract_version":3,"error_code":code,"semantic_review_required":True}
    try:
        p=project_pilot.policy(q.c)
        if not evidence_v3.active(p) or origin_url!=p["origin_url"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
        with readonly(q.path.parent/"normal-batches.sqlite3") as d:
            r=d.execute("SELECT phase,pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone()
            if not r or r[1]!=p["id"]:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
            phase=project_pilot.phase_number(r[0])
            m,_,_=evidence_v3.load(d,batch_id,project_pilot.FILES[phase],phase)
            project_pilot.authorize(d,q.c,batch_id,evidence_v3.make_nodes(project_pilot.FILES[phase],phase,m),"forge")
            return evidence_v3.validate_result(d,q,batch_id,project_pilot.FILES[phase],phase)
    except evidence_v3.ValidationError as ex:return failure(ex.code)
    except PermissionError:return failure("PILOT_SCOPE_NOT_AUTHORIZED")
    except (OSError,sqlite3.Error):return failure("EVIDENCE_STORAGE_ERROR")
    except (ValueError,TypeError,KeyError,RuntimeError):return failure("EVIDENCE_VALIDATION_INTERNAL_ERROR")
def pilot_evidence(q,batch_id,origin_url):
    p=project_pilot.policy(q.c)
    if not evidence_v2.active(p) or origin_url!=p["origin_url"]:raise PermissionError("Exact V2 origin required")
    path=q.path.parent/"normal-batches.sqlite3"
    with readonly(path) as d:
        r=d.execute("SELECT phase,pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone()
        if not r or r[1]!=p["id"]:raise PermissionError("V2 batch required")
        phase=project_pilot.phase_number(r[0])
        m,_,_=evidence_v2.load(d,batch_id,project_pilot.FILES[phase],phase)
        project_pilot.authorize(d,q.c,batch_id,evidence_v2.make_nodes(project_pilot.FILES[phase],phase,m),"forge")
        return evidence_v2.validate_result(d,q,batch_id,project_pilot.FILES[phase],phase)

def submit_project_pilot(q,phase,origin_url,route_mode,opt_in):
    phase=project_pilot.phase_number(phase)
    p=project_pilot.policy(q.c)
    if not p:raise PermissionError("Pilot disabled")
    if origin_url!=p["origin_url"]:raise PermissionError("Exact pilot origin required")
    engine=project_pilot.engine(p)
    if engine is not None:
        check=preflight(q.c,origin_url,[project_pilot.WORKSPACE],route_mode,opt_in)
        if not check["ready"]:return dict(check,dispatch_state="REJECTED_BEFORE_DISPATCH",auto_resume=False)
        if engine is evidence_v6 and phase==2:
            try:
                with readonly(q.path.parent/'normal-batches.sqlite3') as d:semantic_review.require_approved(d,q.c,p)
            except output_gate.OutputError as ex:return {'dispatch_state':'REJECTED_BEFORE_DISPATCH','auto_resume':False,'error_code':ex.code}
        if engine is evidence_v7 and phase==2:
            try:
                with readonly(q.path.parent/'normal-batches.sqlite3') as d:semantic_review_v7.require_approved(d,q.c,p)
            except output_gate.OutputError as ex:return {'dispatch_state':'REJECTED_BEFORE_DISPATCH','auto_resume':False,'error_code':ex.code}
        if engine in (evidence_v4,evidence_v5,evidence_v6,evidence_v7):
            with q.db() as d:engine.worker_ready(q,d)
        m=engine.capture(q.c,project_pilot.FILES[phase],phase)
        return _submit_watch(q,engine.make_nodes(project_pilot.FILES[phase],phase,m),project_pilot.idem(p,phase),origin_url,route_mode,opt_in,project_pilot.ADAPTER,pilot_phase=phase,pilot_manifest=m)
    return _submit_watch(q,project_pilot.nodes(phase),project_pilot.idem(p,phase),origin_url,route_mode,opt_in,project_pilot.ADAPTER,pilot_phase=phase)

def submit_timing(q,duration_seconds,idempotency_key,origin_url,route_mode,opt_in):
    if not timing_probe.enabled(q.c):raise PermissionError("Test timing profile disabled")
    return _submit_watch(q,timing_probe.nodes(duration_seconds),idempotency_key,origin_url,route_mode,opt_in,timing_probe.ADAPTER,timing=True)

def submit_watch(q,nodes,idempotency_key,origin_url,route_mode,opt_in,adapter=None):
    return _submit_watch(q,nodes,idempotency_key,origin_url,route_mode,opt_in,adapter)

def _submit_watch(q,nodes,idempotency_key,origin_url,route_mode,opt_in,adapter=None,*,timing=False,pilot_phase=None,pilot_manifest=None):
    # No ledger creation, queue dispatch, or ticket mutation before validation.
    spaces=[n.get("workspace") for n in nodes] if isinstance(nodes,list) and all(isinstance(n,dict) for n in nodes) else None
    check=preflight(q.c,origin_url,spaces,route_mode,opt_in,adapter)
    if not check["ready"]:
        return dict(check,dispatch_state="REJECTED_BEFORE_DISPATCH",auto_resume=False)
    origin_url=canonical_url(origin_url)
    if not isinstance(idempotency_key,str) or not adaptive_dag.KEY.fullmatch(idempotency_key):
        raise ValueError("Invalid idempotency key")
    if timing:
        _,seconds=timing_probe.validate_nodes(q.c,nodes)
        with q.db() as d:timing_probe.worker_ready(q,d)
    elif adapter is not None and (not isinstance(adapter,str) or adapter not in q.c.get("adapters",{})):
        raise ValueError("Unknown adapter")
    if pilot_phase is not None:
        if timing or adapter!=project_pilot.ADAPTER:raise ValueError("Invalid pilot profile")
        p=project_pilot.policy(q.c)
        if not p or origin_url!=p["origin_url"] or idempotency_key!=project_pilot.idem(p,pilot_phase):
            raise PermissionError("Invalid pilot route or key")
        normalized=adaptive_dag.validate(nodes,[project_pilot.WORKSPACE])
        expected=project_pilot.engine(p).make_nodes(project_pilot.FILES[pilot_phase],pilot_phase,pilot_manifest) if project_pilot.engine(p) is not None else adaptive_dag.validate(project_pilot.nodes(pilot_phase),[project_pilot.WORKSPACE])
        if normalized!=expected:
            raise PermissionError("Invalid pilot payload")
    else:
        if idempotency_key.startswith(project_pilot.KEY_PREFIX):raise ValueError("Reserved pilot key")
        normalized=adaptive_dag.validate(nodes,project_pilot.base_spaces(q.c))
    if any(n["depends_on_jobs"] for n in normalized):
        raise ValueError("External dependencies unsupported")
    # Share the legacy batch idempotency namespace. Never adopt an old route.
    # No deployed combined v1 batches exist; prior source-only fixtures are disposable.
    if installed_policy(q.c) is None:
        raise ValueError("Normal batch policy disabled")
    idem=idempotency_key
    try:wt_binding=worktree_scheduler.normal_scope(q,normalized,idem,origin_url,adapter)
    except PermissionError:return dict(ready=False,reason="WORKTREE_SCOPE_OR_CUSTODY_REJECTED",dispatch_state="REJECTED_BEFORE_DISPATCH",auto_resume=False)
    if wt_binding and (timing or pilot_phase is not None):raise PermissionError("Worktree route cannot mix profiles")
    recoverable_route=route_mode=="recoverable_active_view"
    if recoverable_route and wt_binding:raise PermissionError("Recoverable profile is not qualified for worktree custody")
    if recoverable_route and not isinstance(q.c.get("recoverable_dispatch"),dict):
        raise PermissionError("Recoverable dispatch policy is not configured")
    request=canonical({"nodes":normalized,"adapter":adapter})
    digest=hashlib.sha256(request.encode()).hexdigest()
    watch=Watch(q)
    ledger=watch.l
    ticket=None
    with transaction(ledger.path) as d:
        d.execute("""CREATE TABLE IF NOT EXISTS normal_combined_intent(
            batch TEXT PRIMARY KEY REFERENCES batches(id), version INTEGER NOT NULL)""")
        prior=d.execute("SELECT id,state FROM batches WHERE owner=? AND idem=?",(OWNER,idem)).fetchone()
        if prior:
            b=prior["id"]
            mark=d.execute("SELECT version FROM normal_combined_intent WHERE batch=?",(b,)).fetchone()
            old=d.execute("SELECT digest FROM dispatch_intent WHERE batch=?",(b,)).fetchone()
            route=d.execute("SELECT url,browser_state,ack FROM normal_origin WHERE batch=?",(b,)).fetchone()
            if not mark or mark[0] not in (1,2) or not old or not hmac.compare_digest(old[0],digest) or not route or route["url"]!=origin_url:
                raise ValueError("Combined idempotency conflict")
            if pilot_phase is not None:project_pilot.authorize(d,q.c,b,normalized,adapter)
            grant=d.execute("SELECT revoked_at FROM normal_ui_recoverable WHERE batch=?",(b,)).fetchone() if d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_ui_recoverable'").fetchone() else None
            stored=grant is not None
            if stored!=recoverable_route:raise ValueError("Combined route mode conflict")
            if stored and grant[0] is not None:raise ValueError("Recoverable consent was revoked")
            # No raw ticket replay; no new claim; do not re-dispatch on retry.
            return dict(batch_id=b,state=prior["state"],auto_resume=False,reused=True,
                        dispatch_state="EXISTING_INTENT_RECONCILE",continuation_state="EXISTING_TICKET_NO_REARM",
                        durable_guaranteed=False)
        if pilot_phase is not None:
            if project_pilot.engine(p) is not None:
                if project_pilot.engine(p).capture(q.c,project_pilot.FILES[pilot_phase],pilot_phase)!=pilot_manifest:raise ValueError("Evidence changed before admission")
            else:project_pilot.verify_files(q.c,pilot_phase)
            project_pilot.reserve(d,q.c,pilot_phase,q)
        if timing:
            d.execute("CREATE TABLE IF NOT EXISTS normal_timing_intent(batch TEXT PRIMARY KEY REFERENCES batches(id),seconds INTEGER NOT NULL)")
            if d.execute("SELECT 1 FROM normal_timing_intent i JOIN normal_origin o ON o.batch=i.batch WHERE o.ack IS NULL LIMIT 1").fetchone():
                raise ValueError("Review existing timing probe before starting another")
        b=str(uuid.uuid4())
        now=time.time()
        ticket=secrets.token_hex(32)
        td=hashlib.sha256(ticket.encode()).hexdigest()
        # These writes form one transaction. Existing worker recovery only sees
        # the OPEN dispatch intent once origin, exclusive UI route and ticket exist.
        d.execute("INSERT INTO batches VALUES(?,?,?,'OPEN',?,NULL,NULL)",(b,OWNER,idem,now))
        d.execute("INSERT INTO normal_origin(batch,url,browser_state) VALUES(?,?,'UI_ONLY')",(b,origin_url))
        d.execute("INSERT INTO routes VALUES(?,?,?)",(b,"normal-"+b,OWNER))
        d.execute("INSERT INTO normal_combined_intent VALUES(?,2)",(b,))
        if wt_binding:worktree_scheduler.mark_intent(d,b,wt_binding)
        if timing:d.execute("INSERT INTO normal_timing_intent VALUES(?,?)",(b,seconds))
        if pilot_phase is not None:d.execute("INSERT INTO normal_project_pilot_intent VALUES(?,?,?)",(b,p["id"],pilot_phase))
        d.execute("INSERT INTO dispatch_intent VALUES(?,?,?,NULL)",(b,digest,request))
        if pilot_phase is not None and project_pilot.engine(p) is not None:project_pilot.engine(p).store(d,b,pilot_manifest,request)
        d.execute("INSERT INTO normal_ui_ticket VALUES(?,?,?,?,NULL)",(b,td,now,now+LEASE_SECONDS))
        if recoverable_route:
            d.execute("CREATE TABLE IF NOT EXISTS normal_ui_recoverable(batch TEXT NOT NULL REFERENCES batches(id),digest TEXT NOT NULL,revoked_at REAL,PRIMARY KEY(batch,digest))")
            d.execute("INSERT INTO normal_ui_recoverable VALUES(?,?,NULL)",(b,td))
        d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(b,td,"SERVER_ARMED","server",now,now))
    out=dict(batch_id=b,state="OPEN",auto_resume=True,reused=False,
             dispatch_state="INTENT_PERSISTED",continuation_state="ARMED_HOST_UNVERIFIED",
             durable_guaranteed=False,lease_mode="rolling_active_view",lease_seconds=LEASE_SECONDS,ticket=ticket)
    if recoverable_route:
        out["lease_mode"]="recoverable_active_view"
        out["recoverable_consent_until"]="ACK_OR_REVOCATION"
    out["latency_profile"]="active_view_v2"
    if wt_binding or (pilot_phase is not None and evidence_v7.active(p)):out["trace_reconcile"]="bounded_v7"
    try:
        dispatched=watch.n.d.submit(OWNER,b,normalized,adapter)
        out.update(graph_id=dispatched.get("graph_id"),dispatch_state="DISPATCHED")
        out["state"]=watch.n.status(b)["state"]
    except (PermissionError,ValueError,TypeError,KeyError,RuntimeError,OSError,sqlite3.Error):
        # The durable intent remains recoverable through the existing worker.
        # Do not create another batch or assert that the graph was enqueued.
        out["dispatch_state"]="INTENT_PERSISTED_DISPATCH_UNCONFIRMED"
    return out

def is_combined_batch(q,batch_id):
    """Prevent a legacy watch from accidentally invalidating the combined ticket."""
    path=q.path.parent/"normal-batches.sqlite3"
    if not path.is_file():
        return False
    with readonly(path) as d:
        if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_combined_intent'").fetchone():
            return False
        return d.execute("SELECT 1 FROM normal_combined_intent WHERE batch=?",(batch_id,)).fetchone() is not None

def call(q,name,args):
    if name=="batch_preflight":
        return preflight(q.c,**args)
    if name=="batch_delivery_status":
        return delivery_status(q.c,q.path.parent/"normal-batches.sqlite3",**args)
    if name=="batch_submit_watch":
        return submit_watch(q,**args)
    if name=="batch_submit_timing_probe":
        return submit_timing(q,**args)
    if name=="batch_submit_project_pilot" and project_pilot.engine(project_pilot.policy(q.c)) is None:
        return submit_project_pilot(q,**args)
    if name=="batch_submit_project_pilot_v2" and evidence_v2.active(project_pilot.policy(q.c)):
        return submit_project_pilot(q,**args)
    if name=="batch_project_pilot_evidence" and evidence_v2.active(project_pilot.policy(q.c)):
        return pilot_evidence(q,**args)
    if name=="batch_submit_project_pilot_v3" and evidence_v3.active(project_pilot.policy(q.c)):
        return submit_project_pilot(q,**args)
    if name=="batch_project_pilot_evidence_v3" and evidence_v3.active(project_pilot.policy(q.c)):
        return pilot_evidence_v3(q,**args)
    if name=="batch_submit_project_pilot_v4" and evidence_v4.active(project_pilot.policy(q.c)):
        return submit_project_pilot(q,**args)
    if name=="batch_project_pilot_evidence_v4" and evidence_v4.active(project_pilot.policy(q.c)):
        return pilot_evidence_v4(q,**args)
    if name=="batch_submit_project_pilot_v5" and evidence_v5.active(project_pilot.policy(q.c)):
        return submit_project_pilot(q,**args)
    if name=="batch_project_pilot_evidence_v5" and evidence_v5.active(project_pilot.policy(q.c)):
        return pilot_evidence_v5(q,**args)
    if name=="batch_submit_project_pilot_v6" and evidence_v6.active(project_pilot.policy(q.c)):
        return submit_project_pilot(q,**args)
    if name=="batch_project_pilot_evidence_v6" and evidence_v6.active(project_pilot.policy(q.c)):
        return pilot_evidence_v6(q,**args)
    if name=="batch_project_pilot_review_v6" and evidence_v6.active(project_pilot.policy(q.c)):
        try:return semantic_review.record(q,**args)
        except output_gate.OutputError as ex:return {"recorded":False,"error_code":ex.code}
        except (PermissionError,ValueError,TypeError,KeyError,OSError,sqlite3.Error):return {"recorded":False,"error_code":"REVIEW_VALIDATION_FAILED"}
    if name=="batch_submit_project_pilot_v7" and evidence_v7.active(project_pilot.policy(q.c)):
        return submit_project_pilot(q,**args)
    if name=="batch_project_pilot_evidence_v7" and evidence_v7.active(project_pilot.policy(q.c)):
        return pilot_evidence_v7(q,**args)
    if name=="batch_project_pilot_review_v7" and evidence_v7.active(project_pilot.policy(q.c)):
        try:return semantic_review_v7.record(q,**args)
        except output_gate.OutputError as ex:return {"recorded":False,"error_code":ex.code}
        except (PermissionError,ValueError,TypeError,KeyError,OSError,sqlite3.Error):return {"recorded":False,"error_code":"REVIEW_VALIDATION_FAILED"}
    raise ValueError("Unknown combined tool")
