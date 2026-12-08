import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import bridge
class Resilience(unittest.TestCase):
    def test_future_failure_does_not_kill_worker(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/"w").mkdir();(root/"w2").mkdir()
            a={"session_mode":"none","start":[sys.executable,"-c","print('OK')","{prompt}"]}
            c={"workers":2,"timeout_seconds":10,"state_dir":str(root),"workspaces":{"a":str(root/"w"),"b":str(root/"w2")},"default_adapter":"pax","adapters":{"pax":a}}
            q=bridge.Queue(c);j=q.submit("a","first","resilience-first");k=q.submit("b","second","resilience-second")
            real=bridge.run_job
            def fake(q,row):
                if row["id"]==j["id"]:
                    q.finish(row,"FAILED",1,"","fixture")
                    raise PermissionError("simulated locked temp file")
                real(q,row)
            with patch.object(bridge,"run_job",fake):bridge.worker(c,once=True)
            self.assertEqual(q.status(j["id"])["status"],"FAILED")
            self.assertEqual(q.status(k["id"])["status"],"SUCCEEDED")
            self.assertTrue(q.info()["worker_alive"])
    def test_unfinished_future_requires_recovery(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/"w").mkdir()
            c={"workers":1,"timeout_seconds":10,"state_dir":str(root),"workspaces":{"a":str(root/"w")},"default_adapter":"pax","adapters":{"pax":{"session_mode":"none","start":[sys.executable,"-c","print(1)","{prompt}"]}}}
            q=bridge.Queue(c);j=q.submit("a","first","resilience-uncertain")
            with patch.object(bridge,"run_job",side_effect=RuntimeError("fixture")):bridge.worker(c,once=True)
            self.assertEqual(q.status(j["id"])["status"],"INTERRUPTED")
            self.assertEqual(q.info()["blocked_workspaces"],["a"])
if __name__=="__main__":unittest.main()
