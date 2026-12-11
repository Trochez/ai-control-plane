"""Isolated tests for the official-host UI candidate, not ChatGPT qualification."""
import json,time,unittest
from unittest.mock import patch
import bridge,normal_ui
import test_normal_batches
from batch_events import transaction

class UI(unittest.TestCase):
    setUp=test_normal_batches.Test.setUp
    nodes=test_normal_batches.Test.nodes
    submit=test_normal_batches.Test.submit
    complete=test_normal_batches.Test.complete
    def ui(self):
        self.q.c["normal_batches_ui"]=True
        return normal_ui.Watch(self.q)
    def test_single_claim_only_after_completion(self):
        b=self.submit();w=self.ui();t=w.render(b,True)["ticket"]
        self.assertFalse(w.claim(b,t)["claimed"])
        self.assertIsNone(self.n.claim_browser(time.time()+100000))
        self.complete()
        self.assertIsNone(self.n.claim_browser(time.time()+100000))
        self.assertFalse(w.claim(b,"0"*64)["claimed"])
        r=w.claim(b,t);self.assertTrue(r["claimed"]);self.assertEqual(r["batch_id"],b)
        self.assertFalse(normal_ui.Watch(self.q).claim(b,t)["claimed"])
        with transaction(w.l.path) as d:
            self.assertEqual([tuple(r) for r in d.execute("SELECT phase,transport,count FROM normal_ui_trace WHERE batch=? ORDER BY first_at",(b,))],[("SERVER_ARMED","server",1),("SERVER_CLAIMED","server",1)])
        self.assertFalse(self.n.status(b)["review_acknowledged"])
        with self.assertRaises(ValueError):w.render(b,True)
    def test_v4_claim_records_transport_without_extra_rpc(self):
        b=self.submit();w=self.ui();t=w.render(b,True)["ticket"]
        self.complete()
        with self.assertRaises(ValueError):w.claim(b,t,client_version="4",transport="invalid")
        self.assertTrue(w.claim(b,t,client_version="4",transport="compat")["claimed"])
        self.assertFalse(w.claim(b,t,client_version="4",transport="compat")["claimed"])
        with transaction(w.l.path) as d:
            self.assertEqual(tuple(d.execute("SELECT phase,transport,count FROM normal_ui_trace WHERE batch=? AND phase='CLIENT_CLAIM_V4'",(b,)).fetchone()),("CLIENT_CLAIM_V4","compat",1))
        self.assertFalse(self.n.status(b)["review_acknowledged"])
    def test_opt_in_registered_expiry_and_ack(self):
        b=self.submit();w=self.ui();self.assertFalse(w.render(b)["auto_resume"])
        t=w.render(b,True)["ticket"];new=w.render(b,True)["ticket"];self.assertNotEqual(t,new)
        self.complete()
        self.assertFalse(w.claim(b,t)["claimed"])
        with transaction(w.l.path) as d:d.execute("UPDATE normal_ui_ticket SET expires=? WHERE batch=?",(time.time()-1,b))
        self.assertFalse(w.claim(b,new)["claimed"])
        fresh=w.render(b,True)["ticket"]
        s=self.n.status(b);self.n.ack(b,s["event_id"],s["result_digest"])
        self.assertFalse(w.claim(b,fresh)["claimed"])
    def test_no_wrong_route_or_competing_browser(self):
        b=self.submit("unregistered",url="https://chatgpt.com/c/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
        w=self.ui()
        with self.assertRaises(ValueError):w.render(b,True)
        self.complete()
        other=self.submit("registered");self.complete();self.n.tick()
        item=self.n.claim_browser(time.time()+100000);self.assertEqual(item["batch_id"],other)
        with self.assertRaises(ValueError):w.render(other,True)
    def test_trace_auth_and_no_ack(self):
        b=self.submit();w=self.ui();t=w.render(b,True)["ticket"]
        with self.assertRaises(ValueError):w.trace(b,"0"*64,"INITIALIZED","mcp-apps")
        with self.assertRaises(ValueError):w.trace(b,t,"FAKE_ACK","mcp-apps")
        for _ in range(2):self.assertTrue(w.trace(b,t,"INITIALIZED","mcp-apps")["recorded"])
        with transaction(w.l.path) as d:
            r=d.execute("SELECT count,phase FROM normal_ui_trace WHERE batch=? AND phase='INITIALIZED'",(b,)).fetchone()
            self.assertEqual(tuple(r),(2,"INITIALIZED"))
        self.assertFalse(self.n.status(b)["review_acknowledged"])
    def test_private_ticket_and_resource(self):
        class Legacy:
            def call(self,r):
                if r["method"]=="resources/list":return {"jsonrpc":"2.0","id":r["id"],"error":{"code":-32601}}
                if r["method"]=="initialize":return {"jsonrpc":"2.0","id":r["id"],"result":{"capabilities":{"tools":{}}}}
                return {"jsonrpc":"2.0","id":r["id"],"result":{"tools":[{"name":"legacy"+str(i)} for i in range(31)]}}
        l=Legacy();b=self.submit()
        self.assertEqual(len(bridge.dispatch(self.q,l,{"id":1,"method":"tools/list"})["result"]["tools"]),54)
        self.ui()
        self.assertIn("resources",bridge.dispatch(self.q,l,{"id":2,"method":"initialize"})["result"]["capabilities"])
        tools=bridge.dispatch(self.q,l,{"id":3,"method":"tools/list"})["result"]["tools"]
        self.assertEqual(len(tools),57)
        self.assertEqual(next(t for t in tools if t["name"]=="batch_ui_claim")["_meta"]["ui"]["visibility"],["app"])
        self.assertEqual(bridge.dispatch(self.q,l,{"id":4,"method":"resources/list"})["result"]["resources"][0]["uri"],normal_ui.URI)
        resource=bridge.dispatch(self.q,l,{"id":5,"method":"resources/read","params":{"uri":normal_ui.URI}})["result"]["contents"][0]
        self.assertEqual(resource["mimeType"],normal_ui.MIME)
        self.assertIn("sendFollowUpMessage",resource["text"])
        r=bridge.dispatch(self.q,l,{"id":6,"method":"tools/call","params":{"name":"batch_watch","arguments":{"batch_id":b,"auto_resume":True}}})["result"]
        ticket=r["_meta"]["acp_ui_ticket"];self.assertNotIn(ticket,r["content"][0]["text"]);self.assertNotIn("ticket",r["structuredContent"])
        self.assertEqual(r["structuredContent"]["batch_id"],b)
if __name__=="__main__":unittest.main()
