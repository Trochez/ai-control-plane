import base64, hashlib, hmac, json, os, tempfile, unittest
from pathlib import Path
from events_probe_r1 import Probe, EVENT, public_ip, url_parts, secret_bytes, DPAPI
TAG="a"*32
KEY=b"K"*32
SECRET="whsec_"+base64.b64encode(KEY).decode()
class Protector:
    def seal(self,k):return b"fixture:"+k
    def open(self,k):return k[8:]
class Transport:
    def __init__(self):self.calls=[]; self.codes=[]; self.bad_challenge=False
    def __call__(self,url,body,h):
        obj=json.loads(body); self.calls.append((url,body,dict(h)))
        mac=hmac.digest(KEY,(h["webhook-id"]+"."+h["webhook-timestamp"]+".").encode()+body,"sha256")
        assert h["webhook-signature"]=="v1,"+base64.b64encode(mac).decode()
        if obj.get("type")=="verification":return 200,json.dumps({"challenge":"wrong" if self.bad_challenge else obj["challenge"]}).encode()
        return (self.codes.pop(0) if self.codes else 200),b""
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=str(Path(self.tmp.name)/"p.db");self.now=1000.;self.t=Transport()
        self.p=self.make()
    def tearDown(self):self.tmp.cleanup()
    def make(self):return Probe(self.path,TAG,Protector(),self.t,lambda:self.now)
    def args(self,**kw):
        x={"name":EVENT,"arguments":{"probe_id":TAG},"delivery":{"mode":"webhook","url":"https://callback.example.com/hook","secret":SECRET}}
        x.update(kw);return x
    def test_catalog_and_scope(self):
        x=self.p.rpc({"id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}})
        self.assertIn("events",x["result"]["capabilities"])
        self.assertEqual(self.p.catalog()["events"][0]["name"],EVENT)
        with self.assertRaises(PermissionError):self.p.subscribe(self.args(arguments={"probe_id":"b"*32}))
        self.assertFalse(self.t.calls)
    def test_callback_verification(self):
        self.t.bad_challenge=True
        x=self.p.rpc({"id":1,"method":"events/subscribe","params":self.args()})
        self.assertEqual(x["error"]["code"],-32015)
        self.assertEqual(self.p.status()["active_verified_subscriptions"],0)
    def test_idempotent_refresh_and_restart(self):
        a=self.p.subscribe(self.args());self.now+=30
        b=self.make().subscribe(self.args())
        self.assertEqual(a["id"],b["id"]);self.assertNotEqual(a["refreshBefore"],b["refreshBefore"])
        self.assertEqual(self.make().status()["active_verified_subscriptions"],1)
        with self.assertRaises(PermissionError):self.p.subscribe(self.args(delivery={"mode":"webhook","url":"https://other.example.com/hook","secret":SECRET}))
    def test_explicit_fire_and_accept(self):
        with self.assertRaises(ValueError):self.p.fire()
        s=self.p.subscribe(self.args()); e=self.p.fire()
        self.assertEqual(self.make().deliver()["state"],"ACCEPTED")
        url,body,h=self.t.calls[-1]
        self.assertEqual(json.loads(body)["eventId"],e["event_id"])
        self.assertEqual(h["X-MCP-Subscription-Id"],s["id"])
        self.assertEqual(json.loads(body)["data"],{"probe_id":TAG,"marker":"ACP_EVENTS_R1_OK"})
        self.assertFalse(self.make().deliver()["attempted"])
        self.assertFalse(self.p.status()["chat_ack_verified"])
        with self.assertRaises(ValueError):self.p.fire()
    def test_retry_identity_and_body(self):
        self.p.subscribe(self.args());self.p.fire();self.t.codes=[429,200]
        self.assertEqual(self.p.deliver()["state"],"PENDING"); first=self.t.calls[-1]
        self.assertFalse(self.p.deliver()["attempted"])
        self.now+=5;self.assertEqual(self.make().deliver()["state"],"ACCEPTED");second=self.t.calls[-1]
        self.assertEqual(first[1],second[1]);self.assertEqual(first[2]["webhook-id"],second[2]["webhook-id"])
        self.assertNotEqual(first[2]["webhook-timestamp"],second[2]["webhook-timestamp"])
    def test_revoke(self):
        self.p.subscribe(self.args());self.p.fire();self.p.unsubscribe(self.args())
        self.assertEqual(self.p.status()["active_verified_subscriptions"],0)
        self.assertFalse(self.make().deliver()["attempted"])
        self.assertEqual(self.p.status()["events"][0]["state"],"STOPPED")
    def test_expiration(self):
        self.p.subscribe(self.args(ttlMs=1000));self.p.fire();self.now+=2
        self.assertTrue(self.make().deliver()["expired_or_revoked"])
    def test_nonretryable(self):
        self.p.subscribe(self.args());self.p.fire();self.t.codes=[410]
        self.assertEqual(self.p.deliver()["state"],"STOPPED")
        self.now+=300;self.assertFalse(self.p.deliver()["attempted"])
    def test_ssrf_url_policy(self):
        for u in ["http://example.com","https://user@example.com","https://example.com:8080","https://example.com/#x","https://localhost","https://example.com/\r\nX"]:
            with self.subTest(u=u), self.assertRaises(ValueError):url_parts(u)
        for ip in ["127.0.0.1","10.0.0.1","169.254.169.254","100.64.0.1","::1","::ffff:127.0.0.1","224.0.0.1","192.0.2.1"]:
            self.assertFalse(public_ip(ip),ip)
        self.assertTrue(public_ip("8.8.8.8"))
    def test_secret_validation(self):
        for s in ("bad","whsec_aA==","whsec_!"):
            with self.assertRaises((ValueError,TypeError)):secret_bytes(s)
    @unittest.skipUnless(os.name=="nt","native Windows only")
    def test_dpapi_roundtrip(self):
        p=DPAPI(); enc=p.seal(KEY)
        self.assertNotEqual(enc,KEY); self.assertEqual(p.open(enc),KEY)
if __name__=="__main__":unittest.main()
