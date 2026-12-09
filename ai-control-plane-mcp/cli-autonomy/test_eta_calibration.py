import unittest
from eta_calibration import evaluate
def row(i,start,duration,signature="p",status="SUCCEEDED"):
    return dict(id=str(i),workspace="w",adapter="forge",signature=signature,status=status,started=start,finished=start+duration)
class TestCalibration(unittest.TestCase):
    def test_no_future_leakage(self):
        rows=[row(i,i,100) for i in range(12)]
        r=evaluate(rows)
        self.assertEqual(r["models"]["exact_prompt_at_launch"]["predictions"],0)
        self.assertEqual(r["models"]["exact_prompt_at_60s"]["predictions"],0)
    def test_sequential_exact_durations(self):
        r=evaluate([row(i,200*i,100) for i in range(10)])
        a=r["models"]["exact_prompt_at_launch"]
        self.assertEqual(a["predictions"],5);self.assertEqual(a["mae_seconds"],0);self.assertEqual(a["empirical_coverage"],1)
        self.assertEqual(r["models"]["exact_prompt_at_60s"]["predictions"],5)
        self.assertEqual(a["qualification"],"insufficient")
    def test_cohort_vs_exact(self):
        r=evaluate([row(i,200*i,100,signature=str(i)) for i in range(10)])
        self.assertEqual(r["models"]["exact_prompt_at_launch"]["predictions"],0)
        self.assertEqual(r["models"]["workspace_adapter_at_launch"]["predictions"],5)
    def test_ignores_failures_and_invalid_duration(self):
        r=evaluate([row(0,0,0),row(1,0,100,status="FAILED"),row(2,0,100)])
        self.assertEqual(r["successful_measured_jobs"],1)
        self.assertIsNone(r["models"]["exact_prompt_at_launch"]["mae_seconds"])
    def test_short_workloads_not_scored_at_landmark(self):
        r=evaluate([row(i,200*i,30) for i in range(10)])
        a=r["models"]["exact_prompt_at_60s"]
        self.assertEqual(a["finished_before_landmark"],10)
        self.assertEqual(a["eligible"],0)
    def test_quality_same_cohort_and_no_future_rows(self):
        import sqlite3
        from eta_calibration import quality
        with sqlite3.connect(":memory:") as d:
            d.row_factory=sqlite3.Row
            d.executescript("CREATE TABLE jobs(id TEXT,workspace TEXT,adapter TEXT,status TEXT,prompt TEXT,finished REAL);CREATE TABLE job_watchdog(job TEXT,started REAL);")
            d.execute("INSERT INTO jobs VALUES('active','w','forge','RUNNING','p',NULL)")
            for i in range(30):
                key=str(i);start=i*500
                d.execute("INSERT INTO jobs VALUES(?, 'w','forge','SUCCEEDED','p',?)",(key,start+400))
                d.execute("INSERT INTO job_watchdog VALUES(?,?)",(key,start))
            d.execute("INSERT INTO jobs VALUES('future','w','forge','SUCCEEDED','p',99999)")
            d.execute("INSERT INTO job_watchdog VALUES('future',99000)")
            j={"id":"active","workspace":"w","adapter":"forge","eta":(99,10,100,5),"eta_basis":"mismo prompt/workspace/CLI","started":15000}
            r=quality(d,j,15320)
            self.assertEqual(r["landmark_seconds"],300)
            self.assertEqual(r["predictions"],25)
            self.assertEqual(r["empirical_coverage"],1)
            self.assertFalse(r["prospectively_calibrated"])
            j["eta_basis"]="checkpoint equivalente + mismo prompt/workspace/CLI"
            self.assertIsNone(quality(d,j,15320))
if __name__=="__main__":unittest.main()
