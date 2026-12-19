"""Isolated qualification of existing ACP authorization persistence; never live state."""
import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acp_mcp.store import Store
class AuthQualification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.store=Store(self.path)
        self.root={"fixture":"/synthetic/fixture"}
        self.args={"root":"fixture","argv":["echo","fixture"]}
        self.store.trust_commands(self.root,60)
    def request(self):
        return self.store.request("run_command",self.args,trusted_root_path=self.root["fixture"])
    def consume(self,r,**kw):
        self.store.consume(r["request_id"],"run_command",kw.get("args",self.args),trusted_root_path=kw.get("path",self.root["fixture"]))
    def test_restart_persistence(self):
        self.store=Store(self.path)
        self.assertTrue(self.store.command_trust_status(self.root)["fixture"]["active"])
        r=self.request()
        self.assertEqual(r["state"],"APPROVED")
        self.consume(r)
    def test_exact_and_one_use(self):
        r=self.request()
        with self.assertRaises(PermissionError): self.consume(r,args={"root":"fixture","argv":["echo","different"]})
        self.consume(r)
        with self.assertRaises(PermissionError): self.consume(r)
    def test_revocation_blocks_issued_request(self):
        r=self.request()
        self.assertEqual(self.store.revoke_command_trust(),1)
        self.assertEqual(self.store.command_trust_status(self.root),{})
        with self.assertRaises(PermissionError): self.consume(r)
        self.assertEqual(self.request()["state"],"PENDING")
    def test_root_binding(self):
        r=self.request()
        with self.assertRaises(PermissionError): self.consume(r,path="/synthetic/changed")
        self.assertEqual(self.store.request("run_command",self.args,trusted_root_path="/synthetic/changed")["state"],"PENDING")
    def test_expiration(self):
        r=self.request()
        import time
        future=time.time()+61
        with patch("acp_mcp.store.time.time",return_value=future):
            self.assertEqual(self.store.command_trust_status(self.root),{})
            with self.assertRaises(PermissionError): self.consume(r)
    def test_other_categories_never_auto_approved(self):
        for kind in ("ssh_command","start_plan","run_preflight","cancel_job","delete_file","docker_action","workspace_agent_trigger"):
            with self.subTest(kind=kind):
                r=self.store.request(kind,self.args,trusted_root_path=self.root["fixture"])
                self.assertEqual(r["state"],"PENDING")
                with self.assertRaises(PermissionError): self.store.consume(r["request_id"],kind,self.args,trusted_root_path=self.root["fixture"])
if __name__=="__main__": unittest.main()
