import copy,os,tempfile,unittest
from pathlib import Path
import checkpoint_contract as c

class Contract(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        (self.root/"data").mkdir()
        self.path=self.root/"data"/"checkpoint.bin"
        self.path.write_bytes(b"committed fixture state")
        self.identity=dict(job_id="j-1",session_id="s-1",native_session_id=None,workspace="test",adapter="fixture",profile="pure-offline-v1",job_digest="1"*64,input_sha256="2"*64)
        self.manifest=dict(version=1,identity=self.identity.copy(),sequence=3,completed=7,total=10,artifacts=[c.measure(self.root,"data/checkpoint.bin")])
        self.digest=c.manifest_digest(self.manifest)
    def verify(self,m=None,i=None,d=None):
        return c.verify(self.root,m if m is not None else self.manifest,i if i is not None else self.identity,d if d is not None else self.digest)
    def test_valid_evidence_never_authorizes_resume(self):
        r=self.verify()
        self.assertTrue(r["verified"]);self.assertFalse(r["recovery_authorized"])
        self.assertEqual((r["completed"],r["total"],r["sequence"]),(7,10,3))
    def test_every_identity_field_is_bound(self):
        for key in self.identity:
            v=self.identity.copy();v[key]="3"*64 if key.endswith("digest") or key.endswith("sha256") else "other"
            with self.subTest(key=key),self.assertRaises(c.CheckpointRejected):self.verify(i=v)
    def test_manifest_tampering(self):
        m=copy.deepcopy(self.manifest);m["completed"]=8
        with self.assertRaises(c.CheckpointRejected):self.verify(m=m)
    def test_file_tampering_even_same_length(self):
        self.path.write_bytes(b"X"*self.path.stat().st_size)
        with self.assertRaises(c.CheckpointRejected):self.verify()
    def test_missing_file(self):
        self.path.unlink()
        with self.assertRaises(c.CheckpointRejected):self.verify()
    def test_path_escape_and_windows_aliases(self):
        for path in ("../a","data/../../a","/a","C:/a","data\\a","data/a:stream","data/CON","data/NUL.txt","data/a.","data/a ","data//a",".git/config","data/config.json","data/id_rsa"):
            with self.subTest(path=path),self.assertRaises(c.CheckpointRejected):c.relative(path)
    def test_hardlink_rejected(self):
        link=self.root/"other.bin"
        try:os.link(self.path,link)
        except OSError as e:self.skipTest("hardlinks unavailable: "+type(e).__name__)
        with self.assertRaises(c.CheckpointRejected):self.verify()
    def test_symlink_rejected(self):
        try:(self.root/"link.bin").symlink_to(self.path)
        except OSError as e:self.skipTest("symlinks unavailable: "+type(e).__name__)
        with self.assertRaises(c.CheckpointRejected):c.measure(self.root,"link.bin")
    def test_symlink_ancestor_rejected(self):
        try:(self.root/"alias").symlink_to(self.root/"data",target_is_directory=True)
        except OSError as e:self.skipTest("symlinks unavailable: "+type(e).__name__)
        with self.assertRaises(c.CheckpointRejected):c.measure(self.root,"alias/checkpoint.bin")
    def test_manifest_limits_and_duplicate_paths(self):
        for change in ({"completed":True},{"completed":11},{"version":2},{"total":0},{"sequence":0},{"artifacts":[]},{"artifacts":self.manifest["artifacts"]*2},{"unknown":True}):
            m=copy.deepcopy(self.manifest);m.update(change)
            with self.subTest(change=change),self.assertRaises(c.CheckpointRejected):c.manifest_digest(m)
    def test_untrusted_manifest_digest(self):
        for digest in ("",None,"0"*64):
            with self.subTest(digest=digest),self.assertRaises(c.CheckpointRejected):
                c.verify(self.root,self.manifest,self.identity,digest)
    def test_relative_root_rejected(self):
        with self.assertRaises(c.CheckpointRejected):c.verify(Path("."),self.manifest,self.identity,self.digest)
if __name__=="__main__":unittest.main()
