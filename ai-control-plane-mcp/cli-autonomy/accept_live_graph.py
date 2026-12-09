"""Read-only-result live graph probe using existing installed worker and a fresh stdio proxy."""
import json,os,subprocess,sys,time
from pathlib import Path
base=Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"
p=subprocess.Popen([sys.executable,str(base/"bridge.py"),"--config",str(base/"config.json"),"serve"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8")
i=0
def rpc(method,params):
    global i
    i+=1
    p.stdin.write(json.dumps({"jsonrpc":"2.0","id":i,"method":method,"params":params})+"\n");p.stdin.flush()
    row=json.loads(p.stdout.readline());r=row["result"]
    if r.get("isError"):raise RuntimeError(r["content"][0]["text"])
    return r
def call(name,args):
    return json.loads(rpc("tools/call",{"name":name,"arguments":args})["content"][0]["text"])
try:
    rpc("initialize",{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"live-graph-probe","version":"1"}})
    p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n');p.stdin.flush()
    info=call("agent_info",{})
    assert info["version"]=="2.4.1-rc1" and info["scheduler_mode"]=="adaptive" and info["max_workers"] is None and info["worker_alive"]
    print("FRESH_PROXY_PASS",info["version"],flush=True)
    if info["running"] or info["pending"]:raise SystemExit("Skip fixture: other jobs active")
    g=call("agent_submit_graph",{"idempotency_key":"acp-v241-live-graph-20261208","nodes":[{"name":"first","workspace":"test","prompt":"Responde únicamente ACP_GRAPH_FIRST_OK. No uses herramientas ni modifiques archivos."},{"name":"second","workspace":"test","prompt":"Responde únicamente ACP_GRAPH_SECOND_OK. No uses herramientas ni modifiques archivos.","depends_on":["first"]}]})
    print("GRAPH_ID",g["graph_id"],"JOBS",[(n["name"],n["job_id"],n["status"]) for n in g["nodes"]],flush=True)
    # Never cancel a legitimate production job if the acceptance probe expires.
    end=time.monotonic()+105
    while time.monotonic()<end:
        g=call("agent_graph_status",{"graph_id":g["graph_id"]})
        states={n["name"]:n["status"] for n in g["nodes"]}
        if states["second"]=="RUNNING" and states["first"]!="SUCCEEDED":raise RuntimeError("Dependency violated")
        if all(s not in ("QUEUED","RUNNING") for s in states.values()):
            for n in g["nodes"]:
                result=call("agent_result",{"job_id":n["job_id"]})
                print("RESULT",n["name"],result["status"],result["code"],result.get("answer","").strip(),flush=True)
            if states=={"first":"SUCCEEDED","second":"SUCCEEDED"}:print("LIVE_GRAPH_PASS",flush=True);break
            raise RuntimeError("Live graph failed")
        time.sleep(2)
    else:print("LIVE_GRAPH_PENDING",states,flush=True)
finally:
    p.stdin.close()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill()
