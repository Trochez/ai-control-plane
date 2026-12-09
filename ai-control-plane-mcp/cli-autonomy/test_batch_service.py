"""Real HTTP MCP + actual ACP queue/subprocess + simulated ChatGPT callback receiver."""
import base64,contextlib,hashlib,hmac,http.client,json,sqlite3,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import bridge
from batch_events import Ledger,transaction
from batch_dispatch import Dispatch
from batch_webhooks import Subscriptions,headers,signature,endpoint,public_addresses,CallbackError
from batch_service import Service,handler

SECRET="whsec_"+base64.b64encode(b"k"*32).decode()
URL="https://callback.example.org/events/origin"
class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);(p/"state").mkdir();(p/"a").mkdir();(p/"b").mkdir()
        self.c={"enabled":True,"workers":2,"timeout_seconds":15,"state_dir":str(p/"state"),"workspaces":{"a":str(p/"a"),"b":str(p/"b")},"default_adapter":"pax","adapters":{"pax":{"session_mode":"assigned","start":[sys.executable,"-c","import sys;print(sys.argv[1])","{prompt}","{session}"],"resume":[sys.executable,"-c","import sys;print(sys.argv[1])","{prompt}","{session}"]}},"legacy_argv":[sys.executable]}
        self.q=bridge.Queue(self.c);self.q.heartbeat()
        self.ledger=Ledger(p/"events.sqlite3",self.q.path)
        self.dispatch=Dispatch(self.ledger,self.q,{"a","b"})
        self.received=[];self.http_status=204;self.allowed=True
        self.sub=Subscriptions(self.ledger,{"callback.example.org"},post=self.callback)
        self.svc=Service(self.ledger,self.dispatch,self.sub,"owner",lambda owner,spaces:self.allowed and owner=="owner" and set(spaces)<={"a","b"})
        self.token="x"*40
        self.http=ThreadingHTTPServer(("127.0.0.1",0),lambda *a,**kw:None)
        self.port=self.http.server_port;self.http.RequestHandlerClass=handler(self.svc,self.token,self.port)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.addCleanup(self.stop)
    def stop(self):
        self.http.shutdown();self.http.server_close();self.thread.join(2)
    def callback(self,url,body,h,allow):
        self.assertEqual(url,URL);self.assertIn("callback.example.org",allow)
        expected=hmac.new(b"k"*32,(h["webhook-id"]+"."+h["webhook-timestamp"]+".").encode()+body,hashlib.sha256).digest()
        self.assertIn("v1,"+base64.b64encode(expected).decode(),h["webhook-signature"].split())
        r=json.loads(body)
        if r.get("type")=="verification":return 200,json.dumps({"challenge":r["challenge"]}).encode()
        self.assertEqual(h["webhook-id"],r["eventId"])
        self.received.append((r,h["X-MCP-Subscription-Id"],body))
        return self.http_status,b""
    def rpc(self,method,params=None,token=None):
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=10)
        try:
            c.request("POST","/mcp",json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params or {}}),{"Authorization":"Bearer "+(self.token if token is None else token),"Content-Type":"application/json"})
            r=c.getresponse();data=r.read()
            return r.status,json.loads(data) if r.status==200 else None
        finally:c.close()
    def tool(self,name,args):
        status,r=self.rpc("tools/call",{"name":name,"arguments":args})
        self.assertEqual(status,200);self.assertNotIn("error",r);self.assertFalse(r["result"].get("isError"),r)
        return json.loads(r["result"]["content"][0]["text"])
    def subscribe(self,b):
        s,r=self.rpc("events/subscribe",{"name":"batch.completed","arguments":{"batch_id":b},"delivery":{"mode":"webhook","url":URL,"secret":SECRET}})
        self.assertEqual(s,200);self.assertNotIn("error",r)
        return r["result"]["id"]
    def nodes(self):
        return [{"name":"first","workspace":"a","prompt":"ONE_OK"},{"name":"second","workspace":"b","prompt":"TWO_OK","depends_on":["first"]}]
    def test_real_http_barrier_and_results(self):
        self.assertEqual(self.rpc("events/list",token="wrong")[0],401)
        self.assertIn("events",self.rpc("initialize",{"protocolVersion":"2025-11-25"})[1]["result"]["capabilities"])
        self.assertEqual(self.rpc("events/list")[1]["result"]["events"][0]["name"],"batch.completed")
        b=self.tool("batch_create",{"idempotency_key":"turn-001"})["batch_id"]
        route=self.subscribe(b)
        g=self.tool("batch_dispatch",{"batch_id":b,"nodes":self.nodes()})
        self.assertEqual(self.tool("batch_dispatch",{"batch_id":b,"nodes":list(reversed(self.nodes()))})["graph_id"],g["graph_id"])
        self.svc.tick();self.assertEqual(self.received,[])
        j=self.q.claim();bridge.run_job(self.q,j)
        self.svc.tick();self.assertEqual(self.received,[])
        _,r=self.rpc("tools/call",{"name":"batch_results","arguments":{"batch_id":b}})
        self.assertTrue(r["result"]["isError"])
        j=self.q.claim();bridge.run_job(self.q,j)
        self.assertEqual(self.svc.tick(),204);self.svc.tick()
        self.assertEqual(len(self.received),1);evt,sub,_=self.received[0]
        self.assertEqual(sub,route);self.assertEqual(evt["data"]["total"],2);self.assertEqual(evt["data"]["succeeded"],2)
        result=self.tool("batch_results",{"batch_id":b})
        values=[json.loads(result["result_json_fragment"])["answer"].strip()]
        result=self.tool("batch_results",dict(batch_id=b,**result["next"]))
        values.append(json.loads(result["result_json_fragment"])["answer"].strip())
        self.assertCountEqual(values,["ONE_OK","TWO_OK"])
        self.assertEqual(self.tool("batch_status",{"batch_id":b})["delivery"],"ACKED")
        self.assertEqual(len(self.q.list()),2)
    def test_crash_between_graph_and_membership(self):
        b=self.tool("batch_create",{"idempotency_key":"turn-crash"})["batch_id"];self.subscribe(b)
        with patch.object(self.ledger,"add",side_effect=RuntimeError("injected crash after queue commit")):
            with self.assertRaises(RuntimeError):self.dispatch.submit("owner",b,self.nodes())
        self.assertEqual(len(self.q.list()),2)
        # Reopen durable state and replay only the identical graph idempotency request.
        l=Ledger(self.ledger.path,self.q.path);d=Dispatch(l,self.q,{"a","b"})
        g=d.recover("owner",b);self.assertEqual(len(self.q.list()),2)
        self.assertEqual(d.submit("owner",b,self.nodes())["graph_id"],g["graph_id"])
        with self.assertRaises(ValueError):d.submit("owner",b,[{"name":"extra","workspace":"a","prompt":"NO"}])
    def test_unsubscribe_no_delivery(self):
        b=self.tool("batch_create",{"idempotency_key":"turn-unsub"})["batch_id"];self.subscribe(b)
        self.tool("batch_dispatch",{"batch_id":b,"nodes":[self.nodes()[0]]})
        status,r=self.rpc("events/unsubscribe",{"name":"batch.completed","arguments":{"batch_id":b},"delivery":{"mode":"webhook","url":URL}})
        self.assertEqual(r["result"],{})
        bridge.run_job(self.q,self.q.claim());self.svc.tick()
        self.assertEqual(self.received,[])
    def test_callback_validation(self):
        for url in ("http://callback.example.org/events","https://evil.example.org/events","https://x@callback.example.org/events","https://callback.example.org:444/events"):
            with self.assertRaises(CallbackError):endpoint(url,{"callback.example.org"})
        import socket
        with patch("socket.getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443))]):
            with self.assertRaises(CallbackError):public_addresses("callback.example.org")
    def test_expiry_and_refresh_same_origin(self):
        b=self.tool("batch_create",{"idempotency_key":"turn-expire"})["batch_id"];route=self.subscribe(b)
        self.tool("batch_dispatch",{"batch_id":b,"nodes":[self.nodes()[0]]})
        bridge.run_job(self.q,self.q.claim())
        with transaction(self.ledger.path) as d:d.execute("UPDATE subscriptions SET expires=0")
        self.assertEqual(self.svc.tick(),"EXPIRED");self.assertEqual(self.received,[])
        self.assertEqual(self.subscribe(b),route)
        with transaction(self.ledger.path) as d:d.execute("UPDATE outbox SET next_at=0")
        self.assertEqual(self.svc.tick(),204);self.assertEqual(len(self.received),1)
if __name__=="__main__":unittest.main()
