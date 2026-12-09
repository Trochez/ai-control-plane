import unittest
from queue_eta_calibration import evaluate
def row(i,created,started,finished,status="SUCCEEDED",workspace="w"):
    return dict(id=str(i),created=created,started=started,finished=finished,status=status,workspace=workspace,adapter="forge")
class QueueETA(unittest.TestCase):
    def test_serial_history(self):
        r=evaluate([row(i,i*20,i*20+2,i*20+10) for i in range(10)],{})
        self.assertEqual(r["eligible"],10)
        self.assertEqual(r["prediction_count"],5)
        self.assertEqual(r["cohorts"][0]["mae_seconds"],0)
        self.assertEqual(r["cohorts"][0]["empirical_coverage"],1)
        self.assertEqual(r["cohorts"][0]["qualification"],"insufficient")
    def test_dependency_release_separate_from_queue(self):
        r=evaluate([row(1,0,12,20)],{"1":[dict(status="SUCCEEDED",finished=10)]})
        self.assertEqual(r["median_dependency_wait_seconds"],10)
        self.assertEqual(r["median_ready_to_start_seconds"],2)
    def test_no_future_success_leakage(self):
        r=evaluate([row(i,i,i+1,100+i) for i in range(10)],{})
        self.assertEqual(r["prediction_count"],0)
    def test_invalid_and_failed_excluded(self):
        r=evaluate([row(1,0,10,20),row(2,0,10,20,status="FAILED"),row(3,0,None,20),row(4,0,1,20)],
                   {"1":[dict(status="FAILED",finished=2)],"4":[dict(status="SUCCEEDED",finished=3)]})
        self.assertEqual(r["eligible"],0)
        self.assertEqual(r["excluded"]["dependency_release_unknown"],1)
        self.assertEqual(r["excluded"]["dependency_order_invalid"],1)
        self.assertEqual(r["excluded"]["missing_or_invalid_timestamps"],1)
    def test_overlap_cohorts(self):
        r=evaluate([row(1,0,1,100,workspace="a"),row(2,2,4,6),row(3,200,202,205)],{})
        self.assertEqual({c["contention_proxy"] for c in r["cohorts"]},{"observed_overlap","no_observed_overlap"})
    def test_sqlite_report_is_read_only_and_dependency_aware(self):
        import sqlite3,tempfile
        from pathlib import Path
        from queue_eta_calibration import report
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"jobs.sqlite3"
            d=sqlite3.connect(p)
            try:
                d.executescript("CREATE TABLE jobs(id TEXT PRIMARY KEY,workspace TEXT,adapter TEXT,status TEXT,created REAL,finished REAL,prompt TEXT);CREATE TABLE job_watchdog(job TEXT,started REAL);CREATE TABLE acp_graph_edges(job_id TEXT,prerequisite TEXT);")
                d.executemany("INSERT INTO jobs VALUES(?,?,?,?,?,?,?)",[("a","w","forge","SUCCEEDED",0,10,"secret"),("b","w","forge","SUCCEEDED",0,20,"secret")])
                d.executemany("INSERT INTO job_watchdog VALUES(?,?)",[("a",1),("b",12)])
                d.execute("INSERT INTO acp_graph_edges VALUES('b','a')");d.commit()
                before=p.read_bytes()
                r=report(p)
                self.assertEqual(r["eligible"],2)
                self.assertEqual(r["median_dependency_wait_seconds"],5)
                self.assertEqual(r["median_ready_to_start_seconds"],1.5)
                self.assertNotIn("secret",str(r))
                self.assertEqual(p.read_bytes(),before)
            finally:d.close()
if __name__=="__main__":unittest.main()
