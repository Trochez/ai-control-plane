import contextlib,json,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import bridge
from normal_batches import Normal,chat_url
from normal_chat_resume import attempt,navigation_block,persist_hold
from normal_chat_notice import pending
from batch_events import transaction

URL="https://chatgpt.com/c/6b138f2f-0418-83e9-83f4-3a394d2dcda5"
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);(p/"state").mkdir();(p/"a").mkdir();(p/"b").mkdir()
        self.c={"enabled":True,"workers":2,"timeout_seconds":10,"state_dir":str(p/"state"),"workspaces":{"a":str(p/"a"),"b":str(p/"b")},"default_adapter":"pax","adapters":{"pax":{"session_mode":"assigned","start":[sys.executable,"-c","import sys;print(sys.argv[1])","{prompt}","{session}"],"resume":[sys.executable,"-c","import sys;print(sys.argv[1])","{prompt}","{session}"]}},"legacy_argv":[sys.executable],"normal_batches":{"workspaces":["a","b"],"browser_chats":[URL],"browser_delay_seconds":60}}
        self.q=bridge.Queue(self.c);self.q.heartbeat();self.n=Normal(self.q)
    def nodes(self):return [{"name":"a","workspace":"a","prompt":"ONE"},{"name":"b","workspace":"b","prompt":"TWO","depends_on":["a"]}]
    def submit(self,idem="batch1",url=URL):
        return self.n.submit(self.nodes(),idem,origin_url=url)["batch_id"]
    def complete(self):
        bridge.run_job(self.q,self.q.claim());bridge.run_job(self.q,self.q.claim())
    def test_complete_only(self):
        b=self.submit()
        self.assertEqual(self.n.wait(b,0)["state"],"SEALED")
        bridge.run_job(self.q,self.q.claim())
        self.assertEqual(self.n.wait(b,0)["state"],"SEALED")
        with self.assertRaises(ValueError):self.n.results(b)
        self.assertIsNone(self.n.claim_browser(now=time.time()+10000))
        bridge.run_job(self.q,self.q.claim())
        result=self.n.results(b);vals=[json.loads(result["result_json_fragment"])["answer"].strip()]
        result=self.n.results(b,**result["next"]);vals.append(json.loads(result["result_json_fragment"])["answer"].strip())
        self.assertCountEqual(vals,["ONE","TWO"]);self.assertIsNone(result["next"])
        self.assertEqual(self.n.ack(b,result["event_id"],result["result_digest"])["review_acknowledged"],True)
        self.assertIsNone(self.n.claim_browser(now=time.time()+10000))
    def test_browser_once_and_restart(self):
        b=self.submit();self.complete();self.n.tick()
        self.assertIsNone(self.n.claim_browser())
        item=self.n.claim_browser(now=time.time()+1000);self.assertEqual(item["url"],URL);self.assertEqual(item["batch_id"],b)
        self.assertIsNone(Normal(self.q).claim_browser(now=time.time()+2000))
        self.n.browser_finish(b,"UNCONFIRMED")
        self.assertFalse(self.n.status(b)["review_acknowledged"])
        self.assertIsNone(self.n.claim_browser(now=time.time()+10000))
    def test_wrong_url_and_duplicate(self):
        b=self.submit()
        self.assertEqual(self.submit(),b)
        with self.assertRaises(ValueError):self.submit(url=None)
        self.assertEqual(len(self.q.list()),2)
        for url in ("https://evil.example/c/6b138f2f-0418-83e9-83f4-3a394d2dcda5","https://chatgpt.com/","https://chatgpt.com@evil.example/c/6b138f2f-0418-83e9-83f4-3a394d2dcda5",URL+"?redirect=evil"):
            with self.assertRaises(ValueError):chat_url(url)
    def test_extension_route_exclusive_and_immutable(self):
        self.c["workspaces"]["test"]=self.c["workspaces"]["a"]
        self.c["normal_batches"]["workspaces"]=["test"]
        self.q=bridge.Queue(self.c);self.q.heartbeat();self.n=Normal(self.q)
        nodes=[{"name":"one","workspace":"test","prompt":"ONE"}]
        b=self.n.submit(nodes,"extension-new",origin_url=URL,browser_resume=True)["batch_id"]
        self.assertEqual(self.n.submit(nodes,"extension-new",origin_url=URL,browser_resume=True)["batch_id"],b)
        with self.assertRaises(ValueError):self.n.submit(nodes,"extension-new",origin_url=URL)
        with self.assertRaises(ValueError):self.n.submit(nodes,"wrong-origin",origin_url=None,browser_resume=True)
        bridge.run_job(self.q,self.q.claim());self.n.tick()
        s=self.n.status(b);self.assertEqual(s["state"],"COMPLETE");self.assertEqual(s["browser_state"],"EXTENSION_ONLY")
        self.assertIsNone(self.n.claim_browser(now=time.time()+10000))
        old=self.n.submit(nodes,"legacy",origin_url=URL)["batch_id"]
        with self.assertRaises(ValueError):self.n.submit(nodes,"legacy",origin_url=URL,browser_resume=True)
        self.assertNotEqual(old,b)
    def test_bridge_discovery_and_rpc(self):
        class Legacy:
            def call(self,r):return {"result":{"tools":[{"name":"legacy"+str(i)} for i in range(31)]}}
        l=Legacy()
        r=bridge.dispatch(self.q,l,{"method":"tools/list","id":1})
        self.assertEqual(len(r["result"]["tools"]),54)
        r=bridge.dispatch(self.q,l,{"method":"tools/call","id":2,"params":{"name":"batch_submit","arguments":{"nodes":self.nodes(),"idempotency_key":"rpc-test"}}})
        self.assertFalse(r["result"].get("isError"),r)
        b=json.loads(r["result"]["content"][0]["text"])["batch_id"]
        self.complete()
        r=bridge.dispatch(self.q,l,{"method":"tools/call","id":3,"params":{"name":"batch_wait","arguments":{"batch_id":b,"wait_seconds":0}}})
        self.assertEqual(json.loads(r["result"]["content"][0]["text"])["state"],"COMPLETE")
    def test_recover_dispatch_gap(self):
        with patch.object(self.n.l,"add",side_effect=RuntimeError("crash after graph commit")):
            with self.assertRaises(RuntimeError):self.submit()
        self.assertEqual(len(self.q.list()),2)
        Normal(self.q).tick()
        self.assertEqual(len(self.q.list()),2)
        b=self.submit()
        self.assertEqual(self.n.status(b)["state"],"SEALED")
    def test_background_tick_completes_without_poll_and_survives_restart(self):
        b=self.submit();self.complete()
        restarted=Normal(self.q);restarted.tick()
        status=restarted.status(b)
        self.assertEqual(status["state"],"COMPLETE")
        self.assertEqual(status["lifecycle"],"COMPLETE")
        self.assertIsInstance(status["lifecycle_at"],float)
        self.assertEqual(len(self.q.list()),2)
    def test_background_tick_isolates_transient_batch_error(self):
        first=self.submit("first");second=self.submit("second")
        with patch.object(self.n,"recover",side_effect=[RuntimeError("temporary"),None]):self.n.tick()
        self.assertEqual(self.n.status(second)["state"],"SEALED")
        self.n.tick()
        self.assertEqual(self.n.status(first)["state"],"SEALED")
        self.assertEqual(len(self.q.list()),4)
    def test_background_tick_handles_two_chats_and_expiry_without_duplicate_claims(self):
        first=self.submit("chat-one");second=self.submit("chat-two",url=URL)
        self.complete();self.complete();self.n.tick()
        self.assertEqual(self.n.status(first)["state"],"COMPLETE")
        self.assertEqual(self.n.status(second)["state"],"COMPLETE")
        now=time.time()+1000
        self.assertEqual(len(pending(self.n,now)),2)
        claimed=[self.n.claim_browser(now=now),self.n.claim_browser(now=now)]
        self.assertEqual({x["batch_id"] for x in claimed},{first,second})
        self.assertIsNone(self.n.claim_browser(now=now))
    def test_no_browser_for_unregistered_chat(self):
        b=self.submit(url="https://chatgpt.com/c/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");self.complete();self.n.tick()
        self.assertEqual(self.n.status(b)["state"],"COMPLETE")
        self.assertIsNone(self.n.claim_browser(now=time.time()+10000))
    def test_ack_after_claim_prevents_reminder(self):
        b=self.submit();self.complete();self.n.tick();item=self.n.claim_browser(now=time.time()+1000)
        self.assertTrue(self.n.browser_pending(b))
        s=self.n.status(b);self.n.ack(b,s["event_id"],s["result_digest"])
        self.assertFalse(self.n.browser_pending(b))
    def test_manual_inbox_keeps_uncertain_results_without_ack(self):
        b=self.submit();self.complete();self.n.tick()
        now=time.time()+1000
        self.assertEqual(len(pending(self.n,now)),1)
        item=self.n.claim_browser(now=now)
        self.n.browser_finish(b,"UNCONFIRMED")
        rows=pending(self.n,now)
        self.assertEqual([r["id"] for r in rows],[b])
        self.assertEqual(rows[0]["browser_state"],"UNCONFIRMED")
        self.assertFalse(self.n.status(b)["review_acknowledged"])
        s=self.n.status(b);self.n.ack(b,s["event_id"],s["result_digest"])
        self.assertEqual(pending(self.n,now),[])
    def test_challenge_fail_closed_and_hold(self):
        page=Mock();page.title.return_value="Just a moment..."
        self.assertEqual(navigation_block(page),"HUMAN_VERIFICATION")
        response=Mock();response.status=403
        self.assertEqual(navigation_block(page,response),"ACCESS_RESTRICTED")
        page.title.return_value="ChatGPT"
        page.get_by_text.return_value.first.is_visible.return_value=False
        self.assertIsNone(navigation_block(page))
        persist_hold(self.q,"HUMAN_VERIFICATION")
        p=self.q.path.parent/"normal-chat-browser-hold.json"
        self.assertEqual(json.loads(p.read_text())["reason"],"HUMAN_VERIFICATION")
        persist_hold(self.q,"OTHER")
        self.assertEqual(json.loads(p.read_text())["reason"],"HUMAN_VERIFICATION")
    def test_browser_guard(self):
        page=Mock();page.url=URL
        composer=Mock();composer.count.return_value=1;composer.is_visible.return_value=True;composer.is_editable.return_value=True
        composer.inner_text.side_effect=["","message"]
        send=Mock();send.count.return_value=1;send.is_visible.return_value=True;send.is_enabled.return_value=True
        stop=Mock();stop.count.return_value=0
        page.locator.side_effect=lambda x:{"#prompt-textarea":composer,'button[data-testid="send-button"]':send,'button[data-testid="stop-button"]':stop}[x]
        self.assertEqual(attempt(page,URL,"message"),"SEND_ATTEMPTED");send.click.assert_called_once()
        send.reset_mock();self.assertEqual(attempt(page,URL,"message",lambda:False),"UNCONFIRMED");send.click.assert_not_called()
        send.reset_mock();page.url="https://chatgpt.com/"
        self.assertEqual(attempt(page,URL,"message"),"UNCONFIRMED");send.click.assert_not_called()
        page.url=URL;composer.inner_text.side_effect=None;composer.inner_text.return_value="existing draft"
        self.assertEqual(attempt(page,URL,"message"),"UNCONFIRMED");send.click.assert_not_called()
if __name__=="__main__":unittest.main()
