"""Candidate ACP in-chat UI continuation through documented MCP Apps host.

This is not a persistent platform callback. A live host may unload the UI or
reject a follow-up. No private APIs, browser automation, or background wakeup.
"""
import hashlib,hmac,json,secrets,time,sqlite3
import latency_observations
from pathlib import Path
from batch_events import transaction
from normal_batches import Normal,OWNER,spec,S

URI="ui://acp/normal-batch-watch-v4.html"
MIME="text/html;profile=mcp-app"
ROLLING_URI="ui://acp/normal-batch-watch-v5.html"
LEASE_SECONDS=1800
RENEW_INTERVAL_SECONDS=60
RECOVERABLE_MODE="recoverable_active_view"

def recoverable(d,batch,digest):
    """A new, explicit per-batch grant; historical tickets never inherit it."""
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_ui_recoverable'").fetchone():return None
    return d.execute("SELECT revoked_at FROM normal_ui_recoverable WHERE batch=? AND digest=?",(batch,digest)).fetchone()
OBSERVATION={"type":"object","properties":{**{k:{"type":"integer","minimum":0,"maximum":86400000} for k in ("seq","gap_ms","late_ms","previous_rtt_ms","previous_server_ms","failures")},"cause":{"type":"string","enum":sorted(latency_observations.CAUSES)},"visibility":{"type":"string","enum":sorted(latency_observations.VISIBILITY)}},"required":sorted(latency_observations.FIELDS),"additionalProperties":False}
HOST_TIMING_FIELDS=("claim_rtt_ms","claim_reply_to_send_ms","host_wait_ms","settlement_to_trace_ms")
HOST_TIMING={"type":"object","properties":{"profile":{"type":"string","enum":["s11_latency_r2"]},**{k:{"type":"integer","minimum":0,"maximum":86400000} for k in HOST_TIMING_FIELDS}},"required":["profile",*HOST_TIMING_FIELDS],"additionalProperties":False}
def persist_host_timing(d,batch,digest,phase,transport,timing,arrival,recorded):
    # Optional diagnostics: malformed values, database failures and duplicate
    # receipts must never create delivery authority or alter the original trace.
    if not isinstance(timing,dict) or set(timing)!={"profile",*HOST_TIMING_FIELDS} or timing.get("profile")!="s11_latency_r2" or any(type(timing[k]) is not int or not 0<=timing[k]<=86400000 for k in HOST_TIMING_FIELDS):
        return False
    try:
        d.execute("SAVEPOINT host_timing")
        d.execute("""CREATE TABLE IF NOT EXISTS normal_host_timing(batch TEXT NOT NULL REFERENCES batches(id),digest TEXT NOT NULL,phase TEXT NOT NULL,transport TEXT NOT NULL,arrival REAL NOT NULL,recorded REAL NOT NULL,body TEXT NOT NULL,PRIMARY KEY(batch,digest,phase,transport))""")
        d.execute("INSERT OR IGNORE INTO normal_host_timing VALUES(?,?,?,?,?,?,?)",(batch,digest,phase,transport,arrival,recorded,json.dumps(timing,sort_keys=True,separators=(",",":"))))
        d.execute("RELEASE host_timing")
        return True
    except sqlite3.Error:
        try:d.execute("ROLLBACK TO host_timing");d.execute("RELEASE host_timing")
        except sqlite3.Error:pass
        return False
POLL_TOOL=dict(spec("batch_ui_poll","Internal active component only: validate the private ticket, renew or recover its explicitly opted-in lease, observe batch status, or revoke recoverable consent. Never call on behalf of the widget.",{"batch_id":S,"ticket":S,"transport":{"type":"string","enum":["mcp-apps","compat"]},"observation":OBSERVATION,"revoke":{"type":"boolean"}},["batch_id","ticket","transport"]),
      _meta={"ui":{"visibility":["app"]},"openai/widgetAccessible":True,"openai/visibility":"private"})
TOOLS=[
 dict(spec("batch_watch","Render a bounded same-chat batch monitor AFTER batch_submit. Call only in the originating normal chat. Set auto_resume=true only if the user explicitly requested automatic continuation in this chat. Never guarantees closed-chat wakeup.",{"batch_id":S,"auto_resume":{"type":"boolean"}},["batch_id"]),
      _meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI}),
 dict(spec("batch_ui_claim","Internal UI: claim a single completion follow-up for the explicitly armed batch. Never call on behalf of the widget or synthesize receipt.",{"batch_id":S,"ticket":S,"client_version":{"type":"string","enum":["4","5"]},"transport":{"type":"string","enum":["mcp-apps","compat"]},"poll_receipt":{"type":"object","properties":{"sample_id":{"type":"integer","minimum":1},"rtt_ms":{"type":"integer","minimum":0,"maximum":86400000}},"required":["sample_id","rtt_ms"],"additionalProperties":False}},["batch_id","ticket"]),
      _meta={"ui":{"visibility":["app"]},"openai/widgetAccessible":True,"openai/visibility":"private"}),
 dict(spec("batch_ui_trace","Internal UI diagnostics only; records bounded host observations, never confirms delivery.",{"batch_id":S,"ticket":S,"phase":{"type":"string","enum":["INITIALIZED","POLL_ERROR","CLAIM_ATTEMPT","CLAIM_DENIED","CLAIM_UNCERTAIN","SEND_ATTEMPT","HOST_RETURNED","HOST_ERROR","TEARDOWN","HOST_CONFIRMATION_TIMEOUT","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR"]},"transport":{"type":"string","enum":["mcp-apps","compat"]},"timing":HOST_TIMING},["batch_id","ticket","phase","transport"]),
      _meta={"ui":{"visibility":["app"]},"openai/widgetAccessible":True,"openai/visibility":"private"})
]
def enabled(c):
    return c.get("normal_batches_ui") is True and c.get("normal_batches") not in (None,False)
def resource():
    return {"uri":URI,"name":"ACP batch watch","mimeType":MIME,"description":"Bounded normal-chat completion monitor","_meta":{"ui":{"csp":{"connectDomains":[],"resourceDomains":[]}}}}
def rolling_resource():
    return dict(resource(),uri=ROLLING_URI,name="ACP rolling batch watch",description="Renewable active-view completion monitor")
def read(uri=URI):
    if uri not in (URI,ROLLING_URI):raise ValueError("Unknown UI resource")
    filename="normal_batch_watch_v5.html" if uri==ROLLING_URI else "normal_batch_watch.html"
    return {"contents":[{"uri":uri,"mimeType":MIME,"text":Path(__file__).with_name(filename).read_text(encoding="utf-8"),"_meta":resource()["_meta"]}]}
import worktree_scheduler

class Watch:
    def __init__(self,q):
        if not enabled(q.c):raise ValueError("UI candidate disabled")
        self.n=Normal(q)
        self.l=self.n.l
        with transaction(self.l.path) as d:
            d.execute("""CREATE TABLE IF NOT EXISTS normal_ui_ticket(
                batch TEXT PRIMARY KEY REFERENCES batches(id),digest TEXT NOT NULL,
                armed REAL NOT NULL,expires REAL NOT NULL,claimed REAL)""")
            d.execute("""CREATE TABLE IF NOT EXISTS normal_ui_trace(
                batch TEXT NOT NULL REFERENCES batches(id),digest TEXT NOT NULL,
                phase TEXT NOT NULL,transport TEXT NOT NULL,first_at REAL NOT NULL,last_at REAL NOT NULL,
                count INTEGER NOT NULL,PRIMARY KEY(batch,digest,phase,transport))""")
            d.execute("""CREATE TABLE IF NOT EXISTS normal_ui_recoverable(batch TEXT PRIMARY KEY REFERENCES batches(id),digest TEXT NOT NULL,revoked_at REAL)""")
            latency_observations.migrate(d)
    def trace(self,batch_id,ticket,phase,transport,timing=None):
        arrival=time.time()
        self.n.allowed(batch_id)
        if not isinstance(ticket,str) or len(ticket)!=64 or phase not in ("INITIALIZED","POLL_ERROR","CLAIM_ATTEMPT","CLAIM_DENIED","CLAIM_UNCERTAIN","SEND_ATTEMPT","HOST_RETURNED","HOST_ERROR","TEARDOWN","HOST_CONFIRMATION_TIMEOUT","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR") or transport not in ("mcp-apps","compat"):
            raise ValueError("Invalid UI trace")
        digest=hashlib.sha256(ticket.encode()).hexdigest()
        with transaction(self.l.path) as d:
            r=d.execute("SELECT digest,expires FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            now=time.time()
            late_phases=("HOST_RETURNED","HOST_CONFIRMATION_TIMEOUT","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR")
            grant=recoverable(d,batch_id,digest)
            # Only observations of the original claim can arrive after expiry.
            late=grant is not None and phase in late_phases
            if not r or not hmac.compare_digest(r["digest"],digest) or (now>r["expires"]+300 and not late):
                raise ValueError("Invalid or expired UI trace ticket")
            if late and not d.execute("SELECT 1 FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='CLIENT_CLAIM_V5'",(batch_id,digest)).fetchone():
                raise ValueError("Late observation requires original V5 claim")
            wt=worktree_scheduler.ui_scope(d,self.n.q,batch_id)
            p=self.n.q.c.get("normal_project_pilot")
            pilot=d.execute("SELECT pilot_id FROM normal_project_pilot_intent WHERE batch=?",(batch_id,)).fetchone() if isinstance(p,dict) and p.get("id")=="ACP-REAL-PILOT-20261215-v7" and d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_project_pilot_intent'").fetchone() else None
            # V5 confirmation observations are append-only and idempotent.
            # A timeout is not proof of failure; a later genuine return is allowed.
            new_phases=("HOST_CONFIRMATION_TIMEOUT","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR")
            claim=d.execute("SELECT claimed FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            seen=d.execute("SELECT transport,first_at FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='CLIENT_CLAIM_V5'",(batch_id,digest)).fetchall()
            if phase in new_phases or (phase=="HOST_RETURNED" and seen):
                if not claim or claim[0] is None or len(seen)!=1 or seen[0][0]!=transport or seen[0][1]!=claim[0] or now<claim[0]:
                    raise ValueError("Confirmation observation requires matching private V5 claim")
                prior=d.execute("SELECT transport,first_at FROM normal_ui_trace WHERE batch=? AND digest=? AND phase=?",(batch_id,digest,phase)).fetchall()
                if prior:
                    if len(prior)!=1 or prior[0][0]!=transport:raise ValueError("Confirmation observation conflict")
                    return {"recorded":True,"reused":True,"observed_at":prior[0][1]}
                terminal=("HOST_RETURNED","HOST_ERROR","CLAIM_UNCERTAIN","HOST_CALL_EXCEPTION","HOST_PROMISE_REJECTED","HOST_RESPONSE_ERROR")
                existing={x[0] for x in d.execute("SELECT phase FROM normal_ui_trace WHERE batch=? AND digest=?",(batch_id,digest))}
                if existing.intersection(terminal):
                    raise ValueError("Conflicting terminal confirmation observation")
                d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,digest,phase,transport,now,now))
                if timing is not None:
                    persist_host_timing(d,batch_id,digest,phase,transport,timing,arrival,now)
                return {"recorded":True,"reused":False,"observed_at":now}
            if phase=="HOST_RETURNED" and (wt or (pilot and pilot[0]==p["id"])):
                if True:
                    claim=d.execute("SELECT claimed FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
                    seen=d.execute("SELECT transport,first_at FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='CLIENT_CLAIM_V5'",(batch_id,digest)).fetchall()
                    if not claim or claim[0] is None or len(seen)!=1 or seen[0][0]!=transport or seen[0][1]!=claim[0] or now<claim[0]:
                        raise ValueError("Return observation requires matching private claim")
                    if d.execute("SELECT 1 FROM normal_ui_trace WHERE batch=? AND digest=? AND phase IN ('HOST_ERROR','CLAIM_UNCERTAIN')",(batch_id,digest)).fetchone():raise ValueError("Conflicting host observations")
                    prior=d.execute("SELECT transport,first_at FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='HOST_RETURNED'",(batch_id,digest)).fetchall()
                    if prior:
                        if len(prior)!=1 or prior[0][0]!=transport:raise ValueError("Return observation conflict")
                        return {"recorded":True,"reused":True,"observed_at":prior[0][1]}
                    d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,digest,phase,transport,now,now))
                    return {"recorded":True,"reused":False,"observed_at":now}
            d.execute("""INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)
                ON CONFLICT(batch,digest,phase,transport) DO UPDATE SET last_at=excluded.last_at,count=MIN(count+1,1000)""",(batch_id,digest,phase,transport,now,now))
        return {"recorded":True}
    def render(self,batch_id,auto_resume=False):
        if type(auto_resume) is not bool:raise ValueError("Invalid opt-in")
        self.n.allowed(batch_id)
        s=self.n.status(batch_id)
        out={"batch_id":batch_id,"state":s["state"],"auto_resume":False,"ticket":None}
        if not auto_resume:return out
        ticket=secrets.token_hex(32);digest=hashlib.sha256(ticket.encode()).hexdigest()
        with transaction(self.l.path) as d:
            self.l._batch(d,OWNER,batch_id)
            r=d.execute("SELECT url,ack,browser_state FROM normal_origin WHERE batch=?",(batch_id,)).fetchone()
            if not r or r["url"] not in self.n.urls or r["ack"] is not None:raise ValueError("Registered origin and pending review required")
            prior=d.execute("SELECT claimed FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            if prior and prior["claimed"] is not None:raise ValueError("Already claimed; manual review only")
            # Exclusive route selection: never race the existing browser claim.
            if r["browser_state"] not in ("WAITING","UI_ONLY"):raise ValueError("Another route attempted; manual review only")
            d.execute("UPDATE normal_origin SET browser_state='UI_ONLY' WHERE batch=?",(batch_id,))
            now=time.time()
            d.execute("""INSERT INTO normal_ui_ticket(batch,digest,armed,expires,claimed) VALUES(?,?,?,?,NULL)
                ON CONFLICT(batch) DO UPDATE SET digest=excluded.digest,armed=excluded.armed,expires=excluded.expires""",(batch_id,digest,now,now+1800))
            d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,digest,"SERVER_ARMED","server",now,now))
        return dict(out,auto_resume=True,ticket=ticket)
    def poll(self,batch_id,ticket,transport,observation=None,revoke=False):
        """Recover only explicitly granted new-route consent with its original ticket.
        Legacy leases remain non-recoverable; no delivery, browser route or claim replay.
        Possession of a ticket is not proof of host identity or live UI."""
        if type(revoke) is not bool or (revoke and observation is not None):raise ValueError("Invalid revoke")
        started=time.perf_counter() if observation is not None else None
        if self.n.q.c.get("normal_combined_dispatch") is not True:
            raise ValueError("Rolling profile disabled")
        if not isinstance(ticket,str) or len(ticket)!=64 or transport not in ("mcp-apps","compat"):
            raise ValueError("Invalid poll")
        self.n.allowed(batch_id)
        digest=hashlib.sha256(ticket.encode()).hexdigest()
        s=None
        with transaction(self.l.path) as d:
            batch=self.l._batch(d,OWNER,batch_id)
            worktree_scheduler.ui_scope(d,self.n.q,batch_id)
            marker=d.execute("SELECT version FROM normal_combined_intent WHERE batch=?",(batch_id,)).fetchone()
            r=d.execute("SELECT * FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            origin=d.execute("SELECT url,ack,browser_state FROM normal_origin WHERE batch=?",(batch_id,)).fetchone()
            now=time.time()
            if not marker or marker[0]!=2 or not r or not hmac.compare_digest(r["digest"],digest):
                raise ValueError("Lease unavailable")
            if not origin or origin["url"] not in self.n.urls or origin["ack"] is not None or origin["browser_state"]!="UI_ONLY" or r["claimed"] is not None:
                return {"batch_id":batch_id,"lease_active":False,"reason":"ROUTE_UNAVAILABLE"}
            grant=recoverable(d,batch_id,digest)
            if grant is not None:
                config=self.n.q.c.get("recoverable_dispatch")
                request=d.execute("SELECT request FROM dispatch_intent WHERE batch=?",(batch_id,)).fetchone()
                try:
                    payload=json.loads(request[0])
                    route_ok=(isinstance(config,dict) and config.get("enabled") is True
                        and config.get("origin_url")==origin["url"]
                        and set(n["workspace"] for n in payload["nodes"])<=set(config.get("workspaces",[]))
                        and payload.get("adapter") in config.get("adapters",[]))
                except (ValueError,TypeError,KeyError):route_ok=False
                if not route_ok:return {"batch_id":batch_id,"lease_active":False,"reason":"RECOVERY_POLICY_REVOKED"}
            if revoke:
                if grant is None:return {"batch_id":batch_id,"lease_active":False,"reason":"RECOVERY_NOT_GRANTED"}
                d.execute("UPDATE normal_ui_recoverable SET revoked_at=COALESCE(revoked_at,?) WHERE batch=? AND digest=?",(now,batch_id,digest))
                d.execute("UPDATE normal_ui_ticket SET expires=MIN(expires,?) WHERE batch=?",(now,batch_id))
                d.execute("INSERT OR IGNORE INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,digest,"RECOVERY_REVOKED","server",now,now))
                return {"batch_id":batch_id,"lease_active":False,"reason":"RECOVERY_REVOKED"}
            if grant is not None and grant["revoked_at"] is not None:
                return {"batch_id":batch_id,"lease_active":False,"reason":"RECOVERY_REVOKED"}
            # Historical leases cannot resurrect. A new explicit grant permits
            # reacquiring the lease, but never a second claim.
            expired=d.execute("SELECT 1 FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='LEASE_EXPIRED'",(batch_id,digest)).fetchone()
            if now<r["armed"] or now<r["expires"]-LEASE_SECONDS:
                if grant is None:d.execute("INSERT OR IGNORE INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,digest,"LEASE_EXPIRED","server",now,now))
                return {"batch_id":batch_id,"lease_active":False,"reason":"CLOCK_UNCERTAIN" if grant is not None else "LEASE_EXPIRED"}
            if expired or (now>=r["expires"] and grant is None):
                d.execute("INSERT OR IGNORE INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,digest,"LEASE_EXPIRED","server",now,now))
                return {"batch_id":batch_id,"lease_active":False,"reason":"LEASE_EXPIRED"}
            expiry=r["expires"]
            if now>=expiry and grant is not None:
                expiry=now+LEASE_SECONDS
                d.execute("UPDATE normal_ui_ticket SET expires=? WHERE batch=?",(expiry,batch_id))
                d.execute("""INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)
                    ON CONFLICT(batch,digest,phase,transport) DO UPDATE SET last_at=excluded.last_at,count=MIN(count+1,1000)""",
                    (batch_id,digest,"LEASE_RECOVERED",transport,now,now))
            elif expiry-now<=LEASE_SECONDS-RENEW_INTERVAL_SECONDS:
                expiry=now+LEASE_SECONDS
                d.execute("UPDATE normal_ui_ticket SET expires=? WHERE batch=?",(expiry,batch_id))
                d.execute("""INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)
                    ON CONFLICT(batch,digest,phase,transport) DO UPDATE SET last_at=excluded.last_at,count=MIN(count+1,1000)""",
                    (batch_id,digest,"LEASE_RENEWED",transport,now,now))
            recorded=latency_observations.observe(d,batch_id,digest,now,transport,observation) if observation is not None else False
            # The immutable completion and member set are committed together.
            # Do not scan the job database again when final result is present.
            if observation is not None and batch["state"]=="COMPLETE":
                completed=d.execute("SELECT event_id FROM completion WHERE batch=?",(batch_id,)).fetchone()
                if completed:
                    total=d.execute("SELECT count(*) FROM members WHERE batch=?",(batch_id,)).fetchone()[0]
                    d.execute("UPDATE normal_origin SET ready_at=COALESCE(ready_at,?),lifecycle_at=CASE WHEN lifecycle IS NOT 'COMPLETE' THEN ? ELSE lifecycle_at END,lifecycle='COMPLETE' WHERE batch=?",(now,now,batch_id))
                    s={"state":"COMPLETE","total":total,"event_id":completed[0],"review_acknowledged":False}
                    if recorded:
                        try:latency_observations.response(d,batch_id,digest,recorded,"COMPLETE",round((time.perf_counter()-started)*1000),time.time())
                        except sqlite3.Error:pass
        if s is not None:
            return {"observation_recorded":bool(recorded),"sample_id":recorded or None,"server_poll_ms":max(0,round((time.perf_counter()-started)*1000)),"batch_id":batch_id,"lease_active":True,"expires_at":expiry,**s}
        outcome="STATUS_ERROR"
        try:
            s=self.n.status(batch_id)
            outcome="COMPLETE" if s["state"]=="COMPLETE" else "PENDING"
        finally:
            # Records response prepared, not bytes delivered to the host.
            # Failure to store a diagnostic never grants or denies a claim.
            if recorded:
                try:
                    with latency_observations.diagnostic_write(self.l.path) as d:
                        latency_observations.response(d,batch_id,digest,recorded,outcome,round((time.perf_counter()-started)*1000),time.time())
                except (sqlite3.Error,OSError):pass
        return {**({"observation_recorded":bool(recorded),"sample_id":recorded or None,"server_poll_ms":max(0,round((time.perf_counter()-started)*1000))} if started is not None else {}),"batch_id":batch_id,"lease_active":True,"expires_at":expiry,
                "state":s["state"],"total":s["total"],"event_id":s.get("event_id"),
                "review_acknowledged":s["review_acknowledged"]}
    def claim(self,batch_id,ticket,client_version=None,transport=None,poll_receipt=None):
        if (client_version,transport)!=(None,None) and (client_version not in ("4","5") or transport not in ("mcp-apps","compat")):
            raise ValueError("Invalid client diagnostics")
        self.n.allowed(batch_id)
        if not isinstance(ticket,str) or len(ticket)!=64:raise ValueError("Invalid ticket")
        if poll_receipt is not None and client_version=="5":
            # Capture arrival before status, but only for the same valid
            # unexpired ticket and authorized UI route. No authorization effect.
            try:
                digest=hashlib.sha256(ticket.encode()).hexdigest()
                with latency_observations.diagnostic_write(self.l.path) as d:
                    worktree_scheduler.ui_scope(d,self.n.q,batch_id)
                    r=d.execute("SELECT t.digest,t.armed,t.expires,t.claimed,o.url,o.ack,o.browser_state FROM normal_ui_ticket t JOIN normal_origin o ON o.batch=t.batch WHERE t.batch=?",(batch_id,)).fetchone()
                    now=time.time()
                    marker=d.execute("SELECT version FROM normal_combined_intent WHERE batch=?",(batch_id,)).fetchone()
                    expired=d.execute("SELECT 1 FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='LEASE_EXPIRED'",(batch_id,digest)).fetchone()
                    if r and hmac.compare_digest(r["digest"],digest) and r["armed"]<=now<r["expires"] and now>=r["expires"]-LEASE_SECONDS and not expired and r["claimed"] is None and r["url"] in self.n.urls and r["ack"] is None and r["browser_state"]=="UI_ONLY" and marker and marker[0]==2 and self.n.q.c.get("normal_combined_dispatch") is True:
                        latency_observations.claim_received(d,batch_id,digest,transport,poll_receipt,now)
            except (sqlite3.Error,OSError):pass
        s=self.n.status(batch_id)
        if s["state"]!="COMPLETE":return {"claimed":False,"reason":"PENDING"}
        with transaction(self.l.path) as d:
            self.l._batch(d,OWNER,batch_id)
            r=d.execute("SELECT * FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            origin=d.execute("SELECT url,ack,browser_state FROM normal_origin WHERE batch=?",(batch_id,)).fetchone()
            if not origin or origin["url"] not in self.n.urls or origin["ack"] is not None or origin["browser_state"]!="UI_ONLY":
                return {"claimed":False,"reason":"ROUTE_UNAVAILABLE"}
            now=time.time()
            worktree_scheduler.ui_scope(d,self.n.q,batch_id)
            has_marker=d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='normal_combined_intent'").fetchone()
            marker=d.execute("SELECT version FROM normal_combined_intent WHERE batch=?",(batch_id,)).fetchone() if has_marker else None
            if marker and marker[0]==2 and (client_version!="5" or self.n.q.c.get("normal_combined_dispatch") is not True):
                return {"claimed":False,"reason":"CLIENT_VERSION_MISMATCH"}
            if client_version=="5" and (not marker or marker[0]!=2):
                return {"claimed":False,"reason":"CLIENT_VERSION_MISMATCH"}
            if marker and marker[0]==2 and r:
                grant=recoverable(d,batch_id,r["digest"])
                if grant is not None and grant["revoked_at"] is not None:return {"claimed":False,"reason":"RECOVERY_REVOKED"}
                if grant is not None:
                    config=self.n.q.c.get("recoverable_dispatch")
                    req=d.execute("SELECT request FROM dispatch_intent WHERE batch=?",(batch_id,)).fetchone()
                    try:
                        payload=json.loads(req[0]);route_ok=(isinstance(config,dict) and config.get("enabled") is True and config.get("origin_url")==origin["url"] and set(n["workspace"] for n in payload["nodes"])<=set(config.get("workspaces",[])) and payload.get("adapter") in config.get("adapters",[]))
                    except (ValueError,TypeError,KeyError):route_ok=False
                    if not route_ok:return {"claimed":False,"reason":"RECOVERY_POLICY_REVOKED"}
                expired=d.execute("SELECT 1 FROM normal_ui_trace WHERE batch=? AND digest=? AND phase='LEASE_EXPIRED'",(batch_id,r["digest"])).fetchone()
                if expired or now<r["expires"]-LEASE_SECONDS or now>=r["expires"]:
                    if grant is None and hmac.compare_digest(r["digest"],hashlib.sha256(ticket.encode()).hexdigest()):
                        d.execute("INSERT OR IGNORE INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,r["digest"],"LEASE_EXPIRED","server",now,now))
                    return {"claimed":False,"reason":"TICKET_UNAVAILABLE"}
            if not r or not hmac.compare_digest(r["digest"],hashlib.sha256(ticket.encode()).hexdigest()) or now<r["armed"] or r["expires"]<=now or r["claimed"] is not None:
                return {"claimed":False,"reason":"TICKET_UNAVAILABLE"}
            d.execute("UPDATE normal_ui_ticket SET claimed=? WHERE batch=?",(now,batch_id))
            d.execute("UPDATE normal_origin SET browser_state='UI_CLAIMED' WHERE batch=?",(batch_id,))
            d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,r["digest"],"SERVER_CLAIMED","server",now,now))
            if client_version in ("4","5"):
                d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,r["digest"],"CLIENT_CLAIM_V"+client_version,transport,now,now))
        return {"claimed":True,"batch_id":batch_id,"event_id":s["event_id"],"prompt":"ACP: ha terminado el lote "+batch_id+". Recupera todas las paginas de batch_results, comprueba la evidencia, confirma con batch_ack cuando hayas revisado todo y continua solo si corresponde. No repitas los trabajos. Evento "+s["event_id"]+"."}
