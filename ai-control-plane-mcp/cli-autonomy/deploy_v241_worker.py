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
  "bridge.py": "e68c11b41956e6cb042f031c73bad43c8435d9e62e6785aa7f1897b9e32dfc86",
  "adaptive_policy.py": "dace18a07d5325c4aa3b8800fb1d190dfeb1cf0500c7391e6f46dbdfb1d0c77c",
  "adaptive_resources.py": "674e3b2bc42e28c4cd8d5339b3ca64cfb8cf8c17ad2f42db9bcaea8ce289711a",
  "adaptive_schema.py": "e063249a3f3e2dc712a4fab14aeb5e98482dfd19242f6e4c0a3e2aa90f2ac8c9",
  "adaptive_admission.py": "f307307381d95b85babd27d3697f091bea08c84e3117f87ec2cdb88ba7e4aa19",
  "adaptive_graph.py": "4b3a07b7d08ea039a1eade324944609709e200f9b822bfa9faeb12de7d7ed131",
  "adaptive_dag.py": "bc871b7e96e8957715f22ae36c6072a5aed8f66c12cede519b65dc8eff553561",
  "adaptive_safety.py": "0f9967d4fdb5b3f6e38c951c188e1cc4ed5e22c44005f44a0236cf0b5b92c33c",
  "adaptive_gpu.py": "4b880f104d9f1d78a27bb4a1795aadbd3879cf6089a6d1ccf91257dd794a3e4f",
  "probe.py": "08c8b3cc3562e3ae4061b6e3854149f4fd70cfe682e7e4b5416d56edf8f4c221",
  "Start-ACP-OneShot.ps1": "ff46d7737598760d5a628f459548cc15fefb6f3a9b69069930659d414d52d686",
  "monitor_adaptive.py": "95b8bfbe19c556766eeff70d1ef07068e4ce2ecf9ee4beba84e4a5e346eab674"
}
old={
  "bridge.py": "a013528aa8ce8fb34333ea99d8962551779c7bb0282e5a7ae462da37b307af8e",
  "adaptive_policy.py": "a147377d316ff51c0810aae36f5fe1953f0e252ad67b9cd929896f876c8ea3ba",
  "adaptive_resources.py": "f2d3a4dbba50fad1ffb988d2ea0323443f28457479591529f77fb5595dcd63c2",
  "adaptive_schema.py": "ec5111fa7dc359e381b399947846bd30594f7a32b4130cfd894d0e178176bc69",
  "adaptive_admission.py": "9f12bc5c4cd1a2728f8867b14007b48df0fd20b0de14f27a4f5c0e44ab0ea7a2",
  "probe.py": "44d8f5c99d31110d781b1e583c865da6f9d3c23354f15632fd980b151e0f537b",
  "Start-ACP-OneShot.ps1": "5b33c70eea15b16c7074cb04a6553ce259930d719e6b97aa9bab9c110b2ec52c"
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
for name,digest in expected.items():
    if sha(stage/name)!=digest:raise SystemExit("Candidate hash mismatch: "+name)
    dst=base/name
    if name in old:
        if sha(dst)!=old[name]:raise SystemExit("Installed hash mismatch: "+name)
    elif dst.exists():raise SystemExit("Unexpected installed module: "+name)
if sha(base/"inactivity_watchdog.py")!="86eca54dfd2908831788d6f825b3d3b8a55e52d0c597c30eca8b44d39b6babe5":raise SystemExit("Watchdog mismatch")
if not isinstance(raw.get("adaptive_scheduler"),dict) or raw["adaptive_scheduler"].get("maximum") is not None:raise SystemExit("Expected existing adaptive config")
ww=workers()
if len(ww)!=1 or ww[0].children(recursive=True) or not elevated(ww[0].pid):raise SystemExit("NO_GO: require one idle elevated worker")
original=ww[0];pid=original.pid
backup=base/("adaptive-v241-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);backup.mkdir()
for name in old:shutil.copy2(base/name,backup/name)
shutil.copy2(cfg,backup/"config.json")
with conn() as src,sqlite3.connect(backup/"jobs-v2.sqlite3") as dst:src.backup(dst)
p=None;stopped=False
try:
    with conn() as d:
        d.execute("BEGIN IMMEDIATE")
        if not empty(d) or [x.pid for x in workers()]!=[pid] or original.children(recursive=True):raise RuntimeError("NO_GO: jobs or worker identity changed")
        original.terminate();original.wait(timeout=10);stopped=True
        for name in expected:atomic_copy(stage/name,base/name)
        d.commit()
    started=time.time();p=start("new-worker")
    if not wait_health(p,started,True) or not elevated(p.pid):raise RuntimeError("New worker heartbeat/elevation failed")
    doctor=subprocess.run([sys.executable,str(live),"--config",str(cfg),"doctor"],capture_output=True,text=True,encoding="utf-8",timeout=15,check=True)
    info=json.loads(doctor.stdout)
    if info["version"]!="2.4.1-rc1" or not info["worker_alive"] or info["scheduler_mode"]!="adaptive" or info["max_workers"] is not None or info["blocked_workspaces"]:raise RuntimeError("Doctor acceptance failed")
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
