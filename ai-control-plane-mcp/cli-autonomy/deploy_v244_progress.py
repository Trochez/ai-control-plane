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
  "bridge.py": "60300c366bc21e16872ac06a143f721337535846c9933c1ccd14a0ef261be925",
  "adapter_preference.py": "7121ac2e7cce688c2566aef8f8d131af6b894a0b8574a7cab45362a5adbd46e7",
  "adaptive_cancel.py": "0c50c10c3a610bde65f13547ad37fd5dbe837dffe8a5c4e8e9d54be6184f29f5",
  "adaptive_schema.py": "53868fa94fc77d1f603ddd76a8d219063e27be7bfc2685ecbf91c1cd447fc6d6",
  "inactivity_watchdog.py": "45d9f1cc783932792709a0328c9f5db67b6cbb7ca104f6e0d39e1a72a83ca930",
  "acp_unit_progress.py": "217c626f1e22e6b2f2ec29053cdcd36c50f86af40517bcfcc6d5a70d62430291"
}
old242={
  "bridge.py": "19dd75f7384e54740788e55e9fef875b5dc5506cbf32a6c12e4bef49c0df394a",
  "adaptive_schema.py": "8c4cc47e6c01e12a2b0a50afa2dfc9b4ae74873823d5f16ed3bf1f7ce213b3cd",
  "inactivity_watchdog.py": "7b0e5c42dcd1b9199575867e35d28731d0779448eb6f1c9d08598887f74d1a05"
}
old243={
  "bridge.py": "ad8e7b47db25fad177f7695d9ea958a2d10ce1de85a73536ff9ff34c30a27481",
  "adapter_preference.py": "7121ac2e7cce688c2566aef8f8d131af6b894a0b8574a7cab45362a5adbd46e7",
  "adaptive_cancel.py": "0c50c10c3a610bde65f13547ad37fd5dbe837dffe8a5c4e8e9d54be6184f29f5",
  "adaptive_schema.py": "d81a68c1e0a38efb1b09d0b22bab57881a1fe6103f350ec7bd9a1cbf0a8a0722",
  "inactivity_watchdog.py": "92a752761cbab168e991d8af0fc5388d56d9a883e7aa369159b8c1a6a29b0183"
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
old=next((m for m in (old242,old243) if sha(live)==m["bridge.py"]),None)
if old is None:raise SystemExit("NO_GO: unexpected installed bridge version")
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
backup=base/("adaptive-v244-progress-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);backup.mkdir()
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
    if info["version"]!="2.4.4-rc1" or info["preferred_adapter"]!="forge" or not info["worker_identity"]["verified"] or info["worker_identity"]["pid"]!=p.pid or not info["worker_identity"]["elevated"] or not info["worker_alive"] or info["scheduler_mode"]!="adaptive" or info["max_workers"] is not None or info["blocked_workspaces"]:raise RuntimeError("Doctor acceptance failed")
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
