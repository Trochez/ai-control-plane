import sys,tempfile,unittest,json
from pathlib import Path
import bridge,progress_plan

class PlanTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(t.cleanup)
        p=Path(t.name);(p/"state").mkdir();(p/"w").mkdir()
        self.c={"workers":1,"timeout_seconds":20,"state_dir":str(p/"state"),"workspaces":{"w":str(p/"w")},"default_adapter":"fixture",
                "adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c",
                "import sys,os;assert sys.argv[1].startswith('original');assert 'ACP optional progress telemetry' in sys.argv[1];sys.path.insert(0,os.path.dirname(os.environ['ACP_PROGRESS_REPORTER']));from acp_unit_progress import report;report(0,3,'planned_tasks','planning');report(3,3,'planned_tasks','done');print('EXACT_OK')","{prompt}"]}}}
        self.q=bridge.Queue(self.c)
    def test_default_unchanged_and_opt_in_gate(self):
        j=self.q.submit("w","original","plan-test-001")
        with self.q.db() as d:
            self.assertFalse(progress_plan.active(d,j["id"]))
        with self.assertRaisesRegex(ValueError,"compatible worker"):
            self.q.submit("w","original","plan-test-002",progress_plan_enabled=True)
        self.assertEqual(len(self.q.list()),1)
    def test_explicit_reporting_preserves_original_and_idempotency(self):
        self.q.heartbeat()
        j=self.q.submit("w","original","plan-test-003",progress_plan_enabled=True)
        self.assertEqual(j,self.q.submit("w","original","plan-test-003",progress_plan_enabled=True))
        with self.assertRaises(ValueError):self.q.submit("w","original","plan-test-003",progress_plan_enabled=False)
        with self.q.db() as d:
            self.assertEqual(d.execute("SELECT prompt FROM jobs WHERE id=?",(j["id"],)).fetchone()[0],"original")
            self.assertTrue(progress_plan.active(d,j["id"]))
        bridge.worker(self.c,once=True)
        r=self.q.status(j["id"],True)
        self.assertEqual((r["status"],r["answer"].strip()),("SUCCEEDED","EXACT_OK"))
        self.assertEqual((r["reported_units"]["completed"],r["reported_units"]["total"]),(3,3))
        self.assertEqual(r["watchdog"]["steps"],0)
        self.assertEqual(r["progress_plan"],"reported-plan-v1")
    def test_local_default_and_override(self):
        self.c["progress_plan_workspaces"]=["w"]
        self.q.heartbeat()
        a=self.q.submit("w","original","plan-test-004")
        b=self.q.submit("w","original","plan-test-005",progress_plan_enabled=False)
        with self.q.db() as d:
            self.assertTrue(progress_plan.active(d,a["id"]))
            self.assertFalse(progress_plan.active(d,b["id"]))
        self.c["progress_plan_workspaces"]=[]
        self.assertEqual(a,self.q.submit("w","original","plan-test-004"))
    def test_actual_command_examples_and_unchanged_no_opt_in(self):
        j={"prompt":"exact","id":"test"}
        self.assertIs(progress_plan.instrument(j,False),j)
        rendered=progress_plan.instrument(j,True)["prompt"]
        self.assertTrue(rendered.startswith("exact"))
        self.assertIn("acp_unit_progress.py",rendered)
        self.assertIn("--completed K --total N",rendered)
        self.assertIn("If local command execution is permitted",rendered)
        self.assertEqual(j["prompt"],"exact")
    def test_invalid_configuration_and_flag(self):
        for value in (True,["missing"],["w","w"],"w"):
            with self.assertRaises(ValueError):progress_plan.workspaces(dict(self.c,progress_plan_workspaces=value))
        with self.assertRaises(ValueError):self.q.submit("w","original","plan-test-006",progress_plan_enabled="yes")
if __name__=="__main__":unittest.main()
