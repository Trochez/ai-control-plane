import json,tempfile,sys,unittest,time
from pathlib import Path
from unittest.mock import patch
import bridge

class DagTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);(p/"state").mkdir();(p/"a").mkdir();(p/"b").mkdir()
        self.c={"workers":4,"timeout_seconds":10,"state_dir":str(p/"state"),"workspaces":{"a":str(p/"a"),"b":str(p/"b")},"default_adapter":"pax","adapters":{"pax":{"session_mode":"none","start":[sys.executable,"-c","print('OK')","{prompt}"]}}}
        self.q=bridge.Queue(self.c);self.q.heartbeat()
    def graph(self,nodes,key="dag-test-0001"):
        return self.q.submit_graph(nodes,key)
    def node(self,name,workspace="a",deps=(),**kw):
        return dict(name=name,workspace=workspace,prompt="fixture "+name,depends_on=list(deps),**kw)
    def test_order_and_failure_propagation(self):
        g=self.graph([self.node("a"),self.node("b","b",["a"]),self.node("c","b",["b"])])
        a=self.q.claim();self.assertIsNotNone(a);self.assertIsNone(self.q.claim())
        self.q.finish(a,"FAILED",1,"","fixture")
        self.assertIsNone(self.q.claim())
        self.assertEqual([n["status"] for n in self.q.graph_status(g["graph_id"])["nodes"]],["FAILED","CANCELLED","CANCELLED"])
    def test_success_order_and_restart(self):
        g=self.graph([self.node("a"),self.node("b","b",["a"])])
        a=self.q.claim();self.q.finish(a,"SUCCEEDED",0,"OK","")
        q2=bridge.Queue(self.c);b=q2.claim()
        self.assertEqual(b["id"],g["nodes"][1]["job_id"])
        q2.finish(b,"SUCCEEDED",0,"OK","")
        x=q2.graph_status(g["graph_id"]);self.assertEqual(x["succeeded"],2);self.assertEqual(x["critical_path"]["seconds"],0)
    def test_atomic_invalid_graph_and_idempotency(self):
        for nodes in ([self.node("a",deps=["a"])],[self.node("a",deps=["b"]),self.node("b",deps=["a"])],[self.node("a",deps=["missing"])],[self.node("a",depends_on_jobs=["missing"])]):
            with self.assertRaises(ValueError):self.graph(nodes)
        self.assertEqual(self.q.list(),[])
        nodes=[self.node("a"),self.node("b","b",["a"])]
        g=self.graph(nodes);self.assertEqual(self.graph(list(reversed(nodes)))["graph_id"],g["graph_id"])
        with self.assertRaises(ValueError):self.graph([self.node("x")])
        self.assertEqual(len(self.q.list()),2)
    def test_atomic_mid_submit_rollback(self):
        with patch.object(self.q,"_submit",side_effect=[{"id":"fixture","adapter":"pax"},ValueError("fixture")]):
            with self.assertRaises(ValueError):self.graph([self.node("a"),self.node("b")])
        self.assertEqual(self.q.list(),[])
        with self.q.db() as d:self.assertEqual(d.execute("SELECT count(*) FROM acp_graphs").fetchone()[0],0)
    def test_external_dependency(self):
        j=self.q.submit("a","first","external-dag-job")
        g=self.graph([self.node("b","b",depends_on_jobs=[j["id"]])])
        self.assertEqual(self.q.claim()["id"],j["id"]);self.assertIsNone(self.q.claim())
        self.q.finish(j,"SUCCEEDED",0,"OK","")
        self.assertEqual(self.q.claim()["id"],g["nodes"][0]["job_id"])
    def test_old_worker_refused(self):
        with self.q.db(True) as d:d.execute("DELETE FROM meta WHERE key='scheduler_protocol'")
        with self.assertRaises(ValueError):self.graph([self.node("a")])
    def test_critical_path_depth_tie_break(self):
        g=self.graph([self.node("a_short"),self.node("z_long","b"),self.node("zz_child","b",["z_long"])])
        ids={n["name"]:n["job_id"] for n in g["nodes"]}
        self.assertEqual(self.q.claim()["id"],ids["z_long"])
    def test_priority_and_starvation(self):
        old=self.q.submit("a","old","old-dag-job")
        g=self.graph([self.node("b","b",priority=100)])
        with self.q.db(True) as d:d.execute("UPDATE jobs SET created=? WHERE id=?",(time.time()-1000,old["id"]))
        self.assertEqual(self.q.claim()["id"],old["id"])
        self.q.finish(old,"SUCCEEDED",0,"OK","")
        self.assertEqual(self.q.claim()["id"],g["nodes"][0]["job_id"])
if __name__=="__main__":unittest.main()
