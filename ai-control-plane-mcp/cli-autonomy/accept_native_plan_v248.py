"""Bounded native CLI plan qualification; isolated config, jobs and workspace."""
import argparse,json,os,subprocess,sys,tempfile,time
from pathlib import Path
import psutil,bridge
def main(adapter,limit):
    base=Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"
    with tempfile.TemporaryDirectory(prefix="acp-plan-v248-",ignore_cleanup_errors=True) as t:
        root=Path(t).resolve();work=root/"work";work.mkdir();(root/"state").mkdir()
        raw=json.loads((base/"config.json").read_text(encoding="utf-8-sig"))
        # Copy only necessary CLI command templates into an isolated state/config.
        c={"enabled":True,"workers":1,"timeout_seconds":30,"state_dir":str(root/"state"),
           "workspaces":{"test":str(work)},"default_adapter":adapter,"preferred_adapter":adapter,
           "adapters":{adapter:raw["adapters"][adapter]},"legacy_argv":[sys.executable]}
        cfg=root/"config.json";cfg.write_text(json.dumps(c),encoding="utf-8")
        q=bridge.Queue(bridge.load(cfg))
        p=subprocess.Popen([sys.executable,"-B",str(Path(bridge.__file__).resolve()),"--config",str(cfg),"worker"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        proc=psutil.Process(p.pid);born=proc.create_time()
        def poll(job,limit):
            until=time.monotonic()+limit
            while time.monotonic()<until:
                if p.poll() is not None:raise RuntimeError("Isolated worker exited")
                s=q.status(job,True)
                if s["status"] not in ("QUEUED","RUNNING"):return s
                time.sleep(.25)
            raise TimeoutError("Isolated CLI qualification exceeded bound")
        try:
            until=time.monotonic()+5
            while time.monotonic()<until:
                info=q.info()
                if info["worker_alive"] and info["worker_identity"]["pid"]==p.pid:break
                time.sleep(.1)
            else:raise RuntimeError("Isolated worker heartbeat unavailable")
            prompt=("Complete exactly three independent deliverables in the current temporary workspace. "
                    "Deliverable 1: create a.txt with exactly A and read it back. "
                    "Deliverable 2: create b.txt with exactly B and read it back. "
                    "Deliverable 3: create c.txt with exactly C and read it back. "
                    "Execute in order and verify each before the next. File tools and the job-local ACP progress reporter are permitted. "
                    "Do not touch any other workspace or create other project files. Respond only ACP_PLAN_NATIVE_OK.")
            j=q.submit("test",prompt,"native-plan-248-001",adapter=adapter,progress_plan_enabled=True)
            s=poll(j["id"],limit)
            u=s.get("reported_units") or {}
            files=all((work/(n+".txt")).is_file() and (work/(n+".txt")).read_text(encoding="utf-8")==v for n,v in zip("abc","ABC"))
            ok=s["status"]=="SUCCEEDED" and s.get("answer","").strip()=="ACP_PLAN_NATIVE_OK" and files and u.get("unit")=="planned_tasks" and u.get("total")==u.get("completed")==3
            print(json.dumps({"adapter":adapter,"status":s["status"],"exit":s["code"],"artifacts_verified":files,"exact_answer":s.get("answer","").strip()=="ACP_PLAN_NATIVE_OK","reported_units":{k:u.get(k) for k in ("completed","total","unit","phase")},"plan_qualification":"PASS" if ok else "NO_GO"}),flush=True)
            if not ok:return 1
            j=q.submit("test","Respond only ACP_NO_TOOLS_OK. Do not call any tools, execute commands or read or write files.","native-plan-248-002",adapter=adapter,progress_plan_enabled=True)
            s=poll(j["id"],min(limit,30))
            ok=s["status"]=="SUCCEEDED" and s.get("answer","").strip()=="ACP_NO_TOOLS_OK" and not s.get("reported_units") and s.get("watchdog",{}).get("steps",0)==0
            print(json.dumps({"adapter":adapter,"exact_no_tools":"PASS" if ok else "NO_GO","status":s["status"],"no_reported_units":not s.get("reported_units")}),flush=True)
            return 0 if ok else 1
        except TimeoutError:
            result=q.status(j["id"],True) if "j" in locals() else {}
            units=result.get("reported_units") or {}
            print(json.dumps({"adapter":adapter,"qualification":"TIMEOUT","status":result.get("status"),"completed":units.get("completed"),"total":units.get("total"),"verified_files":sum((work/(n+".txt")).is_file() and (work/(n+".txt")).read_text(encoding="utf-8")==v for n,v in zip("abc","ABC")),"isolated":True}),flush=True);return 2
        finally:
            if p.poll() is None and proc.create_time()==born:
                children=proc.children(recursive=True)
                for x in reversed(children):
                    try:x.terminate()
                    except psutil.NoSuchProcess:pass
                proc.terminate()
                _,alive=psutil.wait_procs(children+[proc],timeout=3)
                for x in alive:
                    try:x.kill()
                    except psutil.NoSuchProcess:pass
                psutil.wait_procs(alive,timeout=2)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--adapter",required=True,choices=("forge","pax"));a.add_argument("--limit",type=int,default=35);args=a.parse_args()
    if not 10<=args.limit<=300:a.error("--limit must be 10..300")
    sys.exit(main(args.adapter,args.limit))
