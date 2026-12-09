"""Native, isolated deterministic workload benchmark. No LLM/provider calls."""
import argparse,json,sys,tempfile,threading,time,statistics
from pathlib import Path
import psutil,bridge

def pct(xs,p):
    if not xs:return None
    xs=sorted(xs);i=(len(xs)-1)*p;a=int(i);return xs[a]+(xs[min(a+1,len(xs)-1)]-xs[a])*(i-a)

def run(n,mode):
    with tempfile.TemporaryDirectory(prefix="acp-bench-") as t:
        root=Path(t);state=root/"state";state.mkdir();work={}
        for i in range(n):
            p=root/("w"+str(i));p.mkdir();work[p.name]=str(p)
        c={"workers":2,"timeout_seconds":10,"state_dir":str(state),"workspaces":work,"default_adapter":"fixture","adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c","import time; time.sleep(.45); print('FIXTURE_OK')","{prompt}"]}}}
        if mode=="adaptive":
            c["adaptive_scheduler"]={"minimum":2,"maximum":None}
            c["workload_profiles"]={k:"llm" for k in work}
        q=bridge.Queue(c)
        for k in work:q.submit(k,"fixture","bench-"+k+"-key")
        errors=[]
        def worker():
            try:bridge.worker(c,once=True)
            except Exception as e:errors.append(type(e).__name__+": "+str(e))
        start=time.monotonic();thread=threading.Thread(target=worker);thread.start()
        peak=0;cpu=[];ram=[]
        while thread.is_alive():
            peak=max(peak,q.info()["running"]);cpu.append(psutil.cpu_percent());ram.append(psutil.virtual_memory().percent);time.sleep(.1)
        thread.join();elapsed=time.monotonic()-start
        with q.db() as d:
            rows=d.execute("SELECT j.id,j.status,j.created,j.finished,j.answer,w.started FROM jobs j LEFT JOIN job_watchdog w ON w.job=j.id").fetchall()
        ok=[x for x in rows if x["status"]=="SUCCEEDED" and x["answer"].strip()=="FIXTURE_OK"]
        waits=[max(0,x["started"]-x["created"]) for x in ok if x["started"] is not None]
        results={"mode":mode,"jobs":n,"succeeded":len(ok),"unique_ids":len(set(x["id"] for x in rows)),"peak_running":peak,"makespan_s":round(elapsed,3),"jobs_per_s":round(len(ok)/elapsed,3),"queue_mean_s":statistics.mean(waits) if waits else None,"queue_p50_s":pct(waits,.5),"queue_p95_s":pct(waits,.95),"host_cpu_mean_pct":statistics.mean(cpu) if cpu else None,"host_cpu_peak_pct":max(cpu,default=None),"host_ram_peak_pct":max(ram,default=None),"errors":errors,"actual_host_metrics":True,"workload":"real Python child sleep .45s; not LLM throughput"}
        return results
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("sizes",nargs="+",type=int);p.add_argument("--output",required=True);a=p.parse_args()
    out=[]
    for n in a.sizes:
        if not 1<=n<=64:raise SystemExit("fixture size 1..64")
        for mode in ("fixed2","adaptive"):
            row=run(n,mode);out.append(row);print(json.dumps(row),flush=True)
    Path(a.output).write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    if any(r["succeeded"]!=r["jobs"] or r["errors"] or r["unique_ids"]!=r["jobs"] for r in out):raise SystemExit("BENCHMARK_INCOMPLETE")
