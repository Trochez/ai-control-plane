import sys,tempfile,time,unittest
from pathlib import Path
import bridge,adaptive_safety
class Preference(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        r=Path(self.tmp.name);(r/"state").mkdir();(r/"w").mkdir()
        a={"session_mode":"assigned","start":[sys.executable,"-c","print(1)","{session}","{prompt}"],"resume":[sys.executable,"-c","print(1)","{session}","{prompt}"]}
        self.c={"workers":2,"adaptive_scheduler":{"minimum":2,"maximum":None},"timeout_seconds":10,"state_dir":str(r/"state"),"workspaces":{"w":str(r/"w")},"default_adapter":"pax","preferred_adapter":"forge","adapters":{"pax":a,"forge":a}}
        self.q=bridge.Queue(self.c)
    def test_new_session_prefers_forge(self):
        self.assertEqual(self.q.submit("w","fixture","pref-new-001")["adapter"],"forge")
        self.assertEqual(self.q.info()["preferred_adapter"],"forge")
    def test_circuit_falls_back_then_recovers_without_replay(self):
        with self.q.db(True) as d:adaptive_safety.outcome(d,"forge","fake","FAILED","model_cooldown")
        j=self.q.submit("w","fixture","pref-new-002");self.assertEqual(j["adapter"],"pax")
        with self.q.db(True) as d:d.execute("UPDATE acp_provider_backoff SET until_ts=? WHERE adapter='forge'",(time.time()-1,))
        k=self.q.submit("w","next","pref-new-003");self.assertEqual(k["adapter"],"forge")
        self.assertEqual(self.q.status(j["id"])["adapter"],"pax")
        self.assertEqual(len(self.q.list()),2)
    def test_session_remains_pinned(self):
        with self.q.db(True) as d:adaptive_safety.outcome(d,"forge","fake","FAILED","model_cooldown")
        j=self.q.submit("w","fixture","pref-resume-001")
        with self.q.db(True) as d:
            d.execute("UPDATE jobs SET status='SUCCEEDED' WHERE id=?",(j["id"],))
            d.execute("UPDATE sessions SET native_id='native-pax' WHERE id=?",(j["session"],))
            d.execute("DELETE FROM acp_provider_backoff")
        self.q.adaptive_tick()
        self.assertEqual(self.q.info()["default_adapter"],"forge")
        k=self.q.submit("w","resume","pref-resume-002",session_id=j["session"])
        self.assertEqual(k["adapter"],"pax")
    def test_ordinary_task_failure_does_not_change_preference(self):
        j=self.q.submit("w","fixture","pref-fail-001")
        self.q.future_fallback(j,"unit test assertion")
        self.assertEqual(self.q.info()["default_adapter"],"forge")
        self.q.future_fallback(j,"upstream error: 429")
        self.assertEqual(self.q.info()["default_adapter"],"pax")
        self.assertEqual(self.q.info()["preferred_adapter"],"forge")
    def test_local_selection_overrides_initial_config(self):
        self.q.select("pax")
        self.assertEqual(self.q.info()["preferred_adapter"],"pax")
        self.assertEqual(self.q.submit("w","fixture","pref-local-001")["adapter"],"pax")
    def test_idle_return_does_not_change_running_queue(self):
        with self.q.db(True) as d:adaptive_safety.outcome(d,"forge","fake","FAILED","model_cooldown")
        j=self.q.submit("w","fixture","pref-idle-001")
        with self.q.db(True) as d:d.execute("DELETE FROM acp_provider_backoff")
        self.q.adaptive_tick();self.assertEqual(self.q.info()["default_adapter"],"pax")
        self.q.cancel(j["id"]);self.q.adaptive_tick();self.assertEqual(self.q.info()["default_adapter"],"forge")
if __name__=="__main__":unittest.main()
