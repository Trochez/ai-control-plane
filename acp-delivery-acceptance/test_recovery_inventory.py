import hashlib,sqlite3,tempfile,unittest
from pathlib import Path
from recovery_inventory import classify,inventory
class RecoveryTest(unittest.TestCase):
    def setUp(self):
        self.r=dict(id="b",owner="local-acp",url="A",route="EXTENSION_ONLY",members=2,foreign_members=0,ack=None,state="COMPLETE",ready_at=1,results="[]",event_id="evt_"+hashlib.sha256(b"acp-batch-v1:b").hexdigest(),delivery_state=None,delivery_event=None,delivery_digest=None,lease_until=None)
    def check(self,expected,hold=False,enabled=True,**changes):
        self.assertEqual(classify(dict(self.r,**changes),["A","B"],hold,enabled,100),expected)
    def test_legacy(self):self.check("EXCLUDED_LEGACY",route="UI_ONLY")
    def test_ack(self):self.check("CLOSED_ACK",ack=2)
    def test_policy(self):
        for x in [dict(url="C"),dict(members=0),dict(foreign_members=1),dict(owner="other")]:self.check("POLICY_REVIEW",**x)
    def test_barrier(self):self.check("WAIT_BARRIER",state="RUNNING")
    def test_integrity(self):self.check("INTEGRITY_REVIEW",event_id="wrong")
    def test_hold(self):self.check("HOLD_ACTIVE",hold=True)
    def test_disabled(self):self.check("DELIVERY_DISABLED",enabled=False)
    def test_pending(self):self.check("PENDING_REVIEW")
    def delivery(self,st,lease=101):
        return dict(delivery_state=st,delivery_event=self.r["event_id"],delivery_digest=hashlib.sha256(b"[]").hexdigest(),lease_until=lease)
    def test_fenced(self):
        for st in ["SEND_FENCED","SEND_ATTEMPTED","SEND_UNCERTAIN","BLOCKED_AFTER_FENCE"]:self.check("REVIEW_NO_REPLAY",hold=True,**self.delivery(st))
    def test_lease(self):
        self.check("LEASE_ACTIVE",**self.delivery("PREPARING"))
        self.check("LEASE_EXPIRED_REVIEW",**self.delivery("PREPARING",99))
    def test_bad_digest(self):
        x=self.delivery("SEND_ATTEMPTED");x["delivery_digest"]="bad";self.check("INTEGRITY_REVIEW",**x)
    def test_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"db";d=sqlite3.connect(p)
            d.executescript("create table batches(id,owner,state,created);create table normal_origin(batch,url,ack,browser_state,ready_at);create table completion(batch,event_id,results);create table members(batch,workspace);")
            d.execute("insert into batches values('b','local-acp','COMPLETE',1)")
            d.execute("insert into normal_origin values('b','A',NULL,'EXTENSION_ONLY',1)")
            d.execute("insert into completion values(?,?,?)",("b",self.r["event_id"],"[]"))
            d.execute("insert into members values('b','test')");d.commit();d.close()
            before=p.read_bytes()
            self.assertEqual(inventory(p,["A"],True,False)["counts"],{"HOLD_ACTIVE":1})
            self.assertEqual(p.read_bytes(),before)
if __name__=="__main__":unittest.main()
