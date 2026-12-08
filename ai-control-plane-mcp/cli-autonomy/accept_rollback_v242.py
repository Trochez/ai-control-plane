"""Isolated migration/rollback compatibility using the installed 2.4.1 source."""
import os,sys,json,tempfile,subprocess,sqlite3
from contextlib import closing
from pathlib import Path
old=Path(os.environ["LOCALAPPDATA"])/"ACP-CLI-Autonomy-v2";new=Path(__file__).resolve().parent
def run(source,config,code):
    p=subprocess.run([sys.executable,"-B","-c","import sys;sys.path.insert(0,sys.argv[1]);import bridge; q=bridge.Queue(bridge.load(sys.argv[2]));"+code,str(source),str(config)],capture_output=True,text=True,encoding="utf-8",check=True,timeout=20)
    return json.loads(p.stdout)
with tempfile.TemporaryDirectory(prefix="acp-v242-rollback-") as t:
    root=Path(t);(root/"state").mkdir();(root/"a").mkdir();(root/"b").mkdir()
    cfg=root/"config.json";db=root/"state"/"jobs-v2.sqlite3";backup=root/"before.sqlite3"
    c={"enabled":True,"workers":2,"adaptive_scheduler":{"minimum":2,"maximum":None},"timeout_seconds":10,"state_dir":str(root/"state"),"workspaces":{"a":str(root/"a"),"b":str(root/"b")},"default_adapter":"fixture","adapters":{"fixture":{"session_mode":"none","start":[sys.executable,"-c","print('FIXTURE_OK')","{prompt}"]}},"legacy_argv":[sys.executable]}
    cfg.write_text(json.dumps(c),encoding="utf-8")
    before=run(old,cfg,"assert bridge.VERSION=='2.4.1-rc1';a=q.submit('a','fixture','rollback-0001');b=q.submit('b','fixture','rollback-0002');bridge.run_job(q,q.claim());print(bridge.js(q.list()))")
    assert {r["status"] for r in before}=={"QUEUED","SUCCEEDED"}
    with closing(sqlite3.connect(db)) as src,closing(sqlite3.connect(backup)) as dst:src.backup(dst)
    after=run(new,cfg,"assert bridge.VERSION=='2.4.2-rc1';bridge.worker(q.c,once=True);print(bridge.js(q.list()))")
    assert {r["id"] for r in after}=={r["id"] for r in before} and all(r["status"]=="SUCCEEDED" for r in after)
    rollback=run(old,cfg,"assert bridge.VERSION=='2.4.1-rc1';print(bridge.js(q.list()))")
    assert rollback==after
    with closing(sqlite3.connect(db)) as d:
        assert d.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert d.execute("SELECT count(*) FROM sessions").fetchone()[0]==2
    with closing(sqlite3.connect(backup)) as d:assert d.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    print("MIGRATION_AND_CODE_ROLLBACK_COMPATIBILITY=PASS; IDs, sessions, pending work and terminal states preserved")
