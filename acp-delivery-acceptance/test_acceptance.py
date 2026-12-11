import unittest,tempfile,sqlite3,contextlib,json,hashlib
from pathlib import Path
from delivery_acceptance import inspect_cycles
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name)/"fixture.db";self.chains={"A":["a1","a2"],"B":["b1","b2"]}
        self.sql("""CREATE TABLE batches(id,owner,idem,state,created,completed);
        CREATE TABLE normal_origin(batch,url,ack,browser_state,ready_at);
        CREATE TABLE completion(batch,event_id,results);
        CREATE TABLE members(batch,job,workspace,adapter);
        CREATE TABLE extension_delivery(batch,event_id,digest,state);""",script=True)
        with contextlib.closing(sqlite3.connect(self.p)) as d,d:
            for url,ids in self.chains.items():
                for n,b in enumerate(ids):
                    t=n*10;ev="evt_"+hashlib.sha256(("acp-batch-v1:"+b).encode()).hexdigest()
                    raw=json.dumps([{"id":b+str(j),"status":"SUCCEEDED","code":0} for j in range(2)])
                    d.execute("INSERT INTO batches VALUES(?,?,?,?,?,?)",(b,"local-acp",b,"COMPLETE",t,t+1))
                    d.execute("INSERT INTO normal_origin VALUES(?,?,?,?,?)",(b,url,t+3,"EXTENSION_ONLY",t+1))
                    d.execute("INSERT INTO completion VALUES(?,?,?)",(b,ev,raw))
                    d.execute("INSERT INTO extension_delivery VALUES(?,?,?,?)",(b,ev,hashlib.sha256(raw.encode()).hexdigest(),"SEND_ATTEMPTED"))
                    for j in range(2):d.execute("INSERT INTO members VALUES(?,?,?,?)",(b,b+str(j),"test","forge"))
    def tearDown(self):self.t.cleanup()
    def sql(self,s,script=False):
        with contextlib.closing(sqlite3.connect(self.p)) as d,d:
            (d.executescript if script else d.execute)(s)
    def verify(self):return inspect_cycles(self.p,self.chains)
    def test_pass_not_autonomy(self):
        before=self.p.read_bytes();r=self.verify();self.assertTrue(r["ledger_pass"]);self.assertFalse(r["autonomy_proven"]);self.assertEqual(before,self.p.read_bytes())
    def test_no_ack(self):
        self.sql("UPDATE normal_origin SET ack=NULL WHERE batch='a1'");self.assertFalse(self.verify()["ledger_pass"])
    def test_no_delivery(self):
        self.sql("DROP TABLE extension_delivery");self.assertFalse(self.verify()["ledger_pass"])
    def test_digest(self):
        self.sql("UPDATE completion SET results=results||' ' WHERE batch='a1'");self.assertFalse(self.verify()["ledger_pass"])
    def test_wrong_chat(self):
        self.sql("UPDATE normal_origin SET url='B' WHERE batch='a1'");self.assertFalse(self.verify()["ledger_pass"])
    def test_next_early(self):
        self.sql("UPDATE batches SET created=1 WHERE id='a2'");self.assertFalse(self.verify()["ledger_pass"])
    def test_uncertain(self):
        self.sql("UPDATE extension_delivery SET state='SEND_UNCERTAIN' WHERE batch='a1'");self.assertFalse(self.verify()["ledger_pass"])
    def test_legacy(self):
        self.sql("UPDATE normal_origin SET browser_state='UI_ONLY' WHERE batch='a1'");self.assertFalse(self.verify()["ledger_pass"])
    def test_duplicate(self):
        with self.assertRaises(ValueError):inspect_cycles(self.p,{"A":["a1","a2"],"B":["a1","b2"]})
if __name__=="__main__":unittest.main()
