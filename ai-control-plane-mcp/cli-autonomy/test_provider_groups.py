import sys,tempfile,unittest
from pathlib import Path
import bridge,provider_groups

class ProviderGroups(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(t.cleanup)
        p=Path(t.name);(p/"state").mkdir()
        w={}
        for k in ("a","b","c"):
            (p/k).mkdir();w[k]=str(p/k)
        cli={"session_mode":"none","start":[sys.executable,"-c","print('OK')","{prompt}"]}
        self.c={"workers":3,"timeout_seconds":20,"state_dir":str(p/"state"),"workspaces":w,
                "default_adapter":"pax","preferred_adapter":"pax","adapters":{"pax":cli,"forge":cli,"other":cli},
                "provider_groups":{"shared":{"limit":1,"adapters":["pax","forge"]}}}
        self.q=bridge.Queue(self.c)
    def test_group_policy_strict(self):
        for groups in ([],{"x":{"limit":True,"adapters":["pax"]}},{"x":{"limit":1,"adapters":["unknown"]}},{"x":{"limit":1,"adapters":["pax","pax"]}},{"x":{"limit":1,"adapters":["pax"]},"y":{"limit":2,"adapters":["pax"]}}):
            with self.assertRaises(ValueError):provider_groups.parse(dict(self.c,provider_groups=groups))
    def test_shared_group_and_unclassified(self):
        a=self.q.submit("a","one","group-test-01");b=self.q.submit("b","two","group-test-02")
        with self.q.db(True) as d:
            d.execute("UPDATE jobs SET adapter='forge' WHERE id=?",(b["id"],))
            d.execute("UPDATE sessions SET adapter='forge' WHERE id=?",(b["session"],))
        first=self.q.claim();self.assertEqual(first["id"],a["id"])
        self.assertIsNone(self.q.claim())
        info=self.q.info()["provider_groups"]
        self.assertEqual(info["groups"][0]["occupied"],1)
        self.assertEqual(info["unclassified_adapters"],["other"])
        self.q.finish(first,"SUCCEEDED",0,"OK","")
        self.assertEqual(self.q.claim()["id"],b["id"])
    def test_unresolved_exit_retains_capacity(self):
        a=self.q.submit("a","one","group-test-03")
        b=self.q.submit("b","two","group-test-04")
        j=self.q.claim();self.q.finish(j,"INTERRUPTED",None,"","uncertain")
        self.assertIsNone(self.q.claim())
        self.q.ack("a")
        self.assertEqual(self.q.claim()["id"],b["id"])
    def test_fallback_excludes_own_slot(self):
        a=self.q.submit("a","one","group-test-05")
        j=self.q.claim()
        result=self.q.launch_fallback(j,["pax"])
        self.assertEqual(result["adapter"],"forge")
        self.assertEqual(self.q.info()["provider_groups"]["groups"][0]["occupied"],1)
if __name__=="__main__":unittest.main()
