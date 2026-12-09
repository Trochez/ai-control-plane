import contextlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from batch_events import Ledger

class Barrier(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.queue=self.root/"queue.db";self.path=self.root/"outbox.db"
        with contextlib.closing(sqlite3.connect(self.queue)) as d:
            d.executescript("""CREATE TABLE jobs(id TEXT PRIMARY KEY,session TEXT,workspace TEXT,adapter TEXT,created REAL,status TEXT,finished REAL,code INT,answer TEXT,error TEXT);
            CREATE TABLE adaptive_reservations(job_id TEXT PRIMARY KEY,status TEXT);""")
            for job,workspace in (("a","p1"),("b","p2"),("c","p1"),("d","p2")):
                d.execute("INSERT INTO jobs VALUES(?,?,?,?,?,'QUEUED',NULL,NULL,NULL,NULL)",(job,"session-"+job,workspace,"forge",1))
            d.commit()
        self.l=Ledger(self.path,self.queue)
    def done(self,job,status="SUCCEEDED",code=0):
        with contextlib.closing(sqlite3.connect(self.queue)) as d:
            d.execute("UPDATE jobs SET status=?,finished=10,code=?,answer=? WHERE id=?",(status,code,"result-"+job,job));d.commit()
    def batch(self,owner="owner",idem="batch1",jobs=None):
        b=self.l.create(owner,idem);self.l.bind_route(owner,b,"route-"+idem)
        self.l.add(owner,b,jobs or ["a","b"],{"p1","p2"});return b
    def test_barrier_and_unrelated_jobs(self):
        b=self.batch();self.done("a")
        self.assertIsNone(self.l.scan(b));self.assertIsNone(self.l.claim())
        self.l.seal("owner",b)
        self.assertIsNone(self.l.scan(b));self.assertIsNone(self.l.claim())
        self.done("b","FAILED",1)
        eid=self.l.scan(b);self.assertTrue(eid.startswith("evt_"))
        self.assertIsNone(self.l.scan(b))
        claim=self.l.claim();data=json.loads(claim["body"])["data"]
        self.assertEqual(data["total"],2);self.assertEqual(data["succeeded"],1)
        self.assertEqual({j["id"] for j in data["jobs"]},{"a","b"})
        self.assertNotIn("result-a",claim["body"])
        self.assertEqual({r["answer"] for r in self.l.results("owner",b,{"p1","p2"})},{"result-a","result-b"})
        self.assertTrue(self.l.finish(eid,claim["lease"],204));self.assertIsNone(self.l.claim())
    def test_seal_origin_and_membership(self):
        b=self.l.create("owner","x");self.assertEqual(self.l.create("owner","x"),b)
        self.l.add("owner",b,["a"],{"p1"})
        with self.assertRaises(ValueError):self.l.seal("owner",b)
        self.l.bind_route("owner",b,"route-x");self.l.seal("owner",b)
        self.l.add("owner",b,["a"],{"p1"})
        with self.assertRaises(ValueError):self.l.add("owner",b,["b"],{"p2"})
        with self.assertRaises(ValueError):self.l.bind_route("owner",b,"route-other")
        with self.assertRaises(ValueError):self.l.results("other",b,{"p1"})
        with self.assertRaises(ValueError):self.l.results("owner",b,{"p1"})
    def test_distinct_batches_and_routes(self):
        a=self.batch(jobs=["a"]);b=self.batch("owner","batch2",["b"])
        self.l.seal("owner",a);self.l.seal("owner",b)
        self.done("b");self.assertIsNone(self.l.scan(a));self.l.scan(b)
        claim=self.l.claim();self.assertEqual(claim["route"],"route-batch2")
        self.assertNotIn('"id":"a"',claim["body"])
    def test_no_double_claim_and_restart_retry(self):
        b=self.batch(jobs=["a"]);self.l.seal("owner",b);self.done("a");eid=self.l.scan(b)
        c=self.l.claim(now=100);self.assertIsNone(self.l.claim(now=101))
        restart=Ledger(self.path,self.queue);r=restart.claim(now=161)
        self.assertEqual(r["event_id"],eid);self.assertEqual(r["body"],c["body"])
        self.assertFalse(restart.finish(eid,c["lease"],200,now=161))
        self.assertTrue(restart.finish(eid,r["lease"],503,now=161))
        self.assertIsNone(restart.claim(now=162));n=restart.claim(now=181)
        self.assertEqual(n["event_id"],eid);self.assertTrue(restart.finish(eid,n["lease"],410,now=181))
        self.assertIsNone(restart.claim(now=9999))
    def test_uncertain_and_reserved_block(self):
        b=self.batch(jobs=["a"]);self.l.seal("owner",b)
        self.done("a","INTERRUPTED",None);self.assertIsNone(self.l.scan(b))
        self.done("a","TIMED_OUT",None);self.assertIsNone(self.l.scan(b))
        self.done("a")
        with contextlib.closing(sqlite3.connect(self.queue)) as d:
            d.execute("INSERT INTO adaptive_reservations VALUES('a','reserved')");d.commit()
        self.assertIsNone(self.l.scan(b))
        with contextlib.closing(sqlite3.connect(self.queue)) as d:
            d.execute("UPDATE adaptive_reservations SET status='released'");d.commit()
        self.assertIsNotNone(self.l.scan(b))
    def test_access_and_reuse_rejected(self):
        b=self.batch(jobs=["a"])
        with self.assertRaises(ValueError):self.l.add("owner",b,["b"],{"p1"})
        second=self.l.create("owner","second")
        with self.assertRaises(ValueError):self.l.add("owner",second,["a"],{"p1"})
        self.l.seal("owner",b);self.done("a");self.l.scan(b)
        with self.assertRaises(ValueError):self.l.results("owner",b,{"p2"})
    def test_missing_identity_and_empty(self):
        b=self.l.create("owner","empty");self.l.bind_route("owner",b,"route-empty")
        with self.assertRaises(ValueError):self.l.seal("owner",b)
        self.l.add("owner",b,["a"],{"p1"});self.l.seal("owner",b);self.done("a")
        with contextlib.closing(sqlite3.connect(self.queue)) as d:
            d.execute("UPDATE jobs SET session='wrong' WHERE id='a'");d.commit()
        self.assertIsNone(self.l.scan(b))
    def test_source_unchanged(self):
        before=self.queue.read_bytes();b=self.batch();self.l.seal("owner",b);self.l.scan(b)
        self.assertEqual(before,self.queue.read_bytes())
if __name__=="__main__":unittest.main()
