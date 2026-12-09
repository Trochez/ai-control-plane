"""Bounded real Forge qualification in a separate fixture queue. No live config change."""
import json,os,subprocess,sys,tempfile,time
from pathlib import Path
import psutil,bridge
base=Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"
with tempfile.TemporaryDirectory(prefix="acp-forge-v242-",ignore_cleanup_errors=True) as t:
    root=Path(t);(root/"work").mkdir();(root/"state").mkdir()
    c=json.loads((base/"config.json").read_text(encoding="utf-8-sig"))
    c.update(workspaces={"test":str(root/"work")},state_dir=str(root/"state"),default_adapter="forge",workers=1)
    for k in ("adaptive_scheduler","workspace_resources","workload_profiles"):c.pop(k,None)
    config=root/"config.json";config.write_text(json.dumps(c),encoding="utf-8")
    q=bridge.Queue(bridge.load(config));j=q.submit("test","Create file lifecycle-proof.txt with exactly ACP_FORGE_V242_OK and read it back to verify using file tools. Do not modify any other file. Respond only ACP_FORGE_V242_OK.","forge-v242-fixture")
    p=subprocess.Popen([sys.executable,str(Path(bridge.__file__).resolve()),"--config",str(config),"once"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:p.wait(timeout=42)
    except subprocess.TimeoutExpired:
        try:
            proc=psutil.Process(p.pid);children=proc.children(recursive=True)
            for x in reversed(children):
                try:x.terminate()
                except psutil.NoSuchProcess:pass
            proc.terminate()
            psutil.wait_procs(children+[proc],timeout=3)
        except psutil.NoSuchProcess:pass
        print("FORGE_FIXTURE_TIMEOUT: bounded test only; no live job touched",flush=True)
        sys.exit(2)
    r=q.status(j["id"],True)
    print("FORGE_STATUS",r["status"],"EXIT",r["code"],"ANSWER",r.get("answer","").strip(),flush=True)
    if r["status"]=="SUCCEEDED" and (root/"work"/"lifecycle-proof.txt").is_file() and (root/"work"/"lifecycle-proof.txt").read_text()=="ACP_FORGE_V242_OK":
        life=r.get("lifecycle",{});records=life.get("checkpoints",[])
        import hashlib
        expected=hashlib.sha256(b"ACP_FORGE_V242_OK").hexdigest()
        print("CHECKPOINTS",life.get("checkpoint_count"),"ARTIFACT_HASH_MATCH",any(x.get("artifact_hash")==expected for x in records),flush=True)
        if not any(x.get("artifact_hash")==expected for x in records):raise SystemExit("File verified but native checkpoint evidence missing")
        print("FORGE_V242_ACCEPT=PASS",flush=True)
    else:
        err=r.get("error","") or ""
        print("PROVIDER_RATE_LIMIT",any(x in err.lower() for x in ("429","model_cooldown","rate_limit","provider unavailable")),flush=True)
        sys.exit(1)
