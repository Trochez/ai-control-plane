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
  "bridge.py": "10b0ab61f81cfd94cad9da45919ffc65e4f4fb961b15cb038417a8fa436f829b",
  "adaptive_schema.py": "ded4f8a37e1e517d386c287de9b0ac021886200f7cfef7a69ba663d1b450feec",
  "inactivity_watchdog.py": "72ea5226e949498cc5dde47cbe3e16a36527b135ca70b56bd305fb840e02ed29",
  "monitor_adaptive.py": "e0f82df0c5448247d9ff0974d0b32326ace8bfdc9b51d3e78ceb67b460b75af6",
  "scheduler_snapshot.py": "66bc1c48c68ae297db4ed8f535f20296e670c3cb6f4f8a935a1ac9db8c73e4d2",
  "eta_calibration.py": "b25cdfdb6d9b6bfead4e6845385abfe6b475c2c75291a0345a3d303c693ed49d"
}
old={
  "bridge.py": "f91cf894962b056a506d401a6ab82fe613cea570d8d88780b986548c625c85ab",
  "adaptive_schema.py": "53868fa94fc77d1f603ddd76a8d219063e27be7bfc2685ecbf91c1cd447fc6d6",
  "inactivity_watchdog.py": "45d9f1cc783932792709a0328c9f5db67b6cbb7ca104f6e0d39e1a72a83ca930",
  "monitor_adaptive.py": "18d64553381b6c1dad0ca38f46df245cd017efd8c969a5e60c607326a7f2a479",
  "scheduler_snapshot.py": "86780a17bbf250fd05d67a58ceb606e3fede4a8e86f8c868959b04204905623c"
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
if sha(live)!=old["bridge.py"]:raise SystemExit("NO_GO: expected exact installed 2.4.5 bridge")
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
backup=base/("adaptive-v246-diagnostics-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);backup.mkdir()
for name in old:shutil.copy2(base/name,backup/name)
shutil.copy2(cfg,backup/"config.json")
with conn() as src,sqlite3.connect(backup/"jobs-v2.sqlite3") as dst:src.backup(dst)
if "forge" not in raw["adapters"] or not Path(raw["adapters"]["forge"]["start"][0]).is_file():raise SystemExit("Forge executable unavailable")
# Owner expressly requested Forge-primary in this upgrade; retain Pax as fallback.
if raw.get("preferred_adapter")!="forge" or raw.get("default_adapter")!="forge":raise SystemExit("Unexpected current preference; no changes made")
p=None;stopped=False
try:
    with conn() as d:
        d.execute("BEGIN IMMEDIATE")
        if not empty(d) or [x.pid for x in workers()]!=[pid] or original.children(recursive=True):raise RuntimeError("NO_GO: jobs or worker identity changed")
        prior=d.execute("SELECT value FROM meta WHERE key='preferred_adapter'").fetchone()
        if prior and prior[0]!="forge":raise RuntimeError("Explicit local preference exists; refuse to override")
        original.terminate();original.wait(timeout=10);stopped=True
        for name in expected:atomic_copy(stage/name,base/name)
        d.commit()
    started=time.time();p=start("new-worker")
    if not wait_health(p,started,True) or not elevated(p.pid):raise RuntimeError("New worker heartbeat/elevation failed")
    doctor=subprocess.run([sys.executable,str(live),"--config",str(cfg),"doctor"],capture_output=True,text=True,encoding="utf-8",timeout=15,check=True)
    info=json.loads(doctor.stdout)
    if info["version"]!="2.4.6-rc1" or info["preferred_adapter"]!="forge" or not info["worker_identity"]["verified"] or info["worker_identity"]["pid"]!=p.pid or not info["worker_identity"]["elevated"] or not info["worker_alive"] or info["scheduler_mode"]!="adaptive" or info["max_workers"] is not None or info["blocked_workspaces"]:raise RuntimeError("Doctor acceptance failed")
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
