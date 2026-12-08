import hashlib,json,sys,tempfile,time,unittest
from pathlib import Path
from research_policy import local_change,check,grants,read,write,binance_spec,execute,log_tail,checkpoint_status,resource_snapshot

class ResearchPolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        (root/"work").mkdir()
        (root/"state").mkdir()
        self.c={"workspaces":{"bot_trading":str(root/"work")},"state_dir":str(root/"state")}
        (root/"work"/"file.txt").write_text("initial")
    def grant(self,ops=None):
        return local_change(self.c,"bot_trading",ops or ["read","write"],24)
    def test_default_deny(self):
        self.assertFalse(grants(self.c)["bot_trading"]["active"])
        with self.assertRaises(PermissionError): read(self.c,"bot_trading","file.txt")
    def test_grant_persists_and_revokes(self):
        self.grant()
        self.assertEqual(read(self.c,"bot_trading","file.txt")["content"],"initial")
        self.assertTrue(grants(dict(self.c))["bot_trading"]["active"])
        local_change(self.c,"bot_trading",revoke=True)
        with self.assertRaises(PermissionError): read(self.c,"bot_trading","file.txt")
    def test_write_requires_hash(self):
        self.grant()
        with self.assertRaises(PermissionError): write(self.c,"bot_trading","file.txt","new","CREATE")
        sha=hashlib.sha256(b"initial").hexdigest()
        self.assertEqual(write(self.c,"bot_trading","file.txt","new",sha)["sha256"],hashlib.sha256(b"new").hexdigest())
        with self.assertRaises(PermissionError): write(self.c,"bot_trading","file.txt","other",sha)
    def test_traversal_and_sensitive_paths(self):
        self.grant()
        for p in ("../secrets",".env",".git/config","/etc/passwd","nested/../../etc"):
            with self.subTest(p=p),self.assertRaises(PermissionError): check(self.c,"bot_trading","read",p)
        outside=Path(self.tmp.name)/"outside"
        outside.write_text("secret")
        (Path(self.c["workspaces"]["bot_trading"])/"escape").symlink_to(outside)
        with self.assertRaises(PermissionError): read(self.c,"bot_trading","escape")
    def test_cross_platform_path_anchors(self):
        self.grant()
        for path in ("/etc/passwd", "/Windows/System32", "C:relative.txt",
                     "C:/Windows/System32", "//server/share/file.txt",
                     "\\Windows\\System32", "\\\\server\\share\\file.txt",
                     ".", "sub/../file.txt", "file.txt:stream", "NUL.txt",
                     "COM1", "file.txt.", "file.txt ", ".env.local"):
            with self.subTest(path=path),self.assertRaises(PermissionError):
                check(self.c,"bot_trading","read",path)
        self.assertEqual(read(self.c,"bot_trading","file.txt")["content"],"initial")
    def test_training_denied_without_os_sandbox(self):
        self.grant(["train-offline"])
        (Path(self.c["workspaces"]["bot_trading"])/"test.py").write_text("print(1)")
        with self.assertRaises(PermissionError): execute(self.c,"bot_trading","test.py","train-offline")
    def test_binance_validation_no_network(self):
        self.grant(["binance-history"])
        good="https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2024-01-01.zip"
        self.assertEqual(binance_spec(self.c,"bot_trading",good)["execution"],"REQUIRES_ISOLATED_DOWNLOADER")
        for bad in ("http://data.binance.vision/data/spot/daily/klines/x.zip","https://evil.example/data/spot/daily/klines/x.zip","https://data.binance.vision/robots.txt"):
            with self.assertRaises(PermissionError): binance_spec(self.c,"bot_trading",bad)
    def test_scope_and_validation(self):
        with self.assertRaises(ValueError): self.grant(["admin"])
        with self.assertRaises(ValueError): local_change(self.c,"bot_trading",["read"],721)
        with self.assertRaises(PermissionError): check(self.c,"missing","read")
    def test_expiry(self):
        self.grant()
        p=Path(self.c["state_dir"])/"research-policies"/"bot_trading.json"
        obj=json.loads(p.read_text());obj["expires_at"]=time.time()-1;p.write_text(json.dumps(obj))
        with self.assertRaises(PermissionError): read(self.c,"bot_trading","file.txt")
    def test_monitoring(self):
        self.grant(["read","process-own"])
        root=Path(self.c["workspaces"]["bot_trading"])
        (root/"run.log").write_text("x"*100+" API_KEY=private-value")
        self.assertNotIn("private-value",log_tail(self.c,"bot_trading","run.log",64)["tail"])
        self.assertTrue(log_tail(self.c,"bot_trading","run.log",64)["truncated"])
        (root/"checkpoint"/"slots").mkdir(parents=True)
        (root/"checkpoint"/"slots"/"a.json").write_text("{}")
        (root/"checkpoint"/"manifest.json").write_text("{}")
        self.assertEqual(checkpoint_status(self.c,"bot_trading","checkpoint")["slots"],1)
        self.assertTrue(checkpoint_status(self.c,"bot_trading","checkpoint")["manifest_exists"])
        self.assertGreater(resource_snapshot(self.c,"bot_trading")["disk"]["total"],0)
        local_change(self.c,"bot_trading",revoke=True)
        with self.assertRaises(PermissionError): log_tail(self.c,"bot_trading","run.log")
if __name__=="__main__": unittest.main()
