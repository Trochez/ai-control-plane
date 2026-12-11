"""Candidate ACP in-chat UI continuation through documented MCP Apps host.

This is not a persistent platform callback. A live host may unload the UI or
reject a follow-up. No private APIs, browser automation, or background wakeup.
"""
import hashlib,hmac,json,secrets,time
from pathlib import Path
from batch_events import transaction
from normal_batches import Normal,OWNER,spec,S

URI="ui://acp/normal-batch-watch-v4.html"
MIME="text/html;profile=mcp-app"
TOOLS=[
 dict(spec("batch_watch","Render a bounded same-chat batch monitor AFTER batch_submit. Call only in the originating normal chat. Set auto_resume=true only if the user explicitly requested automatic continuation in this chat. Never guarantees closed-chat wakeup.",{"batch_id":S,"auto_resume":{"type":"boolean"}},["batch_id"]),
      _meta={"ui":{"resourceUri":URI},"openai/outputTemplate":URI}),
 dict(spec("batch_ui_claim","Internal UI: claim a single completion follow-up for the explicitly armed batch. Never call on behalf of the widget or synthesize receipt.",{"batch_id":S,"ticket":S,"client_version":{"type":"string","enum":["4"]},"transport":{"type":"string","enum":["mcp-apps","compat"]}},["batch_id","ticket"]),
      _meta={"ui":{"visibility":["app"]},"openai/widgetAccessible":True,"openai/visibility":"private"}),
 dict(spec("batch_ui_trace","Internal UI diagnostics only; records bounded host observations, never confirms delivery.",{"batch_id":S,"ticket":S,"phase":{"type":"string","enum":["INITIALIZED","POLL_ERROR","CLAIM_ATTEMPT","CLAIM_DENIED","CLAIM_UNCERTAIN","SEND_ATTEMPT","HOST_RETURNED","HOST_ERROR","TEARDOWN"]},"transport":{"type":"string","enum":["mcp-apps","compat"]}},["batch_id","ticket","phase","transport"]),
      _meta={"ui":{"visibility":["app"]},"openai/widgetAccessible":True,"openai/visibility":"private"})
]
def enabled(c):
    return c.get("normal_batches_ui") is True and c.get("normal_batches") not in (None,False)
def resource():
    return {"uri":URI,"name":"ACP batch watch","mimeType":MIME,"description":"Bounded normal-chat completion monitor","_meta":{"ui":{"csp":{"connectDomains":[],"resourceDomains":[]}}}}
def read():
    return {"contents":[{"uri":URI,"mimeType":MIME,"text":Path(__file__).with_name("normal_batch_watch.html").read_text(encoding="utf-8"),"_meta":resource()["_meta"]}]}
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
    def trace(self,batch_id,ticket,phase,transport):
        self.n.allowed(batch_id)
        if not isinstance(ticket,str) or len(ticket)!=64 or phase not in ("INITIALIZED","POLL_ERROR","CLAIM_ATTEMPT","CLAIM_DENIED","CLAIM_UNCERTAIN","SEND_ATTEMPT","HOST_RETURNED","HOST_ERROR","TEARDOWN") or transport not in ("mcp-apps","compat"):
            raise ValueError("Invalid UI trace")
        digest=hashlib.sha256(ticket.encode()).hexdigest()
        with transaction(self.l.path) as d:
            r=d.execute("SELECT digest,expires FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            now=time.time()
            if not r or not hmac.compare_digest(r["digest"],digest) or now>r["expires"]+300:
                raise ValueError("Invalid or expired UI trace ticket")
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
    def claim(self,batch_id,ticket,client_version=None,transport=None):
        if (client_version,transport)!=(None,None) and (client_version!="4" or transport not in ("mcp-apps","compat")):
            raise ValueError("Invalid client diagnostics")
        self.n.allowed(batch_id)
        if not isinstance(ticket,str) or len(ticket)!=64:raise ValueError("Invalid ticket")
        s=self.n.status(batch_id)
        if s["state"]!="COMPLETE":return {"claimed":False,"reason":"PENDING"}
        with transaction(self.l.path) as d:
            self.l._batch(d,OWNER,batch_id)
            r=d.execute("SELECT * FROM normal_ui_ticket WHERE batch=?",(batch_id,)).fetchone()
            origin=d.execute("SELECT url,ack,browser_state FROM normal_origin WHERE batch=?",(batch_id,)).fetchone()
            if not origin or origin["url"] not in self.n.urls or origin["ack"] is not None or origin["browser_state"]!="UI_ONLY":
                return {"claimed":False,"reason":"ROUTE_UNAVAILABLE"}
            now=time.time()
            if not r or not hmac.compare_digest(r["digest"],hashlib.sha256(ticket.encode()).hexdigest()) or r["expires"]<now or r["claimed"] is not None:
                return {"claimed":False,"reason":"TICKET_UNAVAILABLE"}
            d.execute("UPDATE normal_ui_ticket SET claimed=? WHERE batch=?",(now,batch_id))
            d.execute("UPDATE normal_origin SET browser_state='UI_CLAIMED' WHERE batch=?",(batch_id,))
            d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,r["digest"],"SERVER_CLAIMED","server",now,now))
            if client_version=="4":
                d.execute("INSERT INTO normal_ui_trace VALUES(?,?,?,?,?,?,1)",(batch_id,r["digest"],"CLIENT_CLAIM_V4",transport,now,now))
        return {"claimed":True,"batch_id":batch_id,"event_id":s["event_id"],"prompt":"ACP: ha terminado el lote "+batch_id+". Recupera todas las paginas de batch_results, comprueba la evidencia, confirma con batch_ack cuando hayas revisado todo y continua solo si corresponde. No repitas los trabajos. Evento "+s["event_id"]+"."}
