import contextlib,io,json,sqlite3,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import monitor_compact as c

class Compact(unittest.TestCase):
    def test_unknown_denominator(self):
        self.assertIn("N/D",c.progress_bar(None,None))
        self.assertIn("50.00% (1/2)",c.progress_bar(1,2))
        self.assertIn("N/D",c.progress_bar(3,2))
    def test_all_projects_and_reported_progress(self):
        now=time.time()
        def job(i,w):
            return dict(id=i,workspace=w,status="RUNNING",adapter="forge",created=now-120,units={},phase="LAUNCHED",graph_id=None,eta=None,last_progress=now-5)
        jobs=[job("A","project_a"),job("B","project_b")]
        s={"active":jobs,"selected":jobs,"meta":{},"graphs":{},"blocked":set(),"ended":{}}
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/"evidence").mkdir()
            (p/"evidence"/"progress.json").write_text(json.dumps({"completed":2,"total":5,"stage":"checks","tests_done":1,"tests_total":4}))
            (p/"evidence"/"secret.txt").write_text("do not show")
            cfg={"workspaces":{"project_a":str(p)},"monitor_job_views":{"A":{"folder":"evidence"}}}
            h,cards,f=c.render(s,cfg,now);out="\n".join(h+[line for card in cards for line in card]+f)
            self.assertIn("Proyecto: project_a",out);self.assertIn("Proyecto: project_b",out)
            self.assertIn("40.00% (2/5)",out);self.assertIn("25.00% (1/4)",out)
            self.assertIn("checks",out);self.assertIn("progress.json",out);self.assertNotIn("secret.txt",out)
            self.assertIn("N/D (sin evidencia comparable)",out)
            cfg["monitor_job_views"]["A"]["folder"]="../outside"
            self.assertEqual(c.evidence(cfg,jobs[0]),({},[]))
    def test_no_synthetic_milestones(self):
        now=time.time();j={"id":"x","workspace":"w","status":"QUEUED","adapter":"pax","created":now-1,"units":{},"phase":None,"graph_id":None,"eta":None}
        s={"active":[j],"selected":[j],"meta":{},"graphs":{},"blocked":set(),"ended":{}}
        h,cards,f=c.render(s,{},now)
        self.assertIn("Hitos: [------------------------------] N/D",cards[0][3])
        self.assertIn("ETA restante: N/D (en cola)",cards[0][-1])
if __name__=="__main__":unittest.main()
