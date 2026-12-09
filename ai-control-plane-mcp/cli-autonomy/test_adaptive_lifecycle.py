import sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import bridge,adaptive_resources,adaptive_schema
class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);(p/"state").mkdir();(p/"a").mkdir();(p/"b").mkdir()
        self.c={"workers":2,"adaptive_scheduler":{"minimum":2,"maximum":None},"state_dir":str(p/"state"),"workspaces":{"a":str(p/"a"),"b":str(p/"b")},"timeout_seconds":10,"default_adapter":"pax","adapters":{"pax":{"session_mode":"none","start":[sys.executable,"-c","print('OK')","{prompt}"]}}}
        self.q=bridge.Queue(self.c)
        g=1024**3
        p=patch.object(self.q.admission,"observe",side_effect=lambda x:adaptive_resources.Snapshot(16,2,32*g,24*g,100*g,sampled=time.time()))
        p.start();self.addCleanup(p.stop)
    def sub(self,k="a"):return self.q.submit(k,"fixture","life-fixture-"+k)
    def ready(self):
        with self.q.db(True) as d:d.execute("UPDATE acp_job_lifecycle SET not_before=0")
    def test_prelaunch_retry_same_job_and_reservation(self):
        j=self.sub();a=self.q.claim(durable=True);self.q.recover()
        self.assertEqual(self.q.status(j["id"])["status"],"QUEUED")
        self.assertIsNone(self.q.claim(durable=True))
        self.ready();a=self.q.claim(durable=True);self.assertEqual(a["id"],j["id"])
        bridge.run_job(self.q,a)
        x=self.q.status(j["id"],True);self.assertEqual(x["status"],"SUCCEEDED")
        self.assertEqual(x["lifecycle"]["attempts"],1);self.assertEqual(x["lifecycle"]["phase"],"SUCCEEDED")
        self.assertEqual(len(self.q.list()),1)
        with self.q.db() as d:self.assertEqual(adaptive_schema.active_reservations(d)["count"],0)
    def test_ambiguous_launch_not_retried(self):
        j=self.sub();a=self.q.claim(durable=True);self.q.mark_launching(a);self.q.recover()
        x=self.q.status(j["id"]);self.assertEqual(x["status"],"INTERRUPTED")
        self.assertEqual(self.q.info()["blocked_workspaces"],["a"])
        self.assertIsNone(self.q.claim())
    def test_retries_are_bounded(self):
        j=self.sub()
        for i in range(4):
            self.assertIsNotNone(self.q.claim(durable=True));self.q.recover();self.ready()
        x=self.q.status(j["id"]);self.assertEqual(x["status"],"INTERRUPTED")
        self.assertEqual(x["lifecycle"]["attempts"],3)
    def test_terminal_is_immutable(self):
        j=self.sub();a=self.q.claim(durable=True);self.q.finish(a,"SUCCEEDED",0,"OK","")
        self.q.finish(a,"INTERRUPTED",None,"","late error")
        x=self.q.status(j["id"]);self.assertEqual(x["status"],"SUCCEEDED")
        self.assertEqual(x["lifecycle"]["phase"],"SUCCEEDED")
    def test_checkpoint_evidence_persisted_idempotently(self):
        j=self.sub();a=self.q.claim(durable=True);self.q.mark_launching(a)
        self.q.mark_launched(a,123,None)
        self.q.watchdog_report(a,123,time.time(),"RUNNING",time.time(),1,0,None,[(1,"artifact_observed","a"*64,"b"*64)])
        self.q.watchdog_report(a,123,time.time(),"RUNNING",time.time(),1,0,None,[(1,"artifact_observed","a"*64,"b"*64)])
        x=self.q.status(j["id"])["lifecycle"];self.assertEqual(x["checkpoint_count"],1);self.assertEqual(x["checkpoints"][0]["artifact_hash"],"b"*64)
        self.assertIsNone(x["metrics"])
    def test_identity_heartbeat(self):
        self.q.heartbeat();x=self.q.info()["worker_identity"]
        self.assertEqual(x["version"],bridge.VERSION);self.assertGreater(x["pid"],0);self.assertIsNotNone(x["born"])
if __name__=="__main__":unittest.main()
