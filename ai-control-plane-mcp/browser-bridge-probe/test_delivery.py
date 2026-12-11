import contextlib,concurrent.futures,sqlite3,tempfile,unittest
from pathlib import Path
from delivery import claim,fence,finish
URL="https://chatgpt.com/c/00000000-0000-0000-0000-000000000001"
class TestDelivery(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/"ledger.db"
        with contextlib.closing(sqlite3.connect(self.p)) as d, d:
            d.executescript("""CREATE TABLE batches(id TEXT PRIMARY KEY,owner TEXT,state TEXT);
            CREATE TABLE normal_origin(batch TEXT PRIMARY KEY,url TEXT,ack REAL,browser_state TEXT,ready_at REAL);
            CREATE TABLE completion(batch TEXT PRIMARY KEY,event_id TEXT,results TEXT);
            CREATE TABLE members(batch TEXT,workspace TEXT);""")
    def tearDown(self):self.tmp.cleanup()
    def add(self,b="b",route="EXTENSION_ONLY",state="COMPLETE",space="test",url=URL,ack=None):
        with contextlib.closing(sqlite3.connect(self.p)) as d, d:
            d.execute("INSERT INTO batches VALUES(?,'local-acp',?)",(b,state))
            d.execute("INSERT INTO normal_origin VALUES(?,?,?,?,1)",(b,url,ack,route))
            d.execute("INSERT INTO completion VALUES(?,?,?)",(b,"event-"+b,"[]"))
            if space:d.execute("INSERT INTO members VALUES(?,?)",(b,space))
    def test_old_pending_excluded(self):
        for i,r in enumerate(("WAITING","UI_ONLY","UI_CLAIMED","CLAIMED","SEND_ATTEMPTED")):self.add(str(i),route=r)
        self.assertIsNone(claim(self.p,[URL],1))
    def test_policy(self):
        self.add("wrong",space="prod");self.add("unsealed",state="SEALED");self.add("acked",ack=1);self.add("wrongurl",url="other");self.add("empty",space=None)
        self.assertIsNone(claim(self.p,[URL],1))
    def test_fence_and_restart(self):
        self.add();a=claim(self.p,[URL],1);self.assertIsNotNone(a)
        self.assertIsNone(claim(self.p,[URL],2))
        self.assertFalse(fence(self.p,[URL],"b","wrong",2))
        self.assertTrue(fence(self.p,[URL],"b",a["token"],2))
        self.assertFalse(fence(self.p,[URL],"b",a["token"],3))
        self.assertIsNone(claim(self.p,[URL],9999))
        self.assertTrue(finish(self.p,"b",a["token"],"SEND_ATTEMPTED"))
        self.assertFalse(finish(self.p,"b",a["token"],"SEND_UNCERTAIN"))
        self.assertIsNone(claim(self.p,[URL],10000))
    def test_lease_before_fence(self):
        self.add();a=claim(self.p,[URL],1);b=claim(self.p,[URL],62)
        self.assertNotEqual(a["token"],b["token"]);self.assertFalse(fence(self.p,[URL],"b",a["token"],63));self.assertTrue(fence(self.p,[URL],"b",b["token"],63))
    def test_ack_race(self):
        self.add();a=claim(self.p,[URL],1)
        with contextlib.closing(sqlite3.connect(self.p)) as d, d:d.execute("UPDATE normal_origin SET ack=2")
        self.assertFalse(fence(self.p,[URL],"b",a["token"],3))
    def test_digest_change(self):
        self.add();a=claim(self.p,[URL],1)
        with contextlib.closing(sqlite3.connect(self.p)) as d, d:d.execute("UPDATE completion SET results='[1]'")
        self.assertFalse(fence(self.p,[URL],"b",a["token"],3))
    def test_concurrent_claim(self):
        self.add()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:claim(self.p,[URL],1),range(8)))
        self.assertEqual(sum(r is not None for r in results),1)
if __name__=="__main__":unittest.main(verbosity=2)
