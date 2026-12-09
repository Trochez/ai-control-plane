import io,json,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import bridge
import inactivity_watchdog as w

class TestInactivity(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name)
        self.e=w.ForgeEvidence(self.root,"s")
    def ev(self,role,b,session="s"):
        return {"type":role,"session_id":session,"message":{"content":[b]}}
    def call(self,i,name,args,error=False):
        self.e.event(self.ev("assistant",{"type":"tool_use","id":i,"name":name,"input":args}))
        return self.e.event(self.ev("user",{"type":"tool_result","tool_use_id":i,"tool_name":name,"is_error":error}))
    def test_progress_survives_wall_clock(self):
        t=[0];c=w.Inactivity(1800,lambda:t[0])
        for n in range(1,20):
            t[0]=n*1200
            self.assertEqual(c.decide(True),"RUNNING")
            c.progress()
        self.assertGreater(t[0],1800)
        t[0]+=1800
        self.assertEqual(c.decide(True),"CONFIRMING_QUIET")
        t[0]+=60;self.assertEqual(c.decide(True),"TIMED_OUT")
    def test_active_unknown_defer_and_quiet_restarts(self):
        t=[0];c=w.Inactivity(10,lambda:t[0],quiet_seconds=3)
        t[0]=100;self.assertEqual(c.decide(None),"DEFERRED_ACTIVE_OR_UNKNOWN")
        self.assertEqual(c.decide(True),"CONFIRMING_QUIET")
        t[0]=102;self.assertEqual(c.decide(False),"DEFERRED_ACTIVE_OR_UNKNOWN")
        t[0]=105;self.assertEqual(c.decide(True),"CONFIRMING_QUIET")
        t[0]=108;self.assertEqual(c.decide(True),"TIMED_OUT")
        c.progress();self.assertEqual(c.decide(True),"RUNNING")
    def test_repeated_logs_and_failed_tools(self):
        self.assertFalse(self.e.event({"type":"system","session_id":"s","subtype":"usage"}))
        self.assertFalse(self.call("1","read_file",{"path":"a"},True))
        self.assertTrue(self.call("2","read_file",{"path":"a"}))
        self.assertFalse(self.call("3","read_file",{"path":"a"}))
        self.assertTrue(self.call("4","read_file",{"path":"b"}))
        self.assertFalse(self.call("5","bash",{"command":"echo hello"}))
        self.assertEqual(self.e.count,2)
    def test_repeat_diagnostic_failure_and_clear(self):
        for i in range(4):
            self.assertFalse(self.call("failed"+str(i),"read_file",{"path":"a"},True))
        self.assertEqual(self.e.count,0)
        self.assertEqual(self.e.repeats.details()["kind"],"REPEATED_TOOL_FAILURE")
        self.assertEqual(self.e.repeats.details()["count"],4)
        self.assertTrue(self.call("next","read_file",{"path":"b"}))
        self.assertIsNone(self.e.repeats.details())
    def test_repeat_success_not_progress(self):
        self.assertTrue(self.call("first","read_file",{"path":"a"}))
        for i in range(4):
            self.assertFalse(self.call("repeat"+str(i),"read_file",{"path":"a"}))
        self.assertEqual(self.e.count,1)
        self.assertEqual(self.e.repeats.details()["kind"],"REPEATED_TOOL_COMPLETION")
    def test_repeat_bounded_and_windowed(self):
        t=[0];r=w.RepeatDiagnostic(capacity=2,threshold=2,window=10,clock=lambda:t[0])
        r.observe("a",True);t[0]=20;r.observe("a",True)
        self.assertIsNone(r.details())
        r.observe("a",True);self.assertEqual(r.details()["count"],2)
        r.observe("b",True);r.observe("c",True)
        self.assertLessEqual(len(r.calls),2)
        r.progress();self.assertIsNone(r.details())
    def test_persist_advisory_and_clear(self):
        import sqlite3
        with sqlite3.connect(":memory:") as d:
            self.assertIsNone(w.diagnostic(d,"j"))
            w.migrate(d)
            for i in range(4):
                self.call(str(i),"read_file",{"path":"a"},True)
            w.persist(d,"j",self.e.repeats.details())
            self.assertEqual(w.diagnostic(d,"j")["count"],4)
            self.assertIsNone(w.diagnostic(d,"other"))
            w.persist(d,"j",None);self.assertIsNone(w.diagnostic(d,"j"))
    def test_mutation_requires_artifact(self):
        self.assertFalse(self.call("1","write_file",{"path":"missing","content":"a"}))
        (self.root/"x").write_text("a")
        self.assertTrue(self.call("2","write_file",{"path":"x","content":"a"}))
        self.assertFalse(self.call("3","write_file",{"path":"x","content":"a"}))
        self.assertFalse(self.call("4","write_file",{"path":"x","content":"a","other":1}))
        (self.root/"x").write_text("b")
        self.assertTrue(self.call("5","write_file",{"path":"x","content":"b"}))
        self.assertFalse(self.call("6","write_file",{"path":"../x","content":"b"}))
    def test_partial_and_wrong_session(self):
        p=self.root/"out";e=self.ev("assistant",{"type":"tool_use","id":"a","name":"read_file","input":{"path":"x"}})
        p.write_text(json.dumps(e))
        self.assertFalse(self.e.consume(p))
        with p.open("a") as f:
            f.write("\n"+json.dumps(self.ev("user",{"type":"tool_result","tool_use_id":"a","is_error":False},"wrong"))+"\n")
        self.assertFalse(self.e.consume(p))
        with p.open("a") as f:f.write(json.dumps(self.ev("user",{"type":"tool_result","tool_use_id":"a","is_error":False}))+"\n")
        self.assertTrue(self.e.consume(p));self.assertFalse(self.e.consume(p))
    def test_result_contract(self):
        r={"type":"result","is_error":False,"end_reason":"final_answer","session_id":"s","result":"ok"}
        f=io.BytesIO((json.dumps({"type":"assistant"})+"\n"+json.dumps(r)+"\n").encode())
        self.assertEqual(bridge.parse_forge_stream(f,"s"),("s","ok"))
        with self.assertRaises(ValueError):bridge.parse_forge_stream(f,"other")
        with self.assertRaises(ValueError):bridge.parse_forge_stream(io.BytesIO((json.dumps(r)+"\n"+json.dumps(r)).encode()),"s")
    def test_real_long_process_not_wall_killed(self):
        import subprocess
        p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(.22)"])
        try:
            with patch.object(w.ProcessProbe,"sample",return_value=False):
                code,timeout=w.wait(p,.05,None,None,lambda *a:None,interval=.02)
            self.assertEqual((code,timeout),(0,False))
        finally:
            if p.poll() is None:p.kill();p.wait()
    def test_real_idle_process_detection(self):
        import subprocess
        p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(2)"])
        try:
            with patch.object(w.ProcessProbe,"sample",return_value=True):
                code,timeout=w.wait(p,.08,None,None,lambda *a:None,interval=.02)
            self.assertEqual((code,timeout),(None,True))
            self.assertIsNone(p.poll())
        finally:
            if p.poll() is None:p.kill();p.wait()
if __name__=="__main__":unittest.main()
