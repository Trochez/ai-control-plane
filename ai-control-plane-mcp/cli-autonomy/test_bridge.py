import io,json,sys,tempfile,unittest
from pathlib import Path
from bridge import Queue,render,parse_jsonl,run_job,dispatch,TOOLS,load
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        p=Path(self.t.name); (p/"w").mkdir(); (p/"w2").mkdir(); (p/"state").mkdir()
        self.c={"enabled":True,"workers":2,"timeout_seconds":10,"state_dir":str(p/"state"),"workspaces":{"a":str(p/"w"),"b":str(p/"w2")},"default_adapter":"pax","adapters":{"pax":{"session_mode":"assigned","start":[sys.executable,"-c","import sys; print(sys.argv[1])","{prompt}","{session}"],"resume":[sys.executable,"-c","import sys; print(sys.argv[1])","{prompt}","{session}"]},"codex":{"session_mode":"jsonl","start":[sys.executable,"{prompt}"],"resume":[sys.executable,"{session}","{prompt}"]}},"legacy_argv":[sys.executable]}
        self.q=Queue(self.c)
    def submit(self,key="unique-0001",**kw): return self.q.submit("a","hello",key,**kw)
    def test_idempotency(self):
        a=self.submit(); self.assertEqual(a,self.submit())
        with self.assertRaises(ValueError): self.q.submit("a","different","unique-0001")
    def test_policy(self):
        with self.assertRaises(ValueError): self.q.submit("missing","hello","unique-0001")
        with self.assertRaises(ValueError): self.submit(adapter="missing")
    def test_real_subprocess_and_resume(self):
        a=self.submit(); j=self.q.claim(); run_job(self.q,j)
        self.assertEqual(self.q.status(a["id"],True)["answer"].strip(),"hello")
        b=self.submit("unique-0002",session_id=a["session"]); j=self.q.claim()
        self.assertEqual(j["native_id"],a["session"]); run_job(self.q,j); self.assertEqual(self.q.status(b["id"])["status"],"SUCCEEDED")
    def test_concurrency(self):
        a=self.submit(); self.submit("unique-0002"); b=self.q.submit("b","hi","unique-0003")
        self.assertEqual(self.q.claim()["id"],a["id"]); self.assertEqual(self.q.claim()["id"],b["id"]); self.assertIsNone(self.q.claim())
    def test_recovery(self):
        a=self.submit(); self.q.claim(); self.q.recover(); self.assertEqual(self.q.status(a["id"])["status"],"INTERRUPTED")
        self.submit("unique-0002"); self.assertIsNone(self.q.claim()); self.q.ack("a"); self.assertIsNotNone(self.q.claim())
    def test_cancel(self):
        a=self.submit(); self.assertEqual(self.q.cancel(a["id"])["status"],"CANCELLED")
    def test_jsonl(self):
        s=b'{"type":"thread.started","thread_id":"abc"}\n{"type":"item.completed","item":{"type":"agent_message","text":"ok"}}\n{"type":"turn.completed"}\n'
        self.assertEqual(parse_jsonl(io.BytesIO(s)),("abc","ok"))
        with self.assertRaises(ValueError): parse_jsonl(io.BytesIO(s),"other")
        with self.assertRaises(ValueError): parse_jsonl(io.BytesIO(b'{"type":"thread.started","thread_id":"abc"}\n'))
    def test_model_agnostic(self):
        self.assertEqual(render(self.c["adapters"]["codex"],{"prompt":"hi","session":"one","native_id":"abc"}),[sys.executable,"abc","hi"])
    def test_proxy(self):
        class L:
            def call(self,r): return {"result":{"tools":[{"name":"legacy"+str(i)} for i in range(24)]}}
        self.assertEqual(len(dispatch(self.q,L(),{"method":"tools/list","id":1})["result"]["tools"]),30)
        self.assertEqual(len(TOOLS),6)
    def test_local_config(self):
        p=Path(self.t.name)/"config.json"; p.write_text(json.dumps(self.c)); self.assertEqual(load(p)["default_adapter"],"pax")
        self.c["state_dir"]=self.c["workspaces"]["a"]; p.write_text(json.dumps(self.c))
        with self.assertRaises(ValueError): load(p)
if __name__=="__main__": unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout,verbosity=2))
