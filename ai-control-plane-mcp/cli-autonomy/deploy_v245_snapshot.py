"""Local native Windows adaptive worker upgrade; preserve existing gateway and state."""
import ctypes,hashlib,json,os,sqlite3,subprocess,sys,time,shutil,uuid
from pathlib import Path
import psutil
stage=Path(__file__).resolve().parent
base=Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2"
cfg=base/"config.json";live=base/"bridge.py"
raw=json.loads(cfg.read_text(encoding="utf-8-sig"))
db=Path(raw["state_dir"])/"jobs-v2.sqlite3"
expected={
  "bridge.py": "f91cf894962b056a506d401a6ab82fe613cea570d8d88780b986548c625c85ab",
  "scheduler_snapshot.py": "86780a17bbf250fd05d67a58ceb606e3fede4a8e86f8c868959b04204905623c",
  "probe.py": "5cb1bf782f956e4df3fdb47b40b1844f7df8a136cc39746d890e92ad458ed374",
  "Start-ACP-OneShot.ps1": "7e17e9353fb5e6dd73b69414338c19f1b46c7121a17c59f419d4f947430344ad"
}
old={
  "bridge.py": "60300c366bc21e16872ac06a143f721337535846c9933c1ccd14a0ef261be925",
  "probe.py": "08c8b3cc3562e3ae4061b6e3854149f4fd70cfe682e7e4b5416d56edf8f4c221",
  "Start-ACP-OneShot.ps1": "3cf9c0841b763ff6370a99615419ebeb0d05de28da7a78c769dce2df95cfceef"
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(p):return os.path.normcase(os.path.abspath(p))
def workers():
    found=[]
    for p in psutil.process_iter(["cmdline"]):
        try:
            a=p.info["cmdline"] or []
            if len(a)==5 and norm(a[1])==norm(live) and a[2]=="--config" and norm(a[3])==norm(cfg) and a[4]=="worker":found.append(p)
        except (OSError,psutil.NoSuchProcess,psutil.AccessDenied):pass
    return found
def conn():
    return sqlite3.connect(db.resolve().as_uri()+"?mode=rw",uri=True,timeout=10,isolation_level=None)
def atomic_copy(src,dst):
    tmp=dst.with_name(dst.name+".new-"+uuid.uuid4().hex)
    try:shutil.copy2(src,tmp);os.replace(tmp,dst)
    finally:tmp.unlink(missing_ok=True)
def start(label):
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("CONTROL_PLANE_")}
    env.update(PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    with (backup/(label+".out.log")).open("ab") as out,(backup/(label+".err.log")).open("ab") as err:
        return subprocess.Popen([sys.executable,str(live),"--config",str(cfg),"worker"],cwd=base,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,close_fds=True,creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP)
def wait_health(p,started,adaptive):
    for _ in range(45):
        if p.poll() is not None:return False
        with conn() as d:
            h=d.execute("SELECT value FROM meta WHERE key='heartbeat'").fetchone()
            m=d.execute("SELECT value FROM meta WHERE key='adaptive_runtime'").fetchone()
        if h and float(h[0])>=started and (not adaptive or (m and json.loads(m[0])["observed"]>=started)):return True
        time.sleep(.3)
    return False
def empty(d):return d.execute("SELECT count(*) FROM jobs WHERE status IN ('QUEUED','RUNNING')").fetchone()[0]==0
def elevated(pid):
    from ctypes import wintypes
    k=ctypes.WinDLL("kernel32",use_last_error=True);a=ctypes.WinDLL("advapi32",use_last_error=True)
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
    k.CloseHandle.argtypes=[wintypes.HANDLE];a.OpenProcessToken.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
    a.GetTokenInformation.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    h=k.OpenProcess(0x1000,False,pid)
    if not h:return False
    handle=wintypes.HANDLE()
    try:
        if not a.OpenProcessToken(h,8,ctypes.byref(handle)):return False
        val=wintypes.DWORD();size=wintypes.DWORD()
        return bool(a.GetTokenInformation(handle,20,ctypes.byref(val),ctypes.sizeof(val),ctypes.byref(size)) and val.value)
    finally:
        if handle.value:k.CloseHandle(handle)
        k.CloseHandle(h)
if os.name!="nt" or not ctypes.windll.shell32.IsUserAnAdmin():raise SystemExit("NO_GO: native elevated local process required")
if sha(live)!=old["bridge.py"]:raise SystemExit("NO_GO: expected exact installed 2.4.4 bridge")
for name,digest in expected.items():
    if sha(stage/name)!=digest:raise SystemExit("Candidate hash mismatch: "+name)
    dst=base/name
    if name in old:
        if sha(dst)!=old[name]:raise SystemExit("Installed hash mismatch: "+name)
    elif dst.exists():raise SystemExit("Unexpected installed module: "+name)
if not isinstance(raw.get("adaptive_scheduler"),dict) or raw["adaptive_scheduler"].get("maximum") is not None:raise SystemExit("Expected existing adaptive config")
ww=workers()
if len(ww)!=1 or ww[0].children(recursive=True) or not elevated(ww[0].pid):raise SystemExit("NO_GO: require one idle elevated worker")
original=ww[0];pid=original.pid
backup=base/("adaptive-v245-snapshot-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);backup.mkdir()
for name in old:shutil.copy2(base/name,backup/name)
shutil.copy2(cfg,backup/"config.json")
with conn() as src,sqlite3.connect(backup/"jobs-v2.sqlite3") as dst:src.backup(dst)
if "forge" not in raw["adapters"] or not Path(raw["adapters"]["forge"]["start"][0]).is_file():raise SystemExit("Forge executable unavailable")
# Owner expressly requested Forge-primary in this upgrade; retain Pax as fallback.
raw["preferred_adapter"]="forge"
raw["default_adapter"]="forge"
(backup/"new-config.json").write_text(json.dumps(raw,ensure_ascii=False,indent=2),encoding="utf-8")
p=None;stopped=False
try:
    with conn() as d:
        d.execute("BEGIN IMMEDIATE")
        if not empty(d) or [x.pid for x in workers()]!=[pid] or original.children(recursive=True):raise RuntimeError("NO_GO: jobs or worker identity changed")
        prior=d.execute("SELECT value FROM meta WHERE key='preferred_adapter'").fetchone()
        if prior and prior[0]!="forge":raise RuntimeError("Explicit local preference exists; refuse to override")
        original.terminate();original.wait(timeout=10);stopped=True
        for name in expected:atomic_copy(stage/name,base/name)
        atomic_copy(backup/"new-config.json",cfg)
        d.commit()
    started=time.time();p=start("new-worker")
    if not wait_health(p,started,True) or not elevated(p.pid):raise RuntimeError("New worker heartbeat/elevation failed")
    doctor=subprocess.run([sys.executable,str(live),"--config",str(cfg),"doctor"],capture_output=True,text=True,encoding="utf-8",timeout=15,check=True)
    info=json.loads(doctor.stdout)
    if info["version"]!="2.4.5-rc1" or info["preferred_adapter"]!="forge" or not info["worker_identity"]["verified"] or info["worker_identity"]["pid"]!=p.pid or not info["worker_identity"]["elevated"] or not info["worker_alive"] or info["scheduler_mode"]!="adaptive" or info["max_workers"] is not None or info["blocked_workspaces"]:raise RuntimeError("Doctor acceptance failed")
    print(json.dumps({"DEPLOY":"PASS","old_pid":pid,"new_pid":p.pid,"elevated":True,"mode":info["scheduler_mode"],"max_workers":info["max_workers"],"runtime":info["scheduler_runtime"],"backup":str(backup),"bridge_sha256":sha(live)}),flush=True)
except BaseException:
    if stopped:
        with conn() as d:
            d.execute("BEGIN IMMEDIATE")
            if not empty(d):raise RuntimeError("Upgrade problem with active jobs; refuse rollback/termination")
            if p and p.poll() is None:
                proc=psutil.Process(p.pid)
                if proc.children(recursive=True):raise RuntimeError("Upgrade problem with child processes; refuse termination")
                p.terminate();p.wait(timeout=10)
            for name in expected:
                if name in old:atomic_copy(backup/name,base/name)
                else:(base/name).unlink(missing_ok=True)
            atomic_copy(backup/"config.json",cfg);d.commit()
        started=time.time();restarted=start("rollback-worker")
        print("ROLLBACK_WORKER_HEALTH="+str(wait_health(restarted,started,False)),flush=True)
    raise
