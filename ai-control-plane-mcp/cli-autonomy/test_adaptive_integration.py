import tempfile, unittest, sys, time, threading
from pathlib import Path
from unittest.mock import patch
import bridge, adaptive_schema, adaptive_resources

class AdaptiveIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.state=self.root/"state";self.state.mkdir()
        self.workspaces={}
        for i in range(8):
            p=self.root/f"w{i}";p.mkdir();self.workspaces[f"w{i}"]=str(p)
        self.c={"workers":2,"adaptive_scheduler":{"minimum":2,"maximum":None,"up_cooldown":0,"down_cooldown":0},"state_dir":str(self.state),"timeout_seconds":10,"default_adapter":"pax","adapters":{"pax":{"session_mode":"none","start":[sys.executable,"-c","import time; time.sleep(3); print('OK')","{prompt}"]}},"workspaces":self.workspaces,"workload_profiles":{k:"llm" for k in self.workspaces}}
    def queue(self,n=6):
        q=bridge.Queue(self.c)
        jobs=[q.submit(f"w{i}","fixture",f"adaptive-fixture-{i}") for i in range(n)]
        return q,jobs
    def snapshot(self,pressure=False):
        g=1024**3
        return adaptive_resources.Snapshot(16,95 if pressure else 3,32*g,1*g if pressure else 24*g,100*g,sampled=time.time())
    def test_real_subprocesses_over_four(self):
        q,jobs=self.queue(); errors=[]
        def runner():
            try:bridge.worker(self.c,once=True)
            except BaseException as e:errors.append(e)
        # Real child processes and queue, deterministic synthetic host metrics.
        with patch.object(bridge.adaptive_admission,"os_snapshot",side_effect=lambda p:self.snapshot()):
            thread=threading.Thread(target=runner);thread.start()
            peak=0
            try:
                while thread.is_alive():
                    peak=max(peak,q.info()["running"])
                    time.sleep(.05)
            finally:thread.join(20)
        self.assertFalse(errors,errors);self.assertGreaterEqual(peak,6)
        self.assertEqual([q.status(j["id"])["status"] for j in jobs],["SUCCEEDED"]*6)
        with q.db() as d:self.assertEqual(adaptive_schema.active_reservations(d)["count"],0)
        self.assertIsNone(q.info()["max_workers"]);print("REAL_SUBPROCESS_PEAK",peak)
    def test_pressure_and_missing_metrics(self):
        q,jobs=self.queue(1)
        with patch.object(q.admission,"observe",return_value=self.snapshot(True)):
            self.assertIsNone(q.claim())
        with patch.object(q.admission,"observe",return_value=None):self.assertIsNone(q.claim())
        stale=self.snapshot()
        from dataclasses import replace
        with patch.object(q.admission,"observe",return_value=replace(stale,sampled=time.time()-30)):
            self.assertIsNone(q.claim())
        self.assertEqual(q.status(jobs[0]["id"])["status"],"QUEUED")
    def test_idle_low_memory_opt_in(self):
        g=1024**3
        self.c["adaptive_scheduler"]["low_memory_workspaces"]=["w0","w1"]
        self.c["workload_profiles"]={}
        q,jobs=self.queue(2)
        def sample(available,cpu=3):
            return adaptive_resources.Snapshot(16,cpu,16*g,int(available*g),100*g,sampled=time.time())
        for snap in (sample(3.9),sample(4.1),sample(4.5,99)):
            with patch.object(q.admission,"observe",return_value=snap):self.assertIsNone(q.claim())
        with patch.object(q.admission,"observe",side_effect=lambda p:sample(4.5)):
            first=q.claim();self.assertEqual(first["id"],jobs[0]["id"])
            self.assertIsNone(q.claim())
            q.finish(first,"SUCCEEDED",0,"OK","")
            self.assertEqual(q.claim()["id"],jobs[1]["id"])
        self.assertIsNone(q.policy.maximum)
    def test_low_memory_default_and_scope(self):
        g=1024**3
        self.c["adaptive_scheduler"]["low_memory_workspaces"]=["w1"]
        self.c["workload_profiles"]={}
        q,jobs=self.queue(1)
        snap=adaptive_resources.Snapshot(16,3,16*g,int(4.5*g),100*g,sampled=time.time())
        with patch.object(q.admission,"observe",return_value=snap):self.assertIsNone(q.claim())
        from adaptive_policy import parse_adaptive_policy,PolicyError
        self.c["adaptive_scheduler"]["low_memory_workspaces"]=["not-configured"]
        with self.assertRaises(PolicyError):parse_adaptive_policy(self.c)
    def test_reservation_and_workspace_serialization(self):
        q,jobs=self.queue(1)
        other=q.submit("w0","second","adaptive-other")
        with patch.object(q.admission,"observe",side_effect=lambda p:self.snapshot()):
            j=q.claim();self.assertIsNotNone(j);self.assertIsNone(q.claim())
        with q.db() as d:self.assertEqual(adaptive_schema.active_reservations(d)["count"],1)
        q.finish(j,"SUCCEEDED",0,"OK","")
        with q.db() as d:self.assertEqual(adaptive_schema.active_reservations(d)["count"],0)
        with patch.object(q.admission,"observe",side_effect=lambda p:self.snapshot()):
            self.assertEqual(q.claim()["id"],other["id"])
    def test_fixed_legacy_above_four(self):
        self.c.pop("adaptive_scheduler");self.c["workers"]=6
        q,jobs=self.queue(7)
        self.assertEqual(sum(q.claim() is not None for _ in range(7)),6)
    def test_restart_reservation_retained_until_ack(self):
        q,jobs=self.queue(1)
        with patch.object(q.admission,"observe",side_effect=lambda p:self.snapshot()):j=q.claim()
        q2=bridge.Queue(self.c);q2.recover()
        self.assertEqual(q2.status(j["id"])["status"],"INTERRUPTED")
        with q2.db() as d:self.assertEqual(adaptive_schema.active_reservations(d)["count"],1)
        # Synthetic DB only; production acknowledgment remains interactive.
        q2.ack("w0")
        with q2.db() as d:self.assertEqual(adaptive_schema.active_reservations(d)["count"],0)
    def test_hot_reload_invalid_then_valid(self):
        import json
        path=self.root/"config.json"; self.c["_config_path"]=str(path);self.c["enabled"]=True
        q,jobs=self.queue(1)
        path.write_text("{",encoding="utf-8"); q.refresh_policy()
        self.assertIsNotNone(q.policy_error);self.assertIsNone(q.claim())
        new=dict(self.c,adaptive_scheduler={"minimum":2,"maximum":None,"ram_percent":70})
        path.write_text(json.dumps(new),encoding="utf-8");q.last_reload=0;q.refresh_policy()
        self.assertIsNone(q.policy_error);self.assertEqual(q.policy.ram_percent,70)
        with patch.object(q.admission,"observe",side_effect=lambda p:self.snapshot()):self.assertIsNotNone(q.claim())
    def test_reload_preserves_active_config_and_rejects_drift(self):
        import json
        path=self.root/"config.json";self.c["_config_path"]=str(path);self.c["enabled"]=True
        q,jobs=self.queue(2);old=q.c
        with patch.object(q.admission,"observe",return_value=self.snapshot()):j=q.claim()
        self.assertEqual(q.status(j["id"])["status"],"RUNNING")
        path.write_text("[]");q.refresh_policy()
        self.assertIsNotNone(q.policy_error);self.assertIsNone(q.claim())
        q.last_reload=0
        changed=dict(self.c,timeout_seconds=20)
        path.write_text(json.dumps(changed));q.refresh_policy()
        self.assertIsNotNone(q.policy_error);self.assertIsNone(q.claim());self.assertIs(q.c,old)
        changed=dict(self.c,reserve_ram=123456789,adaptive_scheduler={"minimum":2,"maximum":None,"ram_percent":71})
        path.write_text(json.dumps(changed));q.last_reload=0;q.refresh_policy()
        self.assertIsNone(q.policy_error);self.assertEqual(q.policy.reserve_ram,123456789)
        self.assertEqual(q.admission.policy,q.policy);self.assertIsNot(q.c,old)
        self.assertEqual(old["adaptive_scheduler"]["minimum"],2)
        self.assertEqual(q.status(j["id"])["status"],"RUNNING")
        q.finish(j,"SUCCEEDED",0,"OK","")
    def test_legacy_migration_idempotent(self):
        q,jobs=self.queue(1);q2=bridge.Queue(self.c)
        self.assertEqual(q2.status(jobs[0]["id"])["status"],"QUEUED")
        with q2.db() as d:self.assertEqual(adaptive_schema.get_schema_version(d),8)
if __name__=="__main__":unittest.main()
