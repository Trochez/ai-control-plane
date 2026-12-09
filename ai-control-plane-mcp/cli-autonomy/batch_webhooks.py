"""Verified callback and Standard Webhooks transport for ACP batch events.

No implicit callback domains: local operator configures an exact host allowlist.
No redirects, no arbitrary URLs, no private/nonpublic IPs, TLS hostname retained.
"""
import base64,binascii,hashlib,hmac,http.client,ipaddress,json,re,secrets,socket,ssl,time
from urllib.parse import urlsplit
from batch_events import canonical,iso,transaction,EVENT
class CallbackError(ValueError):pass

def key(secret):
    if not isinstance(secret,str) or not secret.startswith("whsec_"):raise CallbackError("Invalid signing secret")
    try:k=base64.b64decode(secret[6:],validate=True)
    except (ValueError,binascii.Error) as e:raise CallbackError("Invalid signing secret") from e
    if not 24<=len(k)<=64:raise CallbackError("Invalid signing secret length")
    return k
def signature(secret,event_id,timestamp,body):
    mac=hmac.new(key(secret),f"{event_id}.{timestamp}.".encode()+body,hashlib.sha256).digest()
    return "v1,"+base64.b64encode(mac).decode("ascii")
def headers(secret,event_id,route,body,now=None):
    t=int(time.time() if now is None else now)
    return {"Content-Type":"application/json","webhook-id":event_id,"webhook-timestamp":str(t),"webhook-signature":signature(secret,event_id,t,body),"X-MCP-Subscription-Id":route}
def endpoint(url,allow_hosts):
    if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 or ord(c)>126 for c in url):raise CallbackError("Invalid callback URL")
    u=urlsplit(url)
    try:port=u.port
    except ValueError as e:raise CallbackError("Invalid callback port") from e
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment or port not in (None,443) or u.hostname not in allow_hosts:raise CallbackError("Callback host not locally approved")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*",u.hostname) or not u.path.startswith("/"):raise CallbackError("Invalid callback host/path")
    return u
def public_addresses(host):
    out=[]
    for family,kind,proto,_,address in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
        ip=ipaddress.ip_address(address[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip,"ipv4_mapped",None) is not None:raise CallbackError("Non-public callback address")
        out.append((family,kind,proto,address))
    if not out:raise CallbackError("Callback DNS unavailable")
    return out
def https_post(url,body,headers,allow_hosts):
    u=endpoint(url,allow_hosts);addresses=public_addresses(u.hostname)
    family,kind,proto,address=addresses[0]
    raw=socket.socket(family,kind,proto);raw.settimeout(8)
    conn=http.client.HTTPSConnection(u.hostname,443,timeout=8,context=ssl.create_default_context())
    try:
        raw.connect(address)
        conn.sock=ssl.create_default_context().wrap_socket(raw,server_hostname=u.hostname)
        conn.request("POST",u.path+("?" + u.query if u.query else ""),body=body,headers=headers)
        res=conn.getresponse()
        # Never follow redirects or leak a secret to another destination.
        data=res.read(4097)
        if len(data)>4096:raise CallbackError("Callback response exceeds limit")
        return res.status,data
    finally:conn.close();raw.close()

class Subscriptions:
    def __init__(self,ledger,allow_hosts,post=https_post):
        self.l=ledger;self.allow=frozenset(allow_hosts);self.post=post
        if not self.allow:raise ValueError("Explicit callback host allowlist required")
        with transaction(ledger.path) as d:
            d.execute("CREATE TABLE IF NOT EXISTS subscriptions(route TEXT PRIMARY KEY,owner TEXT NOT NULL,batch TEXT NOT NULL UNIQUE,url TEXT NOT NULL,secret TEXT NOT NULL,expires REAL NOT NULL,revoked INTEGER NOT NULL DEFAULT 0,old_secret TEXT,rotation_until REAL)")
    def subscribe(self,owner,batch,url,secret,ttl_ms=None):
        endpoint(url,self.allow);key(secret)
        if ttl_ms is not None and (type(ttl_ms) is not int or ttl_ms<=0):raise ValueError("Invalid ttlMs")
        ttl=min(86400,ttl_ms/1000 if ttl_ms is not None else 86400)
        route="sub_"+hashlib.sha256(canonical([owner,batch,url,EVENT]).encode()).hexdigest()
        # Authorization BEFORE any outbound request.
        with transaction(self.l.path) as d:
            b=self.l._batch(d,owner,batch)
            old=d.execute("SELECT * FROM subscriptions WHERE batch=?",(batch,)).fetchone()
            if old and old["route"]!=route:raise CallbackError("Origin callback cannot be replaced")
            if old and old["revoked"]:raise CallbackError("Subscription revoked; create new batch")
            if not old and b["state"]!="OPEN":raise CallbackError("Subscribe before dispatch")
        challenge=secrets.token_urlsafe(32);eid="verify_"+secrets.token_hex(16)
        body=canonical({"type":"verification","challenge":challenge}).encode()
        try:status,data=self.post(url,body,headers(secret,eid,route,body),self.allow)
        except (OSError,CallbackError,http.client.HTTPException) as e:raise CallbackError("Callback verification unavailable") from e
        try:answer=json.loads(data).get("challenge")
        except (ValueError,AttributeError):answer=None
        if not 200<=status<300 or not isinstance(answer,str) or not hmac.compare_digest(answer,challenge):raise CallbackError("Callback challenge failed")
        expires=time.time()+ttl
        with transaction(self.l.path) as d:
            b=self.l._batch(d,owner,batch)
            old=d.execute("SELECT * FROM subscriptions WHERE batch=?",(batch,)).fetchone()
            if old and (old["route"]!=route or old["revoked"]):raise CallbackError("Subscription changed during verification")
            if not old and b["state"]!="OPEN":raise CallbackError("Batch changed during verification")
            bound=d.execute("SELECT route FROM routes WHERE batch=?",(batch,)).fetchone()
            if bound and bound[0]!=route:raise CallbackError("Origin route mismatch")
            d.execute("INSERT OR IGNORE INTO routes VALUES(?,?,?)",(batch,route,owner))
            if old:
                prior=old["secret"] if old["secret"]!=secret else old["old_secret"]
                until=time.time()+300 if old["secret"]!=secret else old["rotation_until"]
                d.execute("UPDATE subscriptions SET secret=?,expires=?,old_secret=?,rotation_until=? WHERE route=?",(secret,expires,prior,until,route))
            else:d.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?,?,0,NULL,NULL)",(route,owner,batch,url,secret,expires))
        return {"id":route,"refreshBefore":iso(expires),"cursor":None,"truncated":False}
    def unsubscribe(self,owner,batch,url):
        with transaction(self.l.path) as d:
            self.l._batch(d,owner,batch)
            d.execute("UPDATE subscriptions SET revoked=1 WHERE owner=? AND batch=? AND url=?",(owner,batch,url))
        return {}
    def deliver_one(self,authorized):
        """authorized(owner,workspaces) must check current local policy."""
        claim=self.l.claim()
        if not claim:return None
        eid,lease=claim["event_id"],claim["lease"]
        with transaction(self.l.path) as d:
            sub=d.execute("SELECT * FROM subscriptions WHERE route=?",(claim["route"],)).fetchone()
            workspaces={r[0] for r in d.execute("SELECT DISTINCT workspace FROM members WHERE batch=?",(claim["batch"],))}
            if sub and not sub["revoked"] and sub["expires"]<=time.time():
                # No network attempt; preserve result and wait for same-route refresh.
                d.execute("UPDATE outbox SET state='PENDING',attempts=MAX(0,attempts-1),next_at=?,lease=NULL,lease_until=0 WHERE event_id=? AND lease=?",(time.time()+30,eid,lease))
                return "EXPIRED"
        if not sub or sub["revoked"] or not authorized(sub["owner"],workspaces):
            self.l.finish(eid,lease,410);return "REVOKED"
        body=claim["body"].encode();h=headers(sub["secret"],eid,sub["route"],body)
        if sub["old_secret"] and (sub["rotation_until"] or 0)>time.time():
            h["webhook-signature"]+=" "+signature(sub["old_secret"],eid,int(h["webhook-timestamp"]),body)
        try:status,_=self.post(sub["url"],body,h,self.allow)
        except (OSError,CallbackError,http.client.HTTPException):status=None
        self.l.finish(eid,lease,status)
        return status
