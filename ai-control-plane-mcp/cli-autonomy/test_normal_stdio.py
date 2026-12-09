"""Real STDIO bridge + actual local worker, no production state or ChatGPT traffic."""
import json,queue,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
import bridge
HERE=Path(__file__).resolve().parent
LEGACY="""import json,sys
for line in sys.stdin:
    r=json.loads(line)
    if "id" in r:
        result={"tools":[{"name":"legacy"+str(i)} for i in range(31)]} if r.get("method")=="tools/list" else {}
        print(json.dumps({"jsonrpc":"2.0","id":r["id"],"result":result}),flush=True)
"""
class NormalStdio(unittest.TestCase):
    def test_real_worker_and_reopened_stdio(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name);(root/"state").mkdir();(root/"test").mkdir()
        config=root/"config.json";c={"enabled":True,"workers":1,"timeout_seconds":15,"state_dir":str(root/"state"),
          "workspaces":{"test":str(root/"test")},"default_adapter":"pax","adapters":{"pax":{"session_mode":"assigned",
          "start":[sys.executable,"-c","import sys,time;time.sleep(.8);print(sys.argv[1])","{prompt}","{session}"],
          "resume":[sys.executable,"-c","print('resume')","{session}","{prompt}"]}},
          "legacy_argv":[sys.executable,"-u","-c",LEGACY],"normal_batches":{"workspaces":["test"]}}
        config.write_text(json.dumps(c));q=bridge.Queue(bridge.load(config))
        def spawn(mode,pipe=False):
            p=subprocess.Popen([sys.executable,"-B",str(HERE/"bridge.py"),"--config",str(config),mode],cwd=HERE,
               stdin=subprocess.PIPE if pipe else subprocess.DEVNULL,stdout=subprocess.PIPE if pipe else subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding="utf-8")
            def close():
                if p.stdin and not p.stdin.closed:p.stdin.close()
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    p.terminate()
                    try:p.wait(timeout=3)
                    except subprocess.TimeoutExpired:p.kill();p.wait(timeout=3)
                if p.stdout and not p.stdout.closed:p.stdout.close()
            self.addCleanup(close)
            return p,close
        worker,_=spawn("worker")
        def connect():
            p,close=spawn("serve",True);lines=queue.Queue()
            def reader():
                for line in p.stdout:lines.put(line)
                lines.put(None)
            threading.Thread(target=reader,daemon=True).start()
            rid=0
            def rpc(method,params=None):
                nonlocal rid
                rid+=1;p.stdin.write(json.dumps({"jsonrpc":"2.0","id":rid,"method":method,"params":params or {}})+"\n");p.stdin.flush()
                line=lines.get(timeout=25);self.assertIsNotNone(line,"STDIO exited")
                r=json.loads(line);self.assertEqual(r["id"],rid);return r["result"]
            def call(name,args=None,error=False):
                r=rpc("tools/call",{"name":name,"arguments":args or {}})
                self.assertEqual(bool(r.get("isError")),error,r)
                return r if error else json.loads(r["content"][0]["text"])
            return rpc,call,close
        rpc,call,close=connect();self.assertEqual(len(rpc("tools/list")["tools"]),54)
        end=time.monotonic()+10
        while time.monotonic()<end:
            if call("agent_info")["worker_alive"]:break
            time.sleep(.1)
        else:self.fail("Worker did not start")
        args={"idempotency_key":"normal-stdio-unique","nodes":[{"name":"first","workspace":"test","prompt":"ONE"},{"name":"second","workspace":"test","prompt":"TWO","depends_on":["first"]}]}
        b=call("batch_submit",args)["batch_id"]
        call("batch_results",{"batch_id":b},error=True)
        close() # originating STDIO session lost before completion
        rpc,call,close2=connect()
        self.assertEqual(call("batch_submit",args)["batch_id"],b)
        end=time.monotonic()+20
        while time.monotonic()<end:
            s=call("batch_wait",{"batch_id":b,"wait_seconds":2})
            if s["state"]=="COMPLETE":break
        else:self.fail("Batch did not complete")
        self.assertEqual(s["counts"],{"SUCCEEDED":2})
        r=call("batch_results",{"batch_id":b});answers=[json.loads(r["result_json_fragment"])["answer"].strip()]
        r=call("batch_results",dict(batch_id=b,**r["next"]));answers.append(json.loads(r["result_json_fragment"])["answer"].strip())
        self.assertCountEqual(answers,["ONE","TWO"])
        self.assertTrue(call("batch_ack",{k:s[k] for k in ("batch_id","event_id","result_digest")})["review_acknowledged"])
        self.assertEqual(len(q.list()),2)
        print("NORMAL_STDIO_RECONNECT_PASS all=2 partial_output=denied duplicate_jobs=0",flush=True)
if __name__=="__main__":unittest.main()
