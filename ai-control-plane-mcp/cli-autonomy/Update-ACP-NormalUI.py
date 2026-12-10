"""Second-stage opt-in migration 54->56 for the active-view UI candidate.

No browser launch, no credential/config permission changes beyond one flag.
No process termination. Exact hashes and six successful CI jobs required.
Run locally after stopping idle ACP worker/tunnel/old serve sessions.
"""
import argparse,ctypes,hashlib,importlib.util,json,os,sqlite3,subprocess,sys,time,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
s=importlib.util.spec_from_file_location("upgrade_baseline",HERE/"Update-ACP-NormalBatch.py")
u=importlib.util.module_from_spec(s);s.loader.exec_module(u)
OLD={
"bridge.py":"1a0a18aaaf3b7e4b918a200f808315fa2e7e1f8ede523dccf2f6148dce48eb40",
"probe.py":"5f6a4e8d2c19c0621b93cd4a84ece1f37d1bf774fc82c89816171d11057dc3c2",
"Start-ACP-OneShot.ps1":"4549552f9357f2bcbbdec2e01384d31fb5aad77e1650c979736938bae991c974"}
NEW={
"bridge.py":"eb448ba553b9c29b4ded76cbc6ab4ee881da7063d448c367a25d093a85073ed1",
"probe.py":"4c125b70f3e269f7e0e267f104acbf70e9fa2b1ba2eeae29f7757be499ea8a35",
"Start-ACP-OneShot.ps1":"d676c264068f07d3b83f3f03a31c8f9087ed840de25eec6aee111b06a56ee8be",
"normal_ui.py":"a0fd703d3436d4aa0561cfee98b327753405dbf827fbce0ed96a9cd0195c6f2f",
"normal_batch_watch.html":"2dd07a72e4c2180f95eff8efff37e9486dd73b7a3368557f9a7fe46ec0b3796f"}
def digest(b):return hashlib.sha256(b).hexdigest()
def ci(commit,run):
    import re
    if not re.fullmatch("[0-9a-f]{40}",commit) or not run.isdecimal():raise ValueError("Exact CI commit/run required")
    q=json.loads(u.run(["gh","run","view",run,"--repo","Trochez/ai-control-plane","--json","headSha,status,conclusion,jobs,workflowName"]))
    if q["headSha"]!=commit or q["workflowName"]!="Research policy checks" or q["status"]!="completed" or q["conclusion"]!="success" or len(q["jobs"])!=6 or any(j["conclusion"]!="success" for j in q["jobs"]):raise ValueError("Exact CI 6/6 required")
    # Match each reviewed candidate file to its remote source for this exact commit.
    import base64
    for n,h in NEW.items():
        r=json.loads(u.run(["gh","api","repos/Trochez/ai-control-plane/contents/ai-control-plane-mcp/cli-autonomy/"+n+"?ref="+commit]))
        if digest(base64.b64decode(r["content"]))!=h:raise ValueError("CI source mismatch: "+n)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--commit",required=True);p.add_argument("--run",required=True);p.add_argument("--apply",action="store_true");a=p.parse_args()
    if os.name!="nt":raise ValueError("Windows only")
    if a.apply and (not sys.stdin.isatty() or not ctypes.windll.shell32.IsUserAnAdmin()):raise ValueError("Local interactive Administrator PowerShell required")
    ci(a.commit,a.run)
    base=u.BASE;cfg=u.CFG
    raw=cfg.read_bytes();c=json.loads(raw.decode("utf-8-sig"))
    if c.get("normal_batches_ui") or c.get("normal_batches",{}).get("workspaces")!=["test"]:raise ValueError("Expected existing test-only batch candidate without UI")
    db=Path(c["state_dir"])/"jobs-v2.sqlite3";u.idle(db)
    if not (db.parent/"normal-batches.sqlite3").is_file():raise ValueError("Existing ledger required")
    if not (db.parent/"normal-chat-browser-hold.json").is_file():raise ValueError("Browser hold must remain active")
    if digest((base/"normal_chat_resume.py").read_bytes())!="4b86ce05e436a44a4c2b98096c9c9f21c4475255510eb4e4be05774878c72956":raise ValueError("Browser guard required")
    prior={n:(base/n).read_bytes() for n in OLD}
    if any(digest(b)!=OLD[n] for n,b in prior.items()):raise ValueError("Unexpected installed 54-tool baseline")
    payload={n:(HERE/n).read_bytes() for n in NEW}
    if any(digest(b)!=NEW[n] for n,b in payload.items()):raise ValueError("Candidate hash mismatch")
    if any((base/n).exists() for n in NEW if n not in OLD):raise ValueError("Unexpected existing UI module")
    active=u.processes()
    print(json.dumps({"candidate":a.commit,"ci":a.run,"queue":"idle","existing_processes":active,"test_only":True,"apply":a.apply}),flush=True)
    if not a.apply:return
    if active:raise ValueError("Stop only the idle ACP worker/tunnel/serve and old browser companion locally")
    if input("Enable test-only in-chat UI candidate; type ACP_NORMAL_UI_INSTALL: ")!="ACP_NORMAL_UI_INSTALL":raise ValueError("Not authorized")
    if u.processes() or cfg.read_bytes()!=raw:raise ValueError("Runtime changed")
    u.idle(db)
    backup=base/("normal-ui-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]);backup.mkdir()
    for n,b in prior.items():u.atomic(backup/n,b)
    u.atomic(backup/"config.json",raw)
    for source in (db,db.parent/"normal-batches.sqlite3"):
        with sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True,timeout=5) as src,sqlite3.connect(backup/source.name) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("Backup invalid")
    if u.processes() or cfg.read_bytes()!=raw:raise ValueError("Runtime changed during backup")
    u.idle(db);c["normal_batches_ui"]=True;changed=[]
    try:
        for n,b in payload.items():u.atomic(base/n,b);changed.append(n)
        u.atomic(cfg,(json.dumps(c,ensure_ascii=True,indent=2)+"\n").encode())
        r=subprocess.run([sys.executable,"-B",str(base/"probe.py"),str(cfg)],capture_output=True,text=True,encoding="utf-8",env=dict(os.environ,PYTHONUTF8="1",PYTHONIOENCODING="utf-8"),timeout=30)
        if r.returncode or "MCP_DISCOVERY_PASS: 56" not in r.stdout.splitlines():raise ValueError("Fresh local discovery failed; expected 56")
        print("MCP_DISCOVERY_PASS: 56")
    except BaseException:
        if u.processes():raise RuntimeError("Unexpected runtime activity; preserve backup and inspect locally")
        u.idle(db)
        for n in changed:
            if n in prior:u.atomic(base/n,prior[n])
            else:(base/n).unlink(missing_ok=True)
        u.atomic(cfg,raw)
        print("CODE_CONFIG_ROLLBACK_COMPLETE; live DB not restored",flush=True);raise
    print(json.dumps({"INSTALL":"PASS","backup":str(backup),"tools":56,"browser_hold":True,"runtime_started":False}),flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("NO_GO: "+str(e))
