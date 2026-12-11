import argparse,ctypes,hashlib,importlib.util,json,os,sqlite3,subprocess,sys,time,uuid
from pathlib import Path
H=Path(__file__).resolve().parent
s=importlib.util.spec_from_file_location("u",H/"Update-ACP-NormalBatch.py")
u=importlib.util.module_from_spec(s);s.loader.exec_module(u)
OLD="cb9e8774d8c7a21b9a93b7940870284ceec86f83"
NEW="851fdc1a8399d9783392578bb006d3727f967012"
G=r"D:\git\Git\cmd\git.exe"
N=("adaptive_policy.py","adaptive_admission.py","normal_ui.py","normal_batch_watch.html")
def blob(c,n):return u.run([G,"-C",str(u.REPO),"show",c+":ai-control-plane-mcp/cli-autonomy/"+n])
def main():
 p=argparse.ArgumentParser();p.add_argument("--apply",action="store_true");a=p.parse_args()
 if a.apply and (not sys.stdin.isatty() or not ctypes.windll.shell32.IsUserAnAdmin()):raise ValueError("Local administrator terminal required")
 ci=u.ci_gate(NEW)
 raw=u.CFG.read_bytes();c=json.loads(raw.decode("utf-8-sig"));state=Path(c["state_dir"]);db=state/"jobs-v2.sqlite3";ledger=state/"normal-batches.sqlite3"
 if c.get("normal_batches_ui") is not True or c.get("normal_batches",{}).get("workspaces")!=["test"] or not (state/"normal-chat-browser-hold.json").is_file():raise ValueError("Unexpected policy")
 policy=c.get("adaptive_scheduler",{})
 if not isinstance(policy,dict) or policy.get("maximum") is not None or policy.get("low_memory_workspaces",[])!=[]:raise ValueError("Unexpected scheduler policy")
 policy["low_memory_workspaces"]=["test"]
 updated=json.dumps(c,ensure_ascii=False,indent=2).encode("utf-8")
 u.idle(db)
 with sqlite3.connect(ledger.resolve().as_uri()+"?mode=ro",uri=True) as d:
  if d.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("Ledger integrity")
 prior={n:blob(OLD,n) for n in N};payload={n:blob(NEW,n) for n in N}
 for n in N:
  if (u.BASE/n).read_bytes()!=prior[n] or (H/n).read_bytes()!=payload[n]:raise ValueError("Source mismatch "+n)
 active=u.processes();print(json.dumps({"PREFLIGHT":"PASS","ci":ci,"processes":active}),flush=True)
 if not a.apply:return
 if active:raise ValueError("Close only ACP worker/tunnel/serve locally")
 b=u.BASE/("normal-host-v3-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);b.mkdir()
 u.atomic(b/"config.json",raw)
 for n in N:u.atomic(b/n,prior[n])
 for f in (db,ledger):
  with sqlite3.connect(f.resolve().as_uri()+"?mode=ro",uri=True) as src,sqlite3.connect(b/f.name) as dst:
   src.backup(dst)
   if dst.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("Backup integrity")
 if u.processes() or u.CFG.read_bytes()!=raw or any((u.BASE/n).read_bytes()!=prior[n] for n in N):raise ValueError("Runtime changed")
 u.idle(db)
 try:
  for n in N:u.atomic(u.BASE/n,payload[n])
  u.atomic(u.CFG,updated)
  r=subprocess.run([sys.executable,"-B",str(u.BASE/"probe.py"),str(u.CFG)],capture_output=True,text=True,encoding="utf-8",env=dict(os.environ,PYTHONUTF8="1",PYTHONIOENCODING="utf-8"),timeout=30)
  if r.returncode or "MCP_DISCOVERY_PASS: 57" not in r.stdout.splitlines():raise ValueError("Discovery failed")
  if u.CFG.read_bytes()!=updated or any((u.BASE/n).read_bytes()!=payload[n] for n in N):raise ValueError("Installed hash mismatch")
 except BaseException:
  if u.processes():raise RuntimeError("Unexpected runtime; inspect "+str(b))
  for n in N:u.atomic(u.BASE/n,prior[n])
  u.atomic(u.CFG,raw)
  print("CODE_ROLLBACK_COMPLETE; DB not restored");raise
 print(json.dumps({"INSTALL":"PASS","backup":str(b),"tools":57,"runtime_started":False}))
if __name__=="__main__":
 try:main()
 except Exception as e:raise SystemExit("NO_GO: "+str(e))
