"""ACP normal-chat delivery preflight and status candidate, 2026-12-14.
Read-only, no queue/ledger mutations. A route locator is not chat identity.
This module is not a deployed MCP tool and does not wake a chat.
"""
from __future__ import annotations
import contextlib
import json
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit
import project_pilot
import latency_observations

URL_PATH = re.compile(r"/(?:g/g-[A-Za-z0-9_-]{1,200}/)?c/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
MODES = ("active_view", "recoverable_active_view", "durable_required")
RECOVERABLE_DISPATCH = "recoverable_dispatch"
OWNER = "local-acp"
PHASES = frozenset(("SERVER_ARMED","INITIALIZED","POLL_ERROR","CLAIM_ATTEMPT","CLAIM_DENIED","CLAIM_UNCERTAIN","SERVER_CLAIMED","CLIENT_CLAIM_V4","CLIENT_CLAIM_V5","LEASE_RENEWED","LEASE_EXPIRED","LEASE_RECOVERED","RECOVERY_REVOKED","SEND_ATTEMPT","HOST_RETURNED","HOST_ERROR","TEARDOWN","HOST_CONFIRMATION_TIMEOUT","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR"))
TRANSPORTS = frozenset(("server","mcp-apps","compat"))
def canonical_url(value):
    if not isinstance(value,str) or len(value)>512:
        raise ValueError("INVALID_ORIGIN")
    u=urlsplit(value)
    if u.scheme!="https" or u.netloc!="chatgpt.com" or u.query or u.fragment or not URL_PATH.fullmatch(u.path):
        raise ValueError("INVALID_ORIGIN")
    exact="https://chatgpt.com"+u.path
    if exact!=value:raise ValueError("INVALID_ORIGIN")
    return exact

def policy(config):
    raw=config.get("normal_batches")
    if raw is None or raw is False:
        return set(),set()
    if not isinstance(raw,dict):
        raise ValueError("INVALID_POLICY")
    spaces=raw.get("workspaces")
    urls=raw.get("browser_chats",[])
    known=config.get("workspaces")
    if not isinstance(known,dict) or not isinstance(spaces,list) or not spaces or any(not isinstance(s,str) or s not in known for s in spaces) or len(set(spaces))!=len(spaces):
        raise ValueError("INVALID_POLICY")
    if not isinstance(urls,list) or len(urls)>100:
        raise ValueError("INVALID_POLICY")
    return set(project_pilot.spaces(config)),{canonical_url(u) for u in urls}

def preflight(config,origin_url,workspaces,route_mode="active_view",opt_in=False,adapter=None):
    """A pure admission check; readiness does not establish a live UI."""
    def result(code,ready=False):
        return dict(ready=ready,reason=code,mode=route_mode if route_mode in MODES else "invalid",
                    durable_guaranteed=False,live_ui_confirmed=False,origin_authenticated=False)
    if route_mode not in MODES or type(opt_in) is not bool:
        return result("INVALID_ARGUMENT")
    if route_mode=="durable_required":
        return result("DURABLE_NORMAL_CHAT_UNSUPPORTED")
    if not opt_in:
        return result("EXPLICIT_OPT_IN_REQUIRED")

    try:
        origin=canonical_url(origin_url)
        spaces,urls=policy(config)
    except (ValueError,TypeError):
        return result("INVALID_ORIGIN_OR_POLICY")
    if not isinstance(workspaces,list) or not workspaces or any(not isinstance(s,str) for s in workspaces):
        return result("INVALID_WORKSPACES")
    recoverable_policy=config.get(RECOVERABLE_DISPATCH)
    scoped_recoverable=route_mode=="recoverable_active_view" and isinstance(recoverable_policy,dict)
    if scoped_recoverable:
        required={"origin_url","workspaces","adapters","enabled"}
        try:
            valid=(set(recoverable_policy)==required and recoverable_policy["enabled"] is True
                and canonical_url(recoverable_policy["origin_url"])==origin
                and isinstance(recoverable_policy["workspaces"],list)
                and bool(workspaces) and set(workspaces)<=set(recoverable_policy["workspaces"])
                and isinstance(recoverable_policy["adapters"],list)
                and adapter in recoverable_policy["adapters"])
        except (ValueError,TypeError,KeyError):
            valid=False
        if not valid:return result("RECOVERABLE_POLICY_SCOPE_MISMATCH")
        if any(w not in config.get("workspaces",{}) for w in workspaces):return result("WORKSPACE_NOT_ALLOWED")
    elif not set(workspaces)<=spaces:
        return result("WORKSPACE_NOT_ALLOWED")
    adapters=config.get("adapters",{})
    if adapter is not None and (not isinstance(adapter,str) or (adapter not in adapters and not scoped_recoverable)):
        return result("ADAPTER_NOT_ALLOWED")
    if origin not in urls and not scoped_recoverable:
        return result("ORIGIN_NOT_REGISTERED")
    if not scoped_recoverable and not project_pilot.allows(config,origin,workspaces):
        return result("PILOT_ORIGIN_OR_SCOPE_NOT_ALLOWED")
    wt=config.get("worktree_scheduler")
    if isinstance(wt,dict) and wt.get("workspace") in workspaces and (set(workspaces)!={wt.get("workspace")} or wt.get("origin_url")!=origin):
        return result("WORKTREE_ORIGIN_OR_SCOPE_NOT_ALLOWED")
    if config.get("normal_batches_ui") is not True:
        return result("UI_DISABLED")
    return result("READY_TO_ARM_CONDITIONAL",True)

@contextlib.contextmanager
def readonly(path):
    p=Path(path).resolve(strict=True)
    with contextlib.closing(sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=3)) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        try:
            yield db
        finally:
            db.rollback()

def delivery_status(config,ledger,batch_id,origin_url,now=None):
    """Only the exact registered origin and currently authorized workspaces.
    No raw origin, prompt, result, ticket, digest, or other batch information.
    The caller still shares the local MCP account's trust boundary.
    """
    if not isinstance(batch_id,str) or not 1<=len(batch_id)<=128 or any(ord(c)<33 or ord(c)>126 for c in batch_id):
        raise ValueError("INVALID_BATCH")
    origin=canonical_url(origin_url)
    spaces,urls=policy(config)
    recoverable_policy=config.get(RECOVERABLE_DISPATCH)
    scoped_recoverable=(isinstance(recoverable_policy,dict) and recoverable_policy.get("enabled") is True
        and recoverable_policy.get("origin_url")==origin)
    if origin not in urls and not scoped_recoverable:
        raise PermissionError("ROUTE_NOT_AUTHORIZED")
    now=time.time() if now is None else now
    with readonly(ledger) as db:
        b=db.execute("SELECT b.state,o.url,o.ack,o.browser_state,o.ready_at FROM batches b JOIN normal_origin o ON b.id=o.batch WHERE b.id=? AND b.owner=?",(batch_id,OWNER)).fetchone()
        if not b or b["url"]!=origin:
            raise PermissionError("ROUTE_NOT_AUTHORIZED")
        members={r[0] for r in db.execute("SELECT DISTINCT workspace FROM members WHERE batch=?",(batch_id,))}
        intent=db.execute("SELECT request FROM dispatch_intent WHERE batch=?",(batch_id,)).fetchone()
        if intent:
            try:
                request=json.loads(intent[0])
                nodes=request["nodes"]
                if not isinstance(nodes,list) or not nodes:
                    raise ValueError
                if scoped_recoverable:
                    if not set(n["workspace"] for n in nodes)<=set(recoverable_policy.get("workspaces",[])) or request.get("adapter") not in recoverable_policy.get("adapters",[]):
                        raise ValueError
                for node in nodes:
                    name=node["workspace"]
                    if not isinstance(name,str):
                        raise ValueError
                    members.add(name)
            except (ValueError,TypeError,KeyError):
                raise PermissionError("SCOPE_NOT_VERIFIED") from None
        if not members or (not members<=spaces and not scoped_recoverable) or (not project_pilot.allows(config,origin,members) and not scoped_recoverable):
            raise PermissionError("SCOPE_NOT_VERIFIED")
        project_pilot.allowed_read(db,config,batch_id,members,intent[0] if intent else None)
        tabs={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        ticket=db.execute("SELECT digest,armed,expires,claimed FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone() if "normal_ui_ticket" in tabs else None
        grant=db.execute("SELECT revoked_at FROM normal_ui_recoverable WHERE batch=? AND digest=?",(batch_id,ticket["digest"])).fetchone() if ticket and "normal_ui_recoverable" in tabs else None
        if grant is not None and grant["revoked_at"] is None:
            cfg=config.get(RECOVERABLE_DISPATCH)
            try:
                req=json.loads(intent[0]) if intent else {}
                route_ok=(isinstance(cfg,dict) and cfg.get("enabled") is True and cfg.get("origin_url")==origin
                    and set(n["workspace"] for n in req["nodes"])<=set(cfg.get("workspaces",[]))
                    and req.get("adapter") in cfg.get("adapters",[]))
            except (ValueError,TypeError,KeyError):route_ok=False
            if not route_ok:grant={"revoked_at":now}
        trace=[]
        if ticket and "normal_ui_trace" in tabs:
            for r in db.execute("SELECT phase,transport,first_at,last_at,count FROM normal_ui_trace WHERE batch=? AND digest=? ORDER BY last_at",(batch_id,ticket["digest"])):
                if r["phase"] in PHASES and r["transport"] in TRANSPORTS:
                    trace.append(dict(phase=r["phase"],transport=r["transport"],first_at=r["first_at"],last_at=r["last_at"],count=r["count"]))
        phases={r["phase"] for r in trace}
        if b["ack"] is not None:
            state="REVIEW_ACKNOWLEDGED"
        elif b["browser_state"] not in ("WAITING","UI_ONLY","UI_CLAIMED"):
            state="OTHER_ROUTE_OR_HOLD"
        elif ticket is None:
            state="NOT_ARMED"
        elif grant is not None and grant["revoked_at"] is not None:
            state="RECOVERY_REVOKED"
        elif phases.intersection({"HOST_ERROR","CLAIM_UNCERTAIN","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR"}):
            state="DELIVERY_UNCERTAIN"
        elif "HOST_RETURNED" in phases:
            state="HOST_RETURNED_NOT_REVIEWED"
        elif "HOST_CONFIRMATION_TIMEOUT" in phases:
            state="DELIVERY_UNCERTAIN"
        elif "SEND_ATTEMPT" in phases:
            state="SEND_ATTEMPT_NOT_REVIEWED"
        elif ticket["claimed"] is not None:
            state="CLAIMED_NOT_REVIEWED"

        elif grant is not None and now>=ticket["expires"]:
            state="RECOVERABLE_WAITING_FOR_WIDGET"
        elif "TEARDOWN" in phases:
            state="UI_TORN_DOWN"
        elif "LEASE_EXPIRED" in phases or now>=ticket["expires"]:
            state="TICKET_EXPIRED"
        elif "INITIALIZED" in phases:
            state="UI_INITIALIZATION_OBSERVED"
        else:
            state="ARMED_HOST_UNVERIFIED"
        host_timing=[]
        if ticket and "normal_host_timing" in tabs:
            for v in db.execute("SELECT phase,transport,arrival,recorded,body FROM normal_host_timing WHERE batch=? AND digest=? ORDER BY recorded LIMIT 8",(batch_id,ticket["digest"])):
                try:
                    x=json.loads(v["body"])
                    keys=("claim_rtt_ms","claim_reply_to_send_ms","host_wait_ms","settlement_to_trace_ms")
                    if set(x)!={"profile",*keys} or x["profile"]!="s11_latency_r2" or any(type(x[k]) is not int or not 0<=x[k]<=86400000 for k in keys):continue
                    if v["phase"] not in PHASES or v["transport"] not in ("compat","mcp-apps"):continue
                    host_timing.append(dict(phase=v["phase"],transport=v["transport"],server_arrival=v["arrival"],server_recorded=v["recorded"],client_observation=x,host_authenticated=False))
                except (ValueError,TypeError,KeyError):continue
        return dict(batch_id=batch_id,batch_state=b["state"],delivery_state=state,host_timing=host_timing,
                    ready_at=b["ready_at"],ack_at=b["ack"],browser_state=b["browser_state"],
                    armed_at=ticket["armed"] if ticket else None,expires_at=ticket["expires"] if ticket else None,
                    claimed_at=ticket["claimed"] if ticket else None,trace=trace,
                    polling=latency_observations.read(db,batch_id,ticket["digest"]) if ticket else None,
                    durable_guaranteed=False,automatic_reactivation_verified=False,
                    live_ui_confirmed=False,origin_authenticated=False,**({"recoverable_consent":grant["revoked_at"] is None and b["ack"] is None and ticket["claimed"] is None,"revoked_at":grant["revoked_at"],"continuation_requires_live_widget":True} if grant is not None else {}))
