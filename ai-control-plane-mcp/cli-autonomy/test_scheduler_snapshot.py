import sys,tempfile,unittest
from pathlib import Path
import bridge
class Snapshot(unittest.TestCase):
    def test_read_only_state(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            r=Path(tmp)
            for n in ("state","a","b"):(r/n).mkdir()
            c={"workers":2,"timeout_seconds":30,"state_dir":str(r/"state"),"workspaces":{"a":str(r/"a"),"b":str(r/"b")},"default_adapter":"fixture","adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c","print(1)","{prompt}"]}}}
            q=bridge.Queue(c);q.heartbeat()
            j=q.submit("a","fixture","snap-fixture-001")
            k=q.submit("a","fixture2","snap-fixture-002")
            g=q.submit_graph([{"name":"x","workspace":"b","prompt":"x","depends_on_jobs":[j["id"]]}],"snap-graph-001")
            q.claim(durable=True)
            import inactivity_watchdog as wd
            with q.db(True) as d:wd.persist(d,j["id"],{"kind":"REPEATED_TOOL_FAILURE","count":4,"signature":"a"*64,"observed":1.0})
            before=q.list();s=q.scheduler_snapshot()
            self.assertEqual(s["running"],1);self.assertEqual(s["pending"],2)
            rows={x["id"]:x for x in s["jobs"]}
            self.assertEqual(rows[j["id"]]["watchdog_diagnostic"]["count"],4)
            self.assertEqual(q.status(j["id"])["watchdog_diagnostic"]["kind"],"REPEATED_TOOL_FAILURE")
            self.assertIn("workspace_busy",rows[k["id"]]["queue_reasons"])
            self.assertIn("dependencies_not_succeeded",rows[g["nodes"][0]["job_id"]]["queue_reasons"])
            self.assertEqual(q.list(),before);self.assertEqual(len(q.scheduler_snapshot("b")["jobs"]),1)
            with self.assertRaises(ValueError):q.scheduler_snapshot("unknown")
            self.assertNotIn("prompt",str(s))
if __name__=="__main__":unittest.main()
