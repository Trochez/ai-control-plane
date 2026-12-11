import unittest,json,sqlite3,tempfile,pathlib,subprocess,sys
from probe import *
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.temp.name)/"audit.sqlite3";self.t=1000.
        self.p=Probe(self.path,lambda:self.t,lambda n:setattr(self,"t",self.t+n))
    def tearDown(self):self.p.close();self.temp.cleanup()
    def rpc(self,m,p=None):
        return self.p.handle({"jsonrpc":"2.0","id":1,"method":m,"params":p or {}})
    def modern(self,m,p=None,declared=True):
        return self.rpc(m,{**(p or {}),"_meta":{PREFIX+"protocolVersion":MODERN,PREFIX+"clientCapabilities":{"extensions":{EXT:{}}} if declared else {}}})
    def legacy(self,ver=LEGACY,caps=None):
        r=self.rpc("initialize",{"protocolVersion":ver,"capabilities":caps or {}})
        self.p.handle({"jsonrpc":"2.0","method":"notifications/initialized"})
        return r["result"]
    def test_discover(self):
        self.assertIn(EXT,self.modern("server/discover")["result"]["capabilities"]["extensions"])
    def test_old(self):
        self.assertEqual(self.legacy(OLD)["protocolVersion"],OLD)
        self.assertEqual(len(self.rpc("tools/list")["result"]["tools"]),3)
    def test_legacy_before_init(self):self.assertIn("error",self.rpc("tools/list"))
    def test_legacy_declaration(self):
        self.assertIn("tasks",self.legacy()["capabilities"])
        self.assertFalse(self.rpc("tools/call",{"name":"capability_report"})["result"]["structuredContent"]["legacy_client_tasks_declared"])
    def test_legacy_required(self):
        self.legacy();self.assertEqual(self.rpc("tools/call",{"name":"async_probe"})["error"]["code"],-32601)
    def test_legacy_success_without_client_receiver_declaration(self):
        self.legacy();r=self.rpc("tools/call",{"name":"async_probe","task":{}})["result"]["task"]
        self.assertEqual(r["status"],"working");q={"taskId":r["taskId"]}
        self.assertEqual(self.rpc("tasks/get",q)["result"]["status"],"working")
        self.assertEqual(self.rpc("tasks/result",q)["result"]["content"][0]["text"],"ACP_NATIVE_ASYNC_PROBE_OK")
        self.assertEqual(self.rpc("tasks/get",q)["result"]["status"],"completed")
    def test_modern_no_declaration(self):
        r=self.modern("tools/call",{"name":"async_probe"},False)["result"]
        self.assertEqual(r["resultType"],"complete");self.assertEqual(len(self.p.tasks),0)
    def test_modern_success(self):
        r=self.modern("tools/call",{"name":"async_probe"})["result"];self.assertEqual(r["resultType"],"task")
        q={"taskId":r["taskId"]}
        self.assertEqual(self.modern("tasks/get",q)["result"]["status"],"working")
        self.t+=15
        s=self.modern("tasks/get",q)["result"];self.assertEqual(s["status"],"completed");self.assertEqual(s["result"]["content"][0]["text"],"ACP_NATIVE_ASYNC_PROBE_OK")
    def test_per_request_gate(self):
        r=self.modern("tools/call",{"name":"async_probe"})["result"]
        self.assertEqual(self.modern("tasks/get",{"taskId":r["taskId"]},False)["error"]["code"],-32021)
    def test_cancel(self):
        r=self.modern("tools/call",{"name":"async_probe"})["result"];q={"taskId":r["taskId"]}
        self.modern("tasks/cancel",q);self.assertEqual(self.modern("tasks/get",q)["result"]["status"],"cancelled")
    def test_unknown(self):self.assertIn("error",self.modern("tasks/get",{"taskId":"unknown"}))
    def test_expiry(self):
        r=self.modern("tools/call",{"name":"async_probe"})["result"];self.t+=601
        self.assertIn("error",self.modern("tasks/get",{"taskId":r["taskId"]}))
    def test_bad_args(self):self.assertIn("error",self.modern("tools/call",{"name":"async_probe","arguments":{"secret":"never"}}))
    def test_no_raw_logging(self):
        self.modern("tools/list",{"private":"NOT_LOGGED"});s=str(self.p.db.execute("SELECT * FROM events").fetchall());self.assertNotIn("NOT_LOGGED",s)
    def test_capacity(self):
        for i in range(LIMIT):self.modern("tools/call",{"name":"async_probe"})
        self.assertIn("error",self.modern("tools/call",{"name":"async_probe"}))
    def test_legacy_only_discover_fallback(self):
        self.p.legacy_only=True
        self.assertEqual(self.modern("server/discover")["error"]["code"],-32601)
        self.assertEqual(self.legacy()["protocolVersion"],LEGACY)
        self.assertEqual(self.rpc("tools/list")["result"]["tools"][1]["execution"]["taskSupport"],"required")
    def test_legacy_only_reject_modern(self):
        self.p.legacy_only=True
        self.assertEqual(self.modern("tools/call",{"name":"capability_report"})["error"]["code"],-32022)
    def test_legacy_only_augmented_task(self):
        self.p.legacy_only=True
        self.legacy()
        task=self.rpc("tools/call",{"name":"async_probe","task":{}})["result"]["task"]
        self.assertEqual(self.rpc("tasks/result",{"taskId":task["taskId"]})["result"]["content"][0]["text"],"ACP_NATIVE_ASYNC_PROBE_OK")
    def test_repeat_initialize_requires_notification(self):
        self.p.legacy_only=True
        self.legacy()
        self.assertIn("result",self.rpc("initialize",{"protocolVersion":LEGACY,"capabilities":{}}))
        self.assertIn("error",self.rpc("tools/list"))
        self.p.handle({"jsonrpc":"2.0","method":"notifications/initialized"})
        self.assertIn("result",self.rpc("tools/list"))
    def test_reinitialize_preserves_synthetic_task(self):
        self.p.legacy_only=True
        self.legacy()
        task=self.rpc("tools/call",{"name":"async_probe","task":{}})["result"]["task"]
        self.legacy()
        self.assertEqual(self.rpc("tasks/result",{"taskId":task["taskId"]})["result"]["content"][0]["text"],"ACP_NATIVE_ASYNC_PROBE_OK")
    def test_reinitialize_conflicting_version_rejected(self):
        self.p.legacy_only=True
        self.legacy()
        self.assertEqual(self.rpc("initialize",{"protocolVersion":OLD})["error"]["code"],-32600)
        self.assertEqual(self.p.legacy,LEGACY)
    def test_poll_baseline(self):
        r=self.modern("tools/call",{"name":"poll_probe_start","arguments":{"case":"P01"}})["result"]["structuredContent"]
        self.assertEqual(r["state"],"PENDING")
        q={"name":"poll_probe_wait","arguments":{"run_id":r["run_id"]}}
        s=self.modern("tools/call",q)["result"]["structuredContent"]
        self.assertEqual(s["elapsed_seconds"],10);self.assertEqual(s["state"],"PENDING")
        s=self.modern("tools/call",q)["result"]["structuredContent"]
        self.assertEqual(s["elapsed_seconds"],15);self.assertEqual(s["result"],"ACP_POLL_PROBE_OK")
        self.assertEqual(s["poll_calls"],2)
    def test_poll_idempotent_active(self):
        q={"name":"poll_probe_start","arguments":{"case":"P02"}}
        a=self.modern("tools/call",q)["result"]["structuredContent"]
        b=self.modern("tools/call",q)["result"]["structuredContent"]
        self.assertEqual(a["run_id"],b["run_id"])
        self.assertIn("error",self.modern("tools/call",{"name":"poll_probe_start","arguments":{"case":"P03"}}))
    def test_poll_invalid(self):
        self.assertIn("error",self.modern("tools/call",{"name":"poll_probe_start","arguments":{"case":"P07"}}))
        self.assertIn("error",self.modern("tools/call",{"name":"poll_probe_wait","arguments":{"run_id":"unknown"}}))
    def test_poll_all_fixed_durations(self):
        for case,duration in POLL_DURATIONS.items():
            r=self.modern("tools/call",{"name":"poll_probe_start","arguments":{"case":case}})["result"]["structuredContent"]
            self.t+=duration
            s=self.modern("tools/call",{"name":"poll_probe_wait","arguments":{"run_id":r["run_id"]}})["result"]["structuredContent"]
            self.assertEqual(s["duration_seconds"],duration);self.assertEqual(s["state"],"COMPLETE")
    def test_poll_audit_no_raw_id(self):
        r=self.modern("tools/call",{"name":"poll_probe_start","arguments":{"case":"P01"}})["result"]["structuredContent"]
        self.assertNotIn(r["run_id"],str(self.p.db.execute("SELECT * FROM events").fetchall()))
    def test_real_stdio(self):
        request={"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{PREFIX+"protocolVersion":MODERN,PREFIX+"clientCapabilities":{"extensions":{EXT:{}}}}}}
        p=subprocess.run([sys.executable,"-B",str(pathlib.Path(__file__).with_name("probe.py")),"--audit",str(self.path)],input=json.dumps(request)+"\n",text=True,capture_output=True,timeout=5,check=True)
        self.assertEqual(json.loads(p.stdout)["result"]["resultType"],"complete")
if __name__=="__main__":unittest.main()
