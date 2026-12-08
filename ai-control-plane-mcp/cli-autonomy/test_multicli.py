import io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import bridge
from cli_registry import discover

class MultiCLI(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);(p/"workspace").mkdir();(p/"state").mkdir()
        argv=[sys.executable,"-c","import sys; print(sys.argv[1])","{prompt}","{session}"]
        self.c={"enabled":True,"workers":2,"timeout_seconds":10,"state_dir":str(p/"state"),"workspaces":{"test":str(p/"workspace")},"default_adapter":"pax","adapters":{n:{"session_mode":"assigned","start":argv[:],"resume":argv[:]} for n in ("pax","forge")},"legacy_argv":[sys.executable]}
        self.q=bridge.Queue(self.c)
    def submit(self,key="key-multi-001",**kw):return self.q.submit("test","hello",key,**kw)
    def test_hot_switch_persistent(self):
        self.q.select("forge")
        self.assertEqual(bridge.Queue(self.c).info()["default_adapter"],"forge")
        j=self.submit();self.assertEqual(j["adapter"],"forge")
        with self.assertRaises(ValueError):self.q.select("pax")
        self.q.cancel(j["id"]);self.q.select("pax")
        self.assertEqual(j["id"],self.submit()["id"])
        self.assertEqual(self.submit("key-multi-002")["adapter"],"pax")
    def test_old_session_isolation(self):
        a=self.submit();bridge.run_job(self.q,self.q.claim())
        self.q.select("forge")
        with self.assertRaises(ValueError):self.submit("key-multi-002",session_id=a["session"])
        with self.assertRaises(ValueError):self.submit("key-multi-003",adapter="pax")
        b=self.submit("key-multi-004");self.assertNotEqual(a["session"],b["session"])
        bridge.run_job(self.q,self.q.claim());self.q.select("pax")
        c=self.submit("key-multi-005",session_id=a["session"])
        self.assertEqual(c["session"],a["session"])
    def test_missing_executable(self):
        self.q.select("forge")
        self.c["adapters"]["forge"]["start"][0]=str(Path(self.tmp.name)/"absent")
        a=self.submit();self.assertEqual(a["adapter"],"pax")
        self.assertEqual(self.q.info()["default_adapter"],"pax")
    def test_prelaunch_fallback(self):
        self.q.select("forge");a=self.submit()
        original=bridge.subprocess.Popen
        with patch("bridge.subprocess.Popen",side_effect=[OSError("missing"),original([sys.executable,"-c","pass"])]):
            bridge.run_job(self.q,self.q.claim())
        self.assertEqual(self.q.status(a["id"])["adapter"],"pax")
        self.assertEqual(self.q.status(a["id"])["status"],"SUCCEEDED")
        self.assertEqual(self.submit()["id"],a["id"])
    def test_after_launch_no_replay(self):
        self.q.select("forge")
        self.c["adapters"]["forge"]["start"]=[sys.executable,"-c","raise SystemExit(7)","{prompt}","{session}"]
        a=self.submit();bridge.run_job(self.q,self.q.claim())
        self.assertEqual(self.q.status(a["id"])["status"],"FAILED")
        self.assertEqual(self.q.status(a["id"])["adapter"],"forge")
        self.assertEqual(self.q.info()["default_adapter"],"pax")
        self.assertEqual(self.submit("key-multi-002")["adapter"],"pax")
    def test_forge_json(self):
        r={"type":"result","is_error":False,"end_reason":"final_answer","session_id":"one","result":"ok"}
        def parse():return bridge.parse_forge(io.BytesIO(json.dumps(r).encode()),"one")
        self.assertEqual(parse(),("one","ok"))
        for field,value in [("is_error",True),("session_id","wrong"),("end_reason","provider_down")]:
            old=r[field];r[field]=value
            with self.assertRaises(ValueError):parse()
            r[field]=old
    def test_registry_forge(self):
        with patch("cli_registry.executable",side_effect=lambda n,e=None:sys.executable if n=="forge" else None),patch("cli_registry.help_text",return_value="--session-id --resume --output-format --no-publish-to-fleet --mode bypass"):
            discover(self.c)
        self.assertEqual(self.c["adapters"]["forge"]["result_format"],"forge-json")
        self.assertNotIn("--model",self.c["adapters"]["forge"]["start"])
        self.assertIn("--no-publish-to-fleet",self.c["adapters"]["forge"]["start"])
        for kind in ("start","resume"):
            argv=self.c["adapters"]["forge"][kind]
            self.assertEqual(argv.count("--mode"),1)
            self.assertEqual(argv[argv.index("--mode")+1],"bypass")
    def test_pending_registry_reuses_config(self):
        from cli_registry import register
        path=Path(self.tmp.name)/"config.json"
        path.write_text(json.dumps(self.c),encoding="utf-8")
        j=self.submit()
        before=path.read_bytes()
        with patch("cli_registry.discover",side_effect=AssertionError("must not rediscover")):
            register(path)
            with self.assertRaises(ValueError):register(path,forge_path=sys.executable)
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(self.q.status(j["id"])["status"],"QUEUED")
    def test_registry_migrates_existing_forge(self):
        a=self.c["adapters"]["forge"]
        a["result_format"]="forge-json"
        a["start"]=[sys.executable,"run","--session-id","{session}","{prompt}"]
        a["resume"]=[sys.executable,"run","--resume","{session}","{prompt}"]
        pax_before=json.dumps(self.c["adapters"]["pax"],sort_keys=True)
        with patch("cli_registry.executable",side_effect=lambda n,e=None:sys.executable if n=="forge" else None),patch("cli_registry.help_text",return_value="--session-id --resume --output-format --no-publish-to-fleet --mode bypass"):
            discover(self.c)
            first=json.dumps(self.c["adapters"]["forge"],sort_keys=True)
            discover(self.c)
        self.assertEqual(first,json.dumps(self.c["adapters"]["forge"],sort_keys=True))
        self.assertEqual(pax_before,json.dumps(self.c["adapters"]["pax"],sort_keys=True))
        for kind in ("start","resume"):
            argv=self.c["adapters"]["forge"][kind]
            self.assertEqual(argv.count("--mode"),1)
            self.assertEqual(argv[argv.index("--mode")+1],"bypass")
            self.assertNotIn("--model",argv)
            self.assertEqual(argv.count("{session}"),1)
            self.assertEqual(argv.count("{prompt}"),1)

if __name__=="__main__":unittest.main()
