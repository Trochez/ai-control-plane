"""ACP isolated synthetic MCP Events qualification probe; no real batch access."""
import argparse, base64, ctypes, datetime as dt, hashlib, hmac, http.client, ipaddress
import json, os, re, secrets, socket, sqlite3, ssl, sys, time, uuid
from contextlib import contextmanager
from urllib.parse import urlsplit

EVENT = "acp.probe.completed"
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()
def secret_bytes(value):
    if not isinstance(value, str) or not value.startswith("whsec_"):
        raise ValueError("invalid secret")
    k=base64.b64decode(value[6:], validate=True)
    if not 24 <= len(k) <= 64: raise ValueError("invalid secret")
    return k
def signed(key, sid, eid, body, now):
    stamp=str(int(now))
    sig=base64.b64encode(hmac.digest(key, (eid+"."+stamp+".").encode()+body,"sha256")).decode()
    return {"Content-Type":"application/json","webhook-id":eid,"webhook-timestamp":stamp,
            "webhook-signature":"v1,"+sig,"X-MCP-Subscription-Id":sid}
def url_parts(url):
    if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 for c in url): raise ValueError("invalid callback")
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username is not None or p.password is not None or p.fragment or p.port not in (None,443):
        raise ValueError("invalid callback")
    if not re.fullmatch(r"[A-Za-z0-9.-]+",p.hostname) or "." not in p.hostname: raise ValueError("invalid callback")
    return p
def public_ip(addr):
    x=ipaddress.ip_address(addr)
    if isinstance(x,ipaddress.IPv6Address) and x.ipv4_mapped: x=x.ipv4_mapped
    return x.is_global and not x.is_multicast and not x.is_reserved and not x.is_loopback and not x.is_link_local
class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, addr):
        super().__init__(host,443,timeout=8,context=ssl.create_default_context())
        self.addr=addr
    def connect(self):
        self.sock=self._context.wrap_socket(socket.create_connection((self.addr,443),self.timeout),server_hostname=self.host)
def send(url, body, headers):
    p=url_parts(url)
    ips=sorted({x[4][0] for x in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)})
    if not ips or not all(public_ip(x) for x in ips): raise ValueError("nonpublic callback")
    # One pinned address per attempt; no automatic fallback, redirects or proxy.
    c=PinnedHTTPS(p.hostname,ips[0])
    try:
        c.request("POST",(p.path or "/")+("?" + p.query if p.query else ""),body,headers)
        r=c.getresponse(); out=r.read(4097)
        if len(out)>4096: out=b""
        return r.status,out
    finally: c.close()
class DPAPI:
    """Current Windows user; no plaintext persisted; fail closed on other OS."""
    def __init__(self):
        if os.name!="nt": raise RuntimeError("Windows DPAPI required")
    def _run(self,data,decrypt):
        from ctypes import wintypes
        class Blob(ctypes.Structure):
            _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]
        buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
        inp=Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))); out=Blob()
        lib=ctypes.WinDLL("crypt32",use_last_error=True)
        fn=lib.CryptUnprotectData if decrypt else lib.CryptProtectData
        fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
        fn.restype=wintypes.BOOL
        if not fn(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out)):
            raise RuntimeError("DPAPI unavailable")
        try: return ctypes.string_at(out.pbData,out.cbData)
        finally:
            ctypes.memset(out.pbData,0,out.cbData)
            free=ctypes.WinDLL("kernel32",use_last_error=True).LocalFree
            free.argtypes=[ctypes.c_void_p]; free.restype=ctypes.c_void_p
            free(out.pbData)
    def seal(self,key):return self._run(key,False)
    def open(self,key):return self._run(key,True)
class Probe:
    def __init__(self,path,probe_id,protect,transport=send,clock=time.time):
        if not re.fullmatch(r"[a-f0-9]{32}",probe_id): raise ValueError("invalid probe id")
        self.path,self.tag,self.protect,self.transport,self.clock=path,probe_id,protect,transport,clock
        with self.db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS subs(id TEXT PRIMARY KEY,tag TEXT,url TEXT,key BLOB,expires REAL,active INTEGER)")
            c.execute("CREATE TABLE IF NOT EXISTS outbox(event_id TEXT PRIMARY KEY,sid TEXT UNIQUE,body BLOB,state TEXT,attempts INTEGER,next_at REAL,status INTEGER)")
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=15); c.row_factory=sqlite3.Row
        try:
            with c: yield c
        finally: c.close()
    def catalog(self):
        prop={"type":"string","pattern":"^[a-f0-9]{32}$"}
        return {"events":[{"name":EVENT,"description":"One locally authorized synthetic ACP probe, no job contents.",
        "delivery":["webhook"],"inputSchema":{"type":"object","properties":{"probe_id":prop},"required":["probe_id"],"additionalProperties":False},
        "payloadSchema":{"type":"object","properties":{"probe_id":prop,"marker":{"type":"string","const":"ACP_EVENTS_R1_OK"}},"required":["probe_id","marker"],"additionalProperties":False}}]}
    def identity(self,p):
        if p.get("name")!=EVENT or p.get("arguments")!={"probe_id":self.tag}: raise PermissionError("scope denied")
        d=p.get("delivery",{})
        if d.get("mode")!="webhook": raise ValueError("mode unsupported")
        url=d.get("url");url_parts(url)
        sid="sub_"+hashlib.sha256(canonical([EVENT,self.tag,url]).encode()).hexdigest()
        return sid,url,d
    def subscribe(self,p):
        sid,url,d=self.identity(p); key=secret_bytes(d.get("secret"))
        ttl=p.get("ttlMs",3600000)
        if ttl is None: ttl=3600000
        if type(ttl)!=int or ttl<=0: raise ValueError("invalid TTL")
        now=self.clock(); expiry=now+min(ttl,3600000)/1000
        challenge=secrets.token_urlsafe(32); eid="verify_"+uuid.uuid4().hex
        body=canonical({"type":"verification","challenge":challenge}).encode()
        try:
            code,raw=self.transport(url,body,signed(key,sid,eid,body,now))
            echoed=json.loads(raw).get("challenge")
            if not (200<=code<300 and isinstance(echoed,str) and hmac.compare_digest(echoed,challenge)): raise ValueError()
        except Exception as exc: raise CallbackError("verification failed") from None
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            other=c.execute("SELECT 1 FROM subs WHERE tag=? AND id<>? AND active=1 AND expires>?",(self.tag,sid,now)).fetchone()
            if other: raise PermissionError("one subscription per local probe")
            c.execute("INSERT INTO subs VALUES(?,?,?,?,?,1) ON CONFLICT(id) DO UPDATE SET key=excluded.key,expires=excluded.expires,active=1",(sid,self.tag,url,self.protect.seal(key),expiry))
        return {"id":sid,"refreshBefore":iso(expiry),"cursor":None,"truncated":False}
    def unsubscribe(self,p):
        sid,_,_=self.identity(p)
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE subs SET active=0,key=X'' WHERE id=?",(sid,))
            c.execute("UPDATE outbox SET state='STOPPED' WHERE sid=? AND state='PENDING'",(sid,))
        return {}
    def fire(self):
        now=self.clock()
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM outbox").fetchone():raise ValueError("probe already fired")
            s=c.execute("SELECT id FROM subs WHERE tag=? AND active=1 AND expires>?",(self.tag,now)).fetchone()
            if not s: raise ValueError("no active verified subscription")
            eid="evt_"+uuid.uuid4().hex
            body=canonical({"eventId":eid,"name":EVENT,"timestamp":iso(now),"data":{"probe_id":self.tag,"marker":"ACP_EVENTS_R1_OK"},"cursor":None}).encode()
            c.execute("INSERT INTO outbox VALUES(?,?,?,'PENDING',0,?,NULL)",(eid,s["id"],body,now))
        return {"event_id":eid,"queued":True}
    def deliver(self):
        now=self.clock()
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            r=c.execute("SELECT o.*,s.url,s.key,s.expires,s.active FROM outbox o JOIN subs s ON o.sid=s.id WHERE o.state='PENDING' AND o.next_at<=?",(now,)).fetchone()
            if not r:return {"attempted":False}
            if not r["active"] or r["expires"]<=now:
                c.execute("UPDATE outbox SET state='STOPPED' WHERE event_id=?",(r["event_id"],));return {"attempted":False,"expired_or_revoked":True}
            n=r["attempts"]+1
            # Synthetic-only: same event ID across attempts. An accepted HTTP response is not a chat ACK.
            try:
                key=self.protect.open(r["key"])
                code,_=self.transport(r["url"],r["body"],signed(key,r["sid"],r["event_id"],r["body"],now))
            except Exception: code=0
            if 200<=code<300: state="ACCEPTED"
            elif code==0 or code in (408,429) or 500<=code<600: state="PENDING" if n<6 else "EXHAUSTED"
            else: state="STOPPED"
            c.execute("UPDATE outbox SET state=?,attempts=?,next_at=?,status=? WHERE event_id=?",(state,n,now+min(300,2**n),code,r["event_id"]))
            return {"attempted":True,"state":state,"http_status":code,"event_id":r["event_id"],"attempts":n}
    def status(self):
        with self.db() as c:
            count=c.execute("SELECT COUNT(*) FROM subs WHERE active=1 AND expires>?",(self.clock(),)).fetchone()[0]
            rows=[dict(r) for r in c.execute("SELECT event_id,state,attempts,status FROM outbox")]
        return {"active_verified_subscriptions":count,"events":rows,"chat_ack_verified":False}
    def rpc(self,r):
        rid=r.get("id"); method=r.get("method");p=r.get("params",{})
        if "id" not in r:return None
        try:
            if method=="initialize":
                v=p.get("protocolVersion")
                result={"protocolVersion":v if v in VERSIONS else VERSIONS[0],"capabilities":{"events":{},"tools":{}},"serverInfo":{"name":"acp-events-probe-r1","version":"0.1.0"}}
            elif method=="ping": result={}
            elif method=="events/list":result=self.catalog()
            elif method=="events/subscribe":result=self.subscribe(p)
            elif method=="events/unsubscribe":result=self.unsubscribe(p)
            elif method=="tools/list":result={"tools":[{"name":"events_probe_status","description":"Read synthetic probe state, no callback credentials.","inputSchema":{"type":"object","properties":{},"additionalProperties":False}}]}
            elif method=="tools/call" and p.get("name")=="events_probe_status" and p.get("arguments",{})=={}:
                x=self.status();result={"content":[{"type":"text","text":canonical(x)}],"structuredContent":x}
            else:return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Method not found"}}
            return {"jsonrpc":"2.0","id":rid,"result":result}
        except CallbackError:return {"jsonrpc":"2.0","id":rid,"error":{"code":-32015,"message":"Callback verification failed","data":{"reason":"challenge_failed"}}}
        except (ValueError,TypeError,KeyError,PermissionError):return {"jsonrpc":"2.0","id":rid,"error":{"code":-32602,"message":"Invalid or unauthorized probe request"}}
        except Exception:return {"jsonrpc":"2.0","id":rid,"error":{"code":-32603,"message":"Probe operation failed"}}
class CallbackError(Exception): pass
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--db",required=True);parser.add_argument("--probe-id",required=True);parser.add_argument("mode",choices=["serve","fire","deliver","status"])
    a=parser.parse_args();p=Probe(a.db,a.probe_id,DPAPI())
    if a.mode!="serve":print(canonical(getattr(p,a.mode)()));return
    for line in sys.stdin:
        try:
            msg=json.loads(line);r=p.rpc(msg)
            if r is not None:print(canonical(r),flush=True)
        except Exception:print(canonical({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid request"}}),flush=True)
if __name__=="__main__":main()
