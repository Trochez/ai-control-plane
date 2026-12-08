import os,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import bridge,acp_unit_progress as progress

class UnitProgress(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup)
        r=Path(self.tmp.name);(r/"state").mkdir();(r/"w").mkdir()
        self.root=r
        self.c={"workers":1,"timeout_seconds":30,"state_dir":str(r/"state"),"workspaces":{"w":str(r/"w")},"default_adapter":"fixture","adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c","import os,sys,time;sys.path.insert(0,os.path.dirname(os.environ['ACP_PROGRESS_REPORTER']));from acp_unit_progress import report;report(0,4,'items','setup');[(time.sleep(1.15),report(i,4,'items','work')) for i in range(1,5)];print('OK')","{prompt}"]}}}
        self.q=bridge.Queue(self.c)
    def test_contract_rejects_invalid_and_nonmonotonic(self):
        j=self.q.submit("w","fixture","unit-test-0001")["id"]
        r=dict(job_id=j,completed=0,total=10,unit="rows",phase="setup")
        with self.q.db(True) as d:
            self.assertTrue(progress.observe(d,j,r,100))
            self.assertFalse(progress.observe(d,j,dict(r,completed=True),101))
            self.assertFalse(progress.observe(d,j,dict(r,job_id="other"),101))
            self.assertTrue(progress.observe(d,j,dict(r,completed=2),102))
            self.assertFalse(progress.observe(d,j,dict(r,completed=1),103))
            self.assertFalse(progress.observe(d,j,dict(r,total=20,completed=3),103))
            self.assertFalse(progress.observe(d,j,dict(r,completed=3,unit="files"),103))
            self.assertTrue(progress.observe(d,j,dict(r,completed=4),104))
            self.assertTrue(progress.observe(d,j,dict(r,completed=6),106))
            self.assertEqual(__import__("json").loads(progress.details(d,j)["samples"]),[[2,2],[2,2],[2,2]])
    def test_bounded_job_scoped_file(self):
        p=self.root/"progress.json"
        with patch.dict(os.environ,ACP_PROGRESS_FILE=str(p),ACP_JOB_ID="job-one"):
            progress.report(2,5,"rows","work")
        self.assertEqual(progress.read(p,"job-one")["completed"],2)
        self.assertIsNone(progress.read(p,"job-two"))
        p.write_text("x"*5000)
        self.assertIsNone(progress.read(p,"job-one"))
    def test_actual_worker_unit_progress(self):
        j=self.q.submit("w","fixture","unit-test-0002")
        bridge.worker(self.c,once=True)
        r=self.q.status(j["id"],True)
        self.assertEqual(r["status"],"SUCCEEDED")
        self.assertEqual(r["reported_units"]["completed"],4)
        self.assertEqual(r["reported_units"]["total"],4)
        self.assertEqual(r["watchdog"]["steps"],0)
        import json
        self.assertGreaterEqual(len(json.loads(r["reported_units"]["samples"])),3)
if __name__=="__main__":unittest.main()
