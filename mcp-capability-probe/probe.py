"""Isolated stdio MCP Tasks capability probe. No ACP jobs, browser or network calls."""
import argparse, datetime, hashlib, json, pathlib, secrets, sqlite3, sys, time

MODERN="2026-07-28"
LEGACY="2025-11-25"
OLD="2025-06-18"
EXT="io.modelcontextprotocol/tasks"
PREFIX="io.modelcontextprotocol/"
INFO={"name":"acp-capability-probe","version":"0.1.2"}
DELAY=15
LIMIT=32
MAX_LINE=65536

class Fault(Exception):
    def __init__(self,code,message,data=None):
        self.code,self.message,self.data=code,message,data

def obj(x):
    return x if isinstance(x,dict) else {}

def iso(t):
    return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat().replace("+00:00","Z")

def result(text, **fields):
    return {"content":[{"type":"text","text":text}],"isError":False,**fields}

class Probe:
    def __init__(self,path,clock=time.time,sleep=time.sleep,legacy_only=False):
        self.legacy_only=legacy_only
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at REAL, instance TEXT, event TEXT, detail TEXT)")
        self.db.commit()
        self.instance=secrets.token_hex(8)
        self.clock,self.sleep=clock,sleep
        self.legacy=None
        self.initialized=False
        self.legacy_declared=False
        self.tasks={}
    def record(self,event,**details):
        # Only server-generated enumerations and booleans. No raw RPC, credentials, prompts or IDs.
        with self.db:
            self.db.execute("INSERT INTO events(at,instance,event,detail) VALUES(?,?,?,?)",(self.clock(),self.instance,event,json.dumps(details,sort_keys=True)))
            self.db.execute("DELETE FROM events WHERE id <= (SELECT COALESCE(MAX(id),0)-512 FROM events)")
    def caps(self,version):
        c={"tools":{}}
        if version==MODERN:c["extensions"]={EXT:{}}
        elif version==LEGACY:c["tasks"]={"requests":{"tools":{"call":{}}},"cancel":{}}
        return c
    def tools(self,v):
        a={"name":"capability_report","description":"Read this connection's protocol and declared Tasks capability; no external actions.","inputSchema":{"type":"object","properties":{},"additionalProperties":False},"annotations":{"readOnlyHint":True}}
        b={"name":"async_probe","description":"Run one harmless fixed 15-second synthetic protocol test. Does not execute jobs or send chat messages.","inputSchema":{"type":"object","properties":{},"additionalProperties":False},"annotations":{"readOnlyHint":True}}
        if v==LEGACY:b["execution"]={"taskSupport":"required"}
        return [a,b] if v!=OLD else [a]
    def state(self,t,modern):
        now=self.clock()
        status="cancelled" if t["cancelled"] else "completed" if now>=t["created"]+DELAY else "working"
        s={"taskId":t["id"],"status":status,"createdAt":iso(t["created"]),"lastUpdatedAt":iso(t["cancelled"] or (t["created"]+DELAY if status=="completed" else t["created"]))}
        if modern:s.update(ttlMs=t["ttl"],pollIntervalMs=1000)
        else:s.update(ttl=t["ttl"],pollInterval=1000)
        return s
    def handle(self,r):
        if not isinstance(r,dict) or r.get("jsonrpc")!="2.0" or not isinstance(r.get("method"),str):
            return {"jsonrpc":"2.0","id":None,"error":{"code":-32600,"message":"Invalid request"}}
        rid=r.get("id");m=r["method"];p=obj(r.get("params"));meta=obj(p.get("_meta"))
        v=meta.get(PREFIX+"protocolVersion")
        modern=v==MODERN
        caps=obj(meta.get(PREFIX+"clientCapabilities"))
        declared=isinstance(obj(caps.get("extensions")).get(EXT),dict)
        def complete(x):
            return {"resultType":"complete",**x,"_meta":{**obj(x.get("_meta")),PREFIX+"serverInfo":INFO}} if modern else x
        try:
            if "id" not in r:
                if m=="notifications/initialized" and self.legacy:self.initialized=True
                return None
            if m=="initialize":
                requested=p.get("protocolVersion")
                negotiated=requested if requested in (OLD,LEGACY) else LEGACY
                declared_legacy=isinstance(obj(p.get("capabilities")).get("tasks"),dict)
                if self.legacy is not None:
                    # Dedicated private diagnostic stdio process may be reused by the tunnel.
                    # Accept only the same negotiated version; no cross-version task access.
                    if negotiated!=self.legacy:
                        self.record("legacy_reinitialize_conflict")
                        raise Fault(-32600,"Conflicting protocol initialization")
                    self.legacy_declared=declared_legacy
                    self.initialized=False
                    self.record("legacy_reinitialize",version=self.legacy,client_tasks_declared=self.legacy_declared)
                else:
                    self.legacy=negotiated
                    self.legacy_declared=declared_legacy
                    self.record("legacy_initialize",version=self.legacy,client_tasks_declared=self.legacy_declared)
                x={"protocolVersion":self.legacy,"capabilities":self.caps(self.legacy),"serverInfo":INFO}
            elif m=="server/discover":
                if self.legacy_only:
                    self.record("legacy_only_discover_rejected")
                    raise Fault(-32601,"Method not found")
                self.record("discover",modern_version=modern,extension_declared=declared)
                x={"resultType":"complete","supportedVersions":[MODERN,LEGACY,OLD],"capabilities":self.caps(MODERN),"_meta":{PREFIX+"serverInfo":INFO}}
            else:
                if modern and self.legacy_only:
                    self.record("legacy_only_modern_rejected")
                    raise Fault(-32022,"Unsupported protocol version",{"supported":[LEGACY,OLD]})
                if v is not None and not modern:
                    raise Fault(-32022,"Unsupported modern protocol version",{"supported":[MODERN,LEGACY,OLD]})
                if not modern and not self.initialized:raise Fault(-32000,"Initialize first")
                ver=MODERN if modern else self.legacy
                if m=="ping":x=complete({})
                elif m=="tools/list":
                    self.record("tools_list",version=ver,extension_declared=declared)
                    x=complete({"tools":self.tools(ver)})
                elif m=="tools/call":
                    name=p.get("name")
                    if p.get("arguments",{})!={}:raise Fault(-32602,"No arguments accepted")
                    if name=="capability_report":
                        data={"protocol":ver,"modern_extension_declared":declared if modern else None,"legacy_client_tasks_declared":self.legacy_declared if not modern else None,"legacy_requester_support":"NOT_PROVEN","reactivation_support":"NOT_PROVEN","instance":self.instance}
                        self.record("report",version=ver,extension_declared=declared)
                        x=complete(result(json.dumps(data),structuredContent=data))
                    elif name=="async_probe" and ver!=OLD:
                        if modern and not declared:
                            self.record("modern_not_declared")
                            x=complete(result("SEP2663_NOT_DECLARED_ON_THIS_REQUEST"))
                        else:
                            if not modern and not isinstance(p.get("task"),dict):
                                self.record("legacy_not_augmented")
                                raise Fault(-32601,"Task augmentation required")
                            ttl=600000 if modern else p["task"].get("ttl",600000)
                            if type(ttl)!=int or ttl<20000 or ttl>600000:raise Fault(-32602,"Probe TTL must be 20000..600000 ms")
                            now=self.clock()
                            self.tasks={k:t for k,t in self.tasks.items() if now<t["created"]+t["ttl"]/1000}
                            if len(self.tasks)>=LIMIT:raise Fault(-32000,"Probe capacity reached")
                            tid=secrets.token_hex(24)
                            t={"id":tid,"created":now,"ttl":ttl,"modern":modern,"cancelled":None}
                            self.tasks[tid]=t
                            self.record("task_created",version=ver,task_tag=hashlib.sha256(tid.encode()).hexdigest()[:12])
                            s=self.state(t,modern)
                            x={"resultType":"task",**s,"_meta":{PREFIX+"serverInfo":INFO}} if modern else {"task":s}
                    else:raise Fault(-32602,"Unknown tool")
                elif m in ("tasks/get","tasks/result","tasks/cancel","tasks/update"):
                    if modern and not declared:raise Fault(-32021,"Missing required client capability",{"requiredCapabilities":{"extensions":{EXT:{}}}})
                    tid=p.get("taskId");t=self.tasks.get(tid) if isinstance(tid,str) else None
                    if not t or t["modern"]!=modern or self.clock()>=t["created"]+t["ttl"]/1000:raise Fault(-32602,"Unknown or expired task")
                    if modern and m=="tasks/result" or not modern and m=="tasks/update":raise Fault(-32601,"Method unavailable")
                    if m=="tasks/cancel":
                        if self.state(t,modern)["status"]=="working":t["cancelled"]=self.clock()
                        x=complete({}) if modern else self.state(t,modern)
                    elif m=="tasks/update":x=complete({})
                    elif m=="tasks/result":
                        if self.state(t,modern)["status"]=="working":self.sleep(max(0,t["created"]+DELAY-self.clock()))
                        if self.state(t,modern)["status"]!="completed":raise Fault(-32602,"Task not completed")
                        x=result("ACP_NATIVE_ASYNC_PROBE_OK",_meta={PREFIX+"related-task":{"taskId":tid}})
                    else:
                        s=self.state(t,modern)
                        if modern and s["status"]=="completed":s["result"]=result("ACP_NATIVE_ASYNC_PROBE_OK")
                        x=complete(s)
                    self.record("task_"+m.split("/")[1],version=ver,status=self.state(t,modern)["status"],task_tag=hashlib.sha256(tid.encode()).hexdigest()[:12])
                else:raise Fault(-32601,"Method unavailable")
            return {"jsonrpc":"2.0","id":rid,"result":x}
        except Fault as e:
            error={"code":e.code,"message":e.message}
            if e.data is not None:error["data"]=e.data
            return {"jsonrpc":"2.0","id":rid,"error":error}
    def close(self):self.db.close()

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--audit",type=pathlib.Path,default=pathlib.Path(__file__).with_name("probe-audit.sqlite3"))
    a.add_argument("--report",action="store_true")
    a.add_argument("--legacy-only",action="store_true",help="Advertise legacy MCP only; no modern discovery")
    args=a.parse_args()
    if args.report:
        if not args.audit.exists():print("NO_EVIDENCE");return
        with sqlite3.connect(args.audit.as_uri()+"?mode=ro",uri=True) as db:
            print(json.dumps([{"at":iso(t),"instance":i,"event":e,"detail":json.loads(d)} for t,i,e,d in db.execute("SELECT at,instance,event,detail FROM events ORDER BY id DESC LIMIT 100")],indent=2))
        return
    probe=Probe(args.audit,legacy_only=args.legacy_only)
    try:
        while True:
            line=sys.stdin.buffer.readline(MAX_LINE+1)
            if not line:break
            if len(line)>MAX_LINE:break
            try:r=probe.handle(json.loads(line))
            except (ValueError,TypeError,KeyError):r={"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid input"}}
            if r is not None:print(json.dumps(r,separators=(",",":")),flush=True)
    finally:probe.close()
if __name__=="__main__":main()
