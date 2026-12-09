"""REC-06: real bridge stdio, worker process, owned child crash and restart.

All state and receipts are private temporary fixtures, not production.
"""
import json,os,queue,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
import bridge,recovery_controller as rec,recovery_fixture as fixture

HERE=Path(__file__).resolve().parent
LEGACY='''import json,sys
for line in sys.stdin:
    r=json.loads(line)
    if "id" not in r:continue
    result={"tools":[]} if r.get("method")=="tools/list" else {}
    print(json.dumps({"jsonrpc":"2.0","id":r["id"],"result":result}),flush=True)
'''
WORKER='''import sys
import bridge,recovery_controller as rec
original=rec.child_argv
def injected(db,job,epoch):
    if epoch!=1:return original(db,job,epoch)
    code="""import sys,time,os
sys.path.insert(0,sys.argv[1])
import recovery_fixture as f
db,job=sys.argv[2:4]
time.sleep(.3)
for i in range(1,4):
    with f.transaction(db) as d:f.commit_unit(d,job,1,i)
with f.transaction(db) as d:
    f.commit_unit(d,job,1,4)
    os._exit(73)
"""
    return [sys.executable,"-I","-B","-c",code,sys.argv[2],str(db),job]
rec.child_argv=injected
bridge.worker(bridge.load(sys.argv[1]))
'''
class TestRecoveryMCP(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        p=Path(self.temp.name).resolve();(p/"test").mkdir();(p/"state").mkdir()
        self.path=p/"config.json"
        self.c={"enabled":True,"workers":1,"timeout_seconds":10,"state_dir":str(p/"state"),
                "workspaces":{"test":str(p/"test")},"recoverable_fixture_workspace":"test",
                "default_adapter":"pax","adapters":{"pax":{"session_mode":"none","start":[sys.executable,"-c","print('ordinary')","{prompt}"]}},
                "legacy_argv":[sys.executable,"-u","-c",LEGACY]}
        self.path.write_text(json.dumps(self.c),encoding="utf-8")
        self.q=bridge.Queue(bridge.load(self.path))
    def spawn(self,args,pipe=False):
        p=subprocess.Popen(args,cwd=HERE,stdin=subprocess.PIPE if pipe else subprocess.DEVNULL,stdout=subprocess.PIPE if pipe else subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding="utf-8")
        def cleanup():
            if p.poll() is None:p.terminate()
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)
            if p.stdin:p.stdin.close()
            if p.stdout:p.stdout.close()
        self.addCleanup(cleanup)
        return p
    def test_opt_in_and_compatible_worker(self):
        disabled=dict(self.c);disabled.pop("recoverable_fixture_workspace")
        q=bridge.Queue(disabled)
        with self.assertRaises(PermissionError):rec.submit(q,7,"a"*64,"recover-0001")
        with self.assertRaisesRegex(ValueError,"Compatible"):rec.submit(self.q,7,"a"*64,"recover-0001")
        with self.assertRaises(ValueError):rec.enabled(dict(self.c,recoverable_fixture_workspace="other"))
    def test_real_stdio_worker_crash_resume(self):
        worker=self.spawn([sys.executable,"-B","-c",WORKER,str(self.path),str(HERE)])
        server=self.spawn([sys.executable,"-B",str(HERE/"bridge.py"),"--config",str(self.path),"serve"],True)
        lines=queue.Queue()
        def read():
            for line in server.stdout:lines.put(line)
            lines.put(None)
        threading.Thread(target=read,daemon=True).start()
        request_id=0
        def rpc(method,params=None):
            nonlocal request_id
            request_id+=1
            server.stdin.write(json.dumps({"jsonrpc":"2.0","id":request_id,"method":method,"params":params or {}})+"\n");server.stdin.flush()
            line=lines.get(timeout=20);self.assertIsNotNone(line,"MCP process exited")
            result=json.loads(line);self.assertEqual(result["id"],request_id);return result["result"]
        def call(name,arguments=None,error=False):
            result=rpc("tools/call",{"name":name,"arguments":arguments or {}})
            self.assertEqual(bool(result.get("isError")),error,result)
            return result if error else json.loads(result["content"][0]["text"])
        names={t["name"] for t in rpc("tools/list")["tools"]}
        self.assertIn("agent_submit_recoverable",names)
        end=time.monotonic()+20
        while time.monotonic()<end:
            if call("agent_info")["worker_alive"]:break
            time.sleep(.1)
        else:self.fail("Worker did not start")
        args={"total":7,"input_sha256":"b"*64,"idempotency_key":"recovery-mcp-0001"}
        a=call("agent_submit_recoverable",args)
        self.assertEqual(a["adapter"],rec.ADAPTER)
        b=call("agent_submit_recoverable",args)
        self.assertEqual((a["id"],a["session"]),(b["id"],b["session"]))
        call("agent_submit_recoverable",dict(args,total=8),error=True)
        end=time.monotonic()+45
        while time.monotonic()<end:
            j=call("agent_status",{"job_id":a["id"]})
            if j["status"] not in ("QUEUED","RUNNING"):break
            time.sleep(.1)
        else:self.fail("Recoverable job did not finish")
        self.assertEqual(j["status"],"SUCCEEDED",j)
        self.assertEqual(j["session"],a["session"])
        p=j["recovery_profile"]
        self.assertEqual((p["completed"],p["total"],p["attempts"],p["epoch"]),(7,7,1,2))
        self.assertEqual([x["exit_code"] for x in p["executions"]],[73,0])
        self.assertTrue(all(x["phase"]=="EXITED" and x["pid"] and x["exited"]>=x["launched"] for x in p["executions"]))
        self.assertEqual(call("agent_result",{"job_id":a["id"]})["answer"],"RECOVERABLE_FIXTURE_OK")
        with self.q.db() as d:
            self.assertEqual(d.execute("SELECT COUNT(*) FROM jobs WHERE adapter=?",(rec.ADAPTER,)).fetchone()[0],1)
            self.assertEqual(fixture.verified_prefix(d,a["id"]),7)
            self.assertEqual(d.execute("SELECT COUNT(*) FROM fixture_receipts WHERE job_id=?",(a["id"],)).fetchone()[0],7)
        self.assertEqual(call("agent_info")["default_adapter"],"pax")
        print("REC06_REAL_STDIO_PASS same_job_session=True exit_codes=73,0 unique_receipts=7",flush=True)

    def test_unknown_supervisor_exit_never_replays(self):
        self.q.heartbeat()
        a=rec.submit(self.q,7,"b"*64,"recovery-unknown-001")
        j=self.q.claim(durable=True);self.assertEqual(j["id"],a["id"])
        self.q.mark_launching(j)
        # Unknown ownership at launch is never considered safe, even for fixed profile.
        self.q.recover()
        self.assertEqual(self.q.status(a["id"])["status"],"INTERRUPTED")
        self.assertIsNone(self.q.claim(durable=True))
        self.assertIn("test",self.q.info()["blocked_workspaces"])
if __name__=="__main__":unittest.main()
