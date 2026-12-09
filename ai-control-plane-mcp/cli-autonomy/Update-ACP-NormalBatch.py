"""Guarded local Windows migration for normal-chat batch candidate.

No process termination, no tunnel restart, no credential changes, no live DB
restore. Run from the reviewed clean candidate checkout. Test workspace only.
"""
import argparse,ctypes,hashlib,json,os,shutil,sqlite3,subprocess,sys,time,uuid
from pathlib import Path
import psutil
from normal_batches import chat_url,policy

HERE=Path(__file__).resolve().parent
REPO=HERE.parent.parent
BRANCH="feat/event-driven-orchestration-v25"
BASELINE="c3d4e12fad10f6a00a3f26d7a73f572c1c600b51"
REPLACE=("bridge.py","probe.py","Start-ACP-OneShot.ps1")
ADD=("batch_events.py","batch_dispatch.py","normal_batches.py","normal_chat_resume.py","monitor_compact.py")
BASE=Path(os.environ.get("LOCALAPPDATA","."))/"ACP-CLI-Autonomy-v2"
CFG=BASE/"config.json"
def run(argv,timeout=30):
    return subprocess.run(argv,capture_output=True,check=True,timeout=timeout).stdout
def git(*args):return run(["git","-C",str(REPO),*args])
def normalized(b):return b.replace(b"\r\n",b"\n")
def blob(commit,name):return git("show",commit+":ai-control-plane-mcp/cli-autonomy/"+name)
def equal(a,b):return normalized(a)==normalized(b)
def sha(data):return hashlib.sha256(data).hexdigest()
def idle(db):
    with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=5) as d:
        if d.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("Database integrity check failed")
        if d.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('RUNNING','QUEUED')").fetchone()[0]:raise ValueError("Drain all active and queued jobs")
        if d.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('INTERRUPTED','TIMED_OUT') AND id NOT IN (SELECT job FROM recovery)").fetchone()[0]:raise ValueError("Unresolved jobs must be reconciled locally")
        if d.execute("SELECT COUNT(*) FROM adaptive_reservations WHERE status='reserved'").fetchone()[0]:raise ValueError("Reservations still active")
        if d.execute("SELECT value FROM adaptive_meta WHERE key='schema_version'").fetchone()[0]!="8":raise ValueError("Expected schema 8")
def processes():
    names=[]
    bridge_path=os.path.normcase(str(BASE/"bridge.py"))
    for p in psutil.process_iter(["name","cmdline"]):
        try:
            name=(p.info["name"] or "").lower()
            if name in ("tunnel-client.exe","tunnel-client"):names.append((p.pid,"tunnel"))
            if name.startswith("python"):
                a=p.info["cmdline"]
                if a is None:raise ValueError("Cannot verify Python process identity")
                if any(os.path.normcase(x.replace("/","\\"))==bridge_path for x in a) and any(x in ("serve","worker","once") for x in a):
                    names.append((p.pid,"bridge"))
                if any(Path(x).name=="normal_chat_resume.py" for x in a[1:]):names.append((p.pid,"reminder"))
        except (psutil.NoSuchProcess,psutil.ZombieProcess):continue
    return names
def ci_gate(head):
    runs=json.loads(run(["gh","run","list","--repo","Trochez/ai-control-plane","--branch",BRANCH,"--commit",head,"--event","push","--limit","20","--json","databaseId,headSha,status,conclusion,workflowName"]))
    candidates=[r for r in runs if r["headSha"]==head and r["workflowName"]=="Research policy checks" and r["status"]=="completed" and r["conclusion"]=="success"]
    for r in candidates:
        info=json.loads(run(["gh","run","view",str(r["databaseId"]),"--repo","Trochez/ai-control-plane","--json","headSha,status,conclusion,jobs"]))
        if info["headSha"]==head and info["status"]=="completed" and info["conclusion"]=="success" and len(info["jobs"])==6 and all(j["conclusion"]=="success" for j in info["jobs"]):return r["databaseId"]
    raise ValueError("Exact candidate CI 6/6 not yet verified")
def atomic(dst,data):
    t=dst.with_name(dst.name+".new-"+uuid.uuid4().hex)
    try:
        with t.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(t,dst)
    finally:t.unlink(missing_ok=True)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--apply",action="store_true");p.add_argument("--chat-url",action="append",default=[]);a=p.parse_args()
    if os.name!="nt":raise ValueError("Windows native only")
    if a.apply and (not sys.stdin.isatty() or not ctypes.windll.shell32.IsUserAnAdmin()):raise ValueError("Use local interactive Administrator PowerShell")
    head=git("rev-parse","HEAD").decode().strip()
    if git("status","--porcelain","--untracked-files=no").strip():raise ValueError("Candidate tracked checkout dirty")
    if git("branch","--show-current").decode().strip()!=BRANCH:raise ValueError("Expected candidate branch")
    ci=ci_gate(head)
    raw=CFG.read_bytes();cfg=json.loads(raw.decode("utf-8-sig"))
    if cfg.get("normal_batches") not in (None,False) or cfg.get("recoverable_fixture_workspace") or cfg.get("progress_plan_workspaces") or cfg.get("provider_groups"):raise ValueError("Expected original qualified configuration without experimental features")
    if "test" not in cfg["workspaces"]:raise ValueError("Missing test workspace")
    db=Path(cfg["state_dir"])/"jobs-v2.sqlite3";idle(db)
    if (db.parent/"normal-batches.sqlite3").exists():raise ValueError("Existing batch ledger; do not overwrite or migrate blindly")
    for n in REPLACE:
        if not equal((BASE/n).read_bytes(),blob(BASELINE,n)):raise ValueError("Unexpected installed baseline: "+n)
    for n in ADD:
        if (BASE/n).exists():raise ValueError("Unexpected installed module: "+n)
    payload={n:(HERE/n).read_bytes() for n in REPLACE+ADD}
    if any(not equal(data,blob(head,n)) for n,data in payload.items()):raise ValueError("Candidate file differs from qualified source")
    cfg["normal_batches"]={"workspaces":["test"],"browser_chats":[chat_url(x) for x in a.chat_url],"browser_delay_seconds":120};policy(cfg)
    active=processes()
    print(json.dumps({"candidate":head,"ci":ci,"queue":"idle","existing_processes":active,"mode":"test-only","registered_chat_count":len(a.chat_url),"apply":a.apply}),flush=True)
    if not a.apply:return
    if active:raise ValueError("Close this ACP worker and tunnel locally, including old serve sessions; never terminate another project's process")
    if input("Enable test-only normal batches; type ACP_NORMAL_BATCH_INSTALL: ")!="ACP_NORMAL_BATCH_INSTALL":raise ValueError("Not authorized")
    if processes() or CFG.read_bytes()!=raw:raise ValueError("Runtime/config changed")
    idle(db)
    backup=BASE/("normal-batch-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);backup.mkdir()
    prior={n:(BASE/n).read_bytes() for n in REPLACE}
    for n,data in prior.items():atomic(backup/n,data)
    atomic(backup/"config.json",raw)
    with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=5) as src,sqlite3.connect(backup/"jobs-v2.sqlite3") as dst:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("Backup integrity failed")
    if processes() or CFG.read_bytes()!=raw:raise ValueError("Runtime/config changed during backup")
    idle(db)
    changed=[]
    try:
        for n,data in payload.items():
            atomic(BASE/n,data);changed.append(n)
        atomic(CFG,(json.dumps(cfg,ensure_ascii=True,indent=2)+"\n").encode())
        env=dict(os.environ,PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
        probe=subprocess.run([sys.executable,"-B",str(BASE/"probe.py"),str(CFG)],capture_output=True,text=True,encoding="utf-8",env=env,timeout=30)
        if probe.returncode or "MCP_DISCOVERY_PASS: 54" not in probe.stdout.splitlines():raise ValueError("Fresh local discovery failed; expected 54")
        print("MCP_DISCOVERY_PASS: 54")
    except BaseException:
        if processes():raise RuntimeError("Unexpected runtime activity; preserve backup and inspect locally: "+str(backup))
        idle(db)
        for n in changed:
            if n in prior:atomic(BASE/n,prior[n])
            else:(BASE/n).unlink(missing_ok=True)
        atomic(CFG,raw)
        print("CODE_CONFIG_ROLLBACK_COMPLETE; live DB not restored",flush=True)
        raise
    print(json.dumps({"INSTALL":"PASS","backup":str(backup),"tools":54,"runtime_started":False,"browser_started":False}),flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("NO_GO: "+str(e))
