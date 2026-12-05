import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from acp_mcp.config import load
from acp_mcp.tools import Gateway
from acp_mcp.server import Protocol

class SSHReadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        root = base / "root"
        root.mkdir()
        self.config = base / "config.toml"
        self.config.write_text(f"""
[server]
state_dir = "{(base / 'state').as_posix()}"
[roots]
workspace = "{root.as_posix()}"
[ssh.hosts.p3r_server]
hostname = "example.invalid"
user = "readonly"
port = 22
read_only_unit = "collector.service"
[ssh.hosts.other]
hostname = "other.invalid"
user = "readonly"
""")
        self.g = Gateway(load(self.config))
        self.args = {"host":"p3r_server", "profile":"uptime"}

    def activate(self):
        return self.g.ssh_read.activate("p3r_server", ["uptime", "collector_status"], 60)

    def query(self, **overrides):
        return self.g.call("ssh_read_query", {**self.args, **overrides})

    def test_ungranted_denied_no_network(self):
        with patch.object(self.g, "_subprocess") as run:
            with self.assertRaises(PermissionError):
                self.query()
            run.assert_not_called()

    def test_repeat_and_restart_no_approvals(self):
        self.activate()
        self.g = Gateway(load(self.config))
        with patch.object(self.g, "_subprocess", return_value={"exit_code":0,"stdout":"up","stderr":""}) as run:
            a, b = self.query(), self.query()
            self.assertEqual(a["grant_id"], b["grant_id"])
            self.assertEqual(run.call_count, 2)
            argv = run.call_args.args[0]
            self.assertEqual(argv[-1], "/usr/bin/uptime")
            self.assertIn("StrictHostKeyChecking=yes", argv)
            self.assertIn("ClearAllForwardings=yes", argv)
        with self.g.store.connection() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM approvals").fetchone()[0], 0)
        self.assertEqual(sum(e["action"] == "ssh_read_query" and e["outcome"] == "ADMITTED"
                             for e in self.g.store.list_audit()), 2)

    def test_expiry_and_revocation(self):
        self.activate()
        with self.g.store.connection() as db:
            db.execute("UPDATE ssh_read_grants SET expires_at=0 WHERE profile='uptime'")
        with patch.object(self.g, "_subprocess") as run:
            with self.assertRaises(PermissionError):
                self.query()
            self.activate()
            self.assertEqual(self.g.ssh_read.revoke("p3r_server"), 2)
            with self.assertRaises(PermissionError):
                self.query()
            run.assert_not_called()

    def test_injection_and_scope(self):
        self.activate()
        with patch.object(self.g, "_subprocess") as run:
            for args in ({"host":"other"}, {"profile":"uptime; reboot"},
                         {"profile":"disk_root"}, {"argv":["reboot"]},
                         {"profile":"collector_status", "unit":"other.service"}):
                with self.subTest(args=args), self.assertRaises((PermissionError, ValueError)):
                    self.query(**args)
            run.assert_not_called()
        with self.assertRaises(ValueError):
            self.g.call("ssh_read_grant", self.args)

    def test_changed_destination_invalidates(self):
        self.activate()
        self.config.write_text(self.config.read_text().replace("example.invalid", "changed.invalid"))
        self.g = Gateway(load(self.config))
        with patch.object(self.g, "_subprocess") as run:
            with self.assertRaises(PermissionError):
                self.query()
            run.assert_not_called()

    def test_collector_status_fixed(self):
        self.activate()
        with patch.object(self.g, "_subprocess", return_value={"exit_code":0,"stdout":"ActiveState=active","stderr":""}) as run:
            self.query(profile="collector_status")
            self.assertEqual(run.call_args.args[0][-1],
                "/usr/bin/systemctl --no-pager show --property=ActiveState,SubState,MainPID,NRestarts,ExecMainStatus -- collector.service")

    def test_legacy_approval_unchanged(self):
        self.activate()
        args = {"host":"p3r_server","argv":["uptime"]}
        req = self.g.call("request_action", {"action":"ssh_command","arguments":args})
        with patch.object(self.g, "_subprocess") as run:
            with self.assertRaises(PermissionError):
                self.g.call("execute_action", {"request_id":req["request_id"],"action":"ssh_command","arguments":args})
            run.assert_not_called()

    def test_protocol_and_duration(self):
        self.activate()
        proto = Protocol(self.g)
        r = proto.handle({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})
        names = {x["name"] for x in r["result"]["tools"]}
        self.assertIn("ssh_read_query", names)
        self.assertNotIn("ssh_read_grant", names)
        for mins in (0, 43201, True):
            with self.assertRaises(ValueError):
                self.g.ssh_read.activate("p3r_server", ["uptime"], mins)
