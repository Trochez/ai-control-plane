"""Real subprocess crash/restart qualification of the fixed transactional profile."""
import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
import checkpoint_contract as c
import recovery_fixture as r

class Recovery(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.db=self.root/"state.sqlite3"
        self.files=self.root/"checkpoints";self.files.mkdir()
        self.ident=dict(job_id="job",session_id="session",native_session_id=None,workspace="test",adapter="fixture",profile=r.PROFILE,job_digest="a"*64,input_sha256="b"*64)
        with r.transaction(self.db) as d:r.migrate(d);r.create(d,self.ident,7)
    def seal(self,epoch,seq):
        # Supervisor constructs the record from committed, independently verified receipts.
        # Caller has already joined the child (or owns the synchronous fixture).
        with r.transaction(self.db) as d:
            n=r.verified_prefix(d,"job")
            file=self.files/("state-%d.json"%seq)
            file.write_bytes(c.canonical({"identity":self.ident,"sequence":seq,"completed":n}))
            m=dict(version=1,identity=self.ident.copy(),sequence=seq,completed=n,total=7,artifacts=[c.measure(self.files,file.name)])
            seal=c.manifest_digest(m)
            r.freeze(d,"job",epoch,self.ident,seal,seq,n)
        return m,seal
    def claim(self,m,seal):
        with r.transaction(self.db) as d:return r.claim_resume(d,"job",self.files,m,self.ident,seal)
    def child(self,source,*args):
        return subprocess.run([sys.executable,"-B","-c",source,str(self.db),*map(str,args)],cwd=Path(__file__).resolve().parent,capture_output=True,timeout=15)
    def test_actual_crash_and_resume_no_duplicate_receipts(self):
        first=self.child("""import sys,os,recovery_fixture as r
for i in range(1,4):
    with r.transaction(sys.argv[1]) as d:r.commit_unit(d,'job',1,i)
with r.transaction(sys.argv[1]) as d:
    r.commit_unit(d,'job',1,4)
    os._exit(73)
""")
        self.assertEqual(first.returncode,73,first.stderr)
        with r.transaction(self.db) as d:self.assertEqual(r.verified_prefix(d,"job"),3)
        m,seal=self.seal(1,1);claim=self.claim(m,seal)
        self.assertEqual(claim,{"epoch":2,"next_unit":4,"attempt":1})
        with self.assertRaises(ValueError):self.claim(m,seal)
        with self.assertRaises(ValueError),r.transaction(self.db) as d:r.commit_unit(d,"job",1,4)
        second=self.child("""import sys,recovery_fixture as r
epoch,next_unit=map(int,sys.argv[2:4])
with r.transaction(sys.argv[1]) as d:
    assert not r.commit_unit(d,'job',epoch,next_unit-1)
for i in range(next_unit,8):
    with r.transaction(sys.argv[1]) as d:r.commit_unit(d,'job',epoch,i)
with r.transaction(sys.argv[1]) as d:r.finish(d,'job',epoch)
""",claim["epoch"],claim["next_unit"])
        self.assertEqual(second.returncode,0,second.stderr)
        with r.transaction(self.db) as d:
            self.assertEqual(r.get(d,"job")["phase"],"SUCCEEDED")
            self.assertEqual(r.verified_prefix(d,"job"),7)
            self.assertEqual(d.execute("SELECT COUNT(*) FROM fixture_receipts").fetchone()[0],7)
            print("REAL_CRASH_RESUME_PASS committed_before=3 rolled_back=1 unique_final=7 resume_attempts=1",flush=True)
    def test_tampered_checkpoint_does_not_consume_claim(self):
        m,seal=self.seal(1,1);f=self.files/m["artifacts"][0]["path"];original=f.read_bytes()
        f.write_bytes(b"tampered")
        with self.assertRaises(ValueError):self.claim(m,seal)
        with r.transaction(self.db) as d:self.assertEqual(r.get(d,"job")["attempts"],0)
        f.write_bytes(original);self.assertEqual(self.claim(m,seal)["epoch"],2)
    def test_rollback_of_claim_leaves_frozen(self):
        m,seal=self.seal(1,1)
        with self.assertRaises(RuntimeError),r.transaction(self.db) as d:
            r.claim_resume(d,"job",self.files,m,self.ident,seal)
            raise RuntimeError("transaction failure")
        self.assertEqual(self.claim(m,seal)["attempt"],1)
    def test_bounded_resume(self):
        for seq in range(1,4):
            m,seal=self.seal(seq,seq);self.assertEqual(self.claim(m,seal)["attempt"],seq)
        m,seal=self.seal(4,4)
        with self.assertRaisesRegex(ValueError,"exhausted"):self.claim(m,seal)
    def test_unqualified_profile_and_changed_input(self):
        with r.transaction(self.db) as d:
            for change in ({"profile":"arbitrary-cli"},{"adapter":"forge"},{"input_sha256":"c"*64}):
                with self.subTest(change=change),self.assertRaises(ValueError):r.create(d,dict(self.ident,**change),7)
    def test_reject_gap_and_corrupt_receipt(self):
        with self.assertRaises(ValueError),r.transaction(self.db) as d:r.commit_unit(d,"job",1,2)
        with r.transaction(self.db) as d:
            r.commit_unit(d,"job",1,1);d.execute("UPDATE fixture_receipts SET receipt='invalid'")
        with self.assertRaises(ValueError):self.seal(1,1)
if __name__=="__main__":unittest.main()
