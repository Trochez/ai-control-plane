import unittest

from acp_delivery_contract_candidate_20261214 import delivery_status, preflight


ORIGIN = "https://chatgpt.com/c/12345678-1234-1234-1234-123456789abc"
CONFIG = {
    "workspaces": {"test": "C:/fixture", "ai_control_plane": "C:/fixture/acp"},
    "normal_batches": {"workspaces": ["test"], "browser_chats": [ORIGIN]},
    "normal_batches_ui": True,
    "adapters": {"forge": {}, "pax": {}},
}
RECOVERABLE = {"enabled": True, "origin_url": ORIGIN,
               "workspaces": ["ai_control_plane"], "adapters": ["forge"]}
RECOVERABLE = {"enabled": True, "origin_url": ORIGIN,
               "workspaces": ["ai_control_plane"], "adapters": ["forge"]}


class RecoverableDispatchContractTests(unittest.TestCase):
    def check(self, **changes):
        args = dict(config=CONFIG, origin_url=ORIGIN, workspaces=["test"],
                    route_mode="recoverable_active_view", opt_in=True, adapter="forge")
        args.update(changes)
        return preflight(**args)

    def test_registered_origin_workspace_and_adapter_are_eligible(self):
        self.assertTrue(self.check()["ready"])

    def test_opt_in_origin_workspace_and_adapter_are_enforced(self):
        self.assertEqual(self.check(opt_in=False)["reason"], "EXPLICIT_OPT_IN_REQUIRED")
        self.assertEqual(self.check(origin_url="https://chatgpt.com.evil/c/12345678-1234-1234-1234-123456789abc")["reason"], "INVALID_ORIGIN_OR_POLICY")
        self.assertEqual(self.check(workspaces=["other"])["reason"], "WORKSPACE_NOT_ALLOWED")
        self.assertEqual(self.check(adapter="unknown")["reason"], "ADAPTER_NOT_ALLOWED")

    def test_durable_wakeup_is_never_promised(self):
        result = self.check(route_mode="durable_required")
        self.assertFalse(result["ready"])
        self.assertFalse(result["durable_guaranteed"])
        self.assertEqual(result["reason"], "DURABLE_NORMAL_CHAT_UNSUPPORTED")

    def test_recoverable_dispatch_is_separate_exact_and_opt_in(self):
        config = dict(CONFIG)
        config["workspaces"] = {"test": "C:/fixture", "ai_control_plane": "C:/fixture/acp"}
        config["recoverable_dispatch"] = RECOVERABLE
        args = dict(config=config, origin_url=ORIGIN, workspaces=["ai_control_plane"],
                    route_mode="recoverable_active_view", opt_in=True, adapter="forge")
        self.assertTrue(preflight(**args)["ready"])
        self.assertEqual(preflight(**(args | {"opt_in": False}))["reason"], "EXPLICIT_OPT_IN_REQUIRED")
        self.assertEqual(preflight(**(args | {"workspaces": ["test"]}))["reason"], "RECOVERABLE_POLICY_SCOPE_MISMATCH")
        self.assertEqual(preflight(**(args | {"adapter": "pax"}))["reason"], "RECOVERABLE_POLICY_SCOPE_MISMATCH")
        self.assertTrue(preflight(config=CONFIG, origin_url=ORIGIN, workspaces=["test"],
                                  route_mode="active_view", opt_in=True, adapter="forge")["ready"])

    def test_recoverable_dispatch_is_separate_exact_and_opt_in(self):
        config = dict(CONFIG, recoverable_dispatch=RECOVERABLE)
        args = dict(config=config, origin_url=ORIGIN, workspaces=["ai_control_plane"],
                    route_mode="recoverable_active_view", opt_in=True, adapter="forge")
        self.assertTrue(preflight(**args)["ready"])
        self.assertEqual(preflight(**(args | {"opt_in": False}))["reason"], "EXPLICIT_OPT_IN_REQUIRED")
        self.assertEqual(preflight(**(args | {"origin_url": ORIGIN + "/"}))["reason"], "INVALID_ORIGIN_OR_POLICY")
        self.assertEqual(preflight(**(args | {"workspaces": ["test"]}))["reason"], "RECOVERABLE_POLICY_SCOPE_MISMATCH")
        self.assertEqual(preflight(**(args | {"adapter": "pax"}))["reason"], "RECOVERABLE_POLICY_SCOPE_MISMATCH")
        self.assertTrue(preflight(config=CONFIG, origin_url=ORIGIN, workspaces=["test"],
                                  route_mode="active_view", opt_in=True, adapter="forge")["ready"])

    def test_revoked_grant_is_not_reported_as_recoverable(self):
        import sqlite3
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as raw:
            db = sqlite3.connect(Path(raw) / "normal-batches.sqlite3")
            db.executescript("""
                CREATE TABLE batches(id TEXT PRIMARY KEY,owner TEXT,state TEXT);
                CREATE TABLE normal_origin(batch TEXT,url TEXT,ack REAL,browser_state TEXT,ready_at REAL);
                CREATE TABLE members(batch TEXT,workspace TEXT);
                CREATE TABLE dispatch_intent(batch TEXT,request TEXT);
                CREATE TABLE normal_ui_ticket(batch TEXT,digest TEXT,armed REAL,expires REAL,claimed REAL);
                CREATE TABLE normal_ui_recoverable(batch TEXT,digest TEXT,revoked_at REAL);
                CREATE TABLE normal_ui_trace(batch TEXT,digest TEXT,phase TEXT,transport TEXT,first_at REAL,last_at REAL,count INTEGER);
                CREATE TABLE normal_host_timing(batch TEXT,digest TEXT,phase TEXT,transport TEXT,arrival REAL,recorded REAL,body TEXT);
            """)
            batch, digest = "fixture-batch", "a" * 64
            db.execute("INSERT INTO batches VALUES(?,?,?)", (batch, "local-acp", "OPEN"))
            db.execute("INSERT INTO normal_origin VALUES(?,?,?,?,?)", (batch, ORIGIN, None, "UI_ONLY", None))
            db.execute("INSERT INTO members VALUES(?,?)", (batch, "test"))
            db.execute("INSERT INTO dispatch_intent VALUES(?,?)", (batch, '{"adapter":"forge","nodes":[{"workspace":"test"}]}'))
            db.execute("INSERT INTO normal_ui_ticket VALUES(?,?,?,?,?)", (batch, digest, 1, 2, None))
            db.execute("INSERT INTO normal_ui_recoverable VALUES(?,?,?)", (batch, digest, 3))
            db.commit()
            db.close()
            result = delivery_status(CONFIG, Path(raw) / "normal-batches.sqlite3", batch, ORIGIN, now=10)
            self.assertEqual(result["delivery_state"], "RECOVERY_REVOKED")


if __name__ == "__main__":
    unittest.main()

    def test_recoverable_dispatch_is_separate_exact_and_opt_in(self):
        config = dict(CONFIG)
        config["workspaces"] = {"test": "C:/fixture", "ai_control_plane": "C:/fixture/acp"}
        config["recoverable_dispatch"] = RECOVERABLE
        args = dict(config=config, origin_url=ORIGIN, workspaces=["ai_control_plane"],
                    route_mode="recoverable_active_view", opt_in=True, adapter="forge")
        self.assertTrue(preflight(**args)["ready"])
        self.assertEqual(preflight(**(args | {"opt_in": False}))["reason"], "EXPLICIT_OPT_IN_REQUIRED")
        self.assertEqual(preflight(**(args | {"workspaces": ["test"]}))["reason"], "RECOVERABLE_POLICY_SCOPE_MISMATCH")
        self.assertEqual(preflight(**(args | {"adapter": "pax"}))["reason"], "RECOVERABLE_POLICY_SCOPE_MISMATCH")
        self.assertTrue(preflight(config=CONFIG, origin_url=ORIGIN, workspaces=["test"],
                                  route_mode="active_view", opt_in=True, adapter="forge")["ready"])
