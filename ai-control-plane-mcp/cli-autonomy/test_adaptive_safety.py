import tempfile,sys,unittest,time
from pathlib import Path
from unittest.mock import patch
import bridge,adaptive_safety,adaptive_resources
class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        p=Path(self.t.name);(p/"state").mkdir()
        roots={}
        for n in "abc":
            (p/n).mkdir();roots[n]=str(p/n)
        self.c={"workers":2,"adaptive_scheduler":{"minimum":2,"maximum":None},"state_dir":str(p/"state"),"workspaces":roots,"timeout_seconds":10,"default_adapter":"pax","adapters":{n:{"session_mode":"none","start":[sys.executable,"-c","print(1)","{prompt}"]} for n in ("pax","forge")},"workspace_resources":{"a":[{"key":"db:shared","mode":"exclusive"}],"b":[{"key":"db:shared","mode":"shared"}]}}
        self.q=bridge.Queue(self.c)
        g=1024**3
        self.patch=patch.object(self.q.admission,"observe",side_effect=lambda p:adaptive_resources.Snapshot(16,1,32*g,24*g,100*g,sampled=time.time()))
        self.patch.start();self.addCleanup(self.patch.stop)
    def sub(self,n):
        return self.q.submit(n,"fixture","fixture-lock-"+n)
    def test_shared_resource_skips_conflict_and_releases(self):
        a=self.sub("a");b=self.sub("b");c=self.sub("c")
        j=self.q.claim();self.assertEqual(j["id"],a["id"])
        k=self.q.claim();self.assertEqual(k["id"],c["id"])
        self.assertIsNone(self.q.claim())
        self.q.finish(j,"SUCCEEDED",0,"","")
        self.assertEqual(self.q.claim()["id"],b["id"])
    def test_uncertain_locks_survive_restart(self):
        self.sub("a");b=self.sub("b");a=self.q.claim();self.q.recover()
        self.assertIsNone(self.q.claim())
        self.q.ack("a");self.assertEqual(self.q.claim()["id"],b["id"])
    def test_path_overlap(self):
        p=Path(self.t.name)/"a"
        self.assertTrue(adaptive_safety.overlap("path:"+str(p),"path:"+str(p/"nested")))
        self.assertFalse(adaptive_safety.overlap("path:"+str(p),"path:"+str(p.parent/"b")))
    def test_provider_circuit_no_replay(self):
        a=self.sub("a");j=self.q.claim();self.q.finish(j,"FAILED",1,"","model_cooldown")
        b=self.sub("b");c=self.sub("c")
        self.assertIsNone(self.q.claim())
        with self.q.db(True) as d:d.execute("UPDATE acp_provider_backoff SET until_ts=?",(time.time()-1,))
        probe=self.q.claim();self.assertEqual(probe["id"],b["id"])
        self.assertIsNone(self.q.claim())
        self.q.finish(probe,"SUCCEEDED",0,"OK","")
        self.assertEqual(self.q.claim()["id"],c["id"])
        self.assertEqual(self.q.status(a["id"])["status"],"FAILED")
if __name__=="__main__":unittest.main()
