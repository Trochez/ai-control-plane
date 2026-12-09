import sys,tempfile,time,threading,unittest
from pathlib import Path
import bridge,adaptive_schema
class StopTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup)
        r=Path(self.tmp.name)
        for n in ("state","a","b"):(r/n).mkdir()
        self.c={"workers":2,"timeout_seconds":30,"state_dir":str(r/"state"),"workspaces":{"a":str(r/"a"),"b":str(r/"b")},"default_adapter":"fixture","adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c","import sys,time; time.sleep(float(sys.argv[1]));print('OK')","{prompt}"]}}}
        self.q=bridge.Queue(self.c)
    def test_reject_nonrunning_and_wrong_workspace(self):
        self.q.heartbeat()
        j=self.q.submit("a","1","stop-test-001")
        with self.assertRaises(ValueError):self.q.request_stop(j["id"],"a","fixture")
        with self.assertRaises(ValueError):self.q.request_stop(j["id"],"b","fixture")
        with self.assertRaises(ValueError):self.q.request_stop("unknown","a","fixture")
    def test_real_stop_does_not_terminate_other_job(self):
        j=self.q.submit("a","18","stop-test-002")
        k=self.q.submit("b","1","stop-test-003")
        errors=[]
        def worker():
            try:bridge.worker(self.c,once=True)
            except BaseException as e:errors.append(e)
        t=threading.Thread(target=worker);t.start()
        try:
            deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                x=self.q.status(j["id"])
                if x.get("lifecycle",{}).get("phase")=="LAUNCHED":break
                time.sleep(.05)
            else:self.fail("Fixture never launched")
            with self.assertRaises(ValueError):self.q.request_stop(j["id"],"b","wrong scope")
            req=self.q.request_stop(j["id"],"a","test explicit scoped stop")
            self.assertEqual(req["state"],"REQUESTED")
            req2=self.q.request_stop(j["id"],"a","duplicate")
            self.assertEqual(req,req2)
            t.join(12)
            self.assertFalse(t.is_alive(),"worker did not finish after stop")
            self.assertFalse(errors,errors)
            x=self.q.status(j["id"],True)
            self.assertEqual(x["status"],"INTERRUPTED")
            self.assertEqual(x["stop_request"]["state"],"APPLIED")
            self.assertIn("a",self.q.info()["blocked_workspaces"])
            self.assertEqual(self.q.status(k["id"])["status"],"SUCCEEDED")
            self.assertTrue(self.q.info()["worker_alive"])
        finally:
            t.join(25)
if __name__=="__main__":unittest.main()
